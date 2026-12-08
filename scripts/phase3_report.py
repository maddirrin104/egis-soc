"""Post-seal semantic diagnostics and attribution tables; no inference or tuning."""
from collections import Counter
import json
from pathlib import Path

from nca_benchmark_v1 import write,metrics
from v4_research import sha

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')


def fmt(x):return 'NA' if x is None else f'{x:.6f}'


def main():
    result=json.loads((ROOT/'experiments/phase3_model_results_20261203.json').read_bytes())
    folder=PRIVATE/'phase3-run-20261203-01';dataset=PRIVATE/'phase3-fresh-20261203-01'
    if sha(folder/'manifest.json')!=result['archive_manifest_sha256']:raise ValueError('archive_manifest_drift')
    audit=json.loads((ROOT/'experiments/phase3_reference_audit_20261203.json').read_bytes())
    allowed=set(audit['fresh48_opaque_pointer_free_ids'])
    refs={r['pair_id']:r for r in json.loads((dataset/'cases.json').read_bytes())};rows={};details={}
    for model in ('current','deberta','modernbert','qwen','rules'):
        path=folder/model;m=json.loads((path/'manifest.json').read_bytes())
        if any(sha(path/n)!=h for n,h in m['files_sha256'].items()):raise ValueError('worker_drift')
        for pair in sorted(path.glob('pair-*.json')):
            r=json.loads(pair.read_bytes());pid=r['pair_id'];details.setdefault(pid,{}).update(r['arms'])
            rows.setdefault(pid,{'pair_id':pid,'label':refs[pid]['reference'],'arms':{}})
            for arm,v in r['arms'].items():rows[pid]['arms'][arm]={'prediction':v['verdict'],'review_required':v['analyst_review_required'],'latency_ns':v['latency_ns']}
    pointer_rows=[r for pid,r in rows.items() if pid in allowed]
    names=tuple(next(iter(rows.values()))['arms'])
    pointer_metrics=metrics(pointer_rows,names)
    errors={}
    for arm in names:
        errors[arm]={'by_kind':{},'reason_counts':dict(Counter(v[arm]['reason'] for v in details.values())),
           'false_support_ids':[pid for pid,r in rows.items() if r['label']!='supported' and r['arms'][arm]['prediction']=='supported'],
           'false_contradiction_ids':[pid for pid,r in rows.items() if r['label']!='contradicted' and r['arms'][arm]['prediction']=='contradicted']}
        for kind in sorted({r['kind'] for r in refs.values()}):
            ids=[pid for pid in rows if refs[pid]['kind']==kind]
            errors[arm]['by_kind'][kind]={'n':len(ids),'errors':sum(rows[pid]['label']!=rows[pid]['arms'][arm]['prediction'] for pid in ids)}
    analysis={'scope':'POST_SEAL_DEVELOPMENT_DIAGNOSTICS_NOT_GOLD_NOT_CONFIRMATORY',
       'primary_result_sha256':sha(ROOT/'experiments/phase3_model_results_20261203.json'),
       'pointer_free_visibility_subset':{'n':len(pointer_rows),'class_counts':dict(Counter(r['label'] for r in pointer_rows)),
         'metrics':pointer_metrics,'warning':'Declared after initial label-free workers,before aggregate scores;visibility diagnostic,not independent/preregistered primary endpoint'},
       'errors':errors,'human_semantic_reference_qualification':False,'method_adoption_approved':False}
    write(ROOT/'experiments/phase3_selection_analysis_20261203.json',analysis)
    text=['# Phase 3 — semantic verifier experiments and OOD execution status','',
       '**AI-authored source-contract development diagnostics, NOT_GOLD; no independent validation,calibration or official RQ3.**','',
       '## 1. Semantic benchmark validity','',
       '[Reference audit](../experiments/phase3_reference_audit_20261203.json) and [runtime probes](../experiments/phase3_semantic_preflight_20261203.json) establish software wiring/mechanical scope checks,not human semantic truth. Baseline C/E/N and alternative E/N/C mappings match their exact configs/cards;premise first. All3 basic wiring probes passed per NLI model. Three simple probes do not prove SOC accuracy.','',
       'Reference definitions:Supported requires the entire claim;Contradicted requires direct opposing same-entity/event evidence;missing facts,unobserved attack outcome,universal attribution or unresolved causality remain Insufficient. Multi-event claims use the joint cited population;no entailment voting over separately selected positive records. Raw source values/provenance stay immutable and incidents/tenants are checked before model execution.','',
       'Blind10:original immutable packet preserved;readable worksheet and blank completed copy supplied. Observed0/10 judgments at audit. Owner judgments are explicitly requested,not filled by the agent. [Review/acquisition action packet](proposals/d049-phase3-owner-actions-2026-12-03.md). A later completed copy must be revalidated;ten reviewed archived36 items cannot qualify the new48 references or independent gold.','',
       'Fresh48:16S/16C/16I,8 newly selected records,S03/S08,24 short +24 long,one PDS01_ALL lineage. Excludes known reviewed/fixed-RQ2/NCA/V4/Phase2 cited records/exact texts as documented in the preparation manifest;semantic/other historic exposure not exhaustively excluded. Repeated templates are correlated. S08 is a within-lineage check,not an independent validation split. No unused independent A validation/test population exists.','',
       'Important validity limitation:16/48 claims contain opaque IDs/source bindings absent from model-visible original/compact premises. Whole48 remains the locked denominator. A32-claim pointer-free visibility analysis was declared before aggregate scoring but after initial label-free inference;it is a descriptive diagnostic,not a preregistered independent endpoint or an excuse to suppress unfavorable cases. Source-contract consistency is not independently adjudicated semantic correctness.','',
       '## 2. Models / hardware / authorization','',
       '[Complete pinned model comparison,licenses,tokenizers,parameter/download sizes,resource estimates and official sources](model-cards/phase3-semantic-verifier-candidates-2026-12-03.md).32GB-class RAM,Ryzen8cores/16threads,no Torch CUDA;CPU FP32/eager/8threads,batch1,sequential models. ModernBERT checkpoint cap is2048—not architecture-default8192;the config,not the tokenizer sentinel,determines the bound. Qwen uses the existing exact4B GGUF digest,CPU16384 context/384 output;no new LLM download. Two alternatives were acquired under this Phase3 local-experiment task using safetensors-only allowlists and verified SHA/size.','',
       '## 3. Locked design and actual matched results','',
       'Locked candidate models,input strings,metric/missing-output contract and source/config hashes before scoring. Label-free workers recheck detached values against accepted source events. All candidate predictions are completed/sealed before references are opened for aggregate scoring. Per-model original/compact representations and same-weights ModernBERT512/2048 controls separate model-package,representation and context-budget effects.','',
       'Primary metrics below use guarded verdicts:truncated inputs abstain to Insufficient rather than claim full semantic support. Raw argmax diagnostics remain separately reported,including errors. All48 cases stay in every denominator;undefined precision is NA,not0. All references remain NOT_GOLD.','']
    for group in ('all','short','long','all_hf_inputs_fit'):
        subset=result['stratified_results'][group];text+=['### '+group,'',f'N={subset["n"]}; class counts={subset.get("class_counts",{})}.','']
        if not subset['metrics']:text+=['No qualifying inputs;metrics NA.',''];continue
        text+=['|Arm|Macro-F1|S recall|C recall|False support|False contradiction|Abstain|Truncated|Review|',
               '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for arm,s in subset['metrics'].items():
            text.append(f'|{arm}|{s["macro_f1"]:.6f}|{fmt(s["supported_recall"])}|{fmt(s["contradiction_recall"])}|{s["false_support_numerator"]}/{s["false_support_denominator"]}|{s["false_contradiction_n"]}/{s["false_contradiction_denominator"]}|{s["abstention_n"]}|{s["truncated_n"]}|{s["review_n"]}/{subset["n"]}|')
        text+=['']
    text+=['### Full48 per-class precision / recall / F1','',
           '|Arm|Supported P/R/F1|Contradicted P/R/F1|Insufficient P/R/F1|','|---|---|---|---|']
    for arm,s in result['stratified_results']['all']['metrics'].items():
        parts=[' / '.join(fmt(s['by_class'][label][key]) for key in ('precision','recall','f1')) for label in ('supported','contradicted','insufficient')]
        text.append('|'+arm+'|'+'|'.join(parts)+'|')
    text+=['','### Full48 raw diagnostic metrics — NOT safe verdicts','',
           '|Arm|Raw Macro-F1|Raw Supported recall|Raw false support|','|---|---:|---:|---:|']
    for arm,s in result['stratified_results']['all']['raw_diagnostic_metrics_not_safe_verdicts'].items():
        text.append(f'|{arm}|{s["macro_f1"]:.6f}|{fmt(s["supported_recall"])}|{s["false_support_numerator"]}/{s["false_support_denominator"]}|')
    text+=['','### Pointer-free visibility diagnostic','',
       f'N={len(pointer_rows)},class counts={analysis["pointer_free_visibility_subset"]["class_counts"]}. Complete metrics are in [selection analysis](../experiments/phase3_selection_analysis_20261203.json);all48 primary results remain above.','',
       '|Arm|Macro-F1|S recall|False support|','|---|---:|---:|---:|']
    for arm,s in pointer_metrics.items():text.append(f'|{arm}|{s["macro_f1"]:.6f}|{fmt(s["supported_recall"])}|{s["false_support_numerator"]}/{s["false_support_denominator"]}|')
    text+=['','## 4. Latency,peak memory,retention and failure reasons','',
       '|Model worker|Cases|Sampled scoped RSS peak GiB|HF constructor/LLM setup seconds|','|---|---:|---:|---:|']
    for name,p in result['profiles'].items():
        text.append(f'|{name}|{p["n"]}|{p["sampled_worker_and_scoped_service_rss_peak_bytes"]/2**30:.3f}|{p["cold_load_ns"]/1e9:.3f}|')
    text+=['','|Arm|p50 ms|p95 ms|Input tokens min–max|Mean token retention|','|---|---:|---:|---|---:|']
    for arm,s in result['stratified_results']['all']['metrics'].items():
        lengths=[n for n in s['token_lengths'] if n is not None];retained=[v for v in s['retained_premise_fractions'] if v is not None]
        text.append(f'|{arm}|{s["latency_ns_p50"]/1e6:.3f}|{s["latency_ns_p95"]/1e6:.3f}|{str(min(lengths))+"–"+str(max(lengths)) if lengths else "NA"}|{fmt(sum(retained)/len(retained)) if retained else "NA"}|')
    text+=['','Uncached per-call timings include binding/tokenization/interface work;LLM first forward includes lazy server model load while its constructor timing is metadata setup only. Model workers ran sequentially but this is not an isolated production-machine benchmark.20ms sampled RSS sum covers worker plus scoped Ollama server/descendants,not system PSS;OS worker peak_wset is separately saved. Common worker/runtime/source-data memory—including Torch in the rule worker—is not intrinsic model-weight RAM.','',
       'Token retention is mechanical model-premise retention,not annotated supporting-span recall. Original omits top-level identity/time metadata;compact adds five contextual fields and retains event_data,but full provenance remains in sidecars. Original/compact differences cannot be attributed solely to compression. All-HF-fit comparisons reduce truncation confounding;ModernBERT512/2048 compares the same weights and input strings. Qwen differs in task prompt/structured contract as well as model architecture,so it is a model-package effect,not pure architecture causality.','',
       'All semantic-only decisions require analyst review. Confidence softmax/self-report is uncalibrated;no valid reviewed independent calibration set exists and no threshold was tuned. Semantic Insufficient and operational abstention are separate outputs;guarded truncation/invalid citations explicitly abstain. No analyst workload reduction is claimed. Error counts by claim type and exact reason/false-support/false-contradiction IDs are preserved in the selection analysis without source text.','',
       'V1 archival limitation:Qwen archives the normalized validated verdict,confidence,citations,usage and backend route reason—not the raw HTTP response or model-authored rationale. Route-reason counts are not LLM explanations. Invalid schema/citation responses therefore cannot be retrospectively analyzed from their raw text. No raw rationale or server-internal load/eval timing is fabricated;future versions should privately retain bounded raw responses before validation. Qwen token lengths are API-reported prompt usage plus conservative pre-call byte-BPE budget proof,not an independently replayed tokenizer offset trace.','',
       '## 5. Security,selection and V5 status','',
       '[Backend](../src/egis_soc/pds01/semantic_verifier_v1.py) enforces exact revisions,whole-request scope/evidence/provenance checks and representation re-computation. Qwen sees only supplied data,escaped role delimiters,source-only instructions,no tools;strict schema/finite confidence/exact record-bound quotes and IDs are checked. Citation validity is not semantic support. [Two actual untrusted-telemetry contract probes](../experiments/phase3_llm_injection_contract_20261203.json) abstained/reviewed;not a defense-immunity or research benchmark claim.','',
       'Model selection must consider false support,Supported/Contradicted recall,false contradictions,retention,abstention,latency and memory rather than Macro-F1 alone. Any recommendation from these AI references is provisional development guidance,not validated adoption. V5 design/adoption is conditional on suitable semantic evidence and calibration/reference readiness;do not implement/promote another fusion round merely to obtain a positive score. Final decision/status is recorded in the handoff/decision log after these tables are reviewed.','',
       '## 6. AIT and OOD execution','',
       'No owner acquisition/custody approval was supplied at the last review. Existing same-day official AIT metadata and unchanged script pin are reused,not screened again. No reserved payload download,extraction,admission,qualification,annotation or B model access. [Concrete decision-record procedure](proposals/d049-phase3-owner-actions-2026-12-03.md#d-047--create-a-real-decision-record-then-execute-only-its-approved-scope) is ready for the owner.','',
       'Official RQ3 NOT RUN:independent A test,B admission/lineage/overlap/privacy,source-first independent annotations/adjudication,method/config/split/calibration and custodian release are missing. PDS development is not unused A test. A prospective unused original Attack Range run with known operator/run/template/sensor/boundary provenance is a candidate source for A—not a verified existing independent test. Owner/custodian must identify actual unused runs and evidence before any eligibility claim.','',
       'The existing [OOD inference/seal/scoring runner](../scripts/v4_ood_execute.py) is unchanged and does not automatically dispatch the newly selected semantic backends/V5. That future adapter/method delta must be implemented/pinned/reviewed before selected-model official execution;this is a technical readiness item as well as missing data/approval gates,not an assertion that the whole runner is ready. No A/B performance degradation or robustness advantage is fabricated. Existing E-OOD-01 remains a bounded proposed alternative,not original confirmatory RQ3;needs actual admitted comparable data/annotation contract and explicit owner approval,otherwise A-to-B drop=NA.','',
       '## 7. Reproduction and integrity','',
       f'Private lock SHA256 `{result["lock_sha256"]}`,prediction-seal SHA256 `{result["prediction_seal_sha256"]}`,archive manifest `{result["archive_manifest_sha256"]}`. [Full metrics/profile export](../experiments/phase3_model_results_20261203.json). Source snapshots/models/dataset pinned before scoring;no post-score candidate edits,source relabeling,frozen full50 optimization or B access.','',
       'Exact commands,final tests/release/integrity receipt and final owner/V5 statuses are recorded in the newest [handoff](context/HANDOFF.md). No Git staging/commit/reset/stash/checkout/merge/publication or live SIEM connection.']
    target=ROOT/'docs/phase3-semantic-model-results-2026-12-03.md'
    with target.open('x',encoding='utf-8') as f:f.write('\n'.join(text)+'\n')
    print('PASS rendered model/representation/context-budget diagnostics; no adoption approval')


if __name__=='__main__':main()
