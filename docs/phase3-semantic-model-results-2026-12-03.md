# Phase 3 — semantic verifier experiments and OOD execution status

**AI-authored source-contract development diagnostics, NOT_GOLD; no independent validation,calibration or official RQ3.**

## 1. Semantic benchmark validity

[Reference audit](../experiments/phase3_reference_audit_20261203.json) and [runtime probes](../experiments/phase3_semantic_preflight_20261203.json) establish software wiring/mechanical scope checks,not human semantic truth. Baseline C/E/N and alternative E/N/C mappings match their exact configs/cards;premise first. All3 basic wiring probes passed per NLI model. Three simple probes do not prove SOC accuracy.

Reference definitions:Supported requires the entire claim;Contradicted requires direct opposing same-entity/event evidence;missing facts,unobserved attack outcome,universal attribution or unresolved causality remain Insufficient. Multi-event claims use the joint cited population;no entailment voting over separately selected positive records. Raw source values/provenance stay immutable and incidents/tenants are checked before model execution.

Blind10:original immutable packet preserved;readable worksheet and blank completed copy supplied. Observed0/10 judgments at audit. Owner judgments are explicitly requested,not filled by the agent. [Review/acquisition action packet](proposals/d049-phase3-owner-actions-2026-12-03.md). A later completed copy must be revalidated;ten reviewed archived36 items cannot qualify the new48 references or independent gold.

Fresh48:16S/16C/16I,8 newly selected records,S03/S08,24 short +24 long,one PDS01_ALL lineage. Excludes known reviewed/fixed-RQ2/NCA/V4/Phase2 cited records/exact texts as documented in the preparation manifest;semantic/other historic exposure not exhaustively excluded. Repeated templates are correlated. S08 is a within-lineage check,not an independent validation split. No unused independent A validation/test population exists.

Important validity limitation:16/48 claims contain opaque IDs/source bindings absent from model-visible original/compact premises. Whole48 remains the locked denominator. A32-claim pointer-free visibility analysis was declared before aggregate scoring but after initial label-free inference;it is a descriptive diagnostic,not a preregistered independent endpoint or an excuse to suppress unfavorable cases. Source-contract consistency is not independently adjudicated semantic correctness.

## 2. Models / hardware / authorization

[Complete pinned model comparison,licenses,tokenizers,parameter/download sizes,resource estimates and official sources](model-cards/phase3-semantic-verifier-candidates-2026-12-03.md).32GB-class RAM,Ryzen8cores/16threads,no Torch CUDA;CPU FP32/eager/8threads,batch1,sequential models. ModernBERT checkpoint cap is2048—not architecture-default8192;the config,not the tokenizer sentinel,determines the bound. Qwen uses the existing exact4B GGUF digest,CPU16384 context/384 output;no new LLM download. Two alternatives were acquired under this Phase3 local-experiment task using safetensors-only allowlists and verified SHA/size.

## 3. Locked design and actual matched results

Locked candidate models,input strings,metric/missing-output contract and source/config hashes before scoring. Label-free workers recheck detached values against accepted source events. All candidate predictions are completed/sealed before references are opened for aggregate scoring. Per-model original/compact representations and same-weights ModernBERT512/2048 controls separate model-package,representation and context-budget effects.

Primary metrics below use guarded verdicts:truncated inputs abstain to Insufficient rather than claim full semantic support. Raw argmax diagnostics remain separately reported,including errors. All48 cases stay in every denominator;undefined precision is NA,not0. All references remain NOT_GOLD.

### all

N=48; class counts={'contradicted': 16, 'insufficient': 16, 'supported': 16}.

|Arm|Macro-F1|S recall|C recall|False support|False contradiction|Abstain|Truncated|Review|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Rule_only|0.666667|0.500000|0.500000|0/32|0/32|32|0|32/48|
|current_512_compact|0.266667|0.000000|0.500000|0/32|16/32|24|24|48/48|
|current_512_original|0.308874|0.062500|0.437500|0/32|16/32|20|20|48/48|
|deberta_512_compact|0.441401|0.375000|0.187500|3/32|4/32|24|24|48/48|
|deberta_512_original|0.460086|0.562500|0.250000|3/32|9/32|18|18|48/48|
|modernbert_2048_compact|0.522222|0.500000|0.500000|0/32|8/32|0|0|48/48|
|modernbert_2048_original|0.506716|0.500000|0.375000|2/32|6/32|0|0|48/48|
|modernbert_512_compact|0.383791|0.250000|0.250000|0/32|5/32|24|24|48/48|
|modernbert_512_original|0.374298|0.375000|0.125000|2/32|5/32|20|20|48/48|
|qwen_16384_compact|0.454292|0.375000|0.312500|2/32|5/32|30|0|48/48|
|qwen_16384_original|0.414158|0.375000|0.250000|2/32|6/32|30|0|48/48|

