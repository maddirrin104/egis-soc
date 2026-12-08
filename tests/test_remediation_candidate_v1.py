"""Synthetic regressions for unanchored claim refutation; no research labels."""

import unittest

from egis_soc.pds01.remediation_candidate_v1 import UnanchoredFieldRulesV1
from egis_soc.pds01.structured_candidate import CandidateFieldRules, FieldProposition
from test_pds01_structured_candidate import event, request


class UnanchoredFieldRuleTests(unittest.TestCase):
    def test_different_event_value_does_not_prove_absence(self):
        proposition = FieldProposition("Image", "other.exe", "NODE7", 1, None, ("EV-1",))
        req = request(proposition, (event(),))
        original = CandidateFieldRules({"SYN-PAIR": proposition}).evaluate(req)
        fixed = UnanchoredFieldRulesV1({"SYN-PAIR": proposition}).evaluate(req)
        self.assertEqual(original.prediction, "contradicted")
        self.assertEqual((fixed.prediction, fixed.review_required), ("insufficient", True))
        self.assertIn("UNANCHORED_ATTRIBUTE_MISMATCH", [t.reason for t in fixed.rule_trace])

    def test_host_code_and_time_mismatch_do_not_prove_refutation(self):
        for proposition in (
            FieldProposition("Image", "synthetic.exe", "OTHER", 1, None, ("EV-1",)),
            FieldProposition("Image", "synthetic.exe", "NODE7", 2, None, ("EV-1",)),
            FieldProposition("Image", "synthetic.exe", "NODE7", 1,
                             "2026-02-01T00:02:00+00:00", ("EV-1",)),
        ):
            with self.subTest(proposition=proposition):
                result = UnanchoredFieldRulesV1({"SYN-PAIR": proposition}).evaluate(
                    request(proposition, (event(),)))
                self.assertEqual(result.prediction, "insufficient")
                self.assertTrue(result.review_required)

    def test_exact_match_missing_and_invalid_citation(self):
        proposition = FieldProposition("Image", "synthetic.exe", "NODE7", 1, None, ("EV-1",))
        rules = UnanchoredFieldRulesV1({"SYN-PAIR": proposition})
        self.assertEqual(rules.evaluate(request(proposition, (event(),))).prediction, "supported")
        self.assertEqual(rules.evaluate(request(proposition, (event(field="User", value="x"),))).prediction,
                         "insufficient")
        invalid = rules.evaluate(request(proposition, (event(),), citation_ids=("OTHER",)))
        self.assertEqual(invalid.prediction, "insufficient")
        self.assertTrue(invalid.review_required)

    def test_multi_event_mixed_fields_remain_insufficient(self):
        proposition = FieldProposition("Image", "synthetic.exe", "NODE7", 1, None, ("EV-1", "EV-2"))
        result = UnanchoredFieldRulesV1({"SYN-PAIR": proposition}).evaluate(
            request(proposition, (event("EV-1"), event("EV-2", value="other.exe"))))
        self.assertEqual(result.prediction, "insufficient")
        self.assertTrue(result.review_required)


if __name__ == "__main__":
    unittest.main()
