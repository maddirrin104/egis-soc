import json
import unittest

from egis_soc.pds01.development_claim_contract_v1 import decode_token, parse_observed_claim
from egis_soc.pds01.natural_claim_adapter_v1 import parse_clause


class DevelopmentClaimContractTests(unittest.TestCase):
    def test_reproduces_legacy_windows_escape_mismatch_without_changing_legacy(self):
        value = r'DOMAIN\user'
        claim = 'Event 1 on host h recorded User as ' + json.dumps(value) + '.'
        self.assertNotEqual(dict(parse_clause(claim).constraints)['User'], value)
        self.assertEqual(dict(parse_observed_claim(claim).constraints)['User'], value)

    def test_round_trip_windows_paths_embedded_quotes_unicode_and_literal_escape(self):
        for value in (r'C:\Program Files\a.exe', 'quoted "payload"', 'tài khoản',
                      r'literal\t\n\u0041', 'line\nwith\ttab', r'\\server\share'):
            with self.subTest(value=value):
                self.assertEqual(decode_token(json.dumps(value)), value)

    def test_original_token_spans_and_offset_survive_decoding(self):
        token = json.dumps(r'DOMAIN\user')
        text = 'Event 1 on host "host one" recorded User as ' + token + '.'
        p = parse_observed_claim(text, 7)
        span = next((a, b) for k, a, b in p.spans if k == 'User')
        self.assertEqual(('prefix ' + text)[slice(*span)], token)
        self.assertEqual(p.text, text)
        self.assertEqual(p.end, 7 + len(text))

    def test_backticks_and_bare_values_are_not_json_unescaped(self):
        self.assertEqual(decode_token(r'`DOMAIN\user`'), r'DOMAIN\user')
        self.assertEqual(decode_token(r'DOMAIN\user'), r'DOMAIN\user')

    def test_malformed_json_and_unpaired_surrogates_fail_closed(self):
        for token in ('"bad\\q"', '"unterminated', '"bad\nline"', '"\\ud800"', '""'):
            with self.subTest(token=token), self.assertRaises(ValueError):
                decode_token(token)

    def test_no_partial_support_for_compound_causal_or_unknown_frames(self):
        frame = 'Event 1 on host h recorded User as "a"'
        for text in (frame + '. The host was compromised.', frame + ' and malware ran.',
                     frame + ' because credentials were stolen.', frame.replace('User', 'MysteryField')):
            self.assertIsNone(parse_observed_claim(text))

    def test_host_is_decoded_once_and_time_span_retained(self):
        claim = 'Event 1 on host "a\\\\b" recorded User as "x" at 2026-01-01T00:00:00Z.'
        p = parse_observed_claim(claim)
        self.assertEqual(dict(p.constraints)['host'], r'a\b')
        self.assertEqual(dict(p.constraints)['timestamp_utc'], '2026-01-01T00:00:00Z')


if __name__ == '__main__':
    unittest.main()
