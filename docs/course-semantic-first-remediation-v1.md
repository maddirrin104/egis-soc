# EGIS-SOC — Semantic-first verification và nghiệm thu pre-homelab

**Phạm vi:** replay hồi cứu đã phơi bày cho đồ án; không phải kiểm định độc lập, kết luận thống kê xác nhận hay nghiệm thu hệ thống live.

## A. Tóm tắt điều hành

**MODEL_QUALITY_TARGET_NOT_MET** · **PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET**. Challenge: 150/168 đúng, Macro-F1 89.00%, FSR 18/112. So với scoped-v2 all-I, hệ thống phục hồi classification coverage; so với ML-only cùng đầu vào, không có cải thiện trên challenge. Tín hiệu development đã được khôi phục. RQ2 PASS; không đề xuất triển khai.

## B. Khôi phục phương pháp development

Diagnostic mới gồm **54 ca** trên **18 lineage fixture** soạn độc lập, mỗi partition có **9 S / 9 C / 9 I**; loại riêng hai ca không có mốc thời gian/đồng hồ có thể kiểm chứng. Không mở partition reserved nhỏ thứ ba vì sẽ làm mẫu selection mất tín hiệu theo nhóm. Mỗi ca gắn trích dẫn, hash nguồn, vai trò trường, rationale và các nghĩa vụ mệnh đề; bản tách nghĩa vụ được lưu riêng và không đưa vào inference. Nhãn là `AI_ASSISTED_REFERENCE_NOT_GOLD`, không phải người đánh giá độc lập. Audit exact cho thấy không trùng claim chuẩn hóa, scope, pair ID hay evidence ID với tập train; đây không phải kiểm định trùng lặp ngữ nghĩa. Hai partition không dùng chung lineage nguồn.

Ở development cũ, proof-first xử lý 112/168 ca theo hướng S/C, không có ca semantic-alignment-eligible, khiến mọi hybrid đạt 100% mà không đo được đóng góp mô hình. Tại tuning mới, đối chứng v3 cũ chưa giải được cả 27 ca; tại selection, exact rules mở rộng trả S/C cho 3/27, còn 24 ca chưa giải. Cả hai lượt NLI vẫn tiếp cận mọi claim hợp lệ. Tín hiệu chọn model đã phân biệt được các can thiệp; điều này không làm cohort cũ hết bão hòa và không thay thế ngữ liệu tự nhiên.

Corpus giữ nguyên **50 bundle / 165.306 evidence members / 1.335 cặp train** (528 S, 451 C, 356 I). Không sửa nhãn, split, prompt, ngưỡng, mẫu số hay đánh giá đã khóa. Hai cặp gần trùng khác nhãn có **evidence binding khác nhau**; chưa đủ để gọi là lỗi nhãn hay khẳng định nhãn đúng, không sửa. Toàn bộ training vẫn thuộc một component lineage chưa phân giải, không tạo validation độc lập giả.

## C. Kiến trúc và ranh giới vận hành

Verifier cũ gắn quyền gọi ML với nhận dạng cú pháp và role binding. Bản mới kiểm scope trước, chạy song song hai premise trên cùng cặp claim/evidence đã kiểm: relation hiện có và graph có các vai trò nguồn. Sau đó mới so với proof/refutation đã đủ nhân chứng. Exact ML-only dùng **chính hai lượt NLI và cùng quy tắc hợp nhất score**; exact rules-only dùng **chính các proof/refutation** của hybrid, không làm yếu đối chứng. So anchor-without-model trùng với exact rules-only vì candidate không có anchor semantic khi bỏ model.

Graph ghi rõ process/module, parent/child, chủ thể và đích của logon, quan hệ GUID nội bộ và mốc thời gian sự kiện. Chỉ so thời gian cùng clock domain; không suy ra đồng thời từ timestamp bằng nhau; không join GUID 0 hoặc tên tệp trùng. Proof mới được dùng cho research S/C/I, không mở rộng `operational_fact_eligible`; thiếu chứng cứ không được ghi thành proof phản chứng.

## D. Contradiction và các loại suy luận

Khi câu khớp trọn vẹn và nhân chứng cùng scope, các kiểm tra đường dẫn giữ thứ tự segment, kiểm tra vai trò không tráo owner, và temporal so sánh timestamp đã chuẩn hóa thay cho thứ tự trích dẫn. Các câu paraphrase ngoài phạm vi proof vẫn đi NLI. Không dùng nguyên gate lịch sử đã có phản ví dụ token-order. NLI vẫn có thể cho research verdict sai với thiếu evidence, quan hệ mơ hồ hoặc khẳng định outcome vượt quá alert; mọi verdict như vậy chỉ để analyst review, không phải proof.

## E. Model, calibration và tài nguyên

