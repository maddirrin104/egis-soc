"""Authored synthetic regression cases; no private reference IDs or labels."""
from dataclasses import replace
import json
import unittest

from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.operational_runtime import make_request
from egis_soc.pds01.natural_claim_adapter_v2 import NaturalClaimAdapter
from egis_soc.pds01.semantic_rules_v6 import SemanticRules, equivalent
from egis_soc.pds01.development_candidate_v6 import DevelopmentCandidate, BoundSemantic, structured_representation
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, SemanticVerdict, representation
from egis_soc.pds01.omission_repair_v2 import rank_omissions
from egis_soc.pds01.structured_candidate import FieldProposition


def event(eid='SYN-E1',code=3,**fields):
    return {'evidence_id':eid,'incident_id':'SYN-I','tenant_id':'SYN-T',
        'source_ref':'synthetic://v6/'+eid,'raw_sha256':'a'*64,
        'provider':'Microsoft-Windows-Sysmon','channel':'Microsoft-Windows-Sysmon/Operational',
        'host':'NODE9','event_id':code,'timestamp_utc':'2026-01-02T03:04:05.123456+00:00',
        'event_data':fields}


def request(text,*events):
    data=DevelopmentData('SYN-I','SYN-T','train','SYNTHETIC','synthetic',None,tuple(_freeze(e) for e in events))
    return make_request(data,'synthetic-case',text,tuple(e['evidence_id'] for e in events))


class AdapterTests(unittest.TestCase):
    def setUp(self): self.adapter=NaturalClaimAdapter()

    def test_json_decode_once(self):
        value=r'C:\Temp\new\tool.exe'
        text='Event 1 on host NODE9 recorded Image as '+json.dumps(value)+'.'
        x=self.adapter.extract('x',text)
        self.assertEqual(x.status,'VALID_FULL'); self.assertEqual(x.atoms[0].attributes,(('Image',value),))
        self.assertEqual(x.atoms[0].text,text)

    def test_backtick_is_literal(self):
        text=r'Event 1 on host NODE9 recorded Image as `C:\Temp\new\tool.exe`.'
        self.assertEqual(self.adapter.extract('x',text).atoms[0].attributes[0][1],r'C:\Temp\new\tool.exe')

    def test_finite_timestamp_and_source_reference_not_duplicated(self):
        text='Record SYN-E1 from synthetic://v6/SYN-E1: Event 1 on host NODE9 recorded ProcessId as 42 at 2026-01-02T03:04:05.123456+00:00.'
        x=self.adapter.extract('x',text)
        self.assertEqual(x.status,'VALID_FULL'); self.assertEqual(dict(x.atoms[0].selectors)['evidence_id'],'SYN-E1')
        self.assertEqual(dict(x.atoms[0].selectors)['timestamp'],'2026-01-02T03:04:05.123456+00:00')

    def test_outcome_cannot_be_swallowed_by_attribute_tail(self):
        text='The process tool.exe performed a SetValue event on KEY and exfiltrated data.'
        self.assertEqual(self.adapter.extract('x',text).status,'UNSUPPORTED_QUALIFIER')

    def test_invalid_json_rejected(self):
        self.assertNotEqual(self.adapter.extract('x',r'Event 1 on host NODE9 recorded Image as "C:\bad\x".').status,'VALID_FULL')

    def test_compound_distinct_atoms(self):
        x=self.adapter.extract('x',r'The process C:\Temp\agent.exe has a SHA256 hash of ABCDEF and is signed by Vendor X.')
        self.assertEqual(len(x.atoms),2); self.assertTrue(all(a.text==x.original_text for a in x.atoms))

    def test_literal_semicolon_not_split(self):
        x=self.adapter.extract('x',r"The process C:\Temp\tool.exe executed with the command line 'tool.exe; do work' on host NODE9.")
        self.assertEqual(x.status,'VALID_FULL'); self.assertEqual(len(x.atoms),1)

    def test_unsupported_qualifiers_preserved(self):
        for qualifier in ['never','may','might','allegedly','according to the analyst']:
            text='The process tool.exe '+qualifier+' executed on host NODE9.'
            x=self.adapter.extract('x',text)
            self.assertEqual(x.original_text,text); self.assertEqual(x.status,'UNSUPPORTED_QUALIFIER'); self.assertTrue(x.unsupported_components)

    def test_partial_parent_not_full(self):
        x=self.adapter.extract('x','Event 1 on host NODE9 recorded ProcessId as 41; some unknown behavior.')
        self.assertEqual(x.status,'VALID_PARTIAL'); self.assertEqual(len(x.atoms),1)

    def test_unknown_not_dropped(self):
        self.assertEqual(self.adapter.extract('x','Unknown event did something.').status,'UNSUPPORTED_PATTERN')

    def test_numeric_guid_ip_preserved(self):
        for field,value in [('ProcessGuid','{12345678-1234-1234-1234-123456789ABC}'),('ProcessId','00041'),('SourceIp','2001:db8::1')]:
            x=self.adapter.extract('x',f'Event 3 on host NODE9 recorded {field} as {value}.')
            self.assertEqual(x.atoms[0].attributes,((field,value),))


