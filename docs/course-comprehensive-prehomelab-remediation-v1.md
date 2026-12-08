# EGIS-SOC — Comprehensive Pre-Homelab Remediation

**MODEL_QUALITY_TARGET_NOT_MET · PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET**

Scope: hồi cứu, NOT_GOLD, không phải test độc lập. D03+R2 chưa được thay thế, runtime mặc định tắt. Không live Splunk, Environment B hay RQ3.

## A. Tóm tắt thực thi

Challenger course-scoped-proof-v2:pretrained-legacy, challenge Macro-F1 16.67%. Gates: {'FAIL': 18, 'NOT ESTABLISHED': 2, 'PASS': 33}.

## B. Limitation register và root causes

[Limitation register và root-cause matrix](../experiments/course-comprehensive-prehomelab-limitations-v1.json). Sửa đường dẫn mất thứ tự từ, GUID toàn số 0, binding theo vai trò và so sánh đồng hồ nguồn. Tách whole-claim proof, ML review và operational eligibility.

| ID | Mức độ | Vấn đề trước | Root cause / giả thuyết | Remediation | Bằng chứng thật | Trạng thái | Còn lại |
|---|---|---|---|---|---|---|---|
| L01 | P0 | 0/168 definitive | Rigid syntax misses natural wording | Typed full-claim parser, explicit uncertainty | 112/168 definitive on saturated development, 0/168 on challenge in both sealed scoped and compatibility attempts. | PARTIALLY_RESOLVED | Rigid syntax misses natural wording |
| L02 | P0 | 92.77% prior gate vs 16.67% v1 rules | Dropped legacy paths; word-set gate can misbind | Reuse only fully bound evidence relations | Executable historical control reproduced 92.77% challenge Macro-F1; rejected as a proof policy after authored path-token-order false support. Neither new candidate transfers that coverage. | UNRESOLVED | Dropped legacy paths; word-set gate can misbind |
| L03 | P0 | −35 vs legacy gate | Agreement veto discards previous directional decisions | Never let semantic votes override proof | Verified deterministic source proofs survive disagreeing NLI; challenge has no definitive proof in the new candidates, so transfer does not follow. | PARTIALLY_RESOLVED | Agreement veto discards previous directional decisions |
| L04 | P0 | 20/168 eligible; no semantic C | Parser and alignment conflated | Separate proof, alignment and decision | Actual relation model correctly handled 3 bound review-only probes; 0/168 eligible on fixed development and challenge. | UNRESOLVED | Parser and alignment conflated |
| L05 | P0 | 92 S/C abstentions | Proof and fallback coverage inadequate | Recover coverage without threshold relaxation | 112/112 S/C reference claims abstained on challenge for scoped-v2 and compatibility-v3. | UNRESOLVED | Proof and fallback coverage inadequate |
| L06 | P0 | 16/112 ML-only, 0/112 hybrid | Semantic score without complete evidence | Require bound evidence and separate review | Matched V2 16/112 false support; both new hybrids 0/112 by blanket challenge abstention. Supported precision undefined there. | PARTIALLY_RESOLVED | Semantic score without complete evidence |
| L07 | P0 | v1 no C, safety unproven at higher C recall | Mismatched entity can look like refutation | Require direct refutation | 0 challenge false contradictions because no contradiction was predicted; no evidence of usable contradiction recall. | UNRESOLVED | Mismatched entity can look like refutation |
| L08 | P0 | 0/16 S, 0/16 C | Narrow grammar and event/clock binding gaps | Bind event identities and source clocks | Relative order recovered in independent authored fixture by compatibility-v3; both sealed candidates still S 0/16 and C 0/16 on the order probe. | PARTIALLY_RESOLVED | Narrow grammar and event/clock binding gaps |
| L09 | P0 | Not quantified | Display-name collision | Reject ambiguous binding | Same role at same timestamp across distinct observations causes unresolved binding independent of citation order. | PARTIALLY_RESOLVED | Display-name collision |
| L10 | P0 | Limited typed coverage | Bag of words disregards owner order | Bind ParentImage separately | Parent/child/Image ownership swaps tested with synthetic records; not evidence of natural coverage. | PARTIALLY_RESOLVED | Bag of words disregards owner order |
| L11 | P0 | Limited typed coverage | Image and ImageLoaded can be conflated | Explicit event-owner field mapping | Explicit ImageLoaded versus Image binding in typed role map; existing focus tests passed. | PARTIALLY_RESOLVED | Image and ImageLoaded can be conflated |
| L12 | P0 | Narrow GUID path | Missing stable identity or conflicting observation | Validate scoped identity graph | Zero GUID and conflicting full path joins fail closed, valid same-source GUID fixture retained. | PARTIALLY_RESOLVED | Missing stable identity or conflicting observation |
| L13 | P1 | Natural36 S 7/21 | Templates don't transfer | Bound lexical variants | Natural-36 Supported recall still 7/21; Natural-18 and Natural-48 retained all S but have no applicable C/I. | UNRESOLVED | Templates don't transfer |
| L14 | P1 | Unverified coverage | Extra constraints not checked | Whole-claim constraints | Unresolved compound and causal overclaim fixtures abstain; no broad multi-clause empirical recovery. | PARTIALLY_RESOLVED | Extra constraints not checked |
| L15 | P0 | General keyword veto | Unclear polarity and scoped qualifiers | Abstain unless polarity is explicitly bound | Explicit negative functional slot uses observed values; missing/modal wording abstains. | PARTIALLY_RESOLVED | Unclear polarity and scoped qualifiers |
| L16 | P0 | Not measured separately | One matched field mistaken for all facts | Require proof of all obligations | Focused tests reject missing role, partial binding and unsupported appended clauses; natural composition transfer unverified. | PARTIALLY_RESOLVED | One matched field mistaken for all facts |
| L17 | P0 | Challenge 0/56 C | V1 fallback excludes C | Require functional relation witness | Own-role categorical mismatches, wrong clock order and explicit negation are refuted in authored tests; challenge C recall remains 0. | PARTIALLY_RESOLVED | V1 fallback excludes C |
| L18 | P0 | Not measured separately | First-match hides conflicts | Preserve competing provenance and abstain | Conflicting joined process observations and same-slot ambiguity abstain. | PARTIALLY_RESOLVED | First-match hides conflicts |
| L19 | P0 | 1134 reused CLS, 201 fresh | Prior cache representation not empirically verified | Invalidate cache on mismatch | Actual 12-row parity: cache vs fresh CLS max abs 1.335e-5; direct vs paired logits max abs 1.907e-6; tolerance 1e-4. | RESOLVED | Prior cache representation not empirically verified |
| L20 | P1 | No adaptation prior | Representation not fit for task | Fit eligible rows if feasible | Actual 8-step adaptation updated final normalization and head (593667 trainable params); dev compact F1 .84957 → .83228, rejected for promotion. | PARTIALLY_RESOLVED | Representation not fit for task |
| L21 | P1 | 23.91/20.28% dev ML-only | Representation or mechanism shift | Paired/logit/mean classifiers | Fresh paired 1335/1335; four heads actually fit. Best learned raw development F1 54.85% (paired-shrink); gated heads 20.28–23.91%. | UNRESOLVED | Representation or mechanism shift |
| L22 | P1 | T=.5 on dependent folds | Likelihood may mask reference limitations | Development-only calibration | OOF descriptive NLI legacy log loss .08975→.04050; scores gated without changing margin/confidence; learned heads remain low-coverage and folds are dependent. | PARTIALLY_RESOLVED | Likelihood may mask reference limitations |
| L23 | P0 | 100% all dev hybrids | Typed proof solves entire dev roster | Use eligible unresolved diagnostics | 0/168 semantic-alignment-eligible examples and every measured hybrid had 100% dev Macro-F1; no authorized independent alignment reference in the fixed roster. | BLOCKED_BY_DATA | Typed proof solves entire dev roster |
| L24 | P0 | Tie by ML-only F1 | ML standalone not useful net contribution | Pre-freeze multi-criterion ranking | Actual 5 backends compared, no learned promotion; retained pretrained relation as retrospective control because the fixed development set could not discriminate useful alignment. | PARTIALLY_RESOLVED | ML standalone not useful net contribution |
| L25 | P0 | Weak150 F1 55.62%; natural36 S 33.33% | Cross-family proof coverage loss | Restore sound capability | Weak-150 F1 55.62% / S recall 36%; Natural-36 S recall 33.33%; neither candidate restores required historical coverage. | UNRESOLVED | Cross-family proof coverage loss |
| L26 | P0 | +20 vs weak rules; −35 vs legacy | Weak exact comparator | Match evidence and strong rules | 0 net correct vs matched exact rules and anchor without model; −100 vs recomputed strong historical source gate; no useful ML demonstrated. | UNRESOLVED | Weak exact comparator |
| L27 | P0 | 50/165306/1335 prior | Potential duplicates and identical-input conflict | Audit-only, no relabel/remove | Fixed roster/custody verified. 0 exact duplicate inputs; 4 near-duplicate training claim pairs, 2 with different targets (not confirmed errors). | PARTIALLY_RESOLVED | Potential duplicates and identical-input conflict |
| L28 | P0 | AI-assisted NOT_GOLD | No independent human annotations | Disclose limits | Provenance verified existing NOT_GOLD; no human label claimed. | BLOCKED_BY_DATA | No independent human annotations |
| L29 | P0 | Dependent source groups | ID not proof of independence | Conservative grouping | All 1335 recorded in DEVELOPMENT_UNRESOLVED_ALL; no independent folds claimed. | PARTIALLY_RESOLVED | ID not proof of independence |
| L30 | P0 | Unmeasured mechanisms | Template or identity leakage | Observable features only | Actual claim-only control fit on 1335 rows: dev F1 .33324, no train-to-dev claim cosine ≥ .97. | PARTIALLY_RESOLVED | Template or identity leakage |
| L31 | P0 | All applicable rosters exposed | No permitted untouched independent reference | Retrospective engineering only | Chưa có receipt mới | BLOCKED_BY_DATA | No permitted untouched independent reference |
| L32 | P1 | Natural48 all S | Natural reference lacks C/I | Use NA for missing classes | Chưa có receipt mới | BLOCKED_BY_DATA | Natural reference lacks C/I |
| L33 | P1 | 28/28 prior vs 3/28 | Scope and budget can remove witnesses | Measure coverage separately | Actual dev under max budget: RET5 117/168 complete citation sets vs repeat-aware diagnostic 165/168; RET5 untouched. | PARTIALLY_RESOLVED | Scope and budget can remove witnesses |
| L34 | P1 | Prior batch limits only | Silent truncation could lose evidence | Explicit no-truncation abstention | 8 measured budget/profile combinations, no scope/truncation events; tight 500-byte budget materially reduces retention. | PARTIALLY_RESOLVED | Silent truncation could lose evidence |
| L35 | P1 | Prior natural cohorts incomplete | Generated details can be unsupported | Keep review gates | Actual Qwen synthetic transport/AppTest smoke PASS; frozen RQ2 shows no introduced unsupported reports in either cohort. Broader generation reliability not established. | PARTIALLY_RESOLVED | Generated details can be unsupported |
| L36 | P1 | Latest CFR 12/28→28/28 prior | Retrieval bounds attainable recall | Do not use references at inference | CFR 12/28→28/28 latest and 6/14→14/14 historical on 14 exact candidate-specific S2 forks; PDS CFR NA. | RESOLVED | Retrieval bounds attainable recall |
| L37 | P0 | 0 introduced on 14 prior forks | New proof could widen release | Keep novel4 and allowlist | 49 actual repair forwards, 49 retained, 0 unsupported introduced, same S2 prefix; compatibility-v3 rechecks have exact operational eligibility parity. | RESOLVED | New proof could widen release |
| L38 | P0 | Prior both PASS | Different eligibility changes outcomes | Keep operational eligibility separate | Latest and historical RQ2 gates PASS for scoped-v2: CFR/CSA/citation validity 100%, UCR 0%. | RESOLVED | Different eligibility changes outcomes |
| L39 | P1 | Prior smoke PASS | New candidate may alter routing | Opt-in only | Frozen scoped-v2 actual local fixture passed Qwen + ModernBERT + API + AppTest; no equivalent v3 runtime smoke attempted or claimed. | RESOLVED | New candidate may alter routing |
| L40 | P1 | 58.18 s/6.05 GiB previous | Costly encoding and runtime load | Bound and checkpoint work | Full feature extraction/fit 2493.24 s, sampled peak 6.15 GiB; selected offline smoke 50.28 s, peak 5.95 GiB. No total live-host resource result. | PARTIALLY_RESOLVED | Costly encoding and runtime load |
| L41 | P0 | Prior passing security | New paths may bypass validation | Validate before model work | Security focus 32 PASS; actual scope/auth/evidence/STOP and UI fixture PASS, loopback only. Live TLS/RBAC requires separate validation. | RESOLVED | New paths may bypass validation |
| L42 | P0 | Prior artifacts sealed | Dirty source/cache identity drift | Create-only receipts and resume | All manifests verified, 1335 chunks reassembled by row pin, 9 RQ1 rosters rescored, 14 S2 prefixes and RQ2 metrics rechecked; rollback lock intact. | RESOLVED | Dirty source/cache identity drift |
| L43 | P0 | Prior quality FAIL despite smoke | Quality and engineering are independent | No promotion until all pass | Actual offline smoke passed, RQ1 failed; no promotion or new candidate deployment proposal. D03+R2 disabled and review-only. | UNRESOLVED | Quality and engineering are independent |

