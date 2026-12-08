# W1-W8 / M1-M4 closure matrix - latest engineering preview

**Scope:** engineering preview, NOT scientific completion or operational acceptance.
Original criteria are mapped from [source plan section11](EGIS_SOC_Ke_hoach_8_tuan.md)
and the established task aliases below; D-038/D-043 are scope addenda, not replacement
research gates. Historical matrix is retained below this latest assessment.

## Original weekly acceptance versus actual delivery

| Week | Original acceptance criteria | Actual supporting artifacts | Current status / blocker | Needed for preview? | Mandatory science/operational gate? |
|---|---|---|---|---|---|
|W1|Protocol, architecture, split policy, baseline/license/annotation/threat design|[Protocol](research-protocol.md), [architecture](architecture-v1.md), [rubric](annotation-guidelines.md)|Design DONE; later method/test locks remain separate|Yes, scoped contracts|Yes, unchanged research/security requirements|
|W2|Ingest/parser tests,10-15 complete pilot incidents,gold facts/S-C-I,QA|[Canonical](../src/egis_soc/canonical_ingestion.py), [source disposition](botsv3-acquired-targeted-qualification-2026-12-05.md)|Engineering components DONE; original independent annotated pilots BLOCKED|Components yes; genuine research pilots no|Yes for research; source/privacy/membership for operational data|
|W3|RetrievalAPI,V1/V2 benchmark,Recall/F1 pilot tracking|[Retrieval](../src/egis_soc/development_retrieval.py), [development report](w3-04-development-benchmark-report-2026-11-01.md)|Engineering DONE; fresh gold retrieval/F1 NOT RUN|Retrieval/NLI yes|Matched references/denominators required for quality claims|
|W4|Hybrid verifier,rules tests,RQ1pilot/error analysis/method lock|[V6 development](v6-development-remediation-2026-12-05.md), [frozen locks](../experiments/v6-development-freeze-20261205-01.json)|Known-case diagnostics DONE; formal RQ1/pre-test gates incomplete|Verifier/fail-closed yes|Yes for formal RQ1; independent acceptance separately|
|W5|StructuredQwen,atoms,citations,inventory,repair,S0-S3,reviewUI,RQ2pilot|[Runtime](../src/egis_soc/offline_v6.py), [actual preview](engineering-preview-validation-2026-12-05.md)|Scoped actual software DONE; independent gold facts/atomic references/RQ2 incomplete|Actual pipeline/review software yes|Genuine review/facts mandatory for real quality/acceptance|
|W6|Independent B,R1-R6,resource/tokens/robustness tables|[Resource report](engineering-preview-validation-2026-12-05.md), [research limitations](final-research-report-2026-12-05.md)|New actual profiling DONE;independentOOD/p95/target machines NOT MEASURED|Bounded resources yes;formalB no|IndependentB for RQ3;real deployment resources for operations|
|W7|Full baseline/ablation,agreement,paired bootstrap,split audit,frozen tables|[Research draft](final-research-report-2026-12-05.md), [893-test validation](engineering-preview-validation-2026-12-05.md)|Software893/893PASS;known-case ablations retained;formal stats/agreement NOT RUN|Regression yes;formal stats no|Yes for confirmatory conclusions,not waived|
|W8|Integrated demo,report,figures,reproducibility,limitations,final acceptance|[Preview guide](engineering-preview-installation-2026-12-05.md), [research draft](final-research-report-2026-12-05.md)|Same-host preview/report DONE;clean install,independent acceptance/live pilot incomplete|Yes for scoped release|Final research/operational approval remains separate|

## Task-level traceability

Task/criterion text is the established operationalization of the original weekly
criteria, not a claim that current artifacts meet every original research target.
Each row retains a concrete source/report link plus the scope-specific remainder.

