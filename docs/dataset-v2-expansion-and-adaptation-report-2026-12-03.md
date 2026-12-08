# EGIS Dataset v2 / ModernBERT adaptation — actual execution report

**Status: PARTIAL.** Targeted inventory, source selection, actual preparation on
admitted telemetry, architecture/gradient probes and gated tooling are complete.
**New raw acquisition is BLOCKED pending the specific A/C/T owner decision; model
training and new human-reference scoring are NOT RUN.** No quality improvement
or independent validation is claimed merely from more candidates/code/tests.

Owner confirms Splunk is powered off: the earlier TCP timeout is **not evidence
of an adapter/network fault**. No Splunk troubleshooting or shared Ollama restart
occurred in this session. No new infrastructure, cloud upload or reserved AIT-B use.

## A. Inventory before / after, without derived-population double counting

| Unit | Before | Current after this session | Qualification |
|---|---:|---:|---|
| PDS raw source records in12-file admitted cohort |231,408|231,408|Current hash-verified provisional manifest; not a new raw recount|
| Historical acquired PDS files |15|15|375,340,453historical bytes; all15-record grand total not freshly established|
| Unique accepted/scoped PDS evidence IDs |162,320|162,320|Ten bundle/annotation sets hash checked; unique IDs do not prove independent original events/runs|
| Admitted scenario bundles |10|10|No new source admitted or original M1 incident claimed|
| Admitted source collections |1|1|Splunk-derived PDS-01; unadmitted O5/D-026 stores are not pooled|
| Conservative admitted lineage components |1|1|PDS01_ALL; unknown original-run ancestry|
| Qualified independent original-run components |0|0|No new independence finding|
| Existing owner-reviewed development pairs |50|50|46S/1C/3I; AI-assisted solo development, not independent gold|
| AI-authored PDS references in four enumerated cohorts |180|180|Exact claim+parent-evidence fingerprints deduplicated; replay/model variants not extra pairs|
| Synthetic NCA authored references |72|72|Separate synthetic population, not telemetry expansion|
| Existing operational blind claims |48|48|Original sealed packet unchanged; no new supplied human judgments|
| New unlabeled training candidates |0|300|Same PDS sources; source-field projections, not300labeled pairs|
| Existing reviewed facts |20|20|19high/medium observable development facts, not independent gold|
| New source-first fact candidates |0|150|Criticality/support not adjudicated; not evaluation inventory|
| Independent gold pairs/facts |0/0|0/0|Not replaced by agent/rule outputs|
| Eligible separate human-reviewed validation/test/calibration populations |0|0|No random split inside PDS01_ALL|

The180AI reference units comprise36V4-AAH,60compact-long,36compact-fallback and48
Phase3 cases. Each has a unique exact claim/evidence fingerprint in this bounded
inventory. This is not a fabricated project-wide total across every historical
draft/result archive. Source/annotation IDs, not number of models/replays, define
the unit. D-026/O5/raw grand totals are not summed because restricted historical
custody and unresolved cross-register overlap remain; those payloads were not read.

## B. Actual acquisition / file paths

**New security payload files acquired:0.** Public repository metadata, notices,
scenario YAML and Git-LFS pointers were fetched; none is counted as new telemetry.
[Metadata receipt](../experiments/dataset-v2-source-metadata-20261203.json) and
[exact candidate manifest](./proposals/egis-dataset-v2-source-selection-20261203.json).

