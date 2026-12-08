# EGIS Dataset v2 — actual acquisition, weak labels and ModernBERT SFT pilot

**Execution completed for the bounded authorized pilot; quality/admission remains
PARTIAL.**28actual payloads acquired/parsed;540training pairs constructed;8actual
optimizer steps;one saved/reloaded local checkpoint;five-arm weak training
diagnostic executed. **No automatic source admission or model promotion.**

## A. Actual acquisition and parsing

[A/C/T approval record](./dataset-v2-approved-execution-scope-2026-12-04.md) binds
the owner's exact proposal/manifest hashes and protected decisionSHA256
`5b9b70bd5a7b24d9dca26e66d58b7cc1cc6d65c0e16371d94950b3e094de9c8f`.
No repeat approval or physical backup was requested.

- **28/28 acquired:**20Splunk LFS payloads41,155,505bytes +8EVTX557,056bytes =
  **41,712,561bytes**. Exact pinned revisions only. LFS SHA256/size or Gitblob/size
  and actual localSHA256 verified;no mutablemaster payloads,wholeclone or extra files.
- Raw root:[approved private acquisition](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-20261203-01/manifest.json).
  Directory name follows the approved proposal;actual receipts are2026-12-04UTC,
  not backdated. Raw originals remained unchanged through downstream parsing.
- Latest [source ingestion](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-ingest-20261204-02/manifest.json):
  **25,553framed/native records;25,537normalized occurrences;25,535unique canonical
  content fingerprints;2duplicates within a source;16quarantined** for unsupported/
  mismatched provider/channel inSP07. Counts are not summed across parser versions.
- XML framing uses exact `<Event>` byte slices/offsets,not physical-line splitting.
  EVTX uses built-inWindows/.NET EventLogReader **FilePath** +ToXml,base64 framed
  to preserve embedded newlines. It does not execute dataset commands/scripts.
  RenderedXML hashes are explicitly not binaryEVTX byte offsets;original binary
  SHA256,record ordinal/ID and rendered records are retained.
- Initial line-based preview undercounted multiline XML. Framed ingestion attempt1
  then failed because `win32evtlog` was unavailable;partial outputs/source/failure
  receipt preserved. Attempt2 used native.NET and completed. No dependency install,
  silent schema repair or overwritten attempt was used to conceal failures.
- Exact-revision LICENSE/README notice text retained privately for both repositories;
  acquisition URLs/revisions/hashes/actualUTC/receipts and reconstructible-local
  custody retained. This is not independent/off-host backup or a legal ownership finding.

## B. Inventory before / after

| Unit | Before | After / actual qualification |
|---|---:|---|
| Existing accepted PDS evidence IDs |162,320|162,320unchanged|
| Existing admitted development bundles |10|10unchanged;newadmission0|
| New public raw payloads |0|28verified files,not28incidents|
| New normalized source previews |0|25,537occurrences/25,535content fingerprints,notadmittedREAL IDs|
| New provisional collection components includingPDS |notqualified|2conservative groups;qualifiedindependent0|
| Existing owner-reviewed development pairs |50(46S/1C/3I)|same50reused,notnewreviews|
| Prior unlabeled candidates |300|retained,notaddedagainasnewlabeleddata|
| Active versioned training dataset |noeligible3classmanifest|540pairs:490RULE_DERIVED+50existingreviewed|
| Active candidate critical facts |150|250source-groundedcandidates,NOT_GOLD|
| New actual human QA / independent gold |0|0|
| Adapted checkpoints / optimizer steps |0/0|1model-onlycheckpoint/8steps|

The training540derive from **217existingPDS evidence IDs**,not540independentevents
or incidents.150base sampling anchors produce controlled three-class siblings;
temporal cases and existing reviewed pairs add source references. No variant,
replay,oldpreparationv1/v2 or parserattempt is counted twice.

## C. Source qualification / scope / lineage

