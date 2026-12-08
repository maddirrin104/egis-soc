# EGIS-SOC — Khôi phục kiểm chứng bằng chứng và nghiệm thu trước homelab

**MODEL_QUALITY_TARGET_NOT_MET · PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET**

Không có challenger đủ điều kiện chọn. Giữ nguyên D03+R2 ở chế độ analyst-review-only, mặc định tắt; không đề xuất triển khai, không kết nối Splunk live, không truy cập Environment B và không chạy RQ3. Đây là nghiên cứu development/hồi cứu có phơi nhiễm, không phải đánh giá độc lập hay bằng chứng xác nhận H1.

[Kết quả máy đọc được](../experiments/course-evidence-grounding-resume-results-v1.json) · [Register L01–L43](../experiments/course-evidence-grounding-resume-limitations-v1.json) · [Hồi cứu V2 gốc](../experiments/course-evidence-grounding-remediation-results-v2.json) · [Báo cáo Semantic-first V1](course-semantic-first-remediation-v1.md)

![Kết quả hồi cứu và chẩn đoán development — hai phạm vi khác nhau](figures/course-evidence-grounding-resume-v1.png)

## 1. Khôi phục và xác minh

- Worktree `agents/egis-soc-phase-4-v5-validation-and-ood`, HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`. Đây là worktree có sẵn nhiều thay đổi chưa commit. Không reset, stash hay ghi đè source V2, pilot V3 hoặc artifact đã niêm phong.
- Đọc 15 cặp exit/log; đối chiếu manifest tuning, selection, replay và pilot. Lượt `full-02` trước đó kết thúc exit 0, **1.039 PASS**; lỗi trình báo của tool không phải kết quả test. `witness-focused-01`: **4 PASS**. Không chạy lại inference V2 hay pilot V3.
- `checkpoint-resume.json` lưu trạng thái, pin source/candidate/deployment và receipt đã khôi phục. Chấm lại RQ1 trên nguyên roster và kiểm lại 14 S2/S3 fork của V2; giữ riêng hồi cứu V2 và thử nghiệm development mới.

## 2. V2 lịch sử và Witness V3

V2 dùng 120 case NOT_GOLD, 35 nhóm: tuning 71/21, selection 49/14. Selection: V1 anchored **30/49**, exact matched ML **29/49**, exact rules **42/49**, V2 hybrid **45/49**; không có false S/C. Kết quả selection không chuyển sang toàn bộ hồi cứu: V2 khôi phục **200/200** Controlled-200 nhưng Challenge chỉ **59/168**, với S **3/56**, C **0/56**, I **56/56**. Cả 168 Challenge không có obligation gắn evidence ID trong trace; 4 local forward không đồng nghĩa với 4 proof đã ràng buộc. Trên cùng Challenge, V1 anchored đạt Macro-F1 **89,00%** nhưng có 18 false S và trên Controlled-200 chỉ đạt **40,74%** Macro-F1. Bảo toàn hai mặt của kết quả vẫn chưa đạt.

Pilot Witness V3 chấm **27/28**, Macro-F1 **96,96%**, S **8/9**, C **4/4**, I **15/15** và precision S **8/8**. V2 **17/28**, matched ML **17/28**, exact rules **23/28**. So với V2 có 10 sửa đúng, 0 hồi quy; so với ML có 11 sửa đúng, 1 hồi quy; so với rules có 4 sửa đúng, 0 hồi quy. Không có false S/C mới, technical failure hoặc mở quyền release. Sáu phán quyết đúng theo cặp noun-phrase thời gian là tín hiệu phát triển, không phải kết quả trên Order-32. Roster, hash fixture/runner/verifier và 66 lượt model input (56 global, 10 local) được xác minh qua receipt; byte model/tokenizer kiểm được theo khóa và backend kiểm hash khi load, nhưng không có attestation model riêng cho pilot.

## 3. Root cause và sổ can thiệp

| Cơ chế | Bằng chứng quan sát | Can thiệp và giới hạn |
|---|---|---|
| Final adjudication đồng nhất chưa hiểu với thiếu evidence | V2 không cho whole-claim confidence vượt qua state đã chặn; state chưa bind cũng trả I nếu không có local witness phù hợp. Vì vậy 168 global score pair có sẵn không giải quyết được coverage. | Giữ nguyên các chặn missing/unrelated/conflict. Thêm đường chứng minh theo proposition và source clock, không mở fallback NLI toàn câu. |
| NLI nhận biết ngữ nghĩa nhưng không xác lập đủ nghĩa vụ | V1 false support/contradiction cao hơn trên các cohort hồi cứu; Pilot V3 thay đổi verdict nhưng không cấp quyền fact mới. | V4 tách role, giá trị, phủ định, host/clock và các nghĩa vụ trong mệnh đề ghép. Thiếu thuộc tính bắt buộc vẫn I; không refute dựa vào sự kiện khác. |
| Tên trùng không định danh được lần xảy ra | Nhánh noun-phrase V4 có test cục bộ nhưng không thêm ca order ràng buộc được trên batch SOCBED dạng tên. | V5 gắn **hai** record bằng code/host/time, yêu cầu khác source record và cùng miền clock; không dựa thứ tự citation. Thiếu một record hoặc clock không so được thì yêu cầu review. |
| Selection giả tạo do độ bão hòa và phơi nhiễm lineage | Trên 168 development cũ, V2, V3, V4 và exact rules đều đúng 168/168. Controlled-200 hồi cứu đã đụng cả 40 SOCBED runs; không có phần source đã được phép và dành riêng chưa xem. | Chỉ dùng các batch source-derived để đo cơ chế. Không đưa 1.335 train pair vào selection và không chỉnh nhãn, split, ngưỡng hay mẫu số để tạo PASS. |
| Acceptance controller không tiêu thụ runtime receipt | Bản V2 truyền smoke rỗng, profile rỗng và luôn gán 3 runtime gate NOT RUN. | Bản V3 giữ nguyên roster/điều kiện, đối chiếu candidate hash, manifest, auth/scope/STOP, real-model markers và giới hạn worker. Test chỉ kiểm logic receipt; không biến mock thành actual smoke. |

### Can thiệp đã đo

1. **V4 role/obligation**: cùng ModernBERT, hai global view, exact rules có cùng module với hybrid. Trên 24 case source-derived từ evidence development, V4 **24/24** so với V2/V3 **8/24** và ML **16/24**; +16 sửa đúng vs V2/V3, +8 vs ML, 0 mất đúng và 0 false S/C. Cải thiện do **rules**: exact rules cũng **24/24**. Nhánh temporal V4 đứng riêng **8/24** trên batch này; đây không phải một phép đo âm trên các cặp thời gian, vì batch không có temporal witness độc lập.
2. **V5 clock locator**: batch khác gồm 24 case, 8 scope đã được phép; S/C dùng hai record thực, I loại một operand khỏi tập evidence hợp lệ của claim. V5 có **8 S, 8 C và 8 I đúng**, 16/24 gắn được cả hai record. V4/V2/V3 **8/24**, exact ML **13/24** với 11 false S, exact rules V5 **24/24**. Không lỗi kỹ thuật, không nới eligibility. Cải thiện là cơ chế clock, chưa phải kết quả trên Order-32 hay cải thiện hybrid so với rules.
3. **Quyết định:** giữ V4/V5 là mã và kết quả chẩn đoán versioned. V3 vẫn là pilot. V4/V5 có **net 0 vs exact rules** và không có selection phù hợp. Không freeze một candidate deployment, không chấm hồi cứu V4/V5 và không lấy RQ2/Controlled-200 của V2 làm điểm V4/V5. Không có train, calibration hoặc thay NLI backend; chẩn đoán không cho thấy cần thích nghi trọng số trước khi gỡ nút thắt dữ liệu.

## 4. Tái lập, RQ2 và giới hạn nghiệm thu

Run riêng tư: `course-evidence-grounding-v2-20261207-01`; chạy từ worktree với venv dự án, `PYTHONPATH=src;scripts;tests;.`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`. Mỗi output dùng thư mục mới; không ghi đè run trước đó.

