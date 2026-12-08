"""V4 safety/fallback contracts, not a new empirical benchmark."""
from dataclasses import replace
import unittest

from nca_benchmark_v1 import event, request_from_case
from egis_soc.development.contract import run_v2
from egis_soc.development_v2 import DevelopmentV2
from egis_soc.pds01.applicability_hybrid_v1 import ApplicabilityHybrid


class Backend:
    def score(self, premise, hypothesis):
        return (0., 8., 0.), False


class CandidateTests(unittest.TestCase):
    def pair(self, text, fields=None):
        e = event("V4-CONTRACT", **(fields or {"Image": "process.exe"}))
        request = request_from_case({"pair_id": "V4-contract", "claim": text, "events": [e]})
        return request, run_v2(request, DevelopmentV2(Backend()))

    def test_whole_original_nli_not_applicable_fallback(self):
        request, nli = self.pair("A locally recorded process has an image value.")
        out = ApplicabilityHybrid().evaluate(request, nli)
        self.assertEqual((out.rule_state, out.prediction), ("NOT_APPLICABLE", "supported"))
        self.assertEqual(out.semantic_components, ())
        self.assertEqual(nli.request.pair.claim, request.pair.claim)

    def test_missing_decisive_field_is_not_grammar_failure(self):
        request, nli = self.pair("Event 1 on host LAB-CHECK recorded User as river.")
        out = ApplicabilityHybrid().evaluate(request, nli)
        self.assertEqual(out.rule_state, "APPLICABLE_INSUFFICIENT")
        self.assertEqual(out.prediction, "insufficient")

    def test_direct_refutation_cannot_be_overridden(self):
        request, nli = self.pair("Record V4-CONTRACT-E1 from synthetic:V4-CONTRACT:1: Event 1 on host LAB-CHECK recorded Image as wrong.exe.")
        out = ApplicabilityHybrid().evaluate(request, nli, ablation="no_positive_rules")
        self.assertEqual(out.prediction, "contradicted")
        self.assertTrue(out.review_required)

    def test_invalid_citation_blocks_supported_fallback(self):
        request, _ = self.pair("An unparsed claim.")
        request = replace(request, citation_ids=("FOREIGN",))
        nli = run_v2(request, DevelopmentV2(Backend()))
        out = ApplicabilityHybrid().evaluate(request, nli)
        self.assertEqual(out.rule_state, "SCOPE_VIOLATION")
        self.assertEqual(out.prediction, "insufficient")

    def test_truncation_blocks_fallback(self):
        request, nli = self.pair("An unparsed claim.")
        out = ApplicabilityHybrid().evaluate(request, replace(nli, truncated=True))
        self.assertEqual(out.prediction, "insufficient")

    def test_unmatched_nli_input_rejected(self):
        request, nli = self.pair("An unparsed claim.")
        with self.assertRaises(ValueError):
            ApplicabilityHybrid().evaluate(replace(request), nli)

    def test_ablation_without_nli_cannot_use_nli(self):
        request, nli = self.pair("An unparsed claim.")
        self.assertEqual(ApplicabilityHybrid().evaluate(request, nli, ablation="no_nli").prediction, "insufficient")

    def test_agreement_requires_proof(self):
        request, nli = self.pair("An unparsed claim.")
        self.assertEqual(ApplicabilityHybrid().evaluate(request, nli, strategy="agreement").prediction, "insufficient")


if __name__ == "__main__":
    unittest.main()
