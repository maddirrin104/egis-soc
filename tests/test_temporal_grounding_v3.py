"""Generated source fixtures; generic temporal safety, not the five exposed cases."""
from dataclasses import replace
import unittest
from egis_soc.development_data import DevelopmentData,_freeze
from egis_soc.operational_runtime import make_request
from egis_soc.temporal_grounding_v3 import witness,utc_nanoseconds,TemporalGroundedHybrid
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec,SemanticVerdict,representation
from egis_soc.pds01.semantic_hybrid_v5 import BoundSemantic

GUID='{12345678-1234-1234-1234-123456789abc}'
A='2026-01-01T00:00:00.000000001+00:00';B='2026-01-01T00:00:00.000000002+00:00'


def request(relation='before',second=True,guid_right=GUID,tail='',style=1):
    events=[]
    for code,eid,stamp,guid in [(1,'SYN-T-A',A,GUID),(3,'SYN-T-B',B,guid_right)]:
        events.append(_freeze({'evidence_id':eid,'incident_id':'SYN-TEMP','tenant_id':'SYN-TENANT',
            'host':'TEST','provider':'Microsoft-Windows-Sysmon','channel':'Microsoft-Windows-Sysmon/Operational',
            'event_id':code,'timestamp_utc':stamp,'source_ref':'synthetic://temporal/'+eid,
            'event_data':{'ProcessGuid':guid} if guid else {}}))
    data=DevelopmentData('SYN-TEMP','SYN-TENANT','train','SYNTHETIC','synthetic',None,tuple(events))
    text=(f'On host "TEST", event 1 at {A} was observed {relation} event 3 at {B}; both observations record ProcessGuid="{GUID}".'
        if style==1 else f'For ProcessGuid="{GUID}" on host "TEST", observation of event 1 at {A} occurred {relation} observation of event 3 at {B}.')
    return make_request(data,'SYN-TEMP-PAIR',text+tail,['SYN-T-A','SYN-T-B'] if second else ['SYN-T-A'])


class TemporalTests(unittest.TestCase):
    def test_nanosecond_order_does_not_collapse_to_microseconds(self):
        self.assertEqual(utc_nanoseconds(B)-utc_nanoseconds(A),1)
        self.assertEqual(witness(request()).prediction,'supported')
        self.assertEqual(witness(request('after')).prediction,'contradicted')

    def test_missing_endpoint_or_guid_is_insufficient_not_contradiction(self):
        self.assertEqual(witness(request(second=False)).prediction,'insufficient')
        self.assertEqual(witness(request(guid_right=None)).prediction,'insufficient')

    def test_known_same_endpoint_opposing_guid_is_explicit_counterevidence(self):
        proof=witness(request(guid_right='{abcdefab-1234-1234-1234-123456789abc}'))
        self.assertEqual(proof.prediction,'contradicted')
        self.assertIn('EXPLICIT_GUID_COUNTEREVIDENCE',proof.reason)
        self.assertEqual(witness(request(style=2,guid_right='{abcdefab-1234-1234-1234-123456789abc}')).prediction,'insufficient')

    def test_second_wording_and_no_ignored_extra_assertion(self):
        self.assertEqual(witness(request(style=2)).prediction,'supported')
        self.assertFalse(witness(request(tail=' This caused compromise.')).applicable)

    def test_source_semantic_conflict_abstains_and_never_admits(self):
        r=request();spec=ModelSpec('test/model','a'*40,'unused',2048)
        semantic=SemanticVerdict('contradicted','contradicted',.9,False,True,'SYNTHETIC_TEST_ONLY',
            spec.model_id,spec.revision,1,{'model_called':True,'truncated':False})
        decision=TemporalGroundedHybrid(spec).evaluate(r,BoundSemantic(r,representation(r,'compact'),semantic))
        self.assertEqual(decision.semantic_prediction,'insufficient')
        self.assertTrue(decision.analyst_review_required)
        self.assertFalse(decision.automatic_admissible)