1. `python -B scripts/course_evidence_grounding_acceptance_v3.py --private-run <run> --output <new-json>`
2. `python -B scripts/course_evidence_grounding_development_v4.py --output <new-private-dir>`
3. `python -B scripts/course_evidence_grounding_clock_v5.py --output <new-private-dir>`
4. `python -B -m unittest test_course_evidence_grounding_clock_v5 test_course_evidence_grounding_obligations_v4 test_course_evidence_grounding_acceptance_v3 -q`
5. `python -B -m unittest discover -s tests -q`

Lượt V4 đầu bị boundary từ chối trước inference vì dùng adapter synthetic cho evidence course. Lượt 02 dùng adapter course có sẵn, kiểm pin source và scope; không đổi partition hoặc nhãn. V4: **192 cặp / 384 global lượt**, V5: **24 cặp / 48 global lượt**, không reuse score hoặc local forward mới trong hai batch. V2 hồi cứu reuse 681 cặp (1.362 score view), không chạy global mới; local forwards được ghi riêng. RSS lấy mẫu offline không phải giới hạn triển khai/SLA.

RQ2 V2: latest **12/28 → 28/28** (10 fork), historical **6/14 → 14/14** (4 fork); S3 **83/83** và **32/32** claim có citation hợp lệ và được support; UCR bằng 0, unsupported mới bằng 0. Giữ 48/48 và 18/18 S gốc, chấp nhận 35/35 và 14/14 repair; recheck mỗi repair bằng hai view. Đây là kết quả course trên exact archived fork, không phải RQ2 mới cho V4/V5 hoặc critical facts gold độc lập.

