"""Private O5 diagnostic guards using generated fixtures, never real ZIPs."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from egis_soc.o5_adapter import O5AdapterError
from egis_soc.o5_private_diagnostic import (
    correlate_directional_flows, inspect_d017_o5, save_private_diagnostic,
    summarize_verified_archive,
)
import test_o5_adapter as fixtures


MANIFEST = "a" * 64


class O5PrivateDiagnosticTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def syslog_report(self):
        valid = fixtures.syslog_line()
        malformed = fixtures.syslog_line(fixtures.sysmon_xml(
            1, fields={"Image": "A&B", "ProcessGuid": "synthetic-guid"}))
        incomplete = fixtures.syslog_line("<Event><System><Provider Name=\"Linux-Sysmon\"/>")
        return summarize_verified_archive(
            fixtures.archive(valid + malformed + incomplete),
            candidate_id="O5-JNDI-SYSMON", manifest_sha256=MANIFEST,
            kind="syslog_jsonl",
        )

    def pcap_report(self):
        frame = fixtures.tcp_frame()
        return summarize_verified_archive(
            fixtures.archive(fixtures.pcap([(frame, len(frame), 123),
                                            (frame, len(frame), 456)]),
                             name="fixture.pcap"),
            candidate_id="O5-JNDI-PCAP", manifest_sha256=MANIFEST,
            kind="pcap",
        )

    def test_syslog_counts_quarantine_and_canonical_projection(self):
        report = self.syslog_report()
        self.assertEqual((report.record_count, report.parsed_count,
                          report.timestamp_count, report.canonical_projection_ready),
                         (3, 1, 3, 1))
        self.assertEqual(dict(report.quarantine_reasons),
                         {"malformed_xml_unescaped_ampersand": 1, "incomplete_xml": 1})
        self.assertEqual(dict(report.event_id_counts), {3: 1})
        self.assertEqual(dict(report.provider_counts), {"Linux-Sysmon": 1})
        self.assertEqual(report.unique_record_ids, 1)
        self.assertEqual(report.member_extension, ".jsonl")
        self.assertEqual(dict(report.field_present_counts)["source_ip"], 1)
        self.assertEqual(len(report.records), 3)
        self.assertTrue(all(len(item.raw_sha256) == 64 for item in report.records))
        public = json.dumps(report.public_summary(), sort_keys=True)
        self.assertNotIn("192.0.2.10", public)
        self.assertNotIn("fixture.jsonl", public)
        self.assertNotIn("records", report.public_summary())
        self.assertEqual(report, self.syslog_report())

    def test_duplicate_xml_fields_block_canonical_projection(self):
        xml = fixtures.sysmon_xml(1, fields={"Image": "synthetic", "ProcessGuid": "guid"})
        duplicated = xml.replace("</EventData>", '<Data Name="Image">other</Data></EventData>')
        report = summarize_verified_archive(
            fixtures.archive(fixtures.syslog_line(duplicated)),
            candidate_id="O5-JNDI-SYSMON", manifest_sha256=MANIFEST,
            kind="syslog_jsonl",
        )
        self.assertEqual((report.parsed_count, report.canonical_projection_ready), (1, 0))
        self.assertEqual(dict(report.canonical_blocked_reasons),
                         {"duplicate_sysmon_field": 1})

    def test_json_named_member_can_contain_strict_json_lines(self):
        report = summarize_verified_archive(
            fixtures.archive(fixtures.syslog_line(), name="fixture.json"),
            candidate_id="O5-JNDI-SYSMON", manifest_sha256=MANIFEST,
            kind="syslog_jsonl",
        )
        self.assertEqual((report.member_extension, report.record_count,
                          report.canonical_projection_ready), (".json", 1, 1))

    def test_pcap_is_packet_metadata_only(self):
        report = self.pcap_report()
        self.assertEqual((report.record_count, report.parsed_count,
                          report.canonical_projection_ready), (2, 2, 0))
        self.assertEqual(report.quarantine_reasons, ())
        self.assertTrue(report.first_timestamp_utc.endswith("+00:00"))
        self.assertEqual(report.member_kind, "pcap")
        self.assertEqual(report.member_extension, ".pcap")
        self.assertEqual(dict(report.packet_field_counts)["source_ip"], 2)
        self.assertEqual(dict(report.packet_field_counts)["source_port"], 2)
        self.assertEqual(dict(report.packet_protocol_counts), {"6": 2})
        self.assertEqual(dict(report.packet_precision_counts), {"microsecond": 2})
        self.assertEqual(report, self.pcap_report())

    def test_directional_flow_count_is_structural_only(self):
        host = summarize_verified_archive(
            fixtures.archive(fixtures.syslog_line(event_time="2020-01-01T00:00:00Z")),
            candidate_id="O5-JNDI-SYSMON", manifest_sha256=MANIFEST,
            kind="syslog_jsonl",
        )
        self.assertEqual(correlate_directional_flows((host, self.pcap_report())),
                         {"host_network_events_with_four_tuple": 1,
                          "directional_matches_within_2s": 1})
        late = summarize_verified_archive(
            fixtures.archive(fixtures.syslog_line(event_time="2020-01-01T00:00:10Z")),
            candidate_id="O5-JNDI-SYSMON", manifest_sha256=MANIFEST,
            kind="syslog_jsonl",
        )
        self.assertEqual(correlate_directional_flows((late, self.pcap_report()))[
            "directional_matches_within_2s"], 0)

    def test_archive_safety_rejects_traversal_and_extra_members(self):
        unsafe = fixtures.archive(fixtures.syslog_line(), name="../escape.jsonl")
        with self.assertRaisesRegex(O5AdapterError, "unsafe_member"):
            summarize_verified_archive(unsafe, candidate_id="O5-JNDI-SYSMON",
                                       manifest_sha256=MANIFEST, kind="syslog_jsonl")
        with self.assertRaisesRegex(O5AdapterError, "archive_size_limit"):
            summarize_verified_archive(b"x" * (16 * 1024 * 1024 + 1),
                                       candidate_id="O5-JNDI-SYSMON",
                                       manifest_sha256=MANIFEST, kind="syslog_jsonl")

    def test_private_receipt_is_idempotent_and_detects_tampering(self):
        reports = (self.syslog_report(), self.pcap_report())
        first, digest = save_private_diagnostic(reports, self.root)
        second, repeated = save_private_diagnostic(reports, self.root)
        self.assertEqual((first, digest), (second, repeated))
        payload = json.loads(first.read_bytes())
        self.assertFalse(payload["a_development_release"])
        self.assertEqual(payload["purpose"], "private_research_diagnostic_only")
        self.assertEqual(hashlib.sha256(first.read_bytes()).hexdigest(), digest)
        first.write_bytes(b"tampered synthetic receipt")
        with self.assertRaisesRegex(ValueError, "existing private diagnostic differs"):
            save_private_diagnostic(reports, self.root)

    def test_real_entrypoint_denies_missing_d017_manifest_before_raw_read(self):
        with self.assertRaises(ValueError):
            inspect_d017_o5(self.root / "private", self.root / "raw")


if __name__ == "__main__":
    unittest.main()
