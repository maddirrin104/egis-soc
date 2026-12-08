# EGIS-SOC ? Evaluation-source execution v? exploratory validation: A?J

**T?ng th? PARTIAL / NOT READY.** Owner grant ?? ghi nh?n v? acquisition ?? th?c hi?n.
Formal model selection/acceptance ch?a ?? ?i?u ki?n. Kh?ng train/retrain C/D, th?m
candidates/V6, replay exposed60/150, regenerate historical Qwen/S2/S3 outputs ho?c ??cAIT-B.

## A. Actual evaluation acquisition v? custody

Authority th?c t? EVAL-PUBLIC-2SOURCE-20261204 ghi ri?ng, SHA256
`55b1bb5e4d5b41ac6aa41857314be2dd2e76029bb5d35245c9db06eb908e0fbf`. D020 identity Minh An d?ng cho owner source decision, kh?ng ?i?n
human reviewer v?o AI annotations; recordingUTC kh?ng ph?i ch? k?/human annotation time.

| Source | Actual transfer | Integrity l?c transfer | Current availability |
|---|---:|---|---|
| SOCBED pinned dataset.zip |77.984.817bytes|Gitblob270ea757ade54a9fe6f6cf730658c053a04f4460 kh?p; SHA2567eda65f08bbe6f274c1feff178ae132cfd0e8edbdf0a10ef08321259b6facc54|AVAILABLE|
| Windows-APT v4 combined.csv |247.934.817bytes|Publisher/API/checksums SHA2560f7eaa4027482c81cae56a5b759e7058e9e9df225ae060933c7015f6f16e8465 kh?p|**MISSING ? custody FAIL sau Defender action**|

10approved files ?? transfer, g?m2payloads+8metadata; t?ng348.481.498/400.000.000bytes.
Hi?n9approved files available,100.546.681bytes; ch?1payload c?n available.
Budget c?n51.518.502bytes; m?t file kh?ng ho?n l?i transfer budget. M?t fullCSV
redownload s? v??t budget, n?n kh?ng th?c hi?n. Kh?ng t?i l?i training sources.

Defender metadata local: ThreatID2147731476, t?nTrojan:Win32/AggBITSAbuse.A,
CleaningActionID2/ThreatStatusID3/ActionSuccess=true, detectedUTC
2026-12-04T17:27:59.9060000Z; resource l? combined.csv. File kh?ng c?n ?path khi ??ng
manifest. Kh?ng kh?ng ??nh false positive hay active compromise; kh?ng restore,
security exclusion/change, disable protection ho?c bypass. Transfer receipt gi?
nguy?n, closeout ghi thi?u file thay v? gi? custodyPASS. Manifest helper ?? FAIL
khi c? hash file n?y; manifest cu?i ghi r? partial inventory/tombstone.

WindowsCSV v? mapping CSVs ch?a ???c agent parse, kh?ng candidate predictions,
training/selection/calibration/tuning. Scenario mapping/readme/checksums metadata ??
acquire ??ngscope; kh?ng t?i/execute scripts/notebook/per-period duplicateCSVs.
Logical reservation d??i c?ng owner account kh?ng ph?i independent custodian/OS
security boundary. Gi? retention h?t2027-01-31UTC, existing local custody/backup waiver;
kh?ng cloud upload/redistribution ho?c d?ng lab m?i.

## B. Qualification v? admitted populations

SOCBED40WindowsJSONL members, **422.649raw records**. Adapterv1 strict:302.420
normalized/21.269mapping conflicts/98.960unsupported. T?i hi?nLogonId hex ch? kh?c
spelling nh?ng c?ng numericID; adapterv2 ri?ng gi? native source spelling, kh?ng
s?a v1 ho?c raw. Tests ch?ng minh conflict kh?c gi? tr? v?n b? reject.

V2: **322.741supported normalized**,98.960unsupported provider/channel v?948
message/structured conflicts v?n quarantine.791credential-like records ???c gi?
ngo?i reservoir, kh?ng in credential values ho?c ch?ng nh?nPII-free. Reservoir
source/run/provider/event-aware c?2.335occurrences,2.333content fingerprints.
??y l? qualification preview, kh?ng full canonical source admission ho?c training.

