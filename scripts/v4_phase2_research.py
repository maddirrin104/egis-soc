"""Fresh A-development serializer/Hybrid experiment; never accepts reserved B.

Authored references are NOT_GOLD. All arms retain the matched denominator;
over-budget and incomplete representations abstain, not silently disappear.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import time

import pds01_development_experiment as baseline
from nca_benchmark_v1 import write, attempt, metrics, RecordingNLI, verify_lock
from v4_research import sha, private_new
from egis_soc.development.contract import run_v2
from egis_soc.development_v2 import NLIPair, NLI_LABELS, LABEL_MAP, MODEL_REVISION
from egis_soc.pds01.accepted_development import ACCEPTED_FILE_HASHES, load_accepted_development_events, load_reviewed_development_rows, select_accepted_evidence
from egis_soc.pds01.development_runtime import AcceptedVerifierInput, AcceptedDevelopmentV2
from egis_soc.pds01.remediation_candidate_v3 import Verifier, RemediatedFieldRules
from egis_soc.pds01.applicability_hybrid_v1 import ApplicabilityHybrid
from egis_soc.pds01.evidence_nli_compact_v1 import serialize, score_serialization, plain, VERSION
from egis_soc.pds01.hybrid_compact_v1 import CompactHybrid, CONFIG
from egis_soc.w8_actual import LocalOnlyNLIBackend

ROOT=Path(__file__).resolve().parents[1]
SOURCES=('src/egis_soc/pds01/evidence_nli_compact_v1.py',
         'src/egis_soc/pds01/hybrid_compact_v1.py','scripts/v4_phase2_research.py')
MODES=('compact','claim_aware','multi_evidence')


def load(root,group):
    return load_accepted_development_events(root/'reviewed-development-v1',root/'development-provisional-v1',group)


def prepare(root,output):
    # Reuse the existing exclusion contract, then exclude the exposed36 IDs.
    excluded=set(); old_texts=set()
    for group in ACCEPTED_FILE_HASHES:
        reviewed=load_reviewed_development_rows(root/'reviewed-development-v1',group)
        for row in reviewed.pairs:
            old_texts.add(row['claim']);excluded.update(row['evidence_ids'])
        for fact in reviewed.facts:
            excluded.update(fact['evidence_ids'])
    parent=root/'development-experiments-v1'
    prior=parent/'v4-aah-fresh-20261203-01'
    prior_manifest=json.loads((prior/'manifest.json').read_bytes())
    for name,digest in prior_manifest['files_sha256'].items():
        if sha(prior/name)!=digest: raise ValueError('archived36_drift')
    for c in json.loads((prior/'cases.json').read_bytes()):
        excluded.update(c['parent_record_ids']);old_texts.add(c['claim'])
    rq2=json.loads((ROOT/'experiments/accelerated_research_20261202/rq2-summary.json').read_bytes())
    for name,digest in rq2['archive_manifest_sha256'].items():
        archived=parent/name
        if sha(archived/'manifest.json')!=digest: raise ValueError('fixed_rq2_drift')
        for claim in json.loads((archived/'result.json').read_bytes())['s3']['final_claims']:
            excluded.update(claim['citation_ids'])
    private_new(root,output)
    rows=[]
    for group in ('S03','S06','S08','S10'):
        data=load(root,group)
        candidates=sorted((e for e in data.events if e['evidence_id'] not in excluded
                           and e['event_id']==1 and isinstance(e['event_data'].get('Image'),str)
                           and len(e['event_data']['Image'])<150),key=lambda e:e['evidence_id'])
        a=candidates[0]
        # Same-image events retain some common context but different timestamps
        # and process identities. No invented conflicting telemetry.
        b=next(e for e in candidates[1:] if e['timestamp_utc']!=a['timestamp_utc']
               and e['event_data']['Image']==a['event_data']['Image']
               and e['event_data'].get('ProcessId')!=a['event_data'].get('ProcessId'))
        aid,bid=a['evidence_id'],b['evidence_id'];image=a['event_data']['Image']
        before=a['timestamp_utc'] < b['timestamp_utc']
        order,inverse=('before','after') if before else ('after','before')
        prefix=f'Record {aid} from {a["source_ref"]}: '
        samples=[
          (prefix+f'Event 1 on host {a["host"]} recorded Image as "{image}".','supported','exact_source_proof',[aid]),
          (f'Both cited process records have the same Image value, "{image}".','supported','semantic_multi_event_same_value',[aid,bid]),
          (f'The executable path in the cited record is "{image}".','supported','nli_paraphrase_single',[aid]),
          (f'The first record occurs {order} the second; the two records have different process identifiers.','supported','temporal_and_relationship',[aid,bid]),
          (f'Record {aid} occurred {order} record {bid}.','supported','temporal_proof',[aid,bid]),
          (prefix+f'Event 1 on host {a["host"]} recorded Image as phase2_nonobserved.exe.','contradicted','bound_hard_negative',[aid]),
          (f'Neither cited event records the image "{image}".','contradicted','negated_multi_event',[aid,bid]),
          (f'The two events have identical process identifiers.','contradicted','conflicting_entity_evidence',[aid,bid]),
          (f'Record {aid} occurred {inverse} record {bid}.','contradicted','temporal_refutation',[aid,bid]),
          (f'The image field of the sole cited record does not contain "{image}".','contradicted','negation_single',[aid]),
          (f'The process "{image}" stole credentials before the second event.','insufficient','unobserved_temporal_causality',[aid,bid]),
          ('Every process in the incident was executed by the same attacker.','insufficient','universal_entity_ambiguity',[aid,bid]),
          ('The process was not malicious and never accessed any credentials.','insufficient','negative_absence_not_refutation',[aid]),
          ('The two cited events prove a shared parent process and a common operator.','insufficient','multi_event_unproven_relationship',[aid,bid]),
          ('The nonexistent Phase2AbsentField has value approved in both records.','insufficient','missing_field',[aid,bid]),
        ]
        for text,label,kind,ids in samples:
            if text in old_texts: raise ValueError('exact_archived_claim_overlap')
            rows.append({'pair_id':f'V4C-{group}-{len(rows)+1:03d}','group':group,
                         'claim':text,'reference':label,'kind':kind,'parent_record_ids':ids,
                         'reference_status':'AI_AUTHORED_SOURCE_CONTRACT_NOT_GOLD',
                         'lineage_component':'PDS01_ALL'})
    write(output/'cases.json',rows)
    write(output/'manifest.json',{'scope':'PHASE2_FRESH_AUTHORIZED_A_DEVELOPMENT_NOT_GOLD',
           'n':len(rows),'class_counts':dict(Counter(r['reference'] for r in rows)),
           'evidence_records':len({eid for r in rows for eid in r['parent_record_ids']}),
           'excluded_ids':len(excluded),'independent_validation':False,
           'prior_exposure':'Design uses exposed archived36 errors; exact claim and selected-record novelty only; no unseen-source claim',
           'files_sha256':{'cases.json':sha(output/'cases.json')},'source_sha256':sha(Path(__file__))})
    print('PREPARED',len(rows),'NOT_GOLD; no human labels recorded')


def make_request(root,case,loaded):
    group=case['group']
    if group not in loaded:loaded[group]=load(root,group)
    ids=tuple(case['parent_record_ids']);data=select_accepted_evidence(loaded[group],ids)
    pair=NLIPair(case['pair_id'],data.incident_id,data.tenant_id,case['claim'],ids)
    return AcceptedVerifierInput.from_accepted_development(data,pair,citation_ids=ids)


def run(root,dataset,output,public):
    manifest=json.loads((dataset/'manifest.json').read_bytes())
    if manifest['scope']!='PHASE2_FRESH_AUTHORIZED_A_DEVELOPMENT_NOT_GOLD':
        raise ValueError('fresh_authorized_A_development_only')
    for n,h in manifest['files_sha256'].items():
        if sha(dataset/n)!=h:raise ValueError('dataset_drift')
    baseline._preflight_model_cache()
    model_pins=json.loads((ROOT/'experiments/w4_matched_synthetic_v1/manifest.json').read_bytes())['model_cache_file_sha256']
    snapshot=Path(os.environ['HF_HUB_CACHE'])/'models--cross-encoder--nli-distilroberta-base'/'snapshots'/MODEL_REVISION
    if any(sha(snapshot/n)!=h for n,h in model_pins.items()):raise ValueError('model_tokenizer_drift')
    historical=json.loads((ROOT/'experiments/nca_v1_20261202_01/lock.json').read_bytes());verify_lock(historical)
    private_new(root,output)
    pins={n:sha(ROOT/n) for n in SOURCES}
    # Also pin unchanged dependency/model/tokenizer files BEFORE any scoring.
    dependencies=('src/egis_soc/pds01/applicability_hybrid_v1.py',
                  'src/egis_soc/pds01/hybrid_nca_candidate_v1.py',
                  'src/egis_soc/pds01/development_runtime.py','src/egis_soc/development_v2.py')
    lock={'source_sha256':pins,'dependency_sha256':{n:sha(ROOT/n) for n in dependencies},
          'dataset_manifest_sha256':sha(dataset/'manifest.json'),'config':CONFIG,
          'model_weights_sha256':baseline.NLI_WEIGHT_SHA256,
          'model_tokenizer_files_sha256':model_pins,
          'missing_policy':'ALL_CASES_RETAINED_OR_ABORT_NO_COMPLETED_TABLE',
          'scope':'AI_AUTHORED_DEVELOPMENT_NOT_GOLD_NO_RESEARCH_ADOPTION'}
    write(output/'lock.json',lock)
    for n in (*SOURCES,*dependencies):
        (output/(Path(n).stem+'-source.py')).write_bytes((ROOT/n).read_bytes())
    t=time.perf_counter_ns();backend=RecordingNLI(LocalOnlyNLIBackend())
    load_ns=time.perf_counter_ns()-t
    loaded={};rows=[];stats={m:[] for m in MODES};raw_models=Counter()
    candidate=CompactHybrid()
    for c in json.loads((dataset/'cases.json').read_bytes()):
        request=make_request(root,c,loaded);arms={};traces={};representations={}
        t=time.perf_counter_ns()
        v2,v3=Verifier(AcceptedDevelopmentV2(backend),rules=RemediatedFieldRules({})).compare(request)
        legacy_ns=time.perf_counter_ns()-t
        arms['V2_original']=attempt(v2,legacy_ns)
        arms['V3_original']=attempt(v3,legacy_ns)
        t=time.perf_counter_ns();old=ApplicabilityHybrid().evaluate(request,v2)
        arms['V4_AAH']=baseline._safe_attempt(old.prediction,review=old.review_required,
            reason=old.reason,latency_ns=legacy_ns+time.perf_counter_ns()-t,
            rule_applicable=old.rule_state.startswith('APPLICABLE_'))
        for mode in MODES:
            t=time.perf_counter_ns();s=serialize(request,backend.tokenizer,mode)
            logits=score_serialization(request,s,backend);elapsed=time.perf_counter_ns()-t
            representations[mode]=(s,logits,elapsed)
            raw=(LABEL_MAP[NLI_LABELS[max(range(3),key=lambda i:logits[i])]] if logits is not None else None)
            raw_models[mode]+=logits is not None
            # Raw argmax is retained privately for representation analysis;
            # unsafe serialization does NOT yield a supported semantic verdict.
            prediction=raw if s.eligible and raw is not None else 'insufficient'
            arms['NLI_'+mode]=baseline._safe_attempt(prediction,review=True,
                reason=s.reason,latency_ns=elapsed)
            audit=json.loads(s.audit_json)
            detail={'pair_tokens':s.pair_tokens,'hypothesis_tokens':s.hypothesis_tokens,
                    'fits':s.fits,'complete':s.complete,'reason':s.reason,'raw_argmax':raw,
                    'source_fields':audit['field_values_total'],'retained_fields':audit['field_values_retained'],
                    'omitted_n':len(audit['omitted']),'model_called':logits is not None,
                    'truncated':False,'eligible':s.eligible}
            stats[mode].append(detail)
            traces[mode]={'diagnostic':detail,'premise':s.premise,'audit':audit,'logits':logits}
        s,logits,model_ns=representations[CONFIG['default_serializer']]
        for name,ablation in (('V4_Compact','full'),('without_rules','without_rules'),
                              ('without_nli','without_nli'),('without_applicability','without_applicability')):
            t=time.perf_counter_ns()
            decision=candidate.evaluate(request,ablation=ablation) if ablation=='without_nli' else candidate.evaluate(request,s,logits,ablation=ablation)
            elapsed=time.perf_counter_ns()-t+(0 if ablation=='without_nli' else model_ns)
            arms[name]=baseline._safe_attempt(decision.semantic_prediction,
                review=decision.analyst_review_required,reason=decision.reason,latency_ns=elapsed,
                rule_applicable=decision.rule_state.startswith('APPLICABLE_'))
            arms[name].update(abstained=decision.abstained,fallback_used=decision.fallback_used)
            traces[name]=decision.record
        arms['Rule_only']=dict(arms['without_nli'])
        rows.append({'pair_id':c['pair_id'],'label':c['reference'],'kind':c['kind'],'arms':arms,
                     'traces':traces,'legacy_truncated':v2.truncated})
        write(output/f'pair-{len(rows):03d}.json',rows[-1])
    for n,h in {**pins,**lock['dependency_sha256']}.items():
        if sha(ROOT/n)!=h:raise ValueError('run_source_drift')
    verify_lock(historical)
    scores=metrics(rows,tuple(rows[0]['arms']))
    for arm,score in scores.items():
        entries=[r['arms'][arm] for r in rows]
        selected=[r for r in rows if not r['arms'][arm]['review_required']]
        score.update(false_contradiction_n=sum(r['label']!='contradicted' and r['arms'][arm]['prediction']=='contradicted' for r in rows),
          contradiction_recall=score['by_class']['contradicted']['recall'],
          fallback_n=sum(e.get('fallback_used',False) for e in entries),
          semantic_abstention_n=sum(e.get('abstained',e['prediction']=='insufficient') for e in entries),
          automatic_coverage=len(selected)/len(rows),
          selective_risk=sum(r['label']!=r['arms'][arm]['prediction'] for r in selected)/len(selected) if selected else None)
    summary={'scope':'AI_AUTHORED_SOURCE_CONTRACT_FRESH_DEVELOPMENT_NOT_GOLD',
             'n':len(rows),'independent_validation':False,'metrics':scores,'config':CONFIG,
             'reference_counts':dict(Counter(r['label'] for r in rows)),
             'legacy_truncated_n':sum(r['legacy_truncated'] for r in rows),
             'serializer_statistics':stats,'model_calls_per_mode':dict(raw_models),
             'model_cold_load_ns':load_ns,'lock_sha256':sha(output/'lock.json'),
             'dataset_manifest_sha256':sha(dataset/'manifest.json'),
             'latency_scope':'PER_CLAIM_SINGLE_RUN_INCLUDES_SERIALIZATION_AND_SHARED_SCORE_AUDIT; V2/V3_SHARE_LEGACY_COST; NOT_ISOLATED_SYSTEM_BENCHMARK',
             'support_retention':'Mechanical field retention only; no independently annotated support spans',
             'no_post_score_tuning':True,'confirmatory_eligible':False}
    write(output/'result.json',summary)
    write(output/'manifest.json',{'files_sha256':{p.name:sha(p) for p in output.iterdir()}})
    summary['archive_manifest_sha256']=sha(output/'manifest.json')
    write(public,summary)
    print(json.dumps({'n':len(rows),'metrics':{a:{k:m[k] for k in ('macro_f1','supported_recall','false_support_numerator','review_n','fallback_n')} for a,m in scores.items()},
                      'serializer':{m:{'fits_n':sum(s['fits'] for s in v),'complete_n':sum(s['complete'] for s in v),'calls':raw_models[m]} for m,v in stats.items()}}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=('prepare','run'))
    for n in ('root','output'):p.add_argument('--'+n,type=Path,required=True)
    for n in ('dataset','public'):p.add_argument('--'+n,type=Path)
    a=p.parse_args()
    if a.phase=='prepare':prepare(a.root,a.output)
    elif a.dataset is None or a.public is None:p.error('run requires --dataset and --public')
    else:run(a.root,a.dataset,a.output,a.public)
