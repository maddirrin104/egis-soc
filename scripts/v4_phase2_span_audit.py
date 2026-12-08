"""Post-hoc source-contract span audit, not independent supporting-span gold."""
import argparse
from collections import Counter
import json
from pathlib import Path

from nca_benchmark_v1 import write
from v4_research import sha


def audit(folder,output):
    manifest=json.loads((folder/'manifest.json').read_bytes())
    for name,digest in manifest['files_sha256'].items():
        if sha(folder/name)!=digest:raise ValueError('token_diagnostic_drift')
    rows=[];loss=Counter();polarity=Counter()
    import re
    for path in sorted(folder.glob('V4F-*.json')):
        r=json.loads(path.read_bytes());record=1;fields=[]
        for f in r['fields']:
            if f['field']=='separator':record+=1;continue
            status='lost_all' if f['tokens'] and f['lost_tokens']==f['tokens'] else 'lost_partial' if f['lost_tokens'] else 'retained'
            fields.append({'record_index':record,'field':f['field'],'status':status,'span':f['span'],
                           'tokens':f['tokens'],'lost_tokens':f['lost_tokens']})
            if f['lost_tokens']:loss[f'{record}:{f["field"]}:{status}']+=1
        # Mechanical literal markers only, NOT a polarity or temporal parser.
        markers=[]
        for match in re.finditer(r'\b(?:not|no|never|without|before|after|all|every|only|none)\b',r['premise'],re.I):
            affected=[t for t in r['tokens'] if t['sequence']==0 and t['offset'][1]>match.start() and t['offset'][0]<match.end()]
            status='lost' if any(not t['retained'] for t in affected) else 'retained'
            markers.append({'literal':match.group().lower(),'span':[match.start(),match.end()],'status':status})
            polarity[match.group().lower()+':'+status]+=1
        kind=r['kind']
        if kind in {'source_bound_field','fresh_natural_syntax','source_bound_mismatch','negation'}:
            dependencies=[f for f in fields if f['record_index']==1 and f['field']=='Image']
            mechanism='FIRST_RECORD_IMAGE_SOURCE_CONTRACT_PROBE'
        elif kind in {'multi_event_temporal','temporal_refutation'}:
            dependencies=[f for f in fields if f['field']=='UtcTime']
            mechanism='TOP_LEVEL_TIMESTAMPS_OMITTED; UtcTime_ONLY_POTENTIAL_SURROGATE_NOT_EQUIVALENCE_CERTIFIED'
        else:
            dependencies=[];mechanism='SOURCE_CONTRACT_REFERENCE_INSUFFICIENT_NOT_PROVEN_BY_RETRIEVAL'
        rows.append({'pair_id':r['pair_id'],'kind':kind,'source_contract_probe':mechanism,
                     'dependency_fields':dependencies,'literal_markers':markers,
                     'hypothesis_preserved':r['hypothesis_lost']==0,
                     'premise_tokens':r['premise_tokens'],'hypothesis_tokens':r['hypothesis_tokens'],
                     'premise_allocation':r['premise_tokens']-r['premise_lost'],
                     'retention_semantics':'MECHANICAL_FIELD_SPANS_NOT_INDEPENDENT_GOLD'})
    result={'scope':'EXPOSED_ARCHIVED36_POSTHOC_DIAGNOSTICS_NOT_FRESH_EVALUATION',
            'n':len(rows),'loss_by_record_field':dict(loss),'literal_marker_counts':dict(polarity),
            'source_contract_probe_n':sum(bool(r['dependency_fields']) for r in rows),
            'rows':rows,'independent_support_span_annotations':0,
            'retrieval_causality':'NOT_ESTABLISHED_FIXED_CITATIONS',
            'taxonomy':['WHOLE_SECOND_RECORD_LOSS','PARTIAL_FIRST_RECORD_TAIL_LOSS',
              'TOP_LEVEL_TIME_ID_PROVENANCE_OMISSION','MODEL_DOMAIN_OR_SERIALIZATION_SENSITIVITY',
              'EVIDENCE_INSUFFICIENT_FOR_CAUSAL_UNIVERSAL_CLAIMS','RULE_GRAMMAR_COVERAGE',
              'FUSION_SUFFICIENCY_REJECTION','UNKNOWN_SEMANTIC_SUPPORT_SPANS']}
    write(output,result)
    print(json.dumps({'n':len(rows),'literal_marker_counts':dict(polarity),'source_contract_probe_n':result['source_contract_probe_n']}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();audit(a.folder,a.output)
