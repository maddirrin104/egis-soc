import json
import unittest
from dataclasses import replace
from egis_soc.development_v2 import DevelopmentV2
from egis_soc.pds01.remediation_candidate_v3 import (
    FieldProposition, BoundProposition, RemediatedFieldRules, Verifier,
    natural_text, parse_model_output, CandidateVerbalizedV2)
from test_pds01_structured_candidate import event, request
from test_remediation_candidate_v2 import Scores


class CompletionTests(unittest.TestCase):
    def test_explicit_outcome_support_absence_and_bound_refutation(self):
        p = FieldProposition('Outcome','success','NODE7',1,None,('EV-1',))
        rules = RemediatedFieldRules({'SYN-PAIR':p})
        self.assertEqual(rules.evaluate(request(p,(event(field='Outcome',value='success'),))).prediction,'supported')
        self.assertEqual(rules.evaluate(request(p,(event(),))).prediction,'insufficient')
        p = BoundProposition('Outcome','failure','NODE7',1,None,('EV-1',),source_ref='synthetic:EV-1')
        self.assertEqual(RemediatedFieldRules({'SYN-PAIR':p}).evaluate(
            request(p,(event(field='Outcome',value='success'),))).prediction,'contradicted')

    def test_fallback_requires_whole_text_proof_and_strong_nli(self):
        p = FieldProposition('Image','synthetic.exe','NODE7',1,None,('EV-1',))
        req = request(p,(event(),))
        req = replace(req,pair=replace(req.pair,claim=natural_text(p)))
        verifier = Verifier(DevelopmentV2(Scores((0.,5.,0.))),
            rules=RemediatedFieldRules({}),certificates={'SYN-PAIR':p})
        self.assertEqual(verifier.predict(req).decision_reason,'CERTIFIED_WHOLE_CLAIM_NLI_FALLBACK')
        for text in (natural_text(p)+' The attack succeeded.', 'An attack succeeded.'):
            self.assertEqual(verifier.predict(replace(req,pair=replace(req.pair,claim=text))).prediction,'insufficient')
        weak = Verifier(DevelopmentV2(Scores((0.,.1,0.))),
            rules=RemediatedFieldRules({}),certificates={'SYN-PAIR':p})
        self.assertEqual(weak.predict(req).prediction,'insufficient')

    def test_missing_fact_cannot_get_certificate_from_nli(self):
        p = FieldProposition('Outcome','success','NODE7',1,None,('EV-1',))
        req=request(p,(event(),)); req=replace(req,pair=replace(req.pair,claim=natural_text(p)))
        v=Verifier(DevelopmentV2(Scores((0.,5.,0.))),rules=RemediatedFieldRules({}),certificates={'SYN-PAIR':p})
        self.assertEqual(v.predict(req).prediction,'insufficient')

    def test_outcome_schema_and_source_only_nli(self):
        row=dict(field='Outcome',value='success',host='NODE7',event_code=1,
                 time_utc=None,evidence_ids=['EV-1'],claim_type='observed_field')
        props,_=parse_model_output(json.dumps(dict(claims=[row],uncertainties=[])),('EV-1',))
        req=request(props[0],(event(field='Outcome',value='success'),))
        self.assertEqual(CandidateVerbalizedV2(Scores((0.,5.,0.)),{'SYN-PAIR':props[0]}).predict(req.data,req.pair)['prediction'],'supported')
