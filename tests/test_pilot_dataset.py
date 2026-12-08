"""W2-05 counting uses generated synthetic evidence and no restricted labels."""

import hashlib
import json
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from egis_soc.annotation_store import AnnotationGrant, AnnotationTask, InitialJudgment
from egis_soc.canonical_ingestion import SourceLineLocator, normalize_registered_line
from egis_soc.development_lineage import (
    SyntheticPilotLineage, audit_synthetic_development_lineage,
)
from egis_soc.incident_scope import SyntheticIncidentScopeValidator
from egis_soc.lineage import GroupKey
from egis_soc.pilot_dataset import (
    AnnotationAuditInput, count_synthetic_pilot_dataset, validate_synthetic_pilot,
)
from egis_soc.schemas import EvidenceEvent, EvidenceProvenance, IncidentBundle
from egis_soc.source_authorization import (
    load_authorization_head, save_authorization_decision,
)
from egis_soc.source_registry import SourceRegistry, load_private_manifest

import test_accepted_evidence as accepted_fixture
import test_development_lineage as lineage_fixture
from test_canonical_ingestion import windows_line


NOW = datetime(2026, 10, 23, tzinfo=timezone.utc)


class PilotDatasetTests(unittest.TestCase):
    def setUp(self):
        helper = lineage_fixture.DevelopmentLineageTests(
            "test_policy_accepted_pilot_has_stable_proposed_manifest_and_dated_safe_log")
        helper.setUp()
        self.addCleanup(helper.doCleanups)
        self.helper = helper
        self.audit = helper.audit()
        self.pilot = helper.pilot

    def count(self, *, submissions=None, audit=None, annotation=None):
        return count_synthetic_pilot_dataset(
            audit or self.audit, submissions=submissions,
            recorded_at_utc=NOW, manifest_root=self.helper.fixture.root / "cohort-manifest",
            annotation=annotation,
        )

    def changed(self, **bundle_changes):
        bundle = IncidentBundle.model_validate(
            self.pilot.validated.bundle.model_dump() | bundle_changes)
        validated = replace(self.pilot.validated, bundle=bundle)
        return replace(self.pilot, validated=validated)

    def test_complete_synthetic_path_and_private_manifest(self):
        first = self.count()
        second = self.count()
        result = first.validations[0]
        self.assertEqual(result.status, "synthetic_technical_passed")
        self.assertTrue(result.structurally_valid)
        self.assertTrue(result.synthetic_technical_passed)
        self.assertFalse(result.fully_qualifying_real_pilot)
        self.assertEqual(result.source_authorization_status, "current_synthetic")
        self.assertEqual(result.proposed_partition, "train")
        self.assertEqual(len(result.evidence_references), 1)
        self.assertEqual(result.gate("independent_human_approval").state, "pending")
        self.assertEqual(result.gate("alert_references").reason_code,
                         "no_alert_reference_supplied")
        counts = first.counts
        self.assertEqual((counts.metadata_candidate_count, counts.acquired_artifact_count,
                          counts.canonical_accepted_event_count, counts.candidate_incident_count,
                          counts.structurally_valid_bundle_count,
                          counts.synthetic_technical_passed_bundle_count),
                         (1, 1, 1, 1, 1, 1))
        self.assertEqual((counts.human_approved_qualifying_pilot_count,
                          counts.w2_05_milestone_count,
                          counts.completed_critical_fact_annotation_count,
                          counts.completed_sci_annotation_count), (0, 0, 0, 0))
        self.assertEqual((counts.w2_05_minimum_target,
                          counts.w2_05_remaining_to_minimum,
                          counts.synthetic_scenario_family_count), (10, 10, 1))
        self.assertEqual((counts.distinct_original_incident_count,
                          counts.distinct_lineage_component_count), (1, 1))
        self.assertEqual(first.manifest_sha256, second.manifest_sha256)
        self.assertEqual(first.manifest_path, second.manifest_path)
        self.assertEqual(len(tuple(first.manifest_path.parent.glob("*.json"))), 1)
        body = first.manifest_path.read_bytes()
        self.assertEqual(hashlib.sha256(body).hexdigest(), first.manifest_sha256)
        self.assertNotIn(self.pilot.validated.bundle.incident_id.encode(), body)
        self.assertNotIn(self.pilot.validated.bundle.evidence_ids[0].encode(), body)
        self.assertNotIn(b"SYN-USER", body)
        self.assertFalse(json.loads(body)["real_pilot_approved"])

    def test_missing_metadata_and_unverified_alert_references(self):
        with self.assertRaises(ValueError):
            IncidentBundle.model_validate(
                self.pilot.validated.bundle.model_dump() | {"incident_id": ""})
        malformed = replace(self.pilot, validated=replace(
            self.pilot.validated, bundle=None))
        result = validate_synthetic_pilot(malformed, self.audit)
        self.assertEqual(result.status, "structurally_invalid")
        self.assertEqual(result.gate("incident_metadata").reason_code,
                         "invalid_bundle_schema")
        alert = validate_synthetic_pilot(self.changed(alert_ids=("SYN-ALERT",)), self.audit)
        self.assertEqual(alert.status, "rejected")
        self.assertEqual(alert.gate("alert_references").reason_code,
                         "unverifiable_alert_references")

    def test_unknown_cross_tenant_and_cross_incident_evidence(self):
        cases = (
            ({"evidence_ids": ("SYN-EV1-UNKNOWN",)}, "unknown_evidence_id"),
            ({"tenant_id": "SYN-OTHER-TENANT"}, "tenant_scope_mismatch"),
            ({"incident_id": "SYN-OTHER-INCIDENT"}, "incident_scope_mismatch"),
        )
        for changes, reason in cases:
            with self.subTest(reason=reason):
                result = validate_synthetic_pilot(self.changed(**changes), self.audit)
                self.assertEqual(result.status, "rejected")
                self.assertIn(reason, result.reason_codes)
                self.assertFalse(result.synthetic_technical_passed)

    def test_snapshot_and_provenance_changes_are_rejected(self):
        event = self.pilot.validated.timeline[0]
        changed_provenance = EvidenceProvenance.model_validate(
            event.provenance.model_dump() | {"raw_message_ref": "SYN-OTHER"})
        changed_event = EvidenceEvent.model_validate(
            event.model_dump() | {"provenance": changed_provenance.model_dump()})
        altered = replace(self.pilot, validated=replace(
            self.pilot.validated, timeline=(changed_event,)))
        result = validate_synthetic_pilot(altered, self.audit)
        self.assertEqual(result.gate("source_provenance").reason_code,
                         "reviewed_incident_changed")
        snapshot = self.helper.fixture.store.raw_root / event.provenance.raw_message_ref
        snapshot.write_bytes(b"tampered synthetic snapshot")
        result = validate_synthetic_pilot(self.pilot, self.audit)
        self.assertFalse(result.synthetic_technical_passed)
        self.assertTrue(any("snapshot" in reason for reason in result.reason_codes))

    def test_invalid_time_and_missing_scope_review(self):
        invalid = replace(self.pilot, validated=replace(
            self.pilot.validated, start_utc=NOW + timedelta(days=1),
            end_utc=NOW + timedelta(days=2)))
        result = validate_synthetic_pilot(invalid, self.audit)
        self.assertEqual(result.gate("timeline").reason_code, "event_outside_window")
        no_review = replace(self.pilot, validated=replace(self.pilot.validated, review=None))
        result = validate_synthetic_pilot(no_review, self.audit)
        self.assertEqual(result.status, "pending_human_review")
        self.assertEqual(result.gate("boundary_review_assertion").reason_code,
                         "scope_review_required")

    def test_duplicate_submission_cannot_inflate_any_milestone(self):
        report = self.count(submissions=(self.pilot, self.pilot))
        self.assertEqual(report.counts.candidate_incident_count, 2)
        self.assertEqual(report.counts.structurally_valid_bundle_count, 1)
        self.assertEqual(report.counts.canonical_accepted_event_count, 1)
        self.assertEqual(report.counts.synthetic_technical_passed_bundle_count, 0)
        self.assertEqual(report.counts.w2_05_milestone_count, 0)
        self.assertEqual({item.reason_codes for item in report.validations},
                         {("duplicate_incident_identity",)})

    def test_missing_lineage_quarantine_and_cross_partition_conflict(self):
        missing = replace(self.helper.root, run_key=None)
        pilot = replace(self.pilot, root=missing)
        audit = self.helper.audit(pilot=pilot)
        result = validate_synthetic_pilot(pilot, audit)
        self.assertEqual(result.status, "pending_human_review")
        self.assertIn("lineage_quarantine", result.reason_codes)
        conflicting = self.helper.audit(prior_states={
            self.helper.root.artifact_id: "validation",
            self.helper.event.artifact_id: "train",
        })
        result = validate_synthetic_pilot(self.pilot, conflicting)
        self.assertEqual(result.status, "rejected")
        self.assertIn("cross_partition_contamination", result.reason_codes)

    def test_environment_b_and_revoked_source_are_rejected(self):
        b = validate_synthetic_pilot(self.changed(environment_id="B"), self.audit)
        self.assertEqual(b.gate("partition_and_b_isolation").reason_code,
                         "environment_restricted")
        source = self.helper.fixture
        head = self.pilot.source_access["SYN-A"].trusted_authorization_sha256
        approved = load_authorization_head(source.private, "SYN-A", head)
        revocation = b"SYNTHETIC W2-05 REVOCATION"
        (source.private / "rights" / "pilot-revocation.txt").write_bytes(revocation)
        revoked = approved.model_copy(update={
            "version": 2, "predecessor_sha256": approved.sha256,
            "state": "revoked", "decided_at_utc": NOW,
            "revoked_by": "SYN-OWNER",
            "revocation_reference": "rights/pilot-revocation.txt",
            "revocation_sha256": hashlib.sha256(revocation).hexdigest(),
        })
        save_authorization_decision(revoked, source.private)
        result = validate_synthetic_pilot(self.pilot, self.audit)
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.source_authorization_status, "rejected_or_revoked",
                         result.reason_codes)
        self.assertFalse(result.synthetic_technical_passed)

    def test_reserved_b_source_role_cannot_be_promoted_to_pilot(self):
        access = self.pilot.source_access["SYN-A"]
        registry = load_private_manifest(access.private_root, access.manifest_sha256)
        reserved_record = registry.get("SYN-A").model_copy(update={
            "provisional_role": "b_reserved", "environment_candidate": "B"})
        reserved_registry = SourceRegistry(
            (reserved_record,), registry.revision, registry.predecessor_sha256)
        reserved_access = replace(access, manifest_sha256=reserved_registry.sha256)
        reserved_pilot = replace(self.pilot, source_access={"SYN-A": reserved_access})
        with patch("egis_soc.incident_scope._manifest_head",
                   return_value=reserved_registry), patch(
                       "egis_soc.pilot_dataset._manifest_head",
                       return_value=reserved_registry):
            result = validate_synthetic_pilot(reserved_pilot, self.audit)
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.gate("source_authorization").reason_code,
                         "source_authorization_denied")
        self.assertFalse(result.synthetic_technical_passed)

    def test_missing_authorization_head_is_pending_and_never_counted(self):
        access = self.pilot.source_access["SYN-A"]
        pending = replace(self.pilot, source_access={
            "SYN-A": replace(access, trusted_authorization_sha256=None)})
        result = validate_synthetic_pilot(pending, self.audit)
        self.assertEqual(result.status, "pending_source_authorization")
        self.assertEqual(result.source_authorization_status, "missing")
        self.assertEqual(result.gate("source_authorization").reason_code,
                         "source_authorization_missing")
        self.assertFalse(result.fully_qualifying_real_pilot)

    def test_changed_lineage_audit_and_artifact_fail_closed(self):
        self.audit.audit_path.write_bytes(b"changed synthetic audit")
        result = validate_synthetic_pilot(self.pilot, self.audit)
        self.assertEqual(result.gate("collection_run_template_lineage").reason_code,
                         "lineage_audit_invalid")
        self.assertEqual(result.status, "rejected")
        artifact = self.helper.fixture.raw_root / "source.jsonl"
        artifact.write_bytes(b"changed synthetic artifact")
        with self.assertRaises(ValueError):
            self.count()
        self.assertEqual(len(tuple((self.helper.fixture.root / "cohort-manifest").glob(
            "*.json"))) if (self.helper.fixture.root / "cohort-manifest").exists() else 0, 0)

    def test_incomplete_annotation_task_never_changes_bundle_count(self):
        fixture = self.helper.fixture
        access = self.pilot.source_access
        registry = load_private_manifest(fixture.private, access["SYN-A"].manifest_sha256)
        repo, task, grant = fixture.annotation_task(self.pilot.validated, access, registry)
        repo.create_task(task, validated=self.pilot.validated,
                         source_access=access, grant=grant)
        self.assertEqual(repo.status(task.task_id, grant=grant), "pending")
        counts = self.count(annotation=AnnotationAuditInput(repo, {
            task.task_id: grant})).counts
        self.assertEqual(counts.synthetic_technical_passed_bundle_count, 1)
        self.assertEqual(counts.completed_critical_fact_annotation_count, 0)
        self.assertEqual(counts.completed_sci_annotation_count, 0)
        self.assertEqual(counts.annotation_count_status,
                         "synthetic_task_approvals_verified")

    def test_separate_approved_fact_and_pair_task_counts_without_gold_read(self):
        fixture = self.helper.fixture
        access = self.pilot.source_access
        registry = load_private_manifest(fixture.private, access["SYN-A"].manifest_sha256)
        repo, pair_task, custodian = fixture.annotation_task(
            self.pilot.validated, access, registry)
        fact_task = AnnotationTask.model_validate(pair_task.model_dump() | {
            "task_id": "SYN-TASK-FACT-W205", "kind": "fact", "item_id": "SYN-FACT-W205",
            "claim": None, "claim_type": None, "claim_source": None,
        })

        def grant(role, principal):
            content = f"SYNTHETIC {role} GRANT".encode()
            name = f"audit/{role}-grant.txt"
            (repo.root / name).write_bytes(content)
            return AnnotationGrant.model_validate(custodian.model_dump() | {
                "role": role, "principal_id": principal,
                "grant_reference": name,
                "grant_sha256": hashlib.sha256(content).hexdigest(),
            })

        annotator = grant("annotator", "SYN-ANN")
        reviewer = grant("reviewer", "SYN-REVIEWER")
        approval = b"SYNTHETIC REVIEW APPROVAL"
        (repo.root / "audit" / "approval.txt").write_bytes(approval)
        for task in (pair_task, fact_task):
            repo.create_task(task, validated=self.pilot.validated,
                             source_access=access, grant=custodian)
            repo.assign(task.task_id, annotator_id="SYN-ANN",
                        assigned_at_utc=task.created_at_utc + timedelta(seconds=1),
                        grant=custodian)
            judgment = InitialJudgment(
                annotation_id=f"SYN-ANN-{task.kind}", annotator_id="SYN-ANN",
                label="supported", evidence_ids=task.evidence_ids,
                rationale="synthetic source supports this limited annotation",
                reason_code="support_versus_inference",
                annotated_at_utc=task.created_at_utc + timedelta(minutes=1),
                statement="A synthetic login was recorded" if task.kind == "fact" else None,
                criticality="medium" if task.kind == "fact" else None,
                observability="observable" if task.kind == "fact" else None,
            )
            repo.record_initial(task.task_id, judgment, grant=annotator)
            repo.approve(
                task.task_id, reviewer_id="SYN-REVIEWER",
                reviewed_at_utc=task.created_at_utc + timedelta(minutes=2),
                approval_reference="audit/approval.txt",
                approval_sha256=hashlib.sha256(approval).hexdigest(),
                validated=self.pilot.validated, source_access=access,
                grant=reviewer,
            )
        report = self.count(annotation=AnnotationAuditInput(repo, {
            pair_task.task_id: custodian, fact_task.task_id: custodian,
        }))
        self.assertEqual(report.counts.completed_critical_fact_annotation_count, 1)
        self.assertEqual(report.counts.completed_sci_annotation_count, 1)
        self.assertEqual(report.counts.human_approved_qualifying_pilot_count, 0)
        self.assertEqual(report.counts.w2_05_milestone_count, 0)
        self.assertNotIn(b"A synthetic login was recorded", report.manifest_path.read_bytes())
        original = repo._db.execute(
            "SELECT body FROM approved_pairs WHERE task_id = ?", (pair_task.task_id,),
        ).fetchone()[0]
        repo._db.execute(
            "UPDATE approved_pairs SET body = ? WHERE task_id = ?",
            (b"{}", pair_task.task_id),
        )
        repo._db.commit()
        with self.assertRaises(ValueError):
            self.count(annotation=AnnotationAuditInput(repo, {
                pair_task.task_id: custodian, fact_task.task_id: custodian,
            }))
        repo._db.execute(
            "UPDATE approved_pairs SET body = ? WHERE task_id = ?",
            (original, pair_task.task_id),
        )
        repo._db.commit()
        repo._db.execute(
            "UPDATE audit_events SET body = ? WHERE task_id = ? AND kind = 'approved'",
            (b"{}", pair_task.task_id),
        )
        repo._db.commit()
        with self.assertRaises(ValueError):
            self.count(annotation=AnnotationAuditInput(repo, {
                pair_task.task_id: custodian, fact_task.task_id: custodian,
            }))

    def _two_pilots(self, *, shared_original=False, shared_run=False):
        fixture = accepted_fixture.AcceptedEvidenceTests(
            "test_policy_bound_event_reaches_reviewed_incident")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        first_line = windows_line()
        second_line = windows_line(event_id=4688, event_data={
            "NewProcessName": "SYN-SECOND-PROCESS", "ProcessId": "42"})
        prepared = fixture.direct(raw=first_line, source_bytes=first_line + second_line)
        registry, head, _locator, _scope, _context, _handoff, first_identity = prepared
        self.assertEqual(fixture.accept(prepared).status, "accepted")
        second_locator = SourceLineLocator(
            2, len(first_line), len(second_line), hashlib.sha256(second_line).hexdigest())
        second_identity = fixture.identity(
            registry, ordinal=2, offset=len(first_line), length=len(second_line),
            raw_sha=second_locator.raw_sha256, incident="SYN-INC-2")
        locator_ref = second_locator.snapshot_ref(
            "SYN-A", registry.get("SYN-A").persisted_sha256)
        scope, context = fixture.scope(
            registry, raw_sha=second_locator.raw_sha256, locator_ref=locator_ref,
            evidence_id=second_identity.evidence_id, incident="SYN-INC-2",
            name="scope2.json")
        handoff = normalize_registered_line(
            registry=registry, candidate_id="SYN-A", locator=second_locator,
            scope=scope, context=context, source_format="windows_jsonl",
            source_private_root=fixture.private, source_raw_root=fixture.raw_root,
            trusted_authorization_sha256=head)
        second_prepared = (registry, head, second_locator, scope, context, handoff,
                           second_identity)
        self.assertEqual(fixture.accept(second_prepared).status, "accepted")
        pilots = []
        for index, identity in enumerate((first_identity, second_identity), 1):
            incident = "SYN-INC" if index == 1 else "SYN-INC-2"
            reviewed, access = fixture.reviewed_access(
                identity.evidence_id, registry, head, incident=incident)
            validated = SyntheticIncidentScopeValidator(fixture.store).validate(
                reviewed, source_access=access)
            original = "1" if index == 1 or shared_original else "2"
            run = "1" if index == 1 or shared_run else "2"
            root = lineage_fixture.root(
                index, artifact_id=f"SYN-ROOT-PILOT-{index}", incident_id=incident,
                original_key=GroupKey("synthetic:original", original),
                run_key=GroupKey("synthetic:run", run),
                collection_key=GroupKey("synthetic:collection", "SYN-COLLECTION"))
            source_key = fixture.store._db.execute(
                "SELECT source_event_key FROM synthetic_accepted_events WHERE evidence_id = ?",
                (identity.evidence_id,)).fetchone()[0]
            event = lineage_fixture.child(
                root, identity.evidence_id,
                source_event_key=GroupKey("synthetic:source-event", source_key),
                event_hash=validated.timeline[0].provenance.sha256)
            pilots.append(SyntheticPilotLineage(validated, access, root, (event,)))
        plan = lineage_fixture.AssignmentPlan(
            "synthetic-w2-09-v1", "synthetic-cohort-seed", (2, 0, 0), (1, 0, 0, 1))
        policy = lineage_fixture.AuditPolicy("synthetic-w2-09-audit-v1", "0.9", 1000)
        audit = audit_synthetic_development_lineage(
            store=fixture.store, pilots=tuple(pilots), descendants=(), reviewed_links=(),
            plan=plan, audit_policy=policy, recorded_at_utc=NOW,
            audit_root=fixture.root / "two-pilot-lineage")
        return audit

    def test_related_bundles_share_component_but_keep_distinct_originals(self):
        audit = self._two_pilots(shared_run=True)
        report = count_synthetic_pilot_dataset(audit, recorded_at_utc=NOW)
        self.assertEqual(report.counts.candidate_incident_count, 2)
        self.assertEqual(report.counts.canonical_accepted_event_count, 2)
        self.assertEqual(report.counts.synthetic_technical_passed_bundle_count, 2)
        self.assertEqual(report.counts.distinct_original_incident_count, 2)
        self.assertEqual(report.counts.distinct_lineage_component_count, 1)
        self.assertEqual(report.counts.human_approved_qualifying_pilot_count, 0)

    def test_same_original_incident_is_quarantined_from_technical_count(self):
        audit = self._two_pilots(shared_original=True)
        report = count_synthetic_pilot_dataset(audit, recorded_at_utc=NOW)
        self.assertEqual(report.counts.candidate_incident_count, 2)
        self.assertEqual(report.counts.synthetic_technical_passed_bundle_count, 0)
        self.assertEqual(report.counts.distinct_original_incident_count, 0)
        self.assertTrue(all("duplicate_original_incident" in item.reason_codes
                            for item in report.validations))


if __name__ == "__main__":
    unittest.main()
