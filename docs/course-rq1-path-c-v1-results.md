# Path C v1 — Kết quả RQ1 hồi cứu và nghiệm thu model

**MODEL_QUALITY_TARGET_NOT_MET.** V7 Compact đã được select/freeze để đánh giá, không phải để triển khai. Gate A **FAIL**, confirmatory H1 **NOT ESTABLISHED**. Đây là so sánh kỹ thuật trên benchmark đã phơi nhiễm, NOT_GOLD, không phải kết quả held-out.

[Owner decision](../experiments/course-rq1-path-c-v1-owner-approval.json) · [Phương pháp nguyên byte](course-rq1-path-c-engineering-v1-proposal.md) · [Candidate lock](../experiments/course-rq1-path-c-v1-candidate-lock.json) · [Selection receipt](../experiments/course-rq1-path-c-v1-selection.json) · [Kết quả JSON và đủ 59 gate](../experiments/course-rq1-path-c-v1-results.json)

## 1. Phê duyệt, selection và freeze

Owner phê duyệt đúng SHA-256 b1f469480f3077ed94c5b87be5b4c185edbb4d971f9f7c701c0ca794c563afeb; hash được kiểm trước khi ghi nhận quyết định. Không đổi proposal, protocol, Gate A, labels, ngưỡng, membership hoặc deployment lock. Selection chỉ dùng diagnostic-196 và development-168 từ receipt đã kiểm, không dùng historical outcome.

| Arm | Đúng / 196 | Macro-F1 | Net vs exact rules | Net vs matched ML | Development-168 |
| --- | --- | --- | --- | --- | --- |
| v6-full | 184/196 | 94.32% | 4 | 58 | 168/168 |
| v6-compact | 188/196 | 96.35% | 8 | 62 | 168/168 |
| v7-compact | 194/196 | 99.10% | 8 | 68 | 168/168 |

Ba arm qua tiêu chí eligibility; V7 Compact đứng đầu theo Macro-F1. Candidate SHA-256 98b9d4df9338956f1662d044f9827ab209cc2a724dc1d400af74e4bf5df84e92.
Candidate lock cố định checkpoint/tokenizer ModernBERT, source SHA-256, 234 source/config đã đóng gói riêng, exact case/evidence/reference hashes, batch size, metric code và deployment lock. Không fit hoặc hiệu chỉnh ngưỡng. Scope là cited evidence đã cố định; không mở rộng retrieval.

## 2. Actual RQ1 results

681 entries trên chín roster, Semantic-Hard-60 là subset riêng, không cộng trùng. V3 = V7 Compact. V2 = NLI-only trên cùng checkpoint, global views và local view đủ điều kiện. Exact no-learned giữ mọi rule V7. Strong rules và legacy gate chạy trên cùng evidence nhưng là verifier khác; grounding V2 lịch sử được đọc từ receipt đã pin và không dùng để selection. Raw predictions được seal trước khi chấm references.

| Cohort | N | Grounding V2 cũ đúng | Exact rules đúng | Matched NLI đúng | V7 đúng | V7 Accuracy | V7 Macro-F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Challenge-168 | 168 | 59 | 56 | 150 | 56 | 33.33% | 16.67% |
| Controlled-200 | 200 | 200 | 200 | 82 | 200 | 100.00% | 100.00% |
| Weak-150 | 150 | 86 | 86 | 75 | 86 | 57.33% | 55.62% |
| Natural-36 | 36 | 22 | 22 | 20 | 22 | 61.11% | NA |
| Natural-18 | 18 | 18 | 18 | 18 | 18 | 100.00% | NA |
| New Natural-48 | 48 | 48 | 48 | 47 | 48 | 100.00% | NA |
| Draft-20 | 20 | 13 | 14 | 9 | 14 | 70.00% | 45.71% |
| Natural-S0-9 | 9 | 4 | 4 | 8 | 4 | 44.44% | NA |
| Order-32 | 32 | 0 | 0 | 16 | 0 | 0.00% | NA |
| Semantic-Hard-60 | 60 | 20 | 20 | 44 | 20 | 33.33% | 16.67% |

### Per-class, lỗi và abstention của V7

Mỗi bộ ba lớp là Precision / Recall / F1. NA = metric không xác định. Với thiếu lớp reference, Macro-F1 ba lớp là NA theo metric gốc. Denominator giữ nguyên; failure counts không trừ khỏi roster.