Giữ `tasksource/ModernBERT-base-nli@de4ab7e77845098b7fab7f6ab9d370ddff27b19c` cục bộ, CPU 6 luồng cho replay, GPU CUDA không khả dụng. Bản residual compact kiểm giả thuyết head cũ làm mất tri thức pretrained: 12 tham số, residual tối đa ±0,5 logit, KL giữ phân phối giáo viên, không cập nhật encoder. Dùng lại đủ 1.335 vector đã kiểm hash và xếp theo đúng index gốc, không chạy lại extraction.

Actual adaptation: **5 epoch / 70 optimizer steps / 6.675 lượt đọc cặp**, khoảng **6,95 giây** cho fit và kiểm; compact dev Macro-F1 **84,96% → 83,81%**. Chọn lại trạng thái train tốt nhất, không dùng nhãn retrospective hay selection để fit. Loại bản residual vì giảm chất lượng trong hợp đồng compact và chưa có bằng chứng chuyển sang relation/graph; không fit lại các head CLS/LR đã thất bại. NLI temperature từ tuning (leave-one-lineage-out) làm NLL xấu đi **0,4813 → 0,5228** và Brier **0,2686 → 0,2802**; ECE 5 bin **0,0537 → 0,0631**. Ở ngưỡng 0,90, raw giữ 11/27 với 0 lỗi; sau temperature giữ 15/27 với 2 lỗi. Không dùng calibration này cho candidate hay sản xuất.

### Intervention ledger

| Can thiệp | Giả thuyết và bằng chứng development | Quyết định / chi phí |
|---|---|---|
| Baseline relation pretrained | Tuning argmax 22/27; gated chỉ 20/27. Không phải mọi lỗi do encoder. | Giữ lượt forward làm control, 27 inference CPU; không gọi lần nữa khi pin còn hợp lệ. |
| Graph + đồng thuận hai view | Graph độc lập 21/27; đồng thuận 19/27 dù loại false support trong tuning. | Loại veto đồng thuận; 27 lượt graph thực, giữ hash. |
| Source-bound proof độc lập + fallback | Tuning 26/27 so với exact ML 23/27. Selection 20/27 và +2 net so với exact ML; vẫn 2 false S và 3 false C. | Chọn trước retrospective, không thay deployment. 27 selection × 2 view thực; tuning chấm lại cache. |
| Residual compact | Ưu tiên giữ tri thức pretrained và kiểm correction nhỏ trên chính supervision cũ; compact development giảm. | Loại; 70 bước, giữ weights/learning curve private. |

## F. RQ1 — trước và sau

| Metric | Gate mạnh | ML-only trước | V3 gốc | Proof-first | Scoped-v2 | Anchored | Target | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Accuracy | 92.86% | 88.69% | 72.02% | 45.24% | 33.33% | 89.29% | >= 90.00% | FAIL |
| Macro-F1 ba lớp | 92.77% | 88.15% | 72.23% | 35.84% | 16.67% | 89.00% | >= 90.00% | FAIL |
| S precision | 100.00% | 77.78% | 100.00% | 100.00% | NA | 75.68% | >= 95.00% | FAIL |
| S recall | 100.00% | 100.00% | 66.07% | 35.71% | 0.00% | 100.00% | >= 90.00% | PASS |
| C recall | 78.57% | 66.07% | 50.00% | 0.00% | 0.00% | 67.86% | >= 80.00% | FAIL |
| I recall | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | >= 80.00% | PASS |
| FSR | 0.00% | 14.29% | 0.00% | 0.00% | 0.00% | 16.07% | < 5.00% | FAIL |

Exact anchored: accuracy **150/168**; S precision **56/74**, S/C/I recall **56/56 / 38/56 / 56/56**; FSR **18/112**; false C **0/112**. Nhãn hàng/cột: S, C, I; chỉ thêm cột failure nếu có.

| Arm | Đúng | Confusion matrix |
|---|---:|---|
| A0 — V0 legacy yếu | 56/168 | `[[0,0,56],[0,0,56],[0,0,56]]` |
| A1 — gate nguồn mạnh lịch sử | 156/168 | `[[56,0,0],[0,44,12],[0,0,56]]` |
| A2/A10 — exact rules-only mới | 56/168 | `[[0,0,56],[0,0,56],[0,0,56]]` |
| A3 — pretrained ML-only trước | 149/168 | `[[56,0,0],[16,37,3],[0,0,56]]` |
| A4 — V3 gốc | 121/168 | `[[37,0,19],[0,28,28],[0,0,56]]` |
| A5 — proof-first | 76/168 | `[[20,0,36],[0,0,56],[0,0,56]]` |
| A6 — Scoped-v2 | 56/168 | `[[0,0,56],[0,0,56],[0,0,56]]` |
| A7 — Compatibility-v3 | 56/168 | `[[0,0,56],[0,0,56],[0,0,56]]` |
| A9 — Anchored | 150/168 | `[[56,0,0],[18,38,0],[0,0,56]]` |
| A11 — exact ML-only mới | 150/168 | `[[56,0,0],[18,38,0],[0,0,56]]` |

A8 (D03+R2) chỉ có đối chứng xác minh trên Weak-150 và Natural-36: Weak-150 Macro-F1 94.72% (S recall 88.00%); Natural-36 S recall 85.71%, FSR 33.33%. Không điền điểm challenge chưa đo.

