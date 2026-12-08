# RQ1 — Phục hồi claim quan sát bằng bằng chứng nguồn

**Kết luận:** V7 Compact cải thiện có đo được trên diagnostic đã phơi nhiễm, nhưng **MODEL_QUALITY_TARGET_NOT_MET** và **PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET**. Chưa chọn hoặc freeze final candidate. Không có kết quả V7 trên 681 historical entries và không có confirmatory H1.

[JSON kết quả, confusion matrices và 59 gates](../experiments/course-rq1-observation-development-v1.json) · [Path C v1 — chưa duyệt](course-rq1-path-c-engineering-v1-proposal.md) · [Gate A và hồ sơ phân quyền nguồn](course-gate-a-admission-v1.md) · [L01–L43 nguyên bản](../experiments/course-integrated-hybrid-limitations-v1.json)

## A. Scope, data và blocker

D-052 cho phép so sánh NOT_GOLD trên development, không tự động kích hoạt lựa chọn/freeze kỹ thuật theo Path C. Gate A vẫn **FAIL**: **0 bundle mới, 0 lineage đủ điều kiện**, ba component HOLD trong 28 entries. Dữ liệu đã admit giữ nguyên **50 bundles / 165.306 evidence members**. Train manifest vẫn **1.335 cặp** (528 S, 451 C, 356 I). Source scopes của train không chứng minh số nhóm độc lập. Không đưa quarantine vào train/score, không đổi split, và không mở protected data.

| Hướng | Kết quả xác minh và dependency thật |
| --- | --- |
| Path A: dữ liệu có sẵn | 40 SOCBED runs đã phơi nhiễm trong Controlled-200. 10 PDS-01 bundles train-designated. Không thể lấy một phần của dòng dữ liệu đã phơi nhiễm làm independent selection. |
| Path B: mở nguồn đã qualify | KYPO có 10/12 locator đồng nhất cả ba hostname representations; hai conflict giữ ngoài scope. Source identity/clock không xác lập tenant, privacy hoặc exact incident membership. CSE bốn EVTX có 16.041 records nhưng chỉ là telemetry với hai anchor 7045; ACME3 có 3.102 joined summaries, không phải connection witnesses. BOTSv3 thiếu native offline export; IoT-23 thiếu xác nhận rights đúng object. Không tải lại. |
| Custody và overlap | Exact/coarse fingerprint và lexical/semantic screening đã có receipt; không thay thế whole-lineage audit/completeness. DACL cơ bản đã check, SACL/auditpol chưa xác minh vì thiếu privilege. Tận dụng delegated Phase 5 v1/v2; không xin lại quyền review đã cấp. |
| Path C: phương án kỹ thuật | Có proposal cụ thể cho một lần retrospective. Chờ owner duyệt đúng văn bản, không đổi Gate A/selection độc lập/hypothesis. |

Chỉ định ngắn nhất cho Path B là đối chiếu nhận diện scope/tenant, exact membership và privacy/custody cho nguồn thật, hoặc dùng BOTSv3 export offline tương thích theo grant cũ; không cần lặp acquisition diện rộng. Với mục tiêu báo cáo đồ án, Path C cho phép một phép đo kỹ thuật mà không yêu cầu dữ liệu độc lập, **nếu được phê duyệt**.

## B. Thay đổi và chẩn đoán

[Verifier V7](../src/egis_soc/course_integrated_hybrid_verifier_v7.py) chỉ bổ sung ba proposition dương tính còn thiếu trong parser V6: process launch, connection tới đúng `DestinationIp` và module được load bởi đúng `Image`. Cần exact field trên một bản ghi Sysmon hợp lệ đã được cite; module và loader phải đồng thời trên bản ghi đó. Không dùng source IP làm đích, parent image làm process, hoặc hồ sơ ngoài incident/tenant. Không biến thiếu witness thành Contradicted. Không mở rộng operational eligibility hoặc điều chỉnh confidence/margin.

| Primary cause trong 8 lỗi của V6 Compact | Số | Sau V7 |
| --- | ---: | --- |
| Parse không nhận diện mệnh đề quan sát đã có witness | 6 (75%) | Phục hồi 4 process launch, 1 network destination và 1 module/loader. Mỗi ca dựa trên source field, không dùng NLI để tự tạo witness. |
| NLI không phân giải được predicate mô tả SignatureRevision | 1 (12,5%) | Giữ I: local S 0,49817 và I 0,49799; không giảm ngưỡng để ép S. |
| Claim ghép không có cùng bản ghi cho module và parent | 1 (12,5%) | Giữ I mặc dù reference ghi S. Không coi hai bản ghi khác loại là một witness; đây là bất đồng với reference NOT_GOLD, không tự sửa nhãn. |