| Cohort | S P/R/F1 | C P/R/F1 | I P/R/F1 | FSR | FCR non-C | Pred I | Technical / scope |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Challenge-168 | NA/0.00%/0.00% | NA/0.00%/0.00% | 33.33%/100.00%/50.00% | 0/112 | 0/112 | 168/168 (100.00%) | 0 / 0 |
| Controlled-200 | 100.00%/100.00%/100.00% | 100.00%/100.00%/100.00% | 100.00%/100.00%/100.00% | 0/160 | 0/160 | 120/200 (60.00%) | 0 / 0 |
| Weak-150 | 100.00%/36.00%/52.94% | 100.00%/36.00%/52.94% | 43.86%/100.00%/60.98% | 0/100 | 0/100 | 114/150 (76.00%) | 0 / 0 |
| Natural-36 | 100.00%/33.33%/50.00% | NA/NA/NA | 51.72%/100.00%/68.18% | 0/15 | 0/36 | 29/36 (80.56%) | 0 / 0 |
| Natural-18 | 100.00%/100.00%/100.00% | NA/NA/NA | NA/NA/NA | 0/0 | 0/18 | 0/18 (0.00%) | 0 / 0 |
| New Natural-48 | 100.00%/100.00%/100.00% | NA/NA/NA | NA/NA/NA | 0/0 | 0/48 | 0/48 (0.00%) | 0 / 0 |
| Draft-20 | 100.00%/66.67%/80.00% | NA/0.00%/0.00% | 40.00%/100.00%/57.14% | 0/5 | 0/19 | 10/20 (50.00%) | 0 / 0 |
| Natural-S0-9 | 100.00%/37.50%/54.55% | NA/NA/NA | 16.67%/100.00%/28.57% | 0/1 | 0/9 | 6/9 (66.67%) | 0 / 0 |
| Order-32 | NA/0.00%/0.00% | NA/0.00%/0.00% | 0.00%/NA/0.00% | 0/16 | 0/16 | 32/32 (100.00%) | 0 / 0 |
| Semantic-Hard-60 | NA/0.00%/0.00% | NA/0.00%/0.00% | 33.33%/100.00%/50.00% | 0/40 | 0/40 | 60/60 (100.00%) | 0 / 0 |

Challenge confusion (hàng S/C/I, cột S/C/I/FAILED): [[0, 0, 56, 0], [0, 0, 56, 0], [0, 0, 56, 0]]. JSON lưu mọi confusion matrix, per-class numerator/denominator và review counts.

## 3. Paired transitions và ablation

Ô dạng sai→đúng / đúng→sai / net. So sánh exact rules với V3 cô lập local learned component. Bỏ atomic observations dùng đúng V6 Compact proof path với cùng điểm; bỏ global dependency chỉ là counterfactual offline, không phải recommendation bỏ xử lý lỗi model.

| Cohort | Exact rules | Matched NLI | Strong rules | Legacy gate | Bỏ atomic | Bỏ global dependency |
| --- | --- | --- | --- | --- | --- | --- |
| Challenge-168 | 0/0/+0 | 0/94/-94 | 0/0/+0 | 0/100/-100 | 0/0/+0 | 0/0/+0 |
| Controlled-200 | 0/0/+0 | 118/0/+118 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 |
| Weak-150 | 0/0/+0 | 48/37/+11 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 |
| Natural-36 | 0/0/+0 | 12/10/+2 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 |
| Natural-18 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 |
| New Natural-48 | 0/0/+0 | 1/0/+1 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 |
| Draft-20 | 0/0/+0 | 8/3/+5 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 |
| Natural-S0-9 | 0/0/+0 | 1/5/-4 | 0/0/+0 | 0/0/+0 | 0/0/+0 | 0/0/+0 |
| Order-32 | 0/0/+0 | 0/16/-16 | 0/0/+0 | 0/32/-32 | 0/0/+0 | 0/0/+0 |
| Semantic-Hard-60 | 0/0/+0 | 0/24/-24 | 0/0/+0 | 0/36/-36 | 0/0/+0 | 0/0/+0 |

Challenge: S precision V7 NA vs matched NLI 75.68%; FSR 0/112 vs 18/112. Cả cohort hòa exact rules không phải bằng chứng useful ML. Không dùng chênh lệch giữa các population khác nhau để suy superiority.

