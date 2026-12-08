"""Matched new weak-development diagnostics, never the exposed60 tuning objective."""
from collections import Counter
from dataclasses import replace
import gc,json,time
from pathlib import Path

from egis_soc.dataset_v2 import sha,json_bytes
from egis_soc.operational_runtime import load_source,make_request
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec,HFVerifier,representation
from egis_soc.pds01.semantic_hybrid_v5 import SemanticHybrid,BoundSemantic
from egis_soc.temporal_grounding_v3 import witness,TemporalGroundedHybrid
from egis_soc.adapted_hybrid_v2 import load_candidate
from egis_soc.operational_quality import classification
from operational_readiness import private_folder,write_new,file_pins
from operational_component_validation import verify_files

ROOT=Path(__file__).resolve().parents[1]


def infer(cases_folder,pilot_folder,full_folder,output):
    import torch,psutil
    torch.set_num_threads(8);cases_folder=Path(cases_folder);verify_files(cases_folder)
    inputs=json.loads((cases_folder/'label-free-inputs.json').read_bytes());out=private_folder(output)
    plan={'scope':'NEW_RULE_DERIVED_TRAIN_DEVELOPMENT_NOT_HUMAN_VALIDATION','n':len(inputs),
        'case_manifest_sha256':sha((cases_folder/'manifest.json').read_bytes()),
        'source_binding_report_separate_not_equal_information':True,'human_references':0,
        'no_checkpoint_or_hyperparameter_selection':True,'old_exposed60_not_scored':True,
        'models':['original','existing_pilot','full_fixed540'],
        'source_sha256':{n:sha((ROOT/n).read_bytes()) for n in ['scripts/dataset_v2_full_evaluate.py','src/egis_soc/temporal_grounding_v3.py','src/egis_soc/adapted_hybrid_v2.py']}}
    write_new(out/'inference-plan.json',plan)
    cache={};requests=[]
    for row in inputs:
        group=row['source_group']
        if group not in cache:cache[group]=load_source(group)
        data=cache[group];events=tuple(data.resolve(e,incident_id=row['incident_id'],tenant_id=row['tenant_id']) for e in row['evidence_ids'])
        req=make_request(replace(data,events=events),row['pair_id'],row['claim'],tuple(row['evidence_ids']))
        rep=representation(req,'compact')
        if rep.premise!=row['premise']:raise ValueError('exact_source_premise_drift')
        requests.append((req,rep))
    result=[{'pair_id':r['pair_id'],'arms':{}} for r in inputs]
    lock=json.loads((ROOT/'experiments/phase4_v5_candidate_lock_20261203.json').read_bytes())
    from phase4_candidate_lock import verify
    verify(lock)
    m=lock['models']['modernbert'];spec=ModelSpec(m['model_id'],m['revision'],m['path'],2048)
    load_times={};t=time.perf_counter();backend=HFVerifier(spec);core=SemanticHybrid(spec);grounded=TemporalGroundedHybrid(spec);load_times['original']=time.perf_counter()-t
    for i,(req,rep) in enumerate(requests):
        rule=core.rules.evaluate(req);proof=witness(req)
        semantic=backend.predict(req,rep);bound=BoundSemantic(req,rep,semantic)
        old=core.evaluate(req,bound);new=grounded.evaluate(req,bound)
        ids=backend.tokenizer(rep.premise,req.pair.claim,truncation=False)['input_ids']
        result[i]['token_ids_sha256']=sha(json_bytes(ids))
        result[i]['arms'].update({
            'rule-original':{'prediction':rule.prediction,'review_required':rule.review_required,'rule_applicable':rule.decision_reason!='RULE_NOT_APPLICABLE','reason':rule.decision_reason},
            'rule-temporal-v3':{'prediction':proof.prediction if proof.applicable else rule.prediction,'review_required':True,
                'rule_applicable':proof.applicable or rule.decision_reason!='RULE_NOT_APPLICABLE','reason':proof.reason},
            'original-modernbert':{'prediction':semantic.verdict,'review_required':True,'semantic':semantic.record},
            'frozen-v5':{'prediction':old.semantic_prediction,'review_required':True,'decision':old.record},
            'original-plus-temporal-v3':{'prediction':new.semantic_prediction,'review_required':True,'decision':new.record}})
    del backend,core,grounded;gc.collect()
    for model_name,folder in [('pilot-modernbert',pilot_folder),('full-modernbert',full_folder)]:
        t=time.perf_counter();spec,backend,core=load_candidate(folder);grounded=TemporalGroundedHybrid(spec);load_times[model_name]=time.perf_counter()-t
        for i,(req,rep) in enumerate(requests):
            ids=backend.tokenizer(rep.premise,req.pair.claim,truncation=False)['input_ids']
            if sha(json_bytes(ids))!=result[i]['token_ids_sha256']:raise ValueError('tokenizer_inputs_not_identical')
            semantic=backend.predict(req,rep);bound=BoundSemantic(req,rep,semantic)
            result[i]['arms'][model_name]={'prediction':semantic.verdict,'review_required':True,'semantic':semantic.record}
            if model_name=='full-modernbert':
                old=core.evaluate(req,bound);new=grounded.evaluate(req,bound)
                result[i]['arms'].update({'full-hybrid-unchanged':{'prediction':old.semantic_prediction,'review_required':True,'decision':old.record},
                    'full-hybrid-temporal-v3':{'prediction':new.semantic_prediction,'review_required':True,'decision':new.record}})
        del backend,core,grounded;gc.collect()
    write_new(out/'predictions.json',result)
    info=psutil.Process().memory_info()
    write_new(out/'prediction-seal.json',{'predictions_sha256':sha((out/'predictions.json').read_bytes()),
        'case_manifest_sha256':plan['case_manifest_sha256'],'n':len(result),'reference_labels_in_predictions':False,
        'actual_semantic_calls':sum(r['arms'][a]['semantic']['token_diagnostics']['model_called'] for r in result for a in ['original-modernbert','pilot-modernbert','full-modernbert']),
        'model_load_seconds':load_times,'peak_wset_bytes':getattr(info,'peak_wset',None),
        'memory_boundary':'SEQUENTIAL_MODELS_ONE_WORKER_NOT_ISOLATED_ARMS_OR_DEPLOYED_APP',
        'automatic_admission':False,'no_source_model_overwrite':True})