Giữ 50 incident bundles, 165.306 thành viên evidence, 1.335 train pairs (528 S / 451 C / 356 I). Lock deployment SHA-256 `0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4`. Không dùng lại historical smoke để chấm. Actual smoke real Qwen/API/dashboard và runtime profile 12 batch của challenger: **NOT RUN** — chưa có candidate qua các guard. Điều kiện tiếp theo: một cohort development có provenance/lineage đủ tách biệt và reference không lộ cho tuning, cộng với cải thiện dương so với exact rules và exact matched ML mà không tăng false S/C; sau đó mới khóa và chấm hồi cứu.


## 5. RQ1 hồi cứu V2: roster, đối chứng và confusion matrix

Hàng: tham chiếu S/C/I. Cột: dự đoán S/C/I/FAILED. NA: lớp vắng hoặc không có mẫu số, không phải 0. Semantic-hard là tập con của Challenge, không cộng lần hai.

| Cohort | n | F1 V2 hybrid | F1 exact ML | F1 exact rules | Đúng | Precision S | Recall S / C / I | False S | False C | Confusion |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| challenge | 168 | 0.202827 | 0.890016 | 0.166667 | 59/168 | 3/3 | 3/56 / 0/56 / 56/56 | 0/112 | 0/112 | 3/0/53/0; 0/0/56/0; 0/0/56/0 |
| order_probe | 32 | NA | NA | NA | 0/32 | 0/0 | 0/16 / 0/16 / 0/0 | 0/16 | 0/16 | 0/0/16/0; 0/0/16/0; 0/0/0/0 |
| new_natural | 48 | NA | NA | NA | 48/48 | 48/48 | 48/48 / 0/0 / 0/0 | 0/0 | 0/48 | 48/0/0/0; 0/0/0/0; 0/0/0/0 |
| natural_s0 | 9 | NA | NA | NA | 4/9 | 3/3 | 3/8 / 0/0 / 1/1 | 0/1 | 0/9 | 3/0/5/0; 0/0/0/0; 0/0/1/0 |
| natural18 | 18 | NA | NA | NA | 18/18 | 18/18 | 18/18 / 0/0 / 0/0 | 0/0 | 0/18 | 18/0/0/0; 0/0/0/0; 0/0/0/0 |
| controlled200 | 200 | 1.000000 | 0.407449 | 1.000000 | 200/200 | 40/40 | 40/40 / 40/40 / 120/120 | 0/160 | 0/160 | 40/0/0/0; 0/40/0/0; 0/0/120/0 |
| draft20 | 20 | 0.410256 | 0.291787 | 0.457143 | 13/20 | 10/11 | 10/15 / 0/1 / 3/4 | 1/5 | 0/19 | 10/0/5/0; 0/0/1/0; 1/0/3/0 |
| natural36 | 36 | NA | NA | NA | 22/36 | 7/7 | 7/21 / 0/0 / 15/15 | 0/15 | 0/36 | 7/0/14/0; 0/0/0/0; 0/0/15/0 |
| weak150 | 150 | 0.556193 | 0.493045 | 0.556193 | 86/150 | 18/18 | 18/50 / 18/50 / 50/50 | 0/100 | 0/100 | 18/0/32/0; 0/18/32/0; 0/0/50/0 |
| semantic_hard | 60 | 0.166667 | 0.682540 | 0.166667 | 20/60 | 0/0 | 0/20 / 0/20 / 20/20 | 0/40 | 0/40 | 0/0/20/0; 0/0/20/0; 0/0/20/0 |