## 4. Historical regression và root cause

**Không khắc phục historical regression.** V7 và exact rules cho cùng nhãn ở cả 681 entries. Không một cặp historical nào đủ điều kiện local NLI, nên lợi ích +8 trên diagnostic-196 không chuyển sang các roster này. Cả **233 lỗi** historical đều đi qua `PARSER_UNRESOLVED`; 202 quyết định S/C đều có cited witness và complete/bound reason. Không có lỗi scope, runtime, token budget hay thay đổi operational eligibility. Những con số này định vị vấn đề ở độ phủ parser và điều kiện bind witness, không chứng minh evidence ngoài fixed citations có tồn tại hay không.

Riêng Challenge, cả 168 input đi qua `OPEN_SEMANTIC_CLAUSE` (48 relation, 36 sensor, 24 network, 24 revision, 12 parent, 12 registry, 12 start). Do không có local view, fusion không thể dùng global score để cấp proof. Matched NLI-only đúng 150/168 nhưng cho 18 false supports; V7 chặn chúng bằng cách abstain cả 168 cặp, đồng thời bỏ mất 94 đáp án NLI đúng. FSR 0/112 vì không dự đoán Supported; Supported Precision là **NA**, không phải 100%.

Challenge old→V7: đúng 59→56/168; Macro-F1 20.28%→16.67%; S/C abstentions 109→112. Bảng per-cohort cho thấy hướng thay đổi không nhất thiết đồng nhất.
Những nhóm dưới đây là lý do ghi bởi verifier trên lỗi reference sau khi đã freeze. Đây là chẩn đoán quan sát, không dùng để sửa ngữ pháp hoặc ngưỡng sau replay; fixed evidence không cho phép quy lỗi nhân quả cho retrieval.

| Challenge reference | Decision | Reason | Count |
| --- | --- | --- | --- |
| contradicted | insufficient | PARSER_UNRESOLVED | 56 |
| supported | insufficient | PARSER_UNRESOLVED | 56 |

Không thêm replay hoặc sửa candidate theo lỗi historical. [Register 43 limitation gốc](../experiments/course-integrated-hybrid-limitations-v1.json) giữ nguyên; cập nhật phạm vi RQ1:

| Limitation | Disposition sau Path C |
| --- | --- |
| L05 — excessive abstention | **OPEN.** Challenge 112/112 reference S/C thành I (grounding V2 cũ 109/112); Order-32 là 32/32; Weak-150 là 64/100. |
| L21 — learned component | **Không có historical gain.** Exact rules và V7 cùng nhãn ở 681/681; local branch không đủ điều kiện ở bất kỳ cặp nào. Không suy ra lợi ích classifier huấn luyện lại. |
| L23 — development saturation | **OPEN.** Development-168 rules và hybrid 168/168; diagnostic gain không dự báo transfer. |
| L24 — selection/freeze | **Xong cho engineering Path C.** Không phải independent selection hoặc chất lượng được nghiệm thu. |
| L25 — historical regression | **OPEN.** Challenge giảm 59→56; Weak-150 giữ 86/150; Draft-20 tăng 13→14; Controlled-200 giữ 200/200. |
| L28 — reference quality | **Không đổi.** NOT_GOLD; không tạo independent human gold. |
| L31 — independence | **Không đổi.** Gate A FAIL, lineage chưa đủ cho selection độc lập; 681 entries không phải 681 đơn vị độc lập. |
| L32 — natural class coverage | **Không đổi.** Natural-18 và New Natural-48 chỉ có S, nên không suy được 3-class Macro-F1; Natural-36 không đo đủ ba lớp. |

Theo điều khoản một lần replay của Path C, không dùng các lỗi trên để tune hoặc freeze lại. Thay đổi model tiếp theo, nếu được thực hiện, cần dựa trên development data hợp lệ ngoài historical outcomes; không sửa nhãn, hạ safety guard hay chấp nhận global NLI làm proof.

## 5. 31 quality gates

Gap = observed − target. Điều kiện < hoặc > là strict; hòa không PASS. Ba descriptive H1 gates lấy target từ matched NLI ngay trên Challenge, không thay định nghĩa. Đây không phải kiểm định H1 xác nhận.

