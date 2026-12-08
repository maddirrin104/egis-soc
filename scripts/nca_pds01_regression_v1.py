"""One-shot, full50 historical development regression AFTER NCA lock. No tuning."""
import argparse
import json
from pathlib import Path
from collections import Counter

import pds01_development_experiment as baseline
from nca_benchmark_v1 import (
    write,sha,verify_lock,RecordingNLI,evaluate,metrics,adapter_quality,
)
from egis_soc.development_v2 import NLIPair
from egis_soc.pds01.accepted_development import (
    ACCEPTED_FILE_HASHES,load_accepted_development_events,
    load_reviewed_development_rows,select_accepted_evidence,
)
from egis_soc.pds01.development_runtime import AcceptedVerifierInput
from egis_soc.pds01.natural_claim_adapter_v1 import NaturalClaimAdapter,LocalExtractor
from egis_soc.w8_actual import LocalOnlyNLIBackend
from egis_soc.w6_profiling import _tree_rss


def run(root,lock_path,historical,output):
    lock=json.loads(lock_path.read_bytes());verify_lock(lock)
    baseline._preflight_model_cache()
    prior=json.loads((historical/'result.json').read_bytes())
    manifest=json.loads((historical/'manifest.json').read_bytes())
    if sha((historical/'result.json').read_bytes())!=manifest['result_sha256']:
        raise ValueError('HISTORICAL_ARCHIVE_DRIFT')
    previous={r['pair_id']:r for r in prior['cases']}
    if len(previous)!=50: raise ValueError('FULL50_REQUIRED')
    if output.parent.resolve()!=(root/'development-experiments-v1').resolve():
        raise ValueError('PRIVATE_CREATE_ONLY_OUTPUT_REQUIRED')
    output.mkdir(exist_ok=False)
    write(output/'lock.json',dict(candidate_lock_sha256=sha(lock_path.read_bytes()),
        source_sha256=lock['source_sha256'],historical_manifest_sha256=sha((historical/'manifest.json').read_bytes()),
        classification='HISTORICAL_DEVELOPMENT_REGRESSION_NOT_INDEPENDENT_TEST',
        denominator=50,missing_policy=lock['missing_policy']))
    backend=RecordingNLI(LocalOnlyNLIBackend());adapter=NaturalClaimAdapter(LocalExtractor());rows=[]
    for group in sorted(ACCEPTED_FILE_HASHES):
        data=load_accepted_development_events(root/'reviewed-development-v1',root/'development-provisional-v1',group)
        reviewed=load_reviewed_development_rows(root/'reviewed-development-v1',group)
        for source in reviewed.pairs:
            ids=tuple(source['evidence_ids'])
            pair=NLIPair(source['pair_id'],data.incident_id,data.tenant_id,source['claim'],ids)
            request=AcceptedVerifierInput.from_accepted_development(select_accepted_evidence(data,ids),pair,citation_ids=ids)
            row=evaluate(request,backend,adapter)
            old=previous[pair.pair_id]
            if (row['claim_sha256']!=old['claim_sha256'] or source['label']!=old['label']
                    or sha(baseline.canonical_bytes(list(ids)))!=old['ordered_evidence_sha256']):
                raise ValueError('HISTORICAL_POPULATION_CHANGED')
            row.update(group=group,label=source['label'])
            rows.append(row)
            # Private checkpoint: no labels enter extraction or factual verification.
            write(output/f'pair-{len(rows):03d}.json',row)
            print(json.dumps({'group':group,'completed':len(rows),'total':50}),flush=True)
    if len(rows)!=50 or {r['pair_id'] for r in rows}!=set(previous):
        raise ValueError('FULL_POPULATION_NOT_PRESERVED')
    result=dict(population_n=50,excluded_n=0,missing_n=0,metrics=metrics(rows),
        adapter_quality=adapter_quality(rows),cases=rows,nli=backend.records,
        semantic_quality_reference='NA_NO_NEW_INDEPENDENT_EXTRACTION_REFERENCE_PDS_LABELS_ARE_FACTUAL_ONLY',
        errors=dict(Counter(r['arms']['nca_hybrid']['decision_reason'] for r in rows)),
        resource={'process_tree_rss_bytes_point':_tree_rss(),'scope':'Python tree; separate Ollama excluded'})
    write(output/'result.json',result)
    verify_lock(lock)
    write(output/'manifest.json',{'file_sha256':{p.name:sha(p.read_bytes()) for p in output.iterdir() if p.is_file()},
                                 'status':'PASS_EXECUTION_DEVELOPMENT_REGRESSION'})
    print(json.dumps({'status':'PASS','population':50,'metrics':result['metrics']}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','lock','historical','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();run(a.root,a.lock,a.historical,a.output)
