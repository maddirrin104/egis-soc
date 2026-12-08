"""Generated-only O5 relationship checks; no private artifact is opened here."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from egis_soc.o5_run_diagnostic import (
    analyze_verified_o5_pair, diagnostic_source_locator, save_private_run_review,
)
from egis_soc.o5_private_diagnostic import summarize_verified_archive
import test_o5_adapter as fixtures


MANIFEST = "a" * 64


def pair():
    first = fixtures.syslog_line(event_time="2020-01-01T00:00:00Z")
    late = fixtures.syslog_line(event_time="2020-01-01T00:00:10Z")
    different = fixtures.syslog_line(fixtures.sysmon_xml(fields={
        "SourceIp": "203.0.113.9", "SourcePort": "2222",
        "DestinationIp": "198.51.100.20", "DestinationPort": "443",
    }), event_time="2020-01-01T00:00:01Z")
    malformed = fixtures.syslog_line(fixtures.sysmon_xml(
        1, fields={"Image": "A&B", "ProcessGuid": "synthetic-guid"}),
        event_time="2020-01-01T00:00:02Z")
    incomplete = fixtures.syslog_line(
        '<Event><System><Provider Name="Linux-Sysmon"/>',
        event_time="2020-01-01T00:00:03Z")
    host = fixtures.archive(first + late + different + malformed + incomplete)
    frame = fixtures.tcp_frame()
    packet = fixtures.archive(fixtures.pcap([(frame, len(frame), 123)]),
                              name="fixture.pcap")
    reports = (
        summarize_verified_archive(host, candidate_id="O5-JNDI-SYSMON",
                                   manifest_sha256=MANIFEST, kind="syslog_jsonl"),
        summarize_verified_archive(packet, candidate_id="O5-JNDI-PCAP",
                                   manifest_sha256=MANIFEST, kind="pcap"),
    )
    return reports, {"O5-JNDI-SYSMON": host, "O5-JNDI-PCAP": packet}


class O5RunDiagnosticTests(unittest.TestCase):
    def test_flow_classes_and_quarantine_views_remain_diagnostic(self):
        reports, archives = pair()
        review = analyze_verified_o5_pair(reports, archives)
        self.assertEqual(dict(review.flow_classes), {
            "same_direction_within_2s": 1,
            "same_direction_outside_2s": 1,
            "no_four_tuple_in_capture": 1,
        })
        self.assertEqual(dict(review.quarantine_view_classes), {
            "malformed_xml_unescaped_ampersand:escaped_view_structurally_valid_only": 1,
            "incomplete_xml:not_viewed": 1,
        })
        self.assertEqual(dict(review.quarantine_view_event_ids), {1: 1})
        self.assertEqual(review.bare_ampersand_count, 1)
        self.assertEqual(review.view_record_id_overlap, 1)
        self.assertEqual((review.host_timestamp_inversions,
                          review.pcap_timestamp_inversions), (1, 0))
        self.assertEqual(len(review.private_flow_rows), 3)
        self.assertEqual(len(review.private_quarantine_rows), 2)
        self.assertEqual(review.unique_source_locators, 6)
        self.assertEqual(len(review.private_source_rows), 6)
        public = json.dumps(review.public_summary(), sort_keys=True)
        self.assertNotIn("192.0.2.10", public)
        self.assertNotIn("203.0.113.9", public)
        self.assertNotIn("synthetic-guid", public)
        self.assertNotIn("private_flow_rows", public)
        self.assertNotIn("private_source_rows", public)
        self.assertFalse(review.public_summary()["a_development_release"])
        self.assertEqual(review, analyze_verified_o5_pair(reports, archives))

    def test_exact_source_bytes_and_pair_are_required(self):
        reports, archives = pair()
        changed = dict(archives)
        changed["O5-JNDI-PCAP"] += b"changed"
        with self.assertRaisesRegex(ValueError, "archive bytes changed"):
            analyze_verified_o5_pair(reports, changed)
        with self.assertRaisesRegex(ValueError, "complete O5 diagnostic pair"):
            analyze_verified_o5_pair(reports[:1], archives)

    def test_reverse_packet_is_reported_separately(self):
        host = fixtures.archive(fixtures.syslog_line(event_time="2020-01-01T00:00:00Z"))
        frame = bytearray(fixtures.tcp_frame())
        frame[26:30], frame[30:34] = frame[30:34], frame[26:30]
        frame[34:36], frame[36:38] = frame[36:38], frame[34:36]
        packet = fixtures.archive(fixtures.pcap([(bytes(frame), len(frame), 123)]),
                                  name="fixture.pcap")
        reports = (
            summarize_verified_archive(host, candidate_id="O5-JNDI-SYSMON",
                                       manifest_sha256=MANIFEST, kind="syslog_jsonl"),
            summarize_verified_archive(packet, candidate_id="O5-JNDI-PCAP",
                                       manifest_sha256=MANIFEST, kind="pcap"),
        )
        review = analyze_verified_o5_pair(reports, {
            "O5-JNDI-SYSMON": host, "O5-JNDI-PCAP": packet,
        })
        self.assertEqual(dict(review.flow_classes),
                         {"reverse_direction_within_2s": 1})

    def test_identical_record_bytes_at_distinct_offsets_have_distinct_locators(self):
        line = fixtures.syslog_line()
        report = summarize_verified_archive(
            fixtures.archive(line + line), candidate_id="O5-JNDI-SYSMON",
            manifest_sha256=MANIFEST, kind="syslog_jsonl",
        )
        self.assertEqual(report.records[0].raw_sha256, report.records[1].raw_sha256)
        first = diagnostic_source_locator(report, report.records[0])
        second = diagnostic_source_locator(report, report.records[1])
        self.assertNotEqual(first, second)
        self.assertEqual(first, diagnostic_source_locator(report, report.records[0]))

    def test_private_receipt_is_repeatable_and_tamper_evident(self):
        reports, archives = pair()
        review = analyze_verified_o5_pair(reports, archives)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, digest = save_private_run_review(review, root)
            second, repeated = save_private_run_review(review, root)
            self.assertEqual((first, digest), (second, repeated))
            self.assertEqual(hashlib.sha256(first.read_bytes()).hexdigest(), digest)
            payload = json.loads(first.read_bytes())
            self.assertFalse(payload["a_development_release"])
            self.assertEqual(payload["purpose"], "private_research_diagnostic_only")
            first.write_bytes(b"tampered synthetic receipt")
            with self.assertRaisesRegex(ValueError, "existing private run review differs"):
                save_private_run_review(review, root)


if __name__ == "__main__":
    unittest.main()
