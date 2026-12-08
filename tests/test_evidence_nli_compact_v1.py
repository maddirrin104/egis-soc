"""Safety and evidence-loss contracts, NOT a fabricated empirical benchmark."""
from dataclasses import replace
import json
import unittest

from nca_benchmark_v1 import event, request_from_case
from egis_soc.pds01.evidence_nli_compact_v1 import serialize, score_serialization
from egis_soc.pds01.hybrid_compact_v1 import CompactHybrid


class CharacterBudgetTokenizer:
    # Deliberately simple controllable budget; the actual runner separately
    # validates all real examples using the pinned RoBERTa tokenizer.
    def __call__(self, text, pair=None, **kwargs):
        return {'input_ids':list(range((len(text)+(len(pair) if pair else 0))//4+
                                       (4 if pair else 0)))}
    def num_special_tokens_to_add(self,pair=False):return 4 if pair else 2


class Backend:
    tokenizer=CharacterBudgetTokenizer()
    calls=0
    def score(self,premise,hypothesis):
        self.calls+=1
        return (0.,8.,0.),False


class CompactTests(unittest.TestCase):
    def request(self,claim='The executable was recorded.',fields=None,two=False):
        a=event('COMPACT',**(fields or {'Image':'p.exe','CommandLine':'do not delete'}))
        events=[a,event('COMPACT',2,Image='p.exe',CommandLine='do not delete')] if two else [a]
        return request_from_case({'pair_id':'COMPACT-1','claim':claim,'events':events})

    def test_exact_values_and_raw_provenance_preserved(self):
        request=self.request(fields={'Image':'a.exe','Text':'not permitted\nnever', 'Object':{'x':False}})
        s=serialize(request,Backend.tokenizer)
        audit=json.loads(s.audit_json)
        self.assertEqual(audit['aliases'][0]['event']['event_data']['Text'],'not permitted\nnever')
        self.assertIn('not permitted\\nnever',s.premise)
        self.assertEqual(audit['field_values_total'],audit['field_values_retained'])

    def test_hypothesis_budget_does_not_trim_claim(self):
        request=self.request('x'*2200)
        s=serialize(request,Backend.tokenizer)
        self.assertFalse(s.fits)
        self.assertEqual(s.reason,'HYPOTHESIS_OVER_BUDGET')
        backend=Backend();self.assertIsNone(score_serialization(request,s,backend))
        self.assertEqual(backend.calls,0)

    def test_overlong_field_never_sliced(self):
        request=self.request(fields={'CommandLine':'x'*2600})
        s=serialize(request,Backend.tokenizer)
        self.assertIn('x'*2600,s.premise)
        self.assertFalse(s.fits)

    def test_claim_selection_unknown_loss_abstains(self):
        request=self.request(fields={'Image':'p.exe','Other':'unmentioned decisive information'})
        s=serialize(request,Backend.tokenizer,'claim_aware')
        self.assertTrue(s.fits);self.assertFalse(s.complete)
        decision=CompactHybrid().evaluate(request,s,(0.,8.,0.))
        self.assertEqual(decision.semantic_prediction,'insufficient')
        self.assertFalse(decision.fallback_used)

    def test_conflicting_fields_not_factored_or_discarded(self):
        a=event('COMPACT',Image='a.exe',Outcome='success')
        b=event('COMPACT',2,Image='b.exe',Outcome='failure')
        request=request_from_case({'pair_id':'COMPACT-1','claim':'A process was observed.','events':[a,b]})
        s=serialize(request,Backend.tokenizer,'multi_evidence')
        for value in ('a.exe','b.exe','success','failure'):self.assertIn(value,s.premise)

    def test_common_factoring_keeps_all_event_ids(self):
        request=self.request(two=True)
        s=serialize(request,Backend.tokenizer,'multi_evidence')
        self.assertIn('Common fields for ALL cited records',s.premise)
        self.assertEqual(tuple(a['event']['evidence_id'] for a in json.loads(s.audit_json)['aliases']),request.pair.evidence_ids)

    def test_scope_violation_before_nli_or_proof(self):
        request=replace(self.request(),citation_ids=('FOREIGN',))
        with self.assertRaises(PermissionError):serialize(request,Backend.tokenizer)
        out=CompactHybrid().evaluate(request,ablation='without_nli')
        self.assertEqual(out.rule_state,'SCOPE_VIOLATION')
        self.assertTrue(out.analyst_review_required)

    def test_serialization_tamper_rejected(self):
        request=self.request();s=serialize(request,Backend.tokenizer)
        with self.assertRaises(ValueError):score_serialization(request,replace(s,premise='fake'),Backend())

    def test_fallback_not_silent_auto_approval(self):
        request=self.request();s=serialize(request,Backend.tokenizer)
        out=CompactHybrid().evaluate(request,s,(0.,8.,0.))
        self.assertEqual(out.semantic_prediction,'supported')
        self.assertTrue(out.fallback_used);self.assertTrue(out.analyst_review_required)
        self.assertFalse(out.abstained)

    def test_applicable_missing_not_fallback(self):
        request=self.request('Event 1 on host LAB-CHECK recorded User as river.')
        s=serialize(request,Backend.tokenizer)
        out=CompactHybrid().evaluate(request,s,(0.,8.,0.))
        self.assertEqual(out.rule_state,'APPLICABLE_INSUFFICIENT')
        self.assertFalse(out.fallback_used)

    def test_genuine_no_nli_component(self):
        request=self.request()
        out=CompactHybrid().evaluate(request,ablation='without_nli')
        self.assertIsNone(out.nli_prediction)
        self.assertFalse(out.fallback_used)

    def test_no_rule_ablation_does_not_execute_rules(self):
        request=self.request();s=serialize(request,Backend.tokenizer)
        candidate=CompactHybrid()
        candidate.rules.evaluate=lambda _: (_ for _ in ()).throw(AssertionError('rules called'))
        self.assertTrue(candidate.evaluate(request,s,(0.,8.,0.),ablation='without_rules').fallback_used)


if __name__=='__main__':unittest.main()
