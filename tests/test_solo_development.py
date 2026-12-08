"""D-020 synthetic gate tests. These fixtures are not human approvals or pilots."""

import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

from egis_soc.evaluation_boundary import require_access
from egis_soc.development_review import (
    DevelopmentEvidenceSnapshot, DevelopmentReviewEvent, DevelopmentReviewStore,
    DevelopmentReviewUnit, owner_action_content,
)
from egis_soc.solo_development_authorization import (
    SoloDevelopmentDecision, load_solo_development_head,
    save_solo_development_decision, verify_solo_development_authorization,
)
from egis_soc.source_authorization import SourceAuthorizationDecision
from egis_soc.source_registry import CandidateSpec, SourceRegistry, save_private_manifest


NOW = datetime(2026, 10, 23, 10, 0, tzinfo=timezone.utc)
RAW = b"synthetic-source-bytes-not-real-telemetry\n"


class SoloDevelopmentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.private = self.root / "source-private"
        self.private.mkdir()
        self.raw = self.root / "raw"
        self.raw.mkdir()
        (self.raw / "sample.bin").write_bytes(RAW)
        (self.private / "rights.txt").write_bytes(b"synthetic acquisition review")
        self.registry = self._acquired()
        self.documents = {}
        for name in ("approval", "a-rights", "lineage", "custody", "boundary", "id-policy"):
            content = f"synthetic {name} document for gate tests".encode()
            reference = f"{name}.txt"
            (self.private / reference).write_bytes(content)
            self.documents[name] = (reference, hashlib.sha256(content).hexdigest())
        self.decision = self._decision()
        save_solo_development_decision(self.decision, self.private)
        self.review_root = self.root / "development-review"
        self.review_root.mkdir()
        self.store = DevelopmentReviewStore(self.review_root, source_private_root=self.private)

    def _acquired(self, *, role="a_candidate"):
        spec = CandidateSpec(
            candidate_id="SYN-A", source_kind="homelab",
            source_reference="homelab://synthetic/SYN-A",
            artifact_reference="homelab://synthetic/SYN-A/sample.bin",
            upstream_revision="synthetic", license_status="identified",
            license_name="synthetic-test-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            environment_candidate="A" if role == "a_candidate" else "B",
            provisional_role=role, parent_dataset_id="SYN-DATASET",
            collection_id="SYN-COLLECTION", scenario_family="synthetic",
        )
        registry = SourceRegistry().register(spec, actor="synthetic", at_utc=NOW)
        save_private_manifest(registry, self.private)
        registry = registry.begin_rights_review("SYN-A", actor="synthetic", at_utc=NOW)
        save_private_manifest(registry, self.private)
        registry = registry.approve_acquisition(
            "SYN-A", private_root=self.private, evidence_ref="rights.txt",
            reviewer="synthetic", permission_scope="synthetic fixture only",
            reviewed_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.private)
        registry = registry.register_artifact(
            "SYN-A", raw_root=self.raw, private_root=self.private,
            raw_ref="sample.bin", custodian="synthetic", method="synthetic_fixture",
            acquired_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.private)
        return registry

    def _decision(self, **changes):
        record = self.registry.get("SYN-A")
        fields = dict(
            decision_id="SYN-SOLO-1", version=1, state="approved",
            candidate_id="SYN-A", source_manifest_sha256=self.registry.sha256,
            artifact_reference=record.artifact_reference,
            artifact_sha256=record.persisted_sha256, owner_id="Minh An",
            partition="train", approval_reference=self.documents["approval"][0],
            approval_sha256=self.documents["approval"][1],
            rights_reference=self.documents["a-rights"][0],
            rights_sha256=self.documents["a-rights"][1],
            lineage_reference=self.documents["lineage"][0],
            lineage_sha256=self.documents["lineage"][1],
            custody_reference=self.documents["custody"][0],
            custody_sha256=self.documents["custody"][1],
            boundary_reference=self.documents["boundary"][0],
            boundary_sha256=self.documents["boundary"][1],
            evidence_id_policy_reference=self.documents["id-policy"][0],
            evidence_id_policy_sha256=self.documents["id-policy"][1],
            limitations="synthetic fixture only; no real A use or confirmatory gold",
            decided_at_utc=NOW + timedelta(minutes=1),
        )
        return SoloDevelopmentDecision(**(fields | changes))

    def _verify(self, *, head=None, partition="train"):
        return verify_solo_development_authorization(
            self.registry, "SYN-A", private_root=self.private, raw_root=self.raw,
            trusted_head_sha256=head or self.decision.sha256, partition=partition,
        )

    def _unit(self, **changes):
        snapshot = DevelopmentEvidenceSnapshot(
            candidate_id="SYN-A", tenant_id="SYN-TENANT", incident_id="SYN-INC",
            partition="train", source_manifest_sha256=self.registry.sha256,
            evidence_ids=("SYN-E-1",),
        )
        content = snapshot.serialize()
        (self.private / "snapshot.json").write_bytes(content)
        fields = dict(
            task_id="SYN-TASK", kind="pair", item_id="SYN-PAIR",
            candidate_id="SYN-A", tenant_id="SYN-TENANT", incident_id="SYN-INC",
            partition="train", solo_decision_sha256=self.decision.sha256,
            snapshot_reference="snapshot.json",
            snapshot_sha256=hashlib.sha256(content).hexdigest(),
            evidence_ids=("SYN-E-1",), statement="Synthetic source claim",
            source_origin="ai_proposal", created_at_utc=NOW + timedelta(minutes=2),
        )
        return DevelopmentReviewUnit(**(fields | changes))

    def _create(self, task=None):
        return self.store.create(task or self._unit(), registry=self.registry,
                                 raw_root=self.raw,
                                 trusted_solo_head_sha256=self.decision.sha256)

    def _review(self, head, **changes):
        supplied_content = changes.pop("action_content", None)
        fields = dict(
            trusted_audit_head_sha256=head, registry=self.registry, raw_root=self.raw,
            trusted_solo_head_sha256=self.decision.sha256, actor_id="Minh An",
            at_utc=NOW + timedelta(minutes=3), label="supported",
            evidence_ids=("SYN-E-1",), reason_code="support_versus_inference",
            rationale="Synthetic fixture assertion is bounded by its fixed evidence",
            approval_reference=f"owner-action-{head}.json",
        )
        fields.update(changes)
        previous = self.store.history("SYN-TASK", trusted_audit_head_sha256=head)[-1]
        action = DevelopmentReviewEvent(
            sequence=previous.sequence + 1, predecessor_sha256=head,
            task=previous.task, status="OWNER_HUMAN_REVIEWED",
            actor_id=fields["actor_id"], at_utc=fields["at_utc"],
            label=fields["label"], evidence_ids=fields["evidence_ids"],
            reason_code=fields["reason_code"], rationale=fields["rationale"],
            approval_reference=fields["approval_reference"],
            approval_sha256="0" * 64,
            observability=fields.get("observability"),
            criticality=fields.get("criticality"),
            uncertainty=fields.get("uncertainty"),
        )
        content = supplied_content if supplied_content is not None else owner_action_content(action)
        (self.private / fields["approval_reference"]).write_bytes(content)
        fields.setdefault("approval_sha256", hashlib.sha256(content).hexdigest())
        return self.store.owner_review("SYN-TASK", **fields)

    def test_explicit_solo_export_is_metadata_only_and_v1_stays_distinct(self):
        self.assertEqual(self._verify().owner_id, "Minh An")
        payload = self.registry.export_a_development_solo(
            candidate_id="SYN-A", private_root=self.private, raw_root=self.raw,
            trusted_solo_head_sha256=self.decision.sha256, partition="train",
        )
        self.assertEqual(json.loads(payload)["review_mode"], "solo_owner")
        self.assertNotIn(RAW, payload)
        self.assertNotIn(b"raw_artifact_ref", payload)
        self.assertNotIn(b"owner-action", payload)
        self.assertEqual(json.loads(self.registry.export_a_development())["a_artifacts"], [])
        with self.assertRaises((ValueError, PermissionError)):
            self.registry.export_a_development(
                candidate_id="SYN-A", private_root=self.private, raw_root=self.raw,
                trusted_authorization_sha256=self.decision.sha256,
            )

    def test_solo_cannot_unseal_heldout_or_ood_or_export_b(self):
        b_spec = CandidateSpec(
            candidate_id="SYN-B", source_kind="public",
            source_reference="https://example.invalid/synthetic/b",
            artifact_reference="https://example.invalid/synthetic/b.bin",
            upstream_revision="synthetic", license_status="identified",
            license_name="synthetic-test-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            environment_candidate="B", provisional_role="b_reserved",
            scenario_family="synthetic",
        )
        b_registry = SourceRegistry().register(b_spec, actor="synthetic", at_utc=NOW)
        with self.assertRaises(PermissionError):
            verify_solo_development_authorization(
                b_registry, "SYN-B", private_root=self.private, raw_root=self.raw,
                trusted_head_sha256=self.decision.sha256, partition="train",
            )
        for heldout in ("heldout_a", "heldout_b"):
            with self.subTest(heldout=heldout), self.assertRaises(PermissionError):
                require_access("development", heldout)
            with self.subTest(heldout=heldout), self.assertRaises(PermissionError):
                require_access("development", heldout, gold=True)
        with self.assertRaises(PermissionError):
            require_access("development", "train", gold=True)
        for partition in ("heldout_a", "heldout_b", "ood", "test"):
            with self.subTest(partition=partition), self.assertRaises(ValidationError):
                self._decision(partition=partition)
            with self.subTest(partition=partition), self.assertRaises(ValidationError):
                self._unit(partition=partition)
            with self.subTest(partition=partition), self.assertRaises((ValueError, PermissionError)):
                self._verify(partition=partition)
        with self.assertRaises(ValidationError):
            self._decision(raw_redistribution=True)
        with self.assertRaises(ValidationError):
            self._decision(review_mode="independent")
        with self.assertRaises(ValidationError):
            self._decision(purpose="confirmatory_gold")

    def test_missing_changed_source_or_owner_evidence_blocks_export(self):
        (self.private / "boundary.txt").write_bytes(b"changed")
        with self.assertRaises(PermissionError):
            self._verify()
        (self.private / "boundary.txt").write_bytes(
            b"synthetic boundary document for gate tests")
        (self.raw / "sample.bin").write_bytes(b"changed source")
        with self.assertRaises((ValueError, PermissionError)):
            self._verify()

    def test_stale_revoked_and_forked_decisions_fail_closed(self):
        self.assertEqual(load_solo_development_head(
            self.private, "SYN-A", self.decision.sha256), self.decision)
        (self.private / "revocation.txt").write_bytes(b"synthetic revocation")
        revoked = self._decision(
            version=2, predecessor_sha256=self.decision.sha256,
            state="revoked", decided_at_utc=NOW + timedelta(minutes=4),
            revoked_by="Minh An", revocation_reference="revocation.txt",
            revocation_sha256=hashlib.sha256(b"synthetic revocation").hexdigest(),
        )
        save_solo_development_decision(revoked, self.private)
        with self.assertRaises(ValueError):
            self._verify()
        with self.assertRaises(PermissionError):
            self._verify(head=revoked.sha256)

    def test_ai_proposal_cannot_become_gold_without_owner_action(self):
        head = self._create()
        history = self.store.history("SYN-TASK", trusted_audit_head_sha256=head)
        self.assertEqual(history[-1].status, "AI_PROPOSED")
        self.assertFalse(hasattr(self.store, "read_gold"))
        self.assertFalse(hasattr(self.store, "read_pairs"))
        self.assertFalse(hasattr(self.store, "unseal"))
        with self.assertRaises(PermissionError):
            self.store.read_development_review(
                "SYN-TASK", trusted_audit_head_sha256=head,
                registry=self.registry, raw_root=self.raw,
                trusted_solo_head_sha256=self.decision.sha256,
            )
        with self.assertRaises(PermissionError):
            self._review(head, actor_id="invented-independent-reviewer")
        with self.assertRaises(PermissionError):
            self._review(head, approval_sha256="0" * 64)
        with self.assertRaises(PermissionError):
            self._review(head, action_content=b"generic approval unrelated to this judgment")

    def test_owner_review_and_correction_keep_history_and_snapshot(self):
        head = self._create()
        reviewed = self._review(head)
        event = self.store.read_development_review(
            "SYN-TASK", trusted_audit_head_sha256=reviewed,
            registry=self.registry, raw_root=self.raw,
            trusted_solo_head_sha256=self.decision.sha256,
        )
        self.assertEqual((event.status, event.actor_id, event.review_mode),
                         ("OWNER_HUMAN_REVIEWED", "Minh An", "solo_owner"))
        corrected = self._review(
            reviewed, at_utc=NOW + timedelta(minutes=4), label="insufficient",
            rationale="Synthetic correction after rereview",
        )
        history = self.store.history("SYN-TASK", trusted_audit_head_sha256=corrected)
        self.assertEqual([item.label for item in history], [None, "supported", "insufficient"])
        with self.assertRaises(ValueError):
            self.store.history("SYN-TASK", trusted_audit_head_sha256=reviewed)
        (self.private / history[1].approval_reference).write_bytes(b"changed action record")
        with self.assertRaises(PermissionError):
            self.store.read_development_review(
                "SYN-TASK", trusted_audit_head_sha256=corrected,
                registry=self.registry, raw_root=self.raw,
                trusted_solo_head_sha256=self.decision.sha256,
            )

    def test_cross_scope_and_changed_snapshot_block_review(self):
        with self.assertRaises(PermissionError):
            self._create(self._unit(tenant_id="OTHER-TENANT"))
        with self.assertRaises(PermissionError):
            self._create(self._unit(created_at_utc=NOW))
        head = self._create()
        with self.assertRaises(ValueError):
            self._review(head, evidence_ids=("OTHER-EVIDENCE",))
        (self.private / "snapshot.json").write_bytes(b"changed")
        with self.assertRaises(PermissionError):
            self._review(head)

    def test_critical_fact_requires_source_origin_and_manual_eligibility_review(self):
        with self.assertRaises(ValidationError):
            self._unit(kind="critical_fact", source_origin="ai_proposal")
        task = self._unit(kind="critical_fact", source_origin="source_timeline")
        head = self._create(task)
        with self.assertRaises(ValueError):
            self._review(head)
        reviewed = self._review(head, observability="observable", criticality="medium")
        self.assertEqual(self.store.history(
            "SYN-TASK", trusted_audit_head_sha256=reviewed)[-1].status,
            "OWNER_HUMAN_REVIEWED",
        )

    def test_v1_same_person_approval_still_rejected(self):
        with self.assertRaises(ValidationError):
            SourceAuthorizationDecision(
                decision_id="SYN-V1", version=1, state="approved",
                candidate_id="SYN-A", source_manifest_sha256=self.registry.sha256,
                artifact_reference=self.registry.get("SYN-A").artifact_reference,
                artifact_sha256=self.registry.get("SYN-A").persisted_sha256,
                authorized_use="a_development_export", rights_scope="a_development",
                owner_id="Minh An", reviewer_id="Minh An",
                approval_reference=self.documents["approval"][0],
                approval_sha256=self.documents["approval"][1],
                rights_reference=self.documents["a-rights"][0],
                rights_sha256=self.documents["a-rights"][1],
                lineage_disposition="reviewed_for_a_pilot",
                lineage_reference=self.documents["lineage"][0],
                lineage_sha256=self.documents["lineage"][1],
                privacy_custody_reference=self.documents["custody"][0],
                privacy_custody_sha256=self.documents["custody"][1],
                privacy_custody_status="approved", decided_at_utc=NOW,
            )


if __name__ == "__main__":
    unittest.main()
