"""Opt-in NCA rules plus the unchanged v3 applicability-aware fusion policy.

Rules see only the fixed cited evidence after extraction. NLI always receives
the original claim and original serialized evidence; no extraction is evidence.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

from egis_soc.development.contract import RuleTrace, VerifierOutput
from egis_soc.development.rules import SyntheticV0Rules
from egis_soc.pds01.natural_claim_adapter_v1 import NaturalClaimAdapter, parse_clause, validate_proposal
from egis_soc.pds01.remediation_candidate_v3 import (
    Verifier, RemediatedFieldRules, FieldProposition, BoundProposition, FIELDS,
)

VERSION = 'hybrid-nca-candidate-1'
SEMANTICS = {
    'process_creation': ('Sysmon', (1,)),
    'network_connection': ('Sysmon', (3,)),
    'dns_query': ('Sysmon', (22,)),
    'file_creation': ('Sysmon', (11,)),
    'registry_value_set': ('Sysmon', (13,)),
    'logon_success': ('Security', (4624,)),
    'logon_failure': ('Security', (4625,)),
}
PROVIDERS = {
    'Sysmon': frozenset({'Microsoft-Windows-Sysmon'}),
    'Security': frozenset({'Microsoft-Windows-Security-Auditing'}),
}


def _time(value):
    t=datetime.fromisoformat(value)
    if t.utcoffset() is None:
        raise ValueError('TIMEZONE_REQUIRED')
    return t.astimezone(timezone.utc)


def _component(event, name, value):
    if name == 'event_semantics':
        family,codes=SEMANTICS[value]
        if event.get('provider') not in PROVIDERS[family]:
            return 'missing'
        return 'match' if event.get('event_id') in codes else 'mismatch'
    if name == 'provider_family':
        actual=event.get('provider')
        return 'missing' if actual is None else 'match' if actual in PROVIDERS[value] else 'mismatch'
    actual=(event.get(name) if name in {'host','event_id','timestamp_utc',
        'evidence_id','source_ref','provider'} else event['event_data'].get(name))
    if actual is None or type(actual) not in (str,int) or str(actual)=='':
        return 'missing'
    if name == 'timestamp_utc':
        try:
            return 'match' if _time(str(actual)) == _time(value) else 'mismatch'
        except ValueError:
            return 'missing'
    if str(actual)==value:
        return 'match'
    return 'missing' if str(actual).casefold()==value.casefold() else 'mismatch'


class NCARules(SyntheticV0Rules):
    def __init__(self, adapter=None, *, structured=None):
        self.adapter=adapter or NaturalClaimAdapter()
        self.structured=dict(structured or {})
        self.extractions={}
        self.coverage={}

    def extraction(self, request):
        key=(request.pair.pair_id,request.pair.claim)
        if key not in self.extractions:
            self.extractions[key]=self.adapter.extract(*key)
        return self.extractions[key]

    def evaluate(self, request):
        pid=request.pair.pair_id
        if pid in self.structured:
            return RemediatedFieldRules(self.structured).evaluate(request)
        checks=request.citation_checks
        valid=bool(checks) and all(c.valid for c in checks)
        traces=[RuleTrace(VERSION+':citation','pass' if valid else 'insufficient',
            tuple(c.evidence_id for c in checks if c.valid),'CITATIONS_IN_FIXED_SET' if valid else 'INVALID_OR_MISSING_CITATION')]
        def output(pred,reason):
            return VerifierOutput(request,'V0',pred,pred=='insufficient',reason,
                                  tuple(traces),checks)
        if not valid:
            return output('insufficient','INVALID_OR_MISSING_CITATION')
        extraction=self.extraction(request)
        # Recheck rather than trust a caller-constructed VALID_FULL flag.
        rechecked=validate_proposal(pid,request.pair.claim,{'clauses':[
            {'text':p.text,'constraints':[{'name':k,'value':v} for k,v in p.constraints]}
            for p in extraction.propositions]})
        if (extraction.original_text != request.pair.claim or extraction.status != 'VALID_FULL'
                or not extraction.propositions or extraction.unsupported_components
                or rechecked.status != 'VALID_FULL' or rechecked.propositions != extraction.propositions
                or any(parse_clause(p.text,p.start) != p for p in extraction.propositions)):
            traces.append(RuleTrace(VERSION+':semantic','not_applicable',(),
                                    'FULL_SEMANTIC_PRESERVATION_UNVERIFIED'))
            self.coverage[pid]=[]
            return output('insufficient','RULE_NOT_APPLICABLE')
        events=[request.data.resolve(eid,incident_id=request.pair.incident_id,
            tenant_id=request.pair.tenant_id) for eid in request.citation_ids]
        verdicts=[]; coverage=[]; contributing=set()
        for index,p in enumerate(extraction.propositions):
            if p.temporal_order:
                left,order,right=p.temporal_order
                found={e['evidence_id']:e for e in events}
                pred='insufficient'
                if left in found and right in found and left != right:
                    try:
                        a,b=(_time(found[x]['timestamp_utc']) for x in (left,right))
                        yes=(a<b if order=='before' else a>b)
                        pred='supported' if yes else 'contradicted'
                        contributing.update((left,right))
                    except (KeyError,ValueError):
                        pass
                detail={'component':'temporal_order','ids':[left,right],'prediction':pred}
            else:
                asserted=dict(p.constraints)
                bound=bool(asserted.get('evidence_id') and asserted.get('source_ref'))
                candidates=events
                if 'evidence_id' in asserted:
                    candidates=[e for e in events if e['evidence_id']==asserted['evidence_id']]
                if 'source_ref' in asserted:
                    candidates=[e for e in candidates if e.get('source_ref')==asserted['source_ref']]
                rows=[{'evidence_id':e['evidence_id'], 'components':{
                    key:_component(e,key,value) for key,value in p.constraints}} for e in candidates]
                complete=[r for r in rows if all(v=='match' for v in r['components'].values())]
                refuted=(bound and len(rows)==1 and 'missing' not in rows[0]['components'].values()
                         and 'mismatch' in rows[0]['components'].values())
                pred='supported' if complete else 'contradicted' if refuted else 'insufficient'
                contributing.update(r['evidence_id'] for r in complete)
                if refuted: contributing.add(rows[0]['evidence_id'])
                detail={'component':'proposition','identity_kind':
                    'explicit_source_bound' if bound else 'existential', 'rows':rows,
                    'prediction':pred,'span':[p.start,p.end]}
                # Reuse released rule implementation for its exact supported schema.
                fields=[k for k in asserted if k in FIELDS]
                if (len(fields)==1 and {'host','event_id'} <= asserted.keys()
                        and set(asserted) <= {'host','event_id','timestamp_utc','evidence_id','source_ref',fields[0]}):
                    ids=request.citation_ids
                    try:
                        cls=BoundProposition if bound else FieldProposition
                        kwargs={'source_ref':asserted['source_ref']} if bound else {}
                        fp=cls(fields[0],asserted[fields[0]],asserted['host'],int(asserted['event_id']),
                            asserted.get('timestamp_utc'),ids,**kwargs)
                        canonical=replace(request,pair=replace(request.pair,claim=fp.text))
                        proof=RemediatedFieldRules({pid:fp}).evaluate(canonical)
                        detail['released_rule_prediction']=proof.prediction
                        if proof.prediction != pred:
                            # Additional safe existential coverage may differ on multiple
                            # witnesses; do not upgrade a result from this auxiliary proof.
                            detail['released_rule_difference']=True
                    except ValueError:
                        detail['released_rule_prediction']='NOT_APPLICABLE'
            verdicts.append(pred);coverage.append(detail)
            traces.append(RuleTrace(VERSION+f':component-{index}',
                {'supported':'pass','contradicted':'contradiction','insufficient':'insufficient'}[pred],
                request.citation_ids, 'FULL_COMPONENT_SUPPORT' if pred=='supported' else
                'DIRECT_REFUTATION' if pred=='contradicted' else 'MISSING_DECISIVE_EVIDENCE'))
        self.coverage[pid]=coverage
        pred=('insufficient' if 'insufficient' in verdicts else
              'contradicted' if 'contradicted' in verdicts else 'supported')
        result=output(pred,'NCA_FULL_SOURCE_SUPPORT' if pred=='supported' else
                      'NCA_DIRECT_REFUTATION' if pred=='contradicted' else 'NCA_UNRESOLVED_EVIDENCE')
        if pred!='insufficient' and set(request.citation_ids)-contributing:
            result=replace(result,review_required=True,decision_reason='NCA_EXTRA_CITATION_RELEVANCE_UNVERIFIED')
        return result


class NCAVerifier(Verifier):
    def compare(self, request):
        import hashlib
        v2,v3=super().compare(request)
        rule=self.rules.evaluate(request)
        if rule.review_required and v3.prediction!='insufficient':
            v3=replace(v3,review_required=True,decision_reason=rule.decision_reason)
        return v2,replace(v3,policy_version=VERSION,
                         policy_sha256=hashlib.sha256((VERSION+self.policy.sha256).encode()).hexdigest())
