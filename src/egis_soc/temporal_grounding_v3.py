"""Finite whole-claim temporal witnesses, not general natural-language reasoning.

Only observation order of explicitly identified same-host/ProcessGuid records.
No causality, security outcome, timestamp imputation or frozen-V5 modification.
"""
from dataclasses import dataclass
from datetime import datetime,timezone
import json
import re
import uuid

from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_hybrid_v5 import HybridDecision,BoundSemantic
from egis_soc.pds01.semantic_verifier_v1 import verify_representation
from egis_soc.adapted_hybrid_v2 import AdaptedHybridCandidate

VERSION='explicit-temporal-witness-development-3'
Q=r'"(?:\\.|[^"\\])*"'
T=r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:\d\d)'
PATTERNS=[
    re.compile(r'On host (?P<host>'+Q+r'), event (?P<left_code>\d+) at (?P<left_time>'+T+r') was observed (?P<relation>before|after) event (?P<right_code>\d+) at (?P<right_time>'+T+r'); both observations record ProcessGuid=(?P<guid>'+Q+r')\.'),
    re.compile(r'For ProcessGuid=(?P<guid>'+Q+r') on host (?P<host>'+Q+r'), observation of event (?P<left_code>\d+) at (?P<left_time>'+T+r') occurred (?P<relation>before|after) observation of event (?P<right_code>\d+) at (?P<right_time>'+T+r')\.')]


def utc_nanoseconds(value):
    m=re.fullmatch(r'(?P<base>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(?P<f>\d{1,9}))?(?P<zone>Z|[+-]\d\d:\d\d)',value)
    if not m:raise ValueError('complete_timezone_timestamp_required')
    dt=datetime.fromisoformat(m['base']+m['zone'].replace('Z','+00:00')).astimezone(timezone.utc)
    delta=dt-datetime(1970,1,1,tzinfo=timezone.utc)
    return (delta.days*86400+delta.seconds)*10**9+int((m['f'] or '').ljust(9,'0') or '0')


def guid_identity(value):
    parsed=uuid.UUID(str(value).strip('{}'))
    if parsed.int==0:raise ValueError('zero_guid_not_entity_proof')
    return parsed


@dataclass(frozen=True)
class TemporalWitness:
    applicable: bool
    prediction: str
    reason: str
    evidence_ids: tuple=()


def witness(request):
    try:events=checked_events(request)
    except (ValueError,PermissionError):return TemporalWitness(True,'insufficient','SECURITY_SCOPE_OR_PROVENANCE_GATE')
    if len(request.pair.claim)>6000:return TemporalWitness(False,'insufficient','UNSUPPORTED_CLAIM_BUDGET')
    matched=next(((i,m) for i,p in enumerate(PATTERNS) if (m:=p.fullmatch(request.pair.claim))),None)
    match=matched[1] if matched else None
    if not match:return TemporalWitness(False,'insufficient','WHOLE_TEMPORAL_FRAME_NOT_RECOGNIZED')
    if len(events) not in (1,2):return TemporalWitness(False,'insufficient','EXACT_ENDPOINT_SCOPE_REQUIRED')
    if any(e['provider']!='Microsoft-Windows-Sysmon' or e['channel']!='Microsoft-Windows-Sysmon/Operational' for e in events):
        return TemporalWitness(False,'insufficient','PROVIDER_SPECIFIC_ENTITY_PROOF_UNSUPPORTED')
    try:
        host=json.loads(match['host']);expected_guid=guid_identity(json.loads(match['guid']))
        left_time=utc_nanoseconds(match['left_time']);right_time=utc_nanoseconds(match['right_time'])
        if not isinstance(host,str) or not host:return TemporalWitness(False,'insufficient','HOST_FRAME_INVALID')
        def endpoint(code,time):
            return [e for e in events if e['event_id']==int(code) and e['host'].casefold()==host.casefold()
                and utc_nanoseconds(e['timestamp_utc'])==time]
        left=endpoint(match['left_code'],left_time);right=endpoint(match['right_code'],right_time)
        if len(left)!=1 or len(right)!=1:
            return TemporalWitness(True,'insufficient','TEMPORAL_ENDPOINT_MISSING_OR_AMBIGUOUS')
        a,b=left[0],right[0]
        if a['evidence_id']==b['evidence_id'] or left_time==right_time:
            return TemporalWitness(True,'insufficient','DISTINCT_TIME_ORDER_NOT_OBSERVABLE')
        raw_guids=[e['event_data'].get('ProcessGuid') for e in (a,b)]
        if any(not g for g in raw_guids):return TemporalWitness(True,'insufficient','ENTITY_FIELD_MISSING_NOT_REFUTATION')
        actual_guids=[guid_identity(g) for g in raw_guids]
        ids=(a['evidence_id'],b['evidence_id'])
        if any(g!=expected_guid for g in actual_guids):
            if matched[0]==1:
                # In the entity-first frame GUID is a referent, not a separate
                # asserted source-field proposition. A different entity is not
                # counter-evidence about the requested entity.
                return TemporalWitness(True,'insufficient','REQUESTED_ENTITY_NOT_BOUND_NO_REFUTATION',ids)
            return TemporalWitness(True,'contradicted','SAME_BOUND_ENDPOINT_EXPLICIT_GUID_COUNTEREVIDENCE',ids)
        actual='before' if left_time<right_time else 'after'
        return TemporalWitness(True,'supported' if actual==match['relation'] else 'contradicted',
            'COMPLETE_SAME_ENTITY_OBSERVATION_ORDER_PROOF' if actual==match['relation'] else 'SAME_BOUND_ENDPOINT_OPPOSING_UTC_ORDER',ids)
    except (ValueError,TypeError,KeyError):
        return TemporalWitness(False,'insufficient','ENTITY_OR_TIMESTAMP_NOT_SAFELY_INTERPRETABLE')


class TemporalGroundedHybrid:
    version=VERSION
    def __init__(self,spec):
        self.spec=spec;self.legacy=AdaptedHybridCandidate(spec)

    def evaluate(self,request,bound):
        if not isinstance(bound,BoundSemantic) or bound.request is not request:
            raise ValueError('same_request_bound_semantic_required')
        verify_representation(request,bound.representation)
        if (bound.verdict.model_id!=self.spec.model_id or bound.verdict.revision!=self.spec.revision
                or bound.representation.mode!='compact'):
            raise ValueError('exact_selected_candidate_and_compact_view_required')
        proof=witness(request)
        if not proof.applicable:return self.legacy.evaluate(request,bound)
        state='APPLICABLE_TEMPORAL_'+proof.prediction.upper()
        if proof.prediction=='contradicted':
            return HybridDecision('contradicted',False,True,state,False,False,proof.reason)
        if proof.prediction=='insufficient':
            return HybridDecision('insufficient',True,True,state,False,False,proof.reason)
        semantic=bound.verdict
        available=semantic.token_diagnostics.get('model_called') is True and not semantic.token_diagnostics.get('truncated',False) and not semantic.abstained
        if available and semantic.verdict=='contradicted':
            return HybridDecision('insufficient',True,True,state,False,False,'TEMPORAL_SOURCE_SEMANTIC_CONFLICT_REVIEW')
        return HybridDecision('supported',False,True,state,False,False,proof.reason)
