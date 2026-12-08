"""Synthetic W2-03 snapshot, identity, provenance and W2-02 integration tests."""

import hashlib
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.evidence_store import StoreIntegrityError, SyntheticEvidenceStore
from egis_soc.ingestion import RecordContext
from egis_soc.schemas import EvidenceEvent
from egis_soc.source_registry import CandidateSpec, SourceRegistry


SYNTHETIC_TIME = datetime(2020, 1, 1, tzinfo=timezone.utc)


def security_bytes(**changes):
    values = {
        "provider": "Microsoft-Windows-Security-Auditing",
        "channel": "Security",
        "event_id": 4624,
        "time_created": "2026-10-19T10:00:00+07:00",
        "computer": "WS-SYN",
        "event_record_id": 101,
        "event_data": {"TargetUserName": "acct-syn", "IpAddress": None},
    }
    return (json.dumps(values | changes, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


class SyntheticEvidenceStoreTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source_raw = self.root / "source-raw"
        self.source_raw.mkdir()
        (self.source_raw / "fixture.jsonl").write_bytes(b"synthetic source artifact\n")
        self.source_private = self.root / "source-private"
        self.source_private.mkdir()
        (self.source_private / "rights.txt").write_text(
            "SYNTHETIC TEST RIGHTS ONLY", encoding="utf-8"
        )
        self.registry = self.make_registry("SYN-A", "a_candidate", "A")
        self.raw_root = self.root / "evidence-raw"
        self.private_root = self.root / "evidence-private"
        self.store = SyntheticEvidenceStore(raw_root=self.raw_root, private_root=self.private_root)
        self.addCleanup(self.store.close)
        self.raw = security_bytes()
        self.context = self.make_context(self.raw)

    def make_registry(self, candidate_id, role, environment):
        spec = CandidateSpec(
            candidate_id=candidate_id, source_kind="homelab",
            source_reference=f"homelab://synthetic/{candidate_id}",
            artifact_reference=f"homelab://synthetic/{candidate_id}/fixture",
            upstream_revision="synthetic-revision", license_status="identified",
            license_name="synthetic-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            environment_candidate=environment, provisional_role=role,
        )
        registry = SourceRegistry().register(spec, actor="synthetic", at_utc=SYNTHETIC_TIME)
        if role == "metadata_reserved":
            return registry
        registry = registry.begin_rights_review(candidate_id, actor="synthetic", at_utc=SYNTHETIC_TIME)
        registry = registry.approve_acquisition(
            candidate_id, private_root=self.source_private, evidence_ref="rights.txt",
            reviewer="synthetic", permission_scope="synthetic test only",
            reviewed_at_utc=SYNTHETIC_TIME, recorded_at_utc=SYNTHETIC_TIME,
        )
        return registry.register_artifact(
            candidate_id, raw_root=self.source_raw, private_root=self.source_private,
            raw_ref="fixture.jsonl", custodian="synthetic", method="synthetic_fixture",
            acquired_at_utc=SYNTHETIC_TIME, recorded_at_utc=SYNTHETIC_TIME,
        )

    def make_context(self, raw, **changes):
        base = RecordContext(
            candidate_id="SYN-A", evidence_id="E-SYN-1", incident_id="INC-SYN",
            tenant_id="TENANT-SYN", raw_message_ref="events/record-1.jsonl",
            sha256=hashlib.sha256(raw).hexdigest(), acquisition_method="synthetic_fixture",
        )
        return replace(base, **changes)

    def register(self, raw=None, context=None, registry=None):
        return self.store.register(
            self.raw if raw is None else raw,
            self.context if context is None else context,
            source_registry=self.registry if registry is None else registry,
            source_raw_root=self.source_raw, source_private_root=self.source_private,
        )

    def verify(self, evidence_id="E-SYN-1", *, tenant_id="TENANT-SYN", incident_id="INC-SYN"):
        return self.store.verify(
            evidence_id, tenant_id=tenant_id, incident_id=incident_id,
            source_registry=self.registry, source_raw_root=self.source_raw,
            source_private_root=self.source_private,
        )

    def test_exact_bytes_size_digest_and_w1_provenance(self):
        outcome = self.register()
        self.assertEqual(outcome.status, "accepted")
        self.assertIsInstance(outcome.event, EvidenceEvent)
        self.assertEqual(outcome.byte_length, len(self.raw))
        self.assertEqual(outcome.snapshot_sha256, hashlib.sha256(self.raw).hexdigest())
        snapshot = self.raw_root / self.context.raw_message_ref
        self.assertEqual(snapshot.read_bytes(), self.raw)
        event = self.verify()
        self.assertEqual(event, outcome.event)
        self.assertEqual(event.evidence_id, "E-SYN-1")
        self.assertEqual(event.provenance.raw_message_ref, self.context.raw_message_ref)
        self.assertEqual(event.provenance.sha256, outcome.snapshot_sha256)
        self.assertEqual(event.provenance.acquisition_method, "synthetic_fixture")
        self.assertEqual(event.provenance.timestamp_utc.isoformat(), "2026-10-19T03:00:00+00:00")
        self.assertIsNone(event.normalized_fields["event_data"]["IpAddress"])
        self.assertIsNone(self.registry.get("SYN-A").collection_operator)
        self.assertNotIn("collection_operator", event.normalized_fields)

    def test_reingestion_is_stable_and_does_not_replace_bytes(self):
        first = self.register()
        snapshot = self.raw_root / self.context.raw_message_ref
        before = snapshot.stat().st_mtime_ns
        second = self.register()
        self.assertEqual(second.status, "already_registered")
        self.assertEqual(second.event, first.event)
        self.assertEqual(snapshot.read_bytes(), self.raw)
        self.assertEqual(snapshot.stat().st_mtime_ns, before)

    def test_identity_binding_survives_store_reopen(self):
        first = self.register()
        self.store.close()
        self.store = SyntheticEvidenceStore(raw_root=self.raw_root, private_root=self.private_root)
        self.addCleanup(self.store.close)
        second = self.register()
        self.assertEqual(second.status, "already_registered")
        self.assertEqual(second.event, first.event)
        self.assertEqual(self.verify(), first.event)

    def test_same_id_with_changed_bytes_or_scope_is_conflict(self):
        self.register()
        changed = security_bytes(event_record_id=102)
        replacement = self.make_context(changed)
        outcome = self.register(changed, replacement)
        self.assertEqual(outcome.reason_code, "identity_conflict")
        cross_tenant = self.make_context(self.raw, tenant_id="OTHER-TENANT")
        self.assertEqual(self.register(self.raw, cross_tenant).reason_code, "identity_conflict")
        self.assertEqual((self.raw_root / self.context.raw_message_ref).read_bytes(), self.raw)
        self.assertEqual(self.verify().tenant_id, "TENANT-SYN")

    def test_same_raw_reference_cannot_bind_another_id(self):
        self.register()
        other = self.make_context(self.raw, evidence_id="E-SYN-2")
        outcome = self.register(self.raw, other)
        self.assertEqual(outcome.reason_code, "raw_reference_conflict")
        case_variant = self.make_context(self.raw, evidence_id="E-SYN-3",
                                         raw_message_ref="EVENTS/RECORD-1.JSONL")
        self.assertEqual(self.register(self.raw, case_variant).reason_code,
                         "raw_reference_conflict")
        self.assertEqual(len(self.store.quarantine_history(
            tenant_id="TENANT-SYN", incident_id="INC-SYN",
        )), 2)
        self.assertEqual(self.store.quarantine_history(
            tenant_id="OTHER-TENANT", incident_id="INC-SYN",
        ), ())

    def test_duplicate_bytes_are_flagged_without_equating_events(self):
        self.register()
        other = self.make_context(self.raw, evidence_id="E-SYN-2",
                                  raw_message_ref="events/record-2.jsonl")
        outcome = self.register(self.raw, other)
        self.assertEqual(outcome.status, "accepted")
        self.assertTrue(outcome.duplicate_snapshot_review_required)
        self.assertEqual(outcome.event.evidence_id, "E-SYN-2")
        self.assertEqual((self.raw_root / other.raw_message_ref).read_bytes(), self.raw)

    def test_tampered_bytes_and_length_fail_verification(self):
        self.register()
        snapshot = self.raw_root / self.context.raw_message_ref
        snapshot.write_bytes(self.raw[:-1] + b"X")
        with self.assertRaises(StoreIntegrityError) as caught:
            self.verify()
        self.assertEqual(caught.exception.reason_code, "snapshot_corrupt")
        snapshot.write_bytes(self.raw + b"extra")
        with self.assertRaises(StoreIntegrityError) as caught:
            self.verify()
        self.assertEqual(caught.exception.reason_code, "snapshot_corrupt")
        self.assertEqual(self.register().reason_code, "snapshot_corrupt")
        self.assertEqual(snapshot.read_bytes(), self.raw + b"extra")

    def test_missing_snapshot_fails_closed(self):
        self.register()
        (self.raw_root / self.context.raw_message_ref).unlink()
        with self.assertRaises(StoreIntegrityError) as caught:
            self.verify()
        self.assertEqual(caught.exception.reason_code, "snapshot_missing_or_unsafe")

    def test_invalid_parser_record_is_quarantined_with_snapshot_audit(self):
        raw = security_bytes(time_created="not-a-time")
        context = self.make_context(raw)
        outcome = self.register(raw, context)
        self.assertEqual(outcome.reason_code, "invalid_timestamp")
        self.assertEqual((self.raw_root / context.raw_message_ref).read_bytes(), raw)
        self.assertEqual(self.store.quarantine_history(
            tenant_id="TENANT-SYN", incident_id="INC-SYN",
        )[0].observed_sha256,
                         hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.store.quarantine_history(
            tenant_id="TENANT-SYN", incident_id="INC-SYN",
        )[0].raw_message_ref, context.raw_message_ref)
        with self.assertRaises(StoreIntegrityError) as caught:
            self.verify()
        self.assertEqual(caught.exception.reason_code, "unknown_evidence_id")

    def test_hash_mismatch_and_missing_identity_are_quarantined_before_store(self):
        wrong = self.make_context(self.raw, sha256="0" * 64)
        self.assertEqual(self.register(self.raw, wrong).reason_code, "hash_mismatch")
        missing = self.make_context(self.raw, incident_id="")
        self.assertEqual(self.register(self.raw, missing).reason_code, "invalid_identity")
        missing_ref = self.make_context(self.raw, raw_message_ref=None)
        self.assertEqual(self.register(self.raw, missing_ref).reason_code, "unsafe_raw_reference")
        self.assertEqual(self.store.quarantine_history(
            tenant_id="TENANT-SYN", incident_id="INC-SYN",
        )[-1].raw_message_ref, "<missing>")
        self.assertFalse((self.raw_root / self.context.raw_message_ref).exists())

    def test_unsafe_raw_reference_cannot_escape_root(self):
        for reference in ("../outside", "/absolute", "C:/outside", "a\\b", "a//b"):
            with self.subTest(reference=reference):
                context = self.make_context(self.raw, raw_message_ref=reference)
                self.assertEqual(self.register(self.raw, context).reason_code,
                                 "unsafe_raw_reference")
        self.assertFalse((self.root / "outside").exists())
        outside = self.root / "outside.bin"
        outside.write_bytes(b"do not replace")
        link = self.raw_root / "linked.bin"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            pass  # Windows may deny unprivileged symlink creation.
        else:
            context = self.make_context(self.raw, raw_message_ref="linked.bin")
            self.assertEqual(self.register(self.raw, context).reason_code, "snapshot_conflict")
            self.assertEqual(outside.read_bytes(), b"do not replace")

    def test_source_acquisition_method_mismatch_is_quarantined_before_storage(self):
        context = self.make_context(self.raw, acquisition_method="unverified-method")
        self.assertEqual(self.register(self.raw, context).reason_code, "source_context_mismatch")
        self.assertFalse((self.raw_root / context.raw_message_ref).exists())

    def test_b_reserved_and_metadata_only_sources_are_rejected_before_storage(self):
        for registry, candidate_id in (
            (self.make_registry("SYN-B", "b_reserved", "B"), "SYN-B"),
            (self.make_registry("SYN-RESERVED", "metadata_reserved", "unknown"), "SYN-RESERVED"),
        ):
            with self.subTest(candidate_id=candidate_id):
                context = self.make_context(self.raw, candidate_id=candidate_id)
                outcome = self.register(b"malformed raw", context, registry)
                self.assertEqual(outcome.reason_code, "source_restricted")
                self.assertFalse((self.raw_root / context.raw_message_ref).exists())

    def test_source_artifact_or_rights_corruption_blocks_snapshot(self):
        (self.source_private / "rights.txt").write_text("tampered", encoding="utf-8")
        outcome = self.register()
        self.assertEqual(outcome.reason_code, "source_artifact_invalid")
        self.assertFalse((self.raw_root / self.context.raw_message_ref).exists())

    def test_scope_check_precedes_raw_read(self):
        self.register()
        snapshot = self.raw_root / self.context.raw_message_ref
        snapshot.write_bytes(b"tampered")
        with self.assertRaises(StoreIntegrityError) as caught:
            self.verify(tenant_id="OTHER-TENANT")
        self.assertEqual(caught.exception.reason_code, "scope_mismatch")

    def test_private_index_tampering_is_detected(self):
        self.register()
        database = self.private_root / "evidence-index.sqlite3"
        with closing(sqlite3.connect(database)) as connection:
            connection.execute("UPDATE evidence SET event_fingerprint = ? WHERE evidence_id = ?",
                               ("0" * 64, "E-SYN-1"))
            connection.commit()
        with self.assertRaises(StoreIntegrityError) as caught:
            self.verify()
        self.assertEqual(caught.exception.reason_code, "normalized_event_mismatch")

    def test_source_record_binding_tampering_is_detected(self):
        self.register()
        database = self.private_root / "evidence-index.sqlite3"
        with closing(sqlite3.connect(database)) as connection:
            connection.execute("UPDATE evidence SET source_fingerprint = ? WHERE evidence_id = ?",
                               ("0" * 64, "E-SYN-1"))
            connection.commit()
        with self.assertRaises(StoreIntegrityError) as caught:
            self.verify()
        self.assertEqual(caught.exception.reason_code, "source_binding_mismatch")


if __name__ == "__main__":
    unittest.main()
