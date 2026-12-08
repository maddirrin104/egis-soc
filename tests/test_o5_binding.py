"""Synthetic source ZIP → member → record → W2-03 staging snapshot tests."""

import hashlib
import io
import json
import struct
import tempfile
import unittest
import zipfile
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.evidence_store import SyntheticEvidenceStore
from egis_soc.o5_adapter import O5AdapterError, stage_o5_archive
from egis_soc.o5_binding import BindingIntegrityError, SyntheticO5BindingBridge
from egis_soc.source_registry import CandidateSpec, SourceRegistry, save_private_manifest


NOW = datetime(2020, 1, 1, tzinfo=timezone.utc)


def zip_bytes(member: bytes, name="synthetic.jsonl") -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as target:
        target.writestr(name, member)
    return output.getvalue()


def line(*, bad_xml=False, end=b"\n") -> bytes:
    xml = ('<Event><System><Provider Name="Linux-Sysmon"/><EventID>3</EventID>'
           '<Channel>Linux-Sysmon/Operational</Channel><EventRecordID>7</EventRecordID>'
           '</System><EventData><Data Name="SourceIp">192.0.2.1</Data>'
           '<Data Name="SourcePort">1234</Data><Data Name="DestinationIp">198.51.100.2</Data>'
           '<Data Name="DestinationPort">443</Data></EventData></Event>')
    if bad_xml:
        xml = xml.replace("192.0.2.1", "192.0.2.1&&synthetic")
    return json.dumps({"Type": "Syslog", "SourceSystem": "Linux",
                       "EventTime": "2020-01-01T00:00:00+00:00",
                       "SyslogMessage": xml}, separators=(",", ":")).encode() + end


def pcap_member() -> bytes:
    frame = b"\x00" * 12 + b"\x08\x06" + b"\x00" * 28  # Synthetic ARP frame.
    return (b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 65535, 1)
            + struct.pack("<IIII", 1577836800, 123456, len(frame), len(frame)) + frame)