## G. Đóng góp ML và nguyên nhân còn lại

| So với | Sai→đúng | Đúng→sai | Sai→sai khác | Net | False S mới / ngăn | False C mới / ngăn |
|---|---:|---:|---:|---:|---:|---:|
| strong-rules | 94 | 0 | 18 | 94 | 18 / 0 | 0 / 0 |
| matched-ml | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| legacy-source-gate | 10 | 16 | 2 | -6 | 18 / 0 | 0 / 0 |
| anchor-without-model | 94 | 0 | 18 | 94 | 18 / 0 | 0 / 0 |

Challenge cả 168 ca unresolved theo exact rules; 112 phán quyết S/C từ semantic. ML thêm 56 S đúng và 38 C đúng so với rules, kèm 18 false S mới. Exact hybrid trùng V2; phép chấm lại từ logits còn cho thấy nhánh graph-support không đổi nhãn nào so với raw legacy ở cohort này. Chưa có bằng chứng cho descriptive H1. Gate nguồn mạnh hơn 6 quyết định trên cohort này, nhưng từng có phản ví dụ do so token không xét cấu trúc.

Semantic-hard: **68.25%**, S **20/20**, C **4/20**. Order-32: S **16/16**, C **0/16**; mọi phản chứng thứ tự bị chấm S. Controlled-200 có **84** false C, bằng chứng graph/whole-claim NLI chưa phân biệt ổn định thiếu chứng cứ với phản chứng khi không có witness cấu trúc. Không dùng những nhãn hồi cứu này để fit lại.

| Family trên selection | Exact rules đúng | Exact ML đúng | Hybrid đúng |
|---|---:|---:|---:|
| conflict | 1/3 | 1/3 | 1/3 |
| endpoints | 1/3 | 3/3 | 3/3 |
| negation | 1/3 | 3/3 | 3/3 |
| normalization | 1/3 | 2/3 | 2/3 |
| outcome | 1/3 | 3/3 | 3/3 |
| parent_child | 1/3 | 2/3 | 2/3 |
| partial | 1/3 | 1/3 | 1/3 |
| reversed_order | 3/3 | 1/3 | 3/3 |
| voice | 2/3 | 2/3 | 2/3 |

## H. Lịch sử — các cohort đã phơi bày

| Cohort | n | Đúng | Full Macro-F1 | S recall | C recall | FSR | Confusion S/C/I |
|---|---:|---:|---:|---:|---:|---:|---|
| challenge | 168 | 150 | 89.00% | 56/56 | 38/56 | 18/112 | `[[56,0,0],[18,38,0],[0,0,56]]` |
| order_probe | 32 | 16 | NA | 16/16 | 0/16 | 16/16 | `[[16,0,0],[16,0,0],[0,0,0]]` |
| new_natural | 48 | 48 | NA | 48/48 | NA | NA | `[[48,0,0],[0,0,0],[0,0,0]]` |
| natural_s0 | 9 | 8 | NA | 8/8 | NA | 1/1 | `[[8,0,0],[0,0,0],[1,0,0]]` |
| natural18 | 18 | 18 | NA | 18/18 | NA | NA | `[[18,0,0],[0,0,0],[0,0,0]]` |
| controlled200 | 200 | 82 | 40.74% | 40/40 | 40/40 | 34/160 | `[[40,0,0],[0,40,0],[34,84,2]]` |
| draft20 | 20 | 15 | 44.70% | 13/15 | 0/1 | 1/5 | `[[13,0,2],[0,0,1],[1,1,2]]` |
| natural36 | 36 | 23 | NA | 17/21 | NA | 9/15 | `[[17,0,4],[0,0,0],[9,0,6]]` |
| weak150 | 150 | 97 | 63.56% | 46/50 | 27/50 | 34/100 | `[[46,0,4],[18,27,5],[16,10,24]]` |
| semantic_hard | 60 | 44 | 68.25% | 20/20 | 4/20 | 16/40 | `[[20,0,0],[16,4,0],[0,0,20]]` |

Semantic-hard là tập con challenge; order probe và các cohort lịch sử không được cộng thành cỡ mẫu độc lập. Cohort thiếu lớp có full Macro-F1 hoặc denominator tương ứng là NA.

## I. RQ2 và retrieval

| Cohort | Fork | CFR S2 → S3 | UCR S3 | CSA S3 | Citation | S gốc giữ | Repair giữ / chọn | Added unsupported |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| latest | 10 | 12/28 → 28/28 | 0/83 | 83/83 | 83/83 | 48/48 | 35/35 | 0 |
| historical | 4 | 6/14 → 14/14 | 0/32 | 32/32 | 32/32 | 18/18 | 14/14 | 0 |

Tổng 49 repair thực sự tái kiểm bằng model; mỗi repair qua cả hai view. Dùng exact S2 fork từ draft đã lưu, không gọi lại Qwen chỉ để tái tạo bản đối chứng. RET5, observation v2 và novelty cap 4 không đổi; thử nghiệm retrieval cũ 117/168 so với 165/168 citation sets không phải bằng chứng cải thiện downstream, chưa promote RET5 thay thế.

