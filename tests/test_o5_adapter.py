"""Only generated synthetic ZIP, Syslog and PCAP bytes are used here."""

import hashlib
import io
import json
import socket
import stat
import struct
import tempfile
import unittest
import warnings
import zipfile
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.o5_adapter import (
    O5AccessDenied, O5AdapterError, StagingBatch, stage_o5_archive,
)
from egis_soc.source_registry import CandidateSpec, SourceRegistry


NOW = datetime(2020, 1, 1, tzinfo=timezone.utc)


def archive(member: bytes, *, name: str = "fixture.jsonl", compression=zipfile.ZIP_DEFLATED):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as out:
        entry = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
        out.writestr(entry, member, compress_type=compression)
    return buffer.getvalue()


def sysmon_xml(event_id=3, *, provider="Linux-Sysmon", fields=None):
    if fields is None:
        fields = {"SourceIp": "192.0.2.10", "SourcePort": "1234",
                  "DestinationIp": "198.51.100.20", "DestinationPort": "443"}
    data = "".join(f'<Data Name="{key}">{value}</Data>' for key, value in fields.items())
    return (f'<Event><System><Provider Name="{provider}"/><EventID>{event_id}</EventID>'
            '<Channel>Linux-Sysmon/Operational</Channel><EventRecordID>7</EventRecordID>'
            f'</System><EventData>{data}</EventData></Event>')


def syslog_line(message=None, *, event_time="2020-01-01T10:00:00+07:00"):
    row = {"EventTime": event_time, "SyslogMessage": message if message is not None else sysmon_xml(),
           "Type": "Syslog", "SourceSystem": "Linux", "Facility": "user",
           "SyntheticUnknown": [None, True, 7, "value"]}
    return json.dumps(row, separators=(",", ":")).encode("utf-8") + b"\r\n"


def tcp_frame():
    ethernet = b"\x00" * 12 + b"\x08\x00"
    ipv4 = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 40, 1, 0, 64, 6, 0,
                       socket.inet_aton("192.0.2.10"), socket.inet_aton("198.51.100.20"))
    tcp = struct.pack("!HHIIHHHH", 1234, 443, 0, 0, 0x5000, 0, 0, 0)
    return ethernet + ipv4 + tcp


def pcap(packets, *, nano=False, endian="<", link_type=1):
    magic = ({("<", False): b"\xd4\xc3\xb2\xa1", (">", False): b"\xa1\xb2\xc3\xd4",
              ("<", True): b"\x4d\x3c\xb2\xa1", (">", True): b"\xa1\xb2\x3c\x4d"})[(endian, nano)]
    blob = magic + struct.pack(endian + "HHiIII", 2, 4, 0, 0, 65535, link_type)
    for packet, original, fraction in packets:
        blob += struct.pack(endian + "IIII", 1577836800, fraction, len(packet), original) + packet
    return blob


