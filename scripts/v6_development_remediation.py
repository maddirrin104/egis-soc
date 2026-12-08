"""Fixed, create-only known-case V6-dev experiment. No arbitrary datasets or training.

Model plane reads only claim/evidence; references are opened after prediction seals.
All parent48 claims and exact ten S2 forks remain in their original populations.
"""
import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
import gc
import json
import os
from pathlib import Path
import time

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.operational_runtime import load_source, make_request, digest
from egis_soc.operational_quality import classification
from egis_soc.pds01.natural_claim_adapter_v1 import NaturalClaimAdapter as Adapter1
from egis_soc.pds01.natural_claim_adapter_v2 import NaturalClaimAdapter as Adapter2
from egis_soc.pds01.development_candidate_v6 import (
    CONFIG, DevelopmentCandidate, DevelopmentNLI, BoundSemantic, structured_representation)
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, representation
from egis_soc.pds01.semantic_hybrid_v5 import SemanticHybrid, BoundSemantic as V5Bound
from egis_soc.pds01.omission_repair_v2 import rank_omissions
from operational_readiness import private_folder, write_new, file_pins
from final_quality_diagnosis_v1 import verify, INPUTS
from ai_exploratory_references import OPS, OUT as REFERENCES
from eval_public_acquire import BASE
from phase4_candidate_lock import verify as verify_v5

ROOT=Path(__file__).resolve().parents[1]
OUT=BASE/'v6-dev-remediation-20261205-01'
DIAG=BASE/'final-quality-diagnosis-20261205-01'
OLD=BASE/'ai-operational48-matched-20261204-01'
RQ2=BASE/'ai-RQ2-matched-20261204-01'
BRIDGE=BASE/'eval-population-bridge-20261204-01'
SOURCE_FILES=('src/egis_soc/pds01/natural_claim_adapter_v2.py',
    'src/egis_soc/pds01/semantic_rules_v6.py','src/egis_soc/pds01/development_candidate_v6.py',
    'src/egis_soc/pds01/omission_repair_v2.py','scripts/v6_development_remediation.py',
    'scripts/v6_socbed_qualification.py','tests/test_development_candidate_v6.py')


def read(path): return json.loads(Path(path).read_bytes())


def fraction(n,d): return {'numerator':n,'denominator':d,'value':n/d if d else None}


class Budget:
    def __init__(self): self.start=time.monotonic(); self.calls=0
    def check(self):
        import psutil
        if time.monotonic()-self.start>3600 or psutil.Process().memory_info().rss>24*1024**3 or self.calls>=300:
            raise RuntimeError('FIXED_DEVELOPMENT_COMPUTE_BUDGET')


def prepare_requests():
    rows=read(OPS/'02-blind-claims.json'); requests=[]; cache={}
    if len(rows)!=48: raise ValueError('ORIGINAL48_DENOMINATOR_REQUIRED')
    for r in rows:
        # Orchestration IDs choose accepted source only, never verdict/rule logic.
        group=r['pair_id'].split('-')[2]
        if group not in cache: cache[group]=load_source(group)
        data=cache[group]
        events=tuple(data.resolve(eid,incident_id=r['incident_id'],tenant_id=r['tenant_id']) for eid in r['citation_ids'])
        if {e['evidence_id']:digest(e) for e in events}!={e['evidence_id']:digest(e) for e in r['evidence']}:
            raise ValueError('EXACT_PERMITTED_EVIDENCE_REQUIRED')
        requests.append(make_request(replace(data,events=events),r['pair_id'],r['text'],tuple(r['citation_ids'])))
    return rows,requests


