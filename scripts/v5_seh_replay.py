"""One locked V5 review-only fusion replay of sealed Phase3 predictions.

Same exposed method-selection48,NOT independent validation. No extra NLI/LLM
inference and no strategy/threshold search. Counterfactual classification
ablations are not new model-runtime latency benchmarks.
"""
from collections import Counter
import json
from pathlib import Path
import time

from nca_benchmark_v1 import write,metrics
from v4_research import sha,private_new
from v4_phase2_research import make_request
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec,SemanticVerdict,representation
from egis_soc.pds01.semantic_hybrid_v5 import SemanticHybrid,BoundSemantic,CONFIG

ROOT=Path(__file__).resolve().parents[1]
DATA_ROOT=Path('D:/ml-for-cs/egis-w2-backup/pds01')
PRIVATE=DATA_ROOT/'development-experiments-v1'
SOURCES=('src/egis_soc/pds01/semantic_hybrid_v5.py','scripts/v5_seh_replay.py','tests/test_semantic_hybrid_v5.py')
ARM='modernbert_2048_compact'


def run():
    parent=PRIVATE/'phase3-run-20261203-01';dataset=PRIVATE/'phase3-fresh-20261203-01'
    model_result=json.loads((ROOT/'experiments/phase3_model_results_20261203.json').read_bytes())
    if sha(parent/'manifest.json')!=model_result['archive_manifest_sha256']:raise ValueError('sealed_model_result_drift')
    worker=parent/'modernbert';wm=json.loads((worker/'manifest.json').read_bytes())
    if any(sha(worker/n)!=h for n,h in wm['files_sha256'].items()):raise ValueError('selected_worker_drift')
    phase3_lock=json.loads((parent/'lock.json').read_bytes())
    from phase3_benchmark import read_lock
    read_lock(parent)
    selected=phase3_lock['model_specs']['modernbert']
    spec=ModelSpec(selected['model_id'],selected['revision'],selected['path'],2048)
    out=PRIVATE/'v5-seh-run-20261203-01';private_new(DATA_ROOT,out)
    pins={n:sha(ROOT/n) for n in SOURCES}
    lock={'source_sha256':pins,'config':CONFIG,'selected_arm':ARM,'selected_spec':{
        'model_id':spec.model_id,'revision':spec.revision,'context_cap':spec.context_cap,'representation':'compact'},
        'selected_worker_manifest_sha256':sha(worker/'manifest.json'),
        'model_study_manifest_sha256':sha(parent/'manifest.json'),
        'dataset_manifest_sha256':sha(dataset/'manifest.json'),'phase3_lock_sha256':sha(parent/'lock.json'),
        'scope':'POST_SELECTION_SAME_EXPOSED48_DEVELOPMENT_REPLAY_NOT_INDEPENDENT_VALIDATION',
        'selection_rationale':'Modern compact:zero false support,full long retention,better nonopaque semantic coverage,CPU/RAM fit;DeBERTa/Qwen false support and Qwen output/runtime failures;NOT F1_ONLY',
        'confidence_calibration':'UNAVAILABLE;NO_THRESHOLD_FIT;ALL_OUTPUTS_MANDATORY_ANALYST_REVIEW',
        'policy_selection':'SINGLE_PREDECLARED_SOURCE_PROOF_CONFLICT_POLICY_BEFORE_REPLAY_SCORING',
        'timing':'PURE_FUSION_REPLAY_LATENCY;MODEL_SERVICE_LATENCY_REUSED_FROM_LOCKED_STUDY_NOT_RERUN'}
    write(out/'lock.json',lock)
    for n in SOURCES:(out/(Path(n).stem+'-source.py')).write_bytes((ROOT/n).read_bytes())
    inputs=json.loads((dataset/'inputs.json').read_bytes());loaded={};candidate=SemanticHybrid(spec);rows=[]
    settings=(('V5_SEH','full'),('V5_without_rules','without_rules'),
              ('V5_without_semantic','without_semantic'),('V5_without_applicability','without_applicability'))
    for index,input_row in enumerate(inputs):
        record=json.loads((worker/f'pair-{index+1:03d}.json').read_bytes())
        if record['pair_id']!=input_row['pair_id']:raise ValueError('selected_prediction_wrong_claim')
        request=make_request(DATA_ROOT,dict(input_row,parent_record_ids=input_row['evidence_ids']),loaded)
        if plain(request.data.events)!=input_row['events']:raise ValueError('source_value_or_provenance_drift')
        rep=representation(request,'compact')
        from egis_soc.pds01.semantic_verifier_v1 import text_sha
        if text_sha(rep.premise)!=input_row['representation_sha256']['compact']:raise ValueError('model_input_representation_drift')
        payload=dict(record['arms'][ARM]);payload.pop('sampled_rss_peak_bytes',None)
        payload['citations']=tuple(payload['citations'])
        semantic=SemanticVerdict(**payload);bound=BoundSemantic(request,rep,semantic)
        arms={};traces={}
        for arm,ablation in settings:
            t=time.perf_counter_ns()
            decision=candidate.evaluate(request,ablation=ablation) if ablation=='without_semantic' else candidate.evaluate(request,bound,ablation=ablation)
            elapsed=time.perf_counter_ns()-t
            arms[arm]={'prediction':decision.semantic_prediction,'review_required':decision.analyst_review_required,
                'latency_ns':elapsed,'rule_applicable':decision.rule_state.startswith('APPLICABLE_'),
                'abstained':decision.abstained,'fallback_used':decision.fallback_used,'fallback_invoked':decision.fallback_invoked}
            traces[arm]=decision.record
        arms['Semantic_only']={'prediction':semantic.verdict,'review_required':semantic.analyst_review_required,
                              'latency_ns':semantic.latency_ns,'abstained':semantic.abstained,'rule_applicable':False}
        row={'pair_id':input_row['pair_id'],'stratum':input_row['stratum'],'arms':arms,'traces':traces}
        rows.append(row);write(out/f'pair-{index+1:03d}.json',row)
    if any(sha(ROOT/n)!=h for n,h in pins.items()):raise ValueError('V5_post_lock_source_drift')
    write(out/'prediction-seal.json',{'n':len(rows),'lock_sha256':sha(out/'lock.json'),
          'prediction_files_sha256':{p.name:sha(p) for p in out.glob('pair-*.json')}})
    refs={c['pair_id']:c for c in json.loads((dataset/'cases.json').read_bytes())}
    scored=[dict(r,label=refs[r['pair_id']]['reference']) for r in rows]
    names=tuple(rows[0]['arms']);scores=metrics(scored,names)
    for arm,s in scores.items():
        entries=[r['arms'][arm] for r in scored]
        s.update(false_contradiction_n=sum(r['label']!='contradicted' and r['arms'][arm]['prediction']=='contradicted' for r in scored),
          false_contradiction_denominator=sum(r['label']!='contradicted' for r in scored),
          fallback_used_n=sum(e.get('fallback_used',False) for e in entries),
          fallback_invoked_n=sum(e.get('fallback_invoked',False) for e in entries),
          abstention_n=sum(e['abstained'] for e in entries),automatic_coverage=0.,selective_risk=None,
          contradiction_recall=s['by_class']['contradicted']['recall'])
    visibility=json.loads((ROOT/'experiments/phase3_reference_audit_20261203.json').read_bytes())
    allowed=set(visibility['fresh48_opaque_pointer_free_ids'])
    sub=[r for r in scored if r['pair_id'] in allowed]
    pointer=metrics(sub,names)
    result={'scope':lock['scope'],'n':len(rows),'references':'AI_AUTHORED_SOURCE_CONTRACT_NOT_GOLD',
        'independent_validation':False,'confidence_calibrated':False,'automatic_admission':False,
        'lock_sha256':sha(out/'lock.json'),'prediction_seal_sha256':sha(out/'prediction-seal.json'),
        'selected_arm':ARM,'metrics':scores,'pointer_free_visibility_subset':{'n':len(sub),'metrics':pointer},
        'rule_states':dict(Counter(r['traces']['V5_SEH']['rule_state'] for r in rows)),
        'decision_reasons':dict(Counter(r['traces']['V5_SEH']['reason'] for r in rows)),
        'model_inferences_in_replay':0,'inference_reuse':'EXACT_SAVED_PREDICTIONS_MATCHED_TO_SOURCE_REQUEST_AND_PREMISE',
        'latency_caveat':'SEMANTIC_ONLY_USES_ORIGINAL_MODEL_LATENCY;V5_ARMS_MEASURE_FUSION_ONLY;DO_NOT_COMPARE_AS_END_TO_END_SPEED',
        'official_RQ1_RQ3_completed':False,'operational_ready':False}
    write(out/'result.json',result)
    write(out/'manifest.json',{'files_sha256':{p.name:sha(p) for p in out.iterdir()}})
    result['archive_manifest_sha256']=sha(out/'manifest.json')
    write(ROOT/'experiments/v5_seh_results_20261203.json',result)
    print(json.dumps({'n':len(rows),'metrics':{a:{k:s[k] for k in ('macro_f1','supported_recall','false_support_numerator','false_contradiction_n','fallback_used_n','review_n')} for a,s in scores.items()},
                      'rule_states':result['rule_states'],'reasons':result['decision_reasons']}))


if __name__=='__main__':run()
