"""Two distinct measurements: TCP connect and MTProto relay response time."""
import socket
import time
from mtproxy_checker import CheckOptions, Mode, ParsedSecret, ProxyTarget, SecretKind, check_proxy
from .network import RETRY_TIMEOUT, public_address, tcp_ping

def real_delay(item, stop, timeout=4.0):
    """TCP + obfuscated/FakeTLS handshake + nonce-matching resPQ on DC 2.

    This is an unauthenticated relay health check, not account latency or
    cryptographic authentication of Telegram's identity.
    """
    try:
        raw = bytes.fromhex(item['secret'])
        if len(raw) == 16:
            secret, mode = ParsedSecret(raw_secret=raw, display=raw.hex()), Mode.ABRIDGED
        elif raw[0] == 0xdd and len(raw) == 17:
            secret = ParsedSecret(raw[1:], raw.hex(), kind=SecretKind.DD_SECURE)
            mode = Mode.SECURE
        elif raw[0] == 0xee and len(raw) > 17:
            domain = raw[17:].decode('ascii').rstrip('\x00')
            if not domain or len(domain) > 253:
                return None, 'INVALID_SECRET'
            secret = ParsedSecret(raw[1:17], raw.hex(), True, domain, SecretKind.FAKETLS)
            mode = Mode.FAKETLS
        else:
            return None, 'INVALID_SECRET'
        addresses = socket.getaddrinfo(item['server'], item['port'], type=socket.SOCK_STREAM)
        public = list(dict.fromkeys(a[4][0] for a in addresses if public_address(a[4][0])))
        if not public:
            return None, 'NON_PUBLIC_ADDRESS'
        if stop.is_set():
            return None, 'CANCELLED'
        # Pin the already-validated IP: the checker cannot resolve a different private address.
        result = check_proxy(ProxyTarget(public[0], item['port'], secret),
                             CheckOptions(mode=mode, dc=2, connect_timeout=timeout, response_timeout=timeout))
        if result.ok:
            return round(result.rtt_ms, 1), None
        return None, result.error_code.value if result.error_code else 'PROTOCOL_ERROR'
    except TimeoutError:
        return None, 'CONNECT_TIMEOUT'
    except (ValueError, OSError, UnicodeError):
        return None, 'NETWORK_ERROR'

def measure(item, stop, timeout=2.0, kind='tcp'):
    result = dict(item, test_kind=kind, tested_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'))
    if kind in ('tcp', 'both'):
        tcp = tcp_ping(item, stop, timeout)
        tcp = tcp or {}
        status = 'ok' if tcp.get('latency_ms') is not None else 'failed'
        if tcp.get('error') == 'CONNECT_TIMEOUT':
            status = 'timeout'
        result.update(tcp_ms=tcp.get('latency_ms'), tcp_status=status,
                      tcp_retried=tcp.get('retried', False), tcp_error=tcp.get('error'),
                      tcp_tested_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'))
    if kind in ('real', 'both') and not stop.is_set():
        delay, error = real_delay(item, stop, timeout)
        timeouts = ('CONNECT_TIMEOUT', 'RESPONSE_TIMEOUT')
        retry = delay is None and error in timeouts and not stop.wait(0.25)
        if retry:
            delay, error = real_delay(item, stop, max(timeout, RETRY_TIMEOUT))
        status = 'ok' if delay is not None else 'timeout' if error in timeouts else 'failed'
        result.update(real_ms=delay, real_error=error, real_status=status, real_retried=retry,
                      real_tested_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'))
    if stop.is_set():
        result['state'] = 'interrupted'
    elif result.get('real_status') == 'ok':
        result['state'] = 'verified'
    elif result.get('real_status') == 'failed':
        result['state'] = 'protocol_failed'
    elif 'timeout' in (result.get('real_status'), result.get('tcp_status')):
        result['state'] = 'uncertain'
    elif result.get('tcp_status') == 'ok':
        result['state'] = 'reachable'
    else:
        result['state'] = 'unreachable'
    return result