def ops_inference(out,budget):
    rows,requests=prepare_requests()
    lock=read(ROOT/'experiments/phase4_v5_candidate_lock_20261203.json'); verify_v5(lock)
    meta=lock['models']['modernbert']; spec=ModelSpec(meta['model_id'],meta['revision'],meta['path'],2048)
    loaded=time.perf_counter(); backend=DevelopmentNLI(spec); load_seconds=time.perf_counter()-loaded
    core=DevelopmentCandidate(spec); frozen=SemanticHybrid(spec)
    predictions=[]
    for row,req in zip(rows,requests):
        item={'pair_id':row['pair_id'],'request_sha256':digest({'claim':row['text'],'events':row['evidence']}),'arms':{},'semantic':{},'extraction_v1':Adapter1().extract(row['pair_id'],row['text']).record}
        for mode in ['compact','structured']:
            try:
                budget.check()
                rep=representation(req,'compact') if mode=='compact' else structured_representation(req)
                sem=backend.predict(req,rep); budget.calls+=int(sem.token_diagnostics.get('model_called',False))
                item['semantic'][mode]=sem.record
                for arm in ['adapter','rules','full']:
                    started=time.perf_counter_ns(); decision=core.evaluate(req,BoundSemantic(req,rep,sem),arm=arm)
                    item['arms'][arm+'-'+mode]={**decision.record,'fusion_latency_ns':time.perf_counter_ns()-started}
                item['arms']['nli-'+mode]={'prediction':sem.verdict,'semantic_abstained':sem.abstained,'review_required':True}
                if mode=='compact':
                    old=frozen.evaluate(req,V5Bound(req,rep,sem))
                    item['arms']['frozen-v5']={'prediction':old.semantic_prediction,'semantic_abstained':old.abstained,'review_required':True,'decision':old.record}
            except Exception as error:
                item['semantic'][mode]={'failure_type':type(error).__name__,'model_called':False}
                for arm in ['adapter','rules','full','nli']:
                    item['arms'][arm+'-'+mode]={'prediction':'FAILED','semantic_abstained':True,'review_required':True,'failure_type':type(error).__name__}
                if mode=='compact': item['arms']['frozen-v5']={'prediction':'FAILED','semantic_abstained':True,'review_required':True,'failure_type':type(error).__name__}
        predictions.append(item)
        if len(predictions)%12==0: print(json.dumps({'ops_completed':len(predictions),'of':48,'actual_calls':budget.calls}),flush=True)
    write_new(out/'ops-predictions.json',predictions)
    # Atomic projections are a separate unscored population, not 48 parent labels.
    atoms=[{'parent_id':r['pair_id'],'extraction':Adapter2().extract(r['pair_id'],r['text']).record} for r in rows]
    write_new(out/'atomic-extractions-unscored.json',{'rows':atoms,'reference_labels':None,'parent_labels_inherited':False})
    write_new(out/'ops-prediction-seal.json',{'predictions_sha256':sha((out/'ops-predictions.json').read_bytes()),'actual_semantic_calls':budget.calls,
        'reference_labels_in_inputs':False,'sealed_before_new_reference_load':True,'checkpoint':{'model_id':spec.model_id,'revision':spec.revision},'model_load_seconds':load_seconds})
    del backend; gc.collect()
    return predictions,atoms


