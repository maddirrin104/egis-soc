"""W2-04 incident-scope checks using generated synthetic records only."""

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

from egis_soc.evidence_store import SyntheticEvidenceStore
from egis_soc.incident_scope import (
    IncidentScopeError, ScopeReview, SourceAccess, SyntheticIncidentScopeValidator,
    UnverifiedIncidentCandidate, review_scope,
)
from egis_soc.ingestion import RecordContext
from egis_soc.schemas import IncidentBundle
from egis_soc.source_registry import CandidateSpec, SourceRegistry, save_private_manifest


NOW = datetime(2020, 1, 1, tzinfo=timezone.utc)
START = datetime(2020, 1, 1, 0, 0, tzinfo=timezone.utc)
END = datetime(2020, 1, 1, 0, 5, tzinfo=timezone.utc)


def event_bytes(timestamp="2020-01-01T07:01:00+07:00", *, record_id=1):
    event = {
        "provider": "Microsoft-Windows-Security-Auditing", "channel": "Security",
        "event_id": 4624, "time_created": timestamp, "computer": "SYN-HOST",
        "event_record_id": record_id, "event_data": {"OptionalUser": None},
    }
    return (json.dumps(event, separators=(",", ":")) + "\n").encode()


class IncidentScopeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source_raw = self.root / "source-raw"
        self.source_raw.mkdir()
        self.source_private = self.root / "source-private"
        self.source_private.mkdir()
        (self.source_private / "rights.txt").write_text("SYNTHETIC RIGHTS ONLY", encoding="utf-8")
        self.registry = SourceRegistry()
        self.store = SyntheticEvidenceStore(raw_root=self.root / "snapshot-raw",
                                            private_root=self.root / "snapshot-private")
        self.addCleanup(self.store.close)
        self.validator = SyntheticIncidentScopeValidator(self.store)
        self.sources = []

    def add_source(self, candidate_id="SYN-A", *, role="a_candidate", environment="A",
                   parent="SYN-DATASET", collection="SYN-COLLECTION", acquire=True):
        reference = f"homelab://synthetic/{candidate_id}"
        spec = CandidateSpec(
            candidate_id=candidate_id, source_kind="homelab",
            source_reference=reference, artifact_reference=reference + "/fixture",
            upstream_revision="synthetic-revision", license_status="identified",
            license_name="synthetic-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            environment_candidate=environment, provisional_role=role,
            parent_dataset_id=parent, collection_id=collection,
            scenario_family="synthetic-auth",
        )
        self.registry = self.registry.register(spec, actor="synthetic", at_utc=NOW)
        save_private_manifest(self.registry, self.source_private)
        self.sources.append(candidate_id)
        if not acquire or role == "metadata_reserved":
            return
        self.registry = self.registry.begin_rights_review(candidate_id, actor="synthetic", at_utc=NOW)
        save_private_manifest(self.registry, self.source_private)
        self.registry = self.registry.approve_acquisition(
            candidate_id, private_root=self.source_private, evidence_ref="rights.txt",
            reviewer="synthetic", permission_scope="synthetic test only",
            reviewed_at_utc=NOW, recorded_at_utc=NOW)
        save_private_manifest(self.registry, self.source_private)
        ref = f"{candidate_id}.jsonl"
        (self.source_raw / ref).write_bytes(b"synthetic source fixture\n")
        self.registry = self.registry.register_artifact(
            candidate_id, raw_root=self.source_raw, private_root=self.source_private,
            raw_ref=ref, custodian="synthetic", method="synthetic_fixture",
            acquired_at_utc=NOW, recorded_at_utc=NOW)
        save_private_manifest(self.registry, self.source_private)

    def put_event(self, evidence_id="SYN-E-1", *, source="SYN-A", incident="SYN-INC-1",
                  tenant="SYN-TENANT", time="2020-01-01T07:01:00+07:00", raw=None):
        raw = event_bytes(time) if raw is None else raw
        context = RecordContext(
            candidate_id=source, evidence_id=evidence_id, incident_id=incident,
            tenant_id=tenant, raw_message_ref=f"records/{evidence_id}.jsonl",
            sha256=hashlib.sha256(raw).hexdigest(), acquisition_method="synthetic_fixture",
        )
        return self.store.register(raw, context, source_registry=self.registry,
                                   source_raw_root=self.source_raw,
                                   source_private_root=self.source_private)

    def candidate(self, *ids, incident="SYN-INC-1", tenant="SYN-TENANT",
                  start=START, end=END, source_dataset="SYN-DATASET", alerts=()):
        return UnverifiedIncidentCandidate(
            incident, tenant, "A", source_dataset, "synthetic-auth",
            alerts, tuple(ids), start, end)

    def reviewed(self, candidate):
        return review_scope(candidate, ScopeReview(
            reviewer_id="synthetic-reviewer", reviewed_at_utc=NOW,
            reason="synthetic scope fixture only", evidence_refs=("synthetic-review-ref",)))

    def access(self):
        return {source: SourceAccess(source, self.registry.sha256,
                                     self.source_private, self.source_raw)
                for source in self.sources}

    def validate(self, *ids, **candidate_changes):
        return self.validator.validate(self.reviewed(self.candidate(*ids, **candidate_changes)),
                                       source_access=self.access())

    def test_valid_single_source_same_time_and_optional_missing_field(self):
        self.add_source()
        self.assertEqual(self.put_event().status, "accepted")
        self.assertEqual(self.put_event("SYN-E-2", raw=event_bytes(record_id=2)).status, "accepted")
        result = self.validate("SYN-E-1", "SYN-E-2")
        self.assertIsInstance(result.bundle, IncidentBundle)
        self.assertEqual(result.bundle.evidence_ids, ("SYN-E-1", "SYN-E-2"))
        self.assertEqual(result.source_candidate_ids, ("SYN-A",))
        self.assertEqual(result.timeline[0].provenance.timestamp_utc, START + timedelta(minutes=1))
        self.assertIsNone(result.timeline[0].normalized_fields["event_data"]["OptionalUser"])
        self.assertEqual(result.bundle.alert_ids, ())
        with self.assertRaisesRegex(IncidentScopeError, "duplicate_incident_identity"):
            self.validate("SYN-E-1")

    def test_valid_multi_source_one_explicit_collection(self):
        self.add_source("SYN-A")
        self.add_source("SYN-B")
        self.put_event("SYN-E-1", source="SYN-A", time="2020-01-01T00:01:00Z")
        self.put_event("SYN-E-2", source="SYN-B", time="2020-01-01T00:02:00Z")
        result = self.validate("SYN-E-1", "SYN-E-2")
        self.assertEqual(result.source_candidate_ids, ("SYN-A", "SYN-B"))
        self.assertEqual(len(result.timeline), 2)

    def test_review_lifecycle_and_invalid_window(self):
        self.add_source()
        self.put_event()
        candidate = self.candidate("SYN-E-1")
        with self.assertRaisesRegex(IncidentScopeError, "scope_review_required"):
            self.validator.validate(candidate, source_access=self.access())
        reviewed = self.reviewed(candidate)
        self.assertEqual(reviewed.candidate, candidate)
        for changed in (
            replace(candidate, start_utc=END + timedelta(seconds=1)),
            replace(candidate, start_utc=datetime(2020, 1, 1, 7, tzinfo=timezone(timedelta(hours=7)))),
        ):
            with self.subTest(start=changed.start_utc):
                with self.assertRaisesRegex(IncidentScopeError, "invalid_incident_window"):
                    self.validator.validate(self.reviewed(changed), source_access=self.access())

    def test_scope_duplicates_outside_window_and_order(self):
        self.add_source()
        self.put_event("SYN-E-1", time="2020-01-01T00:01:00Z")
        self.put_event("SYN-E-2", time="2020-01-01T00:02:00Z")
        for ids, changes, reason in (
            (("SYN-E-1", "SYN-E-1"), {}, "duplicate_evidence_reference"),
            (("SYN-E-1",), {"end": START}, "event_outside_window"),
            (("SYN-E-2", "SYN-E-1"), {}, "timeline_not_chronological"),
            (("SYN-E-1",), {"tenant": "OTHER-TENANT"}, "tenant_scope_mismatch"),
            (("SYN-E-1",), {"incident": "OTHER-INCIDENT"}, "incident_scope_mismatch"),
        ):
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(IncidentScopeError, reason):
                    self.validate(*ids, **changes)

    def test_snapshot_missing_tampered_and_source_fingerprint(self):
        self.add_source()
        self.put_event()
        path = self.store.raw_root / "records/SYN-E-1.jsonl"
        original = path.read_bytes()
        path.unlink()
        with self.assertRaisesRegex(IncidentScopeError, "store_snapshot_missing_or_unsafe"):
            self.validate("SYN-E-1")
        path.write_bytes(b"changed synthetic snapshot")
        with self.assertRaisesRegex(IncidentScopeError, "store_snapshot_corrupt"):
            self.validate("SYN-E-1")
        path.write_bytes(original)
        self.store._db.execute("UPDATE evidence SET source_fingerprint = ?",
                               ("0" * 64,))
        with self.assertRaisesRegex(IncidentScopeError, "store_source_binding_mismatch"):
            self.validate("SYN-E-1")

    def test_quarantine_and_provisional_o5_reference_exclusion(self):
        self.add_source()
        self.assertEqual(self.put_event("SYN-BAD", raw=b"not JSON\n").status, "quarantined")
        with self.assertRaisesRegex(IncidentScopeError, "quarantined_evidence"):
            self.validate("SYN-BAD")
        with self.assertRaisesRegex(IncidentScopeError, "provisional_o5_staging"):
            self.validate("zip-sha256:" + "0" * 64)
        with self.assertRaisesRegex(IncidentScopeError, "invalid_evidence_id"):
            self.validate(object())

    def test_source_lifecycle_roles_and_real_o5_id_rejected(self):
        for source, role, environment, acquire in (
            ("SYN-B", "b_reserved", "B", True),
            ("SYN-O1", "metadata_reserved", "unknown", False),
            ("O5-JNDI-SYSMON", "a_candidate", "A", True),
            ("SYN-PENDING", "a_candidate", "A", False),
        ):
            with self.subTest(source=source):
                # Each case gets its own manifest lineage and store.
                with tempfile.TemporaryDirectory() as temp:
                    private = Path(temp) / "private"
                    raw_root = Path(temp) / "raw"
                    private.mkdir()
                    raw_root.mkdir()
                    (private / "rights.txt").write_text("SYNTHETIC RIGHTS", encoding="utf-8")
                    spec = CandidateSpec(candidate_id=source, source_kind="homelab",
                                         source_reference=f"homelab://synthetic/{source}",
                                         artifact_reference=f"homelab://synthetic/{source}/fixture",
                                         upstream_revision="synthetic", license_status="identified",
                                         license_name="synthetic", license_evidence_refs=("https://example.invalid/license",),
                                         environment_candidate=environment, provisional_role=role,
                                         parent_dataset_id="SYN-DATASET", collection_id="SYN-COLLECTION",
                                         scenario_family="synthetic-auth")
                    registry = SourceRegistry().register(spec, actor="synthetic", at_utc=NOW)
                    save_private_manifest(registry, private)
                    if acquire and role != "metadata_reserved":
                        registry = registry.begin_rights_review(source, actor="synthetic", at_utc=NOW)
                        save_private_manifest(registry, private)
                        registry = registry.approve_acquisition(
                            source, private_root=private, evidence_ref="rights.txt",
                            reviewer="synthetic", permission_scope="synthetic", reviewed_at_utc=NOW,
                            recorded_at_utc=NOW)
                        save_private_manifest(registry, private)
                        (raw_root / "source.jsonl").write_bytes(b"synthetic source")
                        registry = registry.register_artifact(
                            source, raw_root=raw_root, private_root=private,
                            raw_ref="source.jsonl", custodian="synthetic", method="synthetic_fixture",
                            acquired_at_utc=NOW, recorded_at_utc=NOW)
                        save_private_manifest(registry, private)
                    item = event_bytes()
                    context = RecordContext(source, f"SYN-REJECT-{source}", "SYN-INC-1", "SYN-TENANT",
                                            f"records/{source}.jsonl", hashlib.sha256(item).hexdigest(),
                                            "synthetic_fixture")
                    outcome = self.store.register(item, context, source_registry=registry,
                                                  source_raw_root=raw_root, source_private_root=private)
                    self.assertEqual(outcome.status, "quarantined")
                    with self.assertRaisesRegex(IncidentScopeError, "quarantined_evidence"):
                        self.validate(context.evidence_id)

    def test_source_lineage_conflict_and_manifest_change(self):
        self.add_source("SYN-A")
        self.add_source("SYN-B", collection="OTHER-COLLECTION")
        self.put_event("SYN-E-1", source="SYN-A")
        self.put_event("SYN-E-2", source="SYN-B")
        with self.assertRaisesRegex(IncidentScopeError, "source_collection_conflict"):
            self.validate("SYN-E-1", "SYN-E-2")
        with self.assertRaisesRegex(IncidentScopeError, "source_lineage_mismatch"):
            self.validate("SYN-E-1", source_dataset="OTHER-DATASET")
        access = self.access()
        access["SYN-A"] = replace(access["SYN-A"], manifest_sha256="0" * 64)
        with self.assertRaisesRegex(IncidentScopeError, "source_manifest_changed"):
            self.validator.validate(self.reviewed(self.candidate("SYN-E-1")),
                                    source_access=access)

    def test_restricted_source_substitution_in_store_index(self):
        self.add_source("SYN-A")
        self.put_event()
        self.add_source("SYN-B", role="b_reserved", environment="B")
        self.add_source("SYN-O1", role="metadata_reserved", environment="unknown",
                        acquire=False)
        self.add_source("O5-JNDI-SYSMON")
        self.add_source("SYN-PENDING", acquire=False)
        for source_id in ("SYN-B", "SYN-O1", "O5-JNDI-SYSMON", "SYN-PENDING"):
            with self.subTest(source_id=source_id):
                self.store._db.execute(
                    "UPDATE evidence SET candidate_id = ? WHERE evidence_id = 'SYN-E-1'",
                    (source_id,))
                with self.assertRaisesRegex(IncidentScopeError, "source_restricted"):
                    self.validate("SYN-E-1")

    def test_unknown_and_unverifiable_alert_references(self):
        self.add_source()
        with self.assertRaisesRegex(IncidentScopeError, "unknown_evidence_id"):
            self.validate("SYN-MISSING")
        with self.assertRaisesRegex(IncidentScopeError, "unverifiable_alert_references"):
            self.validate("SYN-MISSING", alerts=("SYN-ALERT",))

    def test_inference_bundle_cannot_hold_gold(self):
        self.add_source()
        self.put_event()
        bundle = self.validate("SYN-E-1").bundle
        with self.assertRaises(ValidationError):
            IncidentBundle.model_validate(bundle.model_dump() | {"gold_facts": ()})
        self.assertNotIn("gold_facts", IncidentBundle.model_fields)


if __name__ == "__main__":
    unittest.main()
