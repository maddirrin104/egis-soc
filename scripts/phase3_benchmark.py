"""Locked local semantic model diagnostics: label-free workers, then scoring.

No final/OOD populations. All source/reference archives are create-only; a
candidate error aborts the completed table rather than shrinking denominators.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import threading
import time

import psutil
from nca_benchmark_v1 import write,metrics
from v4_research import private_new,sha
from v4_phase2_research import load,make_request
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec,HFVerifier,OllamaVerifier,representation
from egis_soc.pds01.hybrid_nca_candidate_v1 import NCARules

ROOT=Path(__file__).resolve().parents[1]
PRIVATE_ROOT=Path('D:/ml-for-cs/egis-w2-backup/pds01')
MODEL_RECEIPT=ROOT/'experiments/phase3_model_acquisition_20261203.json'
SOURCES=('src/egis_soc/pds01/semantic_verifier_v1.py','scripts/phase3_benchmark.py','scripts/phase3_prepare.py')
MODELS=('current','deberta','modernbert','qwen','rules')
QWEN_DIGEST='d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04'


class Memory:
    def __init__(self,pids=()):self.pids=tuple(set((psutil.Process().pid,*pids)));self.peak=0;self.stop=threading.Event()
    def sample(self):
        processes={}
        for pid in self.pids:
            try:
                p=psutil.Process(pid);processes[pid]=p
                for child in p.children(recursive=True):processes[child.pid]=child
            except (psutil.NoSuchProcess,psutil.AccessDenied):pass
        total=0
        for process in processes.values():
            try:total+=process.memory_info().rss
            except (psutil.NoSuchProcess,psutil.AccessDenied):pass
        self.peak=max(self.peak,total)
    def start(self):
        self.sample()
        def loop():
            while not self.stop.wait(.02):self.sample()
        self.thread=threading.Thread(target=loop,daemon=True);self.thread.start();return self
    def finish(self):self.stop.set();self.thread.join();self.sample();return self.peak


def server_pid():
    # Static command, no source/evidence interpolated into a shell.
    out=subprocess.check_output(['powershell','-NoProfile','-NonInteractive','-Command',
        'Get-NetTCPConnection -State Listen -LocalPort 11434 | Select-Object -ExpandProperty OwningProcess -Unique'],text=True)
    pids=[int(x) for x in out.split()]
    if len(pids)!=1:raise ValueError('unambiguous_loopback_server_pid_required')
    return pids


def verify_sources(lock):
    for n,h in lock['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('locked_source_drift_'+n)
    for n,h in lock['frozen_dependency_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('frozen_dependency_drift_'+n)


def lock_run(dataset,output):
    manifest=json.loads((dataset/'manifest.json').read_bytes())
    if manifest['scope']!='PHASE3_AUTHORIZED_A_METHOD_SELECTION_DEVELOPMENT_NOT_GOLD':raise ValueError('A_development_only')
    for n,h in manifest['files_sha256'].items():
        if sha(dataset/n)!=h:raise ValueError('fresh_dataset_drift')
    models=json.loads(MODEL_RECEIPT.read_bytes())
    for alias,spec in models.items():
        for n,info in spec['files'].items():
            if sha(Path(spec['path'])/n)!=info['sha256']:raise ValueError('candidate_weight_or_tokenizer_drift')
    release=json.loads((ROOT/'configs/engineering-release-2026-12-02.json').read_bytes())
    dependencies=dict(release['file_sha256'])
    dependencies.update(json.loads((ROOT/'experiments/nca_v1_20261202_01/lock.json').read_bytes())['source_sha256'])
    for n in ('src/egis_soc/pds01/accepted_development.py','src/egis_soc/pds01/development_runtime.py',
              'src/egis_soc/pds01/evidence_nli_compact_v1.py','src/egis_soc/pds01/hybrid_compact_v1.py'):
        dependencies[n]=sha(ROOT/n)
    model_pins=json.loads((ROOT/'experiments/w4_matched_synthetic_v1/manifest.json').read_bytes())['model_cache_file_sha256']
    baseline=(Path.home() / 'AppData/Local/EGIS-SOC/model-cache/hub/models--cross-encoder--nli-distilroberta-base/snapshots/b14d131f9d32668a5e6a982729b57ff6ed5dfcbd')
    if any(sha(baseline/n)!=h for n,h in model_pins.items()):raise ValueError('baseline_model_tokenizer_drift')
    private_new(PRIVATE_ROOT,output)
    lock={'scope':manifest['scope'],'dataset':str(dataset),'dataset_manifest_sha256':sha(dataset/'manifest.json'),
      'model_receipt_sha256':sha(MODEL_RECEIPT),'model_specs':models,'baseline_path':str(baseline),
      'baseline_model_tokenizer_sha256':model_pins,'qwen_digest':QWEN_DIGEST,
      'source_sha256':{n:sha(ROOT/n) for n in SOURCES},'frozen_dependency_sha256':dependencies,
      'config':{'representations':['original','compact'],'threads':8,'hf_dtype':'float32','attention':'eager',
       'modernbert_reference_compile':False,'context_caps':{'current':512,'deberta':512,'modernbert':2048,'modernbert_control':512,'qwen':16384},
       'qwen_seed':31,'qwen_temperature':0,'qwen_output_cap':384,'qwen_cpu_only':True,
       'nli_truncation':'only_first_full_hypothesis_reserved','automatic_acceptance':False,
       'metrics':'FIXED_SCI_MACRO_F1_PER_CLASS_FALSE_SUPPORT_OVER_NON_SUPPORTED_FALSE_CONTRADICTION_OVER_NON_CONTRADICTED',
       'selection':'PARETO_SAFETY_RETENTION_SUPPORTED_RECALL_CONTRADICTION_ERRORS_ABSTENTION_RESOURCES_NOT_MACRO_F1_ONLY',
       'confidence':'UNCALIBRATED_NO_NEW_THRESHOLD_TUNING','primary_table':'GUARDED_VERDICTS_FULL_DENOMINATOR',
       'secondary_table':'RAW_ARGMAX_DIAGNOSTICS_WITH_TRUNCATION_FLAGS_NOT_SAFE_VERDICTS',
       'independent_validation':False,'missing_output':'ABORT_COMPLETED_TABLE_KEEP_PARTIAL_ARCHIVE'}}
    verify_sources(lock);write(output/'lock.json',lock)
    for n in SOURCES:(output/(Path(n).stem+'-source.py')).write_bytes((ROOT/n).read_bytes())
    print('LOCKED',sha(output/'lock.json'),'before model scoring',flush=True)


def read_lock(folder):
    lock=json.loads((folder/'lock.json').read_bytes());verify_sources(lock)
    dataset=Path(lock['dataset'])
    if sha(dataset/'manifest.json')!=lock['dataset_manifest_sha256']:raise ValueError('dataset_manifest_drift')
    m=json.loads((dataset/'manifest.json').read_bytes())
    if any(sha(dataset/n)!=h for n,h in m['files_sha256'].items()):raise ValueError('dataset_content_drift')
    if sha(MODEL_RECEIPT)!=lock['model_receipt_sha256']:raise ValueError('model_manifest_drift')
    return lock,dataset


def worker(folder,model_name):
    import torch
    torch.set_num_threads(8)
    lock,dataset=read_lock(folder);out=folder/model_name;out.mkdir(exist_ok=False)
    specs=lock['model_specs'];pids=server_pid() if model_name=='qwen' else []
    total_memory=Memory(pids).start();loaded={};backend=None
    cold_start=time.perf_counter_ns()
    if model_name=='current':
        spec=ModelSpec('cross-encoder/nli-distilroberta-base','b14d131f9d32668a5e6a982729b57ff6ed5dfcbd',lock['baseline_path'],512)
        for n,h in lock['baseline_model_tokenizer_sha256'].items():
            if sha(Path(spec.path)/n)!=h:raise ValueError('baseline_cache_drift')
        backend=HFVerifier(spec)
    elif model_name in {'deberta','modernbert'}:
        info=specs[model_name]
        for n,item in info['files'].items():
            if sha(Path(info['path'])/n)!=item['sha256']:raise ValueError('candidate_files_drift')
        backend=HFVerifier(ModelSpec(info['model_id'],info['revision'],info['path'],info['context_cap']))
    elif model_name=='qwen':backend=OllamaVerifier(ModelSpec('qwen3.5:4b-q4_K_M',lock['qwen_digest'],'local_ollama',16384,'ollama'))
    elif model_name!='rules':raise ValueError('unknown_model')
    cold_load_ns=time.perf_counter_ns()-cold_start;rules=NCARules();rows=[]
    try:
        for input_row in json.loads((dataset/'inputs.json').read_bytes()):
            request=make_request(PRIVATE_ROOT,dict(input_row,parent_record_ids=input_row['evidence_ids']),loaded)
            # Validate detached source values against the accepted source AGAIN,
            # not merely an asserted source profile or model-written metadata.
            if plain(request.data.events)!=input_row['events']:raise ValueError('source_event_value_or_provenance_drift')
            arms={}
            if model_name=='rules':
                started=time.perf_counter_ns();rule=rules.evaluate(request)
                arms['Rule_only']={'verdict':rule.prediction,'raw_verdict':rule.prediction,'confidence':None,
                    'abstained':rule.prediction=='insufficient','analyst_review_required':rule.review_required,
                    'reason':rule.decision_reason,'model_id':'NCARules_frozen','revision':'frozen_source_hashes_in_lock',
                    'latency_ns':time.perf_counter_ns()-started,'token_diagnostics':{},'confidence_calibrated':False}
            else:
                for mode in lock['config']['representations']:
                    rep=representation(request,mode)
                    if hash_text(rep.premise)!=input_row['representation_sha256'][mode]:raise ValueError('representation_drift')
                    caps=(512,2048) if model_name=='modernbert' else (backend.spec.context_cap,)
                    for cap in caps:
                        arm=f'{model_name}_{cap}_{mode}'
                        memory=Memory(pids).start()
                        result=backend.predict(request,rep,cap=cap)
                        record=result.record;record['sampled_rss_peak_bytes']=memory.finish()
                        arms[arm]=record
            row={'pair_id':input_row['pair_id'],'stratum':input_row['stratum'],'kind':input_row['kind'],'arms':arms}
            write(out/f'pair-{len(rows)+1:03d}.json',row);rows.append(row)
            if len(rows)%12==0:print(model_name,'completed',len(rows),'label-free cases',flush=True)
    finally:
        if isinstance(backend,OllamaVerifier):backend.unload()
        peak=total_memory.finish()
    verify_sources(lock)
    write(out/'worker.json',{'model':model_name,'n':len(rows),'cold_load_ns':cold_load_ns,
        'sampled_worker_and_scoped_service_rss_peak_bytes':peak,
        'worker_peak_wset_bytes':getattr(psutil.Process().memory_info(),'peak_wset',None),
        'memory_scope':'20ms_SAMPLE_RSS_SUM_WORKER_PLUS_SCOPED_OLLAMA_SERVER_DESCENDANTS_NOT_SYSTEM_PSS',
        'lock_sha256':sha(folder/'lock.json'),'model_parameter_count':sum(p.numel() for p in backend.model.parameters()) if isinstance(backend,HFVerifier) else None})
    write(out/'manifest.json',{'files_sha256':{p.name:sha(p) for p in out.iterdir()}})
    print(model_name,'SEALED',len(rows),'predictions; no references opened',flush=True)


def score(folder,public):
    lock,dataset=read_lock(folder);by_model={};profiles={}
    for name in MODELS:
        out=folder/name;manifest=json.loads((out/'manifest.json').read_bytes())
        if any(sha(out/n)!=h for n,h in manifest['files_sha256'].items()):raise ValueError('worker_archive_drift')
        by_model[name]=[json.loads(p.read_bytes()) for p in sorted(out.glob('pair-*.json'))]
        profiles[name]=json.loads((out/'worker.json').read_bytes())
    ids=[r['pair_id'] for r in by_model['current']]
    if any([r['pair_id'] for r in rows]!=ids for rows in by_model.values()):raise ValueError('unmatched_model_populations')
    write(folder/'prediction-seal.json',{'worker_manifests_sha256':{n:sha(folder/n/'manifest.json') for n in MODELS},
                                      'lock_sha256':sha(folder/'lock.json'),'n':len(ids)})
    # References are only opened after ALL candidate predictions are sealed.
    refs={c['pair_id']:c for c in json.loads((dataset/'cases.json').read_bytes())}
    if set(refs)!=set(ids):raise ValueError('reference_denominator_mismatch')
    rows=[];details={}
    for index,pid in enumerate(ids):
        arms={};detail={}
        for name in MODELS:
            for arm,value in by_model[name][index]['arms'].items():
                detail[arm]=value
                arms[arm]={'prediction':value['verdict'],'review_required':value['analyst_review_required'],
                    'latency_ns':value['latency_ns'],'rule_applicable':value['reason']!='RULE_NOT_APPLICABLE' if name=='rules' else False,
                    'abstained':value['abstained']}
        rows.append({'pair_id':pid,'label':refs[pid]['reference'],'stratum':refs[pid]['stratum'],'arms':arms})
        details[pid]=detail
    names=tuple(rows[0]['arms']);results={}
    for subset in ('all','short','long','all_hf_inputs_fit'):
        selected=[r for r in rows if subset=='all' or r['stratum']==subset or (subset=='all_hf_inputs_fit'
            and all(not v['token_diagnostics'].get('truncated',False) for a,v in details[r['pair_id']].items() if a.startswith(('current_','deberta_','modernbert_'))))]
        if not selected:results[subset]={'n':0,'metrics':None};continue
        scored=metrics(selected,names)
        for arm,s in scored.items():
            ds=[details[r['pair_id']][arm] for r in selected];n=len(selected)
            s.update(false_contradiction_n=sum(r['label']!='contradicted' and r['arms'][arm]['prediction']=='contradicted' for r in selected),
                false_contradiction_denominator=sum(r['label']!='contradicted' for r in selected),
                abstention_n=sum(v['abstained'] for v in ds),truncated_n=sum(v['token_diagnostics'].get('truncated',False) for v in ds),
                model_called_n=sum(v['token_diagnostics'].get('model_called',False) for v in ds),
                supported_recall=s['by_class']['supported']['recall'],contradiction_recall=s['by_class']['contradicted']['recall'],
                token_lengths=[v['token_diagnostics'].get('tokens_before') for v in ds],
                retained_premise_fractions=[v['token_diagnostics'].get('retained_premise_fraction') for v in ds],
                automatic_coverage=sum(not v['analyst_review_required'] for v in ds)/n,
                selective_risk=None,confidence_calibrated=False)
        raw=[]
        for row in selected:
            raw.append(dict(row,arms={a:dict(v,prediction=details[row['pair_id']][a]['raw_verdict'] or 'insufficient') for a,v in row['arms'].items()}))
        results[subset]={'n':len(selected),'class_counts':dict(Counter(r['label'] for r in selected)),
                         'metrics':scored,'raw_diagnostic_metrics_not_safe_verdicts':metrics(raw,names)}
    output={'scope':'PHASE3_AI_AUTHORED_METHOD_SELECTION_DIAGNOSTICS_NOT_GOLD',
        'n':len(rows),'independent_validation':False,'confidence_calibration':'NOT_PERFORMED_NO_INDEPENDENT_REVIEWED_CALIBRATION_SET',
        'lock_sha256':sha(folder/'lock.json'),'prediction_seal_sha256':sha(folder/'prediction-seal.json'),
        'stratified_results':results,'profiles':profiles,
        'source_coverage':'Original omits top-level time/IDs; compact adds five contextual fields,so representation is NOT pure length compression',
        'llm_prompt_confound':'Qwen has explicit source-only verdict instructions and provenance aliases; not architecture-only causality',
        'B_used':False,'official_RQ3':False}
    write(folder/'results.json',output)
    write(folder/'manifest.json',{'files_sha256':{p.name:sha(p) for p in folder.iterdir() if p.is_file()},
                                 'worker_manifests_sha256':{n:sha(folder/n/'manifest.json') for n in MODELS}})
    output['archive_manifest_sha256']=sha(folder/'manifest.json');write(public,output)
    print(json.dumps({'n':len(rows),'all':{a:{k:s[k] for k in ('macro_f1','supported_recall','false_support_numerator','false_contradiction_n','abstention_n','truncated_n')} for a,s in results['all']['metrics'].items()}}))


def hash_text(text):
    import hashlib
    return hashlib.sha256(text.encode()).hexdigest()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=('lock','worker','score'))
    p.add_argument('--dataset',type=Path);p.add_argument('--output',type=Path);p.add_argument('--run',type=Path)
    p.add_argument('--model',choices=MODELS);p.add_argument('--public',type=Path);a=p.parse_args()
    if a.phase=='lock':lock_run(a.dataset,a.output)
    elif a.phase=='worker':worker(a.run,a.model)
    else:score(a.run,a.public)