def ops_score(out,predictions,atoms):
    refs=read(REFERENCES/'references.json')
    if refs['annotation_source']!='AI_ASSISTED' or refs['actual_human_judgments']!=0:
        raise ValueError('EXPLICIT_AI_REFERENCE_PROVENANCE_REQUIRED')
    if [r['pair_id'] for r in refs['rows']]!=[r['pair_id'] for r in predictions]: raise ValueError('FIXED_PARENT_ORDER_REQUIRED')
    gold=[r['reference_label'] for r in refs['rows']]; metrics={}
    for arm in predictions[0]['arms']:
        records=[r['arms'][arm] for r in predictions]
        m=classification(gold,[r['prediction'] for r in records])
        m['policy_review']=fraction(sum(r['review_required'] for r in records),48)
        m['semantic_abstention']=fraction(sum(r['semantic_abstained'] for r in records),48)
        if arm.startswith(('adapter-','rules-','full-')):
            m['rule_applicability']=fraction(sum(r.get('rule',{}).get('applicable',False) for r in records),48)
        else:
            m['rule_applicability']=fraction(0,48) if arm=='frozen-v5' else None
        mode='structured' if arm.endswith('-structured') else 'compact'
        sem=[r['semantic'][mode] for r in predictions]
        m['shared_semantic_latency_seconds_sum']=sum(r.get('latency_ns',0)/1e9 for r in sem)
        m['semantic_tokens_total']=sum(r.get('token_diagnostics',{}).get('tokens_used',0) for r in sem)
        m['tokens_truncated']=sum(r.get('token_diagnostics',{}).get('truncated',False) for r in sem)
        m['fusion_seconds_sum']=sum(r.get('fusion_latency_ns',0)/1e9 for r in records)
        metrics[arm]=m
    old=read(OLD/'predictions.json')
    comparisons=[r['arms']['frozen-v5']['prediction']==p['arms']['frozen-v5']['prediction'] for r,p in zip(predictions,old)]
    structural_errors=[]
    for r in atoms:
        e=r['extraction']
        for a in e['atoms']:
            if e['original_text'][a['start']:a['end']]!=a['text']:
                structural_errors.append(r['parent_id'])
    parsed=sum(r['extraction']['status']=='VALID_FULL' for r in atoms)
    adaptation={'v1_full_parse':fraction(sum(r['extraction_v1']['status']=='VALID_FULL' for r in predictions),48),
        'v2_full_parse':fraction(parsed,48),'v2_any_atomic_extraction':fraction(sum(bool(r['extraction']['atoms']) for r in atoms),48),
        'v2_unsupported_parent_pattern':fraction(48-parsed,48),'v2_atoms_extracted':sum(len(r['extraction']['atoms']) for r in atoms),
        'structural_span_errors':structural_errors,'semantic_extraction_error_rate':None,
        'semantic_error_reason':'NO_GENUINE_ITEM_LEVEL_EXTRACTION_REFERENCE_REVIEW',
        'atomic_scoring':None,'atomic_reference_labels_inherited':False}
    residual=[]
    for r,ref in zip(predictions,refs['rows']):
        for arm in ['full-compact','full-structured']:
            pred=r['arms'][arm]
            if pred['prediction']!=ref['reference_label']:
                rule=pred.get('rule',{})
                category='unsupported_grammar' if not rule.get('applicable') else 'unresolved_entity_time_or_role' if rule.get('prediction')=='insufficient' else 'rule_nli_disagreement' if pred.get('reason')=='RULE_NLI_CONFLICT' else 'reference_or_semantic_mismatch'
                residual.append({'pair_id':r['pair_id'],'arm':arm,'AI_reference':ref['reference_label'],'prediction':pred['prediction'],'category':category,'decision_reason':pred.get('reason'),'human_reviewed':False})
    result={'population':'ORIGINAL48_NONATOMIC_PARENT_KNOWN_CASE_AI_EXPLORATORY','n':48,'AI_prevalence':dict(Counter(gold)),
        'metrics':metrics,'adapter':adaptation,'fresh_frozen_v5_prediction_agreement_with_archive':fraction(sum(comparisons),48),
        'actual_human_judgments':0,'formal_metrics':None,'candidate_selected':None,'candidate_promoted':False,
        'fresh_unused_qualified_evaluation':'NOT_RUN_NO_QUALIFIED_UNUSED_PARTITION','residual_errors':residual,
        'limits':['EXPOSED_KNOWN_CASES','AI_ASSISTED_NOT_INDEPENDENT_GOLD','TWO_COMPOUND_PARENTS','ONE_CORRELATED_LINEAGE','UNCALIBRATED_MANDATORY_REVIEW','NOT_CONFIRMATORY_RQ1_OR_SELECTION']}
    write_new(out/'ops-metrics.json',result)
    return result


def rq2_inference(out,budget):
    from remediation_actual_v3 import _operational_inventory, _verify, canonical_bytes
    from egis_soc.w8_actual import LocalOnlyNLIBackend
    from egis_soc.development.fusion import FusionPolicy
    sources=read(BRIDGE/'RQ2-source-only.json')['sources']
    if len(sources)!=10: raise ValueError('EXACT10_FORKS_REQUIRED')
    backend=LocalOnlyNLIBackend()
    class Meter:
        def __init__(self): self.tokenizer=backend.tokenizer; self.calls=0; self.tokens=0
        def score(self,premise,hypothesis):
            budget.check(); self.tokens+=len(self.tokenizer(premise,hypothesis,truncation=False)['input_ids'])
            self.calls+=1; budget.calls+=1
            return backend.score(premise,hypothesis)
    meter=Meter(); results=[]; cache={}
    for source in sources:
        folder=BASE/source['archive']; archive_hash=verify(folder)
        if archive_hash!=source['archive_manifest_sha256']: raise ValueError('HISTORICAL_ARCHIVE_HASH_DRIFT')
        original=read(folder/'result.json')
        fork_hash=sha(canonical_bytes(original['s2_fork']))
        if fork_hash!=original['s3']['s2_fork_sha256'] or original['retrieved_evidence_ids']!=source['retrieved_evidence_ids']:
            raise ValueError('EXACT_S2_FORK_REQUIRED')
        kept=[r for r in original['s2_claims'] if r['claim_id'] in original['s2_fork']['s2_kept_claim_ids']]
        events=tuple(source['events']); inv=_operational_inventory(events)
        started=time.perf_counter_ns(); selected,ranked=rank_omissions(events,inv,kept)
        ranking_ns=time.perf_counter_ns()-started
        if source['case'] not in cache: cache[source['case']]=load_source(source['case'])
        data=cache[source['case']]
        for e in events:
            actual=data.resolve(e['evidence_id'],incident_id=data.incident_id,tenant_id=data.tenant_id)
            if digest(actual)!=digest(e): raise ValueError('SOURCE_ONLY_FIXED_EVENT_DRIFT')
        repairs=[]; final=list(kept); before_calls=meter.calls; before_tokens=meter.tokens
        for index,rank in enumerate(selected,1):
            row=_verify(data,rank.proposition,'V6-'+source['case']+'-R'+str(index),meter,FusionPolicy())
            row['result']='reverified_supported' if row['action']=='keep' else 'rejected_not_supported'
            row['priority_score']=rank.score; row['priority_factors']=rank.factors; repairs.append(row)
            if row['result']=='reverified_supported': final.append(row)
        results.append({'case':source['case'],'s2_fork_sha256':fork_hash,'historical_manifest_sha256':archive_hash,
            'kept_s2':kept,'historical_s3':original['s3']['final_claims'],'new_s3':final,'repairs':repairs,
            'ranking': [r.record for r in ranked],'repair_budget':2,'ranking_ns':ranking_ns,
            'new_nli_calls':meter.calls-before_calls,'new_nli_input_tokens':meter.tokens-before_tokens,
            'same_historical_verifier_and_checkpoint':True,'generation_calls':0,'generation_output_tokens':0})
        print(json.dumps({'rq2_completed':len(results),'of':10,'new_reverification_calls':meter.calls}),flush=True)
    write_new(out/'rq2-predictions.json',results)
    write_new(out/'rq2-prediction-seal.json',{'sha256':sha((out/'rq2-predictions.json').read_bytes()),'evaluation_gold_or_AI_criticality_in_ranking':False,'sealed_before_new_fact_reference_load':True,
        'nli_calls':meter.calls,'nli_input_tokens':meter.tokens,'token_boundary':'ALL_BACKEND_SCORE_INPUTS_INCLUDING_TRUNCATED_INPUTS','output_generation_tokens':0})
    del backend; gc.collect()
    return results