[28-row actual source-review packet](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-source-qualification-review-20261204-01.json)
contains hashes,counts,observedUTC windows,hostcounts,provider/event coverage and
blank actual rights/privacy/boundary/reviewer decisions. Whole-file windows are
source-candidate scopes,not complete incident boundaries or known original runs.

Against all162,320PDS IDs:0exact content overlap,0normalized-near overlap and0shared
nonzeroProcessGuid observed. No cross-candidate exact duplicate links were found;
2exact duplicates are internal. **No overlap is not proof of independent runs.**
All new Splunk Attack Range ancestry remains conservatively coupled withPDS01_ALL;
EVTX samples remain one unresolved collection component. Qualified independent
components0;actual original-run IDsUNKNOWN;newadmittedbundles0. No D-026/O5/
LSASS/GoldenSAML/AIT historical blocker or reservedB role was bypassed.

Actual requested telemetry observed in the approved28files:

| Family | Event ID:normalized occurrences |
|---|---|
| Security |4624:35;4625:51;4688:94;4720:25;4732:6;4768:2;4769:4;4776:107|
| Sysmon |1:517;3:1093;7:469;10:17568;11:137;12:47;13:215;22:6;**14notobserved**|
| PowerShell |4104:60;**4103notobserved**|

Other actual codes are retained in source cards,not inferred as target coverage.
Mapping validates actual provider/channel,time/precision,host/recordidentity and
named fields;metadata source hints never override XML. Unsupported data quarantines.
System-only unknown providers andUserData formats are not silently coerced.

## D. Actual training-pair construction

[Sealed dataset](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-labeled-train-20261204-01/train-manifest.json):
**540pairs =216S/171C/153I**;490newRULE_DERIVED plus50existing AI-assisted solo
human development reviews. No newly acquired/unadmitted source entered training.

| Claim type | Count |
|---|---:|
| Direct observations |150|
| Grounded entity mismatch |108|
| Other explicit field contradiction |42|
| Missing evidence,not contradiction |150|
| Temporal relation / multi-evidence |40|
| Reused existing development reviews |50|

500pairs cite1record;40cite2. Input208–1004tokens,full evidence/no truncation,
native cap2048.150base records selected by incident/provider/event strata before
labels.29candidate records lacked reliable three-class field construction and
were rejected before dataset sealing/training,not after scores. New raw evidence
is never synthesized;Cclaims change asserted facts against the same explicit
record and require an observed opposing value;Irequires no field/counterevidence.
Temporal witnesses require samehost,matching nonzeroProcessGuid and unequalUTC
times;claims describe observation order,not causality or attack success.

Event23presence fell from166/300oldunlabeledcandidates to **8/540pair rows**
(8of580cited-record occurrences). Training still coversPDS/Sysmon only;new Security/
PowerShell data is not used until actual admission. This is not full-domain coverage.

## E. Annotation provenance and QA

- RULE_DERIVED490,existingHUMAN_REVIEWED_DEV_AI_ASSISTED50;newhumanjudgments0.
  No AI/rule label is independent gold. ActualLLM annotation calls0,so rule/LLM
  annotation disagreement is **NA**,not a manufactured0%.
- All490rule proofs audited:0internal label/proof inconsistencies,0case/path-
  normalization equivalence counterexamples found. This is programmatic consistency,
  not human semantic-label certification. No labels were changed from model scores.
- Existing30QA items retained/referenced;newstratified30(S/C/I10each) prepared with
  actualreviewer/time/judgmentblank.20authored ambiguous compromise/outcome proposals
  remain labelnull/HOLD and are not trained.250candidatefacts remain NOT_GOLD and
  criticalityunadjudicated,never an evaluation inventory.
- Weak-reference/model disagreement on the diagnostic:original20/60,adapted5/60.
  These are model-vs-rule disagreements,not human adjudications or measured label
  error rates. Source/tenant scope checks passed,not a clinical trust claim.

## F. Training / validation isolation

Partition-map fixed **before** derivatives:allPDS01_ALL→train,original parent
`train_designated_grouped` retained. Children inherit the parent role. No random
claim split is called independent validation. Validation/calibration/scientific
test populations0;no test/OOD labels or AIT accessed.

