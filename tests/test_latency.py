import threading
import unittest
from unittest.mock import patch

from proxyfinder import probes, network


class LatencyTests(unittest.TestCase):
    def setUp(self):
        self.item = network.parse_links(
            'tg://proxy?server=example.org&port=443&secret=' + '12' * 16, 'test')[0]
        self.stop = threading.Event()

    def test_slow_success_is_not_retried(self):
        with patch.object(probes, 'real_delay', return_value=(3845.7, None)) as delay:
            result = probes.measure(self.item, self.stop, 4, 'real')
            delay.assert_called_once()
            self.assertEqual(result['state'], 'verified')
            self.assertEqual(result['real_ms'], 3845.7)

    def test_transient_timeout_recovers(self):
        for error in ('CONNECT_TIMEOUT', 'RESPONSE_TIMEOUT'):
            with patch.object(probes, 'real_delay', side_effect=[(None, error), (9234, None)]) as delay:
                result = probes.measure(self.item, self.stop, 2, 'real')
                self.assertEqual([c.args[2] for c in delay.call_args_list], [2, 10])
                self.assertEqual(result['state'], 'verified')
                self.assertTrue(result['real_retried'])
                self.assertIsNone(result['real_error'])
                self.assertEqual(result['real_ms'], 9234)

    def test_persistent_expiry_is_inconclusive(self):
        with patch.object(probes, 'real_delay', return_value=(None, 'RESPONSE_TIMEOUT')) as delay:
            result = probes.measure(self.item, self.stop, 6, 'real')
            self.assertEqual(delay.call_count, 2)
            self.assertEqual(result['state'], 'uncertain')
            self.assertEqual(result['real_status'], 'timeout')
            self.assertIsNone(result['real_ms'])

    def test_invalid_secret_is_never_retried(self):
        with patch.object(probes, 'real_delay', return_value=(None, 'INVALID_SECRET')) as delay:
            result = probes.measure(self.item, self.stop, 4, 'real')
            delay.assert_called_once()
            self.assertEqual(result['state'], 'protocol_failed')

    def test_cancellation_prevents_retry(self):
        def cancel(*args):
            self.stop.set()
            return None, 'CONNECT_TIMEOUT'
        with patch.object(probes, 'real_delay', side_effect=cancel) as delay:
            result = probes.measure(self.item, self.stop, 4, 'real')
            delay.assert_called_once()
            self.assertEqual(result['state'], 'interrupted')

    def test_tcp_keeps_first_success(self):
        with patch.object(network.socket, 'getaddrinfo', return_value=[]), \
                patch.object(network, '_connect_ms', side_effect=[1400, TimeoutError, 6600]) as connect:
            result = probes.measure(self.item, self.stop, 2, 'tcp')
            self.assertEqual([c.args[2] for c in connect.call_args_list], [2, 2, 10])
            self.assertEqual(result['tcp_ms'], 4000)
            self.assertTrue(result['tcp_retried'])

    def test_tcp_timeout_does_not_override_verified_mtproto(self):
        with patch.object(network.socket, 'getaddrinfo', return_value=[]), \
                patch.object(network, '_connect_ms', side_effect=TimeoutError) as connect, \
                patch.object(probes, 'real_delay', return_value=(2211, None)):
            result = probes.measure(self.item, self.stop, 2, 'both')
            self.assertEqual(connect.call_count, 2)
            self.assertEqual(result['tcp_status'], 'timeout')
            self.assertEqual(result['state'], 'verified')