| Task / original criterion | Actual deliverable and supporting artifact | Current status | Remaining blocker | Needed for engineering preview? | Science / operational requirement |
|---|---|---|---|---|---|
|W1-01 context contract|Bootstrap/Git/source checks, inherited dirty work preserved; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|DONE|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W1-02 protocol/RQs|Approved methodology và scope addenda có; confirmatory execution không suy ra từ approval; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|DONE documentation|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W1-03 schemas|Strict schemas/provenance contracts và tests có; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W1-04 annotation rubric|Atomicity, S/C/I, source-first facts/adjudication có; genuine annotation thiếu; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|DONE documentation|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W1-05 dataset/license assessment|Source matrix có; source admission/independence là gate riêng; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|DONE documentation|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W1-06 threat model|Threat surfaces/mitigations có; deployment security chưa đạt; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|DONE documentation|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W1-07 split/freeze design|Policy/synthetic controls có; final real population/held-out locks chưa đủ; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|PARTIAL overall|Policy/synthetic controls có; final real population/held-out locks chưa đủ|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W1-08/FU literature|Verified matrix/search log có; không tự tuyên bố novelty; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|DONE scoped review|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W1-09 architecture|Scoped incident pipeline; không rebuild architecture trong closure; [protocol](research-protocol.md), [annotation](annotation-guidelines.md)|DONE design|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-01 rights/acquisition/custody|BOTSv3 acquired; SOCBED/BOTSv3 HOLD; native export/acquisition loops deferred; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|PARTIAL source qualification / DEFERRED|Original run/triage/clock/privacy/lineage proof, not another mechanical scan|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-02 ingestion/normalization|Adapters/tests có; fresh source acceptance và new raw-to-report run chưa có; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|DONE development engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-03 evidence identity/store|Hashes/scoped IDs/provenance có; immutable original data giữ nguyên; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|DONE development engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-04 incident boundaries/bundling|Scope validators có; fresh SOCBED actual run/incident/tenant membership thiếu; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|PARTIAL|Scope validators có; fresh SOCBED actual run/incident/tenant membership thiếu|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-05 10–15 fully annotated pilots|AI-assisted/exposed development không thay original genuine-gold target; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|BLOCKED research|AI-assisted/exposed development không thay original genuine-gold target|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-06 annotation audit store|Separated stores/review paths có; actual human inputs thiếu; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|DONE development engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-07 independent critical facts|Chưa có new genuine source-first reference population; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|BLOCKED|Chưa có new genuine source-first reference population|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-08 human S/C/I pairs|64 proposals/first12 prepared; new genuine judgments 0; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|BLOCKED|64 proposals/first12 prepared; new genuine judgments 0|No: required research gate, not synthetic preview software|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-09 real lineage/splits|No qualified unused whole component; không chia repetitions để tạo independence; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|BLOCKED fresh|No qualified unused whole component; không chia repetitions để tạo independence|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-10 dataset/annotation QA|Mechanical audits hoàn tất; source/privacy/human QA gates chưa đủ; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|PARTIAL|Mechanical audits hoàn tất; source/privacy/human QA gates chưa đủ|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W2-11 train-only negatives|Implementation có; không generate test negatives hoặc training mới; [canonical](../src/egis_soc/canonical_ingestion.py), [source status](botsv3-acquired-targeted-qualification-2026-12-05.md)|DONE development engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W3-00 development contract|Population-role separation/harness có; [retrieval](../src/egis_soc/development_retrieval.py), [benchmark](w3-04-development-benchmark-report-2026-11-01.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W3-01 structured/BM25|Incident/tenant-scoped retrieval có; fresh gold Recall@k/MRR NOT RUN; [retrieval](../src/egis_soc/development_retrieval.py), [benchmark](w3-04-development-benchmark-report-2026-11-01.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W3-02 TF-IDF+LR|Existing V1 baseline có; formal matched held-out score NOT RUN; [retrieval](../src/egis_soc/development_retrieval.py), [benchmark](w3-04-development-benchmark-report-2026-11-01.md)|DONE development engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W3-03 pretrained NLI|Actual backend/pins/semantic traces verified; [retrieval](../src/egis_soc/development_retrieval.py), [benchmark](w3-04-development-benchmark-report-2026-11-01.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W3-04 benchmark/report v1|Saved development artifacts; không final RQ1; [retrieval](../src/egis_soc/development_retrieval.py), [benchmark](w3-04-development-benchmark-report-2026-11-01.md)|DONE diagnostic scope|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W4-00 verifier contract|Three-class output, review separate; [V6 report](v6-development-remediation-2026-12-05.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W4-01 entity/time/event rules|V6 rules frozen; known-case applicability44/48; [V6 report](v6-development-remediation-2026-12-05.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W4-02 fusion/abstention|Traces/mandatory review; calibration và independent quality chưa có; [V6 report](v6-development-remediation-2026-12-05.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W4-03 matched V0/V2/V3 diagnostic|Historical synthetic/development artifacts; không rerun; [V6 report](v6-development-remediation-2026-12-05.md)|DONE diagnostic scope|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W4-04 lock dossier|V5/V6 locks + supplementary reproducibility snapshot; final scientific pre-test locks còn mở; [V6 report](v6-development-remediation-2026-12-05.md)|PARTIAL|V5/V6 locks + supplementary reproducibility snapshot; final scientific pre-test locks còn mở|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W4-05 real pilot RQ1/M2|Unused qualified human-gold matched population chưa đủ; [V6 report](v6-development-remediation-2026-12-05.md)|BLOCKED|Unused qualified human-gold matched population chưa đủ|No: required research gate, not synthetic preview software|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-00 retrieval→draft→verification|Qwen thật + ModernBERT, cả Compact/Structured; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|DONE synthetic actual-model scope|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-01 draft archives|Actual generated drafts, identities/prompt/config records giữ private; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-02 atomic claims|Parsing/diagnostics có; new natural atomicity chưa được human adjudicate; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|PARTIAL|Parsing/diagnostics có; new natural atomicity chưa được human adjudicate|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-03 S1/citation diagnostics|Source-linked evidence/citations trong saved reports; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-04 S2/fork|Actual S2 retained claims và same draft snapshots có; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-05 omission inventory|Source-only operational facts, không giả gold; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-06 S3/repair|Hai repairs/run đều reverified; formal support/coverage chưa human-score; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|DONE engineering|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-07 final report/review surface|Actual API3runs,browser saved-report/evidence;synthetic authenticated assessment tests; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|DONE scoped preview software|Genuine owner assessment/real-source deployment not fabricated|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-08 E2E QA|3 Qwen +15 Modern calls; normalized synthetic fixture, không fresh generalization; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|DONE bounded smoke|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-CP reproducible checkpoint/package|Versioned source package,extracted actual execution,observed dependency manifest; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|READY same-host preview / PARTIAL portability|Verified offline wheelhouse/clean dependency install and other-host portability|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W5-09 real-pilot RQ2|Qualified development incidents/independent facts/output human judgments thiếu; [offline pipeline](../src/egis_soc/offline_v6.py), [current evidence](engineering-preview-validation-2026-12-05.md)|BLOCKED|Qualified development incidents/independent facts/output human judgments thiếu|No: required research gate, not synthetic preview software|Original research criterion remains; do not infer operational acceptance from code tests|
|W6 independent Environment B|Reserved B unopened; source independence/gold/statistical gates chưa đủ; [current resources/limits](engineering-preview-validation-2026-12-05.md)|BLOCKED|Reserved B unopened; source independence/gold/statistical gates chưa đủ|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W6 perturbations R1–R6|Engineering fixtures/artifacts có; không independent OOD result; [current resources/limits](engineering-preview-validation-2026-12-05.md)|PARTIAL development|Engineering fixtures/artifacts có; không independent OOD result|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W6 latency/tokens/peak RAM|Three actual Structured runs48.7383/25.6848/22.4803s,peak summedRSS5.869GB; [current resources/limits](engineering-preview-validation-2026-12-05.md)|DONE bounded profile / PARTIAL target validation|Full resident-warm,p95,physical deployment RAM,4/8/12GB target machines NOT MEASURED|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W7 baseline/ablations|Known-case ablation table có; fresh matched arms NOT RUN; [known-case ablation / formal NA](final-research-report-2026-12-05.md)|PARTIAL|Known-case ablation table có; fresh matched arms NOT RUN|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W7 annotation agreement|Không có double-annotation sample/IAA kết quả mới; [known-case ablation / formal NA](final-research-report-2026-12-05.md)|NOT RUN genuine fresh|Không có double-annotation sample/IAA kết quả mới|No: required research gate, not synthetic preview software|Original research criterion remains; do not infer operational acceptance from code tests|
|W7 paired uncertainty/calibration|Không giả bootstrap CIs từ exposed AI labels; [known-case ablation / formal NA](final-research-report-2026-12-05.md)|NOT RUN final|Không giả bootstrap CIs từ exposed AI labels|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W7 final split/method lock and RQ1–RQ3|Population independence/human gold/pre-test gates chưa hoàn tất; [known-case ablation / formal NA](final-research-report-2026-12-05.md)|BLOCKED|Population independence/human gold/pre-test gates chưa hoàn tất|Relevant engineering subset; original research target not a preview prerequisite|Original research criterion remains; do not infer operational acceptance from code tests|
|W7 analyst human study|Không mở study để che critical-path blockers; không claimed time savings; [known-case ablation / formal NA](final-research-report-2026-12-05.md)|OPTIONAL|Không mở study để che critical-path blockers; không claimed time savings|No: required research gate, not synthetic preview software|Original research criterion remains; do not infer operational acceptance from code tests|
|W8 academic report|Updated full research report with known-case,negative results and formalNA; [preview validation](engineering-preview-validation-2026-12-05.md), [installation](engineering-preview-installation-2026-12-05.md)|COMPLETE DRAFT,not scientific completion|Academic/owner review and original scientific obligations|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W8 plots/tables/reproducibility|PNG/SVG/JSON/source hashes; versioned supplement; [preview validation](engineering-preview-validation-2026-12-05.md), [installation](engineering-preview-installation-2026-12-05.md)|DONE observed-artifact scope|No additional blocker in scoped engineering; research/operational gates remain separate.|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W8 API/Streamlit/demo|Actual API3runs,browser saved-report/evidence;synthetic authenticated assessment tests; [preview validation](engineering-preview-validation-2026-12-05.md), [installation](engineering-preview-installation-2026-12-05.md)|DONE scoped preview software|Genuine owner assessment/real-source deployment not fabricated|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W8 source release/installation|Versioned source package,extracted actual execution,observed dependency manifest; [preview validation](engineering-preview-validation-2026-12-05.md), [installation](engineering-preview-installation-2026-12-05.md)|READY same-host preview / PARTIAL portability|Verified offline wheelhouse/clean dependency install and other-host portability|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|
|W8 final quality/security/resource acceptance|893/893 full regression,actual boundary checks and source/package integrity; [preview validation](engineering-preview-validation-2026-12-05.md), [installation](engineering-preview-installation-2026-12-05.md)|PARTIAL deployment acceptance|Ollama network hardening,independent source/human acceptance,resource/installation validation|Yes: scoped implementation/design|Original research criterion remains; do not infer operational acceptance from code tests|

## Original milestones

| Milestone / original acceptance | Actual evidence | Status | Remaining blocker | Preview necessity | Science/operational necessity |
|---|---|---|---|---|---|
|M1: >=10 complete annotated pilots,parser/schema/annotation tests|Parser/schema/store tests,existing AI-assisted development sources|BLOCKED original research|Genuine independently eligible complete pilots/facts/labels/lineage|Tests needed;original pilot target not synthetic-demo prerequisite|Research source/gold gate remains;real operational sources must qualify|
|M2: matched V3 vs V2 test/error analysis|Historical matched diagnostics/known-case error+ablation reports|PARTIAL|Unused fixed human-reference population and pre-test gates|Verifier implementation tested|Formal RQ1 yes;V6 known-case1.0 cannot substitute|
|M3: full incident-evidence to repair pipeline plus independent OOD split|Actual model API/CLI reports and frozen bounded repair|PARTIAL overall;software pipeline verified|Independent OOD/source gold;representative accepted raw/live integration|Synthetic actual pipeline yes;independentB no|OOD for RQ3;accepted real input/analyst workflow for operations|
|M4: full RQ1-RQ3,ablations,efficiency,limitations,GitHub demo|Internal preview,resource tables,report draft and reproducibility artifacts|PARTIAL / original science INCOMPLETE|Formal RQs/statistical gates,independent acceptance;public release not authorized|Internal scoped reports/demo yes|Research/operational/public approval gates separate|

## Six independent readiness verdicts

| Readiness | Verdict | Exact scope / remaining action |
|---|---|---|
|Engineering implementation|VERIFIED_SCOPED_PREVIEW|JSON synthetic import -> pinned Structured pipeline -> evidence/report/assessment/export;real-source admission not implemented by this entry|
|Offline prototype|READY_SAME_HOST_EXISTING_ENV|Extracted actual runs PASS;clean venv lacksFastAPI and verified offline wheelhouse missing;NOT portable|
|Research report|COMPLETE_DRAFT_WITH_LIMITATIONS|Owner/academic review pending;no fabricated new empirical quality|
|Scientific completion|DEFERRED_INCOMPLETE|Unused qualified independent lineages,genuine gold/blinding/agreement,pre-test calibration/locks/RQ1-RQ3|
|Operational acceptance|NOT_ACCEPTED|Final selection/freeze,disjoint acceptance,hardening/resources/reviewer acceptance|
|Homelab pilot|PREPARATION_READY_NOT_CONNECTED|Prospective collection/read-only/TLS/identity/network contract drafted,requires owner review/authority before execution|

## Minimum acceptance backlog (not new model development)

- Owner may review the current engineering preview without SSH or new dataset acquisition.
- Clean offline deployment: supply compatible trusted wheelhouse,then verify clean installation.
- Before homelab:restrict Ollama binding/origins,verify firewall/TLS/read-only account/index/sensor scope,
  approve prospective run/clock/membership/privacy/lineage collection allocation and exact pilot authority.
- Research: genuine first12+S12-01 and separately eligible fresh source-first facts/atomic references;
  no claim that the historical packet alone closes fresh scientific gold or independent acceptance.
- Selection:unused qualified selection cohort,frozen natural population,references and matched candidates;
  then final freeze and independent unused acceptance lineage. No formal score or promotion now.
- SOCBED/BOTSv3/native export/new acquisition/formal evaluation loops are HOLD/DEFERRED by current owner.
  BOTSV3-ANALYST-STUDY-v1 not applied. No protected split/gold/method changes.

[Detailed validation/security/resources](engineering-preview-validation-2026-12-05.md),
[installation](engineering-preview-installation-2026-12-05.md),
[prospective homelab/collection plan](pre-homelab-pilot-and-collection-2026-12-05.md).

---
## Historical closure matrix below (superseded by latest scoped verdicts)

# EGIS SOC project closure checklist

**Overall: PARTIAL, DEVELOPMENT / PREVIEW.** Engineering progress is not scientific
completion. Đối chiếu [W1–W8 plan](EGIS_SOC_Ke_hoach_8_tuan.md),
[task board](context/TASK_BOARD.md), [research report](final-research-report-2026-12-05.md)
và [actual results](../experiments/final-closure-results-20261205-02.json).

## Status vocabulary

- **DONE:** deliverable xác minh trong đúng scope ghi kèm, không tự mở rộng sang research.
- **PARTIAL:** implementation/draft/proxy có, nhưng deliverable đầy đủ chưa xong.
- **BLOCKED:** prerequisite bên ngoài hoặc bằng chứng/authority chưa đủ.
- **NOT RUN:** chưa thực thi phép đo/experiment đó; không được ghi PASS.
- **OPTIONAL:** không cần mở thêm để đóng critical path hiện tại.
- **OUT OF SCOPE:** không được làm trong phiên hoặc không thuộc bài toán dự án.

## W1 to W8 deliverable reconciliation

| Plan item / task | Status | Actual deliverable and remaining gap |
|---|---|---|
|W1-01 context contract|DONE|Bootstrap/Git/source checks, inherited dirty work preserved|
|W1-02 protocol/RQs|DONE documentation|Approved methodology và scope addenda có; confirmatory execution không suy ra từ approval|
|W1-03 schemas|DONE engineering|Strict schemas/provenance contracts và tests có|
|W1-04 annotation rubric|DONE documentation|Atomicity, S/C/I, source-first facts/adjudication có; genuine annotation thiếu|
|W1-05 dataset/license assessment|DONE documentation|Source matrix có; source admission/independence là gate riêng|
|W1-06 threat model|DONE documentation|Threat surfaces/mitigations có; deployment security chưa đạt|
|W1-07 split/freeze design|PARTIAL overall|Policy/synthetic controls có; final real population/held-out locks chưa đủ|
|W1-08/FU literature|DONE scoped review|Verified matrix/search log có; không tự tuyên bố novelty|
|W1-09 architecture|DONE design|Scoped incident pipeline; không rebuild architecture trong closure|
|W2-01 rights/acquisition/custody|PARTIAL|Existing source grants/custody records có; SOCBED final qualification HOLD|
|W2-02 ingestion/normalization|DONE development engineering|Adapters/tests có; fresh source acceptance và new raw-to-report run chưa có|
|W2-03 evidence identity/store|DONE development engineering|Hashes/scoped IDs/provenance có; immutable original data giữ nguyên|
|W2-04 incident boundaries/bundling|PARTIAL|Scope validators có; fresh SOCBED actual run/incident/tenant membership thiếu|
|W2-05 10–15 fully annotated pilots|BLOCKED research|AI-assisted/exposed development không thay original genuine-gold target|
|W2-06 annotation audit store|DONE development engineering|Separated stores/review paths có; actual human inputs thiếu|
|W2-07 independent critical facts|BLOCKED|Chưa có new genuine source-first reference population|
|W2-08 human S/C/I pairs|BLOCKED|64 proposals/first12 prepared; new genuine judgments 0|
|W2-09 real lineage/splits|BLOCKED fresh|No qualified unused whole component; không chia repetitions để tạo independence|
|W2-10 dataset/annotation QA|PARTIAL|Mechanical audits hoàn tất; source/privacy/human QA gates chưa đủ|
|W2-11 train-only negatives|DONE development engineering|Implementation có; không generate test negatives hoặc training mới|
|W3-00 development contract|DONE engineering|Population-role separation/harness có|
|W3-01 structured/BM25|DONE engineering|Incident/tenant-scoped retrieval có; fresh gold Recall@k/MRR NOT RUN|
|W3-02 TF-IDF+LR|DONE development engineering|Existing V1 baseline có; formal matched held-out score NOT RUN|
|W3-03 pretrained NLI|DONE engineering|Actual backend/pins/semantic traces verified|
|W3-04 benchmark/report v1|DONE diagnostic scope|Saved development artifacts; không final RQ1|
|W4-00 verifier contract|DONE engineering|Three-class output, review separate|
|W4-01 entity/time/event rules|DONE engineering|V6 rules frozen; known-case applicability44/48|
|W4-02 fusion/abstention|DONE engineering|Traces/mandatory review; calibration và independent quality chưa có|
|W4-03 matched V0/V2/V3 diagnostic|DONE diagnostic scope|Historical synthetic/development artifacts; không rerun|
|W4-04 lock dossier|PARTIAL|V5/V6 locks + supplementary reproducibility snapshot; final scientific pre-test locks còn mở|
|W4-05 real pilot RQ1/M2|BLOCKED|Unused qualified human-gold matched population chưa đủ|
|W5-00 retrieval→draft→verification|DONE synthetic actual-model scope|Qwen thật + ModernBERT, cả Compact/Structured|
|W5-01 draft archives|DONE engineering|Actual generated drafts, identities/prompt/config records giữ private|
|W5-02 atomic claims|PARTIAL|Parsing/diagnostics có; new natural atomicity chưa được human adjudicate|
|W5-03 S1/citation diagnostics|DONE engineering|Source-linked evidence/citations trong saved reports|
|W5-04 S2/fork|DONE engineering|Actual S2 retained claims và same draft snapshots có|
|W5-05 omission inventory|DONE engineering|Source-only operational facts, không giả gold|
|W5-06 S3/repair|DONE engineering|Hai repairs/run đều reverified; formal support/coverage chưa human-score|
|W5-07 final report/review surface|PARTIAL|Final reports/UI có; genuine analyst action PENDING|
|W5-08 E2E QA|DONE bounded smoke|3 Qwen +15 Modern calls; normalized synthetic fixture, không fresh generalization|
|W5-CP reproducible checkpoint/package|PARTIAL release|335 extracted pins + actual execution PASS; clean install/portable NOT RUN|
|W5-09 real-pilot RQ2|BLOCKED|Qualified development incidents/independent facts/output human judgments thiếu|
|W6 independent Environment B|BLOCKED|Reserved B unopened; source independence/gold/statistical gates chưa đủ|
|W6 perturbations R1–R6|PARTIAL development|Engineering fixtures/artifacts có; không independent OOD result|
|W6 latency/tokens/peak RAM|PARTIAL|Actual cold/cache-warm observations có; p95/resident-warm/full deployment resources NOT RUN|
|W7 baseline/ablations|PARTIAL|Known-case ablation table có; fresh matched arms NOT RUN|
|W7 annotation agreement|NOT RUN genuine fresh|Không có double-annotation sample/IAA kết quả mới|
|W7 paired uncertainty/calibration|NOT RUN final|Không giả bootstrap CIs từ exposed AI labels|
|W7 final split/method lock and RQ1–RQ3|BLOCKED|Population independence/human gold/pre-test gates chưa hoàn tất|
|W7 analyst human study|OPTIONAL|Không mở study để che critical-path blockers; không claimed time savings|
|W8 academic report|DONE draft with limitations|15 sections, observed results/NA separated; không publication-ready completed research|
|W8 plots/tables/reproducibility|DONE observed-artifact scope|PNG/SVG/JSON/source hashes; versioned supplement|
|W8 API/Streamlit/demo|PARTIAL overall|Existing HTTP/AppTest PASS + actual CLI report; new browser/analyst/live-Splunk demo chưa có|
|W8 source release/installation|PARTIAL|Existing same-host source-only RC executed; no new ZIP, no clean portable install proof|
|W8 final quality/security/resource acceptance|BLOCKED|No selected candidate, independent acceptance, broad-listener remediation or full-deployment profile|
|New SFT/backbone/V7/vector/multi-agent work|OPTIONAL / NOT AUTHORIZED now|Không có fresh residual-error evidence cần mở vòng development mới|
|Autonomous incident detection/remediation|OUT OF SCOPE|Input đã triage; analyst quyết định report|
|Live SIEM/publication/credential or AV changes|OUT OF SCOPE this session|Cần exact separate operational authority; không thực hiện|

## M1 to M4 original milestone verdicts

| Milestone | Status | Reason |
|---|---|---|
|M1 ≥10 complete annotated pilots|BLOCKED original research gate|Không thay bằng synthetic count, accepted-source count hoặc AI-reference parents|
|M2 matched V3/V2 test + errors|PARTIAL|Engineering comparisons/error analysis có; required genuine gold/final fixed population thiếu|
|M3 full pipeline + independent OOD split|PARTIAL|Actual model normalized-input pipeline đã chạy; raw fresh-input/analyst action và genuine independent OOD chưa đủ|
|M4 full RQ1–RQ3/ablations/efficiency/report/GitHub demo|PARTIAL / BLOCKED science|Report/engineering evidence có; formal RQs/acceptance chưa đạt, không publish demo|

## Five separate readiness decisions

| Readiness | Status | Smallest remaining requirement |
|---|---|---|
|A Engineering completion|PARTIAL|Representative raw-bundle→report validation and genuine review, true warm/p95/deployment resource/security/installation qualification; no runtime bug demonstrated by current smoke|
|B Offline prototype readiness|PARTIAL; usable for synthetic technical demo|Same-host actual-model CLI/package PASS; analyst-authenticated workflow and representative real-source acceptance remain open|
|C Scientific completion|BLOCKED|Unused qualified natural population, independent genuine facts/S/C/I, matched runs/statistical gates, independent B|
|D Operational acceptance|NOT READY|Final selection/freeze then fully disjoint acceptance meeting unchanged quality gates; operational security/resources|
|E Homelab integration readiness|NOT READY|A/D gates plus owner-authorized TLS/read-only SIEM/index limits/credential and analyst custody/rollback|

## Owner inputs that genuinely change the critical path

1. **Source evidence, not another generic grant:** actual run/export/sensor receipt,
   analyst incident/scenario/tenant/UTC membership, clocks, privacy and whole-lineage
   disposition for a SOCBED component; otherwise decide on the
   [bounded BOTSv3 acquisition proposal](replacement-source-proposal-2026-12-05.md).
2. **Actual decisions:** first12 item reviews via existing packet, with genuine
   reviewer/review-time/rationale/spans. First12 remains development/nonblind and
   cannot alone unlock fresh independent evaluation.
3. **Operational service owner:** restrict existing Ollama host/origins and verify
   listeners/firewall; do not bypass Defender, change credentials or access reserved
   Windows/APT to manufacture a quick acceptance set.

Qwen availability no longer requires owner intervention for the observed smoke.
New model download/training, another mechanical audit, a new review framework or a
new ZIP will not resolve the remaining source/human/acceptance blockers.

## Minimum ordered path before homelab

1. Qualify one unused whole component and decide its development/acceptance role
   before candidate outputs; preserve disjoint whole-lineage acceptance source.
2. Freeze natural atomic population/evidence/exposure; obtain source-first genuine
   facts and S/C/I judgments, with required independent/blinded review for formal use.
3. Run fresh matched V5/V6/rules/NLI/hybrid development evaluation; retain failures,
   denominators and per-class/safety/review/resource metrics. Do not promote on AI1.0.
4. If selection gates pass, record final candidate and complete final version freeze;
   test on separate unused acceptance component. Failure/NA keeps NOT READY.
5. Validate representative raw input and actual analyst workflow; qualify clean
   installation, security configuration, p50/p95 and combined CPU/RAM/VRAM for real
   API/UI/worker/Ollama deployment boundary. Current sampled worker RSS is not this gate.
6. Only then seek exact read-only homelab connection authority and run bounded
   integration with TLS/query caps/credential custody/rollback. No autonomous remediation.
