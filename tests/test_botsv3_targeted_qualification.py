"""Exact source spans and privacy exclusions, without source admission."""
import unittest

from scripts.botsv3_targeted_qualification import flagged, xml_events


class TargetedProbeTests(unittest.TestCase):
    def test_exact_binary_surrounded_xml_offsets(self):
        raw = b'\x01\x00META<Event xmlns="urn:test"><System/></Event>\x00TAIL'
        rows = list(xml_events(raw))
        self.assertEqual(len(rows), 1)
        start, end, xml = rows[0]
        self.assertEqual(raw[start:end], xml)
        self.assertEqual(start, 6)
        self.assertTrue(xml.endswith(b'</Event>'))

    def test_partial_xml_not_promoted(self):
        self.assertEqual(list(xml_events(b'head<Event><System/>')), [])

    def test_child_element_not_event_root(self):
        self.assertEqual(list(xml_events(b'<EventData><Data/></EventData>')), [])

    def test_multiline_records_remain_separate(self):
        rows = list(xml_events(b'<Event>\n<System/>\n</Event>\x00<Event/>'))
        self.assertEqual(len(rows), 1)

    def test_oversize_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'OVERSIZE_XML'):
            list(xml_events(b'<Event>' + b'x' * 1024**2 + b'</Event>'))

    def test_existing_credential_rules_exclude(self):
        for raw in (b'password=synthetic_value', b'--password synthetic',
                    b'command -p synthetic', b'api_key: synthetic_value'):
            with self.subTest(raw=raw):
                self.assertTrue(flagged(raw))

    def test_noncredential_field(self):
        self.assertFalse(flagged(b'<Data Name="Image">synthetic.exe</Data>'))


if __name__ == '__main__':
    unittest.main()