## J. Register L01–L43

**9 RESOLVED / 28 PARTIALLY_RESOLVED / 3 UNRESOLVED / 3 BLOCKED_BY_DATA**. Phân biệt cấu phần baseline đã xác minh với yêu cầu riêng của candidate.

| ID | Trạng thái trước | Nguyên nhân/giả thuyết nguồn | Can thiệp | Bằng chứng mới | Trạng thái hiện tại | Việc còn lại |
|---|---|---|---|---|---|---|
| L01 | PARTIALLY_RESOLVED | Rigid syntax misses natural wording | Tách NLI khỏi điều kiện parse đủ; kiểm coverage trên cohort cố định. | Challenge: 168/168 lượt legacy và 168/168 lượt graph. | PARTIALLY_RESOLVED | Semantic vẫn sai khi tham chiếu hoặc nghĩa vụ chưa được ràng buộc. |
| L02 | UNRESOLVED | Dropped legacy paths; word-set gate can misbind | Thêm proof/refutation giới hạn cho role, path và mốc thời gian; giữ gate mạnh chỉ làm đối chứng. | Challenge rules-only F1 16.67%; gate mạnh 92.77%. | PARTIALLY_RESOLVED | Chưa chứng minh khôi phục toàn bộ khả năng sound của gate lịch sử. |
| L03 | PARTIALLY_RESOLVED | Agreement veto discards previous directional decisions | Proof/refutation đầy đủ không bị NLI veto; test trực tiếp cả hai hướng. | Proof/refutation đầy đủ không bị NLI veto; test trực tiếp cả hai hướng. | PARTIALLY_RESOLVED | Cần duy trì độ phủ proof và kiểm phản chứng theo nguồn. |
| L04 | UNRESOLVED | Parser and alignment conflated | Hai lượt forward không phụ thuộc parser; semantic thực sự đổi quyết định. | Semantic-hard F1 68.25%; S recall 100.00%, C recall 20.00%. | PARTIALLY_RESOLVED | Các ngưỡng semantic-hard cần đánh giá riêng; hoạt động không đồng nghĩa đạt chất lượng. |
| L05 | UNRESOLVED | Proof and fallback coverage inadequate | Thoát all-I bằng semantic review; đo recall và abstention theo lớp. | Challenge S/C/I recall 100.00% / 67.86% / 100.00%. | PARTIALLY_RESOLVED | Không tăng recall bằng cách hạ tiêu chuẩn chứng cứ. |
| L06 | PARTIALLY_RESOLVED | Semantic score without complete evidence | Đo false S và độ chính xác S; kết quả NLI không thể tự release. | Challenge FSR 18/112; S precision 75.68%. | PARTIALLY_RESOLVED | Còn false S với mismatch/thiếu một phần chứng cứ. |
| L07 | UNRESOLVED | Mismatched entity can look like refutation | Phản chứng có witness nguồn khi bind đủ; không cấm dự đoán C chỉ vì parser thất bại. | Challenge false C 0/112; C recall 67.86%. | PARTIALLY_RESOLVED | Gắn C rõ vào refuting span; thiếu dữ liệu/mơ hồ không phải phủ định. |
| L08 | PARTIALLY_RESOLVED | Narrow grammar and event/clock binding gaps | Đối chiếu sự kiện có tên, clock tương thích và UTC; test đảo thứ tự citation. | Order-32: S 16/16; C 0/16. | PARTIALLY_RESOLVED | Còn thiếu bao phủ operand và diễn đạt gián tiếp. |
| L09 | PARTIALLY_RESOLVED | Display-name collision | Alias trùng không dùng làm proof thời gian. | Test không dùng alias trùng làm proof: PASS. Selection vẫn có 3 false C. | PARTIALLY_RESOLVED | Mơ hồ vẫn có thể ảnh hưởng dự đoán ngữ nghĩa. |
| L10 | PARTIALLY_RESOLVED | Bag of words disregards owner order | Graph giữ vai trò parent/child; tách khỏi eligibility vận hành. | Selection parent_child: 2/3 đúng. | PARTIALLY_RESOLVED | Chưa bao phủ đề cập vai trò gián tiếp trong claim tự nhiên. |
| L11 | PARTIALLY_RESOLVED | Image and ImageLoaded can be conflated | So vai trò process/module cùng sự kiện; so full path có thứ tự. | Selection active/passive: 2/3 đúng; test đảo path và role PASS. | PARTIALLY_RESOLVED | Bao phủ hữu hạn với thực thể và vai trò xác định được. |
| L12 | PARTIALLY_RESOLVED | Missing stable identity or conflicting observation | Join GUID nguồn hợp lệ, tránh GUID 0 và không join theo basename. | Tuning đạt S trên join fixture; một phản chứng join chưa giải ở 26/27. | PARTIALLY_RESOLVED | Chưa giải đủ phản chứng nhiều bản ghi và quan hệ gián tiếp. |
| L13 | UNRESOLVED | Templates don't transfer | Paraphrase được xử lý ngay cả khi không có proof cứng. | Natural-36 S recall 80.95%, FSR 60.00%. | PARTIALLY_RESOLVED | Natural-36 phải đồng thời đạt S recall và FSR. |
| L14 | PARTIALLY_RESOLVED | Extra constraints not checked | Lưu nghĩa vụ theo mệnh đề; không proof riêng mệnh đề lẻ thay cả claim. | Lưu nghĩa vụ theo mệnh đề; không proof riêng mệnh đề lẻ thay cả claim. | PARTIALLY_RESOLVED | Cần evidence-span alignment có khả năng kiểm đủ các mệnh đề. |
| L15 | PARTIALLY_RESOLVED | Unclear polarity and scoped qualifiers | Biểu diễn Initiated=false và logon thành công/thất bại rõ; không quy alert là outcome. | Selection negation: 3/3; alert/outcome 3/3. | PARTIALLY_RESOLVED | Cần thêm witness cho modality trong cách diễn đạt tự nhiên. |
| L16 | PARTIALLY_RESOLVED | One matched field mistaken for all facts | Không mở rộng operational eligibility từ predicted S thiếu proof. | Selection partial: 1/3. | PARTIALLY_RESOLVED | NLI câu toàn phần vẫn có nguy cơ chấm S khi thiếu một nghĩa vụ. |
| L17 | PARTIALLY_RESOLVED | V1 fallback excludes C | Nhận phản chứng khi trỏ đúng thuộc tính chức năng và đúng sự kiện. | Nhận phản chứng khi trỏ đúng thuộc tính chức năng và đúng sự kiện. | PARTIALLY_RESOLVED | Cần tăng C recall mà không tăng false C. |
| L18 | PARTIALLY_RESOLVED | First-match hides conflicts | Không chọn chứng cứ chỉ theo thứ tự trích dẫn; fixture xung đột có rationale và nhãn I khi không xác định được tham chiếu. | Selection conflict: 1/3. | PARTIALLY_RESOLVED | Chưa có bộ hiệu đính xung đột đa nguồn đủ rộng. |
| L19 | RESOLVED | Prior cache representation not empirically verified | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | RESOLVED | Prior cache representation not empirically verified |
| L20 | PARTIALLY_RESOLVED | Representation not fit for task | Chạy residual 70 bước, không thay encoder, dùng lại cache đúng hợp đồng compact. | 5 epoch, 6675 lượt cặp và 12 tham số. | PARTIALLY_RESOLVED | Không chọn adaptation có điểm development thấp hơn. |
| L21 | UNRESOLVED | Representation or mechanism shift | Residual giới hạn vẫn giảm Macro-F1 compact từ 84,96% xuống 83,81%. | Residual giới hạn vẫn giảm Macro-F1 compact từ 84,96% xuống 83,81%. | UNRESOLVED | Chưa có head từ supervision hiện tại cải thiện control sát nhất. |
| L22 | PARTIALLY_RESOLVED | Likelihood may mask reference limitations | Leave-one-lineage-out đo NLL/Brier/ECE/risk-coverage, không dùng nhiệt độ đã fit. | Leave-one-lineage-out đo NLL/Brier/ECE/risk-coverage, không dùng nhiệt độ đã fit. | PARTIALLY_RESOLVED | Dataset development nhỏ và phụ thuộc; chưa có calibration sản xuất. |
| L23 | BLOCKED_BY_DATA | Typed proof solves entire dev roster | 54 ca mới phân biệt các arm trên tuning/selection mà development-168 bão hòa không làm được. | 54 ca mới phân biệt các arm trên tuning/selection mà development-168 bão hòa không làm được. | RESOLVED | Chỉ giải quyết tín hiệu development; không hàm ý độc lập khoa học. |
| L24 | PARTIALLY_RESOLVED | ML standalone not useful net contribution | Chọn candidate +2 net đúng so với exact ML trên selection và hash freeze trước hồi cứu. | Chọn candidate +2 net đúng so với exact ML trên selection và hash freeze trước hồi cứu. | RESOLVED | Không áp dụng việc chọn này cho một claim xác nhận tổng quát. |
| L25 | UNRESOLVED | Cross-family proof coverage loss | Replay chính xác các cohort cũ và bảo toàn đối chứng D03+R2 lịch sử. | Weak-150 F1 63.56%; S recall 92.00%. | UNRESOLVED | Khôi phục đồng thời các ngưỡng Weak-150 và Natural-36 nếu chưa đạt. |
| L26 | UNRESOLVED | Weak exact comparator | Tính chuyển tiếp với exact rules, ML và gate mạnh; tách H1. | Challenge net so với exact rules 94, exact ML 0, gate mạnh -6. | PARTIALLY_RESOLVED | So với rules yếu không đủ; cần lợi ích đồng thời với control mạnh / rủi ro. |
| L27 | PARTIALLY_RESOLVED | Potential duplicates and identical-input conflict | Manifest và train pair không đổi; hai near-duplicate trái nhãn có chứng cứ khác nhau. | Manifest và train pair không đổi; hai near-duplicate trái nhãn có chứng cứ khác nhau. | PARTIALLY_RESOLVED | Chưa adjudicate source độc lập; không sửa hoặc gộp nhãn. |
| L28 | BLOCKED_BY_DATA | No independent human annotations | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | BLOCKED_BY_DATA | No independent human annotations |
| L29 | PARTIALLY_RESOLVED | ID not proof of independence | 18 lineage fixture tách nhau; đối chiếu exact scope/ID/claim với train. | 18 lineage fixture tách nhau; đối chiếu exact scope/ID/claim với train. | PARTIALLY_RESOLVED | Không suy ra corpus cũ độc lập. |
| L30 | PARTIALLY_RESOLVED | Template or identity leakage | Model không nhận ID benchmark, nhãn, partition hay rule family làm feature. | Model không nhận ID benchmark, nhãn, partition hay rule family làm feature. | PARTIALLY_RESOLVED | Audit exact không loại được shortcut ngữ nghĩa. |
| L31 | BLOCKED_BY_DATA | No permitted untouched independent reference | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | BLOCKED_BY_DATA | No permitted untouched independent reference |
| L32 | BLOCKED_BY_DATA | Natural reference lacks C/I | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | BLOCKED_BY_DATA | Natural reference lacks C/I |
| L33 | PARTIALLY_RESOLVED | Scope and budget can remove witnesses | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | PARTIALLY_RESOLVED | Scope and budget can remove witnesses |
| L34 | PARTIALLY_RESOLVED | Silent truncation could lose evidence | Hai view thống kê token; không silently truncate; lỗi over-budget tách riêng. | Replay có 0 technical failure trên các roster chính, không loại khỏi đánh giá. | PARTIALLY_RESOLVED | Kiểm budget đa witness rộng hơn mà không mất chứng cứ. |
| L35 | PARTIALLY_RESOLVED | Generated details can be unsupported | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | PARTIALLY_RESOLVED | Generated details can be unsupported |
| L36 | RESOLVED | Retrieval bounds attainable recall | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | RQ2 candidate: latest 28/28; historical 14/14. | RESOLVED | Retrieval bounds attainable recall |
| L37 | RESOLVED | New proof could widen release | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | Unsupported do repair đưa vào: latest 0; historical 0. | RESOLVED | New proof could widen release |
| L38 | RESOLVED | Different eligibility changes outcomes | Giữ trạng thái cũ; không thay cấu phần hay thẩm quyền. | 14 exact forks; xem các metric candidate trong bảng RQ2. | RESOLVED | Different eligibility changes outcomes |
| L39 | RESOLVED | New candidate may alter routing | Không gán smoke của scoped-v2 cho candidate mới. | Giữ receipt smoke thực của scoped-v2 như chứng cứ lịch sử riêng; smoke anchored: NOT RUN. | RESOLVED | New candidate may alter routing |
| L40 | PARTIALLY_RESOLVED | Costly encoding and runtime load | Đo load, wall clock theo cohort và peak RSS lấy mẫu offline. | Candidate replay cold-load 30.20 s; peak RSS 1.72 GiB. | PARTIALLY_RESOLVED | Chưa đo RAM tổng trên host triển khai hay SLA live. |
| L41 | RESOLVED | New paths may bypass validation | 32 kiểm thử security PASS; scope kiểm trước inference, không đổi runtime mặc định. | 32 security PASS và 0 scope failure đo được. | RESOLVED | TLS/RBAC live không được tuyên bố. |
| L42 | RESOLVED | Dirty source/cache identity drift | Kiểm pin source, manifest, chấm lại RQ1 và kiểm fork/metric RQ2. | Kiểm pin source, manifest, chấm lại RQ1 và kiểm fork/metric RQ2. | RESOLVED | Kết quả tái lập theo version và phạm vi đã đo. |
| L43 | UNRESOLVED | Quality and engineering are independent | Tách điều kiện chất lượng và nghiệm thu hệ thống. | MODEL_QUALITY_TARGET_NOT_MET; PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET. | UNRESOLVED | Không đề xuất promotion hay chạy smoke nếu prerequisite chất lượng chưa đạt. |

