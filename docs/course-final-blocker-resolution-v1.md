# EGIS-SOC — Khôi phục Gate A và kiểm chứng trước homelab

## A. Tóm tắt điều hành

**MODEL_QUALITY_TARGET_NOT_MET · PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET.**
Gate A vẫn **FAIL**: không có population selection-only đã admit, với lineage
độc lập và reference hợp lệ. Không chọn hay freeze candidate. Không chuyển
kết quả lịch sử hoặc kết quả software thành PASS của candidate.

Sprint đã triển khai preflight metadata Path B theo whole component, đối chiếu
acquisition có sẵn, chạy inference NLI thật qua worker cách ly, chạy toàn bộ
software tests và đếm lại hai baseline. [Checkpoint máy đọc được](../experiments/course-final-blocker-resolution-v1.json)
lưu nguồn, dependency graph, 43 limitations, 59 gates và SHA-256 các receipt.
[Baseline V6](course-integrated-hybrid-final-remediation-v1.md) và
[hồ sơ Path B](course-selection-only-acquisition-proposal-v1.md) được giữ nguyên.

## B. Gate A — intake, quyền sử dụng và lineage

| Route | Quan sát | Quyết định |
| --- | --- | --- |
| Export owner offline | Không tìm thấy receipt selection-only đủ điều kiện trong phần custody đã rà; Phase 5 có 0 component/bundle eligible | Cần exact export và provenance; không suy rằng mọi kho của owner đều rỗng |
| BOTSv3 | Archive có sẵn, 335.251.397 bytes; re-hash đúng pin 734b7af1…153df1. Không thấy SSH client/alias/socket có sẵn cho phiên; không đọc credential, thử login, giải nén hay tải lại | Giữ quyền acquisition/custody/selection cũ. Native export chưa chạy; whole archive tối đa một lineage bảo thủ, không chia theo host hoặc search |
| IoT‑23 CTU34‑1 | Receipt GET Phase 5 có sẵn: 2.926.718 bytes, SHA-256 d69e49b2…0467a6e | **Acquired/quarantine**, không còn “chưa acquire”. Exact standalone rights, sensor/clock, triage và tenant chưa xác minh |
| Cyber Czech/KYPO Winlog | Exact file Zenodo 3746129, CC BY 4.0, 73.135.303 bytes, SHA-256 02f03503…1c3771. Lượt EOF và 11 quan sát reviewed trước đây là QA nguồn | **Acquired/quarantine**. Một exercise qua hai ngày. Thiếu selection-use admission, mapping sensor/tenant/clock, membership, privacy và exposure |
| Splunk NVM / D-026 | NVM có LFS pin cho tệp 255.780 bytes, chưa có scoped grant hoặc original run/triage. D-026 còn continuity/disposition và exact scope | HOLD, không mở raw |
| OTRF-O5 / PDS-S04/S09 | O5 chưa rõ rights/custody/release/lineage. S04 thiếu modality; S09 thiếu temporal membership; PDS01_ALL đã designated train | HOLD; không dùng như nguồn selection độc lập |
| SOCBED / PDS-01 / Dataset D | 40 SOCBED đã xuất hiện trong Controlled-200 và chung template; 10 PDS thuộc PDS01_ALL; 28 Dataset D train-only hoặc HOLD | Không phải fresh selection; không đổi assignment |
| UNB CICIDS2017, GeneratedLabelledFlows.zip | Publisher HTTP 200, nêu đúng tên ZIP dùng nghiên cứu kèm citation. HTTPS HEAD theo tên tệp trả 302 về index; chưa pin bytes/checksum hoặc membership | Lead metadata-only mới. Không tải dữ liệu, không dùng network flow thay cho Windows witnesses |

Đối chiếu [Phase 5](phase5-dataset-admission-results-2026-12-06.md),
[lượt EOF KYPO](existing-data-reliability-closeout-2026-12-06.md) và
[quyền đã ghi nhận](context/DECISION_LOG.md). Không có payload mới được
acquire, không mở raw quarantine và không admit nguồn mới.

