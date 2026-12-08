"""Regressions for proof routing and fail-closed semantics."""
from dataclasses import replace
import unittest

from course_proof_first_development import cohorts
from egis_soc.course_integrated_hybrid_verifier_v6 import adjudicate as prior_decide
from egis_soc.course_proof_first_development import adjudicate, make_proof
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.course_verifier_recovery_v8 import make_plan


SUPPORT = {S: .98, C: .01, I: .01}
NEUTRAL = {S: .01, C: .01, I: .98}


class ProofFirstTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Keep the selection cohort out of development assertions.
        cls.requests, _ = cohorts()["optimization"]

    def plan(self, suffix):
        request = self.requests[f"proof-first-{suffix}"]
        proof = make_proof(request, make_plan(request).baseline)
        return proof, prior_decide(proof.baseline, NEUTRAL, NEUTRAL)

    def test_exact_reporting_does_not_use_learned_veto(self):
        for suffix, label in (("wren-capture", S), ("wren-port-swap", C),
                              ("reed-path-mismatch", C), ("reed-negation-refuted", C)):
            with self.subTest(suffix=suffix):
                proof, prior = self.plan(suffix)
                self.assertFalse(proof.alignment_pairs)
                self.assertEqual(adjudicate(proof, prior, (), learned=False).label, label)
                verdict = adjudicate(proof, prior, (), learned=True)
                self.assertEqual(verdict.label, label)
                self.assertEqual(verdict.operational_fact_eligible, prior.operational_fact_eligible)

    def test_open_reporting_requires_learned_reading_but_proof_sets_direction(self):
        for suffix, label in (("wren-places", S), ("wren-places-refutation", C)):
            with self.subTest(suffix=suffix):
                proof, prior = self.plan(suffix)
                self.assertEqual(len(proof.alignment_pairs), 1)
                self.assertEqual(adjudicate(proof, prior, (), learned=False).label, I)
                self.assertEqual(adjudicate(proof, prior, (NEUTRAL,), learned=True).label, I)
                self.assertEqual(adjudicate(proof, prior, (SUPPORT,), learned=True).label, label)
                failure = adjudicate(proof, prior, (None,), learned=True)
                self.assertEqual(failure.label, I)
                self.assertTrue(failure.technical_failure)
                with self.assertRaises(ValueError):
                    adjudicate(proof, prior, (), learned=True)

    def test_safety_boundaries_never_enter_learned_route(self):
        for suffix in ("wren-causal", "wren-bytes", "reed-modal", "elm-cross-record", "elm-omitted",
                       "elm-wrong-host", "frost-clock-missing", "frost-quantifier"):
            with self.subTest(suffix=suffix):
                proof, prior = self.plan(suffix)
                self.assertFalse(proof.atoms)
                self.assertEqual(adjudicate(proof, prior, (), learned=True).label, I)
        original = self.requests["proof-first-wren-capture"]
        for field in ("tenant_id", "incident_id"):
            with self.assertRaises((ValueError, PermissionError)):
                invalid = replace(original, pair=replace(original.pair, **{field: "foreign"}))
                make_plan(invalid)

    def test_lexical_mask_does_not_change_the_factual_proof(self):
        correct, _ = self.plan("elm-writes")
        incorrect, _ = self.plan("elm-wrong-account")
        self.assertEqual(correct.alignment_pairs, incorrect.alignment_pairs)
        self.assertEqual((correct.atoms[0].direction, incorrect.atoms[0].direction), (S, C))
        self.assertNotEqual(correct.atoms[0].factual_pair, incorrect.atoms[0].factual_pair)

    def test_technical_failure_is_fail_closed_even_for_proven_claim(self):
        proof, prior = self.plan("wren-capture")
        for learned in (True, False):
            verdict = adjudicate(proof, replace(prior, technical_failure=True), (), learned=learned)
            self.assertEqual(verdict.label, I)
            self.assertTrue(verdict.review_required)
