"""W2-11 mutations remain synthetic, train-only and unlabeled."""

import hashlib
import unittest

from egis_soc.schemas import ClaimEvidencePair, EvaluationClaimEvidencePair
from egis_soc.source_authorization import load_authorization_head, save_authorization_decision
from egis_soc.train_mutations import propose_train_mutation
import test_development_lineage as lineage_fixture


class TrainMutationTests(unittest.TestCase):
    def setUp(self):
        fixture = lineage_fixture.DevelopmentLineageTests(
            "test_policy_accepted_pilot_has_stable_proposed_manifest_and_dated_safe_log")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.parent = lineage_fixture.child(fixture.root, "SYN-PAIR-1", kind="pair")
        self.audit = fixture.audit(descendants=(self.parent,))
        bundle = fixture.pilot.validated.bundle
        self.pair = ClaimEvidencePair(
            pair_id=self.parent.artifact_id, incident_id=bundle.incident_id,
            tenant_id=bundle.tenant_id, claim="Host alpha started process beta at 10:00",
            evidence_ids=bundle.evidence_ids, claim_type="observed_event",
            label="supported", annotation_source="synthetic_train_reviewed",
            claim_source="synthetic_source_diagnostic",
        )

    def mutate(self, pair=None, audit=None, **changes):
        args = dict(field="host", start=5, expected="alpha", replacement="gamma", seed=7)
        args.update(changes)
        return propose_train_mutation(audit or self.audit, pair or self.pair, **args)

    def test_repeatable_unlabeled_candidate_and_parent_lineage(self):
        first = self.mutate()
        self.assertEqual(first, self.mutate())
        self.assertEqual(first.claim, "Host gamma started process beta at 10:00")
        self.assertIsNone(first.label)
        self.assertEqual(first.evidence_ids, self.pair.evidence_ids)
        self.assertEqual(first.lineage.parent_ids, (self.pair.pair_id,))
        self.assertEqual(first.lineage.kind, "mutation")
        self.assertEqual(first.seed, 7)
        self.assertNotEqual(first.mutation_id, self.mutate(seed=8).mutation_id)
        self.assertNotEqual(first.mutation_id, self.mutate(replacement="delta").mutation_id)
        self.assertEqual(self.audit.split.partition_for_artifact(
            self.audit.graph, self.pair.pair_id), "train")

    def test_explicit_fields_do_not_infer_a_label(self):
        for field, expected, replacement in (
            ("process", "beta", "omega"),
            ("outcome", "started", "stopped"),
            ("time", "10:00", "11:00"),
        ):
            with self.subTest(field=field):
                result = self.mutate(field=field, start=self.pair.claim.index(expected),
                                     expected=expected, replacement=replacement)
                self.assertIsNone(result.label)
                self.assertIn(replacement, result.claim)

    def test_rejects_gold_pairs_and_nontrain_annotation(self):
        gold = EvaluationClaimEvidencePair(**(
            self.pair.model_dump() | {"annotation_source": "human_reviewed",
                                      "annotation_record_id": "SYN-GOLD-1"}))
        with self.assertRaises(PermissionError):
            self.mutate(pair=gold)
        with self.assertRaises(PermissionError):
            self.mutate(pair=ClaimEvidencePair.model_validate(
                self.pair.model_dump() | {"annotation_source": "human_reviewed"}))

    def test_rejects_unbound_parent_cross_scope_and_unknown_evidence(self):
        with self.assertRaises(PermissionError):
            self.mutate(pair=ClaimEvidencePair.model_validate(
                self.pair.model_dump() | {"pair_id": self.fixture.event.artifact_id}))
        with self.assertRaises(PermissionError):
            self.mutate(pair=ClaimEvidencePair.model_validate(
                self.pair.model_dump() | {"tenant_id": "SYN-OTHER"}))
        with self.assertRaises(PermissionError):
            self.mutate(pair=ClaimEvidencePair.model_validate(
                self.pair.model_dump() | {"evidence_ids": ("SYN-UNKNOWN",)}))

    def test_rejects_blocked_partition_and_stale_source(self):
        blocked = self.fixture.audit(descendants=(self.parent,), prior_states={
            self.fixture.root.artifact_id: "validation"})
        with self.assertRaises(PermissionError):
            self.mutate(audit=blocked)
        head = self.fixture.pilot.source_access["SYN-A"].trusted_authorization_sha256
        approved = load_authorization_head(self.fixture.fixture.private, "SYN-A", head)
        body = b"SYNTHETIC W2-11 REVOCATION"
        (self.fixture.fixture.private / "rights" / "w2-11-revocation.txt").write_bytes(body)
        revoked = approved.model_copy(update={
            "version": 2, "predecessor_sha256": approved.sha256,
            "state": "revoked", "decided_at_utc": lineage_fixture.NOW,
            "revoked_by": "SYN-OWNER",
            "revocation_reference": "rights/w2-11-revocation.txt",
            "revocation_sha256": hashlib.sha256(body).hexdigest(),
        })
        save_authorization_decision(revoked, self.fixture.fixture.private)
        with self.assertRaises(PermissionError):
            self.mutate()

    def test_rejects_invalid_span_field_and_seed(self):
        for changes in (
            {"start": 6}, {"expected": "wrong"}, {"replacement": "alpha"},
            {"replacement": ""}, {"field": "arbitrary"}, {"seed": -1},
            {"seed": True},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.mutate(**changes)


if __name__ == "__main__":
    unittest.main()