## K. Software, bảo mật và tái lập

- PASSED: **35** focused, **32** security và **1021** full. Replay dùng **681 lượt legacy + 681 lượt graph** trên 9 roster chính; thêm 49 repair × 2 view. Scope failures **0**; technical failures **0**, không loại khỏi mẫu số.
- Tái lập PASSED: pin source/checkpoint/candidate, chấm lại từng roster và semantic-hard, kiểm 14 exact forks/RQ2 re-count, giữ lock SHA-256 `0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4`. Cold-load 30.20 s, tổng wall theo roster 701.44 s, peak RSS lấy mẫu 1.72 GiB. Đây không phải SLA hay RAM sống của host vận hành.
- NOT RUN: smoke end-to-end actual Qwen/API/dashboard của chính candidate, vì chưa đạt prerequisite model; không dùng lại receipt scoped-v2 để chấm. Live homelab và Environment B không truy cập, RQ3 deferred.
- Khôi phục lỗi chạy: fixture adapter cần tag nội bộ synthetic `train` nhưng partition diagnostic được giữ ở metadata riêng; lần fit cache đầu từ chối sai index, sau đó khôi phục đúng thứ tự chunk đã pin. Lần focused đầu với full-path không suy ra từ basename bị fail; fixture được sửa để cung cấp cả đường dẫn hai bên, không hạ điều kiện proof.