Original operational48packet/worksheet untouched,no regeneration/labels/predictions.
Weak generation excluded its exact evidence records,while reusedold50 remain
authorizedtrain. SharedPDS lineage still prevents calling48an independent final
acceptance population after adaptation. Actual human review is development evidence,
not an automatic fresh final-test promotion.

## G. Actual optimizer execution

[Pilot result](../../../egis-w2-backup/pds01/development-experiments-v1/modernbert-v2-pilot-20261204-01/result.json),
[configuration](../configs/modernbert-domain-adaptation-v2-pilot-20261204.json).

**8actualAdamW steps/32microbatch samples** from540sealedpairs;seed31,LR2e-5,
batch1,accumulate4,FP32/eager,8CPUthreads,gradientcheckpointing,clipnorm1.0,
exact native2048/no trimming. Seen classes12S/16C/4I. Only2temporal samples were
seen in this short shuffled pilot;not a full epoch or a converged training run.
All gradients finite;preclip global norms approximately8.48–91.17. Optimizer tensor
state **1,196,857,920bytes (~1.11GiB)**;per-update0.305–0.624s;groups of4including
forward/backward roughly8.5–17.6s. No optimizer state/checkpoint is fabricated.

Largest measured training-step process high-water **3,316,092,928bytes (~3.09GiB)**.
This is sampled at training steps and does not establish reload-inclusive/all-app
RAM peak. Training loop/save/reload93.737s;initial load/input preflight outside
that timer. Full epochs/GPU training NOT RUN;CPU demonstrably supports this pilot.

## H. Loss / checkpoint save and reload

Mean32-sample trainingloss **0.650553**;first/last group0.348486/0.176210 on
**different samples**;intermediate loss peaks1.734585. No monotone/convergence/
generalization claim. No validation loss,early stopping or selection metric.

Saved:[checkpoint-last-fixed-step](../../../egis-w2-backup/pds01/development-experiments-v1/modernbert-v2-pilot-20261204-01/checkpoint-last-fixed-step/),
weightsSHA256`bb91109c724a28680fff9e677e189a64815318c47672554b5510f0f6affbfdca`.
Reloaded logits match at1e-6tolerance on the fixed smoke input. Actual parameter
delta audit:classifier2304elements changed,L2=.00333047;firstQKV1,769,447elements
changed,L2=.09094950. This is genuine encoder/head SFT,not another backward probe.

Checkpoint chosen as last predeclared step8,not best trainingloss/diagnostic score.
Model/tokenizer saved;optimizerstate **not saved**,so exact optimizer resume is
not claimed. Original six-file model/tokenizer hashes and frozenV5 remain unchanged.
LoRA/PEFT not substituted or claimed compatible;no dependency install/GPU upload.

## I. Baseline versus adapted — weak diagnostic only

60preselectedRULE_DERIVED **train-diagnostic** pairs (20each class),samePDS01_ALL,
record-disjoint from the32optimizer samples,not an independent heldout population.
Inputs/references frozen before inference;predictions sealed before separate score.
Same claim IDs/evidence/compact view/context,identical tokenizer input IDs verified,
CPU8threads/FP32/eager.120actual semantic calls shared betweenB/C andD/E;no case
removed,no retuning/relabeling. These are **not human-validation/acceptance scores**.

| Arm | Macro-F1 | Accuracy | Supported precision/recall | FS | FC |
|---|---:|---:|---|---|---|
| Rule-only |.166667|20/60|NA /0/20|0/40|0/40|
| OriginalModernBERT |.650971|40/60|20/29 /20/20|9/40|10/40|
| FrozenV5-SEH |.650971|40/60|20/29 /20/20|9/40|10/40|
| AdaptedModernBERT |.916195|55/60|16/17 /16/20|1/40|4/40|
| Adaptedhybrid candidate |.916195|55/60|16/17 /16/20|1/40|4/40|

