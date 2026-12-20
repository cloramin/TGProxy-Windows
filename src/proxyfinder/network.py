"""Input validation, bounded GitHub downloads and public-address TCP probes."""
import base64
import html
import ipaddress
import json
import os
import re
import socket
import statistics
import time
import urllib.error
import urllib.parse as url
import urllib.request

LINK = re.compile(r'(?:https?://(?:t\.me|telegram\.me)/proxy\?|tg://proxy\?)[^|\s<>"\'`]+', re.I)
MAX_BYTES = 2_000_000

def public_address(value):
    ip = ipaddress.ip_address(value)
    return ip.is_global and not ip.is_multicast


def parse_links(text, source):
    found = {}
    for match in LINK.findall(html.unescape(text.replace('\\/', '/'))):
        try:
            params = url.parse_qs(url.urlsplit(match.rstrip(').,;]}')).query)
            server = params['server'][0].strip().lower().rstrip('.')
            port = int(params['port'][0])
            raw = params['secret'][0]
            if len(raw) not in (22, 23) and re.fullmatch(r'[0-9a-fA-F]+', raw):
                secret = raw.lower()
            elif len(raw) <= 364 and re.fullmatch(r'[A-Za-z0-9_-]+={0,2}', raw):
                # Telegram URL-safe Base64 secrets are case sensitive.
                data = base64.urlsafe_b64decode(raw + '=' * (-len(raw) % 4))
                canonical = base64.urlsafe_b64encode(data).decode('ascii')
                if raw not in (canonical, canonical.rstrip('=')):
                    continue
                secret = data.hex()
            else:
                continue
            if not 1 <= port <= 65535 or len(server) > 253:
                continue
            try:
                if not public_address(server):
                    continue
            except ValueError:
                if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', server) or '.' not in server:
                    continue
            # Standard, padded, or fake-TLS hexadecimal secrets.
            if not re.fullmatch('[0-9a-f]+', secret) or len(secret) % 2:
                continue
            if not (len(secret) == 32 or (secret.startswith('dd') and len(secret) == 34)
                    or (secret.startswith('ee') and 36 <= len(secret) <= 544)):
                continue
            link = 'https://t.me/proxy?' + url.urlencode(dict(server=server, port=port, secret=secret))
            found[link] = dict(link=link, server=server, port=port, secret=secret, source=source)
        except (KeyError, ValueError, UnicodeError):
            continue
    return list(found.values())

class Fetcher:
    def __init__(self, log, stop):
        self.log, self.stop = log, stop
        self.api_blocked = False

    def get(self, address):
        if self.stop.is_set():
            raise RuntimeError('Stopped')
        is_api = url.urlsplit(address).hostname == 'api.github.com'
        if is_api and self.api_blocked:
            raise RuntimeError('GitHub API unavailable; using direct sources')
        headers = {'User-Agent': 'TelegramProxyFinder/1.0', 'Accept': 'application/vnd.github+json' if is_api else 'text/plain'}
        token = os.environ.get('GITHUB_TOKEN', '').strip()
        if token and is_api:
            headers['Authorization'] = 'Bearer ' + token
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers=headers), timeout=6) as response:
                data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise ValueError('File exceeds 2 MB limit')
                return data.decode('utf-8', errors='replace')
        except urllib.error.HTTPError as exc:
            if is_api and exc.code in (403, 429):
                self.api_blocked = True
                self.log('api_limit')
            raise


RETRY_TIMEOUT = 10.0


def _connect_ms(addresses, stop, timeout):
    start = time.perf_counter()
    expired = False
    for family, kind, proto, _, target in addresses[:3]:
        if stop.is_set():
            return None
        remaining = timeout - (time.perf_counter() - start)
        if remaining <= 0:
            raise TimeoutError
        try:
            with socket.socket(family, kind, proto) as sock:
                sock.settimeout(remaining)
                sock.connect(target)
            return (time.perf_counter() - start) * 1000
        except TimeoutError:
            expired = True
        except OSError:
            continue
    if expired:
        raise TimeoutError
    return None


def tcp_ping(item, stop, timeout=2.5):
    """Keep two successful samples. Only repeat a timed-out connect once per test."""
    if stop.is_set():
        return None
    try:
        addresses = socket.getaddrinfo(item['server'], item['port'], type=socket.SOCK_STREAM)
        addresses = [a for a in addresses if public_address(a[4][0])]
    except (OSError, ValueError):
        return None
    timings = []
    retried = False
    while len(timings) < 2:
        try:
            ms = _connect_ms(addresses, stop, max(timeout, RETRY_TIMEOUT) if retried else timeout)
        except TimeoutError:
            if retried:
                return dict(latency_ms=None, retried=True, error='CONNECT_TIMEOUT')
            if stop.wait(0.25):
                return None
            retried = True
            continue
        if ms is None:
            return None
        timings.append(ms)
    return dict(item, latency_ms=round(statistics.median(timings), 1), checks='TCP 2/2',
                retried=retried, tested_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'))


def source_host(address):
    if len(address) > 4096 or not address.isascii() or not address.isprintable():
        raise ValueError('Expected an encoded HTTPS URL')
    parsed = url.urlsplit(address)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
            or parsed.port not in (443, None) or parsed.fragment
            or any(c.isspace() or c == '\\' for c in address)):
        raise ValueError('Expected public HTTPS URL')
    try:
        public = public_address(parsed.hostname)
    except ValueError:
        public = '.' in parsed.hostname and bool(re.fullmatch(r'[a-z0-9.-]+', parsed.hostname))
    if not public:
        raise ValueError('Expected public HTTPS host')
    return parsed.hostname


def public_list(address):
    """Pin the connection to a checked public address. Never follow redirects."""
    import http.client
    import ssl

    host = source_host(address)
    parsed = url.urlsplit(address)
    path = url.urlunsplit(('', '', parsed.path or '/', parsed.query, ''))
    for family, kind, proto, _, target in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
        if not public_address(target[0]):
            continue
        conn = http.client.HTTPSConnection(host, timeout=6)
        try:
            with socket.socket(family, kind, proto) as sock:
                sock.settimeout(6)
                sock.connect(target)
                conn.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
                conn.request('GET', path, headers={'User-Agent': 'TGProxy/3'})
                with conn.getresponse() as response:
                    if response.status != 200:
                        raise ValueError('Source unavailable')
                    data = response.read(MAX_BYTES + 1)
                    if len(data) > MAX_BYTES:
                        raise ValueError('Source too large')
                    return data.decode('utf-8', 'replace')
        except OSError:
            continue
        finally:
            conn.close()
    raise ValueError('No reachable public address')