Rights basis: SOCBED pinned rootMIT; Windows publisherCCBY4.0; kh?ng blanket
third-party clearance. Unknown privacy/lineage/boundaries/schema v?nHOLD.
**New fully-qualified evaluation admissions0; qualified human selection population0;
fresh acceptance population0.** Prior training-source admission26 kh?ng b? reset.
Windows integrity/version metadata PASS nh?ng final custody FAIL, schema/privacy/
lineage/case qualification ch?a m? v? reserved; kh?ng gi? observed row count t?
publisher's advertised102.011rows.

## C. Original runs, lineage v? overlap

4host/configuration groups?10archive iteration locators, kh?ng40independent incidents.
?? ??c40nonexecutable attackconsole log metadata ch? l?y timestamp strings/hashes;
kh?ng execute commands ho?c t? impute timezone/attack windows. Ch?a c? reviewed
incident-triage/UTC-window membership, boundary statusHOLD. M?t conservative shared-
lab/templateSOCBEDcomponent; certified independent component count0.

So2.335reservoirrecords v?i to?n b?162.320acceptedPDSrecords v?1.182D cited IDs:
content overlapPDS0/D0, raw digestPDS0, host/host+ProcessGuid overlap0. Check bounded
reservoir kh?ng ph?i full-source no-overlap proof ho?c template ancestry audit.
Hai duplicate content fingerprints trong reservoir c?ng kh?ng ???c g?i l?
independent cases. Historical PDS-based540/60/150/Phase3/Operational exposures
n?m trongPDSsource check; D inputs ki?m tra ri?ng. Kh?ng d?ngB ho?c acceptance cases.

Data construction ban ??u: **4unreviewed source-backed natural-language drafts**,
kh?ng balanced synthetic negatives/challenge mutations, kh?ng NLI-conditioned.
??y l? source-projection review seeds, kh?ng gi?60?100claims ho?c primary
arm-independent generator evaluation. Source v?nHOLD; kh?ng SOCBED candidate inference.

## D. AI-assisted QA v? exploratory scoring

### Priority12

Reuse12preliminarychecks, chosen engineering contract JSONdecode ??ngm?tl?n.
Actualcase5/6quoted tokens decode kh?pcanonicalUser/Image; legacyliteralparser
fullframe nh?n ra nh?ng kh?ngunescape ??ng. Case7gi? tr?User kh?c source,8ParentImage
kh?ng c?. Producer/parser SHA v? per-caseproof l?u ri?ng. Kh?ng s?a frozen parser,
original12/historicallabels ho?c coi convention l?4humanlabels.

Separate AI artifact: **4S/4C/4I**,actualhuman0. Case11/12 ??uAI_Insufficient:
recordedprocess/network kh?ng ch?ng minhsuccessfulcompromise ho?ccausality, c?ng
kh?ng tr?c ti?pph? ??nhcompromise. Exactspans l?y t? originalcase11 ??ngGUID
ProcessGuid6820D070-2044-6323-0414-000000007402 v?
ParentProcessGuid6820D070-D358-6322-A300-000000007402;case12c?source/destIP/port,
Initiated/Protocol/Image. Kh?ng d?ng b?n ch?pGUID sai trongchat.

### Operational48

Source-only57factproposals ???cseal tr??c claimfile load; kh?ng d?ng250operational
candidatefacts. Criticalitylow/medium ??uAIprovisional/uncertain, kh?nggold.
Sau??48parentclaims ???cAIannotate **38S/2C/8I**,2requires_split; exactsource spans,
citation/atomicity/criticality/coverage/ambiguities ri?ng. Model predictions/scores
kh?ng l? input c?a annotation stage. All59citationIDlinks ??ngscope, kh?ng ??ng
ngh?aCSA. Originalblindpacket kh?ng ??i v? human reviewer/time kh?ng ???c ?i?n.

