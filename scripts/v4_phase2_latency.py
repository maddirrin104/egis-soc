"""Uncached pinned-NLI service timing on predeclared archived input positions.

No candidate/reference edits, score selection or accuracy re-evaluation.
"""
import argparse
import json
from pathlib import Path
import time

from egis_soc.development_retrieval import _passage
from egis_soc.development_v2 import MODEL_REVISION
from egis_soc.w8_actual import LocalOnlyNLIBackend
from nca_benchmark_v1 import write
from v4_research import sha
import pds01_development_experiment as baseline


def run(root,output):
    import os
    baseline._preflight_model_cache()
    repo=Path(__file__).resolve().parents[1]
    pins=json.loads((repo/'experiments/w4_matched_synthetic_v1/manifest.json').read_bytes())['model_cache_file_sha256']
    snapshot=Path(os.environ['HF_HUB_CACHE'])/'models--cross-encoder--nli-distilroberta-base'/'snapshots'/MODEL_REVISION
    if any(sha(snapshot/n)!=h for n,h in pins.items()):raise ValueError('pinned_model_tokenizer_drift')
    backend=LocalOnlyNLIBackend();rows=[]
    for cohort,ds,run_id,indices in (
        ('long60','v4-compact-fresh-20261203-01','v4-compact-run-20261203-01',(2,7,12)),
        ('short36','v4-compact-fallback-fresh-20261203-01','v4-compact-fallback-run-20261203-01',(2,5,7))):
        parent=root/'development-experiments-v1';dataset=parent/ds;archive=parent/run_id
        m=json.loads((archive/'manifest.json').read_bytes())
        if any(sha(archive/n)!=h for n,h in m['files_sha256'].items()):raise ValueError('archive_drift')
        cases=json.loads((dataset/'cases.json').read_bytes())
        lock=json.loads((archive/'lock.json').read_bytes())
        if sha(dataset/'manifest.json')!=lock['dataset_manifest_sha256']:raise ValueError('dataset_drift')
        dm=json.loads((dataset/'manifest.json').read_bytes())
        if sha(dataset/'cases.json')!=dm['files_sha256']['cases.json']:raise ValueError('cases_drift')
        for index in indices:
            trace=json.loads((archive/f'pair-{index+1:03d}.json').read_bytes())['traces']
            events=[a['event'] for a in trace['compact']['audit']['aliases']]
            original='\n---\n'.join(_passage(e) for e in events)
            inputs={'original':original,**{mode:trace[mode]['premise'] for mode in ('compact','claim_aware','multi_evidence') if trace[mode]['diagnostic']['fits']}}
            for mode,premise in inputs.items():
                hypothesis=cases[index]['claim'];times=[]
                # One untimed warmup, then three uncached calls on the same
                # backend. No RecordingNLI/memoized result is used here.
                backend.score(premise,hypothesis)
                for _ in range(3):
                    t=time.perf_counter_ns();_,truncated=backend.score(premise,hypothesis)
                    times.append(time.perf_counter_ns()-t)
                rows.append({'cohort':cohort,'pair_id':cases[index]['pair_id'],'mode':mode,
                    'times_ns':times,'pair_tokens':len(backend.tokenizer(premise,hypothesis,truncation=False)['input_ids']),
                    'truncated':truncated})
    result={'scope':'UNCACHED_WARM_NLI_SERVICE_TIMING_NOT_ACCURACY_REEVALUATION',
        'sampling':'FIXED_INPUT_POSITIONS_BEFORE_TIMING_NOT_REPRESENTATIVE_OR_LABEL_SELECTED',
        'repeats':3,'warmup_per_input':1,'rows':rows,
        'includes':'TOKENIZATION_AND_MODEL_FORWARD_ONLY; NO_RETRIEVAL_OR_CANDIDATE_FUSION',
        'excludes':'COLD_LOAD_RESOURCE_PEAKS_AND_SYSTEM_LATENCY'}
    write(output,result);print('PASS uncached latency inputs',len(rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.root,a.output)