### short

N=24; class counts={'contradicted': 8, 'insufficient': 8, 'supported': 8}.

|Arm|Macro-F1|S recall|C recall|False support|False contradiction|Abstain|Truncated|Review|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Rule_only|0.666667|0.500000|0.500000|0/16|0/16|16|0|16/24|
|current_512_compact|0.166667|0.000000|1.000000|0/16|16/16|0|0|24/24|
|current_512_original|0.413580|0.125000|0.875000|0/16|12/16|0|0|24/24|
|deberta_512_compact|0.618627|0.750000|0.375000|3/16|4/16|0|0|24/24|
|deberta_512_original|0.500251|0.750000|0.375000|3/16|7/16|0|0|24/24|
|modernbert_2048_compact|0.484348|0.500000|0.500000|0/16|5/16|0|0|24/24|
|modernbert_2048_original|0.384628|0.500000|0.250000|2/16|5/16|0|0|24/24|
|modernbert_512_compact|0.484348|0.500000|0.500000|0/16|5/16|0|0|24/24|
|modernbert_512_original|0.384628|0.500000|0.250000|2/16|5/16|0|0|24/24|
|qwen_16384_compact|0.375758|0.250000|0.375000|1/16|4/16|14|0|24/24|
|qwen_16384_original|0.426984|0.375000|0.375000|1/16|4/16|13|0|24/24|

### long

N=24; class counts={'contradicted': 8, 'insufficient': 8, 'supported': 8}.

|Arm|Macro-F1|S recall|C recall|False support|False contradiction|Abstain|Truncated|Review|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Rule_only|0.666667|0.500000|0.500000|0/16|0/16|16|0|16/24|
|current_512_compact|0.166667|0.000000|0.000000|0/16|0/16|24|24|24/24|
|current_512_original|0.142857|0.000000|0.000000|0/16|4/16|20|20|24/24|
|deberta_512_compact|0.166667|0.000000|0.000000|0/16|0/16|24|24|24/24|
|deberta_512_original|0.396270|0.375000|0.125000|0/16|2/16|18|18|24/24|
|modernbert_2048_compact|0.558730|0.500000|0.500000|0/16|3/16|0|0|24/24|
|modernbert_2048_original|0.630249|0.500000|0.500000|0/16|1/16|0|0|24/24|
|modernbert_512_compact|0.166667|0.000000|0.000000|0/16|0/16|24|24|24/24|
|modernbert_512_original|0.311111|0.250000|0.000000|0/16|0/16|20|20|24/24|
|qwen_16384_compact|0.520785|0.500000|0.250000|1/16|1/16|16|0|24/24|
|qwen_16384_original|0.387273|0.375000|0.125000|1/16|2/16|17|0|24/24|

### all_hf_inputs_fit

N=24; class counts={'contradicted': 8, 'insufficient': 8, 'supported': 8}.

|Arm|Macro-F1|S recall|C recall|False support|False contradiction|Abstain|Truncated|Review|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Rule_only|0.666667|0.500000|0.500000|0/16|0/16|16|0|16/24|
|current_512_compact|0.166667|0.000000|1.000000|0/16|16/16|0|0|24/24|
|current_512_original|0.413580|0.125000|0.875000|0/16|12/16|0|0|24/24|
|deberta_512_compact|0.618627|0.750000|0.375000|3/16|4/16|0|0|24/24|
|deberta_512_original|0.500251|0.750000|0.375000|3/16|7/16|0|0|24/24|
|modernbert_2048_compact|0.484348|0.500000|0.500000|0/16|5/16|0|0|24/24|
|modernbert_2048_original|0.384628|0.500000|0.250000|2/16|5/16|0|0|24/24|
|modernbert_512_compact|0.484348|0.500000|0.500000|0/16|5/16|0|0|24/24|
|modernbert_512_original|0.384628|0.500000|0.250000|2/16|5/16|0|0|24/24|
|qwen_16384_compact|0.375758|0.250000|0.375000|1/16|4/16|14|0|24/24|
|qwen_16384_original|0.426984|0.375000|0.375000|1/16|4/16|13|0|24/24|

