"""Label-free sealed five-arm inference on preselected weak TRAIN diagnostics.

Not human validation, test, acceptance, calibration or independent lineage.
No tuning/checkpoint selection is performed from these outputs.
"""
from collections import Counter
from dataclasses import replace
import argparse
import gc
import json
from pathlib import Path
import time

from egis_soc.dataset_v2 import sha,json_bytes
from egis_soc.operational_runtime import make_request,load_source
from egis_soc.operational_quality import classification
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec,HFVerifier,representation
from egis_soc.pds01.semantic_hybrid_v5 import SemanticHybrid,BoundSemantic
from egis_soc.adapted_hybrid_v2 import load_candidate
from operational_readiness import private_folder,write_new,file_pins
from operational_component_validation import verify_files

ROOT=Path(__file__).resolve().parents[1]


def prepare(dataset,pilot,output):
    dataset=Path(dataset);pilot=Path(pilot);verify_files(dataset)
    out=private_folder(output)
    schedule=json.loads((pilot/'pilot-schedule.json').read_bytes())
    rows=[json.loads(x) for x in (dataset/'pairs.jsonl').read_bytes().splitlines()]
    seen_ids=set(schedule['pair_ids'])
    seen_evidence={e for r in rows if r['pair_id'] in seen_ids for e in r['evidence_ids']}
    chosen=[]
    for label in ('supported','contradicted','insufficient'):
        pool=[r for r in rows if r['annotation_source']=='RULE_DERIVED' and r['label']==label
            and not seen_evidence.intersection(r['evidence_ids'])]
        pool.sort(key=lambda r:sha(('DIAG31:'+r['pair_id']).encode()))
        multi=[r for r in pool if len(r['evidence_ids'])==2][:4]
        single=[r for r in pool if len(r['evidence_ids'])==1]
        chosen.extend(multi+single[:20-len(multi)])
    if Counter(r['label'] for r in chosen)!=Counter({'supported':20,'contradicted':20,'insufficient':20}):
        raise ValueError('predeclared_60case_weak_training_diagnostic_not_available')
    write_new(out/'inputs.json',[{k:v for k,v in r.items() if k not in {'label','label_proof'}} for r in chosen])
    write_new(out/'weak-training-references.json',[{'pair_id':r['pair_id'],'label':r['label'],'annotation_source':r['annotation_source']} for r in chosen])
    write_new(out/'plan.json',{'scope':'SAME_LINEAGE_WEAK_TRAINING_DIAGNOSTIC_NOT_HUMAN_VALIDATION',
        'n':60,'selection_seed':31,'training_optimizer_pair_ids_excluded':True,
        'max_multi_evidence_per_class':4,'class_counts':dict(Counter(r['label'] for r in chosen)),
        'cardinality_counts':dict(Counter(len(r['evidence_ids']) for r in chosen)),
        'training_optimizer_evidence_ids_excluded':True,'same_PDS01_ALL_lineage':True,
        'model_selection_or_threshold_tuning':False,'new_human_reference_count':0,
        'inputs_sha256':sha((out/'inputs.json').read_bytes()),
        'weak_references_sha256':sha((out/'weak-training-references.json').read_bytes()),
        'dataset_manifest_sha256':sha((dataset/'manifest.json').read_bytes()),
        'pilot_schedule_sha256':sha((pilot/'pilot-schedule.json').read_bytes()),
        'source_sha256':sha(Path(__file__).read_bytes())})