Lệnh tái lập chính (dùng venv dự án, `PYTHONPATH=src;scripts;tests;.` và chạy offline):

- `python -B scripts/course_prehomelab_verify_v1.py --sprint <prior-private-sprint>`
- `python -B scripts/course_semantic_first_v1.py --output <new-private-dir> --partition tuning`
- `python -B scripts/course_semantic_first_replay_v1.py replay --output <new-private-replay> --input <frozen-candidate> --pin <sha256>`
- `python -B scripts/course_semantic_first_adapt_v1.py --output <new-private-dir>`
- `python -B -m unittest discover -s tests -q`
- `python -B scripts/course_semantic_first_acceptance_v1.py --private-run <experiment-root> --output <new-aggregate>`

## L. Ma trận acceptance đầy đủ

Candidate: 15 FAIL, 35 PASS, 3 NOT RUN. Ba gate runtime của candidate không chạy; không thay thế bằng trạng thái cũ. Gate development tách riêng: 7/7 điều kiện chọn candidate PASS. Independent human gold và production calibration: NOT ESTABLISHED; live: NOT RUN.

| Nhóm | Gate | Cũ | Quan sát mới | Điều kiện | Trạng thái mới |
|---|---|---|---:|---|---|
| frozen-model | challenge_accuracy | FAIL | 0.892857 | >= 0.900000 | FAIL |
| frozen-model | challenge_full_class_macro_f1 | FAIL | 0.890016 | >= 0.900000 | FAIL |
| frozen-model | challenge_supported_precision | NOT ESTABLISHED | 0.756757 | >= 0.950000 | FAIL |
| frozen-model | challenge_supported_recall | FAIL | 1 | >= 0.900000 | PASS |
| frozen-model | challenge_contradicted_recall | FAIL | 0.678571 | >= 0.800000 | FAIL |
| frozen-model | challenge_insufficient_recall | PASS | 1 | >= 0.800000 | PASS |
| frozen-model | challenge_fsr | PASS | 0.160714 | < 0.0500000 | FAIL |
| frozen-model | weak150_supported_recall | FAIL | 0.920000 | >= 0.830000 | PASS |
| frozen-model | weak150_full_class_macro_f1 | FAIL | 0.635565 | >= 0.897000 | FAIL |
| frozen-model | natural36_supported_recall | FAIL | 0.809524 | >= 0.757000 | PASS |
| frozen-model | natural36_fsr | PASS | 0.600000 | < 0.0500000 | FAIL |
| frozen-model | natural18_supported_recall | PASS | 1 | >= 0.950000 | PASS |
| owner-objective | semantic_hard_full_class_macro_f1 | FAIL | 0.682540 | >= 0.800000 | FAIL |
| owner-objective | semantic_hard_supported_recall | FAIL | 1 | >= 0.800000 | PASS |
| owner-objective | semantic_hard_contradicted_recall | FAIL | 0.200000 | >= 0.800000 | FAIL |
| owner-objective | order_probe_supported_recall | FAIL | 1 | >= 0.900000 | PASS |
| owner-objective | order_probe_contradicted_recall | FAIL | 0 | >= 0.800000 | FAIL |
| owner-objective | order_probe_supported_correct | FAIL | 16 | >= 15 | PASS |
| owner-objective | order_probe_contradicted_correct | FAIL | 0 | >= 13 | FAIL |
| useful-ml | contribution_vs_strong-rules | FAIL | 94 | > 0 | PASS |
| useful-ml | contribution_vs_legacy-source-gate | FAIL | -6 | > 0 | FAIL |
| useful-ml | contribution_vs_anchor-without-model | FAIL | 94 | > 0 | PASS |
| descriptive-h1 | hybrid_vs_matched_ml_full_class_macro_f1 | FAIL | 0.890016 | > 0.890016 | FAIL |
| descriptive-h1 | hybrid_vs_matched_ml_supported_precision | NOT ESTABLISHED | 0.756757 | > 0.756757 | FAIL |
| descriptive-h1 | hybrid_vs_matched_ml_fsr | PASS | 0.160714 | < 0.160714 | FAIL |
| rq2 | latest_cfr | PASS | 1 | >= 0.900000 | PASS |
| rq2 | latest_ucr | PASS | 0 | < 0.0500000 | PASS |
| rq2 | latest_csa | PASS | 1 | >= 0.950000 | PASS |
| rq2 | latest_citation_validity | PASS | 1 | = 1 | PASS |
| rq2 | latest_introduced_unsupported | PASS | 0 | = 0 | PASS |
| rq2 | latest_exact_s2_forks | PASS | 10 | = 10 | PASS |
| rq2 | historical_cfr | PASS | 1 | >= 0.900000 | PASS |
| rq2 | historical_ucr | PASS | 0 | < 0.0500000 | PASS |
| rq2 | historical_csa | PASS | 1 | >= 0.950000 | PASS |
| rq2 | historical_citation_validity | PASS | 1 | = 1 | PASS |
| rq2 | historical_introduced_unsupported | PASS | 0 | = 0 | PASS |
| rq2 | historical_exact_s2_forks | PASS | 4 | = 4 | PASS |
| engineering | technical_failure | PASS | 0 | = 0 | PASS |
| engineering | scope_failure | PASS | 0 | = 0 | PASS |
| engineering | dataset_population_fixed | PASS | true | = true | PASS |
| engineering | dataset_exact_development_overlap | PASS | 0 | = 0 | PASS |
| engineering | deployment_lock | PASS | 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 | = 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 | PASS |
| engineering | paired_feature_parity | PASS | true | = true | PASS |
| engineering | actual_fixed_training_rows | PASS | 1335 | = 1335 | PASS |
| engineering | actual_offline_smoke | PASS | NA | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | NOT RUN |
| engineering | retrieval_scope_violations | PASS | 0 | = 0 | PASS |
| engineering | retrieval_fields_truncated | PASS | 0 | = 0 | PASS |
| engineering | offline_runtime_within_supervised_worker_limits | PASS | NA | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | NOT RUN |
| engineering | runtime_profile_measured_batches | PASS | NA | = 12 | NOT RUN |
| engineering | focused | PASS | 0 | = 0 | PASS |
| engineering | full | PASS | 0 | = 0 | PASS |
| engineering | security | PASS | 0 | = 0 | PASS |
| engineering | reproducibility | PASS | 0 | = 0 | PASS |

