"""Incident-aware source-only prioritization; never accepts evaluation facts.

Candidate inventory/budget/verifier are held fixed by the matched replay. Scores
are operational heuristics, not human criticality or learned acceptance gates.
"""
from dataclasses import asdict, dataclass
import ntpath

from egis_soc.pds01.semantic_rules_v6 import SYSMON, SECURITY

VERSION='omission-repair-priority-2-development'
MAX_REPAIRS=2


def signature(proposition):
    return (proposition.field,proposition.value,proposition.host,proposition.event_code,proposition.evidence_ids)


def row_signature(row):
    return (row['field'],row['value'],row['host'],row['event_code'],tuple(row['citation_ids']))


@dataclass(frozen=True)
class RankedFact:
    proposition: object
    score: float
    factors: tuple

    @property
    def record(self): return asdict(self)


def rank_omissions(events,inventory,kept,*,budget=MAX_REPAIRS):
    if type(budget) is not int or not 0<=budget<=MAX_REPAIRS:
        raise ValueError('MATCHED_TWO_REPAIR_CAP_REQUIRED')
    events=tuple(events); indexed={e['evidence_id']:e for e in events}
    if len(indexed)!=len(events): raise ValueError('UNIQUE_SOURCE_RECORDS_REQUIRED')
    scopes={(e['incident_id'],e['tenant_id']) for e in events}
    if len(scopes)!=1: raise PermissionError('CROSS_SCOPE_INVENTORY_FORBIDDEN')
    covered={row_signature(r) for r in kept}; covered_fields={r['field'] for r in kept}
    covered_ids={eid for r in kept for eid in r['citation_ids']}
    ranked=[]; seen=set()
    for p in inventory:
        sig=signature(p)
        if sig in covered or sig in seen: continue
        seen.add(sig)
        if len(p.evidence_ids)!=1 or p.evidence_ids[0] not in indexed:
            raise PermissionError('FOREIGN_OR_MULTI_RECORD_FACT')
        e=indexed[p.evidence_ids[0]]
        if e['host']!=p.host or e['event_id']!=p.event_code or str(e['event_data'].get(p.field))!=p.value:
            raise ValueError('SOURCE_EXACT_PROPOSITION_REQUIRED')
        if not p.value or p.value in {'-','[REDACTED]'}: continue
        field=p.field; code=e['event_id']; provider=e['provider']
        # Field salience depends on event role, not a globally privileged Image.
        relevant=set()
        if provider==SYSMON:
            relevant={1:{'Image','ParentImage','User'},3:{'DestinationIp','SourceIp','User'},
                      7:{'Image'},11:{'TargetFilename','Image'},13:{'TargetObject','Image'},
                      22:{'Image'}}.get(code,set())
        elif provider==SECURITY and code in {4624,4625}:
            relevant={'TargetUserName','IpAddress','SourceIp'}
        semantic=4 if field in relevant else 1
        # An entity ID has diagnostic value but little standalone interpretation.
        interpretability=0 if field in {'ProcessGuid','ProcessId'} else 2
        novelty=2 if field not in covered_fields else 0
        event_novelty=1 if p.evidence_ids[0] not in covered_ids else 0
        incident_relevance=0
        if field in {'TargetObject','TargetFilename','DestinationIp','SourceIp','ParentImage'}:
            incident_relevance=1
        # Different actor basenames in the same incident warrant interpretation;
        # no external threat vocabulary or reference criticality enters ranking.
        if field=='Image':
            actors={ntpath.basename(str(x['event_data'].get('Image',''))).casefold() for x in events}
            incident_relevance=int(len(actors)>1)
        factors=(('event_role_relevance',semantic),('interpretability',interpretability),
                 ('field_novelty',novelty),('event_novelty',event_novelty),
                 ('incident_context',incident_relevance),('observability_source_exact',1))
        ranked.append(RankedFact(p,float(sum(v for _,v in factors)),factors))
    ranked.sort(key=lambda r:(-r.score,r.proposition.evidence_ids,r.proposition.field,r.proposition.value))
    # Equal-score selection favors new event coverage before auxiliary metadata.
    selected=[]; pending=list(ranked); used=set()
    while pending and len(selected)<budget:
        best=max(pending,key=lambda r:(r.score+(0.5 if not set(r.proposition.evidence_ids)&used else 0),-ranked.index(r)))
        selected.append(best); pending.remove(best); used.update(best.proposition.evidence_ids)
    return tuple(selected),tuple(ranked)