def infer(folder,pilot):
    import torch,psutil
    torch.set_num_threads(8)
    folder=Path(folder);plan=json.loads((folder/'plan.json').read_bytes())
    if sha((folder/'inputs.json').read_bytes())!=plan['inputs_sha256']:raise ValueError('diagnostic_population_changed')
    inputs=json.loads((folder/'inputs.json').read_bytes());requests=[];data_cache={}
    for row in inputs:
        group=row['scenario_family']
        if group not in data_cache:data_cache[group]=load_source(group)
        data=data_cache[group]
        events=tuple(data.resolve(e,incident_id=row['incident_id'],tenant_id=row['tenant_id']) for e in row['evidence_ids'])
        request=make_request(replace(data,events=events),row['pair_id'],row['claim'],tuple(row['evidence_ids']))
        rep=representation(request,'compact')
        if rep.premise!=row['premise']:raise ValueError('source_representation_drift')
        requests.append((request,rep))
    lock=json.loads((ROOT/'experiments/phase4_v5_candidate_lock_20261203.json').read_bytes())
    from phase4_candidate_lock import verify
    verify(lock)
    model=lock['models']['modernbert'];spec=ModelSpec(model['model_id'],model['revision'],model['path'],2048)
    t=time.perf_counter();backend=HFVerifier(spec);hybrid=SemanticHybrid(spec);load_seconds=time.perf_counter()-t
    outputs=[{'pair_id':r['pair_id'],'arms':{}} for r in inputs]
    for i,(request,rep) in enumerate(requests):
        t=time.perf_counter();rule=hybrid.rules.evaluate(request);rule_seconds=time.perf_counter()-t
        outputs[i]['token_input_sha256']=sha(json_bytes(backend.tokenizer(rep.premise,request.pair.claim,truncation=False)['input_ids']))
        semantic=backend.predict(request,rep);decision=hybrid.evaluate(request,BoundSemantic(request,rep,semantic))
        outputs[i]['arms'].update({'rule-only':{'prediction':rule.prediction,'review_required':rule.review_required,'seconds':rule_seconds,
                'rule_applicable':rule.decision_reason!='RULE_NOT_APPLICABLE','decision_reason':rule.decision_reason},
            'original-modernbert':{'prediction':semantic.verdict,'review_required':True,'semantic':semantic.record},
            'frozen-v5':{'prediction':decision.semantic_prediction,'review_required':True,'decision':decision.record}})
    del backend,hybrid;gc.collect()
    t=time.perf_counter();adapted_spec,backend,hybrid=load_candidate(pilot);adapted_load_seconds=time.perf_counter()-t
    for i,(request,rep) in enumerate(requests):
        if sha(json_bytes(backend.tokenizer(rep.premise,request.pair.claim,truncation=False)['input_ids']))!=outputs[i]['token_input_sha256']:
            raise ValueError('original_adapted_tokenizer_input_not_identical')
        semantic=backend.predict(request,rep);decision=hybrid.evaluate(request,BoundSemantic(request,rep,semantic))
        outputs[i]['arms'].update({'adapted-modernbert':{'prediction':semantic.verdict,'review_required':True,'semantic':semantic.record},
            'adapted-hybrid':{'prediction':decision.semantic_prediction,'review_required':True,'decision':decision.record}})
    write_new(folder/'predictions.json',outputs)
    write_new(folder/'prediction-seal.json',{'predictions_sha256':sha((folder/'predictions.json').read_bytes()),
        'inputs_sha256':plan['inputs_sha256'],'n':len(outputs),'reference_labels_in_predictions':False,
        'semantic_call_count':2*len(outputs),'shared_B_C_and_D_E_inference':True,
        'original_model_load_seconds':load_seconds,'adapted_model_load_seconds':adapted_load_seconds,
        'adapted_model_weights_sha256':adapted_spec.revision,
        'process_peak_wset_bytes':getattr(psutil.Process().memory_info(),'peak_wset',None),
        'memory_boundary':'ONE_WORKER_SEQUENTIAL_MODELS_NOT_ISOLATED_PER_ARM',
        'automatic_admission':False,'source_sha256':sha(Path(__file__).read_bytes())})


def score(folder,output):
    folder=Path(folder);seal=json.loads((folder/'prediction-seal.json').read_bytes());plan=json.loads((folder/'plan.json').read_bytes())
    if sha((folder/'predictions.json').read_bytes())!=seal['predictions_sha256']:raise ValueError('sealed_prediction_drift')
    if sha((folder/'weak-training-references.json').read_bytes())!=plan['weak_references_sha256']:raise ValueError('reference_drift')
    predictions=json.loads((folder/'predictions.json').read_bytes());refs=json.loads((folder/'weak-training-references.json').read_bytes())
    assert [r['pair_id'] for r in predictions]==[r['pair_id'] for r in refs]
    arms={}
    for name in predictions[0]['arms']:
        p=[r['arms'][name]['prediction'] for r in predictions]
        metrics=classification([r['label'] for r in refs],p)
        correct=sum(a==b for a,b in zip(p,[r['label'] for r in refs]))
        metrics.update(accuracy={'numerator':correct,'denominator':len(refs),'value':correct/len(refs)},
            review_routing={'numerator':sum(r['arms'][name]['review_required'] for r in predictions),'denominator':len(refs)},
            reference_provenance='RULE_DERIVED_TRAINING_DIAGNOSTIC_NOT_GOLD')
        timings=[r['arms'][name]['semantic']['latency_ns']/1e9 if 'semantic' in r['arms'][name] else r['arms'][name].get('seconds') for r in predictions]
        timings=[t for t in timings if t is not None]
        metrics['latency_seconds_shared_semantic_not_isolated_hybrid']={'n':len(timings),'sum':sum(timings)}
        if name=='rule-only':metrics['rule_applicability']={'numerator':sum(r['arms'][name]['rule_applicable'] for r in predictions),'denominator':len(refs)}
        arms[name]=metrics
    write_new(output,{'scope':plan['scope'],'arms':arms,'human_reference_count':0,
        'independent_validation':False,'deployment_acceptance':False,'model_selection':False,
        'calibration':None,'prediction_seal_sha256':sha((folder/'prediction-seal.json').read_bytes()),
        'source_binding_stratum':'NO_OPAQUE_ID_CLAIMS_POINTER_FREE_ONLY','automatic_admission':False})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['prepare','infer','score'])
    p.add_argument('--dataset',type=Path);p.add_argument('--pilot',type=Path);p.add_argument('--folder',type=Path);p.add_argument('--output',type=Path)
    a=p.parse_args()
    if a.mode=='prepare':prepare(a.dataset,a.pilot,a.output)
    elif a.mode=='infer':infer(a.folder,a.pilot)
    else:score(a.folder,a.output)
