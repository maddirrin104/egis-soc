# Dataset admission, full SFT and quality validation — final A–M report

**Actual full run C completed. Source admission, expanded run D and human quality
validation remain PARTIAL/BLOCKED,not fabricated.** No model promotion. A/C/T
already approved;no re-download,physicalbackup demand or repeatapproval.

## A. Sources / actual remaining admission decisions

All25,537normalized records were replayed against exact originalXML byte slices
or retained nativeEVTXrenderedXML,including hash/provider/channel/host/recordID/
fields/time precision.0canonical replay errors. Existing28payloads unchanged.

**One batch**:[admission worksheet](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-admission-batch-20261204-01/batch-review.md),
manifestSHA256`9d57361fe432c0469a7aed3318a38ae0c88cc55f088b442ac9d32b60d9a19300`.
27sources are technically ready for scoped-development ownerreview;SP07 has
16unsupported/quarantinedrecords and needs explicitsubset acceptance orHOLD.
SP15 has3credential-like scannerflags,not exposedsecrets. Exactmembership hashes,
duplicate exclusions,observedwindows,hostcounts,licensebasis andprivacyfieldcounts
are included. OriginalrunUNKNOWN,not28independentincidents.

**Actual source admission0:**no actual rights/privacy/boundary/membership response
received. The pending question asks only those dispositions,notA/C/T. Repository
license/notices are a basis,not per-artifact third-party ownership clearance;
private academic train-only/no upload/no redistribution/retention2027-01-31 remains
the proposed limited-use envelope. New sources staydiagnostic until actualadmission.

## B. Inventory before / after this task

| Unit | Before | After |
|---|---:|---:|
| Acquired raw payloads |28|28,no re-download|
| New normalized preview occurrences / uniquecontent |25,537/25,535|unchanged,allreplayed|
| Existing admitted PDS IDs / bundles |162,320/10|unchanged|
| Newly admitted source scopes / independent components |0/0|0/0|
| Provisional collection components includingPDS |2|2,notqualifiedindependence|
| Sealed labeled trainingpairs |540|540unchanged;no doubledversions|
| Candidate criticalfacts NOT_GOLD |250|250,not evaluationgold|
| Actual new human source/label judgments |0|0received/persisted|
| Optimizer steps in separate full C run |0|68|
| Samples processed by full C |0|540unique,onefullpass|
| New diagnostic cases |0|150variantsfrom59otherrecords;120pointerfree/30binding separated|

Parent records and underlying capture/template lineage are the units of leakage
control,not number of claims,formats,checkpoints or files. No original M1 incident,
independentvalidation component or reservedB qualification is newly claimed.

## C. Training labels / quality review

540pairs:216S/171C/153I =490RULE_DERIVED+50historical AI-assisted owner development
reviews. Source replay independently rechecked everyclaim/premise/fixedevidence
and every rule proof against actual admittedPDS records;existing50labels matched
their pinnedreview rows.0duplicate modelinputs,0same-input conflictinglabels,
0scope/body/field/proof drift. Windows path/case normalized-counter checks found
no equivalent-value negatives. This is **not human semantic validation**.

All540retainoriginalbytes/labels. ActualnewhumanQA0.20ambiguous compromise/outcome
proposals stayunlabeled/HOLD/nottrained. Existing30QA items retained;new priority
[12case worksheet](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-short-human-QA-20261204-01/priority-12.md)
targets C/I,temporal/missingendpoint,entity/path/escaping and outcomes. No model
scores or proposedlabels displayed.250candidatefacts are not repurposed asgold.

**New detected QA risk:**the source-field generator renders values asJSON strings;
legacy rules parse quotedliteralspans without universalJSON-unescaping.26new cases
have mismatched parsed/declaration values(23visible-field/3binding),not an automatic
finding that26references are wrong. Reference semantics depend on that declared
convention. No silent label/text correction,filtering or metricdenominator change;
future corrections require a newdatasetversion and actualreview.

## D. Temporal / multi-evidence coverage and mechanisms