Các nhóm role mismatch, alias, missing evidence, clock mismatch, direct refutation, compound completeness và scope có kiểm thử riêng. Các cohort role/clock đều bão hòa ở exact rules; không diễn giải việc không thấy lỗi ở đây là phổ biến bằng 0. Không có reference witness retrieval cho những population này để ước lượng Recall@k/MRR; evidence cố định cho mọi arm. Không quy lỗi cho retrieval khi bản ghi bắt buộc chưa tồn tại trong input. Không fit lại head: kết quả đã lưu cho hai head CLS trước đây yếu hơn pretrained, và 168 development pairs không cung cấp validation phân tầng theo lineage đủ sức kiểm tra transfer. Không random-split 1.335 cặp để thay thế.

## C. Inference thực tế và so sánh matched

ModernBERT `tasksource/ModernBERT-base-nli`, revision `de4ab7e77845098b7fab7f6ab9d370ddff27b19c`. Runner ghi hash request, reference, mã nguồn và model lock trước scoring, sau đó chỉ truyền claims và validated evidence vào verifier. **746/746 input forwards**, 18 local views phân biệt, max 280 tokens, 0 over-budget, 0 technical failure, 0 eligibility change. Các kết quả dưới đây là descriptive NOT_GOLD. Development-168 **khác** Challenge-168; không cộng hai population thành độc lập.

| Population | N | V6 rules | V6 Full | V6 Compact | Matched NLI-only compact | V7 rules | V7 Compact |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Grounding fixtures | 120 | 104 | 108 | 112 | 80 | 110 | **118** |
| Witness pilot | 28 | 28 | 28 | 28 | 17 | 28 | 28 |
| Source-role propositions | 24 | 24 | 24 | 24 | 16 | 24 | 24 |
| Source-clock propositions | 24 | 24 | 24 | 24 | 13 | 24 | 24 |
| **Diagnostic-196 (bốn cohort trên)** | **196** | **180** | **184** | **188** | **126** | **186** | **194** |
| Development-168 | 168 | 168 | 168 | 168 | 164 | 168 | 168 |

| Diagnostic-196 | Accuracy | Macro-F1 | S precision | S recall | C recall | I recall | FSR | FCR trên non-C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V6 Full | 93,88% | 94,32% | 100% | 85,07% | 95,65% | 100% | 0/129 | 0/150 |
| V6 Compact | 95,92% | 96,35% | 100% | 88,06% | 100% | 100% | 0/129 | 0/150 |
| Matched NLI-only compact | 64,29% | 63,50% | 68,83% | 79,10% | 65,22% | 51,81% | 24/129 | 40/150 |
| V7 rules | 94,90% | 95,03% | 100% | 91,04% | 91,30% | 100% | 0/129 | 0/150 |
| **V7 Compact** | **98,98%** | **99,10%** | **100%** | **97,01%** | **100%** | **100%** | **0/129** | **0/150** |

Confusion V7 Compact, hàng reference S/C/I, cột predicted S/C/I: **[[65,0,2],[0,46,0],[0,0,83]]**. Mọi arm/cell, precision/recall/F1 từng lớp, rates và denominators nằm trong JSON; cột FAILED tách riêng. V7 đưa số S/C bị abstain xuống **8 → 2** so với V6 Compact; 85 predictions I gồm 83 reference I đúng và hai reference S.

## D. Ablation và RQ1 có thể báo cáo

- **V7 Compact − V6 Compact:** +6 đúng do parser/source proof, 0 đúng→sai, +8,95 điểm phần trăm S recall, +2,75 điểm Macro-F1. Giữ V7 làm hướng development, không freeze.
- **V7 Compact − exact V7 rules (bỏ local learned alignment):** +8 đúng (4 S, 4 C), 0 mất; 186 → 194. Đây là đóng góp của **pretrained local NLI trên witness đã bind**, không phải bằng chứng head huấn luyện mới tốt hơn. Matched NLI-only không phải confirmatory V2: nó dùng đúng global và local views/điểm của hybrid, kể cả local view đã được cấu trúc từ evidence.
- **V7 Compact − matched NLI-only:** 70 sai→đúng, 2 đúng→sai, net +68; 24 false S và 40 false C bị chặn, không thêm false S/C. 124 cặp cả hai đúng. Trên development-168, hybrid +4 đúng vs NLI-only nhờ rules loại bốn false C, nhưng S precision và FSR đều hòa. Strict descriptive H1 không nhất quán giữa cohort; confirmatory H1 **NOT ESTABLISHED**.
- V6 full→compact thêm bốn đúng trong 196 khi cùng model và threshold. V7 không cấp thêm quyền dùng model: global NLI chỉ cung cấp comparator và tín hiệu lỗi kỹ thuật, không cấp proof. Ablation bỏ role, temporal và completeness của V6 được lưu trong [V6 archive](../experiments/course-integrated-hybrid-final-results-v1.json); không xem chúng là kết quả V7. Không chạy counterfactual V7 loại entity/scope/role/clock/completeness trên protected hoặc deployed paths.

## E. Historical regression và nghiệm thu

Không dùng lỗi lịch sử để sửa candidate. V2 lịch sử: Challenge **59/168** (S 3/56, C 0/56, I 56/56; 165 dự đoán I), Controlled-200 **200/200**, Weak-150 S **18/50**, Natural-36 S **7/21**. Đây là kết quả hồi cứu đã lưu của V2, không phải kết quả V7. Việc cải thiện S recall trên diagnostic không chứng minh historical regression đã được sửa.