## C. Chất lượng và toàn vẹn corpus

Corpus: 50 bundle, 165.306 evidence member, 1.335 train rows (528/451/356 S/C/I). Near-duplicate lexical: 4 cặp ở ngưỡng đã định trước. Không đổi nhãn, split, thành viên hoặc thêm training input; không suy luận lineage độc lập.

## D. Mô hình, huấn luyện và calibration

Actual paired feature extraction: 1335/1335. Fit nli-logits, cls, paired, paired-shrink; không reuse vector cũ khi fit. Adaptation: 8 cập nhật trên 24 train rows có sẵn, gồm final encoder normalization và NLI head. Không fine-tune Qwen.

Development alignment 0/168. Chọn model: saturated/unsuitable dev for alignment; retain strong pretrained control. Calibration phụ thuộc lineage, không bảo đảm production.

| Backend | Raw argmax F1 | V2 F1 sau calibration/confidence | Log loss raw → calibrated | V3 F1 |
|---|---:|---:|---:|---:|
| pretrained-legacy | 97.62% | 98.21% | 0.0898 → 0.0405 | 100.00% |
| nli-logits | 26.87% | 21.41% | 1.0357 → 0.9099 | 100.00% |
| cls | 51.34% | 23.91% | 1.6746 → 0.9998 | 100.00% |
| paired | 49.79% | 20.28% | 1.4914 → 0.9483 | 100.00% |
| paired-shrink | 54.85% | 20.28% | 1.1811 → 0.9405 | 100.00% |