AIambiguities: localInitiated=false vs genericremoteconnection, ImageLoadedmodule
hash/signature vs hostprocessattributes, MuiCachewrite vs serviceconfiguration,
recordeddescription vs unqualifiedcapability, SysmonUtcTime vs system-recordtime,
missingSourceHostname. S12-01I c? alternativeS d??i tuple-onlyreading; S10-04S ch?
choactoridentity c?a registrywrites, alternativeI n?u inheritservice-reconfiguration.
Kh?ng gi?independent rateragreement/Kappa. ??y l? AIjudgment assumptions, kh?nggold.

References seal tr??cinference. Separate scorer ?? ch?y **192actualsemanticcalls**
(4checkpoints?48);V5/TWbranches d?ng chung semantic. Kh?ngoldweakreplay, Qwenregen
ho?ctraining. Existinghumanvalidator **rejectAIrefs**, kh?ng b? s?a/bypass; ch?pure
metricmath d?ng trong newexploratoryscorer, formalfieldsNULL.

| Nh?nh | AI parent Macro-F1 | Supported P/R | False support /10 | False contradiction /46 |
|---|---:|---|---:|---:|
| rule-only | 0.0952 | NA / 0.0000 | 0/10 | 0/46 |
| original | 0.4287 | 0.8537 / 0.9211 | 6/10 | 0/46 |
| original+Temporal | 0.4287 | 0.8537 / 0.9211 | 6/10 | 0/46 |
| frozen-v5 | 0.4287 | 0.8537 / 0.9211 | 6/10 | 0/46 |
| pilot | 0.4183 | 0.8919 / 0.8684 | 4/10 | 3/46 |
| pilot+Temporal | 0.4183 | 0.8919 / 0.8684 | 4/10 | 3/46 |
| full-C | 0.3639 | 0.8222 / 0.9737 | 8/10 | 1/46 |
| full-C+Temporal | 0.3639 | 0.8222 / 0.9737 | 8/10 | 1/46 |
| D-budget540 | 0.3906 | 0.8537 / 0.9211 | 6/10 | 1/46 |
| D-budget540+Temporal | 0.3906 | 0.8537 / 0.9211 | 6/10 | 1/46 |

??y l? **AI parent-unit diagnostic n48**, kh?ng atomic primarypopulation:2compound
parents gi? nguy?n, kh?ng drop/rewrite??score??p. Temporalrelationships/opaque-source-
binding subsets kh?ng c?, ghiNOTCOVERED;TWkh?ng c?i thi?n v? finiteframeskh?ng ?p d?ng.
Per-class P/R/F1,matrices,denominators,source-ruleapplicability,native/policyreview,
single/multi/pointer-free v? latency gi? trongprivateJSON. Allpolicyreview100%,
automaticadmissionfalse. Single exposedPDSlineage,sourceprojection/rulecircularity,
AIsemanticbias v?criticalityuncertainty c?m g?i l?finalacceptance/generalization.

Semanticcomponentobservedp50?0.57?0.60s,p95?1.67?1.68s/48callspercheckpoint,
model-load ri?ng. Kh?ng ph?ihybrid/Qwen/API/UIend-to-endlatency; workerpeak l?
sequentialprocess, kh?ngisolatedarm ho?ccombineddeployedRAM.

## E. Actual human-review status

**ActualhumanQA/references m?i0.** Sourceapproval v? engineering convention kh?ng
ph?iS/C/I judgments. M?i generatedtime l?machine timestamp, kh?nghuman signingtime.
Originalblind12/48/D043blankTSVs gi? nguy?n. Kh?ng AI labels n?o ???c ??i t?n th?nh
human-review completion/independent gold. Reviewer th?c t? c? th? review m?tbatch
nh? tr??c;4reviewseeds kh?ng ?? ch?ng nh?n whole dataset/requiredclasscoverage.

## F. Matched model-selection status

SOCBEDformalmatchedselection **NOT RUN**: sourceHOLD v? suitablehumanrefs0.
Criteria ??kh?a tr??cscoring:minimumgates?FSR?FCR?F1?recall?comparable resources.
Kh?ng d?ngAIscores ??ch?nwinner, kh?ng ?pfine-tuned model???cch?n ho?c ??i thresholds.
SFTcheckpoints/Pilot/C/D gi?nguy?n, kh?ng full1108run/epochs/optimizersteps m?i.

