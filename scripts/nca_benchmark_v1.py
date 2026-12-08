"""Authored NCA checking corpus and actual-model matched development runner.

No PDS labels or wording are consulted by corpus construction. A lock is written
before checking inference. Failed model calls abort, never reduce a denominator.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time

import pds01_development_experiment as baseline
from egis_soc.development.contract import VerifierInput
from egis_soc.development.rules import SyntheticV0Rules
from egis_soc.development_data import DevelopmentData
from egis_soc.development_v2 import DevelopmentV2, NLIPair
from egis_soc.pds01.development_runtime import AcceptedDevelopmentV2
from egis_soc.pds01.natural_claim_adapter_v1 import (
    NaturalClaimAdapter, LocalExtractor, CONFIG, SYSTEM, SCHEMA,
)
from egis_soc.pds01.hybrid_nca_candidate_v1 import NCARules, NCAVerifier
from egis_soc.pds01.remediation_candidate_v3 import Verifier, RemediatedFieldRules
from egis_soc.w8_actual import LocalOnlyNLIBackend
from egis_soc.w6_profiling import _tree_rss

ROOT=Path(__file__).resolve().parents[1]
SOURCES=('src/egis_soc/pds01/natural_claim_adapter_v1.py',
    'src/egis_soc/pds01/hybrid_nca_candidate_v1.py','scripts/nca_benchmark_v1.py',
    'scripts/nca_actual_pipeline_v1.py','scripts/nca_pds01_regression_v1.py',
    'tests/test_natural_claim_adapter_v1.py')
ARMS=('original_v0','nli_v2','frozen_v3','deterministic_rules','nca_rules','nca_hybrid')


def sha(raw): return hashlib.sha256(raw).hexdigest()


def write(path, value):
    with Path(path).open('x',encoding='utf-8',newline='\n') as f:
        json.dump(value,f,ensure_ascii=False,sort_keys=True,indent=2)
        f.write('\n')


def source_pins(): return {n:sha((ROOT/n).read_bytes()) for n in SOURCES}


def verify_lock(lock):
    if lock['source_sha256'] != source_pins(): raise ValueError('NCA_CANDIDATE_DRIFT')
    release=json.loads((ROOT/'configs/engineering-release-2026-12-02.json').read_bytes())
    if any(sha((ROOT/n).read_bytes())!=h for n,h in release['file_sha256'].items()):
        raise ValueError('ENGINEERING_RELEASE_DRIFT')


def event(parent,index=1,**fields):
    return dict(evidence_id=f'{parent}-E{index}',incident_id=parent,tenant_id='NCA-SYN',
        source_ref=f'synthetic:{parent}:{index}',timestamp_utc=f'2026-10-03T10:0{index}:00+00:00',
        provider='Microsoft-Windows-Sysmon',channel='Synthetic',event_id=1,
        event_record_id=str(index),host='LAB-CHECK',event_data=fields)


def corpus():
    """Independent authored engineering references, NOT independent human gold."""
    rows=[]
    def add(parent,text,events,label,kind,reference):
        rows.append(dict(pair_id=f'NCA-CHECK-{len(rows)+1:03d}',parent_lineage=parent,
            partition='fixed_check',claim=text,events=events,label=label,claim_type=kind,
            semantic_reference=reference,reference_provenance='AI_AUTHORED_ENGINEERING_NOT_GOLD'))
    for i,(field,value,other) in enumerate((
        ('Image','audit.exe','wrong.exe'),('User','river','brook'),
        ('DestinationIp','192.0.2.17','192.0.2.18'),('TargetFilename','C:/audit.txt','C:/other.txt'),
        ('Outcome','failure','success'),('ProcessId','711','712'),
        ('QueryName','example.test','other.test'),('TargetObject','HKCU/Software/A','HKCU/Software/B'))):
        parent=f'NCA-FIELD-{i}';e=event(parent,**{field:value})
        for form in range(3):
            v=value if form==0 else other
            core=f'Event 1 on host LAB-CHECK recorded {field} as {v}.'
            text=(f'Record {e["evidence_id"]} from {e["source_ref"]}: '+core) if form==1 else core
            ref={'constraints':{'host':'LAB-CHECK','event_id':'1',field:v},'predicate':'observed'}
            if form==1: ref['constraints'].update(evidence_id=e['evidence_id'],source_ref=e['source_ref'])
            add(parent,text,[e],('supported','contradicted','insufficient')[form],'field_'+field,ref)
    frames=(
        ('process',1,'Process audit.exe started on host LAB-CHECK.',{'Image':'audit.exe'},'process_creation'),
        ('authentication',4624,'Account river successfully logged on to host LAB-CHECK.',{'TargetUserName':'river'},'logon_success'),
        ('authentication_failure',4625,'User river failed to log on to host LAB-CHECK.',{'TargetUserName':'river'},'logon_failure'),
        ('network',3,'Process audit.exe connected to 192.0.2.17 on host LAB-CHECK.',{'Image':'audit.exe','DestinationIp':'192.0.2.17'},'network_connection'),
        ('dns',22,'Process audit.exe queried DNS name example.test on host LAB-CHECK.',{'Image':'audit.exe','QueryName':'example.test'},'dns_query'),
        ('file',11,'Process audit.exe created file C:/audit.txt on host LAB-CHECK.',{'Image':'audit.exe','TargetFilename':'C:/audit.txt'},'file_creation'),
        ('registry',13,'Process audit.exe set registry value HKCU/Software/A on host LAB-CHECK.',{'Image':'audit.exe','TargetObject':'HKCU/Software/A'},'registry_value_set'))
    for i,(kind,code,text,fields,predicate) in enumerate(frames):
        parent=f'NCA-SEMANTIC-{i}';e=event(parent,**fields);e['event_id']=code
        if code>4000: e['provider']='Microsoft-Windows-Security-Auditing'
        for form in range(3):
            changed=json.loads(json.dumps(e));claim=text
            if form: changed['host']='LAB-OTHER'
            if form==1: claim=f'Record {e["evidence_id"]} from {e["source_ref"]}: '+text
            ref={'constraints':{'host':'LAB-CHECK',**fields,'event_semantics':predicate},'predicate':predicate}
            if form==1: ref['constraints'].update(evidence_id=e['evidence_id'],source_ref=e['source_ref'])
            add(parent,claim,[changed],('supported','contradicted','insufficient')[form],kind,ref)
    parent='NCA-TEMPORAL';a,b=event(parent),event(parent,2)
    for order,ev,label in [('before',[a,b],'supported'),('after',[a,b],'contradicted'),('before',[a],'insufficient')]:
        add(parent,f'Record {a["evidence_id"]} occurred {order} record {b["evidence_id"]}.',ev,label,'temporal',
            {'temporal_order':[a['evidence_id'],order,b['evidence_id']]})
    challenges=(
        ('No process executed on host LAB-CHECK.','contradicted','negation'),
        ('Every process on host LAB-CHECK is audit.exe.','insufficient','universal'),
        ('Process audit.exe may have executed on host LAB-CHECK.','insufficient','modality'),
        ('Process audit.exe successfully exfiltrated data.','insufficient','causal'),
        ('It executed on host LAB-CHECK.','insufficient','ambiguous'),
        ('Exactly three processes executed on host LAB-CHECK.','insufficient','numeric'),
        ('The attacker controlled the host.','insufficient','out_of_schema'),
        ('No successful logon occurred.','insufficient','missing_telemetry'),
        ('Process audit.exe executed before authentication on host LAB-CHECK.','insufficient','unresolved_temporal'),
        ('Event 1 on host LAB-CHECK recorded Image as audit.exe; it caused compromise.','insufficient','partial'),
        ('Event 1 on host LAB-CHECK recorded Image as audit.exe and Event 1 on host LAB-CHECK recorded User as river.','supported','compound_llm'),
        ('Event 1 on host LAB-CHECK recorded Image as audit.exe; Event 1 on host LAB-CHECK recorded User as river.','supported','compound_deterministic'),
    )
    for i,(text,label,kind) in enumerate(challenges):
        # Two independently authored source cases per form; lineage stays within check.
        for variant in range(2):
            parent=f'NCA-CHALLENGE-{i}-{variant}';e=event(parent,Image='audit.exe',User='river')
            ref={'whole_claim_meaning':text,'unsupported_or_complex':True}
            if kind.startswith('compound'):
                ref={'compound_constraints':[{'host':'LAB-CHECK','event_id':'1','Image':'audit.exe'},
                    {'host':'LAB-CHECK','event_id':'1','User':'river'}]}
            if variant: e['event_data']['Extra']='unrelated observation'
            add(parent,text,[e],label,kind,ref)
    return rows


def request_from_case(row):
    events=tuple(row['events']);e=events[0]
    data=DevelopmentData(e['incident_id'],e['tenant_id'],'train','SYNTHETIC','synthetic',None,events)
    ids=tuple(x['evidence_id'] for x in events)
    pair=NLIPair(row['pair_id'],data.incident_id,data.tenant_id,row['claim'],ids)
    return VerifierInput.from_synthetic_data(data,pair,citation_ids=ids)


class RecordingNLI:
    def __init__(self,backend):
        self.backend=backend;self.tokenizer=backend.tokenizer;self.cache={};self.records=[]

    def score(self,premise,hypothesis):
        key=(premise,hypothesis)
        if key not in self.cache:
            started=time.perf_counter_ns()
            before=self.tokenizer(premise,hypothesis,truncation=False)
            after=self.tokenizer(premise,hypothesis,truncation=True,max_length=512,
                                 return_offsets_mapping=True)
            logits,truncated=self.backend.score(premise,hypothesis)
            self.cache[key]=(logits,truncated)
            # Actual sequence offsets, not string-prefix guesses about token truncation.
            coverage={name:max((end for (start,end),seq in zip(after['offset_mapping'],after.sequence_ids())
                if seq==index),default=0) for index,name in enumerate(('premise','hypothesis'))}
            self.records.append(dict(premise_sha256=sha(premise.encode()),claim_sha256=sha(hypothesis.encode()),
                tokens_before=len(before['input_ids']),tokens_after=len(after['input_ids']),
                truncated=truncated,retained_character_end=coverage,
                premise_chars=len(premise),hypothesis_chars=len(hypothesis),logits=list(logits),
                score_ns=time.perf_counter_ns()-started))
        return self.cache[key]


class RecordingAdapter(NaturalClaimAdapter):
    """Reuse the exact primary extraction in synthetic ablations, not a new draw."""
    def __init__(self,extractor):
        super().__init__(extractor)
        self.cache={}

    def extract(self,claim_id,text):
        key=(claim_id,text)
        if key not in self.cache:
            self.cache[key]=super().extract(claim_id,text)
        return self.cache[key]


def attempt(out,elapsed):
    return baseline._safe_attempt(out.prediction,review=out.review_required,
        reason=out.decision_reason,latency_ns=elapsed,
        rule_applicable=any(t.outcome!='not_applicable' for t in out.rule_trace[1:]) if out.arm!='V2' else None,
        scores=dict(out.nli_scores) if out.nli_scores else None)


def evaluate(request,backend,adapter):
    nli=(AcceptedDevelopmentV2(backend) if request.data.source_dataset=='PDS-01' else DevelopmentV2(backend))
    full=NCARules(adapter);det=NCARules()
    arms={}
    started=time.perf_counter_ns();v0=SyntheticV0Rules().evaluate(request)
    arms['original_v0']=attempt(v0,time.perf_counter_ns()-started)
    started=time.perf_counter_ns();v2,v3=Verifier(nli,rules=RemediatedFieldRules({})).compare(request)
    elapsed=time.perf_counter_ns()-started
    arms['nli_v2']=attempt(v2,elapsed);arms['frozen_v3']=attempt(v3,elapsed)
    for name,rules in [('deterministic_rules',det),('nca_rules',full)]:
        started=time.perf_counter_ns();out=rules.evaluate(request)
        arms[name]=attempt(out,time.perf_counter_ns()-started)
    started=time.perf_counter_ns();same,hybrid=NCAVerifier(nli,rules=full).compare(request)
    arms['nca_hybrid']=attempt(hybrid,time.perf_counter_ns()-started)
    if dict(same.nli_scores)!=dict(v2.nli_scores): raise ValueError('MATCHED_LOGITS_CHANGED')
    extraction=full.extraction(request)
    premise='\n---\n'.join(e.text for e in request.evidence)
    audit=next(r for r in backend.records if r['premise_sha256']==sha(premise.encode())
               and r['claim_sha256']==sha(request.pair.claim.encode()))
    retained=premise[:audit['retained_character_end']['premise']]
    budget_components=[]
    for p in extraction.propositions:
        for name,value in p.constraints:
            budget_components.append({'name':name,'value_present_in_original_premise':value in premise,
                'value_present_in_retained_premise':value in retained,
                'note':'Lexical visibility audit, not factual or semantic support'})
    return dict(pair_id=request.pair.pair_id,claim_sha256=sha(request.pair.claim.encode()),
        ordered_evidence_sha256=sha(json.dumps(list(request.pair.evidence_ids)).encode()),
        arms=arms,extraction=extraction.record,coverage=full.coverage.get(request.pair.pair_id,[]),
        nli_truncated=v2.truncated,matched_nli=True,nli_input_audit=audit,
        component_budget_visibility=budget_components)


def metrics(rows,arms=ARMS):
    result={}
    for arm in arms:
        value=baseline._metrics(rows,arm)
        applicable=[r['arms'][arm].get('rule_applicable') for r in rows]
        value['rule_applicability_n']=sum(x is True for x in applicable)
        value['rule_applicability_rate']=sum(x is True for x in applicable)/len(rows) if arm!='nli_v2' else None
        value['review_n']=sum(r['arms'][arm]['review_required'] for r in rows)
        result[arm]=value
    return result


def adapter_quality(rows):
    statuses=Counter(r['extraction']['status'] for r in rows)
    methods=Counter(r['extraction']['method'] for r in rows)
    return dict(total=len(rows),statuses=dict(statuses),methods=dict(methods),
        extracted_n=sum(bool(r['extraction']['propositions']) for r in rows),
        extraction_failure_n=statuses.get('EXTRACTION_FAILED',0),
        invalid_extraction_n=statuses.get('INVALID_SCHEMA',0),
        partial_n=statuses.get('VALID_PARTIAL',0),
        semantic_mismatch_n=statuses.get('SEMANTIC_MISMATCH',0),
        latency_ns_p50=baseline._percentile([r['extraction']['latency_ns'] for r in rows],.5),
        latency_ns_p95=baseline._percentile([r['extraction']['latency_ns'] for r in rows],.95),
        semantic_preservation_ground_truth='SEPARATE_ENGINEERING_REFERENCES_OR_NA_NOT_VALIDATOR_FLAGS')


def reference_assessment(row,reference):
    """Compare extracted content against pre-inference author references."""
    props=row['extraction']['propositions']
    equivalents=False
    if 'constraints' in reference:
        equivalents=(len(props)==1 and dict(props[0]['constraints'])==reference['constraints']
                     and props[0]['predicate']==reference['predicate'])
    elif 'compound_constraints' in reference:
        equivalents=[dict(p['constraints']) for p in props]==reference['compound_constraints']
    elif 'temporal_order' in reference:
        equivalents=len(props)==1 and list(props[0]['temporal_order'] or [])==reference['temporal_order']
    full=row['extraction']['status']=='VALID_FULL'
    return dict(reference_equivalent=equivalents,accepted_full=full,
        false_full_semantic_acceptance=full and not equivalents,
        note='AI_AUTHORED_ENGINEERING_REFERENCE_NOT_INDEPENDENT_GOLD')


def run(output):
    output.mkdir(exist_ok=False)
    cases=corpus()
    write(output/'cases.json',cases)
    lock=dict(source_sha256=source_pins(),cases_sha256=sha((output/'cases.json').read_bytes()),
        release_manifest_sha256=sha((ROOT/'configs/engineering-release-2026-12-02.json').read_bytes()),
        nli_weight_sha256=baseline.NLI_WEIGHT_SHA256,
        generation_config=CONFIG.record,extraction_system=SYSTEM,extraction_schema=SCHEMA,
        representation='UNCHANGED_W3_PASSAGE_ORIGINAL_CLAIM',thresholds=[.60,.15],
        missing_policy='ABORT_NO_COMPLETED_METRICS_ON_INFERENCE_EXCEPTION',
        reference_status='AI_AUTHORED_ENGINEERING_NOT_GOLD',partitions={'debug':'tests/test_natural_claim_adapter_v1.py','fixed_check':len(cases)},
        lineage_policy='ALL_VARIANTS_OF_PARENT_IN_FIXED_CHECK_NO_PDS_TUNING')
    write(output/'lock.json',lock);verify_lock(lock);baseline._preflight_model_cache()
    for name in SOURCES:
        destination=output/'source-snapshot'/name
        destination.parent.mkdir(parents=True,exist_ok=True)
        with destination.open('xb') as f: f.write((ROOT/name).read_bytes())
    backend=RecordingNLI(LocalOnlyNLIBackend());adapter=RecordingAdapter(LocalExtractor())
    rows=[]
    for index,case in enumerate(cases):
        row=evaluate(request_from_case(case),backend,adapter)
        row.update(label=case['label'],claim_type=case['claim_type'],parent_lineage=case['parent_lineage'])
        row['semantic_assessment']=reference_assessment(row,case['semantic_reference'])
        rows.append(row)
        write(output/f'pair-{index+1:03d}.json',row)
        print(json.dumps({'completed':index+1,'total':len(cases),'method':row['extraction']['method']}),flush=True)
    # Explicit unsafe diagnostic: drop unparsed semicolon clauses in the RULE
    # proof only. NLI still sees exactly the original whole claim and evidence.
    # This deliberately invalid surrogate certificate is confined to this corpus.
    class UnsafeDiagnosticRules(NCARules):
        def evaluate(self,request):
            if request.data.source_dataset!='synthetic':
                raise ValueError('UNSAFE_ABLATION_SYNTHETIC_ONLY')
            shortened=request.pair.claim.split('; ')[0]
            altered=replace(request,pair=replace(request.pair,claim=shortened))
            return replace(super().evaluate(altered),request=request)
    unsafe=[]
    for case in cases:
        request=request_from_case(case)
        out=NCAVerifier(DevelopmentV2(backend),rules=UnsafeDiagnosticRules(adapter)).predict(request)
        unsafe.append({'pair_id':case['pair_id'],'label':case['label'],
            'arms':{'unsafe_semantic_checks_removed':attempt(out,0)}})
    result=dict(population_n=len(rows),excluded_n=0,classification='AUTHORED_ENGINEERING_NOT_GOLD',
        metrics=metrics(rows),adapter_quality=adapter_quality(rows),cases=rows,nli=backend.records,
        semantic_reference_assessments={'equivalent_n':sum(r['semantic_assessment']['reference_equivalent'] for r in rows),
            'false_full_n':sum(r['semantic_assessment']['false_full_semantic_acceptance'] for r in rows)},
        unsafe_synthetic_only_ablation=metrics(unsafe,('unsafe_semantic_checks_removed',)),
        unsafe_synthetic_only_cases=unsafe,
        unsafe_ablation_scope='Drops semicolon tail from rule certificate only; full adapter otherwise, original NLI input unchanged',
        resource={'process_tree_rss_bytes_point':_tree_rss(),'scope':'Python tree only; separate Ollama service excluded'},
        errors=dict(Counter(r['arms']['nca_hybrid']['decision_reason'] for r in rows)))
    write(output/'result.json',result)
    verify_lock(lock)
    write(output/'manifest.json',{'file_sha256':{
        p.relative_to(output).as_posix():sha(p.read_bytes()) for p in output.rglob('*') if p.is_file()},
        'lock_sha256':sha((output/'lock.json').read_bytes()),
        'result_sha256':sha((output/'result.json').read_bytes()),'cases_sha256':lock['cases_sha256']})
    print(json.dumps({'status':'PASS','population':len(rows),'metrics':result['metrics']}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    run(p.parse_args().output)
