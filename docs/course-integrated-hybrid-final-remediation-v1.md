# EGIS-SOC — Khôi phục selection và kiểm chứng hybrid tích hợp

**MODEL_QUALITY_TARGET_NOT_MET · PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET**  
**Blocker đã xác minh:** không có lineage đủ điều kiện cho grouped selection.

[Kiểm kê nguồn](../experiments/course-selection-source-inventory-v1.json) ·
[Hồ sơ quyết định Path B](course-selection-only-acquisition-proposal-v1.md) ·
[Kết quả và đủ 59 gate](../experiments/course-integrated-hybrid-final-results-v1.json) ·
[Giới hạn L01–L43](../experiments/course-integrated-hybrid-limitations-v1.json)

## A. Tóm tắt điều hành

Đã xây dựng **một** verifier V6 research-only, chạy ModernBERT thật và đối chiếu
trên bốn cohort diagnostic đã phơi nhiễm. V6 đầy đủ đúng **184/196**, exact
rules **180/196**, exact matched ML **126/196**. Dùng cùng trọng số với
premise local rút gọn đúng **188/196**; đó là một phép thử biểu diễn trên
chính diagnostic, không phải candidate selection. Không có false S/C trong
hai arm V6 trên 196 cặp này; không được ngoại suy sang Controlled-200.

Không chọn hoặc freeze candidate. RQ1 hồi cứu, RQ2, live, actual offline smoke
và profile 12 batch của V6 **NOT RUN**. Kết quả V2 lịch sử được tính lại từ
receipt: **40 PASS / 16 FAIL / 3 NOT RUN**, không chuyển sang V6.
D03+R2 vẫn analyst-review-only, mặc định tắt.

## B. Khôi phục selection

| Nguồn | Đã xác minh | Quyết định |
| --- | --- | --- |
| 40 SOCBED bundles | 2.986 members; tất cả 40 run xuất hiện trong Controlled-200; cùng template lineage | Diagnostic thôi; không tách run/claim mới để gọi fresh |
| 10 PDS-01 bundles | 162.320 members; `PDS01_ALL` được chỉ định train/development | Loại khỏi selection kể cả scope không có train pair khớp trực tiếp |
| 28 metadata scope Dataset D | 26 admission giới hạn train, còn lại HOLD; original run không được xác lập | Không phải 28 incident được duyệt cho selection |
| BOTSv3 | Có quyền selection-only và archive đã pin; native scoped export, triage và ancestry chưa chứng minh | HOLD; không tải lại, không xin lại quyền cũ |
| D-026, PDS-S04/S09, OTRF-O5, Splunk NVM, IoT-23 | Thiếu quyền chính xác, membership/clock/lineage hoặc acquisition, tùy nguồn | Không có nhóm đủ điều kiện; không đọc raw bị khóa |
| Fixtures và roster cũ | Nhãn NOT_GOLD hoặc exposed engineering; 9 roster hồi cứu đã xác minh từ receipt, không dùng để sửa V6 | Diagnostic tách biệt; không phải fresh selection |

**Path A không khả thi trên inventory hiện có. Chọn Path B:** nhận nguồn
selection-only được phép, commit role theo whole lineage trước khi tạo roster;
Path C chỉ là phương án cần phê duyệt riêng, chưa kích hoạt. Hồ sơ Path B nêu
export offline đã triage là ưu tiên, điều kiện dùng BOTSv3 hiện có và một
phương án acquisition-only chính xác cho IoT-23. Không cần suy đoán rằng các
nguồn bị HOLD vĩnh viễn không dùng được.

Kiểm tra 0 evidence ID trùng giữa các scope đã admit không đủ chứng minh
độc lập. Chưa có population mới để chạy kiểm tra near-duplicate ngữ nghĩa
hay freeze grouped splits/refs. Toàn bộ authoritative training giữ nguyên:
**50 bundles / 165.306 members / 1.335 pairs (528 S / 451 C / 356 I)**.
Train pairs SHA-256
`2d608f12f4e3b34440c80944e49ca4fb3d61375023a4f80307872d513c122b6d`.

## C. Kiến trúc tích hợp và precedence

[Mã V6](../src/egis_soc/course_integrated_hybrid_verifier_v6.py) kiểm tra scope
trước khi tạo witness. Mỗi nghĩa vụ mang span claim, role fields, polarity,
modality, trạng thái, và witness với source ref, event identity và các trường
quan sát có giá trị. Trạng thái parser chưa hiểu không đồng nghĩa dữ liệu thiếu.
Phase này giữ các năng lực sau:

- **V2:** không lấp missing/partial bằng confidence. Hợp nhất phần đã bind
  với proposition V4 còn mở, yêu cầu cùng record khi claim mô tả thuộc tính
  của một record.
- **V3:** locators/noun phrases định vị observation. Locator hoặc trùng tên
  đơn thuần không được dùng như proof. Nhánh nominal observation ràng buộc
  type và mọi argument được phát biểu, không chấp nhận payload/outcome thêm.
- **V4:** roles, functional refutation và negation dùng giá trị ở đúng owner;
  missing conjunct không biến thành C. Hai record khác nhau không ghép thành
  một record chỉ vì cùng timestamp.
- **V5:** hai locator khác nhau, cùng clock domain, source ref khác nhau;
  predicate paraphrase được chuẩn hóa trước so sánh. Không dựa thứ tự
  citation, không biến precision tie thành kết luận thứ tự.
- **Anchored V1:** hai global NLI views không phụ thuộc việc parser hiểu câu.
  Chúng không tự quyết định research S/C. Local NLI chỉ xác nhận lớp
  alignment còn mở ở proposition có đủ source identity/role/value. Proof
  chắc chắn không bị model veto; lỗi kỹ thuật vẫn ghi riêng.
  Không đổi quyền operational eligibility của upstream policy.

Không dùng ID benchmark, mutation family, labels, hoặc split membership làm
feature. Không phục hồi word-set gate lịch sử làm proof. Trên diagnostic có
152 obligations gắn witness, 0 technical failures và 0 thay đổi operational
eligibility. Chỉ 9 cặp qua cửa local alignment; 24 cặp còn parser-unresolved.
Không đánh đồng số forward hoặc số witness với coverage trên RQ1.

## D. Tối ưu biểu diễn và calibration

Backend giữ nguyên `tasksource/ModernBERT-base-nli`, revision
`de4ab7e77845098b7fab7f6ab9d370ddff27b19c`. Re-hash mọi tệp model/tokenizer
trong lock, gồm weights `86c32c52…88a465` và tokenizer `05c5c40d…aa2cc23`.
Chạy **428** input forwards (392 global, 36 unique local cho mọi arm);
**0** quá context, max **280/2.048** tokens. So sánh cùng checkpoint,
cùng permitted evidence, không dùng predicted label/rationale làm premise.

| View không calibration fit | n | Đúng argmax | NLL | Brier đa lớp | ECE, 10 bins |
| --- | ---: | ---: | ---: | ---: | ---: |
| Legacy | 196 | 120 | 1,135 | 0,590 | 0,219 |
| Graph | 196 | 137 | 0,855 | 0,460 | 0,169 |
| Local đầy đủ | 9 | 8 | 0,304 | 0,171 | 0,145 |
| Local rút gọn | 9 | 9 | 0,139 | 0,067 | 0,114 |

Graph tốt hơn legacy ở argmax, nhưng không đủ căn cứ để thả whole-claim
fallback. Compact tập trung câu NLI vào đúng thuộc tính và locator, thêm
4 verdict đúng so với local đầy đủ; 9 cặp này quá ít, đã phơi nhiễm, và không
xác lập calibration transfer. Bốn ca V2 đúng nhưng V6 full sai đều abstain:
ba parser-unresolved, một ambiguous referent. Compact không sửa bốn ca đó;
nó sửa bốn alignment khác. Cần kiểm chứng mechanism trên roster mới thay vì
viết thêm rule từ các lỗi đã lộ.

**Training/adaptation/calibration fit: NOT RUN.** Tín hiệu quan sát hiện tại
phân biệt được lỗi representation/grounding với lỗi trọng số; chưa có dữ
liệu tách lineage để xác nhận một fit tốt hơn. Không lặp head fit, residual
hoặc adaptation ngắn đã thất bại trong các sprint trước. Không có optimizer
step, checkpoint thích nghi hay trọng số mới. Giữ hai view local trong phép
so sánh phát triển; không tuyên bố đã chọn view hay backend mới.

## E. RQ1: các số hồi cứu không phải kết quả V6

