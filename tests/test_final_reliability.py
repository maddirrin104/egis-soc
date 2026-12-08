"""Synthetic correctness tests: never an empirical validation cohort."""
from dataclasses import replace
import unittest

from egis_soc.pds01.d03_review_runtime import D03Head
from egis_soc.pds01.development_candidate_v6 import BoundSemantic, DevelopmentCandidate
from egis_soc.pds01.reliability_candidate_v6_r1 import Proof
from egis_soc.pds01.reliability_decision_v2 import coverage, failure_trace, r2_decision
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, SemanticVerdict, representation
from test_development_candidate_v6 import request
from test_reliability_candidate_v6_r1 import A, B, relation, source
from unittest.mock import patch


class DecisionTraceTests(unittest.TestCase):
    spec = ModelSpec("synthetic", "a" * 40, "unused", 2048)

    def setUp(self):
        self.base = DevelopmentCandidate(self.spec)
        self.left = source("SYN-A", 1, A, ProcessId="42")
        self.right = source("SYN-B", 3, B, ProcessId="42")

    def trace(self, claim, *events, label="insufficient", abstained=False, truncated=False):
        req = request(claim, *events)
        semantic = SemanticVerdict(label, None if abstained else label, None,
                                  abstained, True, "SYNTHETIC", self.spec.model_id,
                                  self.spec.revision, 0,
                                  {"model_called": not abstained, "truncated": truncated})
        return r2_decision(self.base, req, BoundSemantic(req, representation(req, "compact"), semantic))

    def test_available_semantic_i_is_not_abstention_or_failure(self):
        trace = self.trace("The text described an observation.", self.left)
        self.assertEqual(trace.prediction, "insufficient")
        self.assertEqual(trace.disposition, "INSUFFICIENT")
        self.assertFalse(trace.semantic_abstained)
        result = coverage(["insufficient"], [trace])
        self.assertEqual(result["correct_insufficient"]["value"], 1)
        self.assertEqual(result["final_verifier_abstention"]["value"], 0)
        self.assertEqual(result["technical_failure"]["value"], 0)
        self.assertIsNone(result["sc_to_i"]["value"])

    def test_semantic_abstention_is_independent_of_two_types_of_proof(self):
        for direction, expected in (("before", "supported"), ("after", "contradicted")):
            with self.subTest(direction=direction):
                trace = self.trace(relation(relation=direction), self.right, self.left, abstained=True)
                self.assertTrue(trace.semantic_abstained)
                self.assertEqual(trace.prediction, expected)
                self.assertEqual(trace.evidence_ids, ("SYN-A", "SYN-B"))
                self.assertEqual(trace.origin, "deterministic")
                self.assertTrue(trace.review_required)
                self.assertFalse(trace.automatic_admissible)

    def test_explicit_missing_endpoint_is_distinct_from_ambiguous_binding(self):
        missing = self.trace(relation(), self.left, label="supported")
        ambiguous = self.trace(relation(), self.left, self.right, source("SYN-C", 3, B),
                               label="supported")
        self.assertEqual(missing.disposition, "INSUFFICIENT")
        self.assertEqual(ambiguous.disposition, "ABSTAINED")
        self.assertEqual(missing.evidence_ids, ())
        self.assertEqual(ambiguous.evidence_ids, ())
        self.assertIn("AMBIGUOUS", ambiguous.proof_attempt["reason"])

    def test_model_exception_and_scope_rejection_have_separate_counters(self):
        actual = coverage(["supported", "contradicted"], [
            failure_trace("BACKEND_EXCEPTION"), failure_trace("INVALID_CITATION", scope=True),
        ])
        self.assertEqual(actual["technical_failure"]["numerator"], 1)
        self.assertEqual(actual["scope_rejection"]["numerator"], 1)
        self.assertEqual(actual["final_decision_availability"]["value"], 0)
        self.assertIsNone(actual["semantic_backend_abstention"]["value"])

    def test_typed_refutation_is_not_overridden_by_supported_model(self):
        trace = self.trace(relation(relation="after"), self.left, self.right, label="supported")
        self.assertEqual(trace.prediction, "contradicted")
        self.assertEqual(trace.proof_attempt["evidence_ids"], ("SYN-A", "SYN-B"))

    def test_legacy_hard_refutation_and_new_support_cannot_choose_support(self):
        claim = 'Event 1 on host "NODE9" recorded ProcessId as "43"'
        req = request(claim, self.left)
        semantic = SemanticVerdict("supported", "supported", .99, False, True, "SYNTHETIC",
                                  self.spec.model_id, self.spec.revision, 0,
                                  {"model_called": True, "truncated": False})
        bound = BoundSemantic(req, representation(req, "compact"), semantic)
        with patch("egis_soc.pds01.reliability_decision_v2.parse_field", return_value=object()), patch(
                "egis_soc.pds01.reliability_decision_v2.field_proof",
                return_value=Proof("field", "supported", "EXACT_SAME_RECORD_FIELD", ("SYN-A",))):
            trace = r2_decision(self.base, req, bound)
        self.assertEqual(trace.reason, "R2_DETERMINISTIC_CONFLICT_REVIEW")
        self.assertEqual(trace.prediction, "insufficient")
        self.assertEqual(trace.baseline_rule["prediction"], "contradicted")
        self.assertEqual(trace.proof_attempt["prediction"], "supported")
        self.assertEqual(trace.evidence_ids, ())

    def test_invalid_scope_never_carries_evidence(self):
        req = replace(request(relation(), self.left), citation_ids=("SYN-A", "FOREIGN"))
        with self.assertRaises(PermissionError):
            r2_decision(self.base, req, None)
        with self.assertRaises((ValueError, PermissionError)):
            request(relation(), self.left, {**self.right, "tenant_id": "OTHER"})
        with self.assertRaises((ValueError, PermissionError)):
            request(relation(), self.left, {**self.right, "incident_id": "OTHER"})

    def test_unproven_semantic_s_is_review_only_not_typed(self):
        trace = self.trace("The text described an observation.", self.left, label="supported")
        self.assertEqual(trace.origin, "semantic_hypothesis")
        self.assertEqual(trace.evidence_ids, ())
        self.assertTrue(trace.review_required)
        self.assertFalse(trace.automatic_admissible)

    def test_truncated_disagreement_is_not_accepted_as_a_conflict(self):
        trace = self.trace(relation(), self.left, self.right, label="contradicted", truncated=True)
        self.assertEqual(trace.prediction, "supported")
        self.assertEqual(trace.evidence_ids, ("SYN-A", "SYN-B"))

    def test_explicit_timestamp_equality_does_not_turn_into_refutation(self):
        trace = self.trace("Record SYN-A occurred before record SYN-B.",
                           self.left, source("SYN-B", 3, A))
        self.assertEqual(trace.prediction, "insufficient")
        self.assertEqual(trace.disposition, "ABSTAINED")
        self.assertIn("SOURCE_PRECISION", trace.reason)

    def test_d03_over_budget_is_not_a_classifier_call(self):
        from types import SimpleNamespace

        head = D03Head.__new__(D03Head)
        head.encoder = SimpleNamespace(tokenizer=lambda *args, **kwargs: {"input_ids": [[1] * 2049]})
        head.spec = self.spec
        req = request(relation(), self.left)
        sem = head.predict(req, representation(req, "compact"))
        self.assertTrue(sem.abstained)
        self.assertFalse(sem.token_diagnostics["model_called"])
        self.assertFalse(sem.token_diagnostics["classifier_called"])
        self.assertFalse(sem.token_diagnostics["truncated"])

    def test_d03_backend_exception_is_not_insufficient(self):
        from types import SimpleNamespace

        def fail(*args, **kwargs):
            raise RuntimeError("synthetic encoder error")

        head = D03Head.__new__(D03Head)
        head.encoder = SimpleNamespace(tokenizer=fail)
        head.spec = self.spec
        req = request(relation(), self.left)
        with self.assertRaisesRegex(RuntimeError, "synthetic encoder error"):
            head.predict(req, representation(req, "compact"))


if __name__ == "__main__":
    unittest.main()
