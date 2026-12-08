"""V5 source/semantic component contracts, not a second synthetic benchmark."""
from dataclasses import replace
import unittest

from nca_benchmark_v1 import event,request_from_case
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec,SemanticVerdict,representation
from egis_soc.pds01.semantic_hybrid_v5 import BoundSemantic,SemanticHybrid


class V5Tests(unittest.TestCase):
    spec=ModelSpec('TEST_MODEL','a'*40,'local',2048)
    def inputs(self,claim='A process was observed.',verdict='supported'):
        request=request_from_case({'pair_id':'V5-CONTRACT','claim':claim,
            'events':[event('V5-CONTRACT',Image='safe.exe')]})
        output=SemanticVerdict(verdict,verdict,.99,False,True,'TEST_ONLY','TEST_MODEL','a'*40,1,
            {'model_called':True,'truncated':False})
        return request,BoundSemantic(request,representation(request,'compact'),output)

    def test_fallback_class_does_not_admit_or_remove_review(self):
        request,bound=self.inputs();out=SemanticHybrid(self.spec).evaluate(request,bound)
        self.assertTrue(out.fallback_used);self.assertEqual(out.semantic_prediction,'supported')
        self.assertTrue(out.analyst_review_required);self.assertFalse(out.automatic_admissible)
        self.assertEqual(out.calibration_status,'UNAVAILABLE_REVIEW_ONLY')

    def test_foreign_request_cannot_reuse_semantic_result(self):
        request,bound=self.inputs()
        with self.assertRaises(ValueError):SemanticHybrid(self.spec).evaluate(replace(request),bound)

    def test_scope_violation_never_reaches_model_or_rules(self):
        request,bound=self.inputs();request=replace(request,citation_ids=('FOREIGN',))
        candidate=SemanticHybrid(self.spec)
        candidate.rules.evaluate=lambda _:(_ for _ in ()).throw(AssertionError('rule called'))
        out=candidate.evaluate(request,bound)
        self.assertEqual(out.rule_state,'SCOPE_VIOLATION')

    def test_no_rules_component_does_not_call_semantic_rules(self):
        request,bound=self.inputs();candidate=SemanticHybrid(self.spec)
        candidate.rules.evaluate=lambda _:(_ for _ in ()).throw(AssertionError('rule called'))
        self.assertTrue(candidate.evaluate(request,bound,ablation='without_rules').fallback_used)

    def test_no_semantic_component_needs_no_bound_result(self):
        request,_=self.inputs();out=SemanticHybrid(self.spec).evaluate(request,ablation='without_semantic')
        self.assertFalse(out.fallback_invoked);self.assertEqual(out.semantic_prediction,'insufficient')

    def test_direct_refutation_cannot_be_overridden(self):
        request,bound=self.inputs('Record V5-CONTRACT-E1 from synthetic:V5-CONTRACT:1: Event 1 on host LAB-CHECK recorded Image as wrong.exe.')
        out=SemanticHybrid(self.spec).evaluate(request,bound)
        self.assertEqual(out.semantic_prediction,'contradicted');self.assertFalse(out.fallback_used)

    def test_applicable_missing_is_not_fallback(self):
        request,bound=self.inputs('Event 1 on host LAB-CHECK recorded User as river.')
        out=SemanticHybrid(self.spec).evaluate(request,bound)
        self.assertEqual(out.rule_state,'APPLICABLE_INSUFFICIENT');self.assertFalse(out.fallback_invoked)

    def test_truncated_semantics_abstains(self):
        request,bound=self.inputs()
        bound=replace(bound,verdict=replace(bound.verdict,token_diagnostics={'model_called':True,'truncated':True}))
        out=SemanticHybrid(self.spec).evaluate(request,bound)
        self.assertTrue(out.abstained);self.assertFalse(out.fallback_used)

    def test_other_model_revision_rejected(self):
        request,bound=self.inputs();bound=replace(bound,verdict=replace(bound.verdict,revision='b'*40))
        with self.assertRaises(ValueError):SemanticHybrid(self.spec).evaluate(request,bound)

    def test_foreign_canonical_id_in_claim_is_binding_failure(self):
        request,bound=self.inputs('Record REAL-EV3-AAAA is supported by the cited record.')
        self.assertEqual(SemanticHybrid(self.spec).evaluate(request,bound).rule_state,'BINDING_FAILED')

    def test_applicability_ablation_requires_actual_proof(self):
        request,bound=self.inputs()
        out=SemanticHybrid(self.spec).evaluate(request,bound,ablation='without_applicability')
        self.assertTrue(out.abstained);self.assertFalse(out.fallback_used)


if __name__=='__main__':unittest.main()
