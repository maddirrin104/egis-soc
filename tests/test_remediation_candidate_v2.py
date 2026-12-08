"""Behavioral regression; injected scores test policy, never model quality."""
import unittest
from dataclasses import replace
from egis_soc.development_v2 import DevelopmentV2
from egis_soc.pds01.structured_candidate import FieldProposition
from egis_soc.pds01.remediation_candidate_v2 import (
    SourceBoundProposition, RemediatedFieldRules, RemediatedVerifier)
from test_pds01_structured_candidate import event, request


class Scores:
    def __init__(self, logits): self.logits = logits
    def score(self, premise, hypothesis): return self.logits, False


class RemediationTests(unittest.TestCase):
    def prop(self, value="synthetic.exe", bound=False):
        args = ("Image", value, "NODE7", 1, None, ("EV-1",))
        return (SourceBoundProposition(*args, source_ref="synthetic:EV-1")
                if bound else FieldProposition(*args))

    def check_rule(self, p, events=None):
        return RemediatedFieldRules({"SYN-PAIR": p}).evaluate(request(p, events or (event(),)))

    def test_only_explicit_identity_allows_refutation(self):
        self.assertEqual(self.check_rule(self.prop("other.exe")).prediction, "insufficient")
        self.assertEqual(self.check_rule(self.prop("other.exe", True)).prediction, "contradicted")

    def test_wrong_locator_and_missing_attribute_are_not_refutations(self):
        p = self.prop("other.exe", True)
        self.assertEqual(self.check_rule(replace(p, source_ref="synthetic:OTHER")).prediction,
                         "insufficient")
        self.assertEqual(self.check_rule(p, (event(field="User"),)).prediction, "insufficient")

    def test_low_confidence_cannot_erase_complete_source_proof(self):
        p = self.prop()
        verifier = RemediatedVerifier(DevelopmentV2(Scores((0., .1, 0.))),
                                      rules=RemediatedFieldRules({"SYN-PAIR": p}))
        result = verifier.predict(request(p, (event(),)))
        self.assertEqual(result.prediction, "supported")
        self.assertFalse(result.review_required)

    def test_disagreement_keeps_label_and_routes_review(self):
        p = self.prop()
        verifier = RemediatedVerifier(DevelopmentV2(Scores((5., 0., 0.))),
                                      rules=RemediatedFieldRules({"SYN-PAIR": p}))
        result = verifier.predict(request(p, (event(),)))
        self.assertEqual(result.prediction, "supported")
        self.assertTrue(result.review_required)

    def test_unbound_prose_and_invalid_citation_cannot_use_entailment(self):
        p = self.prop()
        for props, ids in (({}, ("EV-1",)), ({"SYN-PAIR": p}, ("FOREIGN",))):
            v = RemediatedVerifier(DevelopmentV2(Scores((0., 5., 0.))),
                                  rules=RemediatedFieldRules(props))
            self.assertEqual(v.predict(request(p, (event(),), citation_ids=ids)).prediction,
                             "insufficient")

    def test_no_cross_event_attribute_stitching(self):
        p = replace(self.prop(), evidence_ids=("EV-1", "EV-2"))
        self.assertEqual(self.check_rule(p, (event(), event("EV-2", host="OTHER"))).prediction,
                         "insufficient")