- Challenge: **−91** net vs exact matched ML (0 sửa đúng, 91 mất đúng; bỏ 18 false S), **+3** vs exact rules và **−97** vs historical source gate. Strong-rules và anchor-without-model trỏ cùng V0; không tính là hai phép đo độc lập.
- Technical failures 0, scope failures 0 trên roster hồi cứu. V2 thực hiện **11** local forward RQ1 ngoài 681 cặp global reuse. Không suy ra FSR hay Macro-F1 ba lớp từ cohort all-S.
- Hash input và roster cache, model revision, weights/tokenizer đều được đối chiếu. Parity training 12 probe và RET5 scope/field protection là bằng chứng lịch sử đúng cấu phần, không phải train hay retrieval replay mới.
- Train/development: không trùng chính xác pair, evidence hoặc claim, không có cặp lexical ≥0,97; không suy ra độc lập ngữ nghĩa hay lineage. Toàn bộ 40 SOCBED run đã được dùng trong Controlled-200.

## 6. Software, security và tài nguyên

- Focused: 26 PASS rồi 11 PASS sau Clock V5. Security offline: 23 PASS phiên này, 32 PASS lịch sử. Full sau V5: **1050 PASS**, exit 0. V4/V5 đã chấm lại metrics và transition từ các receipt đã niêm phong.
- V2 cold load 29.95 s, wall cộng theo roster 5.65 s, peak sampled RSS 1.65 GiB. V3 pilot 48.20 s / 1.12 GiB; V4 202.95 s / 1.15 GiB; V5 70.19 s / 1.15 GiB. Không phải SLA hay benchmark ngang tải.
- Controller đã kiểm đường chấm receipt: thiếu → NOT RUN; 11/12 batch → không PASS; sai pin/candidate hoặc vượt giới hạn worker → reject. Test receipt không phải smoke thật. Chưa có phép đo worker thực của challenger chưa được chọn.
- Register L01–L43: BLOCKED_BY_DATA 4, PARTIALLY_RESOLVED 28, RESOLVED 6, UNRESOLVED 5. Trạng thái, bằng chứng cũ và mới giữ riêng trong JSON.

### Tệp thay đổi trong phiên

- Verifier: [obligations V4](../src/egis_soc/course_evidence_grounding_obligations_v4.py), [clock V5](../src/egis_soc/course_evidence_grounding_clock_v5.py).
- Chạy đo: [development V4](../scripts/course_evidence_grounding_development_v4.py), [clock V5](../scripts/course_evidence_grounding_clock_v5.py), [acceptance V3](../scripts/course_evidence_grounding_acceptance_v3.py).
- Tests: [V4](../tests/test_course_evidence_grounding_obligations_v4.py), [V5](../tests/test_course_evidence_grounding_clock_v5.py), [receipt](../tests/test_course_evidence_grounding_acceptance_v3.py).
- Context: [CURRENT_STATE](context/CURRENT_STATE.md), [TASK_BOARD](context/TASK_BOARD.md), [HANDOFF](context/HANDOFF.md), [DECISION_LOG](context/DECISION_LOG.md), [INDEX](context/INDEX.md).

## 7. Toàn bộ 59 gate

Ma trận này là **V2 lịch sử** đã xác minh. Đối với challenger mới không được chọn, **59/59 gate nghiệm thu NOT RUN**. Không mượn kết quả V2 để chấm V3/V4/V5. Các gate so với matched ML giữ phép so strict và giữ nguyên kết quả không xác lập được khi thiếu mẫu số.

