"""Verify frozen NCA artifacts and export aggregate-only development results.

This post-run reader never changes a candidate, prediction, reference or archive.
Private claim/evidence text stays in the authorized PDS output directories.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from nca_benchmark_v1 import sha,verify_lock,write


def check_archive(path):
    manifest=json.loads((path/'manifest.json').read_bytes())
    for name,digest in manifest['file_sha256'].items():
        target=path/name
        if target.is_symlink() or not target.is_file() or sha(target.read_bytes())!=digest:
            raise ValueError('ARCHIVE_DRIFT:'+name)
    expected=set(manifest['file_sha256'])|{'manifest.json'}
    actual={p.relative_to(path).as_posix() for p in path.rglob('*') if p.is_file()}
    if actual!=expected: raise ValueError('ARCHIVE_FILE_SET_CHANGED')
    return {'path':str(path.resolve()),'manifest_sha256':sha((path/'manifest.json').read_bytes()),
            'verified_file_n':len(manifest['file_sha256'])}


def aggregate(path):
    verified=check_archive(path)
    r=json.loads((path/'result.json').read_bytes())
    rows=r['cases']
    return {'archive':verified,'population_n':len(rows),'metrics':r['metrics'],
        'class_distribution':dict(Counter(x['label'] for x in rows)),
        'adapter_quality':r['adapter_quality'],
        'truncated_n':sum(x['nli_truncated'] for x in rows),
        'truncation_audit':[{'pair_id':x['pair_id'],'group':x.get('group'),
            **x['nli_input_audit']} for x in rows if x['nli_truncated']],
        'extraction_reason_counts':dict(Counter(reason for x in rows for reason in x['extraction']['reasons'])),
        'coverage_types':dict(Counter(p['claim_type'] for x in rows for p in x['extraction']['propositions'])),
        'semantic_reference_assessments':r.get('semantic_reference_assessments'),
        'unsafe_synthetic_only_ablation':r.get('unsafe_synthetic_only_ablation'),
        'resource':r['resource'],
        'nli_unique_input_n':len(r['nli']),
        'nli_score_total_ns':sum(x['score_ns'] for x in r['nli']),
        'nli_score_ns_p50':percentile([x['score_ns'] for x in r['nli']],.5),
        'nli_score_ns_p95':percentile([x['score_ns'] for x in r['nli']],.95),
        'adapter_total_ns':sum(x['extraction']['latency_ns'] for x in rows)}


def percentile(values,fraction):
    from pds01_development_experiment import _percentile
    return _percentile(values,fraction)


def pipeline(path):
    checked=check_archive(path)
    r=json.loads((path/'result.json').read_bytes())
    if r['common_s2_fork_sha256']!=sha((path/'s2-fork.json').read_bytes()):
        raise ValueError('COMMON_S2_FORK_DRIFT')
    return {**{key:r[key] for key in ('group','status','original_claim_n',
        'unparsed_sentence_n','s2_kept_n','omission_candidates_n','accepted_repairs_n',
        'final_claim_n','adapter_quality','prediction_counts','review_n','citation_validity_n',
        'cfr','ucr','csa')},'archive':checked,'fork_verified':True,
        'frozen_original_kept_n':sum(row['arms']['frozen_v3']['prediction']=='supported'
            and not row['arms']['frozen_v3']['review_required'] for row in r['s2_claims'] if 'arms' in row),
        'adapter_total_ns':sum(row['extraction']['latency_ns'] for row in r['s2_claims'] if 'extraction' in row),
        'retained_original_text_exact':all(row['text']==row['extraction']['original_text'] for row in r['final_original_claims']),
        'repair_attempt_n':len(r['repairs'])}


def budget_audit(root,archive):
    """Post-run source-only visibility, no additional inference or selection."""
    from egis_soc.pds01.accepted_development import load_reviewed_development_rows,load_accepted_development_events
    from egis_soc.development_retrieval import _passage
    r=json.loads((archive/'result.json').read_bytes());out=[]
    for result in r['cases']:
        if not result['nli_truncated']: continue
        group=result['group']
        data=load_accepted_development_events(root/'reviewed-development-v1',root/'development-provisional-v1',group)
        pair=next(p for p in load_reviewed_development_rows(root/'reviewed-development-v1',group).pairs if p['pair_id']==result['pair_id'])
        passages=[_passage(data.resolve(eid,incident_id=data.incident_id,tenant_id=data.tenant_id)) for eid in pair['evidence_ids']]
        text='\n---\n'.join(passages)
        audit=result['nli_input_audit']
        if sha(text.encode())!=audit['premise_sha256']: raise ValueError('BUDGET_AUDIT_PREMISE_DRIFT')
        cutoff=audit['retained_character_end']['premise']
        offset=0;fields=[]
        for passage in passages:
            for line in passage.splitlines(keepends=True):
                name=line.partition(':')[0]
                if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',name):
                    name='MULTILINE_VALUE_CONTINUATION'
                fields.append({'field_name':name,
                    'visibility':'full' if offset+len(line.rstrip())<=cutoff else 'partial' if offset<cutoff else 'lost'})
                offset+=len(line)
            offset+=5
        out.append({'pair_id':pair['pair_id'],'tokens_before':audit['tokens_before'],
            'tokens_after':audit['tokens_after'],'evidence_records':len(passages),'field_visibility':fields,
            'decisive_field_assessment':'NA_NO_INDEPENDENT_SEMANTIC_EXTRACTION_REFERENCE',
            'policy':'NLI incompleteness retained, candidate abstains unless full source proof; any truncation requires review'})
    return out


def run(benchmark,pds,pipelines,root,output):
    verify_lock(json.loads((benchmark/'lock.json').read_bytes()))
    result={'classification':'DEVELOPMENT_ONLY_GENERALIZATION_NOT_ESTABLISHED',
        'candidate_lock_sha256':sha((benchmark/'lock.json').read_bytes()),
        'engineering':aggregate(benchmark),'pds01':aggregate(pds),
        'pipelines':[pipeline(p) for p in pipelines],
        'pds_budget_audit':budget_audit(root,pds)}
    write(output,result)
    print(json.dumps({'status':'PASS','output':str(output),
        'benchmark_n':result['engineering']['population_n'],'pds_n':result['pds01']['population_n'],
        'pipeline_n':len(pipelines),'summary_sha256':sha(output.read_bytes())}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('benchmark','pds','root','output'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--pipeline',type=Path,action='append',required=True)
    args=parser.parse_args();run(args.benchmark,args.pds,args.pipeline,args.root,args.output)