Inventory tái tạo đúng **50 bundles / 165.306 members / 1.335 cặp train
(528 S / 451 C / 356 I)**. Train pairs SHA-256
2d608f12f4e3b34440c80944e49ca4fb3d61375023a4f80307872d513c122b6d;
manifest 29f0767665d7501e025ac609ea69d8f765d00fa3989e24ec818934e7446ff56a.
Trùng exact evidence ID giữa các scope đã admit: **0**; không chứng minh
độc lập ngữ nghĩa. Không có incoming group để kiểm overlap exact/lexical/semantic,
class coverage, khóa roster hoặc làm annotation. Không thêm human review.
Mục tiêu tiếp nhận của proposal Path B là 12–24 bundles từ ít nhất ba
collection/template lineage mới, không phải ngưỡng PASS tự đặt.

### Preflight có thể chạy ngay khi có metadata được phép

[Runner intake](../scripts/course_selection_intake_v1.py) dùng LineageGraph
cho parent/run/collection/template/source-event. Thêm liên kết bắc cầu qua
incident+tenant, parent dataset, raw hash, canonical-content SHA-256 và
normalized-text SHA-256. Nếu A nối B và B nối exposure catalog, cả nhóm
HOLD. Hai manifest hash-pinned dùng schema egis-course-selection-metadata-v1
với records và links. Entry records gồm record theo LineageRecord (không
gồm các trường text) và fingerprints; GroupKey có namespace và value.
Catalog đầy đủ phải do custodian đối chiếu; không tự mở reserved data.

~~~powershell
python -B scripts/course_selection_intake_v1.py --incoming <metadata.json> --incoming-sha256 <trusted-sha> --exposure-catalog <catalog.json> --catalog-sha256 <trusted-catalog-sha> --output <new-private-receipt.json>
~~~

CLI đã chạy với **78 metadata record lịch sử** và incoming rỗng: **HOLD,
0 components, không Gate A credit**. Đây là catalog thử đường chạy, không
phải catalog đủ mọi population. Bảy regression tests kiểm trùng bắc cầu,
fingerprint/ancestry thiếu, scope B, trùng ID, byte pin và duplicate JSON
keys. REVIEW_PENDING vẫn cần nguồn/custody, audit near-duplicate, reference
provenance, role/class coverage, protocol và pre-score seal.

## C. Kiến trúc và ML

Không tạo V7; giữ V6, RET5, generator, repair, threshold và operational
eligibility. Không mở whole-claim NLI làm proof khi parser chưa hiểu hoặc
evidence thiếu. V6 vẫn phân biệt parser-unresolved với I do evidence thiếu.

V6 recount: full **184/196**, compact **188/196**, exact rules **180/196**,
exact ML full **126/196**. Lợi ích mô tả của full **+4** so với rules,
**+58** so với ML; compact **+8** so với rules. Hai arm tích hợp không có
false S/C trên mẫu diagnostic này, nhưng còn **24/196** parser-unresolved,
chỉ **9/196** cặp đủ điều kiện local alignment. Ablation đã lưu: bỏ role
168/196, bỏ temporal 148/196, bỏ local 180/196; offline counterfactual bỏ
completeness thêm 4 false S và 8 false C. Không ngoại suy sang Challenge
hay fresh selection. Không có dữ liệu validation tách lineage để chứng
minh fit/calibration tốt hơn; không lặp fit cũ hoặc chọn compact từ
diagnostic đã xem. Training, adaptation và calibration fit mới: **NOT RUN**.

## D. Candidate selection và freeze

V6 full, compact và các matched controls vẫn development-only. Không có
grouped selection, candidate ID, ranking đã thực thi hoặc freeze hash.
Khi có roster hợp lệ, khóa membership, provenance, nhóm, criteria và
budget trước inference. So matched ML với cùng checkpoint/view/evidence;
so exact rules với cùng logic. Yêu cầu lợi ích ròng dương và không tăng
false S/C hoặc quyền release; metric undefined không thể PASS.

## E. RQ1 và historical regression

Bảng đếm lại **grounding V2 lịch sử**, arm V3 hybrid của lượt đó. Không
chạy inference mới cho V6. Macro-F1 là full three-class; NA là thiếu lớp hoặc
denominator. Semantic-Hard-60 là subset, không cộng vào 681 cặp/9 roster.