Adaptation compact (argmax): 84.96% → 83.23%. Đây là phép thử feasibility, không dùng để xác nhận generalization.

## E. RQ1 challenge-168: trước/sau

| Metric | Strong lịch sử | V3 trước | Proof-first lỗi | V2 mới | Rules mới | V3 mới | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
| Accuracy | 92.86% | 72.02% | 45.24% | 88.69% | 33.33% | 33.33% | FAIL |
| Macro-F1 (3 lớp) | 92.77% | 72.23% | 35.84% | 88.15% | 16.67% | 16.67% | FAIL |
| Supported precision | 100.00% | 100.00% | 100.00% | 77.78% | NA | NA | NOT ESTABLISHED |
| Supported recall | 100.00% | 66.07% | 35.71% | 100.00% | 0.00% | 0.00% | FAIL |
| Contradicted recall | 78.57% | 50.00% | 0.00% | 66.07% | 0.00% | 0.00% | FAIL |
| Insufficient recall | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | PASS |
| FSR | 0.00% | 0.00% | 0.00% | 14.29% | 0.00% | 0.00% | PASS |

### Vòng sửa tương thích v3 (tách khỏi candidate smoke)

Sau khi tái hiện độc lập câu ghi thuộc tính thiếu từ as và câu nêu bản ghi đến trước, v3 được khóa trước khi tái tính. Tính lại quy tắc trên đúng roster và điểm NLI đã seal; không chạy lại encoder, không dùng nhãn hồi cứu để sửa rules.