Training540contains40temporal pairs(20S/20C),all2evidence;150missing-fieldIcases
are singleevidence. The oldpilot sawonly2temporal,bothC. FullC sawall540including
all40temporal. Newweakdiagnostic introduces60temporal cases incl20missing-endpointI,
two pointer-freewordings andnewrecords. No old60case scores used for selection.

[Mechanism analysis](./dataset-v2-temporal-mechanism-review-2026-12-04.md):scope/
sourcebody/tokenizer/label mapping were not the observedcause;newtokenmax999,
over2048=0. Legacy grammar doesnot recognize At-prefix or completepointer-free
temporalframes. Recognizedfield frames can stillbeunresolved becauseof quote/
escape convention or binding/sufficiency guards. This is not fixed by just an
EventIDallowlist or claiming every rule must apply.

New[temporal v3](../src/egis_soc/temporal_grounding_v3.py) is separatelyversioned:
whole-frame match,exactcitedscope,Sysmonprovider/channel,host/uniqueendpoints/
nonzeroProcessGuid,integernanosecondUTC. Missing/equal/ambiguous observationI;
known opposing boundorderC;entity-first referent mismatchI,notwrong-entityC.
Source-supported/semanticC conflict abstainsI/review. Unrecognizedextraassertions/
causality/securityoutcomes retainlegacy behavior. No fivecaseIDs/knownanswers
hardcoded.5newsynthetic tests include1ns,separatewording,missingcontext,GUID
counterevidence and conflictguard;allPASS. OriginalV5unchanged.

The witness shares source-order logic with weakreference generation;perfectscores
on its finiteframes are mechanicalconsistency,**not independent natural-language
temporalaccuracy**. Systemobservation timestamps are not causalprocessstart,
securityoutcome,or cross-host clocksynchronization claims.

## E. Actual full training C / optimizer execution

Current user explicitly allowed fixed-schedule exploratory fulltraining when no
eligiblevalidation exists. Actual bound authoritySHA256
`2b6e7269134ba07a566a396dc61ad873fe617f53b0d5d762d3a671be9c65161b`
references exact540trainmanifest and qualityreview. This is not anotherproposal
or permission to inventhumanQA/validation. Default stricttraining still requires
actual separatehumanvalidation;explicitfullmode is distinct from boundedpilot.

[RunC](../../../egis-w2-backup/pds01/development-experiments-v1/modernbert-v2-full540-20261204-01/result.json):
**1full epoch,540/540unique samples,68AdamWsteps**,including normalizedlastgroup4,
fromoriginalpinned checkpoint—notpilotresume. Seed31,LR1e-5constant,batch1,accumulate8,
FP32/eager,CPU8threads,gradientcheckpointing,clip1.0,native2048/no inputtruncation.
Onechoice from the requested range was locked before losses;no gridsearch,
earlystopping orcheckpoint selection from old60/newdiagnostics/testdata.

Online mean trainingloss **0.149345** acrosschangingweights,not fixed-model
validationloss. Loop+save/reload **1924.047s(~32.1min)**,initialization/preflight
outside that timer. Largest final measured processhighwater throughreload/source
verification **3,933,417,472bytes(~3.66GiB)**;optimizer tensors1,196,857,920bytes
(~1.11GiB). Gradients finite,clippedperconfig;per-stepactual logs retained.
Allclasses processed216S/171C/153I;no sourcecase dropped after scores.

Actual GPUtraining/LoRA/Qwenfine-tuning NOTRUN/notneededforC. Requirementsbase
remainsPydantic-only;MLstack comesfromexisting pinnedrequirements-w3/environment.
No originalcheckout or frozen dependency file was changed or package installed.

## F. Saved checkpoint / integrity

[Full epoch checkpoint](../../../egis-w2-backup/pds01/development-experiments-v1/modernbert-v2-full540-20261204-01/checkpoint-full-epoch-01/),
weightsSHA256`38c455434bdb4dcdbd1fe8c98ae5db79d455e30d5d670e1f84c5a17f0df28a45`.
Savedmodel/tokenizer,reloadedlogits allclose1e-6. OriginalbaseweightsSHA256
`86c32c52ce38b8f26e028ca959b06daee3a5f3f6947c63258bc8695dde88a465`unchanged.
Allsixinitialmodel/tokenizer files checked;native2048 and0S/1I/2Cmapping preserved.
Pilot `bb91109c…bfdca` checkpoint and allold artifacts unchanged.

