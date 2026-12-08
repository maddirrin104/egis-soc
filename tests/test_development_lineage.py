"""W2-09 development lineage checks using only generated synthetic evidence."""

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.development_lineage import (
    SyntheticPilotLineage, audit_synthetic_development_lineage,
    require_train_mutation,
)
from egis_soc.evaluation_boundary import require_access
from egis_soc.incident_scope import SyntheticIncidentScopeValidator
from egis_soc.lineage import GroupKey, LineageGraph, LineageRecord, ReviewedLink
from egis_soc.split_freeze import (
    AssignmentPlan, AuditPolicy, assign_components, audit_leakage,
    proposed_split_manifest,
)
from egis_soc.source_authorization import (
    load_authorization_head, save_authorization_decision,
)
import test_accepted_evidence as accepted_fixture


NOW = datetime(2026, 10, 22, tzinfo=timezone.utc)


def key(kind, value):
    return GroupKey(f"synthetic:{kind}", value)


def root(number, *, environment="A", **changes):
    values = dict(
        artifact_id=f"SYN-ROOT-{number}", kind="incident",
        incident_id=f"SYN-INC-{number}", tenant_id="SYN-TENANT",
        environment=environment, original_key=key("original", str(number)),
        simulation_status="simulated", run_key=key("run", str(number)),
        concrete_template_key=key("template", f"concrete-v1-procedure-{number}"),
        collection_key=key("collection", str(number)),
        parent_dataset_status="none_attested", source_family="synthetic",
        operator_id=f"SYN-OP-{environment}", pipeline_id=f"SYN-PIPE-{environment}",
        rights_status="cleared", rights_basis="independent",
        rights_evidence_ref=f"synthetic:rights:{number}",
        b_review="eligible" if environment == "B" else None,
        b_review_reference=f"synthetic:b-review:{number}" if environment == "B" else None,
    )
    return LineageRecord(**(values | changes))


def child(parent, name, *, kind="event", **changes):
    values = dict(
        artifact_id=name, kind=kind, incident_id=parent.incident_id,
        tenant_id=parent.tenant_id, environment=parent.environment,
        parent_ids=(parent.artifact_id,), rights_basis="inherited",
        rights_inherited_from=parent.artifact_id,
        rights_evidence_ref=f"synthetic:inheritance:{name}",
    )
    if kind == "event":
        values["source_event_key"] = key("source-event", name)
        values["event_hash"] = hashlib.sha256(name.encode()).hexdigest()
    return LineageRecord(**(values | changes))