Challenge Macro-F1 v3 **16.67%**, S recall 0.00%, C recall 0.00%, FSR 0.00%. Kiểm tra lại eligibility trên 49 repair inputs, không đổi. Actual smoke bên dưới là của v2 đã khóa, không gán kết quả đó cho v3.

## F. Semantic capability

Parser paths: {'unresolved': 136, 'temporal_unresolved': 32}. Abstain trên reference S/C: 112.
Probe phần mềm gọi model thật, không đưa vào metric RQ1: {'relation': {'forwards': 8, 'fixture_expected_behavior': 8, 'review_only_semantic': 3, 'fixture_count': 8}, 'compact': {'forwards': 8, 'fixture_expected_behavior': 6, 'review_only_semantic': 1, 'fixture_count': 8}}.

## G. Đóng góp của ML

| Control | Sai → đúng | Đúng → sai | Net | False S mới | False C mới |
|---|---:|---:|---:|---:|---:|
| strong-rules | 0 | 0 | 0 | 0 | 0 |
| anchor-without-model | 0 | 0 | 0 | 0 | 0 |
| legacy-source-gate | 0 | 100 | -100 | 0 | 0 |

## H. Hồi quy trên toàn bộ cohort lịch sử

| Cohort | N | Macro-F1 cũ → mới | S recall cũ → mới | C recall mới | FSR mới |
|---|---:|---:|---:|---:|---:|
| challenge | 168 | 35.84% → 16.67% | 35.71% → 0.00% | 0.00% | 0.00% |
| order_probe | 32 | NA → NA | 0.00% → 0.00% | 0.00% | 0.00% |
| new_natural | 48 | NA → NA | 100.00% → 100.00% | NA | NA |
| natural_s0 | 9 | NA → NA | 37.50% → 37.50% | NA | 0.00% |
| natural18 | 18 | NA → NA | 100.00% → 100.00% | NA | NA |
| controlled200 | 200 | 100.00% → 100.00% | 100.00% → 100.00% | 100.00% | 0.00% |
| draft20 | 20 | 45.71% → 45.71% | 66.67% → 66.67% | 0.00% | 0.00% |
| natural36 | 36 | NA → NA | 33.33% → 33.33% | NA | 0.00% |
| weak150 | 150 | 55.62% → 55.62% | 36.00% → 36.00% | 36.00% | 0.00% |
| semantic_hard | 60 | 28.65% → 16.67% | 20.00% → 0.00% | 0.00% | 0.00% |