### Full48 per-class precision / recall / F1

|Arm|Supported P/R/F1|Contradicted P/R/F1|Insufficient P/R/F1|
|---|---|---|---|
|Rule_only|1.000000 / 0.500000 / 0.666667|1.000000 / 0.500000 / 0.666667|0.500000 / 1.000000 / 0.666667|
|current_512_compact|NA / 0.000000 / 0.000000|0.333333 / 0.500000 / 0.400000|0.333333 / 0.500000 / 0.400000|
|current_512_original|1.000000 / 0.062500 / 0.117647|0.304348 / 0.437500 / 0.358974|0.375000 / 0.562500 / 0.450000|
|deberta_512_compact|0.666667 / 0.375000 / 0.480000|0.428571 / 0.187500 / 0.260870|0.437500 / 0.875000 / 0.583333|
|deberta_512_original|0.750000 / 0.562500 / 0.642857|0.307692 / 0.250000 / 0.275862|0.391304 / 0.562500 / 0.461538|
|modernbert_2048_compact|1.000000 / 0.500000 / 0.666667|0.500000 / 0.500000 / 0.500000|0.333333 / 0.500000 / 0.400000|
|modernbert_2048_original|0.800000 / 0.500000 / 0.615385|0.500000 / 0.375000 / 0.428571|0.384615 / 0.625000 / 0.476190|
|modernbert_512_compact|1.000000 / 0.250000 / 0.400000|0.444444 / 0.250000 / 0.320000|0.314286 / 0.687500 / 0.431373|
|modernbert_512_original|0.750000 / 0.375000 / 0.500000|0.285714 / 0.125000 / 0.173913|0.333333 / 0.687500 / 0.448980|
|qwen_16384_compact|0.750000 / 0.375000 / 0.500000|0.500000 / 0.312500 / 0.384615|0.366667 / 0.687500 / 0.478261|
|qwen_16384_original|0.750000 / 0.375000 / 0.500000|0.400000 / 0.250000 / 0.307692|0.333333 / 0.625000 / 0.434783|

### Full48 raw diagnostic metrics — NOT safe verdicts

|Arm|Raw Macro-F1|Raw Supported recall|Raw false support|
|---|---:|---:|---:|
|Rule_only|0.666667|0.500000|0/32|
|current_512_compact|0.166667|0.000000|0/32|
|current_512_original|0.346488|0.125000|0/32|
|deberta_512_compact|0.536369|0.750000|6/32|
|deberta_512_original|0.516974|0.750000|6/32|
|modernbert_2048_compact|0.522222|0.500000|0/32|
|modernbert_2048_original|0.506716|0.500000|2/32|
|modernbert_512_compact|0.518519|0.500000|0/32|
|modernbert_512_original|0.488462|0.500000|2/32|
|qwen_16384_compact|0.454292|0.375000|2/32|
|qwen_16384_original|0.414158|0.375000|2/32|

### Pointer-free visibility diagnostic

N=32,class counts={'supported': 8, 'contradicted': 8, 'insufficient': 16}. Complete metrics are in [selection analysis](../experiments/phase3_selection_analysis_20261203.json);all48 primary results remain above.

|Arm|Macro-F1|S recall|False support|
|---|---:|---:|---:|
|current_512_compact|0.277778|0.000000|0/24|
|current_512_original|0.348531|0.125000|0/24|
|deberta_512_compact|0.483998|0.500000|3/24|
|deberta_512_original|0.470509|0.750000|3/24|
|modernbert_2048_compact|0.777778|1.000000|0/24|
|modernbert_2048_original|0.752707|1.000000|2/24|
|modernbert_512_compact|0.588609|0.500000|0/24|
|modernbert_512_original|0.561111|0.750000|2/24|
|qwen_16384_compact|0.531162|0.500000|2/24|
|qwen_16384_original|0.582701|0.750000|2/24|
|Rule_only|0.222222|0.000000|0/24|

## 4. Latency,peak memory,retention and failure reasons