## M. Quyết định cuối

1. **Development saturation:** đã có tín hiệu hữu ích trên suite mới; bộ 168 cũ vẫn bão hòa.
2. **Semantic fallback:** có và chạy không cần parser gate.
3. **Classification collapse:** đã bỏ all-I; một số cohort vẫn có thiên lệch theo lớp.
4. **Contradiction recognition:** challenge 38/56, mới có C thật nhưng chưa đạt 80%.
5. **Temporal:** chưa đạt; order-32 C 0/16.
6. **Semantic-hard:** chưa đạt; Macro-F1 68.25%.
7. **Vượt exact ML-only:** không trên challenge.
8. **Vượt exact sound rules-only:** có net +94 về số đúng challenge, nhưng thêm false support nên chưa đạt yêu cầu hữu ích/an toàn đồng thời.
9. **Khôi phục hồi quy lịch sử:** chưa; Weak-150 Macro-F1 63.56%, Natural-36 FSR 60.00% và Controlled-200 giảm.
10. **Dataset:** giữ nguyên; không thêm dữ liệu/cặp train, không đổi frozen rosters.
11. **RQ2:** bảo toàn trong hai replay đã đo.
12. **Frozen targets:** không đồng thời PASS.
13. **Limitation:** 9/43 RESOLVED trong đúng phạm vi được ghi, không có nghĩa candidate đã sẵn sàng.
14. **Deployment proposal:** không.
15. **Pre-homelab acceptance:** không; lock D03+R2 analyst-review-only mặc định vẫn disabled.
16. **Cần dữ liệu độc lập hoặc phép đo ngoài sprint:** L28 (nhãn độc lập), L31 (độc lập evaluation), L32 (natural C/I), L39/L40/L43 (smoke chính candidate, tài nguyên và live/RBAC/TLS).

**Điểm tiếp tục:** mở một batch diagnostic development mới, không trùng lineage/nhãn selection đã dùng, để kiểm chứng liên kết referent–thuộc tính chức năng và order trên đồng hồ có witness. Bắt đầu bằng cặp phản chứng phân biệt «một observation khác» với «đúng observation bị refute», và cặp time đảo quan hệ giữ nguyên citation. Tiêu chí trước-score: tăng C đúng ở nhóm rules chưa giải, không thêm false S/C so với exact ML-only. Kết quả hiện tại xác định blocker cụ thể: 18 false S trên challenge, 0/16 C trên order, 84 false C trên Controlled-200. Không dùng từng hàng hồi cứu để thiết kế fixture hay chọn ngưỡng. Ba lượt can thiệp đã chạy trong sprint này; đây là checkpoint chưa đạt mục tiêu, không phải nghiệm thu.

[Diagnostics](../experiments/course-semantic-development-diagnostics-v1.json) · [Aggregate](../experiments/course-semantic-first-remediation-results-v1.json) · [Limitation register](../experiments/course-semantic-first-limitations-v1.json)
