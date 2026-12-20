import base64
import unittest

from proxyfinder.network import parse_links


class SourceFormats(unittest.TestCase):
    prefix = 'tg://proxy?server=example.org&port=443&secret='

    def test_timestamp_and_deduplication(self):
        link = self.prefix + 'ee' + 'ab' * 16 + '6578616d706c652e6f7267'
        rows = parse_links(link + '|2026-12-19T14:31:32\n' + link, 'feed')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['secret'], link.split('secret=')[1])
        self.assertEqual(len(parse_links(link + '|2026-12-19T14:31:32', 'feed')), 1)

    def test_base64_and_hex_share_one_identity(self):
        for data in (bytes(range(16)), b'\xdd' + b'\xfb' * 16,
                     b'\xee' + b'\xff' * 16 + b'example.org'):
            encoded = base64.urlsafe_b64encode(data).decode()
            links = [self.prefix + x for x in (encoded, encoded.rstrip('='), data.hex())]
            for link in links:
                self.assertEqual(parse_links(link, 'feed')[0]['secret'], data.hex())
            self.assertEqual(len(parse_links('\n'.join(links), 'feed')), 1)

    def test_bad_secrets(self):
        for raw in ('bad!', 'G' * 22, 'a' * 33, 'A' * 365, 'AQ=='):
            self.assertFalse(parse_links(self.prefix + raw, 'feed'))

    def test_base64_that_looks_like_hex(self):
        link = self.prefix + 'A' * 22
        self.assertEqual(parse_links(link, 'feed')[0]['secret'], '00' * 16)

    def test_multicast_is_not_a_proxy(self):
        link = self.prefix.replace('example.org', '224.0.0.1') + 'ab' * 16
        self.assertFalse(parse_links(link, 'feed'))
