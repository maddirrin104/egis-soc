"""W2-06 annotation storage tests using generated evidence and temporary roots."""

import hashlib
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

from egis_soc.annotation_store import (
    Adjudication, AnnotationGrant, AnnotationStore, AnnotationTask,
    InitialJudgment, incident_snapshot_sha256, source_manifest_set_sha256,
)
from egis_soc.evidence_store import StoreIntegrityError, SyntheticEvidenceStore
from egis_soc.incident_scope import (
    ScopeReview, SourceAccess, SyntheticIncidentScopeValidator,
    UnverifiedIncidentCandidate, review_scope,
)
from egis_soc.ingestion import JsonlRecord, RecordContext, ingest_jsonl_lines
from egis_soc.schemas import EvaluationClaimEvidencePair, EvaluationGoldRecord, IncidentBundle
from egis_soc.source_registry import CandidateSpec, SourceRegistry, save_private_manifest


NOW = datetime(2020, 1, 1, tzinfo=timezone.utc)


class AnnotationStoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source_private = self.root / "source-private"
        self.source_private.mkdir()
        (self.source_private / "rights.txt").write_text("SYNTHETIC RIGHTS", encoding="utf-8")
        self.source_raw = self.root / "source-raw"
        self.source_raw.mkdir()
        (self.source_raw / "source.jsonl").write_bytes(b"synthetic source artifact\n")
        spec = CandidateSpec(
            candidate_id="SYN-A", source_kind="homelab",
            source_reference="homelab://synthetic/SYN-A",
            artifact_reference="homelab://synthetic/SYN-A/source.jsonl",
            upstream_revision="synthetic-revision", license_status="identified",
            license_name="synthetic-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            environment_candidate="A", provisional_role="a_candidate",
            parent_dataset_id="SYN-DATASET", collection_id="SYN-COLLECTION",
            scenario_family="synthetic-scope",
        )
        registry = SourceRegistry().register(spec, actor="synthetic", at_utc=NOW)
        save_private_manifest(registry, self.source_private)
        registry = registry.begin_rights_review("SYN-A", actor="synthetic", at_utc=NOW)
        save_private_manifest(registry, self.source_private)
        registry = registry.approve_acquisition(
            "SYN-A", private_root=self.source_private, evidence_ref="rights.txt",
            reviewer="synthetic", permission_scope="synthetic fixture only",
            reviewed_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.source_private)
        self.registry = registry.register_artifact(
            "SYN-A", raw_root=self.source_raw, private_root=self.source_private,
            raw_ref="source.jsonl", custodian="synthetic", method="synthetic_fixture",
            acquired_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(self.registry, self.source_private)
        self.evidence = SyntheticEvidenceStore(raw_root=self.root / "event-raw",
                                               private_root=self.root / "event-private")
        self.addCleanup(self.evidence.close)
        self.raw = (json.dumps({
            "provider": "Microsoft-Windows-Security-Auditing", "channel": "Security",
            "event_id": 4624, "time_created": "2020-01-01T07:01:00+07:00",
            "computer": "SYN-HOST", "event_record_id": 1,
            "event_data": {"User": "SYN-ACCOUNT"},
        }, separators=(",", ":")) + "\n").encode()
        context = RecordContext(
            candidate_id="SYN-A", evidence_id="SYN-E-1",
            incident_id="SYN-INC-1", tenant_id="SYN-TENANT",
            raw_message_ref="records/SYN-E-1.jsonl",
            sha256=hashlib.sha256(self.raw).hexdigest(),
            acquisition_method="synthetic_fixture",
        )
        self.assertEqual(self.evidence.register(
            self.raw, context, source_registry=self.registry,
            source_raw_root=self.source_raw,
            source_private_root=self.source_private,
        ).status, "accepted")
        self.source_access = {"SYN-A": SourceAccess(
            "SYN-A", self.registry.sha256, self.source_private, self.source_raw,
        )}
        reviewed = review_scope(
            UnverifiedIncidentCandidate(
                "SYN-INC-1", "SYN-TENANT", "A", "SYN-DATASET",
                "synthetic-scope", (), ("SYN-E-1",), NOW, NOW + timedelta(minutes=5),
            ),
            ScopeReview("SYN-SCOPE-REVIEWER", NOW, "synthetic review only",
                        ("synthetic-scope-reference",)),
        )
        self.validated = SyntheticIncidentScopeValidator(self.evidence).validate(
            reviewed, source_access=self.source_access,
        )
        self.annotation_root = self.root / "annotation-private"
        self.annotation_root.mkdir()
        (self.annotation_root / "audit").mkdir()
        self.blinding = b"SYNTHETIC BLINDING RECORD: no model outputs shown"
        (self.annotation_root / "audit" / "blinding.txt").write_bytes(self.blinding)
        self.approval = b"SYNTHETIC HUMAN-WORKFLOW APPROVAL FIXTURE ONLY"
        (self.annotation_root / "audit" / "approval.txt").write_bytes(self.approval)
        self.repo = AnnotationStore(annotation_root=self.annotation_root,
                                    evidence_store=self.evidence)
        self.addCleanup(self.repo.close)

    def grant(self, role, principal):
        content = f"SYNTHETIC {role} grant for {principal}".encode()
        reference = f"audit/grant-{role}-{principal}.txt"
        (self.annotation_root / reference).write_bytes(content)
        return AnnotationGrant(
            role=role, principal_id=principal, tenant_id="SYN-TENANT",
            incident_id="SYN-INC-1", partition="train",
            snapshot_sha256=incident_snapshot_sha256(self.validated),
            source_manifest_sha256=source_manifest_set_sha256(self.source_access),
            grant_reference=reference,
            grant_sha256=hashlib.sha256(content).hexdigest(),
        )

    def task(self, *, kind="pair", task_id=None, item_id=None, double=False, **changes):
        values = dict(
            task_id=task_id or f"SYN-TASK-{kind.upper()}", kind=kind,
            item_id=item_id or ("SYN-PAIR-1" if kind == "pair" else "SYN-FACT-1"),
            tenant_id="SYN-TENANT", incident_id="SYN-INC-1", partition="train",
            source_manifest_sha256=source_manifest_set_sha256(self.source_access),
            snapshot_id=f"SNAP-{incident_snapshot_sha256(self.validated)[:24]}",
            snapshot_sha256=incident_snapshot_sha256(self.validated),
            incident_evidence_ids=("SYN-E-1",), evidence_ids=("SYN-E-1",),
            source_candidate_ids=("SYN-A",),
            claim="A synthetic login was recorded" if kind == "pair" else None,
            claim_type="observed_event" if kind == "pair" else None,
            claim_source="source_diagnostic" if kind == "pair" else None,
            source_reference="homelab://synthetic/SYN-A", lineage_reference="SYN-COLLECTION",
            blinding_reference="audit/blinding.txt",
            blinding_sha256=hashlib.sha256(self.blinding).hexdigest(),
            double_annotation_required=double,
            created_at_utc=NOW + timedelta(minutes=10),
        )
        return AnnotationTask(**(values | changes))

    def create(self, task):
        self.repo.create_task(task, validated=self.validated,
                              source_access=self.source_access,
                              grant=self.grant("custodian", "SYN-CUSTODIAN"))

    def judgment(self, *, kind="pair", annotator="SYN-ANN-1", annotation_id=None,
                 label="supported", needs_review=False, **changes):
        values = dict(
            annotation_id=annotation_id or f"SYN-REVIEW-{annotator}",
            annotator_id=annotator, label=label, evidence_ids=("SYN-E-1",),
            rationale="synthetic source event supports this limited assertion",
            reason_code="support_versus_inference",
            annotated_at_utc=NOW + timedelta(minutes=11), needs_review=needs_review,
            statement="A synthetic login event was recorded" if kind == "fact" else None,
            criticality="medium" if kind == "fact" else None,
            observability="observable" if kind == "fact" else None,
        )
        return InitialJudgment(**(values | changes))

    def assign_and_judge(self, task_id, *, kind="pair", annotator="SYN-ANN-1",
                         judgment=None):
        self.repo.assign(task_id, annotator_id=annotator,
                         assigned_at_utc=NOW + timedelta(minutes=10, seconds=1),
                         grant=self.grant("custodian", "SYN-CUSTODIAN"))
        self.repo.record_initial(task_id, judgment or self.judgment(kind=kind,
                                 annotator=annotator), grant=self.grant("annotator", annotator))

    def approve(self, task_id, reviewer="SYN-REVIEWER"):
        self.repo.approve(
            task_id, reviewer_id=reviewer,
            reviewed_at_utc=NOW + timedelta(minutes=14),
            approval_reference="audit/approval.txt",
            approval_sha256=hashlib.sha256(self.approval).hexdigest(),
            validated=self.validated, source_access=self.source_access,
            grant=self.grant("reviewer", reviewer),
        )

    def adjudication(self, *, status="resolved", label="supported", kind="pair", **changes):
        values = dict(
            adjudicator_id="SYN-ADJ", status=status,
            label=label if status == "resolved" else None,
            evidence_ids=("SYN-E-1",), rationale="synthetic adjudication rationale",
            reason_code="support_versus_inference",
            adjudicated_at_utc=NOW + timedelta(minutes=12),
            statement="A synthetic login event was recorded" if kind == "fact" else None,
            criticality="medium" if kind == "fact" else None,
            observability="observable" if kind == "fact" else None,
        )
        return Adjudication(**(values | changes))

    def test_valid_synthetic_pair_creation_and_approval(self):
        task = self.task()
        self.create(task)
        self.assign_and_judge(task.task_id)
        self.assertEqual(self.repo.status(task.task_id, grant=self.grant("reviewer", "SYN-REVIEWER")),
                         "pending")
        self.approve(task.task_id)
        pairs = self.repo.read_pairs(tenant_id=task.tenant_id, incident_id=task.incident_id,
                                     validated=self.validated, source_access=self.source_access,
                                     grant=self.grant("evaluator", "SYN-EVALUATOR"))
        self.assertEqual(len(pairs), 1)
        self.assertIsInstance(pairs[0], EvaluationClaimEvidencePair)
        self.assertEqual((pairs[0].label, pairs[0].annotation_record_id),
                         ("supported", task.task_id))
        self.assertEqual(self.repo.status(task.task_id, grant=self.grant("reviewer", "SYN-REVIEWER")),
                         "approved")

    def test_raw_to_bundle_to_annotation_replay_and_access_boundary(self):
        context = RecordContext(
            "SYN-A", "SYN-E-1", "SYN-INC-1", "SYN-TENANT",
            "records/SYN-E-1.jsonl", hashlib.sha256(self.raw).hexdigest(),
            "synthetic_fixture",
        )
        parsed = ingest_jsonl_lines((JsonlRecord(self.raw, context),),
                                    source_record=self.registry.get("SYN-A"))
        self.assertEqual(parsed.quarantined, ())
        event = parsed.accepted[0].event
        verified = self.evidence.verify(
            event.evidence_id, tenant_id="SYN-TENANT", incident_id="SYN-INC-1",
            source_registry=self.registry, source_raw_root=self.source_raw,
            source_private_root=self.source_private,
        )
        self.assertEqual(verified, event)
        self.assertEqual(self.evidence.register(
            self.raw, context, source_registry=self.registry,
            source_raw_root=self.source_raw, source_private_root=self.source_private,
        ).status, "already_registered")
        self.assertEqual(self.validated.timeline, (event,))
        self.assertEqual(self.validated.bundle.evidence_ids, (event.evidence_id,))
        self.assertEqual((self.evidence.raw_root / context.raw_message_ref).read_bytes(), self.raw)
        task = self.task()
        self.create(task)
        self.assign_and_judge(task.task_id)
        self.approve(task.task_id)
        kinds = [kind for kind, _ in self.repo.audit_history(
            task.task_id, grant=self.grant("reviewer", "SYN-REVIEWER"))]
        self.assertEqual(kinds, ["created", "assigned", "initial", "approved"])
        with self.assertRaises(PermissionError):
            self.repo.read_pairs(tenant_id="SYN-TENANT", incident_id="SYN-INC-1",
                                 validated=self.validated, source_access=self.source_access,
                                 grant=self.grant("annotator", "SYN-ANN-1"))
        with self.assertRaises(StoreIntegrityError):
            self.evidence.verify(event.evidence_id, tenant_id="OTHER-TENANT",
                                 incident_id="SYN-INC-1", source_registry=self.registry,
                                 source_raw_root=self.source_raw,
                                 source_private_root=self.source_private)

    def test_valid_synthetic_fact_and_w1_schema_compatibility(self):
        task = self.task(kind="fact")
        self.create(task)
        self.assign_and_judge(task.task_id, kind="fact")
        self.approve(task.task_id)
        gold = self.repo.read_gold(tenant_id=task.tenant_id, incident_id=task.incident_id,
                                   validated=self.validated, source_access=self.source_access,
                                   grant=self.grant("evaluator", "SYN-EVALUATOR"))
        self.assertIsInstance(gold, EvaluationGoldRecord)
        self.assertEqual(gold.gold_facts[0].fact_id, "SYN-FACT-1")
        gold.check_scope(self.validated.bundle)
        with self.assertRaises(PermissionError):
            self.repo.read_gold(tenant_id="OTHER-TENANT", incident_id=task.incident_id,
                                validated=self.validated, source_access=self.source_access,
                                grant=self.grant("evaluator", "SYN-EVALUATOR"))
        self.assertIsInstance(self.validated.bundle, IncidentBundle)
        self.assertNotIn("gold_facts", self.validated.bundle.model_dump())

    def test_invalid_sci_label_and_needs_review_is_not_fourth_label(self):
        with self.assertRaises(ValidationError):
            self.judgment(label="Needs Review")
        flagged = self.judgment(needs_review=True)
        self.assertEqual(flagged.label, "supported")
        task = self.task()
        self.create(task)
        self.assign_and_judge(task.task_id, judgment=flagged)
        with self.assertRaises(ValueError):
            self.approve(task.task_id)

    def test_cross_incident_and_cross_tenant_fail_closed(self):
        for change in ({"incident_id": "OTHER-INC"}, {"tenant_id": "OTHER-TENANT"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.create(self.task(**change))
        task = self.task()
        self.create(task)
        wrong = self.grant("annotator", "SYN-ANN-1").model_copy(
            update={"tenant_id": "OTHER-TENANT"})
        with self.assertRaises(PermissionError):
            self.repo.read_task(task.task_id, grant=wrong)

    def test_unknown_evidence_and_snapshot_mismatch_fail_closed(self):
        with self.assertRaises(ValueError):
            self.create(self.task(evidence_ids=("UNKNOWN-EVIDENCE",)))
        with self.assertRaises(ValueError):
            self.create(self.task(snapshot_sha256="0" * 64))
        with self.assertRaises(ValueError):
            self.create(self.task(lineage_reference="OTHER-COLLECTION"))
        with self.assertRaises(ValueError):
            self.create(self.task(source_reference="homelab://synthetic/OTHER"))
        task = self.task()
        self.create(task)
        self.assign_and_judge(task.task_id)
        snapshot = self.evidence.raw_root / "records" / "SYN-E-1.jsonl"
        snapshot.write_bytes(b"tampered synthetic event")
        with self.assertRaises(ValueError):
            self.approve(task.task_id)

    def test_duplicate_task_and_annotation_identifiers_rejected(self):
        task = self.task()
        self.create(task)
        with self.assertRaises(sqlite3.IntegrityError):
            self.create(task)
        self.assign_and_judge(task.task_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.record_initial(task.task_id, self.judgment(),
                                     grant=self.grant("annotator", "SYN-ANN-1"))
        second = self.task(task_id="SYN-TASK-PAIR-2", item_id="SYN-PAIR-2")
        self.create(second)
        self.repo.assign(second.task_id, annotator_id="SYN-ANN-2",
                         assigned_at_utc=NOW + timedelta(minutes=10, seconds=1),
                         grant=self.grant("custodian", "SYN-CUSTODIAN"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.record_initial(second.task_id,
                                     self.judgment(annotator="SYN-ANN-2",
                                                   annotation_id="SYN-REVIEW-SYN-ANN-1"),
                                     grant=self.grant("annotator", "SYN-ANN-2"))

    def test_independent_initial_judgments_preserved_after_adjudication(self):
        task = self.task(double=True)
        self.create(task)
        self.assign_and_judge(task.task_id)
        second = self.judgment(annotator="SYN-ANN-2", label="insufficient",
                               evidence_ids=(), rationale="synthetic ambiguity")
        self.assign_and_judge(task.task_id, annotator="SYN-ANN-2", judgment=second)
        with self.assertRaises(ValueError):
            self.approve(task.task_id)
        self.repo.adjudicate(task.task_id, self.adjudication(),
                             grant=self.grant("adjudicator", "SYN-ADJ"))
        self.approve(task.task_id)
        judgments = self.repo.read_initial_judgments(
            task.task_id, grant=self.grant("reviewer", "SYN-REVIEWER"))
        self.assertEqual([item.label for item in judgments], ["supported", "insufficient"])
        self.assertEqual(len(self.repo.audit_history(
            task.task_id, grant=self.grant("reviewer", "SYN-REVIEWER"))), 8)

    def test_unresolved_adjudication_stays_pending_and_history_is_immutable(self):
        task = self.task(double=True)
        self.create(task)
        self.assign_and_judge(task.task_id)
        self.assign_and_judge(task.task_id, annotator="SYN-ANN-2",
                              judgment=self.judgment(annotator="SYN-ANN-2",
                                                     label="insufficient", evidence_ids=()))
        self.repo.adjudicate(task.task_id, self.adjudication(status="unresolved"),
                             grant=self.grant("adjudicator", "SYN-ADJ"))
        self.assertEqual(self.repo.status(task.task_id,
                         grant=self.grant("reviewer", "SYN-REVIEWER")), "unresolved")
        with self.assertRaises(ValueError):
            self.approve(task.task_id)
        self.repo._db.execute("UPDATE adjudications SET body = ? WHERE task_id = ?",
                              (b"{}", task.task_id))
        with self.assertRaises(ValueError):
            self.repo.audit_history(task.task_id, grant=self.grant("reviewer", "SYN-REVIEWER"))

    def test_missing_human_workflow_metadata_blocks_approval(self):
        task = self.task()
        self.create(task)
        with self.assertRaises(ValueError):
            self.approve(task.task_id)
        self.assign_and_judge(task.task_id)
        with self.assertRaises(PermissionError):
            self.approve(task.task_id, reviewer="SYN-ANN-1")
        (self.annotation_root / "audit" / "approval.txt").unlink()
        with self.assertRaises(PermissionError):
            self.approve(task.task_id)

    def test_inference_api_cannot_read_gold_or_pair_labels(self):
        fact_task = self.task(kind="fact")
        self.create(fact_task)
        self.assign_and_judge(fact_task.task_id, kind="fact")
        self.approve(fact_task.task_id)
        pair_task = self.task()
        self.create(pair_task)
        self.assign_and_judge(pair_task.task_id,
                              judgment=self.judgment(annotation_id="SYN-REVIEW-PAIR"))
        self.approve(pair_task.task_id)
        development = self.grant("development", "SYN-DEVELOPER")
        with self.assertRaises(PermissionError):
            self.repo.read_gold(tenant_id="SYN-TENANT", incident_id="SYN-INC-1",
                                validated=self.validated, source_access=self.source_access,
                                grant=development)
        with self.assertRaises(PermissionError):
            self.repo.read_pairs(tenant_id="SYN-TENANT", incident_id="SYN-INC-1",
                                 validated=self.validated, source_access=self.source_access,
                                 grant=development)
        with self.assertRaises(PermissionError):
            self.repo.read_task(pair_task.task_id, grant=development)
        self.assertFalse(hasattr(self.validated.bundle, "gold_facts"))

    def test_approved_gold_read_rechecks_review_evidence(self):
        task = self.task(kind="fact")
        self.create(task)
        self.assign_and_judge(task.task_id, kind="fact")
        self.approve(task.task_id)
        (self.annotation_root / "audit" / "approval.txt").write_bytes(b"altered approval")
        with self.assertRaises(PermissionError):
            self.repo.read_gold(
                tenant_id="SYN-TENANT", incident_id="SYN-INC-1",
                validated=self.validated, source_access=self.source_access,
                grant=self.grant("evaluator", "SYN-EVALUATOR"),
            )

    def test_approved_gold_read_rechecks_source_snapshot(self):
        task = self.task(kind="fact")
        self.create(task)
        self.assign_and_judge(task.task_id, kind="fact")
        self.approve(task.task_id)
        (self.evidence.raw_root / "records" / "SYN-E-1.jsonl").write_bytes(b"altered event")
        with self.assertRaises(ValueError):
            self.repo.read_gold(
                tenant_id="SYN-TENANT", incident_id="SYN-INC-1",
                validated=self.validated, source_access=self.source_access,
                grant=self.grant("evaluator", "SYN-EVALUATOR"),
            )

    def test_unauthorized_assignment_submission_and_promotion_rejected(self):
        task = self.task()
        self.create(task)
        with self.assertRaises(PermissionError):
            self.repo.assign(task.task_id, annotator_id="SYN-ANN-1",
                             assigned_at_utc=NOW + timedelta(minutes=10, seconds=1),
                             grant=self.grant("development", "SYN-DEVELOPER"))
        with self.assertRaises(PermissionError):
            self.repo.record_initial(task.task_id, self.judgment(),
                                     grant=self.grant("annotator", "SYN-ANN-1"))
        self.assign_and_judge(task.task_id)
        with self.assertRaises(PermissionError):
            self.repo.approve(
                task.task_id, reviewer_id="SYN-REVIEWER",
                reviewed_at_utc=NOW + timedelta(minutes=14),
                approval_reference="audit/approval.txt",
                approval_sha256=hashlib.sha256(self.approval).hexdigest(),
                validated=self.validated, source_access=self.source_access,
                grant=self.grant("development", "SYN-DEVELOPER"),
            )

    def test_pending_and_double_annotation_requirement(self):
        task = self.task(double=True)
        self.create(task)
        self.assign_and_judge(task.task_id)
        self.assertEqual(self.repo.status(task.task_id,
                         grant=self.grant("annotator", "SYN-ANN-1")), "pending")
        with self.assertRaises(KeyError):
            self.repo.read_pairs(tenant_id="SYN-TENANT", incident_id="SYN-INC-1",
                                 validated=self.validated, source_access=self.source_access,
                                 grant=self.grant("evaluator", "SYN-EVALUATOR"))
        with self.assertRaises(ValueError):
            self.approve(task.task_id)

    def test_revision_audit_chain_detects_tampering(self):
        task = self.task()
        self.create(task)
        self.assign_and_judge(task.task_id)
        self.repo._db.execute("UPDATE audit_events SET event_sha256 = ? "
                              "WHERE task_id = ? AND sequence = 2", ("0" * 64, task.task_id))
        with self.assertRaises(ValueError):
            self.repo.audit_history(task.task_id, grant=self.grant("reviewer", "SYN-REVIEWER"))

    def test_heldout_and_shared_storage_roots_rejected(self):
        with self.assertRaises(ValidationError):
            self.task(partition="heldout_b")
        with self.assertRaises(ValueError):
            AnnotationStore(annotation_root=self.evidence.private_root,
                            evidence_store=self.evidence)


if __name__ == "__main__":
    unittest.main()