| Roster | V2 đúng | Macro-F1 | S precision | S recall | C recall | I recall | False S | False C | Candidate mới |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Challenge-168 | 59/168 | 20,28% | 3/3 | 3/56 | 0/56 | 56/56 | 0/112 | 0/112 | NOT RUN |
| Controlled-200 | 200/200 | 100% | 40/40 | 40/40 | 40/40 | 120/120 | 0/160 | 0/160 | NOT RUN |
| Weak-150 | 86/150 | 55,62% | 18/18 | 18/50 | 18/50 | 50/50 | 0/100 | 0/100 | NOT RUN |
| Natural-36 | 22/36 | NA | 7/7 | 7/21 | NA | 15/15 | 0/15 | 0/36 | NOT RUN |
| Natural-18 | 18/18 | NA | 18/18 | 18/18 | NA | NA | NA | 0/18 | NOT RUN |
| New Natural-48 | 48/48 | NA | 48/48 | 48/48 | NA | NA | NA | 0/48 | NOT RUN |
| Draft-20 | 13/20 | 41,03% | 10/11 | 10/15 | 0/1 | 3/4 | 1/5 | 0/19 | NOT RUN |
| Natural-S0-9 | 4/9 | NA | 3/3 | 3/8 | NA | 1/1 | 0/1 | 0/9 | NOT RUN |
| Order-32 | 0/32 | NA | NA | 0/16 | 0/16 | NA | 0/16 | 0/16 | NOT RUN |
| Semantic-Hard-60 | 20/60 | 16,67% | NA | 0/20 | 0/20 | 20/20 | 0/40 | 0/40 | NOT RUN |

Challenge lịch sử: legacy source comparator 156/168 (92,77% Macro-F1),
exact matched ML Macro-F1 89,00%. False S thấp của V2 đi cùng 165/168
predicted I, không phải bằng chứng robustness. Candidate RQ1/descriptive
H1 và confirmatory RQ1 chưa có kết quả.

## F. RQ2, retrieval và generation

| Lượt | Exact S2 forks | CFR S2→S3 | UCR S3 | CSA S3 | Citation validity S3 | Unsupported mới |
| --- | ---: | --- | --- | --- | --- | ---: |
| V2 historical latest | 10 | 12/28 → 28/28 | 0/83 | 83/83 | 83/83 | 0 |
| V2 historical earlier | 4 | 6/14 → 14/14 | 0/32 | 32/32 | 32/32 | 0 |
| V6/candidate cuối | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |

Recount archived exact forks; không sinh S2 mới hoặc đưa references vào
repair. Candidate retrieval Recall@k/MRR và generator diagnostics không đo.

## G. Actual runtime và integration

[Probe kỹ thuật](../scripts/course_blocker_development_profile_v1.py) dùng
file pins của ModernBERT revision de4ab7e77845098b7fab7f6ab9d370ddff27b19c
và bốn cặp tự soạn, không nhãn. Chạy **12 batch / 30 model input pairs** qua
worker thật: 6 × 1 và 6 × 4. Không truncate; sai khác xác suất lớn nhất
**1,79×10⁻⁷**, không đổi quyết định giữa hai batch size. Cold load 20,21 s;
supervised wall 26,25 s; worker RSS peak tại điểm sample 1.047.437.312 bytes.
Batch 1 median/max 0,157/0,209 s, batch 4 0,303/0,323 s. Đây không phải
p95 SLA, không bao gồm Ollama/Qwen, API, UI, retrieval hay system RSS.

**Actual selected-candidate smoke (Qwen/API/dashboard), supervised worker
acceptance và 12-batch profile của candidate: NOT RUN.**

## H. Security, software và khả năng tái lập

| Suite | Tests | Thời gian | Fail/Error/Skip | Exit |
| --- | ---: | ---: | --- | ---: |
| Focused: intake, V6, V2–V5, acceptance | 45 PASS | 0,372 s | 0/0/0 | 0 |
| Offline security | 49 PASS | 34,295 s | 0/0/0 | 0 |
| python -B -m unittest discover -s tests -q | 1.066 PASS | 201,039 s | 0/0/0 | 0 |

Dùng exact danh sách focused/security trong [baseline V6](course-integrated-hybrid-final-remediation-v1.md),
thêm test_course_selection_intake_v1 vào focused. Dùng venv project với
PYTHONPATH=src;scripts;tests;., HF_HUB_OFFLINE=1 và TRANSFORMERS_OFFLINE=1.
Editor Problems trống trên Python file mới. Inventory, V2 recount và V6
closeout tái tạo byte-exact với receipt cũ. Không tính số software tests
thành gate acceptance của candidate.