## G. Final candidate status

**NOT SELECTED** tr?nhumanpopulation; frozenV5 gi?operationalbaseline, kh?ng tuy?n
b?t?tnh?t ho?cproductionready. Kh?ngcandidatepromotion, kh?ngV6/runtimeintegration.
Kh?ng freeze m?tfakewinner ??unsealWindowspayload. Candidate+losslessadapter+
evalconfiguration freeze v?nph?i?? tr??cacceptance, v?Windowscustodyph?i???ckh?iph?c/
qualify theoauthorizedsecurityprocedure;kh?ng t?restore ho?c bypassprotection.

## H. Operational quality gates

| Gate | Minimum / preferred | Formal actual | Status |
|---|---|---|---|
| Macro-F1 |.80 / .85|NA|BLOCKEDhumanrefs/source0|
| SupportedPrecision |.95 / .98|NA|BLOCKED|
| SupportedRecall |.80 / .90|NA|BLOCKED|
| ContradictedRecall / InsufficientRecall |.80each|NA|BLOCKED|
| FSR(referenceC+I) |<=.05 / .02|NA|BLOCKED|
| FCR(referenceS+I) |<=.10 / .05|NA|BLOCKED|
| CitationValidity |1.00|NAfreshacceptance|BLOCKED|
| Crossincident/tenantleakage / criticalfalseSupport |0 / 0|NAfreshacceptance|BLOCKED|
| Acceptancecustody |availableverifiedpayload|Windowsmissing|**FAIL/HOLD**|

AIpointscreenF1/safety th?p kh?ng thayformalgate result. RequiredC/I rare,nC2/nI8,
PDSonecorrelatedcomponent;Wilsonintervals l?pairwisedescriptive, kh?ng cluster-valid
independence/powerguarantee. FullregressionNOTRUN v? kh?ngruntime/modelintegration
change; n?u sau n?yreleaseintegrationthay??i th? ph?i ch?yfullsuite.

## I. RQ2 exact saved-fork assessment

?? locate/pin ??ng10archives t? accelerated_research_20261202/rq2-summary.json,
checkS2forkhash v?same3retrievedrecords m?i case. HistoricalRemediatedHybridv3 tr?n
DistilRoBERTa512/Qwen4B, kh?ng ph?i newV5/SFTpipeline. OriginalD043packet50finalclaims/
38coverage rows kh?ng b? ??i; kh?ng d?ng19olddevelopmentfacts l?mindependentgold.

Source-onlyprojection ri?ng ???cseal; t??? t?o74newAI factproposals tr??c generated-
reportannotation.30AI-mediumobservablepredicates d?ngchungdenominator S2/S3;criticality
provisional, kh?nghuman. ExactfiniteFieldPropositiontext/value/host/event/evidence/time
checks cho emittedS2n30/S3n50; kh?ng d?a tr?nmachine source_exact flags ho?c scores.

| AIexploratoryproxy | S2 | S3 |
|---|---:|---:|
| CFRproxy |22/30=.7333|22/30=.7333|
| Omissionproxy |8/30=.2667|8/30=.2667|
| UCRproxy |0/30|0/50|
| CSAproxy |30/30|50/50|

20newrepairclaims source-supported20/20, introducedunsupportedAI0; **medium-fact
coverage gain0** tr?nAIframe. Kh?ng ch?ng minhrepairs c?i thi?ncriticalfactcoverage
ho?c??tCFR.85. Sourcefieldsemantics overlaprulelogic,circularity/finitegrammar,
PDSdependence v?AIcriticality kh?ngindependent. ??y kh?ngOperational48population,
kh?ngtr?nfacts/outputs,kh?ngregenerate. FormalCFR/UCR/CSA/omission/introduced/repair
**t?tc?NA** ??n suitableindependentreferences. No additionalmodelcalls choRQ2.

## J. Remaining deployment/scientific blockers v? next steps

