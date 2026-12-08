"""Reference construction/visibility audit; NOT automated semantic adjudication."""
import json
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import hashlib

from nca_benchmark_v1 import write
from v4_research import sha

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')


def run():
    cohort_names=('v4-aah-fresh-20261203-01','v4-compact-fresh-20261203-01',
                  'v4-compact-fallback-fresh-20261203-01','phase3-fresh-20261203-01')
    summaries={}
    for name in cohort_names:
        folder=PRIVATE/name;manifest=json.loads((folder/'manifest.json').read_bytes())
        if sha(folder/'cases.json')!=manifest['files_sha256']['cases.json']:raise ValueError('reference_archive_drift')
        cases=json.loads((folder/'cases.json').read_bytes())
        counts=Counter(c['reference'] for c in cases);texts=Counter(c['claim'] for c in cases)
        summaries[name]={'n':len(cases),'class_counts':dict(counts),'distinct_claim_texts':len(texts),
            'repeated_text_occurrences':sum(n-1 for n in texts.values()),
            'reference_provenance':'AI_AUTHORED_SOURCE_CONTRACT_NOT_GOLD','human_qualified':False,
            'class_contract':'S requires full support; C requires direct opposing same-entity/event evidence; missing fact I',
            'class_consistency':'No model-generated corrections applied; semantic accuracy UNKNOWN until actual source-first review',
            'manifest_sha256':sha(folder/'manifest.json')}
    current=PRIVATE/cohort_names[-1];cases=json.loads((current/'cases.json').read_bytes())
    inputs={r['pair_id']:r for r in json.loads((current/'inputs.json').read_bytes())}
    audits=[]
    for c in cases:
        row=inputs[c['pair_id']];events=row['events'];ids=row['evidence_ids']
        if (c['parent_record_ids']!=ids or c['claim']!=row['claim'] or
            any(e['incident_id']!=row['incident_id'] or e['tenant_id']!=row['tenant_id'] for e in events)):
            raise ValueError('source_contract_scope_or_text_mismatch')
        ids_in_claim=any(eid in c['claim'] for eid in ids)
        times=[datetime.fromisoformat(e['timestamp_utc'].replace('Z','+00:00')) for e in events]
        if any(t.utcoffset() is None for t in times):raise ValueError('timezone_ambiguous_reference')
        flags=['AI_AUTHOR_NOT_HUMAN_ADJUDICATED','SOURCE_SCOPE_NOT_WHOLE_INCIDENT_OBSERVABILITY']
        if ids_in_claim:flags.append('OPAQUE_ID_OR_SOURCE_BINDING_IN_CLAIM_NOT_MODEL_VISIBLE_IN_LEGACY_OR_COMPACT_PREMISE')
        if c['kind'] in {'two_event_time','inverse_time'}:
            flags.append('TOP_LEVEL_TIME_OMITTED_ORIGINAL;EVENT_DATA_UtcTime_SURROGATE_NEEDS_SOURCE_EQUIVALENCE_REVIEW')
        if c['reference']=='insufficient':flags.append('ABSENCE_IS_NOT_CONTRADICTION;DO_NOT_INFER_ATTACK_OUTCOME_OR_OPERATOR')
        audits.append({'pair_id':c['pair_id'],'kind':c['kind'],'stratum':c['stratum'],
          'reference':c['reference'],'flags':flags,'mechanical_scope_identity_pass':True,
          'source_values_unchanged':True,'all_values_visible_when_nontruncated':'EVENT_DATA_PLUS_SELECTED_CONTEXT_NOT_ARBITRARY_SOURCE_METADATA',
          'opaque_pointer_free':not ids_in_claim,'semantic_reference_validity':'UNKNOWN_REQUIRES_OWNER'})
    packet=PRIVATE/'v4-owner-source-review-20261203-02.json'
    original=json.loads(packet.read_bytes())
    copy=PRIVATE/'phase3-blind10-completed-01.json';completed=json.loads(copy.read_bytes())
    from v4_phase2_review import validate
    review=validate(original,completed)
    result={'scope':'PHASE3_SEMANTIC_REFERENCE_VALIDITY_AUDIT_NOT_HUMAN_ADJUDICATION',
       'observed_utc':datetime.now(timezone.utc).isoformat(),'cohorts':summaries,'fresh48_rows':audits,
       'fresh48_opaque_pointer_free_ids':[r['pair_id'] for r in audits if r['opaque_pointer_free']],
       'pointer_free_subpopulation_pre_score':'VISIBILITY_DIAGNOSTIC_DECLARED_BEFORE_AGGREGATE_SCORING_NOT_NEW_INDEPENDENT_VALIDATION',
       'mechanical_consistency':'PASS','semantic_correctness':'UNRESOLVED;NO_MODEL_SELECTED_FROM_GOLD',
       'blind10':review,'original_packet_sha256':sha(packet),'completed_copy_sha256':sha(copy),
       'NLI_wiring':'Official cards/config plus actual three-probe preflight confirms CEN baseline vs ENC alternatives, premise first',
       'multi_event':'Whole joint evidence required; source-bound provenance/chronology checked; do not vote per-event entailment',
       'conflict':'Different ProcessIds refute same-value claim, not proof of attack/operator; unresolved opposite facts about one entity require review',
       'no_reference_relabeling':True}
    write(ROOT/'experiments/phase3_reference_audit_20261203.json',result)
    print(json.dumps({'fresh48_pointer_free_n':sum(r['opaque_pointer_free'] for r in audits),
                      'blind10_judgments':review['reviewed_n'],'semantic_gold':'NONE'}))


if __name__=='__main__':run()