| Challenge-168 | Strong gate lịch sử | Anchored V1 | Grounding V2 | V6 exact ML | V6 exact rules | V6 hybrid | Ngưỡng |
| --- | ---: | ---: | ---: | --- | --- | --- | ---: |
| Đúng | 156/168 | 150/168 | 59/168 | NOT RUN | NOT RUN | NOT RUN | ≥90% |
| Macro-F1 | 92,77% | 89,00% | 20,28% | NOT RUN | NOT RUN | NOT RUN | ≥90% |
| S precision | 56/56 | 56/74 | 3/3 | NOT RUN | NOT RUN | NOT RUN | ≥95% |
| S recall | 56/56 | 56/56 | 3/56 | NOT RUN | NOT RUN | NOT RUN | ≥90% |
| C recall | 44/56 | 38/56 | 0/56 | NOT RUN | NOT RUN | NOT RUN | ≥80% |
| I recall | 56/56 | 56/56 | 56/56 | NOT RUN | NOT RUN | NOT RUN | ≥80% |
| False support | 0/112 | 18/112 | 0/112 | NOT RUN | NOT RUN | NOT RUN | <5% |

Ma trận lịch sử, hàng tham chiếu/cột dự đoán theo S/C/I:

- Strong gate: `[[56,0,0],[0,44,12],[0,0,56]]`.
- Anchored V1: `[[56,0,0],[18,38,0],[0,0,56]]`.
- Grounding V2: `[[3,0,53],[0,0,56],[0,0,56]]`.

Diagnostic 196 phơi nhiễm có ma trận V6 `[[57,0,10],[0,44,2],[0,0,83]]`
(94,32% Macro-F1); local rút gọn `[[59,0,8],[0,46,0],[0,0,83]]`
(96,35% Macro-F1). Đây **không phải** ma trận Challenge-168 hay ước lượng
tổng quát hóa. False S = 0/129, false C = 0/150 trên cả hai arm V6.

## F. Useful ML và ablation trên cùng diagnostic

| Cohort | V2 | V3 | V4 | V5 | V6 exact rules | Exact ML | V6 tích hợp | Local rút gọn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V2 fixtures | 112/120 | 112/120 | 112/120 | 112/120 | 104/120 | 80/120 | 108/120 | 112/120 |
| V3 pilot | 17/28 | 27/28 | 27/28 | 27/28 | 28/28 | 17/28 | 28/28 | 28/28 |
| V4 source roles | 8/24 | 8/24 | 24/24 | 24/24 | 24/24 | 16/24 | 24/24 | 24/24 |
| V5 source clocks | 8/24 | 8/24 | 8/24 | 24/24 | 24/24 | 13/24 | 24/24 | 24/24 |

- V6 so với exact rules: **4** sai→đúng, **0** đúng→sai, net **+4**;
  so với exact matched ML: **69/11**, net **+58**, chặn 24 false S và
  40 false C, không thêm false S/C. So với historical source gate chạy trên
  diagnostic: **94/0**, net **+94**; không đồng nghĩa hơn gate mạnh trên
  Challenge-168. So với V5 trên diagnostic: **1/4**, net **−3**.
- Compact so với cùng exact rules: **8/0**, net **+8**; so với exact ML
  nhận cùng compact scores: **69/7**, net **+62**; false S/C như V6 full.
  ML không thấy hướng source-derived; rule-only cùng proof logic, không bị làm yếu.
- Tắt role mới: **168/196**; tắt temporal: **148/196**; tắt local
  **180/196**, trùng exact rules. Counterfactual offline bỏ completeness
  của mệnh đề ghép: net **−11**, thêm **4 false S** và **8 false C**;
  không cung cấp nhánh này như verifier có thể triển khai.
- V4/V5 cohorts đã bão hòa ở exact rules. Không dùng chúng để khẳng định
  hữu ích của ML. Aggregate ghi reason/coverage theo cohort, matched controls
  và timing; không cộng các chỉ số đó vào bất kỳ frozen gate nào.

## G. Historical regression

Hồi cứu V2 được recount trên nguyên 681 prediction pairs/9 rosters; không chạy
lại expensive inference. V2 Controlled-200 **200/200** nhưng Challenge
**59/168**. Historical regression, Controlled-200, semantic-hard, Order-32,
descriptive H1 và RQ1 trên V6: **NOT RUN**. Không có so sánh H1 độc lập và
không sửa ngưỡng để biến cohort nhãn thiếu lớp thành PASS.

## H. RQ2 và retrieval

V2 lịch sử: 10 exact forks latest với CFR **12/28 → 28/28** và 4 exact
forks historical với CFR **6/14 → 14/14**. S3 UCR **0%**, CSA/citations
**83/83** và **32/32**, không thêm unsupported repair. V6: **NOT RUN**;
không mượn RQ2 receipt V2. Retrieval/repair/prompt/critical-fact inventory
không bị đổi. References không chuyển vào inference. Để bảo vệ so sánh,
chỉ chạy RQ2 candidate-specific sau freeze hợp lệ.