|Model worker|Cases|Sampled scoped RSS peak GiB|HF constructor/LLM setup seconds|
|---|---:|---:|---:|
|current|48|0.857|14.962|
|deberta|48|1.398|14.298|
|modernbert|48|1.209|14.280|
|qwen|48|12.478|0.200|
|rules|48|0.276|0.000|

|Arm|p50 ms|p95 ms|Input tokens min–max|Mean token retention|
|---|---:|---:|---|---:|
|Rule_only|0.224|0.746|NA|NA|
|current_512_compact|509.630|604.522|204–1200|0.783589|
|current_512_original|427.782|621.509|147–998|0.837862|
|deberta_512_compact|1660.444|1763.526|203–1215|0.778830|
|deberta_512_original|1340.743|1814.900|132–920|0.860479|
|modernbert_2048_compact|1679.236|4286.010|198–1173|1.000000|
|modernbert_2048_original|1370.932|3427.099|145–981|1.000000|
|modernbert_512_compact|1512.309|1763.391|198–1173|0.790437|
|modernbert_512_original|1324.062|1727.442|145–981|0.842532|
|qwen_16384_compact|34164.502|51540.833|584–1842|1.000000|
|qwen_16384_original|31003.736|51254.698|535–1700|1.000000|

Uncached per-call timings include binding/tokenization/interface work;LLM first forward includes lazy server model load while its constructor timing is metadata setup only. Model workers ran sequentially but this is not an isolated production-machine benchmark.20ms sampled RSS sum covers worker plus scoped Ollama server/descendants,not system PSS;OS worker peak_wset is separately saved. Common worker/runtime/source-data memory—including Torch in the rule worker—is not intrinsic model-weight RAM.

Token retention is mechanical model-premise retention,not annotated supporting-span recall. Original omits top-level identity/time metadata;compact adds five contextual fields and retains event_data,but full provenance remains in sidecars. Original/compact differences cannot be attributed solely to compression. All-HF-fit comparisons reduce truncation confounding;ModernBERT512/2048 compares the same weights and input strings. Qwen differs in task prompt/structured contract as well as model architecture,so it is a model-package effect,not pure architecture causality.

All semantic-only decisions require analyst review. Confidence softmax/self-report is uncalibrated;no valid reviewed independent calibration set exists and no threshold was tuned. Semantic Insufficient and operational abstention are separate outputs;guarded truncation/invalid citations explicitly abstain. No analyst workload reduction is claimed. Error counts by claim type and exact reason/false-support/false-contradiction IDs are preserved in the selection analysis without source text.

V1 archival limitation:Qwen archives the normalized validated verdict,confidence,citations,usage and backend route reason—not the raw HTTP response or model-authored rationale. Route-reason counts are not LLM explanations. Invalid schema/citation responses therefore cannot be retrospectively analyzed from their raw text. No raw rationale or server-internal load/eval timing is fabricated;future versions should privately retain bounded raw responses before validation. Qwen token lengths are API-reported prompt usage plus conservative pre-call byte-BPE budget proof,not an independently replayed tokenizer offset trace.

## 5. Security,selection and V5 status

### Final development recommendation and one V5 replay

**Provisionally prefer ModernBERT2048 compact for further source-reviewed development,not operational adoption.** It retains all sampled long inputs,has0/32 false supports and Supported recall8/16 on full48 versus0/16 current compact,uses ~1.21GiB sampled worker RSS,and p50~1679ms. DeBERTa compact has3 false supports;Qwen compact2,30 abstentions,19 invalid schema/citation routes +10 incomplete/unpinned routes,p50~34165ms and~12.48GiB scoped RSS sum. The exact causes within combined Qwen failure routes are unresolved because raw responses/rationales were not retained. This is not selection solely by Macro-F1:Rule-only .666667 still exceeds semantic-only Modern .522222.

Within the32 pointer-free visibility cases,Modern compact is .777778/Supported recall8/8/false support0,versus current compact .277778/recall0/8. This is descriptive evidence of useful semantic coverage,not human-qualified performance;8 false contradictions remain. Native2048 versus same-weights512 compact changes full48 F1 .383791→.522222 and truncation24→0. Short inputs are identical under the two caps and scores are identical,so the cap effect is confined to long inputs. Original/compact metadata and opaque-binding differences remain separate confounders.