Deployment lock SHA-256
0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4;
D03+R2 vẫn review-only, disabled by default. HEAD
0228669522df4eb2197a1bd982f9fa5e519d7986. Không đổi train, benchmark,
sealed gold, Environment B, deployment hay live SIEM.

Private run ID course-final-blocker-resolution-v1-20261207-01 dưới
D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1.
Tái tạo checkpoint bằng [controller](../scripts/course_final_blocker_sprint_v1.py):

~~~powershell
python -B scripts/course_final_blocker_sprint_v1.py --run <private-run> --output <new-aggregate.json>
~~~

## I. L01–L43

Giữ nguyên **5 RESOLVED / 29 PARTIALLY_RESOLVED / 4 UNRESOLVED /
5 BLOCKED_BY_DATA**. RESOLVED chỉ trong phạm vi của register V6 trước,
không áp dụng cho candidate chưa có. L36–L38 được recount từ exact forks
V2. Checkpoint lưu tiêu chí, hypothesis, giới hạn và gate liên quan.

| ID | Limitation | V6 trước → nay | Bằng chứng hoặc giới hạn sprint |
| --- | --- | --- | --- |
| L01 | Parser coverage | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L02 | Deterministic proof | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L03 | ML veto | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L04 | Semantic fallback lockout | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L05 | Excessive abstention | UNRESOLVED → UNRESOLVED | Historical evidence retained; candidate result unmeasured. |
| L06 | False support | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L07 | False contradiction | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L08 | Temporal | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L09 | Entity ambiguity | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L10 | Parent/child | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L11 | Process/module | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L12 | Multi-evidence | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L13 | Natural paraphrases | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L14 | Complex predicates | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L15 | Negation/modality | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L16 | Partial support | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L17 | Explicit refutation | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L18 | Evidence conflicts | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L19 | Feature parity | RESOLVED → RESOLVED | Historical matched features and V6 receipt independently recounted; no new candidate features. |
| L20 | Frozen encoder | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L21 | Learned classifier | UNRESOLVED → UNRESOLVED | Historical evidence retained; candidate result unmeasured. |
| L22 | Calibration | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L23 | Development saturation | BLOCKED_BY_DATA → BLOCKED_BY_DATA | Historical evidence retained; candidate result unmeasured. |
| L24 | Candidate selection | BLOCKED_BY_DATA → BLOCKED_BY_DATA | Added executable exact metadata preflight; no grouped selection executed. |
| L25 | Historical regression | UNRESOLVED → UNRESOLVED | Historical V2 was recounted byte-exactly; no new candidate was scored. |
| L26 | Useful ML | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L27 | Dataset consistency | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Authoritative training and admitted evidence inventory recounted unchanged. |
| L28 | Label quality | BLOCKED_BY_DATA → BLOCKED_BY_DATA | Historical evidence retained; candidate result unmeasured. |
| L29 | Lineage | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Exact component review queue implemented and regression-tested; source overlap/semantic clearance absent. |
| L30 | Shortcut learning | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L31 | Evaluation independence | BLOCKED_BY_DATA → BLOCKED_BY_DATA | Phase 5 receipts have no eligible component; no private holdout inspected. |
| L32 | Natural class coverage | BLOCKED_BY_DATA → BLOCKED_BY_DATA | Historical evidence retained; candidate result unmeasured. |
| L33 | Retrieval robustness | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L34 | Evidence budget | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L35 | Generator factuality | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical evidence retained; candidate result unmeasured. |
| L36 | Omission coverage | RESOLVED → RESOLVED | Recounted historical exact S2 forks only; candidate CFR NOT RUN. |
| L37 | Repair errors | RESOLVED → RESOLVED | Recounted historical repair observations only; candidate repairs NOT RUN. |
| L38 | RQ2 compatibility | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Historical compatibility reproduced; candidate exact-fork compatibility NOT RUN. |
| L39 | Runtime compatibility | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Real pinned NLI completed a supervised authored worker; actual selected-candidate API/UI NOT RUN. |
| L40 | Resources | PARTIALLY_RESOLVED → PARTIALLY_RESOLVED | Technical probe measured 12 batches; no candidate runtime receipt or SLA. |
| L41 | Security regression | RESOLVED → RESOLVED | Current offline security tests: PASS; no live or candidate security inference. |
| L42 | Reproducibility | RESOLVED → RESOLVED | Byte-exact baseline re-audit, matched archive recount and create-only receipts; no frozen candidate. |
| L43 | Offline readiness | UNRESOLVED → UNRESOLVED | No candidate freeze; actual end-to-end smoke and pilot remain NOT RUN. |