class RuleTests(unittest.TestCase):
    def rule(self,text,*events): return SemanticRules().evaluate(request(text,*events))

    def test_local_initiation_positive_and_refutation(self):
        text='On host NODE9, a process with ID 42 initiated a UDP connection to destination IP 192.0.2.4 on port 53.'
        for initiated,label in [('true','supported'),('false','contradicted'),(None,'insufficient')]:
            e=event(ProcessId=42,DestinationIp='192.0.2.4',DestinationPort=53,Protocol='udp',Initiated=initiated)
            r=self.rule(text,e); self.assertEqual(r.prediction,label); self.assertTrue(r.applicable)

    def test_wrong_entity_not_contradiction(self):
        r=self.rule('On host NODE9, a process with ID 999 initiated a UDP connection to destination IP 192.0.2.4 on port 53.',event(ProcessId=42,DestinationIp='192.0.2.4',DestinationPort=53,Protocol='udp',Initiated='false'))
        self.assertEqual(r.prediction,'insufficient')

    def test_module_hash_not_process_hash(self):
        e=event(code=7,Image=r'C:\Temp\actor.exe',ImageLoaded=r'C:\Temp\plugin.dll',Hashes='SHA256=ABCDEF')
        self.assertEqual(self.rule(r'The process C:\Temp\actor.exe has a SHA256 hash of ABCDEF.',e).prediction,'insufficient')
        self.assertEqual(self.rule('The image loaded on NODE9 has a SHA256 hash of ABCDEF.',e).prediction,'supported')

    def test_process_creation_not_module_load(self):
        text=r'The process C:\Temp\actor.exe was executed on host NODE9.'
        self.assertEqual(self.rule(text,event(code=7,Image=r'C:\Temp\actor.exe')).prediction,'insufficient')
        self.assertEqual(self.rule(text,event(code=1,Image=r'C:\Temp\actor.exe')).prediction,'supported')

    def test_registry_no_service_effect(self):
        r=self.rule('On host NODE9, the service plugin.dll was configured at 2026-01-02T03:04:05.123456+00:00 via SetValue event.',event(code=13,EventType='SetValue',Details='Description'))
        self.assertEqual(r.prediction,'insufficient')

    def test_authentication(self):
        for code,label in [(4624,'supported'),(4625,'contradicted')]:
            e=event(code=code,TargetUserName='jules'); e['provider']='Microsoft-Windows-Security-Auditing'; e['channel']='Security'
            self.assertEqual(self.rule('User jules logged on successfully to host NODE9.',e).prediction,label)

    def test_foreign_provider_no_semantics(self):
        e=event(code=1,Image='tool.exe'); e['provider']='unrelated'
        self.assertEqual(self.rule('The process tool.exe executed on host NODE9.',e).prediction,'insufficient')

    def test_aggregate_all_records_and_cardinality(self):
        e1=event('SYN-E1'); e2=event('SYN-E2')
        self.assertEqual(self.rule('All two records originated from the host NODE9.',e1,e2).prediction,'supported')
        self.assertEqual(self.rule('All three records originated from the host NODE9.',e1,e2).prediction,'insufficient')
        e2['host']='NODE10'
        self.assertEqual(self.rule('All two records originated from the host NODE9.',e1,e2).prediction,'insufficient')

    def test_multi_witness_conflict_not_cherry_picked(self):
        self.assertEqual(self.rule('Event 3 on host NODE9 recorded DestinationPort as 53.',event('SYN-E1',DestinationPort=53),event('SYN-E2',DestinationPort=80)).prediction,'insufficient')

    def test_nanosecond_time_no_rounding(self):
        e=event(code=1,Image='tool.exe'); e['timestamp_utc']='2026-01-02T03:04:05.123456100+00:00'
        self.assertEqual(self.rule('The process tool.exe executed on host NODE9 at 2026-01-02T03:04:05.123456200+00:00.',e).prediction,'insufficient')

    def test_temporal_joint_evidence(self):
        e1=event('SYN-E1'); e2=event('SYN-E2'); e2['timestamp_utc']='2026-01-02T03:04:06+00:00'
        self.assertEqual(self.rule('Record SYN-E1 occurred before record SYN-E2.',e1,e2).prediction,'supported')
        self.assertEqual(self.rule('Record SYN-E2 occurred before record SYN-E1.',e1,e2).prediction,'contradicted')

    def test_no_direct_contradiction_from_missing_telemetry(self):
        self.assertEqual(self.rule('Event 3 on host NODE9 recorded SourceIp as 192.0.2.5.',event()).prediction,'insufficient')

    def test_citation_validity_not_support(self):
        r=self.rule('Event 3 on host NODE9 recorded DestinationPort as 443.',event(DestinationPort=80))
        self.assertEqual(r.prediction,'contradicted'); self.assertTrue(r.evidence_ids)

    def test_value_semantics(self):
        self.assertTrue(equivalent('Image',r'C:\Windows\\Tool.exe','tool.exe'))
        self.assertTrue(equivalent('DestinationIp','2001:0db8::1','2001:db8::1'))
        self.assertTrue(equivalent('ProcessId','0x2a','42'))
        self.assertIsNone(equivalent('SourceHostname','-','NODE9'))


