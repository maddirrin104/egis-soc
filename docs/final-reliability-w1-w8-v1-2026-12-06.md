# W1–W8 và M1–M4 — cập nhật final reliability v1

Bổ sung [research report ngày 05-12](final-research-report-2026-12-05.md) và
[task-level checklist 55 dòng](project-closure-checklist-2026-12-05.md). Các
task historical không bị xóa hoặc giả định là đã chạy lại. Mục tiêu gốc từ
[kế hoạch 8 tuần](EGIS_SOC_Ke_hoach_8_tuan.md) và [approved protocol](research-protocol.md).
Cột “pilot” nói về chuẩn bị engineering offline, không phải kết nối SOC.

| Tuần/task gốc | Deliverable thực tế và verification | Trạng thái | Phần còn thiếu | Pilot / formal |
|---|---|---|---|---|
| W1 scope, RQ/hypothesis, architecture, annotation, threat model, data/license, split/baselines | Protocol, annotation + split policy và architecture giữ nguyên; thêm [tier eligibility](final-reliability-source-eligibility-v1-2026-12-06.md) không đổi formal policy. | W1 design **COMPLETE** | Exact final test/metadata roles, qualification và pre-test lock | Không chặn prep / bắt buộc formal |
| W2 parser/normalization, identity/provenance, pilot admission, S/C/I/gold facts, train-only negatives | Accepted PDS manifest; 10 bundles, 162.320 evidence; D03 1.134; DAG chung và held scopes ở [source report](final-reliability-source-eligibility-v1-2026-12-06.md). R2 không thay accepted data. | Engineering **COMPLETE** trong scope; annotated independent pilots **BLOCKED** | Prospective permitted sources, disjoint components, human gold, annotations đầy đủ | Không chặn known-case replay; chặn research/real admission |
| W3 structured/BM25 retrieval, V1/V2, TF-IDF, NLI Recall/F1 | [Retrieval implementation](../src/egis_soc/development_retrieval.py), [development benchmarks](w3-04-development-benchmark-report-2026-11-01.md), D03 head và exposed actual diagnostics trong sprint. | Engineering **COMPLETE**; fresh F1/Recall@k **NOT RUN** | Independent source-first references và fixed evaluation evidence | Không chặn prep / bắt buộc generalization |
| W4 typed entity/event/temporal rules, fusion, V0–V3, RQ1 lock/error analysis | [Frozen V6 lock](../experiments/v6-development-freeze-20261205-01.json), [R1 archival results](v6-r1-reliability-closure-2026-12-06.md), R2 precedence, typed trace and S/C/I accounting. V3 vs V2 vẫn matched trên cùng NLI/checkpoint/evidence/thresholds. | Engineering **COMPLETE** trong scope; formal **NOT RUN** | Independent cohort, V2/V3 locked inputs, paired methodology and eligibility | Không chặn prep / RQ1 required |
| W5 Qwen, atomic extraction, citations, independent facts, S0–S3, constrained reverify, review UI | [Offline pipeline](../src/egis_soc/offline_v6.py), [review runtime](../src/egis_soc/pds01/d03_review_runtime.py), versioned replay reports; không gọi inventory là gold. | Engineering **COMPLETE** cho scoped preview; research **PARTIAL** | Archive identical initial S2 states and S2/S3 forks on held-out references; independent critical facts and citation adequacy | UI vẫn synthetic; RQ2 CFR/UCR/CSA required |
| W6 OOD Environment B, perturbations, profiling, robustness | [Historical profiles and test harness](engineering-preview-validation-2026-12-05.md); actual final-sprint samples ghi riêng; không coi chỉnh IP/host là independent OOD. | Profiling scoped **COMPLETE**; OOD **NOT RUN** | Independent B with rights, deployment/pipeline lineage and gold; target-hardware measurement/no SLA inference | Target hardware required before live / RQ3 required |
| W7 matched baseline/ablation, agreement, calibration, paired inference, analysis and frozen tables | [R1 ablation](v6-r1-reliability-closure-2026-12-06.md), sealed outputs and three-class tables, [stats infrastructure](w7-00-statistical-infrastructure-2026-11-14.md). | Descriptive engineering **COMPLETE**; calibration/agreement/confirmatory **NOT RUN** | Grouped statistics, independent annotation and pre-test simulation approval/eligibility | Not gate for bounded replay / formal yes |
| W8 reproducibility, demo/API/dashboard, paper/report, public-safe artifacts, acceptance | [Existing same-host preview](engineering-preview-installation-2026-12-05.md), source/config pins and [homelab handoff](final-reliability-homelab-handoff-v1-2026-12-06.md), updated reliability report. | Engineering **PARTIAL** overall; report internal, no publication | Clean-machine install, actual TLS/account/tenant scope, authorized pilot, analyst and scientific acceptance | Blocks live deployment / final claims not authorized |
| M1 ≥10 complete annotated pilots | Ten admitted development bundles; parser/schema/annotation and scope tests; zero new human gold | **PARTIAL** | Original annotation and independent eligibility | No / yes |
| M2 V3 vs V2 matched | Prior matched diagnostic infrastructure; R1/R2/D03 remain additional arms | **PARTIAL** | Run primary V3 vs V2 under approved freeze | No / yes |
| M3 E2E plus independent OOD | Actual offline development replay; A/B separation never relaxed | **PARTIAL** | Genuinely independent Environment B, data acceptance | No / yes |
| M4 full RQs, stats, efficiency, demo/public artifact | Same-host demo, public-safe aggregate report and local receipts | **PARTIAL** | RQ1–RQ3 statistical gates and approvals, live integration and any publication only if separately authorized | Conditional preflight / yes |