def score(cases_folder,folder,output):
    cases_folder=Path(cases_folder);folder=Path(folder);verify_files(cases_folder)
    refs=json.loads((cases_folder/'cases-with-weak-references.json').read_bytes())
    seal=json.loads((folder/'prediction-seal.json').read_bytes())
    if sha((folder/'predictions.json').read_bytes())!=seal['predictions_sha256']:raise ValueError('sealed_prediction_drift')
    if sha((cases_folder/'manifest.json').read_bytes())!=seal['case_manifest_sha256']:raise ValueError('population_or_reference_drift')
    pred=json.loads((folder/'predictions.json').read_bytes())
    if [r['pair_id'] for r in pred]!=[r['pair_id'] for r in refs]:raise ValueError('population_id_mismatch')
    arms=list(pred[0]['arms']);strata={}
    filters={'pointer_free':lambda r:r['pointer_free'],'source_binding_capability_not_equal_information':lambda r:not r['pointer_free'],
        'single_evidence_pointer_free':lambda r:r['pointer_free'] and len(r['evidence_ids'])==1,
        'multi_evidence_pointer_free':lambda r:r['pointer_free'] and len(r['evidence_ids'])>1,
        'temporal_pointer_free':lambda r:r['pointer_free'] and r['kind']=='temporal_order_or_missing_endpoint'}
    for name,test in filters.items():
        indices=[i for i,r in enumerate(refs) if test(r)]
        if not indices:strata[name]={'n':0,'metrics':None};continue
        metrics={}
        for arm in arms:
            labels=[refs[i]['label'] for i in indices];p=[pred[i]['arms'][arm]['prediction'] for i in indices]
            m=classification(labels,p);correct=sum(a==b for a,b in zip(labels,p))
            m['accuracy']={'numerator':correct,'denominator':len(indices),'value':correct/len(indices)}
            m['review_routing']={'numerator':sum(pred[i]['arms'][arm]['review_required'] for i in indices),'denominator':len(indices)}
            if 'rule_applicable' in pred[0]['arms'][arm]:m['rule_applicability']={'numerator':sum(pred[i]['arms'][arm]['rule_applicable'] for i in indices),'denominator':len(indices)}
            semantic=[pred[i]['arms'][arm]['semantic'] for i in indices if 'semantic' in pred[i]['arms'][arm]]
            m['semantic_latency_seconds_sum']=sum(s['latency_ns']/1e9 for s in semantic) if semantic else None
            m['truncated_semantic_inputs']=sum(s['token_diagnostics'].get('truncated',False) for s in semantic) if semantic else None
            metrics[arm]=m
        strata[name]={'n':len(indices),'class_counts':dict(Counter(refs[i]['label'] for i in indices)),'metrics':metrics}
    write_new(output,{'scope':'NEW_SAME_LINEAGE_RULE_DERIVED_TRAIN_DIAGNOSTICS_NOT_VALIDATION',
        'strata':strata,'human_references':0,'independent_validation':False,'old_exposed60_not_scored':True,
        'no_model_selection_or_threshold_tuning':True,'automatic_admission':False,
        'warning':'Temporal witness and weak reference share source-order logic; mechanical consistency is not independent semantic accuracy.'})


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['infer','score'])
    p.add_argument('--cases',type=Path,required=True);p.add_argument('--pilot',type=Path);p.add_argument('--full',type=Path)
    p.add_argument('--folder',type=Path);p.add_argument('--output',type=Path)
    a=p.parse_args()
    if a.mode=='infer':infer(a.cases,a.pilot,a.full,a.output)
    else:score(a.cases,a.folder,a.output)