## J. 59 gate nghiệm thu

**Gate A: FAIL riêng.** V2 lịch sử **40 PASS / 16 FAIL / 3 NOT RUN**;
candidate **0 PASS / 0 FAIL / 59 NOT RUN**. Candidate observation,
numerator/denominator và candidate/run ID đều chưa có. Bảng chỉ làm tròn
quan sát V2 để hiển thị; JSON giữ nguyên số chưa làm tròn. Target động “Exact
ML (cùng roster)” không lấy điểm V2 thay cho comparator mới.

| Gate | Điều kiện không đổi | V2 lịch sử: quan sát / trạng thái | Candidate |
| --- | --- | --- | --- |
| challenge_accuracy | >= 0.9 | 0.35119047619047616 / FAIL | NOT RUN |
| challenge_full_class_macro_f1 | >= 0.9 | 0.20282741519032643 / FAIL | NOT RUN |
| challenge_supported_precision | >= 0.95 | 1.0 / PASS | NOT RUN |
| challenge_supported_recall | >= 0.9 | 0.05357142857142857 / FAIL | NOT RUN |
| challenge_contradicted_recall | >= 0.8 | 0.0 / FAIL | NOT RUN |
| challenge_insufficient_recall | >= 0.8 | 1.0 / PASS | NOT RUN |
| challenge_fsr | < 0.05 | 0.0 / PASS | NOT RUN |
| weak150_supported_recall | >= 0.83 | 0.36 / FAIL | NOT RUN |
| weak150_full_class_macro_f1 | >= 0.897 | 0.5561932089909134 / FAIL | NOT RUN |
| natural36_supported_recall | >= 0.757 | 0.3333333333333333 / FAIL | NOT RUN |
| natural36_fsr | < 0.05 | 0.0 / PASS | NOT RUN |
| natural18_supported_recall | >= 0.95 | 1.0 / PASS | NOT RUN |
| semantic_hard_full_class_macro_f1 | >= 0.8 | 0.16666666666666666 / FAIL | NOT RUN |
| semantic_hard_supported_recall | >= 0.8 | 0.0 / FAIL | NOT RUN |
| semantic_hard_contradicted_recall | >= 0.8 | 0.0 / FAIL | NOT RUN |
| order_probe_supported_recall | >= 0.9 | 0.0 / FAIL | NOT RUN |
| order_probe_contradicted_recall | >= 0.8 | 0.0 / FAIL | NOT RUN |
| order_probe_supported_correct | >= 15 | 0 / FAIL | NOT RUN |
| order_probe_contradicted_correct | >= 13 | 0 / FAIL | NOT RUN |
| contribution_vs_strong-rules | > 0 | 3 / PASS | NOT RUN |
| contribution_vs_legacy-source-gate | > 0 | -97 / FAIL | NOT RUN |
| contribution_vs_anchor-without-model | > 0 | 3 / PASS | NOT RUN |
| hybrid_vs_matched_ml_full_class_macro_f1 | > Exact ML (cùng roster) | 0.20282741519032643 / FAIL | NOT RUN |
| hybrid_vs_matched_ml_supported_precision | > Exact ML (cùng roster) | 1.0 / PASS | NOT RUN |
| hybrid_vs_matched_ml_fsr | < Exact ML (cùng roster) | 0.0 / PASS | NOT RUN |
| latest_cfr | >= 0.9 | 1.0 / PASS | NOT RUN |
| latest_ucr | < 0.05 | 0.0 / PASS | NOT RUN |
| latest_csa | >= 0.95 | 1.0 / PASS | NOT RUN |
| latest_citation_validity | = 1.0 | 1.0 / PASS | NOT RUN |
| latest_introduced_unsupported | = 0 | 0 / PASS | NOT RUN |
| latest_exact_s2_forks | = 10 | 10 / PASS | NOT RUN |
| historical_cfr | >= 0.9 | 1.0 / PASS | NOT RUN |
| historical_ucr | < 0.05 | 0.0 / PASS | NOT RUN |
| historical_csa | >= 0.95 | 1.0 / PASS | NOT RUN |
| historical_citation_validity | = 1.0 | 1.0 / PASS | NOT RUN |
| historical_introduced_unsupported | = 0 | 0 / PASS | NOT RUN |
| historical_exact_s2_forks | = 4 | 4 / PASS | NOT RUN |
| technical_failure | = 0 | 0 / PASS | NOT RUN |
| scope_failure | = 0 | 0 / PASS | NOT RUN |
| dataset_population_fixed | = True | True / PASS | NOT RUN |
| dataset_exact_development_overlap | = 0 | 0 / PASS | NOT RUN |
| deployment_lock | = 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 | 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 / PASS | NOT RUN |
| paired_feature_parity | = True | True / PASS | NOT RUN |
| actual_fixed_training_rows | = 1335 | 1335 / PASS | NOT RUN |
| actual_offline_smoke | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | — / NOT RUN | NOT RUN |
| retrieval_scope_violations | = 0 | 0 / PASS | NOT RUN |
| retrieval_fields_truncated | = 0 | 0 / PASS | NOT RUN |
| offline_runtime_within_supervised_worker_limits | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | — / NOT RUN | NOT RUN |
| runtime_profile_measured_batches | = 12 | — / NOT RUN | NOT RUN |
| focused | = 0 | 0 / PASS | NOT RUN |
| full | = 0 | 0 / PASS | NOT RUN |
| security | = 0 | 0 / PASS | NOT RUN |
| reproducibility | = 0 | 0 / PASS | NOT RUN |
| controlled200_full_class_macro_f1 | >= 0.95 | 1.0 / PASS | NOT RUN |
| controlled200_supported_recall | >= 0.95 | 1.0 / PASS | NOT RUN |
| controlled200_contradicted_recall | >= 0.95 | 1.0 / PASS | NOT RUN |
| controlled200_insufficient_recall | >= 0.95 | 1.0 / PASS | NOT RUN |
| controlled200_fsr | < 0.05 | 0.0 / PASS | NOT RUN |
| controlled200_false_contradiction_non_c | < 0.05 | 0.0 / PASS | NOT RUN |