class FusionTests(unittest.TestCase):
    def setUp(self): self.spec=ModelSpec('synthetic-model','a'*40,'not-loaded',2048)

    def bound(self,req,pred='supported'):
        sem=SemanticVerdict(pred,pred,.99,False,True,'synthetic_test_score',self.spec.model_id,self.spec.revision,1,{'model_called':True,'truncated':False},{pred:.99})
        return BoundSemantic(req,representation(req,'compact'),sem)

    def test_false_support_guard_and_review_separation(self):
        req=request('On host NODE9, a process with ID 42 initiated a UDP connection to destination IP 192.0.2.4 on port 53.',event(ProcessId=42,DestinationIp='192.0.2.4',DestinationPort=53,Protocol='udp',Initiated='false'))
        r=DevelopmentCandidate(self.spec).evaluate(req,self.bound(req))
        self.assertEqual(r.prediction,'contradicted'); self.assertFalse(r.semantic_abstained); self.assertTrue(r.review_required)
        self.assertEqual(r.semantic_scores,{'supported':.99})

    def test_rule_nli_conflict_review(self):
        req=request('The process tool.exe executed on host NODE9.',event(code=1,Image='tool.exe'))
        self.assertEqual(DevelopmentCandidate(self.spec).evaluate(req,self.bound(req,'contradicted')).prediction,'insufficient')

    def test_wrong_request_and_representation_rejected(self):
        req=request('The process tool.exe executed on host NODE9.',event(code=1,Image='tool.exe'))
        core=DevelopmentCandidate(self.spec)
        with self.assertRaises(ValueError): core.evaluate(replace(req),self.bound(req))
        with self.assertRaises(ValueError): core.evaluate(req,replace(self.bound(req),evidence=replace(representation(req,'compact'),premise='fabrication')))

    def test_structured_view_keeps_all_fields_and_separates_roles(self):
        e=event(code=7,Image='actor.exe',ImageLoaded='module.dll',CustomField='unchanged')
        rep=structured_representation(request('The process actor.exe executed on host NODE9.',e))
        self.assertIn('loaded module',rep.premise); self.assertIn('CustomField',rep.premise); self.assertIn('unchanged',rep.premise)


class RankingTests(unittest.TestCase):
    def test_event_aware_not_global_image_priority(self):
        for code,expected,values in [(1,'Image',{'Image':'actor.exe','ProcessId':'42'}),(3,'DestinationIp',{'Image':'actor.exe','DestinationIp':'192.0.2.3','ProcessId':'42'}),(4624,'TargetUserName',{'Image':'actor.exe','TargetUserName':'jules','ProcessId':'42'})]:
            e=event(code=code,**values)
            if code==4624: e['provider']='Microsoft-Windows-Security-Auditing'
            inv=[FieldProposition(k,v,e['host'],code,None,(e['evidence_id'],)) for k,v in values.items()]
            selected,ranked=rank_omissions([e],inv,[],budget=1)
            self.assertEqual(selected[0].proposition.field,expected); self.assertTrue(ranked[0].factors)

    def test_kept_dedup_budget_and_foreign_fact(self):
        e=event(code=1,Image='actor.exe',ProcessId='42')
        p=FieldProposition('Image','actor.exe','NODE9',1,None,('SYN-E1',))
        row={'field':p.field,'value':p.value,'host':p.host,'event_code':1,'citation_ids':['SYN-E1']}
        self.assertEqual(rank_omissions([e],[p,p],[row])[0],())
        with self.assertRaises(ValueError): rank_omissions([e],[p],[],budget=3)
        with self.assertRaises(PermissionError): rank_omissions([e],[replace(p,evidence_ids=('FOREIGN',))],[])

    def test_cross_tenant_blocked(self):
        e1=event(); e2=event('SYN-E2'); e2['tenant_id']='OTHER'
        with self.assertRaises(PermissionError): rank_omissions([e1,e2],[],[])


if __name__=='__main__': unittest.main()