class O5AdapterTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.private = self.root / "private"
        self.private.mkdir()
        (self.private / "rights.txt").write_text("SYNTHETIC TEST RIGHTS", encoding="utf-8")
        self.raw = self.root / "raw"
        self.raw.mkdir()

    def registry(self, zip_bytes, *, candidate_id="SYN-O5", role="a_candidate",
                 environment="A", acquire=True):
        source_ref = f"homelab://synthetic/{candidate_id}"
        spec = CandidateSpec(candidate_id=candidate_id, source_kind="homelab",
                             source_reference=source_ref, artifact_reference=source_ref + "/zip",
                             upstream_revision="synthetic-fixture-v1",
                             license_status="identified", license_name="synthetic-test-license",
                             license_evidence_refs=("https://example.invalid/synthetic/license",),
                             environment_candidate=environment, provisional_role=role)
        registry = SourceRegistry().register(spec, actor="synthetic", at_utc=NOW)
        if not acquire or role == "metadata_reserved":
            return registry
        registry = registry.begin_rights_review(candidate_id, actor="synthetic", at_utc=NOW)
        registry = registry.approve_acquisition(
            candidate_id, private_root=self.private, evidence_ref="rights.txt",
            reviewer="synthetic", permission_scope="synthetic test",
            reviewed_at_utc=NOW, recorded_at_utc=NOW)
        (self.raw / "fixture.zip").write_bytes(zip_bytes)
        return registry.register_artifact(
            candidate_id, raw_root=self.raw, private_root=self.private,
            raw_ref="fixture.zip", custodian="synthetic", method="synthetic_fixture",
            acquired_at_utc=NOW, recorded_at_utc=NOW)

    def stage(self, member, *, kind="syslog_jsonl", name=None, zip_bytes=None, registry=None):
        name = name or ("fixture.jsonl" if kind == "syslog_jsonl" else "fixture.pcap")
        zip_bytes = zip_bytes if zip_bytes is not None else archive(member, name=name)
        registry = registry or self.registry(zip_bytes)
        return stage_o5_archive(zip_bytes, registry=registry, candidate_id="SYN-O5",
                                member_name=name, kind=kind)

    def test_valid_syslog_exact_bytes_offsets_and_types(self):
        first = syslog_line()
        second = syslog_line(sysmon_xml(1, fields={"Image": "synthetic", "ProcessGuid": "guid"}),
                             event_time="2020-01-01T03:00:01Z")
        batch = self.stage(first + second)
        self.assertEqual(len(batch.records), 2)
        self.assertTrue(all(item.accepted for item in batch.records))
        self.assertEqual([(x.locator.ordinal, x.locator.byte_offset, x.raw_bytes)
                          for x in batch.records], [(1, 0, first), (2, len(first), second)])
        self.assertEqual(batch.records[0].timestamp_original, "2020-01-01T10:00:00+07:00")
        self.assertEqual(batch.records[0].timestamp_utc, "2020-01-01T03:00:00+00:00")
        self.assertEqual(batch.records[0].sysmon.event_id_text, "3")
        self.assertEqual(batch.records[0].sysmon.event_record_id_text, "7")
        self.assertEqual(batch.records[0].sysmon.event_data[0], ("SourceIp", "192.0.2.10"))
        self.assertIn(("SyntheticUnknown", "list"), batch.records[0].outer_field_types)
        self.assertEqual(batch.records[0].locator.manifest_sha256, batch.manifest_sha256)
        self.assertEqual(batch.records[0].locator.member_sha256, hashlib.sha256(first + second).hexdigest())
        self.assertEqual(batch, self.stage(first + second))

    def test_escaped_xml_and_unescaped_ampersand_are_distinct(self):
        original = sysmon_xml(1, fields={"Image": "synthetic", "ProcessGuid": "guid"})
        escaped = original.replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
        accepted = self.stage(syslog_line(escaped)).records[0]
        self.assertTrue(accepted.accepted)
        self.assertTrue(accepted.sysmon.escaped_outer_xml)
        self.assertEqual(accepted.sysmon.xml_original, escaped)
        bad = self.stage(syslog_line(original.replace("synthetic", "synthetic&&fixture"))).records[0]
        self.assertEqual(bad.quarantine_reason, "malformed_xml_unescaped_ampersand")
        self.assertIn(b"synthetic&&fixture", bad.raw_bytes)

    def test_structural_format_quarantine(self):
        cases = [
            (b'{"EventTime":', "malformed_json"),
            (b'{"EventTime":"x","EventTime":"y"}', "duplicate_json_key"),
            (b"\xff\n", "invalid_utf8"),
            (syslog_line("plain synthetic syslog"), "non_sysmon_message"),
            (syslog_line("<Other/>"), "non_sysmon_message"),
            (syslog_line().replace(b'"Type":"Syslog"', b'"Type":"Other"'), "unsupported_outer_source"),
            (syslog_line("<Event><System>"), "incomplete_xml"),
            (syslog_line(sysmon_xml(provider="Other")), "non_sysmon_message"),
            (syslog_line(sysmon_xml(event_id=99)), "unsupported_sysmon_event_id"),
            (syslog_line(sysmon_xml().replace("DestinationIp", "Wrong")), "missing_sysmon_fields"),
            (syslog_line("<!DOCTYPE Event><Event/>"), "unsafe_xml_declaration"),
        ]
        for raw, expected in cases:
            with self.subTest(reason=expected):
                result = self.stage(raw).records[0]
                self.assertEqual(result.quarantine_reason, expected)
                self.assertEqual(result.raw_bytes, raw)
                self.assertEqual(result.locator.raw_sha256, hashlib.sha256(raw).hexdigest())

    def test_timestamp_must_be_explicit_and_valid(self):
        for value in ("2020-01-01T03:00:00", "2020-13-01T03:00:00+00:00", "unknown"):
            with self.subTest(value=value):
                result = self.stage(syslog_line(event_time=value)).records[0]
                self.assertEqual(result.quarantine_reason, "invalid_timestamp")
                self.assertEqual(result.timestamp_original, value)
                self.assertIsNone(result.timestamp_utc)

    def test_pcap_metadata_and_precise_timestamp(self):
        frame = tcp_frame()
        member = pcap([(frame, len(frame), 123456)])
        result = self.stage(member, kind="pcap").records[0]
        self.assertTrue(result.accepted)
        self.assertEqual(result.locator.byte_offset, 24)
        self.assertEqual(result.raw_bytes, member[24:])
        self.assertEqual(result.packet.packet_index, 1)
        self.assertEqual(result.packet.timestamp_precision, "microsecond")
        self.assertEqual(result.timestamp_utc, "2020-01-01T00:00:00.123456+00:00")
        self.assertEqual((result.packet.source_ip, result.packet.destination_ip,
                          result.packet.source_port, result.packet.destination_port),
                         ("192.0.2.10", "198.51.100.20", 1234, 443))
        self.assertFalse(result.packet.truncated)
        nanosecond = self.stage(pcap([(frame, 80, 123456789)], nano=True), kind="pcap").records[0]
        self.assertEqual(nanosecond.timestamp_utc, "2020-01-01T00:00:00.123456789+00:00")
        self.assertTrue(nanosecond.packet.truncated)
        big_endian = self.stage(pcap([(frame, len(frame), 7)], endian=">"), kind="pcap").records[0]
        self.assertEqual(big_endian.timestamp_utc, "2020-01-01T00:00:00.000007+00:00")

    def test_pcap_truncation_and_invalid_lengths(self):
        short = self.stage(pcap([(b"\x00" * 10, 54, 0)]), kind="pcap").records[0]
        self.assertEqual(short.quarantine_reason, "truncated_link_header")
        full = pcap([(tcp_frame(), len(tcp_frame()), 0)])
        incomplete = self.stage(full + b"partial", kind="pcap").records
        self.assertEqual(incomplete[1].quarantine_reason, "truncated_packet_record")
        self.assertEqual(incomplete[1].locator.byte_offset, len(full))
        unsafe = pcap([]) + struct.pack("<IIII", 1577836800, 0, 300000, 300000)
        with self.assertRaisesRegex(O5AdapterError, "unsafe_packet_length"):
            self.stage(unsafe, kind="pcap")
        bad_fraction = self.stage(pcap([(tcp_frame(), len(tcp_frame()), 1000000)]), kind="pcap").records[0]
        self.assertEqual(bad_fraction.quarantine_reason, "invalid_packet_timestamp")
        shifted_zone = bytearray(pcap([(tcp_frame(), len(tcp_frame()), 0)]))
        shifted_zone[8:12] = struct.pack("<i", 3600)
        with self.assertRaisesRegex(O5AdapterError, "unsupported_pcap_timezone"):
            self.stage(b"", kind="pcap", zip_bytes=archive(bytes(shifted_zone), name="fixture.pcap"))

    def test_central_zip_checks_and_unknown_link_type(self):
        member = b"synthetic crc marker"
        stored = archive(member, compression=zipfile.ZIP_STORED)
        location = stored.index(member)
        broken = stored[:location] + b"X" + stored[location + 1:]
        with self.assertRaisesRegex(O5AdapterError, "corrupt_zip"):
            self.stage(b"", zip_bytes=broken)
        unsupported = archive(syslog_line(), compression=zipfile.ZIP_BZIP2)
        with self.assertRaisesRegex(O5AdapterError, "unsupported_compression"):
            self.stage(b"", zip_bytes=unsupported)
        unknown_link = self.stage(pcap([(b"synthetic", 9, 0)], link_type=147), kind="pcap").records[0]
        self.assertTrue(unknown_link.accepted)
        self.assertEqual(unknown_link.packet.link_type, 147)
        self.assertIsNone(unknown_link.packet.source_ip)

    def test_zip_corruption_paths_symlink_and_size(self):
        good = archive(syslog_line())
        with self.assertRaisesRegex(O5AdapterError, "corrupt_zip"):
            self.stage(b"not a ZIP", zip_bytes=b"not a ZIP")
        with self.assertRaisesRegex(O5AdapterError, "source_artifact_mismatch"):
            self.stage(b"", zip_bytes=good[:-1], registry=self.registry(good))
        with self.assertRaisesRegex(O5AdapterError, "unsafe_member"):
            self.stage(b"", name="../fixture.jsonl", zip_bytes=archive(b"a", name="../fixture.jsonl"))
        with self.assertRaisesRegex(O5AdapterError, "unsafe_member"):
            self.stage(b"", name="a/./fixture.jsonl", zip_bytes=archive(b"a", name="a/./fixture.jsonl"))
        link = zipfile.ZipInfo("fixture.jsonl")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as out:
            out.writestr(link, b"target")
        with self.assertRaisesRegex(O5AdapterError, "unsafe_member"):
            self.stage(b"", zip_bytes=buffer.getvalue())
        with self.assertRaisesRegex(O5AdapterError, "record_size_limit"):
            self.stage(b"x" * 65537)

    def test_duplicate_references_and_manifest_consistency(self):
        batch = self.stage(syslog_line())
        with self.assertRaisesRegex(ValueError, "duplicate record reference"):
            replace(batch, records=(batch.records[0], batch.records[0]))
        bad = replace(batch.records[0], locator=replace(batch.records[0].locator,
                                                       manifest_sha256="0" * 64))
        with self.assertRaisesRegex(ValueError, "source provenance mismatch"):
            replace(batch, records=(bad,))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as out:
                out.writestr("fixture.jsonl", b"a")
                out.writestr("fixture.jsonl", b"b")
        with self.assertRaisesRegex(O5AdapterError, "duplicate_member"):
            self.stage(b"", zip_bytes=buffer.getvalue())

    def test_b_o1_pending_and_real_style_sources_denied_before_zip_parse(self):
        invalid_archive = b"not a ZIP"
        for candidate_id, role, environment, acquire in (
            ("SYN-B", "b_reserved", "B", True),
            ("SYN-O1", "metadata_reserved", "unknown", False),
            ("SYN-PENDING", "a_candidate", "A", False),
            ("O5-JNDI-SYSMON", "a_candidate", "A", True),
        ):
            with self.subTest(candidate_id=candidate_id):
                registry = self.registry(invalid_archive, candidate_id=candidate_id,
                                         role=role, environment=environment, acquire=acquire)
                with self.assertRaises(O5AccessDenied):
                    stage_o5_archive(invalid_archive, registry=registry,
                                     candidate_id=candidate_id, member_name="fixture.jsonl",
                                     kind="syslog_jsonl")


if __name__ == "__main__":
    unittest.main()
