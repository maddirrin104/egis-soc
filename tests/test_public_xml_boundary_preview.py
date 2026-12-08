"""Disposable direct-XML boundary previews; never issue real D-021 IDs."""

import hashlib
import unittest
from unittest import mock

from egis_soc.public_xml_boundary_preview import (
    XmlBoundaryPreviewError, parse_xml_event, preview_direct_xml_lines,
)


def event(record_id: int, time: str = "2026-01-01T00:00:01Z") -> bytes:
    return (
        f'<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
        f'<EventID>1</EventID><TimeCreated SystemTime="{time}"/>'
        f'<Computer>SYN-HOST</Computer><Channel>Microsoft-Windows-Sysmon/Operational'
        f'</Channel><EventRecordID>{record_id}</EventRecordID></System>'
        f'<EventData><Data Name="Image">synthetic.exe</Data></EventData></Event>'
    ).encode("utf-8")


class PublicXmlBoundaryPreviewTests(unittest.TestCase):
    def test_exact_offsets_include_lf_crlf_and_terminal_non_lf(self):
        first = event(1) + b"\n"
        second = event(2) + b"\r\n"
        third = event(3)
        rows = preview_direct_xml_lines(first + second + third)
        self.assertEqual([row.ordinal for row in rows], [1, 2, 3])
        self.assertEqual([row.byte_offset for row in rows],
                         [0, len(first), len(first) + len(second)])
        self.assertEqual([row.byte_length for row in rows],
                         [len(first), len(second), len(third)])
        self.assertEqual([row.raw_sha256 for row in rows],
                         [hashlib.sha256(part).hexdigest()
                          for part in (first, second, third)])
        self.assertEqual(rows[0].event_time_utc, "2026-01-01T00:00:01+00:00")
        self.assertEqual(rows[0].event_record_id, "1")
        self.assertFalse(hasattr(rows[0], "evidence_id"))

    def test_blank_invalid_xml_and_duplicate_record_fail_closed(self):
        bad = (
            (event(1) + b"\n\n", "blank_or_unsafe_xml_line"),
            (event(1) + b"</Event>\n", "line_is_not_one_valid_xml_event"),
            (event(1) + event(2) + b"\n", "line_is_not_one_valid_xml_event"),
            (event(1) + b"\n" + event(1), "duplicate_source_record_id"),
            (event(1, "2026-01-01T00:00:01") + b"\n",
             "line_is_not_one_valid_xml_event"),
            (event(1).replace(b"SYN-HOST", b"SYN-\xffHOST"),
             "line_is_not_one_valid_xml_event"),
            (b'<!DOCTYPE Event [<!ENTITY x "y">]>' + event(1),
             "line_is_not_one_valid_xml_event"),
        )
        for raw, reason in bad:
            with self.subTest(reason=reason), self.assertRaisesRegex(
                    XmlBoundaryPreviewError, reason):
                preview_direct_xml_lines(raw)

    def test_byte_and_count_caps_and_invalid_input(self):
        for raw in (b"", "not bytes"):
            with self.subTest(kind=type(raw).__name__), self.assertRaisesRegex(
                    XmlBoundaryPreviewError, "invalid_or_oversized_artifact"):
                preview_direct_xml_lines(raw)
        with mock.patch("egis_soc.public_xml_boundary_preview.MAX_ARTIFACT_BYTES", 10):
            with self.assertRaisesRegex(XmlBoundaryPreviewError,
                                        "invalid_or_oversized_artifact"):
                preview_direct_xml_lines(event(1))
        with mock.patch("egis_soc.public_xml_boundary_preview.MAX_LINE_BYTES", 10):
            with self.assertRaisesRegex(XmlBoundaryPreviewError,
                                        "record_count_or_byte_cap_exceeded"):
                preview_direct_xml_lines(event(1))
        with mock.patch("egis_soc.public_xml_boundary_preview.MAX_RECORDS", 1):
            with self.assertRaisesRegex(XmlBoundaryPreviewError,
                                        "record_count_or_byte_cap_exceeded"):
                preview_direct_xml_lines(event(1) + b"\n" + event(2))

    def test_nine_digit_time_preserves_original_and_declares_precision_loss(self):
        raw = event(1, "2026-01-01T07:00:01.123456789+07:00") + b"\r\n"
        parsed = parse_xml_event(raw)
        self.assertEqual(parsed.timestamp_original,
                         "2026-01-01T07:00:01.123456789+07:00")
        self.assertEqual(parsed.timestamp_precision_digits, 9)
        self.assertEqual(parsed.timestamp_utc.isoformat(),
                         "2026-01-01T00:00:01.123456+00:00")
        rows = preview_direct_xml_lines(raw)
        self.assertEqual(rows[0].byte_length, len(raw))
        self.assertEqual(rows[0].event_time_utc,
                         "2026-01-01T00:00:01.123456+00:00")
        with self.assertRaisesRegex(XmlBoundaryPreviewError, "invalid_xml_timestamp"):
            parse_xml_event(event(2, "2026-01-01T00:00:01.1234567890Z"))


if __name__ == "__main__":
    unittest.main()