def rq2_score(out,results):
    from rq2_ai_assess import check_proposition
    # Separate evaluation plane. Runtime ranking did not load these facts.
    facts=read(RQ2/'source-first-facts.json')['facts']; sources=read(BRIDGE/'RQ2-source-only.json')['sources']
    old_annotations=read(RQ2/'annotations-and-coverage.json')
    stages={k:[] for k in ['S2','old-S3','new-S3']}; coverage={k:[] for k in stages}; annotations=[]; introduced=[]
    for case,source in zip(results,sources):
        if case['case']!=source['case']: raise ValueError('EXACT_RQ2_ORDER_REQUIRED')
        events={e['evidence_id']:e for e in source['events']}
        local=[f for f in facts if f['case']==case['case'] and f['criticality']=='medium']
        for stage,rows in [('S2',case['kept_s2']),('old-S3',case['historical_s3']),('new-S3',case['new_s3'])]:
            checked=[]
            for row in rows:
                label,reason,spans=check_proposition(row,events)
                ann={'case':case['case'],'stage':stage,'claim_id':row['claim_id'],'label':label,'reason':reason,'spans':spans}
                annotations.append(ann); stages[stage].append(ann); checked.append((row,label))
                if stage=='new-S3' and row['claim_id'] not in {r['claim_id'] for r in case['kept_s2']} and label!='supported': introduced.append(ann)
            for f in local:
                covered=any(label=='supported' and r['field']==f['field'] and r['value']==str(f['value']) and r['host']==f['host'] and r['event_code']==f['event_id'] and f['evidence_id'] in r['citation_ids'] for r,label in checked)
                coverage[stage].append({'fact_id':f['fact_id'],'case':case['case'],'covered':covered})
    metrics={}
    for stage,rows in stages.items():
        cov=coverage[stage]; ncovered=sum(r['covered'] for r in cov)
        metrics[stage]={'AI_CFR_proxy':fraction(ncovered,len(cov)),'AI_omission_proxy':fraction(len(cov)-ncovered,len(cov)),
            'AI_UCR_proxy':fraction(sum(r['label']!='supported' for r in rows),len(rows)),
            'AI_CSA_proxy':fraction(sum(r['label']=='supported' for r in rows),len(rows)),
            'factual_claims':len(rows)}
    previously_uncovered={r['fact_id'] for r in old_annotations['coverage']['S3'] if not r['fully_covered_AI']}
    recovered=[r for r in coverage['new-S3'] if r['fact_id'] in previously_uncovered and r['covered']]
    result={'population':'EXACT10_HISTORICAL_S2_FORKS_EXPLORATORY','stages':metrics,
        'previously_uncovered_facts_recovered':fraction(len(recovered),len(previously_uncovered)),
        'AI_introduced_unsupported_claims':len(introduced),'repair_attempts':sum(len(r['repairs']) for r in results),
        'accepted_repairs':sum(r['result']=='reverified_supported' for c in results for r in c['repairs']),
        'reverification_latency_seconds_sum':sum(r['latency_ns']/1e9 for c in results for r in c['repairs']),
        'ranking_latency_seconds_sum':sum(r['ranking_ns']/1e9 for r in results),
        'actual_human_judgments':0,'formal_CFR_UCR_CSA':None,'fresh_end_to_end':'NOT_RUN_NO_FRESH_QUALIFIED_INCIDENTS',
        'limitations':['AI_PROVISIONAL_CRITICALITY','FINITE_FIELD_SOURCE_PROJECTION_CIRCULARITY','EXPOSED_LINEAGE','REPLAY_NOT_FRESH_END_TO_END','LATENCY_NOT_COMPARABLE_TO_HISTORICAL_HOST_LOAD']}
    write_new(out/'rq2-annotations.json',{'annotations':annotations,'coverage':coverage,'introduced_unsupported':introduced,'independent_gold':False})
    write_new(out/'rq2-metrics.json',result)
    return result


