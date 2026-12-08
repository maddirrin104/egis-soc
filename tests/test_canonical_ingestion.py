"""Authorized synthetic source → canonical event/packet handoff tests."""

import hashlib
import io
import json
import socket
import struct
import tempfile
import unittest
import zipfile
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from egis_soc.canonical_ingestion import (
    CanonicalHandoff, CanonicalQuarantine, PacketHandoff,
    ScopedSourceRecord, SourceLineLocator, normalize_bound_o5_record,
    normalize_registered_line,
)
from egis_soc.evidence_store import SyntheticEvidenceStore
from egis_soc.ingestion import RecordContext
from egis_soc.integrity import canonical_bytes
from egis_soc.o5_adapter import O5AdapterError, stage_o5_archive
from egis_soc.o5_binding import SyntheticO5BindingBridge
from egis_soc.schemas import EvidenceEvent
from egis_soc.source_authorization import (
    SourceAuthorizationDecision, save_authorization_decision,
)
from egis_soc.source_registry import CandidateSpec, SourceRegistry, save_private_manifest


NOW = datetime(2020, 1, 1, tzinfo=timezone.utc)


def windows_line(*, event_id=4624, event_data=None):
    row = {
        "provider": "Microsoft-Windows-Security-Auditing", "channel": "Security",
        "event_id": event_id, "time_created": "2020-01-01T07:01:00+07:00",
        "computer": "SYN-HOST", "event_record_id": 42,
        "event_data": ({"TargetUserName": "SYN-USER", "IpAddress": "192.0.2.11",
                        "Optional": None} if event_data is None else event_data),
    }
    return (json.dumps(row, separators=(",", ":")) + "\r\n").encode()


def sysmon_line():
    row = {
        "provider": "Microsoft-Windows-Sysmon",
        "channel": "Microsoft-Windows-Sysmon/Operational",
        "event_id": 1, "time_created": "2020-01-01T00:02:00Z",
        "computer": "SYN-HOST", "event_record_id": "43",
        "event_data": {"Image": "C:\\Synthetic\\demo.exe",
                       "ProcessGuid": "SYN-GUID", "CommandLine": None},
    }
    return (json.dumps(row, separators=(",", ":")) + "\n").encode()


def splunk_line():
    inner = windows_line().decode().strip()
    result = {"_raw": inner, "_time": "2020-01-01T00:01:00Z",
              "host": "SYN-HOST", "source": "XmlWinEventLog:Security",
              "sourcetype": "XmlWinEventLog", "EventCode": "4624",
              "synthetic_optional": None}
    return (json.dumps({"result": result}, separators=(",", ":")) + "\n").encode()


def o5_line(*, xml=None, event_time="2020-01-01T07:01:00+07:00"):
    if xml is None:
        xml = ('<Event><System><Provider Name="Linux-Sysmon"/><EventID>1</EventID>'
               '<Channel>Linux-Sysmon/Operational</Channel><EventRecordID>7</EventRecordID>'
               '</System><EventData><Data Name="Image">/bin/synthetic</Data>'
               '<Data Name="ProcessGuid">SYN-GUID</Data>'
               '<Data Name="User">SYN-USER</Data></EventData></Event>')
    row = {"Type": "Syslog", "SourceSystem": "Linux", "Facility": "user",
           "EventTime": event_time, "HostName": "SYN-HOST",
           "SyslogMessage": xml, "UnknownOptional": None}
    return (json.dumps(row, separators=(",", ":")) + "\n").encode()


def zip_member(member: bytes, name: str) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as out:
        out.writestr(name, member)
    return stream.getvalue()


def pcap_member():
    frame = b"\x00" * 12 + b"\x08\x00"
    frame += struct.pack("!BBHHHBBH4s4s", 0x45, 0, 40, 1, 0, 64, 6, 0,
                         socket.inet_aton("192.0.2.10"), socket.inet_aton("198.51.100.20"))
    frame += struct.pack("!HHIIHHHH", 1234, 443, 0, 0, 0x5000, 0, 0, 0)
    return (b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 65535, 1)
            + struct.pack("<IIII", 1577836800, 123456, len(frame), len(frame)) + frame)


class CanonicalIngestionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source_private = self.root / "source-private"
        self.source_private.mkdir()
        (self.source_private / "rights").mkdir()
        self.source_raw = self.root / "source-raw"
        self.source_raw.mkdir()
        self.store = SyntheticEvidenceStore(raw_root=self.root / "snapshots",
                                            private_root=self.root / "evidence-private")
        self.addCleanup(self.store.close)
        self.bridge = SyntheticO5BindingBridge(self.store)

    def source(self, artifact: bytes, *, name="fixture.jsonl", candidate="SYN-A",
               role="a_candidate", authorize=True):
        (self.source_raw / name).write_bytes(artifact)
        source_ref = f"homelab://synthetic/{candidate}"
        spec = CandidateSpec(
            candidate_id=candidate, source_kind="homelab",
            source_reference=source_ref, artifact_reference=source_ref + "/artifact",
            upstream_revision="synthetic-revision", license_status="identified",
            license_name="synthetic-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            collection_id="SYN-COLLECTION", parent_dataset_id="SYN-DATASET",
            scenario_family="synthetic", environment_candidate=("A" if role == "a_candidate" else "B"),
            provisional_role=role,
        )
        registry = SourceRegistry().register(spec, actor="SYN-CUSTODIAN", at_utc=NOW)
        save_private_manifest(registry, self.source_private)
        registry = registry.begin_rights_review(candidate, actor="SYN-CUSTODIAN", at_utc=NOW)
        save_private_manifest(registry, self.source_private)
        (self.source_private / "rights" / "acquisition.txt").write_bytes(b"SYNTHETIC ACQUISITION")
        registry = registry.approve_acquisition(
            candidate, private_root=self.source_private,
            evidence_ref="rights/acquisition.txt", reviewer="SYN-CUSTODIAN",
            permission_scope="synthetic acquisition only",
            reviewed_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.source_private)
        registry = registry.register_artifact(
            candidate, raw_root=self.source_raw, private_root=self.source_private,
            raw_ref=name, custodian="SYN-CUSTODIAN", method="synthetic_fixture",
            acquired_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.source_private)
        head = "0" * 64
        if authorize and role == "a_candidate":
            evidence = {
                "approval": b"SYNTHETIC A APPROVAL ONLY",
                "a-rights": b"SYNTHETIC A RIGHTS ONLY",
                "lineage": b"SYNTHETIC COLLECTION REVIEW ONLY",
                "custody": b"SYNTHETIC PRIVACY AND CUSTODY ONLY",
            }
            for key, value in evidence.items():
                (self.source_private / "rights" / f"{key}.txt").write_bytes(value)
            source = registry.get(candidate)
            decision = SourceAuthorizationDecision(
                decision_id="SYN-A-DECISION", version=1, state="approved",
                candidate_id=candidate, source_manifest_sha256=registry.sha256,
                artifact_reference=source.artifact_reference,
                artifact_sha256=source.persisted_sha256,
                authorized_use="a_development_export", rights_scope="a_development",
                owner_id="SYN-OWNER", reviewer_id="SYN-REVIEWER",
                approval_reference="rights/approval.txt",
                approval_sha256=hashlib.sha256(evidence["approval"]).hexdigest(),
                rights_reference="rights/a-rights.txt",
                rights_sha256=hashlib.sha256(evidence["a-rights"]).hexdigest(),
                lineage_disposition="reviewed_for_a_pilot",
                lineage_reference="rights/lineage.txt",
                lineage_sha256=hashlib.sha256(evidence["lineage"]).hexdigest(),
                privacy_custody_reference="rights/custody.txt",
                privacy_custody_sha256=hashlib.sha256(evidence["custody"]).hexdigest(),
                privacy_custody_status="approved",
                decided_at_utc=NOW + timedelta(seconds=1),
            )
            save_authorization_decision(decision, self.source_private)
            head = decision.sha256
        return registry, head

    def scoped(self, registry, *, raw_sha, locator_ref, evidence_id="SYN-E-1",
               incident="SYN-INC", tenant="SYN-TENANT", candidate="SYN-A"):
        source = registry.get(candidate)
        review_time = NOW + timedelta(seconds=2)
        payload = {
            "candidate_id": candidate, "source_manifest_sha256": registry.sha256,
            "artifact_sha256": source.persisted_sha256, "raw_sha256": raw_sha,
            "locator_ref": locator_ref, "evidence_id": evidence_id,
            "incident_id": incident, "tenant_id": tenant,
            "collection_id": source.collection_id, "reviewer_id": "SYN-SCOPE-REVIEWER",
            "reviewed_at_utc": review_time.isoformat(),
        }
        content = canonical_bytes(payload)
        (self.source_private / "rights" / "scope.json").write_bytes(content)
        scope = ScopedSourceRecord(
            candidate, registry.sha256, source.persisted_sha256, raw_sha,
            locator_ref, evidence_id, incident, tenant, source.collection_id,
            "SYN-SCOPE-REVIEWER", "rights/scope.json",
            hashlib.sha256(content).hexdigest(), review_time,
        )
        context = RecordContext(
            candidate_id=candidate, evidence_id=evidence_id, incident_id=incident,
            tenant_id=tenant, raw_message_ref=locator_ref, sha256=raw_sha,
            acquisition_method="synthetic_fixture",
        )
        return scope, context

    def direct(self, source_bytes, *, source_format="windows_jsonl", authorize=True,
               candidate="SYN-A", role="a_candidate", ordinal=1):
        registry, head = self.source(source_bytes, candidate=candidate, role=role,
                                     authorize=authorize)
        lines = source_bytes.splitlines(keepends=True)
        raw = lines[ordinal - 1]
        locator = SourceLineLocator(ordinal, sum(map(len, lines[:ordinal - 1])),
                                    len(raw), hashlib.sha256(raw).hexdigest())
        ref = locator.snapshot_ref(candidate, registry.get(candidate).persisted_sha256)
        scope, context = self.scoped(registry, raw_sha=locator.raw_sha256,
                                     locator_ref=ref, candidate=candidate)
        return registry, head, locator, scope, context

    def normalize_direct(self, registry, head, locator, scope, context,
                         *, source_format="windows_jsonl"):
        return normalize_registered_line(
            registry=registry, candidate_id=context.candidate_id,
            locator=locator, scope=scope, context=context,
            source_format=source_format, source_private_root=self.source_private,
            source_raw_root=self.source_raw,
            trusted_authorization_sha256=head,
        )

    def staged_o5(self, member, *, kind="syslog_jsonl", candidate="SYN-O5",
                  name=None, authorize=True):
        name = name or ("fixture.jsonl" if kind == "syslog_jsonl" else "fixture.pcap")
        archive = zip_member(member, name)
        registry, head = self.source(archive, name="fixture.zip", candidate=candidate,
                                     authorize=authorize)
        batch = stage_o5_archive(archive, registry=registry, candidate_id=candidate,
                                 member_name=name, kind=kind)
        result = self.bridge.bind(batch, 0, binding_key="SYN-STAGE-1",
                                  source_private_root=self.source_private,
                                  source_raw_root=self.source_raw)
        self.assertIn(result.status, ("bound", "quarantined"))
        bound = self.bridge.verify("SYN-STAGE-1", source_private_root=self.source_private,
                                   source_raw_root=self.source_raw)
        scope, context = self.scoped(registry, raw_sha=bound.record_sha256,
                                     locator_ref=bound.snapshot_ref, candidate=candidate)
        return registry, head, batch.records[0], scope, context

    def normalize_o5(self, registry, head, staged, scope, context):
        return normalize_bound_o5_record(
            registry=registry, candidate_id=context.candidate_id,
            staged=staged, binding_key="SYN-STAGE-1", bridge=self.bridge,
            scope=scope, context=context,
            source_private_root=self.source_private, source_raw_root=self.source_raw,
            trusted_authorization_sha256=head,
        )

    def test_windows_registered_line_to_w1_and_existing_evidence_store(self):
        first = windows_line(event_id=4625)
        second = windows_line()
        registry, head, locator, scope, context = self.direct(first + second, ordinal=2)
        handoff = self.normalize_direct(registry, head, locator, scope, context)
        self.assertIsInstance(handoff, CanonicalHandoff)
        self.assertIsInstance(handoff.event, EvidenceEvent)
        self.assertEqual((handoff.ordinal, handoff.byte_offset, handoff.raw_bytes),
                         (2, len(first), second))
        self.assertEqual(handoff.event.provenance.sha256, hashlib.sha256(second).hexdigest())
        self.assertEqual(handoff.event.normalized_fields["host"], "SYN-HOST")
        self.assertEqual(handoff.event.normalized_fields["user"], "SYN-USER")
        self.assertEqual(handoff.event.normalized_fields["source_ip"], "192.0.2.11")
        self.assertIsNone(handoff.event.normalized_fields["event_data"]["Optional"])
        self.assertIsNone(handoff.event.normalized_fields["outcome"])
        self.assertEqual(handoff.store_state, "windows_store_compatible")
        stored = self.store.register(
            handoff.raw_bytes, context, source_registry=registry,
            source_raw_root=self.source_raw, source_private_root=self.source_private,
        )
        self.assertEqual(stored.status, "accepted")
        self.assertEqual(stored.event, handoff.event)
        self.assertEqual(self.store.register(
            handoff.raw_bytes, context, source_registry=registry,
            source_raw_root=self.source_raw, source_private_root=self.source_private,
        ).status, "already_registered")
        self.assertEqual(self.store.verify(
            context.evidence_id, tenant_id=context.tenant_id,
            incident_id=context.incident_id, source_registry=registry,
            source_raw_root=self.source_raw,
            source_private_root=self.source_private,
        ), handoff.event)

    def test_sysmon_registered_line_preserves_process_and_missing_optional(self):
        args = self.direct(sysmon_line())
        handoff = self.normalize_direct(*args)
        self.assertIsInstance(handoff, CanonicalHandoff)
        self.assertEqual(handoff.event.normalized_fields["event_code"], 1)
        self.assertEqual(handoff.event.normalized_fields["process_name"],
                         "C:\\Synthetic\\demo.exe")
        self.assertIsNone(handoff.event.normalized_fields["command_line"])
        self.assertIsNone(handoff.event.normalized_fields["outcome"])

    def test_invalid_optional_port_remains_unknown_without_changing_raw_field(self):
        raw = windows_line(event_data={"SourcePort": "99999", "DestinationPort": "443"})
        handoff = self.normalize_direct(*self.direct(raw))
        self.assertIsInstance(handoff, CanonicalHandoff)
        self.assertIsNone(handoff.event.normalized_fields["source_port"])
        self.assertEqual(handoff.event.normalized_fields["dest_port"], 443)
        self.assertEqual(handoff.event.normalized_fields["event_data"]["SourcePort"], "99999")

    def test_splunk_export_is_canonical_but_requires_w2_03_binding(self):
        raw = splunk_line()
        args = self.direct(raw)
        result = self.normalize_direct(*args, source_format="splunk_export_jsonl")
        self.assertIsInstance(result, CanonicalHandoff)
        self.assertEqual(result.event.provenance.raw_message, raw.decode())
        self.assertEqual(result.event.normalized_fields["source_format"],
                         "splunk_export_jsonl_v1")
        self.assertEqual(result.event.normalized_fields["splunk_fields"]["synthetic_optional"], None)
        self.assertEqual(result.store_state, "pending_w2_03_binding")
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_o5_syslog_xml_to_w1_handoff_without_accepted_store_promotion(self):
        registry, head, staged, scope, context = self.staged_o5(o5_line())
        result = self.normalize_o5(registry, head, staged, scope, context)
        self.assertIsInstance(result, CanonicalHandoff)
        self.assertEqual(result.event.provenance.timestamp_utc.isoformat(),
                         "2020-01-01T00:01:00+00:00")
        self.assertEqual(result.timestamp_original, "2020-01-01T07:01:00+07:00")
        self.assertEqual(result.event.normalized_fields["event_provider"], "Linux-Sysmon")
        self.assertEqual(result.event.normalized_fields["event_code"], 1)
        self.assertEqual(result.event.normalized_fields["process_name"], "/bin/synthetic")
        self.assertEqual(result.event.normalized_fields["host"], "SYN-HOST")
        self.assertEqual(result.event.normalized_fields["user"], "SYN-USER")
        self.assertIsNone(result.event.normalized_fields["outcome"])
        self.assertEqual(result.event.normalized_fields["syslog_outer_fields"]["UnknownOptional"], None)
        self.assertEqual(result.event.provenance.raw_message_ref, result.locator_ref)
        self.assertEqual((self.store.raw_root / result.locator_ref).read_bytes(), staged.raw_bytes)
        self.assertEqual(result.store_state, "pending_w2_03_binding")
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)
        self.assertEqual(result, self.normalize_o5(registry, head, staged, scope, context))

    def test_o5_network_fields_are_observed_without_packet_inference(self):
        xml = ('<Event><System><Provider Name="Linux-Sysmon"/><EventID>3</EventID>'
               '<Channel>Linux-Sysmon/Operational</Channel><EventRecordID>8</EventRecordID>'
               '</System><EventData><Data Name="SourceIp">192.0.2.10</Data>'
               '<Data Name="SourcePort">1234</Data>'
               '<Data Name="DestinationIp">198.51.100.20</Data>'
               '<Data Name="DestinationPort">443</Data></EventData></Event>')
        registry, head, staged, scope, context = self.staged_o5(o5_line(xml=xml))
        handoff = self.normalize_o5(registry, head, staged, scope, context)
        self.assertIsInstance(handoff, CanonicalHandoff)
        self.assertEqual((handoff.event.normalized_fields["source_ip"],
                          handoff.event.normalized_fields["dest_ip"]),
                         ("192.0.2.10", "198.51.100.20"))
        self.assertEqual((handoff.event.normalized_fields["source_port"],
                          handoff.event.normalized_fields["dest_port"]),
                         (1234, 443))
        self.assertIsNone(handoff.event.normalized_fields["outcome"])

    def test_pcap_retains_verified_packet_metadata_without_w1_event(self):
        registry, head, staged, scope, context = self.staged_o5(
            pcap_member(), kind="pcap")
        result = self.normalize_o5(registry, head, staged, scope, context)
        self.assertIsInstance(result, PacketHandoff)
        self.assertEqual(result.status, "staged_metadata_only")
        self.assertEqual((result.packet.source_ip, result.packet.destination_ip),
                         ("192.0.2.10", "198.51.100.20"))
        self.assertEqual(result.byte_offset, 24)
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_malformed_json_quarantine_preserves_locator(self):
        raw = b'{"provider":\n'
        args = self.direct(raw)
        rejected = self.normalize_direct(*args)
        self.assertIsInstance(rejected, CanonicalQuarantine)
        self.assertEqual(rejected.reason_code, "malformed_json")
        self.assertEqual(rejected.raw_sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_malformed_o5_xml_is_not_promoted(self):
        bad = o5_line(xml="<Event><System>")
        registry, head, staged, scope, context = self.staged_o5(bad)
        result = self.normalize_o5(registry, head, staged, scope, context)
        self.assertIsInstance(result, CanonicalQuarantine)
        self.assertEqual(result.reason_code, "incomplete_xml")
        self.assertEqual(result.raw_sha256, hashlib.sha256(bad).hexdigest())
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_missing_a_authorization_rejects_before_normalization(self):
        registry, head, locator, scope, context = self.direct(
            windows_line(), authorize=False)
        with self.assertRaises((ValueError, PermissionError)):
            self.normalize_direct(registry, head, locator, scope, context)

    def test_artifact_and_exact_line_mismatches_fail_closed(self):
        registry, head, locator, scope, context = self.direct(windows_line())
        (self.source_raw / "fixture.jsonl").write_bytes(b"changed source")
        with self.assertRaises(ValueError):
            self.normalize_direct(registry, head, locator, scope, context)

    def test_scope_cross_incident_tenant_and_raw_reference_denied(self):
        registry, head, locator, scope, context = self.direct(windows_line())
        for altered in (
            replace(context, incident_id="OTHER-INC"),
            replace(context, tenant_id="OTHER-TENANT"),
            replace(context, raw_message_ref="other/ref.jsonl"),
        ):
            with self.subTest(altered=altered), self.assertRaises(PermissionError):
                self.normalize_direct(registry, head, locator, scope, altered)

    def test_o5_member_or_parser_substitution_is_rejected(self):
        registry, head, staged, scope, context = self.staged_o5(o5_line())
        forged = replace(staged, locator=replace(staged.locator, member_sha256="0" * 64))
        with self.assertRaises(ValueError):
            self.normalize_o5(registry, head, forged, scope, context)

    def test_b_reserved_and_real_style_source_never_enter_synthetic_path(self):
        registry, head, locator, scope, context = self.direct(
            windows_line(), candidate="SYN-B", role="b_reserved", authorize=False)
        with self.assertRaises(PermissionError):
            self.normalize_direct(registry, head, locator, scope, context)
        real_style = self.direct(windows_line(), candidate="O5-JNDI-SYSMON",
                                 authorize=False)
        with self.assertRaises(PermissionError):
            self.normalize_direct(*real_style)

    def test_unsafe_zip_member_is_rejected_before_binding(self):
        archive = zip_member(o5_line(), "../escape.jsonl")
        registry, _head = self.source(archive, name="fixture.zip", candidate="SYN-O5")
        with self.assertRaises(O5AdapterError):
            stage_o5_archive(archive, registry=registry, candidate_id="SYN-O5",
                             member_name="../escape.jsonl", kind="syslog_jsonl")


if __name__ == "__main__":
    unittest.main()