**Research interpretation:** Weak known-case measurements are useful for finding known
failure mechanisms, not independent acceptance or outside-lineage generalization. The
approved paired methods remain unchanged: RQ1 V3 versus V2 with identical checkpoint
and evidence; RQ2 archive-matched S2/S3 and CFR/UCR/CSA; RQ3 independent B and
prespecified cluster-level inference. Neither engineering success nor a zero observed
FSR on one dependent cohort constitutes a deployment safety estimate.


## Traceability theo từng task (55 mục)

“Pilot” bên dưới là dependency của engineering chuẩn bị/thực thi; “formal” là dependency của scientific claim.

| Task | Planned deliverable | Actual evidence | Status | Remaining dependency | Pilot | Formal |
|---|---|---|---|---|---|---|
| W1-01 | Context/agent contract | Branch/HEAD/bootstrap and Git verification in sprint receipt | Verified | None for scoped work | No | No |
| W1-02 | RQ/protocol | Approved protocol unchanged | Design complete | Pre-test lock/execution | No | Yes |
| W1-03 | Schemas | Existing incident/evidence contracts; R2 trace schema separate | Engineering complete | Fresh schema mapping per source | Per new source | Yes for new sources |
| W1-04 | Annotation rubric | Existing annotation guidelines; explicit NOT_GOLD receipts | Design complete | Independent labeling | No | Yes |
| W1-05 | Dataset/rights | Versioned source eligibility and bounded fallback | Partial | Exact source rights/role for new cohort | No for PDS | Yes |
| W1-06 | Threat model | Existing scoped safeguards; local listener status | Partial target verification | Target network and TLS | Before live | No direct endpoint |
| W1-07 | Split design | Split freeze retained; documented one exposed lineage | Design complete | Authorized disjoint validation and formal split lock | No offline | Yes |
| W1-08 | Literature | Existing scoped literature matrix in historical checklist | Unchanged | Publication reviewer scope | No | Not an execution gate |
| W1-09 | Architecture | Existing architecture; explicit opt-in runtime | Verified design | Target deployment path not exercised | Before live | No |
| W2-01 | Rights/custody | Source eligibility receipt; exact artifact/provider constraints | Partial | Resolver artifacts, rights and privacy | For new data | Yes |
| W2-02 | Ingestion | Canonical PDS manifests exercised by replay | Verified admitted data | No new raw normalization | Before new data | Yes for fresh |
| W2-03 | Evidence identity/store | Scoped resolution + original locator/hash in all replays | Verified PDS | Live-source adapter validation | Before live | Yes for fresh |
| W2-04 | Incident bundling | 10 existing bundles; explicit membership only | Partial | No newly qualified bundle | No offline | Yes |
| W2-05 | Complete annotated pilots | 10 admitted development bundles, not independently annotated | Blocked original criterion | Genuine complete research annotations | No offline | Yes |
| W2-06 | Annotation audit store | Existing store tests + delegated receipts | Engineering verified | True source-first adjudication for fresh data | No offline | Yes |
| W2-07 | Independent critical facts | Source-only inventory is NOT_GOLD | Not run | Independent source-first human facts | No offline | Yes RQ2 |
| W2-08 | Human S/C/I pairs | No new human labels; weak exposed cohort isolated | Not run | Independent double annotation | No offline | Yes RQ1/RQ3 |
| W2-09 | Real lineages/splits | PDS01_ALL, D03 restricted TRAIN lineage | Partial | Unknown protected overlaps outside custody metadata | No offline | Yes |
| W2-10 | Data QA | Counts/roles intact; ten reference discrepancy receipts | Verified known-case scope | Fresh cohort not created | No offline | Yes |
| W2-11 | Train-only negatives | Historical D03 weak recipe retained; no retraining | Complete scoped | New supervision only after eligibility | No | No |
| W3-00 | Development contract | Scope, fixed evidence and pinned label-free pair reconstruction | Verified | Independent assessment role | No offline | Yes |
| W3-01 | Structured/BM25 | Operational retrieval with fixed top 3 | Verified | Fresh recall with independent evidence | No offline | For fresh claims |
| W3-02 | TF-IDF/LR | Same-cohort D03 lexical baseline | Executed | No independent quality | No | For generalization |
| W3-03 | Pretrained NLI | Pinned local ModernBERT, actual forward | Executed | No independent quality | No | For generalization |
| W3-04 | Benchmark | Matched metrics, per-source and one component table | Executed descriptive | Fresh eligible cohort | No offline | Yes |
| W4-00 | Verifier contract | DecisionTrace v2 and boundary regressions | Verified | Target service deadline/worker | Before live | No |
| W4-01 | Entity/time/event rules | R1 strict clocks/entities retained; R2 proof precedence | Verified scoped | Broader source grammar not claimed | No offline | Fresh evidence required |
| W4-02 | Fusion/abstention | Same-population archival vs clarified metrics | Verified | Calibrated confidence not claimed | No offline | Do not replace formal metrics |
| W4-03 | Matched diagnostic | Rule-only/compact NLI/V6/learned heads and hybrid rows | Executed descriptive | Not prespecified confirmatory comparison | No | Yes |
| W4-04 | Lock dossier | Prior V3 dossier + distinct R2 source lock | Partial | Confirmatory pre-test locks | No offline | Yes |
| W4-05 | Real-pilot RQ1 | No authorized protected scoring | Not run | Matched V3/V2 held-out inputs and gold | No offline | Yes |
| W5-00 | Full inference path | Three end-to-end admitted-bundle development replays | Verified | No live source path | Before live | No |
| W5-01 | Draft archives | Three sealed local reports with actual Qwen and raw provenance | Verified | Held-out drafts must be prepared custodian-blind | No offline | Yes |
| W5-02 | Atomic claims | Actual parse/repair reports + unsupported grammar flagged | Verified scoped | Independent atomicity rubric for fresh labels | No offline | Yes |
| W5-03 | S1/citations | Citation/tenant/evidence integrity verified in replay | Verified scoped | Human citation support absent | No offline | Yes RQ2 |
| W5-04 | S2/fork | Offline S2/S3 candidates emitted | Partial | Historical formal archive pairing never run here | No offline | Yes |
| W5-05 | Omission inventory | Source-only operational inventory and ranking used | Verified engineering | No independent reference facts; CFR NA | No offline | Yes |
| W5-06 | S3/reverify | Six repairs rechecked and review routed | Verified engineering | No reference UCR or CSA | No offline | Yes |
| W5-07 | Report/review | Evidence-proven vs semantic hypothesis split in R2 report | Verified offline | Preview stays synthetic; target analyst acceptance | Before live | For analyst claims |
| W5-08 | E2E QA | Citation/provenance boundaries and focused/full validation receipts | Verified scoped | Target operational fault drills | Before live | No |
| W5-CP | Checkpoint | Review-only config/source/model pins and commands | Verified same host | No portable wheelhouse/clean-host run | Before portability claim | For reproducibility |
| W5-09 | Real-pilot RQ2 | No formal held-out S2/S3 scoring | Not run | Identical S2 archive forks and primary reference outcomes | No offline | Yes |
| W6-B | Environment B | Preserved protected; no acquisition or inference | Not run | Genuinely independent qualified Environment B | No offline | Yes RQ3 |
| W6-R1–R6 | Perturbations | Historical robustness framework retained, not rerun | Inherited engineering | Independent B not approximated by perturbations | No | Separate evidence |
| W6-profile | Latency and peak RAM | Actual CPU model load, pipeline stages and sampled RSS | Verified host samples | Target deployment measurement/stable tails | Before live | Not a confirmatory RQ |
| W7-baseline | Baselines/ablations | Historical R1 ablations + actual matched focused population | Executed descriptive | Disjoint assessment | No offline | Yes |
| W7-agreement | Annotation agreement | No new human annotation | Not run | Double annotation and agreement/adjudication | No offline | Yes |
| W7-stat | Uncertainty/calibration | No pairwise CI reported for one dependent component | Not run formal | Approved grouped analysis/screening | No offline | Yes |
| W7-lock | Final lock/RQ tests | No experiment role or protocol changed | Not run formal | Custodian and method lock | No offline | Yes |
| W7-study | Analyst human study | No analyst-time claim | Not run optional | Independent reviewer/actual study if pursued | No | Optional |
| W8-report | Academic report | New supplement and scoped acceptance decision | Complete draft | Original scientific runs pending | No offline | Yes for conclusions |
| W8-tables | Tables and reproducibility | Private JSON/seals and aggregate Markdown | Verified scoped | Independent results not available | No offline | Yes for formal tables |
| W8-UI | API/Streamlit/demo | Existing preview retained; R2 offline only | Partial deployment | Do not enable raw-data intake on preview | Before live | No |
| W8-install | Packaging/install | Immutable model/config IDs, existing same-host package | Partial portability | Target clean venv, verified offline wheelhouse | Before wider rollout | Artifact-dependent |
| W8-accept | Final quality and resources | Exposed tests/profiling + staged homelab handoff | Provisional engineering | Fresh disjoint assessment and target authority/security | Before live | Yes |