1. ResolveSOCBEDlineage/scenario/UTCboundary provenance,791heldprivacyflags v?948
   unresolvedschema conflicts; ch?aadmitselectionpopulation. Kh?ng overrideunknowns
   ch? b?ng permission ho?c s? l??ngruns.4unreviewedreviewseeds l?batchng?n ban??u,
   kh?ng h?ngngh?nmanualsamples v? kh?ng th?t?unlockall3classgates.
2. Actualhumanblind/AI-assisteddevelopmentreview ph?i ghi??ngprovenance,reason/spans;
   independentacceptance/scientificgold c?n y?u c?u reviewer/custodian/blinding theo
   protocol. AIscores kh?ngcho ph?ptraining th?m; c?n actualhumanfailureevidence.
3. WindowsDefender/custodyincident c?nowner securityreview tr??c b?t k?restore/new
   acquisition n?o;kh?ng t?disable/exclude/bypass. Currentbudgetkh?ng?? fullretry.
   Ch?a c?selectedcandidate ho?cacceptancerelease,kh?ngparsecases/mappings ??tuning.
4. Gi?currentSOC Homelab;Splunkoffline,kh?ngnetwork/firewalltroubleshooting ho?c
   Ollamarestart. Controlledliveguide hi?nc? y?u c?uth?cs?host/alert/time/indexscope,
   trustedCA/leastprivilegeauth,canonicalprovenance/membership r?i analystreview.
   Existingadapter ch?4624/4625/1 v? ch?alivecanonicalingestion;liveE2ENOTRUN.
5. OriginalRQ1sameNLI/evidenceV3vsV2,RQ2independentgold/forks/coverage/predecessors,
   RQ3independentA/B/labels/method/custodianrelease,clusterstats/MonteCarlo/W7 v?
   auxiliaryE4actualstudy/proxy-boundaries v?nINCOMPLETE. Kh?ng ??i primarybaselines,
   approvedprotocol ho?c d?ng reservedAIT-B ?phi?nn?y.

## Evidence v? validation

- [Authority](../../../egis-w2-backup/pds01/development-experiments-v1/eval-public-authority-20261204-01/owner-decision.json).
- [Acquisition/custodycloseout](../../../egis-w2-backup/pds01/development-experiments-v1/eval-public-acquisition-20261204-01/custody-closeout.json).
- [Windowsinitialtransferreceipt ? kh?ngph?ifilehi?navailable](../../../egis-w2-backup/pds01/development-experiments-v1/eval-public-acquisition-20261204-01/windows-reserved/combined.csv.receipt.json).
- [SOCBEDv2qualification](../../../egis-w2-backup/pds01/development-experiments-v1/socbed-selection-qualification-20261204-02/qualification.json),
  [overlap/lineage](../../../egis-w2-backup/pds01/development-experiments-v1/eval-population-bridge-20261204-01/overlap-and-lineage.json),
  [short4claimreviewbatch](../../../egis-w2-backup/pds01/development-experiments-v1/eval-population-bridge-20261204-01/SOCBED-review-batch.md).
- [Priority12AI](../../../egis-w2-backup/pds01/development-experiments-v1/ai-priority12-decoded-20261204-01/references.json).
- [Operational48AIreferences](../../../egis-w2-backup/pds01/development-experiments-v1/ai-operational48-20261204-01/references.json),
  [separateexploratorymetrics](../../../egis-w2-backup/pds01/development-experiments-v1/ai-operational48-matched-20261204-01/AI-exploratory-metrics.json).
- [RQ2AIproxy](../../../egis-w2-backup/pds01/development-experiments-v1/ai-RQ2-matched-20261204-01/AI-exploratory-RQ2-metrics.json).
-9focusedacquisition/normalizer/claim-frame testsPASS;py_compilePASS. NumericLogonId
  v1rejection/v2preservation reproduced,otherconflictsremainreject. Windowscustody
  closeout **FAILED**,not hidden behindtestPASS;genericmanifestattemptfailedbefore
  partialmanifestwithtombstone. Source/user/human/acceptanceroles remainseparate.
