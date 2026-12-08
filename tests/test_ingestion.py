"""Offline synthetic Windows JSONL ingestion; no real source or held-out data."""

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.ingestion import (
    JsonlRecord, RecordContext, XmlRecord, ingest_jsonl_lines,
    ingest_splunk_jsonl_lines, ingest_xml_records,
)
from egis_soc.schemas import EvidenceEvent
from egis_soc.public_xml_boundary_preview import preview_direct_xml_lines
from egis_soc.source_registry import CandidateSpec, SourceRegistry


SYNTHETIC_TIME = datetime(2020, 1, 1, tzinfo=timezone.utc)


def security_event(**changes):
    values = {
        "provider": "Microsoft-Windows-Security-Auditing",
        "channel": "Security",
        "event_id": 4624,
        "time_created": "2026-10-19T10:00:00+07:00",
        "computer": "WS-SYN",
        "event_record_id": 101,
        "event_data": {"TargetUserName": "acct-syn", "LogonType": 3,
                       "IpAddress": None},
    }
    return values | changes


def sysmon_event(**changes):
    values = {
        "provider": "Microsoft-Windows-Sysmon",
        "channel": "Microsoft-Windows-Sysmon/Operational",
        "event_id": 1,
        "time_created": "2026-10-19T03:01:00Z",
        "computer": "WS-SYN",
        "event_record_id": "202",
        "event_data": {"Image": "C:\\Synthetic\\demo.exe", "ProcessGuid": "SYN-GUID",
                       "ParentImage": None},
    }
    return values | changes


def xml_event(record_id="202", time="2026-10-19T10:01:00+07:00", *,
              data='<Data Name="Image">C:\\Synthetic\\demo.exe</Data>'):
    return (f'<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">'
            f'<System><Provider Name="Microsoft-Windows-Sysmon"/>'
            f'<EventID>1</EventID><TimeCreated SystemTime="{time}"/>'
            f'<EventRecordID>{record_id}</EventRecordID>'
            f'<Channel>Microsoft-Windows-Sysmon/Operational</Channel>'
            f'<Computer>WS-SYN</Computer></System><EventData>{data}</EventData></Event>')


class IngestionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.private = self.root / "private"
        self.private.mkdir()
        (self.private / "rights.txt").write_text("SYNTHETIC TEST PERMISSION ONLY", encoding="utf-8")
        self.raw = self.root / "raw"
        self.raw.mkdir()
        (self.raw / "fixture.jsonl").write_bytes(b"synthetic fixture only\n")
        self.source = self.make_source("SYN-A", "a_candidate", "A")

    def make_source(self, candidate_id, role, environment):
        spec = CandidateSpec(
            candidate_id=candidate_id,
            source_kind="homelab",
            source_reference=f"homelab://synthetic/{candidate_id}",
            artifact_reference=f"homelab://synthetic/{candidate_id}/fixture",
            upstream_revision="synthetic-test-revision",
            license_status="identified",
            license_name="synthetic-test-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            environment_candidate=environment,
            provisional_role=role,
            scenario_family="synthetic-process-or-auth",
        )
        registry = SourceRegistry().register(spec, actor="synthetic", at_utc=SYNTHETIC_TIME)
        if role == "metadata_reserved":
            return registry.get(candidate_id)
        registry = registry.begin_rights_review(candidate_id, actor="synthetic", at_utc=SYNTHETIC_TIME)
        registry = registry.approve_acquisition(
            candidate_id, private_root=self.private, evidence_ref="rights.txt",
            reviewer="synthetic", permission_scope="synthetic test only",
            reviewed_at_utc=SYNTHETIC_TIME, recorded_at_utc=SYNTHETIC_TIME,
        )
        registry = registry.register_artifact(
            candidate_id, raw_root=self.raw, private_root=self.private,
            raw_ref="fixture.jsonl", custodian="synthetic", method="synthetic_fixture",
            acquired_at_utc=SYNTHETIC_TIME, recorded_at_utc=SYNTHETIC_TIME,
        )
        return registry.get(candidate_id)

    def item(self, data=None, *, raw=None, evidence_id="E-SYN-1", **context_changes):
        if raw is None:
            raw = (json.dumps(data if data is not None else security_event(),
                              ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        context = RecordContext(
            candidate_id="SYN-A", evidence_id=evidence_id, incident_id="INC-SYN",
            tenant_id="TENANT-SYN", raw_message_ref="synthetic-raw-ref-1",
            sha256=hashlib.sha256(raw).hexdigest(), acquisition_method="synthetic_fixture",
        )
        return JsonlRecord(raw, replace(context, **context_changes))

    def xml_item(self, *, raw=None, evidence_id="SYN-XML-1", **context_changes):
        raw = raw if raw is not None else xml_event().encode() + b"\r\n"
        context = RecordContext(
            candidate_id="SYN-A", evidence_id=evidence_id, incident_id="INC-SYN",
            tenant_id="TENANT-SYN", raw_message_ref="synthetic-xml/1-0.xml",
            sha256=hashlib.sha256(raw).hexdigest(), acquisition_method="synthetic_fixture",
        )
        return XmlRecord(raw, replace(context, **context_changes))

    def test_xml_semantic_projection_preserves_bytes_and_utc(self):
        item = self.xml_item()
        result = ingest_xml_records((item,), source_record=self.source)
        self.assertEqual(result.quarantined, ())
        event = result.accepted[0].event
        self.assertEqual(event.provenance.raw_message, item.raw_bytes.decode("utf-8"))
        self.assertEqual(event.provenance.sha256, hashlib.sha256(item.raw_bytes).hexdigest())
        self.assertEqual(event.provenance.raw_message_ref, item.context.raw_message_ref)
        self.assertEqual(event.provenance.timestamp_utc.isoformat(), "2026-10-19T03:01:00+00:00")
        self.assertEqual(event.normalized_fields["process_name"], "C:\\Synthetic\\demo.exe")
        self.assertEqual(event.normalized_fields["event_record_id"], "202")
        self.assertIsNone(event.normalized_fields["outcome"])

    def test_xml_bad_structure_time_encoding_and_repeated_data_quarantine(self):
        base = xml_event()
        cases = (
            (base.replace("<EventID>1</EventID>", ""), "unsupported_xml"),
            (xml_event(record_id="9" * 5000), "unsupported_xml"),
            (xml_event(time="2026-10-19T10:01:00"), "invalid_timestamp"),
            (xml_event(time="2026-10-19"), "invalid_timestamp"),
            (xml_event(time="2026-10-19T10:01:00.1234567890Z"), "invalid_timestamp"),
            (base.replace("</Event>", ""), "malformed_xml"),
            ('<!DOCTYPE Event [<!ENTITY x "y">]>' + base, "unsafe_xml"),
            (base.replace('<Data Name="Image">', '<Data Name="Image"><Nested/>'), "unsupported_xml"),
            (xml_event(data='<Data Name="Image">a</Data><Data Name="Image">b</Data>'),
             "unsupported_xml"),
            (base.replace("Microsoft-Windows-Sysmon", "Untrusted-Provider"), "unsupported_xml"),
            (base.replace("<EventData>", "unexpected<EventData>"), "unsupported_xml"),
            ('<?xml version="1.0" encoding="ISO-8859-1"?>' + base, "unsafe_xml"),
        )
        for raw, reason in cases:
            with self.subTest(reason=reason, raw=raw[:45]):
                result = ingest_xml_records((self.xml_item(raw=raw.encode()),),
                                            source_record=self.source)
                self.assertEqual(result.quarantined[0].reason_code, reason)
        for raw, reason in ((base.encode("utf-16"), "unsupported_xml"),
                            (base.encode() + b"\xff", "unsupported_xml"),
                            (base.encode() + b"\n" + base.encode(), "unsupported_xml")):
            with self.subTest(reason=reason):
                result = ingest_xml_records((self.xml_item(raw=raw),), source_record=self.source)
                self.assertEqual(result.quarantined[0].reason_code, reason)

    def test_xml_duplicate_source_identity_and_context_fail_closed(self):
        first = self.xml_item()
        repeat = self.xml_item(evidence_id="SYN-XML-2")
        result = ingest_xml_records((first, repeat), source_record=self.source)
        self.assertEqual(len(result.accepted), 1)
        self.assertEqual(result.quarantined[0].reason_code, "duplicate_source_record_id")
        wrong = self.xml_item(candidate_id="SYN-OTHER")
        self.assertEqual(ingest_xml_records((wrong,), source_record=self.source)
                         .quarantined[0].reason_code, "source_context_mismatch")

    def test_xml_nine_digit_time_keeps_original_precision(self):
        raw = xml_event(time="2026-10-19T10:01:00.123456789+07:00").encode() + b"\r\n"
        result = ingest_xml_records((self.xml_item(raw=raw),), source_record=self.source)
        self.assertEqual(result.quarantined, ())
        event = result.accepted[0].event
        self.assertEqual(event.provenance.timestamp_utc.isoformat(),
                         "2026-10-19T03:01:00.123456+00:00")
        self.assertEqual(event.normalized_fields["event_time_original"],
                         "2026-10-19T10:01:00.123456789+07:00")
        self.assertEqual(event.normalized_fields["event_time_precision_digits"], 9)
        self.assertEqual(event.provenance.sha256, hashlib.sha256(raw).hexdigest())

    def test_xml_utf8_bom_is_retained_in_provenance(self):
        raw = b"\xef\xbb\xbf" + xml_event().encode() + b"\n"
        result = ingest_xml_records((self.xml_item(raw=raw),), source_record=self.source)
        self.assertEqual(result.quarantined, ())
        self.assertEqual(result.accepted[0].event.provenance.raw_message,
                         raw.decode("utf-8"))

    def test_xml_preview_offsets_feed_exact_semantic_slices(self):
        first = xml_event("202").encode() + b"\n"
        second = xml_event("203", "2026-10-19T10:02:00+07:00").encode() + b"\r\n"
        artifact = first + second
        boundaries = preview_direct_xml_lines(artifact)
        records = []
        for boundary in boundaries:
            raw = artifact[boundary.byte_offset:boundary.byte_offset + boundary.byte_length]
            item = self.xml_item(raw=raw, evidence_id=f"SYN-XML-{boundary.ordinal}")
            locator = (f"synthetic-xml/{boundary.ordinal}-{boundary.byte_offset}-"
                       f"{boundary.byte_length}-{boundary.raw_sha256}.xml")
            records.append(XmlRecord(raw, replace(item.context, raw_message_ref=locator)))
        result = ingest_xml_records(tuple(records), source_record=self.source)
        self.assertEqual(result.quarantined, ())
        self.assertEqual([entry.event.provenance.raw_message_ref for entry in result.accepted],
                         [record.context.raw_message_ref for record in records])
        self.assertEqual([entry.event.provenance.sha256 for entry in result.accepted],
                         [boundary.raw_sha256 for boundary in boundaries])

    def test_valid_windows_security_event_and_utc_normalization(self):
        item = self.item()
        result = ingest_jsonl_lines((item,), source_record=self.source)
        self.assertEqual(result.total_input_count, 1)
        self.assertEqual(result.quarantined, ())
        self.assertEqual(result.accepted[0].input_index, 0)
        event = result.accepted[0].event
        self.assertIsInstance(event, EvidenceEvent)
        self.assertEqual(event.provenance.timestamp_utc.isoformat(), "2026-10-19T03:00:00+00:00")
        self.assertEqual(event.provenance.source, "Security")
        self.assertEqual(event.provenance.raw_message, item.raw_bytes.decode("utf-8"))
        self.assertEqual(event.provenance.raw_message_ref, "synthetic-raw-ref-1")
        self.assertEqual(event.normalized_fields["event_id"], 4624)
        self.assertIn("IpAddress", event.normalized_fields["event_data"])
        self.assertIsNone(event.normalized_fields["event_data"]["IpAddress"])
        self.assertEqual(event.normalized_fields["event_time_utc"], "2026-10-19T03:00:00+00:00")
        self.assertEqual((event.normalized_fields["event_provider"],
                          event.normalized_fields["event_code"],
                          event.normalized_fields["host"], event.normalized_fields["user"]),
                         ("Microsoft-Windows-Security-Auditing", 4624, "WS-SYN", "acct-syn"))
        self.assertIsNone(event.normalized_fields["outcome"])

    def test_valid_sysmon_event_preserves_original_fields(self):
        result = ingest_jsonl_lines((self.item(sysmon_event()),), source_record=self.source)
        self.assertEqual(result.quarantined, ())
        event = result.accepted[0].event
        self.assertEqual(event.provenance.timestamp_utc.isoformat(), "2026-10-19T03:01:00+00:00")
        self.assertEqual(event.normalized_fields["event_record_id"], "202")
        self.assertEqual(event.normalized_fields["event_data"]["ProcessGuid"], "SYN-GUID")
        self.assertIsNone(event.normalized_fields["event_data"]["ParentImage"])
        self.assertEqual(event.normalized_fields["process_name"], "C:\\Synthetic\\demo.exe")
        self.assertIsNone(event.normalized_fields["outcome"])

    def test_supported_splunk_export_jsonl_with_exact_outer_provenance(self):
        inner = json.dumps(security_event(), separators=(",", ":"))
        outer = {"result": {"_raw": inner, "_time": "2026-10-19T03:00:00Z",
                            "host": "WS-SYN", "source": "XmlWinEventLog:Security",
                            "sourcetype": "XmlWinEventLog", "EventCode": "4624",
                            "index": "synthetic-index", "UnknownOptional": None}}
        item = self.item(outer)
        batch = ingest_splunk_jsonl_lines((item,), source_record=self.source)
        self.assertEqual(batch.quarantined, ())
        event = batch.accepted[0].event
        self.assertEqual(event.provenance.sha256, hashlib.sha256(item.raw_bytes).hexdigest())
        self.assertEqual(event.provenance.raw_message, item.raw_bytes.decode())
        self.assertEqual(event.normalized_fields["source_format"], "splunk_export_jsonl_v1")
        self.assertEqual(event.normalized_fields["user"], "acct-syn")
        self.assertIsNone(event.normalized_fields["splunk_fields"]["UnknownOptional"])
        self.assertEqual(batch, ingest_splunk_jsonl_lines((item,), source_record=self.source))

    def test_splunk_profile_quarantines_mismatches_and_unsupported_raw(self):
        inner = json.dumps(security_event(), separators=(",", ":"))
        base = {"_raw": inner, "_time": "2026-10-19T03:00:00Z",
                "host": "WS-SYN", "source": "XmlWinEventLog:Security",
                "sourcetype": "XmlWinEventLog"}
        cases = (
            ({"_raw": "<Event/>"}, "malformed_json"),
            ({"host": "OTHER"}, "source_field_mismatch"),
            ({"_time": "2026-10-19T03:00:01Z"}, "timestamp_mismatch"),
            ({"sourcetype": "other"}, "unsupported_splunk_profile"),
            ({"EventCode": "4625"}, "source_field_mismatch"),
        )
        for change, expected in cases:
            with self.subTest(change=change):
                result = ingest_splunk_jsonl_lines(
                    (self.item({"result": base | change}),), source_record=self.source)
                self.assertEqual(result.accepted, ())
                self.assertEqual(result.quarantined[0].reason_code, expected)

    def test_missing_required_field_quarantines_without_fabrication(self):
        data = security_event()
        del data["computer"]
        result = ingest_jsonl_lines((self.item(data),), source_record=self.source)
        self.assertEqual(result.accepted, ())
        self.assertEqual((result.quarantined[0].reason_code, result.quarantined[0].field),
                         ("missing_field", "computer"))

    def test_invalid_naive_and_impossible_timestamps_quarantine(self):
        for timestamp in ("2026-10-19T10:00:00", "2026-13-19T10:00:00+00:00", 123):
            with self.subTest(timestamp=timestamp):
                result = ingest_jsonl_lines((self.item(security_event(time_created=timestamp)),),
                                            source_record=self.source)
                self.assertEqual(result.accepted, ())
                self.assertEqual(result.quarantined[0].reason_code, "invalid_timestamp")

    def test_malformed_utf8_duplicate_keys_and_nonfinite_json_quarantine(self):
        cases = (
            (b'{"provider":', "malformed_json"),
            (b"\xff\xfe", "invalid_utf8"),
            (b'{"x":1,"x":2}', "duplicate_json_key"),
            (b'{"event_data":{"x":1,"x":2}}', "duplicate_json_key"),
            (b'{"x":NaN}', "nonfinite_json"),
            (b"[]", "invalid_structure"),
        )
        for raw, expected in cases:
            with self.subTest(expected=expected):
                result = ingest_jsonl_lines((self.item(raw=raw),), source_record=self.source)
                self.assertEqual(result.accepted, ())
                self.assertEqual(result.quarantined[0].reason_code, expected)

    def test_overflowed_json_number_cannot_enter_w1_schema(self):
        raw = json.dumps(security_event(), separators=(",", ":")).replace(
            '"LogonType":3', '"LogonType":1e9999'
        ).encode("utf-8")
        result = ingest_jsonl_lines((self.item(raw=raw),), source_record=self.source)
        self.assertEqual(result.accepted, ())
        self.assertEqual(result.quarantined[0].reason_code, "schema_rejected")

    def test_invalid_source_fields_are_explicitly_quarantined(self):
        cases = (
            (security_event(event_id=True), "invalid_field"),
            (security_event(event_data=None), "invalid_field"),
            (security_event(provider="Other"), "unsupported_source"),
            (security_event(extra="unexpected"), "unsupported_field"),
        )
        for data, expected in cases:
            with self.subTest(expected=expected):
                result = ingest_jsonl_lines((self.item(data),), source_record=self.source)
                self.assertEqual(result.accepted, ())
                self.assertEqual(result.quarantined[0].reason_code, expected)

    def test_hash_and_provenance_mismatches_quarantine(self):
        item = self.item()
        cases = (
            (replace(item, context=replace(item.context, sha256="0" * 64)), "hash_mismatch"),
            (replace(item, context=replace(item.context, sha256="not-a-digest")), "invalid_provenance"),
            (replace(item, context=replace(item.context, candidate_id="OTHER")), "source_context_mismatch"),
            (replace(item, context=replace(item.context, acquisition_method="invented")),
             "source_context_mismatch"),
            (replace(item, context=replace(item.context, raw_message_ref="")), "schema_rejected"),
        )
        for case, expected in cases:
            with self.subTest(expected=expected):
                result = ingest_jsonl_lines((case,), source_record=self.source)
                self.assertEqual(result.accepted, ())
                self.assertEqual(result.quarantined[0].reason_code, expected)

    def test_batch_preserves_input_order_and_quarantine_relationship(self):
        first = self.item(evidence_id="E-SYN-1")
        second = self.item(security_event(event_id=0), evidence_id="E-SYN-2")
        third = self.item(sysmon_event(), evidence_id="E-SYN-3")
        originals = (first.raw_bytes, second.raw_bytes, third.raw_bytes)
        result = ingest_jsonl_lines((first, second, third), source_record=self.source)
        self.assertEqual([item.input_index for item in result.accepted], [0, 2])
        self.assertEqual([item.event.evidence_id for item in result.accepted], ["E-SYN-1", "E-SYN-3"])
        self.assertEqual((result.quarantined[0].input_index, result.quarantined[0].evidence_id),
                         (1, "E-SYN-2"))
        self.assertEqual((first.raw_bytes, second.raw_bytes, third.raw_bytes), originals)
        self.assertEqual(result, ingest_jsonl_lines((first, second, third), source_record=self.source))

    def test_duplicate_accepted_evidence_id_is_quarantined(self):
        first = self.item()
        second = self.item(sysmon_event())
        result = ingest_jsonl_lines((first, second), source_record=self.source)
        self.assertEqual(len(result.accepted), 1)
        self.assertEqual(result.quarantined[0].reason_code, "duplicate_evidence_id")

    def test_b_and_metadata_reserved_sources_are_rejected_before_parsing(self):
        b_source = self.make_source("SYN-B", "b_reserved", "B")
        o1_style = self.make_source("SYN-RESERVED", "metadata_reserved", "unknown")
        malformed = self.item(raw=b"not JSON")
        for source in (b_source, o1_style):
            with self.subTest(role=source.provisional_role):
                result = ingest_jsonl_lines((malformed,), source_record=source)
                self.assertEqual(result.accepted, ())
                self.assertEqual(result.quarantined[0].reason_code, "source_restricted")

    def test_unacquired_source_is_not_ingested(self):
        candidate = CandidateSpec(
            candidate_id="SYN-PENDING", source_kind="homelab",
            source_reference="homelab://synthetic/pending",
            upstream_revision="synthetic-test-revision",
            environment_candidate="A", provisional_role="a_candidate",
        )
        source = SourceRegistry().register(candidate, actor="synthetic", at_utc=SYNTHETIC_TIME)
        result = ingest_jsonl_lines((self.item(),), source_record=source.get("SYN-PENDING"))
        self.assertEqual(result.quarantined[0].reason_code, "source_not_acquired")

    def test_real_style_source_identity_cannot_enter_synthetic_adapter(self):
        source = self.make_source("REAL-STYLE", "a_candidate", "A")
        result = ingest_jsonl_lines((self.item(raw=b"not JSON"),), source_record=source)
        self.assertEqual(result.accepted, ())
        self.assertEqual(result.quarantined[0].reason_code, "source_restricted")

    def test_approved_w1_schema_round_trip(self):
        event = ingest_jsonl_lines((self.item(),), source_record=self.source).accepted[0].event
        restored = EvidenceEvent.model_validate_json(event.model_dump_json())
        self.assertEqual(restored, event)
        self.assertEqual(restored.tenant_id, "TENANT-SYN")
        self.assertEqual(restored.incident_id, "INC-SYN")

    def test_exact_crlf_bytes_are_preserved(self):
        data = json.dumps(security_event(), separators=(",", ":")).encode("utf-8") + b"\r\n"
        item = self.item(raw=data)
        event = ingest_jsonl_lines((item,), source_record=self.source).accepted[0].event
        self.assertTrue(event.provenance.raw_message.endswith("\r\n"))
        self.assertEqual(event.provenance.sha256, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    unittest.main()