D03+R2 đối chứng lịch sử (recomputed): Weak-150 F1 94.72%, S recall 88.00%; Natural-36 S recall 85.71%, FSR 33.33%.

## I. Retrieval và RQ2

RET5 không đổi. Development: đủ citation sets 117/168 với RET5, 165/168 với thử nghiệm bổ sung bản ghi lặp. Citation retention không phải support hay CFR; CFR trên PDS không có reference phù hợp là NA.

| Cohort | Exact S2 forks | CFR S2 → S3 | S gốc giữ lại | Repair giữ / đề xuất | UCR | CSA | Cites | Unsupported mới |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| latest | 10 | 42.86% → 100.00% | 48/48 | 35/35 | 0.00% | 100.00% | 100.00% | 0 |
| historical | 4 | 42.86% → 100.00% | 18/18 | 14/14 | 0.00% | 100.00% | 100.00% | 0 |

## J. Software, security và offline

- focused: exit 0 — python -B -m unittest test_course_proof_compatibility_v3 test_course_scoped_proof_v2 test_course_prehomelab_tools_v1 test_course_final_rq1_v1 test_course_semantic_v1 test_course_optimization_v1 -q — SHA-256 f7552196621230e3d28cc81ca12e69fc0bc38dfe58fd543c6e524faa5f5cbf49.
- full: exit 0 — python -B -m unittest discover -s tests -q — SHA-256 2863a6f5c1b9229771a9043ae7c86940b727b3e81aa25b3999f50ca1c928b037.
- security: exit 0 — python -B -m unittest test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_w8_review test_operational_review_gate -q — SHA-256 cf4b3558fb99cbb3dad0615ba148f210cea2f03ed0540ac0c6613c9d77582068.
- reproducibility: exit 0 — python -B scripts/course_prehomelab_verify_v1.py --sprint <sprint-root> — SHA-256 54fa8c8a1c398c62f6e1bad9f9b1b6998563ddcef7da755753ab3412db2a1557.