Selection:LAST_PREDECLARED_FULL_EPOCH,notbestloss/score. Model-onlycheckpoint,
optimizerstatenotsaved/exactoptimizerresume notclaimed. Reload-inclusive working
set isnotdeployedcombinedappRAM. No checkpoint orrawdata was uploaded/published.

## G. Matched new evaluation / limitations

150newRULE_DERIVED **train-development** cases from59records not in540,old60 or
operational48. SamePDS01_ALL,not independentvalidation. Fixedplan/inputs/references,
predictionssealed before score;450actualsemanticcalls fororiginal/pilot/full,
shared withhybridbranches. Actualsame inputtokenIDs verified acrossall3models,
native2048,FP32/eager/CPU8. No inferencecase dropped or old60rescored.

**Main pointer-free stratum n120,40S/40C/40I (weakreferences,notgold):**

| Arm | Macro-F1 | Accuracy | SP / SR | FS / FC |
|---|---:|---:|---|---|
| Originalrules |.166667|40/120|NA /0/40|0/80 /0/80|
| Temporal-v3rules+legacy |.666667|80/120|20/20 /20/40|0/80 /0/80|
| OriginalModernBERT |.498482|65/120|40/75 /40/40|35/80 /10/80|
| FrozenV5 |.427447|55/120|32/67 /32/40|35/80 /8/80|
| Original+temporal-v3 |.777951|93/120|32/35 /32/40|3/80 /8/80|
| Existing8stepPilot |.759039|92/120|31/39 /31/40|8/80 /13/80|
| FullCsemantic |.666667|80/120|40/80 /40/40|40/80 /0/80|
| FullC+unchangedfusion |.519761|64/120|32/72 /32/40|40/80 /0/80|
| FullC+temporal-v3 |.870370|104/120|32/32 /32/40|0/80 /0/80|

FullC confusionS,C,I:`[[40,0,0],[20,20,0],[20,0,20]]`.
FullC+v3:`[[32,0,8],[0,32,8],[0,0,40]]`. Per-class P/R/F1,matrices,reviewrates,
timings,memory/source/token hashes retained privately. Semantic/hybrid mandatory
review/noautomaticadmission throughout. Workerpeak is sequential-model memory,
not isolatedarm/end-to-endapp profiling. Pairwise intervals remain descriptive,
not independent-lineage statistical evidence.

**Structuredbinding capability n30:**frozenV5/rules/FullhybridsF1=1;
originalsemantic.278324,pilot.399637,FullCsemantic.765432. ExactopaqueIDs/sourceRef
are rulevisible but not incompactpremises;do not pool withpointerfree asan
equal-information or independent-superiority result.

## H. Original / Pilot / Full / Expanded comparison

On the SAME newpointerfreecases,PilotF1.7590 beatsFullC.6667. FullC reducesFC to0
by failing torefute/support-limit temporalclaims:it predictsSupported for **all60
temporal cases**,including20C/20I. TemporalF1FullC=.166667,accuracy20/60,FS40/40.
OriginaltemporalF1=.232804,Pilot=.514056. Fulltraining is **not a validatedgain**
andworsens this key weakness despite lowonlineloss.

Temporal-v3 andOriginal/Full+v3 show1.0 on the60controlledtemporal cases because
source-order/sufficiency logic matches the weakreference construction. This does
notprove neuraltemporal competence;the rule-only/original+v3 ablations expose that
the temporal gain is sourcewitness logic,not evidence thatmoreSFTfixedreasoning.