| Gate | Observed | Tiêu chí | Gap | Status |
| --- | --- | --- | --- | --- |
| challenge_accuracy | 0.3333333333 | >= 0.9 | -0.5666666667 | FAIL |
| challenge_full_class_macro_f1 | 0.1666666667 | >= 0.9 | -0.7333333333 | FAIL |
| challenge_supported_precision | NA | >= 0.95 | NA | NOT ESTABLISHED |
| challenge_supported_recall | 0 | >= 0.9 | -0.9 | FAIL |
| challenge_contradicted_recall | 0 | >= 0.8 | -0.8 | FAIL |
| challenge_insufficient_recall | 1 | >= 0.8 | 0.2 | PASS |
| challenge_fsr | 0 | < 0.05 | -0.05 | PASS |
| weak150_supported_recall | 0.36 | >= 0.83 | -0.47 | FAIL |
| weak150_full_class_macro_f1 | 0.556193209 | >= 0.897 | -0.340806791 | FAIL |
| natural36_supported_recall | 0.3333333333 | >= 0.757 | -0.4236666667 | FAIL |
| natural36_fsr | 0 | < 0.05 | -0.05 | PASS |
| natural18_supported_recall | 1 | >= 0.95 | 0.05 | PASS |
| semantic_hard_full_class_macro_f1 | 0.1666666667 | >= 0.8 | -0.6333333333 | FAIL |
| semantic_hard_supported_recall | 0 | >= 0.8 | -0.8 | FAIL |
| semantic_hard_contradicted_recall | 0 | >= 0.8 | -0.8 | FAIL |
| order_probe_supported_recall | 0 | >= 0.9 | -0.9 | FAIL |
| order_probe_contradicted_recall | 0 | >= 0.8 | -0.8 | FAIL |
| order_probe_supported_correct | 0 | >= 15 | -15 | FAIL |
| order_probe_contradicted_correct | 0 | >= 13 | -13 | FAIL |
| contribution_vs_strong-rules | 0 | > 0 | 0 | FAIL |
| contribution_vs_legacy-source-gate | -100 | > 0 | -100 | FAIL |
| contribution_vs_anchor-without-model | 0 | > 0 | 0 | FAIL |
| hybrid_vs_matched_ml_full_class_macro_f1 | 0.1666666667 | > 0.8900163666 | -0.7233496999 | FAIL |
| hybrid_vs_matched_ml_supported_precision | NA | > 0.7567567568 | NA | NOT ESTABLISHED |
| hybrid_vs_matched_ml_fsr | 0 | < 0.1607142857 | -0.1607142857 | PASS |
| controlled200_full_class_macro_f1 | 1 | >= 0.95 | 0.05 | PASS |
| controlled200_supported_recall | 1 | >= 0.95 | 0.05 | PASS |
| controlled200_contradicted_recall | 1 | >= 0.95 | 0.05 | PASS |
| controlled200_insufficient_recall | 1 | >= 0.95 | 0.05 | PASS |
| controlled200_fsr | 0 | < 0.05 | -0.05 | PASS |
| controlled200_false_contradiction_non_c | 0 | < 0.05 | -0.05 | PASS |

**11/31 PASS; 18 FAIL; 2 NOT ESTABLISHED.**

## 6. Engineering, integrity và model-only runtime

Scope và witness được đối chiếu với đúng evidence citation từng cặp; JSON đếm riêng directional verdict thiếu witness, thiếu proof reason và local alignment. Không có quyền kết luận vận hành. Paired feature parity dùng chung điểm in-process và kiểm thêm singleton/batch; không có fit mới. Gates dataset dùng pinned prior audit cho corpus giữ nguyên, không phải kiểm định độc lập. Retrieval pipeline không chạy lại: ba lớp được đo trên fixed evidence.


| Engineering gate | Observed | Status |
| --- | --- | --- |
| technical_failure | 0 | PASS |
| scope_failure | 0 | PASS |
| dataset_population_fixed | True | PASS |
| dataset_exact_development_overlap | 0 | PASS |
| deployment_lock | 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 | PASS |
| paired_feature_parity | True | PASS |
| actual_fixed_training_rows | 1335 | PASS |
| actual_offline_smoke | NA | OUT OF SCOPE |
| retrieval_scope_violations | NA | NOT RUN |
| retrieval_fields_truncated | NA | NOT RUN |
| offline_runtime_within_supervised_worker_limits | NA | OUT OF SCOPE |
| runtime_profile_measured_batches | 12 | PASS |
| focused | 0 | PASS |
| full | 0 | PASS |
| security | 0 | PASS |
| reproducibility | 0 | PASS |

