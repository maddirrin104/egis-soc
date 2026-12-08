"""Final Phase3 integrity/test receipt; no approval,annotation or model scoring."""
from datetime import datetime,timezone
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from nca_benchmark_v1 import write,verify_lock
from v4_research import sha

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
LOG=ROOT/'scratch/phase3-20261203'


def decoded(path):
    data=Path(path).read_bytes()
    return data.decode('utf-16' if data.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8')


def native(name,expected=0):
    path=LOG/(name+'.exit.txt')
    if int(decoded(path).strip())!=expected:raise ValueError('native_exit_mismatch_'+name)
    result={'native_exit':expected,'exit_file_sha256':sha(path)}
    if (LOG/(name+'.log')).exists():result['log_sha256']=sha(LOG/(name+'.log'))
    return result


def manifest(folder):
    m=json.loads((folder/'manifest.json').read_bytes())
    if any(sha(folder/n)!=h for n,h in m['files_sha256'].items()):raise ValueError('archive_content_drift_'+folder.name)
    return {'manifest_sha256':sha(folder/'manifest.json'),'files':len(m['files_sha256'])}


def run(output,v5_status):
    if output.exists():raise ValueError('create_only_receipt')
    folder=PRIVATE/'phase3-run-20261203-01';dataset=PRIVATE/'phase3-fresh-20261203-01'
    lock=json.loads((folder/'lock.json').read_bytes())
    from phase3_benchmark import verify_sources
    verify_sources(lock)
    if sha(dataset/'manifest.json')!=lock['dataset_manifest_sha256']:raise ValueError('dataset_lock_drift')
    archives={'dataset':manifest(dataset),'run':manifest(folder)}
    for model in ('current','deberta','modernbert','qwen','rules'):archives[model]=manifest(folder/model)
    v5=PRIVATE/'v5-seh-run-20261203-01'
    if v5.exists():
        archives['v5_replay']=manifest(v5)
        v5_lock=json.loads((v5/'lock.json').read_bytes())
        if any(sha(ROOT/n)!=h for n,h in v5_lock['source_sha256'].items()):raise ValueError('V5_locked_source_drift')
    model_receipt=json.loads((ROOT/'experiments/phase3_model_acquisition_20261203.json').read_bytes())
    if sha(ROOT/'experiments/phase3_model_acquisition_20261203.json')!=lock['model_receipt_sha256']:raise ValueError('model_receipt_drift')
    for model in model_receipt.values():
        for n,info in model['files'].items():
            if sha(Path(model['path'])/n)!=info['sha256']:raise ValueError('new_model_file_drift')
    for n,h in lock['baseline_model_tokenizer_sha256'].items():
        if sha(Path(lock['baseline_path'])/n)!=h:raise ValueError('baseline_cache_drift')
    old=json.loads((ROOT/'experiments/v4_phase2_validation_20261203.json').read_bytes())
    preserved={n:h for n,h in old['source_report_context_output_sha256'].items() if not n.startswith('docs/context/')}
    if any(sha(ROOT/n)!=h for n,h in preserved.items()):raise ValueError('phase2_frozen_deliverable_drift')
    verify_lock(json.loads((ROOT/'experiments/nca_v1_20261202_01/lock.json').read_bytes()))
    release=json.loads((ROOT/'configs/engineering-release-2026-12-02.json').read_bytes())
    release_n=len(release['file_sha256'])
    logs={n:native(n) for n in ('model-acquisition','preflight','prepare','lock','focused','llm-contract',
                                'current','deberta','modernbert','qwen','rules','score','archived-replay','regression','release')}
    if v5.exists():
        logs['v5-focused-final']=native('v5-focused-final')
        logs['v5-replay']=native('v5-replay')
    tests=re.search(r'Ran (\d+) tests in ([\d.]+)s',decoded(LOG/'regression.log'))
    if not tests or not re.search(r'\bOK\s*$',decoded(LOG/'regression.log')):raise ValueError('regression_not_passed')
    result=json.loads((ROOT/'experiments/phase3_model_results_20261203.json').read_bytes())
    if sha(folder/'manifest.json')!=result['archive_manifest_sha256']:raise ValueError('public_export_drift')
    packet=PRIVATE/'v4-owner-source-review-20261203-02.json'
    if sha(packet)!='70cfef316d23098a5abe778855ad8f55485277aacad3baa52e4cde5383c99196':raise ValueError('blind10_original_drift')
    from v4_phase2_review import validate
    review=validate(json.loads(packet.read_bytes()),json.loads((PRIVATE/'phase3-blind10-completed-01.json').read_bytes()))
    acquisition_script_sha=sha(ROOT/'scripts/v4_ait_reserved_acquisition.ps1')
    if acquisition_script_sha!='98cdfd1cbf4238c9a820d2ee5f585b4ac866b2443277f93b19b95a900a79945f':raise ValueError('AIT_script_drift')
    checks={}
    for name,command in (
        ('context',[str(ROOT/'.venv/Scripts/python.exe'),'-B','scripts/context_status.py','--check']),
        ('diff',['git','diff','--check'])):
        proc=subprocess.run(command,cwd=ROOT,capture_output=True)
        if proc.returncode:raise ValueError('final_check_'+name)
        checks[name]={'exit':0,'output_sha256':hashlib.sha256(proc.stdout+proc.stderr).hexdigest()}
    files=set()
    for pattern in ('src/egis_soc/pds01/semantic_verifier_v1.py','scripts/phase3_*.py',
        'tests/test_semantic_verifier_v1.py','docs/phase3-*.md',
        'docs/model-cards/phase3-*.md','docs/proposals/d049-*.md','experiments/phase3_*.json'):
        files.update(p for p in ROOT.glob(pattern) if p.is_file() and p!=output.resolve())
    for n in ('INDEX.md','CURRENT_STATE.md','TASK_BOARD.md','HANDOFF.md','DECISION_LOG.md'):files.add(ROOT/'docs/context'/n)
    if (ROOT/'src/egis_soc/pds01/semantic_hybrid_v5.py').exists():
        for pattern in ('src/egis_soc/pds01/semantic_hybrid_v5.py','tests/test_semantic_hybrid_v5.py','scripts/v5_seh_*.py','experiments/v5_seh_*.json','docs/v5-seh-*.md'):
            files.update(p for p in ROOT.glob(pattern) if p.is_file())
    primary=result['stratified_results']['all']['metrics']
    receipt={'scope':'PHASE3_DEVELOPMENT_MODEL_DIAGNOSTICS_NOT_GOLD_OR_OOD_APPROVAL',
        'observed_utc':datetime.now(timezone.utc).isoformat(),'archives':archives,'logs':logs,'checks':checks,
        'source_report_output_context_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)},
        'full_tests':int(tests[1]),'full_test_seconds':float(tests[2]),'release_pins':release_n,
        'phase2_noncontext_deliverables_preserved':len(preserved),'NCA_source_lock_preserved':True,
        'candidate_backend_post_score_changes':False,'n':result['n'],
        'actual_calls_by_arm':{a:s['model_called_n'] for a,s in primary.items()},
        'independent_gold':False,'independent_validation':False,'calibration_performed':False,
        'blind10':review,'V5_status':v5_status,'official_RQ3_run':False,
        'ait':{'approval':'NOT_SUPPLIED_AT_PHASE3_REVIEW','acquisition_script_sha256':acquisition_script_sha,
               'payload_acquired_by_session':False,'source_admitted':False,'independence_qualified':False,
               'custody_receipt':None,'metadata':'REUSED_SAME_DAY_VERIFIED_OFFICIAL_RECORD_NO_REPEAT_SCREENING'},
        'git':{'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
               'branch':subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip(),
               'status_sha256':hashlib.sha256(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT)).hexdigest(),
               'stage_commit_reset_stash_checkout_merge_publish':False}}
    write(output,receipt)
    print(json.dumps({'full_tests':receipt['full_tests'],'model_cases':result['n'],'actual_model_calls':sum(receipt['actual_calls_by_arm'].values()),
                     'release_pins':release_n,'receipt_sha256':sha(output)}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--v5-status',required=True);a=p.parse_args();run(a.output,a.v5_status)