class O5BindingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source_private = self.root / "source-private"
        self.source_private.mkdir()
        (self.source_private / "rights.txt").write_text("SYNTHETIC RIGHTS ONLY", encoding="utf-8")
        self.source_raw = self.root / "source-raw"
        self.source_raw.mkdir()
        self.store = SyntheticEvidenceStore(raw_root=self.root / "snapshot-raw",
                                            private_root=self.root / "snapshot-private")
        self.addCleanup(self.store.close)
        self.bridge = SyntheticO5BindingBridge(self.store)

    def prepare(self, member=None, *, name="synthetic.jsonl", candidate="SYN-O5",
                role="a_candidate", environment="A", acquire=True,
                private_root=None, raw_root=None, archive_override=None):
        member = line() if member is None else member
        archive = zip_bytes(member, name) if archive_override is None else archive_override
        private_root = private_root or self.source_private
        raw_root = raw_root or self.source_raw
        private_root.mkdir(parents=True, exist_ok=True)
        raw_root.mkdir(parents=True, exist_ok=True)
        (private_root / "rights.txt").write_text("SYNTHETIC RIGHTS ONLY", encoding="utf-8")
        ref = f"homelab://synthetic/{candidate}"
        spec = CandidateSpec(candidate_id=candidate, source_kind="homelab",
                             source_reference=ref, artifact_reference=ref + "/zip",
                             upstream_revision="synthetic-revision", license_status="identified",
                             license_name="synthetic-license",
                             license_evidence_refs=("https://example.invalid/synthetic/license",),
                             environment_candidate=environment, provisional_role=role)
        registry = SourceRegistry().register(spec, actor="synthetic", at_utc=NOW)
        save_private_manifest(registry, private_root)
        if acquire and role != "metadata_reserved":
            registry = registry.begin_rights_review(candidate, actor="synthetic", at_utc=NOW)
            save_private_manifest(registry, private_root)
            registry = registry.approve_acquisition(
                candidate, private_root=private_root, evidence_ref="rights.txt",
                reviewer="synthetic", permission_scope="synthetic test only",
                reviewed_at_utc=NOW, recorded_at_utc=NOW)
            save_private_manifest(registry, private_root)
            (raw_root / "fixture.zip").write_bytes(archive)
            registry = registry.register_artifact(
                candidate, raw_root=raw_root, private_root=private_root,
                raw_ref="fixture.zip", custodian="synthetic", method="synthetic_fixture",
                acquired_at_utc=NOW, recorded_at_utc=NOW)
            save_private_manifest(registry, private_root)
        return registry, archive

    def stage(self, registry, archive, *, candidate="SYN-O5", name="synthetic.jsonl", kind="syslog_jsonl"):
        return stage_o5_archive(archive, registry=registry, candidate_id=candidate,
                                member_name=name, kind=kind)

    def bind(self, batch, index=0, *, key="SYN-STAGE-1"):
        return self.bridge.bind(batch, index, binding_key=key,
                                source_private_root=self.source_private,
                                source_raw_root=self.source_raw)

    def verify(self, key="SYN-STAGE-1"):
        return self.bridge.verify(key, source_private_root=self.source_private,
                                  source_raw_root=self.source_raw)

    def forge_batch(self, batch, *, candidate=None, manifest=None, archive_sha=None,
                    member_name=None, member_sha=None):
        candidate = candidate or batch.candidate_id
        manifest = manifest or batch.manifest_sha256
        archive_sha = archive_sha or batch.archive_sha256
        member_name = member_name or batch.member_name
        member_sha = member_sha or batch.member_sha256
        original = batch.records[0]
        locator = replace(original.locator, candidate_id=candidate,
                          manifest_sha256=manifest, archive_sha256=archive_sha,
                          member_name=member_name, member_sha256=member_sha,
                          raw_ref=(f"zip-sha256:{archive_sha}:{member_sha}:"
                                   f"{original.locator.byte_offset}:{original.locator.byte_length}"))
        return replace(batch, candidate_id=candidate, manifest_sha256=manifest,
                       archive_sha256=archive_sha, member_name=member_name,
                       member_sha256=member_sha,
                       records=(replace(original, locator=locator),))

    def test_valid_jsonl_binding_and_byte_exact_reconstruction(self):
        member = line(end=b"\r\n") + line(end=b"\n")
        registry, archive = self.prepare(member)
        batch = self.stage(registry, archive)
        self.assertEqual(self.bind(batch).status, "bound")
        self.assertEqual(self.bind(batch, 1, key="SYN-STAGE-2").status, "bound")
        first = self.verify()
        second = self.verify("SYN-STAGE-2")
        self.assertTrue(first.accepted_for_staging)
        self.assertEqual(first.raw_bytes, member[:len(line(end=b"\r\n"))])
        self.assertEqual(second.raw_bytes, member[len(first.raw_bytes):])
        self.assertEqual((first.member_offset, second.member_offset), (0, len(first.raw_bytes)))
        self.assertEqual(first.record_sha256, hashlib.sha256(first.raw_bytes).hexdigest())
        self.assertEqual(first.member_sha256, hashlib.sha256(member).hexdigest())
        self.assertEqual(first.archive_sha256, hashlib.sha256(archive).hexdigest())
        self.assertEqual(first.archive_length, len(archive))
        self.assertEqual(first.member_length, len(member))
        self.assertEqual(first.manifest_sha256, registry.sha256)
        self.assertEqual(self.bind(batch).status, "already_bound")
        self.assertEqual((self.store.raw_root / first.snapshot_ref).read_bytes(), first.raw_bytes)
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_pcap_packet_record_includes_header_and_capture(self):
        member = pcap_member()
        registry, archive = self.prepare(member, name="synthetic.pcap")
        batch = self.stage(registry, archive, name="synthetic.pcap", kind="pcap")
        self.assertEqual(self.bind(batch).status, "bound")
        snapshot = self.verify()
        self.assertEqual(snapshot.kind, "pcap")
        self.assertEqual(snapshot.member_offset, 24)
        self.assertEqual(snapshot.record_length, 16 + 42)
        self.assertEqual(snapshot.raw_bytes, member[24:])
        self.assertEqual(snapshot.ordinal, 1)

    def test_binding_survives_private_store_reopen(self):
        registry, archive = self.prepare()
        batch = self.stage(registry, archive)
        first = self.bind(batch)
        self.assertEqual(first.status, "bound")
        before = self.verify()
        self.store.close()
        self.store = SyntheticEvidenceStore(raw_root=self.root / "snapshot-raw",
                                            private_root=self.root / "snapshot-private")
        self.addCleanup(self.store.close)
        self.bridge = SyntheticO5BindingBridge(self.store)
        self.assertEqual(self.bind(batch).status, "already_bound")
        self.assertEqual(self.verify(), before)

    def test_parser_quarantine_retains_traceable_snapshot_without_w1_event(self):
        member = (line(bad_xml=True) + b"not JSON\n"
                  + line().replace(b"</Event>", b"")
                  + line().replace(b"2020-01-01T00:00:00+00:00",
                                   b"2020-01-01T00:00:00")
                  + line().replace(b"<EventID>3</EventID>", b"<EventID>x</EventID>"))
        registry, archive = self.prepare(member)
        batch = self.stage(registry, archive)
        for index, reason in enumerate(("malformed_xml_unescaped_ampersand", "malformed_json",
                                        "incomplete_xml", "invalid_timestamp",
                                        "invalid_sysmon_event_id")):
            outcome = self.bind(batch, index, key=f"SYN-STAGE-{index}")
            self.assertEqual(outcome.status, "quarantined")
            self.assertEqual(outcome.reason_code, reason)
            self.assertEqual(outcome.parser_reason, reason)
            snapshot = self.verify(f"SYN-STAGE-{index}")
            self.assertFalse(snapshot.accepted_for_staging)
            self.assertEqual(snapshot.parser_reason, reason)
            self.assertEqual(snapshot.raw_bytes, batch.records[index].raw_bytes)
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_unsupported_pcap_record_is_snapshot_quarantined(self):
        member = (b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 65535, 1)
                  + struct.pack("<IIII", 1577836800, 0, 10, 54) + b"\x00" * 10)
        registry, archive = self.prepare(member, name="synthetic.pcap")
        batch = self.stage(registry, archive, name="synthetic.pcap", kind="pcap")
        outcome = self.bind(batch)
        self.assertEqual(outcome.reason_code, "truncated_link_header")
        self.assertFalse(self.verify().accepted_for_staging)
        self.assertEqual(self.verify().raw_bytes, member[24:])

    def test_manifest_source_and_archive_changes_fail_closed(self):
        registry, archive = self.prepare()
        batch = self.stage(registry, archive)
        self.bind(batch)
        successor = registry.register(
            CandidateSpec(candidate_id="SYN-OTHER", source_kind="homelab",
                          source_reference="homelab://synthetic/other",
                          upstream_revision="synthetic", environment_candidate="A",
                          provisional_role="a_candidate"), actor="synthetic", at_utc=NOW)
        save_private_manifest(successor, self.source_private)
        with self.assertRaisesRegex(BindingIntegrityError, "manifest_changed"):
            self.verify()
        self.assertIn("manifest_changed", self.bridge.quarantine_reasons())

    def test_changed_source_record_cannot_reuse_old_binding(self):
        registry, archive = self.prepare()
        batch = self.stage(registry, archive)
        self.assertEqual(self.bind(batch).status, "bound")
        successor = registry.quarantine("SYN-O5", actor="synthetic", at_utc=NOW,
                                        reason="synthetic test disposition")
        save_private_manifest(successor, self.source_private)
        with self.assertRaisesRegex(BindingIntegrityError, "manifest_changed"):
            self.verify()
        updated = self.forge_batch(batch, manifest=successor.sha256)
        self.assertEqual(self.bind(updated, key="SYN-STAGE-2").reason_code,
                         "source_not_acquired")

    def test_archive_tamper_and_missing_snapshot(self):
        registry, archive = self.prepare()
        batch = self.stage(registry, archive)
        self.bind(batch)
        original = (self.source_raw / "fixture.zip").read_bytes()
        (self.source_raw / "fixture.zip").write_bytes(original[:-1])
        with self.assertRaisesRegex(BindingIntegrityError, "source_artifact_invalid"):
            self.verify()
        (self.source_raw / "fixture.zip").write_bytes(original)
        snapshot = self.verify()
        (self.store.raw_root / snapshot.snapshot_ref).unlink()
        with self.assertRaisesRegex(BindingIntegrityError, "snapshot_missing_or_unsafe"):
            self.verify()

    def test_modified_snapshot_is_detected_without_replacement(self):
        registry, archive = self.prepare()
        batch = self.stage(registry, archive)
        self.bind(batch)
        snapshot = self.verify()
        path = self.store.raw_root / snapshot.snapshot_ref
        path.write_bytes(b"changed synthetic bytes")
        with self.assertRaisesRegex(BindingIntegrityError, "snapshot_corrupt"):
            self.verify()
        self.assertEqual(self.bind(batch).reason_code, "snapshot_corrupt")
        self.assertEqual(path.read_bytes(), b"changed synthetic bytes")

    def test_locator_member_record_and_fingerprint_conflicts(self):
        registry, archive = self.prepare(line() + line())
        batch = self.stage(registry, archive)
        self.assertEqual(self.bind(batch).status, "bound")
        self.assertEqual(self.bind(batch, 1).reason_code, "binding_key_conflict")
        self.assertEqual(self.bind(batch, key="SYN-STAGE-2").reason_code, "locator_conflict")
        changed_ref = replace(batch.records[0].locator, byte_offset=1,
                              raw_ref=batch.records[0].locator.raw_ref.replace(":0:", ":1:"))
        changed_record = replace(batch.records[0], locator=changed_ref)
        forged = replace(batch, records=(changed_record, batch.records[1]))
        self.assertEqual(self.bind(forged, key="SYN-STAGE-3").reason_code,
                         "record_range_mismatch")
        original_fingerprint = self.store._db.execute(
            "SELECT source_fingerprint FROM o5_stage_bindings").fetchone()[0]
        for column, value, reason in (
            ("member_sha256", "0" * 64, "member_binding_mismatch"),
            ("record_sha256", "0" * 64, "record_range_mismatch"),
            ("source_fingerprint", "0" * 64, "source_fingerprint_mismatch"),
        ):
            with self.subTest(column=column):
                self.store._db.execute(f"UPDATE o5_stage_bindings SET {column} = ?", (value,))
                with self.assertRaisesRegex(BindingIntegrityError, reason):
                    self.verify()
                self.store._db.execute(
                    f"UPDATE o5_stage_bindings SET {column} = ?",
                    ({"member_sha256": batch.member_sha256,
                      "record_sha256": batch.records[0].locator.raw_sha256,
                      "source_fingerprint": original_fingerprint}[column],))

    def test_corrupt_zip_traversal_and_cross_source_substitution(self):
        registry, archive = self.prepare()
        batch = self.stage(registry, archive)
        with self.assertRaisesRegex(O5AdapterError, "source_artifact_mismatch"):
            self.stage(registry, b"not a ZIP")
        unsafe = zip_bytes(line(), name="../synthetic.jsonl")
        self.assertEqual(self.bind(batch, key="SYN-STAGE-1").status, "bound")
        self.assertEqual(self.bridge.bind(batch, 0, binding_key="SYN-CROSS",
                          source_private_root=self.root / "wrong-private",
                          source_raw_root=self.source_raw).reason_code,
                         "manifest_missing_or_unsafe")
        other_private = self.root / "other-private"
        other_raw = self.root / "other-raw"
        self.prepare(candidate="SYN-OTHER", private_root=other_private,
                     raw_root=other_raw)
        self.assertEqual(self.bridge.bind(batch, 0, binding_key="SYN-CROSS-2",
                          source_private_root=other_private,
                          source_raw_root=other_raw).reason_code, "manifest_changed")
        unsafe_private = self.root / "unsafe-private"
        unsafe_raw = self.root / "unsafe-raw"
        unsafe_registry, _ = self.prepare(candidate="SYN-UNSAFE", private_root=unsafe_private,
                                          raw_root=unsafe_raw, archive_override=unsafe)
        unsafe_batch = self.forge_batch(batch, candidate="SYN-UNSAFE",
                                        manifest=unsafe_registry.sha256,
                                        archive_sha=hashlib.sha256(unsafe).hexdigest(),
                                        member_name="../synthetic.jsonl")
        self.assertEqual(self.bridge.bind(unsafe_batch, 0, binding_key="SYN-UNSAFE-1",
                          source_private_root=unsafe_private,
                          source_raw_root=unsafe_raw).reason_code, "archive_unsafe_member")
        broken_private = self.root / "broken-private"
        broken_raw = self.root / "broken-raw"
        broken_registry, _ = self.prepare(candidate="SYN-BROKEN", private_root=broken_private,
                                          raw_root=broken_raw, archive_override=b"not a ZIP")
        broken_batch = self.forge_batch(batch, candidate="SYN-BROKEN",
                                        manifest=broken_registry.sha256,
                                        archive_sha=hashlib.sha256(b"not a ZIP").hexdigest())
        self.assertEqual(self.bridge.bind(broken_batch, 0, binding_key="SYN-BROKEN-1",
                          source_private_root=broken_private,
                          source_raw_root=broken_raw).reason_code, "archive_corrupt_zip")

    def test_restricted_and_unacquired_source_states(self):
        registry, archive = self.prepare()
        batch = self.stage(registry, archive)
        cases = (
            ("SYN-B", "b_reserved", "B", True, "source_restricted"),
            ("SYN-O1", "metadata_reserved", "unknown", False, "source_restricted"),
            ("O5-JNDI-SYSMON", "a_candidate", "A", True, "source_restricted"),
            ("SYN-PENDING", "a_candidate", "A", False, "source_not_acquired"),
        )
        for candidate, role, environment, acquire, expected in cases:
            with self.subTest(candidate=candidate):
                private = self.root / candidate / "private"
                raw = self.root / candidate / "raw"
                other, _ = self.prepare(candidate=candidate, role=role,
                                        environment=environment, acquire=acquire,
                                        private_root=private, raw_root=raw)
                forged = self.forge_batch(batch, candidate=candidate, manifest=other.sha256)
                outcome = self.bridge.bind(forged, 0, binding_key=f"STAGE-{candidate}",
                                           source_private_root=private, source_raw_root=raw)
                self.assertEqual(outcome.reason_code, expected)
                self.assertFalse((self.store.raw_root / "o5-stage").exists())

    def test_pcap_bad_record_offset_and_length(self):
        member = pcap_member()
        registry, archive = self.prepare(member, name="synthetic.pcap")
        batch = self.stage(registry, archive, name="synthetic.pcap", kind="pcap")
        for offset, length in ((25, batch.records[0].locator.byte_length),
                               (24, batch.records[0].locator.byte_length - 1)):
            with self.subTest(offset=offset, length=length):
                old = batch.records[0]
                ref = replace(old.locator, byte_offset=offset, byte_length=length,
                              raw_sha256=hashlib.sha256(old.raw_bytes[:length]).hexdigest(),
                              raw_ref=(f"zip-sha256:{batch.archive_sha256}:"
                                       f"{batch.member_sha256}:{offset}:{length}"))
                altered = replace(batch, records=(replace(old, locator=ref,
                                   raw_bytes=old.raw_bytes[:length]),))
                self.assertEqual(self.bind(altered, key=f"STAGE-{offset}-{length}").reason_code,
                                 "record_range_mismatch")


if __name__ == "__main__":
    unittest.main()