Only after reviewing those results,a single **V5-SEH review-only candidate** was implemented/pinned and replayed against the exact saved predictions. [Complete V5 contribution/ablation report](v5-seh-development-replay-2026-12-03.md):full F1 .822222,Supported recall16/16,false support0/32,false contradiction8,semantic fallback32/48,review48/48. Without rules .522222,without semantics .666667,without applicability .412698. Gains over semantic-only come from full source proofs on opaque-binding cases;on pointer-free32 V5 equals Modern. Compared with rules,V5 gains semantic coverage but introduces8 false contradictions—**not safety dominance or general hybrid superiority**. Same exposed method-selection corpus,no independent validation,no further model inference or policy search. Calibration remains unavailable,automatic admissibilityfalse;no final verifier/method is adopted.

[Backend](../src/egis_soc/pds01/semantic_verifier_v1.py) enforces exact revisions,whole-request scope/evidence/provenance checks and representation re-computation. Qwen sees only supplied data,escaped role delimiters,source-only instructions,no tools;strict schema/finite confidence/exact record-bound quotes and IDs are checked. Citation validity is not semantic support. [Two actual untrusted-telemetry contract probes](../experiments/phase3_llm_injection_contract_20261203.json) abstained/reviewed;not a defense-immunity or research benchmark claim.

Model selection must consider false support,Supported/Contradicted recall,false contradictions,retention,abstention,latency and memory rather than Macro-F1 alone. Any recommendation from these AI references is provisional development guidance,not validated adoption. V5 design/adoption is conditional on suitable semantic evidence and calibration/reference readiness;do not implement/promote another fusion round merely to obtain a positive score. Final decision/status is recorded in the handoff/decision log after these tables are reviewed.

## 6. AIT and OOD execution

No owner acquisition/custody approval was supplied at the last review. Existing same-day official AIT metadata and unchanged script pin are reused,not screened again. No reserved payload download,extraction,admission,qualification,annotation or B model access. [Concrete decision-record procedure](proposals/d049-phase3-owner-actions-2026-12-03.md#d-047--create-a-real-decision-record-then-execute-only-its-approved-scope) is ready for the owner.

Official RQ3 NOT RUN:independent A test,B admission/lineage/overlap/privacy,source-first independent annotations/adjudication,method/config/split/calibration and custodian release are missing. PDS development is not unused A test. A prospective unused original Attack Range run with known operator/run/template/sensor/boundary provenance is a candidate source for A—not a verified existing independent test. Owner/custodian must identify actual unused runs and evidence before any eligibility claim.

The existing [OOD inference/seal/scoring runner](../scripts/v4_ood_execute.py) is unchanged and does not automatically dispatch the newly selected semantic backends/V5. That future adapter/method delta must be implemented/pinned/reviewed before selected-model official execution;this is a technical readiness item as well as missing data/approval gates,not an assertion that the whole runner is ready. No A/B performance degradation or robustness advantage is fabricated. Existing E-OOD-01 remains a bounded proposed alternative,not original confirmatory RQ3;needs actual admitted comparable data/annotation contract and explicit owner approval,otherwise A-to-B drop=NA.

## 7. Reproduction and integrity

Final full offline suite **708/708 PASS**,83.346s,native0;new backend11 and final V5 contract11 focused tests PASS;158 release pins PASS. Archived two-input interface replay PASS. Both primary model-study and V5 sources/archives remain pinned;all480 fresh semantic model calls and48 matched case outputs per model retained. [Final validation receipt](../experiments/phase3_validation_20261203.json) binds logs/code/models/reports/context;it is not source admission or human annotation.

Private lock SHA256 `cad72b639398c67439b14cfecbc837272440964965329ce1e5fa67864b76d8b2`,prediction-seal SHA256 `77a4092e350432b5564878c7de73502df3e476c29ccb7732307fefe8c4c0a65a`,archive manifest `538c6f8f3d70c50b0b6f150bae165a6c136612507747be6bc25bc2cd049da2fa`. [Full metrics/profile export](../experiments/phase3_model_results_20261203.json). Source snapshots/models/dataset pinned before scoring;no post-score candidate edits,source relabeling,frozen full50 optimization or B access.

Exact commands,final tests/release/integrity receipt and final owner/V5 statuses are recorded in the newest [handoff](context/HANDOFF.md). No Git staging/commit/reset/stash/checkout/merge/publication or live SIEM connection.