class DevelopmentLineageTests(unittest.TestCase):
    def setUp(self):
        # Reuse the W2-03 accepted-evidence fixture; its generated files live
        # only in a temporary directory and it does not inspect real O5 data.
        fixture = accepted_fixture.AcceptedEvidenceTests(
            "test_policy_bound_event_reaches_reviewed_incident")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        prepared = fixture.direct()
        registry, head, _locator, _scope, _context, _handoff, identity = prepared
        self.assertEqual(fixture.accept(prepared).status, "accepted")
        reviewed, access = fixture.reviewed_access(identity.evidence_id, registry, head)
        validated = SyntheticIncidentScopeValidator(fixture.store).validate(
            reviewed, source_access=access,
        )
        self.root = root(
            1, artifact_id="SYN-ROOT-PILOT", incident_id="SYN-INC",
            collection_key=key("collection", "SYN-COLLECTION"),
        )
        source_key = fixture.store._db.execute(
            "SELECT source_event_key FROM synthetic_accepted_events WHERE evidence_id = ?",
            (identity.evidence_id,),
        ).fetchone()[0]
        self.event = child(
            self.root, identity.evidence_id,
            source_event_key=key("source-event", source_key),
            event_hash=validated.timeline[0].provenance.sha256,
        )
        self.pilot = SyntheticPilotLineage(validated, access, self.root, (self.event,))
        self.plan = AssignmentPlan(
            "synthetic-w2-09-v1", "synthetic-seed", (1, 0, 0), (1, 0, 0, 1),
        )
        self.policy = AuditPolicy("synthetic-w2-09-audit-v1", "0.9", 1000)
        self.audit_root = fixture.root / "synthetic-lineage-audit"

    def audit(self, *, pilot=None, descendants=(), links=(), prior_states=None):
        return audit_synthetic_development_lineage(
            store=self.fixture.store, pilots=(pilot or self.pilot,),
            descendants=descendants, reviewed_links=links,
            plan=self.plan, audit_policy=self.policy,
            recorded_at_utc=NOW, audit_root=self.audit_root,
            prior_states=prior_states,
        )

    def test_policy_accepted_pilot_has_stable_proposed_manifest_and_dated_safe_log(self):
        first = self.audit()
        second = self.audit()
        self.assertEqual(first.proposed_manifest.lifecycle, "proposed")
        self.assertEqual(first.proposed_manifest.manifest_id,
                         second.proposed_manifest.manifest_id)
        self.assertEqual(first.graph.lineage_graph_sha256, second.graph.lineage_graph_sha256)
        self.assertEqual(first.audit_path, second.audit_path)
        self.assertEqual(first.audit_sha256, second.audit_sha256)
        self.assertEqual(len(tuple(self.audit_root.glob("*.json"))), 1)
        summary = json.loads(first.audit_path.read_bytes())
        self.assertFalse(summary["final_evaluation_frozen"])
        self.assertEqual(summary["state_counts"]["train"], 1)
        self.assertEqual(summary["state_counts"]["heldout_b"], 0)
        self.assertEqual(summary["blocked_reasons"], [])
        self.assertNotIn(self.pilot.validated.bundle.incident_id,
                         first.audit_path.read_text(encoding="utf-8"))
        self.assertNotIn(self.event.artifact_id,
                         first.audit_path.read_text(encoding="utf-8"))
        self.assertIn(self.event.artifact_id, first.train_artifact_ids)
        first.require_train_mutation(self.event.artifact_id)

    def test_descendant_inherits_partition_and_cannot_change_provenance(self):
        mutation = child(self.event, "SYN-MUTATION-1", kind="mutation")
        result = self.audit(descendants=(mutation,))
        self.assertEqual(result.split.partition_for_artifact(result.graph, mutation.artifact_id),
                         result.split.partition_for_artifact(result.graph, self.root.artifact_id))
        self.assertEqual(result.split.partition_for_artifact(result.graph, mutation.artifact_id),
                         "train")
        self.assertEqual(result.graph.records[self.event.artifact_id].event_hash,
                         self.pilot.validated.timeline[0].provenance.sha256)
        with self.assertRaisesRegex(ValueError, "accepted evidence provenance"):
            self.audit(pilot=replace(self.pilot, event_records=(replace(
                self.event, event_hash="0" * 64),)))
        with self.assertRaisesRegex(ValueError, "accepted evidence provenance"):
            self.audit(pilot=replace(self.pilot, event_records=(replace(
                self.event, source_event_key=key("source-event", "forged")),)))

    def test_missing_lineage_quarantines_and_blocks_mutation(self):
        missing = replace(self.root, run_key=None)
        pilot = replace(self.pilot, root=missing,
                        event_records=(replace(self.event, parent_ids=(missing.artifact_id,)),))
        result = self.audit(pilot=pilot)
        self.assertEqual(result.split.partition_for_artifact(result.graph, missing.artifact_id),
                         "quarantine")
        self.assertEqual(result.train_artifact_ids, ())
        with self.assertRaises(PermissionError):
            result.require_train_mutation(self.event.artifact_id)

    def test_prior_cross_partition_link_fails_closed_and_is_logged(self):
        result = self.audit(prior_states={self.root.artifact_id: "validation",
                                          self.event.artifact_id: "train"})
        self.assertIsNone(result.proposed_manifest)
        self.assertIn("previously_separate_lineage_merged", result.blocked_reasons)
        with self.assertRaises(PermissionError):
            _ = result.train_artifact_ids
        with self.assertRaises(PermissionError):
            result.require_train_mutation(self.event.artifact_id)
        self.assertIn("previously_separate_lineage_merged",
                      json.loads(result.audit_path.read_bytes())["blocked_reasons"])
        moved = self.audit(prior_states={self.root.artifact_id: "validation",
                                         self.event.artifact_id: "validation"})
        self.assertIn("prior_partition_changed", moved.blocked_reasons)

    def test_gold_unbound_incident_and_non_synthetic_inputs_are_denied(self):
        with self.assertRaisesRegex(PermissionError, "evaluation-gold"):
            self.audit(descendants=(child(self.event, "SYN-GOLD", kind="gold_fact"),))
        with self.assertRaisesRegex(ValueError, "bound to W2-04"):
            self.audit(descendants=(root(2),))
        with self.assertRaisesRegex(PermissionError, "synthetic"):
            self.audit(descendants=(child(self.event, "REAL-MUTATION", kind="mutation"),))
        with self.assertRaises(PermissionError):
            require_access("development", "heldout_a")
        with self.assertRaises(PermissionError):
            require_access("development", "heldout_b", gold=True)

    def test_exact_keys_group_and_broad_family_does_not(self):
        first, second, third, fourth, independent = (root(number) for number in range(1, 6))
        second = replace(second, original_key=first.original_key)
        third = replace(third, run_key=first.run_key)
        fourth = replace(fourth, concrete_template_key=third.concrete_template_key)
        linked = LineageGraph([independent, fourth, third, second, first])
        self.assertEqual(len(linked.components()), 2)
        joined = next(item for item in linked.components() if first.artifact_id in item.artifact_ids)
        self.assertEqual(len(joined.incident_ids), 4)
        self.assertNotIn(independent.artifact_id, joined.artifact_ids)
        copied = replace(independent, parent_collection_key=first.collection_key)
        self.assertEqual(len(LineageGraph([first, copied]).components()), 1)
        separate = LineageGraph([first, independent])
        self.assertEqual(len(separate.components()), 2)
        reviewed = ReviewedLink(first.artifact_id, independent.artifact_id,
                                "concrete_template", "synthetic:review", "SYN-REVIEWER")
        self.assertEqual(len(LineageGraph([first, independent], [reviewed]).components()), 1)

    def test_duplicate_event_and_snapshot_signals_block_cross_partition(self):
        first, second = root(1), root(2)
        digest = hashlib.sha256(b"same synthetic snapshot").hexdigest()
        event_a = child(first, "SYN-EVENT-A", event_hash=digest)
        event_b = child(second, "SYN-EVENT-B", event_hash=digest)
        graph = LineageGraph([first, second, event_a, event_b])
        plan = AssignmentPlan("synthetic-w2-09-v1", "seed", (1, 0, 1), (1, 0, 1, 1),
                              (second.collection_key,))
        split = assign_components(graph, plan)
        report = audit_leakage(graph, split, audit_policy=self.policy)
        self.assertTrue(report.active_blocked)
        self.assertIn("event_hash", {item.signal for item in report.findings})
        same_source = replace(event_b, source_event_key=event_a.source_event_key)
        joined = LineageGraph([first, second, event_a, same_source])
        self.assertEqual(len(joined.components()), 1)

    def test_perturbation_cannot_create_independent_b(self):
        first = root(1)
        with self.assertRaisesRegex(ValueError, "scope/environment differ"):
            LineageGraph([first, child(first, "SYN-RELABELED-B", kind="perturbation",
                                       environment="B")])
        b = root(2, environment="B", original_key=first.original_key,
                 operator_id="SYN-INDEPENDENT-OP", pipeline_id="SYN-INDEPENDENT-PIPE")
        graph = LineageGraph([first, b])
        split = assign_components(graph, self.plan)
        self.assertEqual(split.partition_for_artifact(graph, b.artifact_id), "quarantine")

    def test_mutation_gate_rejects_validation_test_and_ood(self):
        roots = [root(number) for number in range(1, 4)] + [root(4, environment="B")]
        graph = LineageGraph(roots)
        plan = AssignmentPlan("synthetic-w2-09-v1", "seed", (1, 1, 1), (1, 1, 1, 1),
                              (roots[2].collection_key,))
        split = assign_components(graph, plan)
        by_state = {split.partition_for_artifact(graph, item.artifact_id): item.artifact_id
                    for item in roots}
        self.assertEqual(set(by_state), {"train", "validation", "heldout_a", "heldout_b"})
        require_train_mutation(graph, split, by_state["train"])
        for state in ("validation", "heldout_a", "heldout_b"):
            with self.subTest(state=state), self.assertRaises(PermissionError):
                require_train_mutation(graph, split, by_state[state])
        self.assertEqual(proposed_split_manifest(graph, split, plan).lifecycle, "proposed")

    def test_audit_log_rejects_tampering_and_real_policy_promotion(self):
        result = self.audit()
        self.assertIn("20261022T", result.audit_path.name)
        result.audit_path.write_bytes(b"tampered audit record")
        with self.assertRaisesRegex(ValueError, "existing audit record differs"):
            self.audit()
        with self.assertRaises(PermissionError):
            audit_synthetic_development_lineage(
                store=self.fixture.store, pilots=(self.pilot,), descendants=(),
                reviewed_links=(), plan=replace(self.plan, policy_version="real-v1"),
                audit_policy=self.policy, recorded_at_utc=NOW,
                audit_root=self.audit_root,
            )
        with self.assertRaises(PermissionError):
            audit_synthetic_development_lineage(
                store=self.fixture.store, pilots=(self.pilot,), descendants=(),
                reviewed_links=(), plan=self.plan,
                audit_policy=replace(self.policy, review_status="owner_reviewed",
                                     owner_review_ref="synthetic:pretend"),
                recorded_at_utc=NOW, audit_root=self.audit_root,
            )

    def test_mutated_in_memory_graph_cannot_reuse_the_audit(self):
        result = self.audit()
        result.graph.records[self.event.artifact_id] = replace(
            self.event, event_hash="0" * 64)
        with self.assertRaisesRegex(PermissionError, "lineage graph changed"):
            _ = result.train_artifact_ids
        with self.assertRaisesRegex(PermissionError, "lineage graph changed"):
            result.require_train_mutation(self.event.artifact_id)

    def test_revoked_source_cannot_reuse_prior_train_release(self):
        result = self.audit()
        self.assertIn(self.event.artifact_id, result.train_artifact_ids)
        head = self.pilot.source_access["SYN-A"].trusted_authorization_sha256
        approved = load_authorization_head(self.fixture.private, "SYN-A", head)
        revocation = b"SYNTHETIC REVOKED AFTER LINEAGE AUDIT"
        (self.fixture.private / "rights" / "lineage-revocation.txt").write_bytes(revocation)
        revoked = approved.model_copy(update={
            "version": 2, "predecessor_sha256": approved.sha256,
            "state": "revoked", "decided_at_utc": NOW,
            "revoked_by": "SYN-OWNER",
            "revocation_reference": "rights/lineage-revocation.txt",
            "revocation_sha256": hashlib.sha256(revocation).hexdigest(),
        })
        save_authorization_decision(revoked, self.fixture.private)
        with self.assertRaisesRegex(PermissionError, "no longer verifies"):
            _ = result.train_artifact_ids
        with self.assertRaisesRegex(PermissionError, "no longer verifies"):
            result.require_train_mutation(self.event.artifact_id)


if __name__ == "__main__":
    unittest.main()