## I. Software, security, runtime, tái lập

- **38 focused PASS; 49 offline security PASS; 1.059 full PASS**, exit 0.
  Chín test mới là synthetic regression tests, không phải dữ liệu train
  hoặc chứng cứ acceptance.
- Diagnostic offline: load **33,03 s**, wall **208,85 s**, RSS sampled peak
  **1,18 GiB**. Plan V6 **0,247 s/196** trong lượt đo này. Máy có
  Ryzen AI 7 H 450, 8 cores/16 logical, khoảng 31,2 GiB visible RAM; NLI
  đo với 6 CPU threads. Không diễn giải con số diagnostic thành worker SLA.
- Hash và recount diagnostic **PASS**. Lượt diagnostic 01 thất bại trước
  inference vì runner chưa flatten reference partitions; lượt 02 dùng thư
  mục mới, không ghi đè. Model/tokenizer, source files, input/reference
  hashes, unrounded metrics và pre-score seal lưu theo manifest.
- Actual candidate Qwen/API/dashboard smoke, supervised worker gate và
  profile 12 batch **NOT RUN**, không có runtime receipt kế thừa.
  Git HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`. Lock giữ SHA-256
  `0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4`.

Chạy từ phase-4 worktree với venv project, `PYTHONPATH=src;scripts;tests;.`,
`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`:

1. `python -B scripts/course_selection_source_inventory_v1.py --output <new-inventory-json>`
2. `python -B scripts/course_evidence_grounding_acceptance_v3.py --private-run <V2-run> --output <new-recount-json>`
3. `python -B scripts/course_integrated_hybrid_diagnostic_v1.py --output <new-private-diagnostic-dir>`
4. `python -B -m unittest test_course_integrated_hybrid_verifier_v6 test_course_evidence_grounding_v2 test_course_evidence_grounding_witness_v3 test_course_evidence_grounding_obligations_v4 test_course_evidence_grounding_clock_v5 test_course_evidence_grounding_acceptance_v3 -q`
5. `python -B -m unittest test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_w8_review test_operational_review_gate test_operational_runtime test_course_evidence_grounding_acceptance_v3 -q`
6. `python -B -m unittest discover -s tests -q`
7. `python -B scripts/course_integrated_hybrid_closeout_v1.py --run <V6-private-run> --inventory experiments/course-selection-source-inventory-v1.json --output <new-aggregate-json>`

Bước 7 kiểm tra receipt đã tồn tại; không cần chạy lại bước 3. Private run
`course-integrated-hybrid-final-v1-20261207-01` lưu checkpoint, raw-free audit
summaries, test logs và inference-specific receipts; không đẩy payload.

## J. L01–L43

[Register mới](../experiments/course-integrated-hybrid-limitations-v1.json) giữ
trạng thái lịch sử và thêm trạng thái có phạm vi cho từng mục:
**5 RESOLVED**, **29 PARTIALLY_RESOLVED**, **4 UNRESOLVED**, **5 BLOCKED_BY_DATA**.
Giải quyết test security/recount và gắn witness ở những cơ chế đã đo; không
tuyên bố khắc phục natural coverage, independent annotation, RQ2 V6 hoặc
offline readiness.

## K. Acceptance

[Ma trận máy đọc được](../experiments/course-integrated-hybrid-final-results-v1.json)
giữ từng tên/điều kiện của **59** gates. V2 lịch sử **40/16/3**. V6
**0 PASS / 0 FAIL / 59 NOT RUN** ở ma trận candidate-specific vì Gate A
**FAIL** và chưa có freeze. Ba suite phần mềm có receipt PASS độc lập,
không chuyển thành điểm acceptance của một candidate chưa được chọn.
Các ngưỡng động của H1 sẽ dùng exact ML comparator của roster đó, không
dùng số V2 chứng nhận V6.

## L. Quyết định và bước tiếp theo

Giữ V6 là challenger development-only. Không công bố target đạt, không
adopt một variant dựa trên 196 cặp phơi nhiễm, không đề xuất deployment.
Bước tiếp theo sau owner cung cấp manifest/export selection-only: kiểm chứng
quyền/clock/tenant/membership và overlap whole-component **trước** khi
annotation/tuning/scoring; nếu đủ điều kiện, seal roster và chạy so sánh
cùng exact controls theo hồ sơ Path B. Chỉ sau đó mới có thể freeze và chạy
tất cả acceptance gates. Environment B ngoài phạm vi; RQ3 không chạy.