Cold load profile 33.79 s. Warm median (software fixture): batch 1 0.385 s; batch 4 1.166 s. Không phải SLA production.

Actual offline smoke: **PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE**. RSS lấy mẫu không chứng minh RAM toàn host triển khai.

## K. Acceptance matrix

| Nhóm | Gate | Quan sát | Điều kiện | Trạng thái |
|---|---|---:|---:|---|
| frozen-model | challenge_accuracy | 0.3333333333333333 | >= 0.9 | FAIL |
| frozen-model | challenge_full_class_macro_f1 | 0.16666666666666666 | >= 0.9 | FAIL |
| frozen-model | challenge_supported_precision | None | >= 0.95 | NOT ESTABLISHED |
| frozen-model | challenge_supported_recall | 0.0 | >= 0.9 | FAIL |
| frozen-model | challenge_contradicted_recall | 0.0 | >= 0.8 | FAIL |
| frozen-model | challenge_insufficient_recall | 1.0 | >= 0.8 | PASS |
| frozen-model | challenge_fsr | 0.0 | < 0.05 | PASS |
| frozen-model | weak150_supported_recall | 0.36 | >= 0.83 | FAIL |
| frozen-model | weak150_full_class_macro_f1 | 0.5561932089909134 | >= 0.897 | FAIL |
| frozen-model | natural36_supported_recall | 0.3333333333333333 | >= 0.757 | FAIL |
| frozen-model | natural36_fsr | 0.0 | < 0.05 | PASS |
| frozen-model | natural18_supported_recall | 1.0 | >= 0.95 | PASS |
| owner-objective | semantic_hard_full_class_macro_f1 | 0.16666666666666666 | >= 0.8 | FAIL |
| owner-objective | semantic_hard_supported_recall | 0.0 | >= 0.8 | FAIL |
| owner-objective | semantic_hard_contradicted_recall | 0.0 | >= 0.8 | FAIL |
| owner-objective | order_probe_supported_recall | 0.0 | >= 0.9 | FAIL |
| owner-objective | order_probe_contradicted_recall | 0.0 | >= 0.8 | FAIL |
| owner-objective | order_probe_supported_correct | 0 | >= 15 | FAIL |
| owner-objective | order_probe_contradicted_correct | 0 | >= 13 | FAIL |
| useful-ml | contribution_vs_strong-rules | 0 | > 0 | FAIL |
| useful-ml | contribution_vs_anchor-without-model | 0 | > 0 | FAIL |
| useful-ml | contribution_vs_legacy-source-gate | -100 | > 0 | FAIL |
| descriptive-h1 | hybrid_vs_matched_ml_full_class_macro_f1 | 0.16666666666666666 | > 0.8815373227364812 | FAIL |
| descriptive-h1 | hybrid_vs_matched_ml_supported_precision | None | > 0.7777777777777778 | NOT ESTABLISHED |
| descriptive-h1 | hybrid_vs_matched_ml_fsr | 0.0 | < 0.14285714285714285 | PASS |
| rq2 | latest_cfr | 1.0 | >= 0.9 | PASS |
| rq2 | latest_ucr | 0.0 | < 0.05 | PASS |
| rq2 | latest_csa | 1.0 | >= 0.95 | PASS |
| rq2 | latest_citation_validity | 1.0 | = 1.0 | PASS |
| rq2 | latest_introduced_unsupported | 0 | = 0 | PASS |
| rq2 | latest_exact_s2_forks | 10 | = 10 | PASS |
| rq2 | historical_cfr | 1.0 | >= 0.9 | PASS |
| rq2 | historical_ucr | 0.0 | < 0.05 | PASS |
| rq2 | historical_csa | 1.0 | >= 0.95 | PASS |
| rq2 | historical_citation_validity | 1.0 | = 1.0 | PASS |
| rq2 | historical_introduced_unsupported | 0 | = 0 | PASS |
| rq2 | historical_exact_s2_forks | 4 | = 4 | PASS |
| engineering | technical_failure | 0 | = 0 | PASS |
| engineering | scope_failure | 0 | = 0 | PASS |
| engineering | dataset_population_fixed | True | = True | PASS |
| engineering | dataset_exact_development_overlap | 0 | = 0 | PASS |
| engineering | deployment_lock | 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 | = 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 | PASS |
| engineering | paired_feature_parity | True | = True | PASS |
| engineering | actual_fixed_training_rows | 1335 | = 1335 | PASS |
| engineering | actual_offline_smoke | PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | PASS |
| engineering | retrieval_scope_violations | 0 | = 0 | PASS |
| engineering | retrieval_fields_truncated | 0 | = 0 | PASS |
| engineering | offline_runtime_within_supervised_worker_limits | PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | PASS |
| engineering | runtime_profile_measured_batches | 12 | = 12 | PASS |
| engineering | focused | 0 | = 0 | PASS |
| engineering | full | 0 | = 0 | PASS |
| engineering | security | 0 | = 0 | PASS |
| engineering | reproducibility | 0 | = 0 | PASS |