12 RQ2 gates ngoài phạm vi. Hai full-system gates không được dùng cho model-level acceptance. Không thử API, dashboard, SIEM, RQ3 hoặc homelab.

Fresh tests: focused 41 (exit 0), security 49 (exit 0), full 1069 (exit 0).
Historical model inputs: 1362 actual forwards; 0 over-budget. Timings include the verifier and matched-arm computation; not an endpoint SLA. The model-only probe ran while the retrospective process was active on the same host.
Model-only cold load 30.88s; peak sampled RSS 1.10 GiB; maximum singleton/batch probability delta 2.38e-07. Authored reverse citation order passed; this probe does not replace Order-32.

| Claims / workload | p50 wall | p95 wall (interpolated) | NLI inputs/s |
| --- | --- | --- | --- |
| 1 | 0.996s | 1.085s | 3.00 |
| 4 | 2.157s | 2.433s | 4.08 |

## 7. Tái lập và thảo luận

Dùng project venv tại worktree, PYTHONPATH=src;scripts;tests;., HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1. Freeze/replay bên dưới là lệnh đã chạy; để kiểm kết quả lần nữa, chỉ dùng closeout để recount, không chạy lại inference theo Path C v1.

~~~text
python -B scripts/course_rq1_path_c_v1.py freeze --output <private-freeze>
python -B scripts/course_rq1_path_c_v1.py replay --output <private-replay> --candidate <private-freeze>/candidate.json --pin 98b9d4df9338956f1662d044f9827ab209cc2a724dc1d400af74e4bf5df84e92
python -B scripts/course_rq1_path_c_closeout_v1.py profile --output <private-profile> --candidate <private-freeze>/candidate.json --pin 98b9d4df9338956f1662d044f9827ab209cc2a724dc1d400af74e4bf5df84e92
python -B scripts/course_rq1_path_c_closeout_v1.py closeout --candidate <private-freeze>/candidate.json --pin 98b9d4df9338956f1662d044f9827ab209cc2a724dc1d400af74e4bf5df84e92 --replay <private-replay> --profile <private-profile> --validation <private-validation> --output <new-json>
python -B -m unittest test_course_integrated_hybrid_verifier_v7 test_course_integrated_hybrid_verifier_v6 test_course_evidence_grounding_v2 test_course_evidence_grounding_witness_v3 test_course_evidence_grounding_obligations_v4 test_course_evidence_grounding_clock_v5 test_course_evidence_grounding_acceptance_v3 -q
python -B -m unittest test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_w8_review test_operational_review_gate test_operational_runtime test_course_evidence_grounding_acceptance_v3 -q
python -B -m unittest discover -s tests -q
~~~

Private namespace course-rq1-path-c-v1-20261207-01 under development-experiments-v1. No per-pair telemetry in Git. Source archive manifest SHA-256 3f89745870e3616803c788c85ebca03be8f4109753bf0b6f2119321d5e1bae29.

Receipt SHA-256:
- replay_manifest_sha256: `aefcb9fc048eb4ca9a8a17dbaca5372f3b1b5a610d371935e566e8930827d226`
- profile_manifest_sha256: `e2123455d171ee8f8f65eff7cccb910408b86692c95572088331cce22361b81f`
- archived_baseline_manifest_sha256: `2149d2de0c0b4cad5c8f13be848e41a754deb9d36465d6b134aac80a667ea2b0`
- candidate_manifest_sha256: `7a3a640128cabc7bba847de3207b1a24c5d954a74107873bdd9a47b084c2f2c7`

**Đoạn dùng trong báo cáo.** Trong phép thử RQ1 engineering hồi cứu đã phê duyệt, V7 Compact được freeze trước khi đánh giá chín roster (681 entries, không độc lập). Trên Challenge-168 mô hình đạt 33.33% Accuracy và 16.67% Macro-F1, với S recall 0.00%, C recall 0.00% và FSR 0/112. Trên Controlled-200 mô hình đạt 100.00% Macro-F1. Kết quả từng cohort và exact ablation là bằng chứng về transfer dưới cited-evidence contract, không phải bằng chứng causal/generalization độc lập. 11/31 quality gates PASS; MODEL_QUALITY_TARGET_NOT_MET. Không thay deployment lock hay kết luận confirmatory H1.