AdaptedCrecall19/20,Irecall20/20. Confusion matrices rows/columnsS,C,I:
original`[[20,0,0],[8,11,1],[1,10,9]]`;
adapted`[[16,4,0],[1,19,0],[0,0,20]]`. Failure column all0.
Ruleapplicability0/60,so hybrid equalssemantic-only:there is **no measured hybrid
contribution** in this population. All semantic/hybrid outputs require review60/60;
automaticadmissionfalse. All claims pointer-free;opaque-source-binding stratum0,
not silently treated as equal-information source-binding evidence.

**Negative result:**all5adapted errors are temporal/multi-evidence. On52single-
evidence cases,original36correct versusadapted52;on8temporal cases,original4correct
versusadapted3. All4weak-S temporal claims becomeC;oneweak-C temporal claim becomesS.
TemporalMacroF1 isNA becauseIabsent,not averaged over2classes. Supported recall
falls100%→80%. The2temporal optimizer samples were bothC;this is a sampling
coverage observation,not proof of the mechanism. Do not hide this safety regression
behind aggregateF1 or tune/rewrite labels from these exposed diagnostics.

Complete per-class P/R/F1,counts,matrices,review routing,rule coverage,timings and
error strata are retained in private `modernbert-v2-weak-diagnostic-20261204-01/`.
Inference failures0. B/D model-call latency measured;C/E sharethose calls and have
no isolated end-to-end timing. Worker peak is sequential-model process memory,
not per-arm/deployed-app RAM. PairwiseWilson intervals are descriptive only under
within-incident dependence,not independent-lineage CIs or hypothesis tests.

## J. Operational quality gates / adoption

Thresholds unchanged. Weak proxyF1=.916 exceeds preferred.85,but **supported
precision16/17=.9412 fails minimum.95**,recall.80fails preferred.90,
FS.025fails preferred.02,FC.10fails preferred.05. Even the weak proxy does not
justify all gates. Qualified fresh-human metrics remainNA/BLOCKED,no actual
operational acceptance. Critical false-support clearance,CFR/UCR/CSA/goldomission,
calibration,pilotE2Elatency and full-appRAM areNOTRUN/NA.

**Do not promote.** FrozenV5 remains the operational baseline. New local adapted
spec uses explicit SHA256 weights identity,not a fabricatedHub revision;original
ModelSpec still rejects64-characterHub revisions. CandidateE reuses unchanged
frozen fusion under its own version/identity. No runtime selector,threshold,
original checkpoint,RQbaseline,split/gold or test prompt was replaced.

## K. Remaining actual blockers

1. Actual source-specific rights/privacy/boundary/membership review for the28source
   previews before admission/training use. Original runs/qualified independence
   unresolved;two collections are not two independent environments by assumption.
2. Actual human QA of weak minority/temporal/hard-negative cases;ambiguousoutcomes
   stayHOLD. No fabricated reviewer/time or automatic promotion from rule agreement.
3. Complete existing48source-first worksheet/export for human development comparison;
   no model scores are injected into that worksheet. Later acceptance needs a
   genuinely fresh unexposed,appropriately isolated reviewed population.
4. Broader training/selection after real QA and separate development validation;
   temporal weakness and supported-recall loss remain unresolved. No moreA/C/T
   approval is needed for already-approved acquisition/private preparation.

## L. Next executable steps and validation

Owner can review the existing28row source packet and current48worksheet plus
stratified training QA;agent then records only actual decisions,admits only valid
scope,builds expanded source-derived train data and freezes the next candidate
configuration before new validation. Balanced minibatch/temporal coverage is a
future versioned development change,not a posthoc edit to this8step result.

Current execution validation:11focused dataset/exploratory testsPASS;actual
download/ingest2/build/preflight/train/save/reload/infer/score native0;firstingest
failure preserved. Frozen release/model/source checks and final context/whitespace
receipts at closeout. No full regression or Phase3-48 replay without need;no
Splunk troubleshooting,Ollama restart,homelab/cloud deployment,raw/weight upload,
AITaccess,Gitcommit/reset/clean/merge or original-checkout overwrite.