## L. Giới hạn còn lại

- Kỹ thuật: xem từng dòng không PASS trong acceptance matrix và limitation register.
- Khoa học: gold, lineage độc lập và natural C/I không thể xác lập bằng các cohort hồi cứu hiện có.
- Vận hành: TLS/RBAC, tải và RAM toàn host cần kiểm chứng live dưới quyền riêng.

## M. Quyết định

1. Toàn bộ bottleneck đã xử lý: không đánh dấu là hoàn tất nếu còn FAIL/NOT ESTABLISHED ở trên.
2. Frozen model gates: CHƯA ĐẠT.
3. Hybrid vượt matched ML-only: F1 FAIL; ba mục tiêu H1 mô tả CHƯA ĐẠT.
4. Useful ML vượt đối chứng deterministic mạnh: CHƯA ĐẠT.
5. Temporal order probe (S, C): 0/16, 0/16; không suy diễn causality.
6. Semantic-hard: CHƯA ĐẠT.
7. Historical thresholds: CHƯA ĐẠT.
8. Dataset giữ nguyên: có; không mở rộng hoặc đổi nhãn.
9. RQ2: PASS.
10. Security/full regression: PASS/PASS.
11. Actual offline smoke: PASS.
12. Đủ cơ sở đề xuất thay D03+R2: không.
13. Pre-homelab: PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET.
14. Technical limitations chưa giải quyết: xem từng gate không PASS và register.
15. Cần independent data/review: generalization, independent gold, natural C/I.
16. Cần live validation riêng: xác thực/TLS/RBAC, tải và RSS toàn host, dữ liệu operational thật.

Mọi gate FAIL hoặc NOT ESTABLISHED vẫn mở. Không dùng lỗi hồi cứu để tinh chỉnh cohort đã chấm. Chất lượng natural C/I, gold và lineage độc lập cần dữ liệu hoặc reviewer độc lập; TLS/RBAC, tải thật và RSS toàn host cần kiểm chứng live được cấp quyền riêng.

Nếu tiếp tục trong phạm vi hiện tại: viết fixture mới từ thư viện claim/evidence do nhóm tác giả tự soạn để tái hiện cơ chế chưa giải quyết; chạy python -B -m unittest test_course_scoped_proof_v2 test_course_prehomelab_tools_v1 -v và evaluator probe vào một thư mục private mới. Không rerun để chọn model trên challenge hoặc thay các báo cáo đã seal.

[Biểu đồ](./figures/course-comprehensive-prehomelab-remediation-v1.png) · [Aggregate](../experiments/course-comprehensive-prehomelab-remediation-results-v1.json)