def run():
    if os.environ.get('HF_HUB_OFFLINE')!='1' or os.environ.get('TRANSFORMERS_OFFLINE')!='1': raise PermissionError('OFFLINE_MODELS_REQUIRED')
    import torch
    torch.set_num_threads(8)
    pins={name:verify(BASE/name) for name in INPUTS}; pins[DIAG.name]=verify(DIAG)
    out=private_folder(OUT)
    sources={name:sha((ROOT/name).read_bytes()) for name in SOURCE_FILES}
    for name in SOURCE_FILES:
        target=out/'source'/name; target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as stream: stream.write((ROOT/name).read_bytes())
    write_new(out/'plan.json',{'scope':'OWNER_AUTHORIZED_BOUNDED_V6_DEV_REMEDIATION_NOT_PROMOTION','created_utc':datetime.now(timezone.utc).isoformat(),
        'population':'EXPOSED48_PARENT_AND_EXACT10_ARCHIVED_S2_FORKS_ONLY','representations':['compact','structured'],
        'checkpoint':'EXISTING_PINNED_ORIGINAL_MODERNBERT_AND_HISTORICAL_RQ2_DEBERTA','config':CONFIG,
        'max_calls':300,'max_wall_seconds':3600,'memory_cap_bytes':24*1024**3,'threads':8,
        'new_training':False,'new_acquisition':False,'frozen_changes':False,'input_manifest_sha256':pins,'source_sha256':sources,
        'threshold_search':False,'reference_or_gold_ranking_features':False,'actual_human_fields_written':False})
    budget=Budget(); preds,atoms=ops_inference(out,budget)
    # Both inference populations are sealed before either new score is computed.
    rq2=rq2_inference(out,budget)
    ops_metrics=ops_score(out,preds,atoms); rq2_metrics=rq2_score(out,rq2)
    from v6_socbed_qualification import run as qualify
    qualification=qualify(out)
    for name,expected in sources.items():
        if sha((ROOT/name).read_bytes())!=expected: raise ValueError('DEVELOPMENT_SOURCE_CHANGED_DURING_FROZEN_RUN')
    for name,expected in pins.items():
        if verify(BASE/name)!=expected: raise ValueError('HISTORICAL_INPUT_CHANGED_DURING_RUN')
    verify_v5(read(ROOT/'experiments/phase4_v5_candidate_lock_20261203.json'))
    summary={'status':'EXECUTED_EXPLORATORY_NOT_ACCEPTANCE','actual_model_calls':budget.calls,'wall_seconds':time.monotonic()-budget.start,
        'ops':ops_metrics,'rq2':rq2_metrics,'socbed':qualification,'formal_quality':None,'human_judgments':0,
        'candidate_promoted':False,'selection_readiness':'NOT_READY','training':'NOT_RUN_NO_NEW_TRAINING_AUTHORITY'}
    write_new(out/'summary.json',summary)
    write_new(out/'manifest.json',{'files_sha256':file_pins(out),'source_sha256':sources,'historical_input_manifest_sha256':pins})
    print(json.dumps({'status':summary['status'],'actual_model_calls':budget.calls,'output':str(out),'manifest_sha256':sha((out/'manifest.json').read_bytes())}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--check',action='store_true'); args=parser.parse_args()
    if args.check:
        print(json.dumps({'verified_manifest_sha256':verify(OUT)}))
    else: run()