| Source | Verified revision/license basis | Exact selection | Actual status |
|---|---|---:|---|
| [Splunk Attack Data](https://github.com/splunk/attack_data/tree/282ddc739c551822584515f10fc7849d1f736bba) |Apache-2.0 root; per-source author/catalog/pointer hashes retained; original run UNKNOWN|20files/20scenario candidates,41,155,505bytes|PROPOSED, no payload acquired|
| [EVTX-ATTACK-SAMPLES](https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES/tree/4ceed2f4706daf601c212a8f91c113dd85349a2c) |LICENSE.GPL and README agreeGPL-3.0; per-file third-party rights unverified|8files,557,056bytes; Git blob/size fixed; SHA256 not fabricated before download|PROPOSED, separate owner disposition needed|
| [OTRF](https://github.com/OTRF/Security-Datasets/tree/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87) |Root MIT vs README GPL-3.0 conflict persists at exact revision|2atomic host-source candidates only|HOLD, no payload; not LSASS/O5/GoldenSAML/AIT|

Twenty selected LFS hashes do not match the named old PDS allowlist/source-register
metadata. This is **not proof of no event/run overlap**; no historical blocked
payload was re-downloaded/re-labeled to evade custody. New public paths do not
automatically gain PDS admission, true run identity or final evaluation eligibility.

Actual prepared private artifacts:

- [Current preparation v2](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-preparation-20261203-02/manifest.json):
  inventory-before,300unlabeled candidates,150fact candidates and50existing reviewed
  train candidates. Exact files/manifests SHA256 verified.
- Preparation v1 remains unchanged. V2 fixes literal inheritance of the parent's
  `train_designated_grouped` partition; the former `train_candidate` label was an
  advisory status alias, not an approved new split. V1 source bytes were preserved
  before the fix. Pair IDs are identical: **300, not600**, and no label was changed.
- [30-item training QA sample](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-training-qa-20261203-01.json):
  three candidates per incident,seed31,actual reviewer/label/time/reason allblank.

## C. Incidents versus independent lineage

Actual admitted count stays10;30selected source candidates are **not30accepted
incidents**. Same-file fragments, event codes, YAML IDs, source dates and repository
names are not evidence of independent runs. All new Splunk Attack Range descendants
provisionally merge with PDS01_ALL. EVTX and OTRF have proposed conservative collection
components but no independent-run qualification, split assignment or admission.
Underlying event/raw-hash/entity/run overlap must still be checked after authorized
acquisition. Neither new paths nor current sampling increases the independent n.

## D. Training pairs / provenance / coverage

| Population | S | C | I | Unlabeled | Annotation source |
|---|---:|---:|---:|---:|---|
| Existing reviewed train candidates |46|1|3|0|HUMAN_REVIEWED_DEV_AI_ASSISTED; original reviews reused, not rerun|
| New training candidates |0|0|0|300|RULE_DERIVED_CANDIDATE, label-generation NONE until approved protocol or actual review|
| Operational48 |0|0|0|48|Arm-independent Qwen generation; separate blind review, not training labels|

Every new row has pair/incident/source-collection/lineage,claim,fixed evidence IDs,
frozen compact premise,actual parent partition,claim type,annotation source,
label-generation method,review status and source/raw provenance. New candidates
are source-field observations, not an implemented ten-phenomena hard-negative corpus.
No controlled real-data negative mutation or weak-label assignment ran before T approval.

The current sampler is materially narrow: Sysmon23=166,1=32,3=26,7=54,13=16,
22=2,12=2,11=2candidates. It has no demonstrated new Security/PowerShell coverage,
and some requested codes/temporal/multi-evidence/insufficiency/outcome strata remain
uncovered. Reaching300alone does not satisfy diversity or three-class adequacy.
No sampling/generation was changed from model scores. New fields/negative types
need a versioned training-only policy, fixed parent splits and actual label-quality
review; absent facts must not turn into Contradicted. No primary held-out balancing.

## E. Split / leakage / integrity

- All PDS descendants inherit the actual pre-existing `train_designated_grouped`
  parent role and PDS01_ALL; no new validation/test split was assigned.
- New300 exact evidence selections exclude the reviewed50/fact20 and current48
  evidence sets. That is only record-level separation: shared lineage still bars
  treating current48as independent validation/final acceptance after PDS training.
- V1/v2 pair IDs identical; all300labelsnull; no duplicate pair IDs; source/input
  and original packet hashes verified. QA sampling is independent of predictions.
- Prepared training preflight rejects missing3classes,wrong parent role,unapproved
  row,nonhuman validation,duplicate pair IDs,shared lineage or evidence across roles,
  wrong initial model/tokenizer bytes and over-budget original inputs. No favorable
  failure exclusion, label filling, test access or denominator change.
- Manifests/status assertions do not authenticate a human or grant source rights.
  Actual source decisions and reviews remain prerequisites outside Python.

## F. ModernBERT fine-tuning readiness

[Runtime receipt](../experiments/dataset-v2-modernbert-readiness-20261203.json),
[workflow](./dataset-v2-modernbert-training-workflow-2026-12-03.md),
[runner](../scripts/train_modernbert_v2.py),
[configuration](../configs/modernbert-domain-adaptation-v2-proposed.json).

Actual149,607,171parameters,ModernBertForSequenceClassification,prediction head+
Linear classifier;0entailment/1neutral/2contradiction. Exact native context2048,
not tokenizer's large sentinel. Exact-revision Hub metadata declaresApache-2.0.
No new model acquisition or redistribution.

Local Torch2.15.0+cpu/Transformers5.22.1/safetensors0.8.0;no CUDA,PEFT or Accelerate.
Synthetic forward/backward works at128/512/2048tokens with gradientcheckpointing:
0.599/2.165/14.077s,batch1,FP32,8threads;largest observed process peak2.09GiB.
**No optimizer state, optimizer step, trained checkpoint or validation result.**
CPU is feasible for a small pilot but full workload cost is not established.
GPU recipe is prepared only; no cloud resource/upload or GPU certification.

Actual fused QKV modules are Linear `model.layers.N.attn.Wqkv`; gradientcheckpointing
is supported. PEFT/custom LoRA target selection/head-save/reload/equivalence have
not been tested, so LoRA compatibility/efficacy remain UNKNOWN. Full SFT runner is
implemented, not executed on a valid dataset. No Qwen fine-tuning was attempted.

## G. Actual training results

**NOT RUN.** Zero eligible separate human-reviewed validation populations;weak
protocol pending;300new candidates unlabeled. Existing46/1/3pool alone is not
enough evidence for reliable three-class selection. No fake train/validation
manifest,optimizer run,early-stop score or success checkpoint is supplied.

Prepared configuration:seed31,LR2e-5constant,batch1/accumulate8,epochs<=3,
patience1,FP32/eager,gradcheckpointing,clip1.0,full2048budget. Select highest
development-valMacroF1,then lower FS/FC. Log actual class counts,loss,accuracy,
per-class P/R/F1,matrix,FS/FC failures,dependencies and source/data hashes.

## H. Matched evaluation results

**NOT RUN.** Existing48claims were not regenerated. No completed actual human
reference JSON was supplied, so existing matched component runner was not invoked
for new inference/scoring. Source-first worksheet remains the correct next action.
Human reference metrics,rule applicability/review-routing/latency contrasts and
adapted-model comparisons are NA, not zero. No Phase3-48 replay or full regression
rerun was performed to pad evidence.

## I. Comparison with frozen V5-SEH

| Arm | Current status / new quality result |
|---|---|
| A Rule-only |Existing unchanged; matched new human-reference score NOT RUN|
| B ModernBERT-only |Existing checkpoint unchanged; score NOT RUN|
| C Frozen V5-SEH |Preserved;173pins/model/tokenizer/archive checks PASS; no new score|
| D Adapted ModernBERT |No trained checkpoint, NOT RUN|
| E Adapted hybrid |No trained backend/candidate, NOT RUN; do not bypass V5 spec guard|

Historical exposed48V5F1=.822222/FS0/32/FC8/32=.25 is not new independent quality
evidence. No claim that data expansion/SFT has reduced false contradiction or
improved factuality. Any future D/E comparison must keep exact claim IDs,evidence,
compact representation,budgets/checkpoints and conditions;separate source-binding
vs pointer-free strata and capability vs equal-information comparisons.

## J. Operational quality gates

Existing minimum/preferred thresholds are unchanged:

| Gate | Minimum / preferred | Actual fresh human-validated result |
|---|---|---|
| Macro-F1 |.80/.85|NA — BLOCKED refs/data|
| Supported precision / recall |.95/.98 and .80/.90|NA — BLOCKED|
| C recall / I recall |.80 each|NA — BLOCKED|
| False support / false contradiction |<=.05/.02 and <=.10/.05|NA — BLOCKED|
| Citation validity / zero leakage |1.00/0|New scope/provenance checks tested; no new qualified pilot|
| CFR/UCR/CSA/omission |>=.85/<=.05/>=.95/<=.15|NA — no independent fact/final-claim references|
| <=2repairs; p50<=60s,p95<=120s; deployedRAM<=12GiB |Unchanged|No new summarization/pilot benchmark|

Source-field candidates150are not an evaluation gold inventory. Keep Qwen4B and
historical S2/S3 unchanged; no new generation or Qwen fine-tuning without evidence
that it is the bottleneck. Future expanded telemetry should inform evidence
selection/atomization/uncertainty/source-first coverage and matched S2/S3,not merely
add log volume. Existing app bindings/Splunk tasks are out of this session's scope.

## K. Owner actions still needed

1. Respond to the **single** [A/C/T proposal](./proposals/egis-dataset-v2-authorization-v1-2026-12-03.md):
   SP20+C+T,SP20+EV8+C+T,orHOLD. ProposalSHA256
   `64fa230ade5a24713a15258639c46066580ee44981caa328a3761ad78c862a32`;
   manifestSHA256`81bc5b952bb5fe8121082e15122571dee6064a6e45fc13a80a3244d316325ab4`.
   OTRF staysHOLD. No mandatory physical backup or fabricated custody record.
2. Complete **existing48** worksheet:actual reviewer,source-first facts with exact
   evidence quotes/criticality,then S/C/I + rationale/span/atomicity/citation support;
   exportactualJSON. Do not use the150candidate facts as gold or expose predictions.
   Do not repeat the old50pair/20fact reviews.
3. After authorized acquisition,actual source-specific privacy/rights/boundaries/
   provenance/lineage review is still needed before admission or separate validation.
   New source files do not automatically supply independent gold or holdout groups.
4. Review30training QA items and ambiguous weak cases if weak-label protocol is
   approved;retain AI/RULE/HUMAN provenance. Provide a genuinely separate human-reviewed
   development-val manifest before early stopping/selection,and later fresh unexposed
   acceptance references. No private telemetry upload without separate permission.

This approval requirement is not a new backup demand: D-028 restricts its exact
allowlist and says changes need new owner review;D-020 retains source-specific
rights/privacy and the old mutation path is synthetic-only. The current proposed
source/weak-label exception is concrete and prospective,not self-approved.

## L. Next executable steps / verification

After an actual decision is received/serialized with its real receiptUTC and
trusted hash, [acquisition runner](../scripts/dataset_v2_acquire.py) can fetch the
exact allowed20or28files into a new protected private child,verify LFS SHA256 or
Gitblob+size,retain immutable originals and receipts,then produce source previews.
It refuses draft/missing/tampered decisions and never touches OTRF/AIT/old blocked
payloads. XML parser is additive,provider/channel-aware,retains raw/source/time
locators and nanosecond precision;invalid/ambiguous data quarantines. Binary EVTX
normalization remains NOT RUN/decoder dependency missing; no coverage is invented.

Then review boundaries/lineages,construct authorized train-only positives and
carefully grounded C/I/hard negatives with audit provenance,human QA,new-source
coverage,actual separate validation;run training --check first. Train/compare only
when eligible. [Workflow](./dataset-v2-modernbert-training-workflow-2026-12-03.md)
contains actual CLI options and privacy-preserving local/GPU steps.

Actual checks this session:7focused dataset-v2 testsPASS;preparation v1/v2 native0,
all manifests/file hashes,parent roles,300uniquepairIDs and label-null gatesPASS;
30QA rows blank;Problems on new code/test paths empty;158release+173V5pinsPASS.
Latest full748PASS belongs to prior session;**not rerun** without a relevant need.
No main checkout,frozen model/protocol/annotation/split/gold/history changes;
no Git commit/reset/clean/stash/merge/push/publication. Context/whitespace checks
and final sanitized receipt are recorded at closeout.