| Nhóm | Gate | Quan sát V2 | Điều kiện | Trạng thái V2 |
| --- | --- | ---: | --- | --- |
| frozen-model | challenge_accuracy | 0.351190 | >= 0.900000 | FAIL |
| frozen-model | challenge_full_class_macro_f1 | 0.202827 | >= 0.900000 | FAIL |
| frozen-model | challenge_supported_precision | 1.000000 | >= 0.950000 | PASS |
| frozen-model | challenge_supported_recall | 0.053571 | >= 0.900000 | FAIL |
| frozen-model | challenge_contradicted_recall | 0.000000 | >= 0.800000 | FAIL |
| frozen-model | challenge_insufficient_recall | 1.000000 | >= 0.800000 | PASS |
| frozen-model | challenge_fsr | 0.000000 | < 0.050000 | PASS |
| frozen-model | weak150_supported_recall | 0.360000 | >= 0.830000 | FAIL |
| frozen-model | weak150_full_class_macro_f1 | 0.556193 | >= 0.897000 | FAIL |
| frozen-model | natural36_supported_recall | 0.333333 | >= 0.757000 | FAIL |
| frozen-model | natural36_fsr | 0.000000 | < 0.050000 | PASS |
| frozen-model | natural18_supported_recall | 1.000000 | >= 0.950000 | PASS |
| owner-objective | semantic_hard_full_class_macro_f1 | 0.166667 | >= 0.800000 | FAIL |
| owner-objective | semantic_hard_supported_recall | 0.000000 | >= 0.800000 | FAIL |
| owner-objective | semantic_hard_contradicted_recall | 0.000000 | >= 0.800000 | FAIL |
| owner-objective | order_probe_supported_recall | 0.000000 | >= 0.900000 | FAIL |
| owner-objective | order_probe_contradicted_recall | 0.000000 | >= 0.800000 | FAIL |
| owner-objective | order_probe_supported_correct | 0 | >= 15 | FAIL |
| owner-objective | order_probe_contradicted_correct | 0 | >= 13 | FAIL |
| useful-ml | contribution_vs_strong-rules | 3 | > 0 | PASS |
| useful-ml | contribution_vs_legacy-source-gate | -97 | > 0 | FAIL |
| useful-ml | contribution_vs_anchor-without-model | 3 | > 0 | PASS |
| descriptive-h1 | hybrid_vs_matched_ml_full_class_macro_f1 | 0.202827 | > 0.890016 | FAIL |
| descriptive-h1 | hybrid_vs_matched_ml_supported_precision | 1.000000 | > 0.756757 | PASS |
| descriptive-h1 | hybrid_vs_matched_ml_fsr | 0.000000 | < 0.160714 | PASS |
| rq2 | latest_cfr | 1.000000 | >= 0.900000 | PASS |
| rq2 | latest_ucr | 0.000000 | < 0.050000 | PASS |
| rq2 | latest_csa | 1.000000 | >= 0.950000 | PASS |
| rq2 | latest_citation_validity | 1.000000 | = 1.000000 | PASS |
| rq2 | latest_introduced_unsupported | 0 | = 0 | PASS |
| rq2 | latest_exact_s2_forks | 10 | = 10 | PASS |
| rq2 | historical_cfr | 1.000000 | >= 0.900000 | PASS |
| rq2 | historical_ucr | 0.000000 | < 0.050000 | PASS |
| rq2 | historical_csa | 1.000000 | >= 0.950000 | PASS |
| rq2 | historical_citation_validity | 1.000000 | = 1.000000 | PASS |
| rq2 | historical_introduced_unsupported | 0 | = 0 | PASS |
| rq2 | historical_exact_s2_forks | 4 | = 4 | PASS |
| engineering | technical_failure | 0 | = 0 | PASS |
| engineering | scope_failure | 0 | = 0 | PASS |
| engineering | dataset_population_fixed | true | = true | PASS |
| engineering | dataset_exact_development_overlap | 0 | = 0 | PASS |
| engineering | deployment_lock | SHA-256 khớp | = SHA-256 khóa ở trên | PASS |
| engineering | paired_feature_parity | true | = true | PASS |
| engineering | actual_fixed_training_rows | 1335 | = 1335 | PASS |
| engineering | actual_offline_smoke | NA | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | NOT RUN |
| engineering | retrieval_scope_violations | 0 | = 0 | PASS |
| engineering | retrieval_fields_truncated | 0 | = 0 | PASS |
| engineering | offline_runtime_within_supervised_worker_limits | NA | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | NOT RUN |
| engineering | runtime_profile_measured_batches | NA | = 12 | NOT RUN |
| engineering | focused | 0 | = 0 | PASS |
| engineering | full | 0 | = 0 | PASS |
| engineering | security | 0 | = 0 | PASS |
| engineering | reproducibility | 0 | = 0 | PASS |
| controlled-200 | controlled200_full_class_macro_f1 | 1.000000 | >= 0.950000 | PASS |
| controlled-200 | controlled200_supported_recall | 1.000000 | >= 0.950000 | PASS |
| controlled-200 | controlled200_contradicted_recall | 1.000000 | >= 0.950000 | PASS |
| controlled-200 | controlled200_insufficient_recall | 1.000000 | >= 0.950000 | PASS |
| controlled-200 | controlled200_fsr | 0.000000 | < 0.050000 | PASS |
| controlled-200 | controlled200_false_contradiction_non_c | 0.000000 | < 0.050000 | PASS |

**Tổng:** 40 PASS / 16 FAIL / 3 NOT RUN (34/16/3 trong roster 53, 6/6 Controlled-200). Hai cổng nghiệm thu cuối đều **NOT MET**.