**ExpandedD NOTRUN:**no newsourceadmission response was received. No newlyacquired
source or unreviewedprivacy/boundary scope enteredtraining. C/D methodology was
prepared as samebase/LR/epochs/accumulation,but benefitofexpansion cannotbeestimated
without D. Pilot ishistorical8steps/LR2e-5/accum4,not a matchedhyperparametertrial.
No extra cases were invented to claim1000–2000pairs/source-diversity progress.

## I. Hybrid / rule applicability

Originalrules apply26/120pointerfreecases but solve noS/Cthere;they abstain on
unresolvedbinding/literalformats. Newcombinedrules apply86/120,including60explicit
temporal/sufficiency frames. Bindingcapability applies23/30. Notallclaims are
forcedinto rules. On40two-evidencecases,FullCsemantic accuracy20/40,Full+v3=40/40;
classIabsent meansfullthree-classcoverage incomplete/MacroF1may beNA.

On80single-evidencepointerfreecases(incl20missing-endpointI),Full+v3accuracy64/80,
SP1.0 butSR.60,Crecall.60.8S/8CbecomeI underunchangedstrict legacyguards/literal
compatibility,so source specificity/escaping is not silently fixed toboostscores.
Unsupportedparaphrases/causality/securityoutcomes remainunverified/reviewed.

## J. Operational quality gates

Minimum/preferred thresholds unchanged. FullCsemantic weakproxy failsF1.80,
SP.95 andFS<=.05;zeroFC isnot safetybecauseFS=.50. Full+v3weakproxy F1.8704/SP1/
FS0/FC0 reaches somepreferredpointtargets butSR.80missespreferred.90 andother
required classes sit at minimum. It remains a **weak mechanical source test**,
with26string-conventionQAflags and0humanreferences. Actual qualifiedoperational
gates stayNA/BLOCKED—notPASS from synthetic/rule self-consistency.

No candidate is promoted. FrozenV5/baseNLI/runtimeconfig/thresholds/research
baselines andall historicalmodels/artifacts remain. No calibratedconfidence,
independentgeneralization,criticalfalse-support clearance orproductionreadiness claim.

## K. Summarization evaluation

ExistingmatchedS2/S3archives/250NOT_GOLDcandidatefacts preserved. No validactual
source-first independent criticalfacts/finalclaim/citation/coverage references
supplied. CFR/UCR/CSA/omission/repaircorrectness/introducedunsupported metricsNA.
No unnecessaryQwenregeneration/finetune or source-fact→gold promotion. Operational48
remainsunmodified/blind andexactoverlap0(pair/premise/claim/evidence)with540,while
lineageoverlapPDS01_ALL preventsindependentacceptance aftertraining.

## L. Adoption recommendation

**Retain frozenV5;do notadopt FullCsemantic,plainFullhybrid or v3from these scores.**
FullC completedactualwholepopulationtraining but didnotmeet the real-quality
objective. v3is a separatelyversioned source-grounded developmentcandidate,not
independentlyvalidatednatural-language verifier. Further hyperparameters/checkpoint
selection needactualrevieweddevvalidation;do not tuneon old60/new150 and call ittest.

## M. Remaining actual owner actions / verification

[Minimal review actions](./dataset-v2-review-actions-2026-12-04.md):one28sourceR/P/B
batch(actualdispositions only),12prioritysemanticQA items,andoriginal48source-first
review/exportJSONpath. No A/C/T repeat,no physicalbackup,no rawlogupload. Actual
admission,sourceboundary/lineage findings andHumanQA cannot be manufactured bycode.
Newindependentvalidation/calibration/operationalacceptance/scientifictest remain
distinct and currentlyunavailable;source files are not independent incidents.

Actualchecks:12dataset/execution/fullauthoritytests+5temporaltestsPASS;Ctrain540/
save/reload/sourcehashchecks andnew450call matchedinfer/sealedscore native0;
0model-inputdup/conflictinglabel/scope-replay drift;original48hashpreserved.
Frozenrelease/V5/semanticcontracts,context/whitespace and finalartifacts are verified
in closeout receipt. No fullsuite/Phase3-48replay,newdownloads,Splunk/Ollamarestart,
cloud/homelab,Gitcommit/reset/clean/merge/push,or originalcheckout changes.