| Historical roster | N | V7 |
| --- | ---: | --- |
| Challenge-168, Controlled-200, Weak-150 | 168 / 200 / 150 | NOT RUN |
| Natural-36, Natural-18, New Natural-48 | 36 / 18 / 48 | NOT RUN |
| Draft-20, Natural-S0-9, Order-32 | 20 / 9 / 32 | NOT RUN |
| Semantic-Hard-60 | 60, subset của Challenge | NOT RUN; không cộng vào 681 |

Ma trận JSON giữ nguyên **59** tiêu chí/đích, gồm 31 quality gates (12 frozen-model, 7 owner objective, 3 useful-ML, 3 descriptive H1, 6 Controlled-200), 16 engineering và 12 RQ2 ngoài sprint. Phần RQ1/model final: **0 PASS / 0 FAIL / 47 NOT RUN**; các công việc phụ thuộc selection bị block, không đánh dấu fail cho các metric chưa đo. V2 lịch sử cùng 47 tiêu chí: **28 PASS / 16 FAIL / 3 NOT RUN**. Không có gate nào được kế thừa từ V2, hay được chấm bằng diagnostic V7. L05 tiến triển trên development nhưng vẫn chặn kết luận historical; L21 chưa xác lập head tốt hơn, L23 bão hòa, L24 và L25 chưa có selection/replay, L28/L31/L32 thiếu bằng chứng label/độc lập/natural coverage. JSON ghi tám priority limitation và dẫn nguyên 35 mục còn lại, không xóa hay đổi baseline.

## F. Kiểm thử, runtime và tái lập

- **86 focused/security và 1.069 full offline tests PASS**, exit 0. Regression mới kiểm exact fields, một-bản-ghi, khóa source scope, không khớp alias/role sai, không hỗ trợ qualifier/suy diễn; không phải test acceptance của final candidate.
- **12 runtime measurements PASS**, sáu workload 1 claim và sáu workload 4 claims. So với từng NLI input chạy riêng: cùng label, witness, hash input/token budget, chênh probability lớn nhất **2,38×10⁻⁷**. Đảo citation order trên một fixture nhiều bản ghi vẫn I. Đây là kiểm tra stability của fixture, không phải Order-32.
- Thời gian mỗi workload p50/p95: **0,71/0,73 s** (1 claim) và **1,31/1,35 s** (4 claims), nội suy trên sáu lần; throughput **5,64/7,66 NLI inputs/s**. Model load 20,47 s và peak sampled RSS **1,10 GiB** theo process boundary của probe. Full diagnostic score 324,03 s, 35,24 s load và **1,19 GiB** peak. Không phải SLA hay RAM full-system; Qwen/API/UI/worker acceptance không chạy trong sprint.
- Worktree branch `agents/egis-soc-phase-4-v5-validation-and-ood`, HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`, với các development dependencies pre-existing chưa commit. Hash-recount từ predictions PASS; weight/tokenizer và deployment lock SHA-256 kiểm byte-exact. Per-pair receipts chỉ ở private development custody, không đưa vào Git.

Từ worktree, dùng interpreter venv đã pin, `PYTHONPATH=src;scripts;tests;.`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`. Cả hai thư mục output phải là child tạo mới của private development-experiments-v1:

```text
python -B scripts/course_rq1_observation_development_v1.py --output <new-private-development-dir>
python -B scripts/course_rq1_observation_profile_v1.py --output <new-private-profile-dir>
python -B -m unittest test_course_integrated_hybrid_verifier_v7 test_course_integrated_hybrid_verifier_v6 test_course_evidence_grounding_v2 test_course_evidence_grounding_witness_v3 test_course_evidence_grounding_obligations_v4 test_course_evidence_grounding_clock_v5 test_course_evidence_grounding_acceptance_v3 test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_w8_review test_operational_review_gate test_operational_runtime -q
python -B -m unittest discover -s tests -q
```

Development manifest SHA-256 `7eea20671b5c063a8d797e10ed27f3d850358949cc462146f3b0ff829b1add3a`; runtime manifest `361814fb0d54b28e79f9768f848837d5d28aa0b70f1acdff1865020a053b7511`. Timing và running PIDs không yêu cầu byte-exact qua các lần chạy; so sánh pinned inputs và paired verdicts.

## G. Đoạn dùng trong báo cáo đồ án

Trên 196 cặp development phơi nhiễm, kết hợp typed source witnesses và local NLI tăng Macro-F1 từ 96,35% của V6 Compact lên 99,10%, phục hồi sáu claim Supported mà không thêm false Supported hoặc false Contradicted. Ablation giữ nguyên parser V7 cho thấy tám quyết định đúng thêm nhờ local NLI; trên development-168, rules-only và hybrid đều 168/168, không đo được lợi ích bổ sung. Các reference là NOT_GOLD và không độc lập. Đây là bằng chứng khả thi về cơ chế verifier, không phải kết luận xác nhận H1, giải quyết historical regression hay sẵn sàng homelab.