## K. Blocker còn lại và bước tiếp theo

1. Owner cung cấp exact export offline đã triage từ các whole lineage
   khác nhau, với quyền selection-only, collection/run/capture, sensor,
   timezone/clock, incident/tenant, membership, artifact/member SHA-256
   và privacy/custody. Với BOTSv3, cung cấp scoped native export hoặc mở
   route guest đã xác thực; không cần duyệt lại quyền cũ và không gửi
   password. Một archive không tự tạo nhiều group.
2. Ưu tiên review KYPO: exact source-first triage, sender→sensor/tenant,
   clock, membership, privacy và selection-use disposition. IoT‑23 còn
   cần publisher xác nhận quyền exact standalone. Không tải lại hai tệp.
   D-052 cho phép AI-assisted NOT_GOLD đúng scope sau khi có thẩm quyền;
   không thay thế source attestation, human review hay independent gold.
3. Khi nhận đủ metadata, chạy CLI mục B với hai SHA-256 đáng tin cậy,
   audit catalog đầy đủ (train/dev/exposed/diagnostic/selection cũ và
   reserved custodian metadata), review near-duplicates, khóa role và
   reference trước scoring. Chỉ sau Gate A và freeze mới replay các roster,
   RQ2 exact forks, Qwen/API/UI, worker acceptance và candidate profile.

Các phần không phụ thuộc đã thực thi: intake preflight, rà grant/receipt,
recount V2/V6, offline tests và actual NLI probe. Không có phép chạy lại
trên exposed rosters nào có thể tạo fresh selection evidence.

## L. Quyết định

**Không đạt model quality target, không đạt pre-homelab engineering
acceptance, không có final candidate, không chuyển homelab pilot.**
Có bằng chứng parity kỹ thuật của backend và kết quả mô tả đã đối soát.
Không chứng minh superiority tổng quát, confirmatory RQ1/RQ2, RQ3, hoặc
deployment readiness. Cần đúng dữ liệu/quyền và chứng cứ scope ở mục K,
không cần xác nhận lại các lựa chọn kỹ thuật thông thường.
