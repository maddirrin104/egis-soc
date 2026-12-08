# EGIS-SOC — Semantic verifier, challenge S/C/I và homelab (07-12-2026)

## Phạm vi và tóm tắt kỹ thuật

Sprint triển khai verifier tách khỏi representation dùng cho Qwen, benchmark checkpoint thật, đánh giá hybrid trên challenge đủ ba lớp và chạy lại RQ2 với S2 được khóa. Giữ nguyên 50 bundle, 1.335 cặp train, RET5, observation v2, ranker novelty cap 4 và tất cả protocol, nhãn, split, deployment lock đã khóa. Không chạy RQ3, OOD, live Splunk, BOTSv3 hay thu thập nguồn lớn.

Nguồn và thao tác: [verifier](../src/egis_soc/course_semantic_verifier_v1.py), [tạo challenge](../scripts/course_semantic_dataset_v1.py), [benchmark](../scripts/course_semantic_bench_v1.py), [generation](../scripts/course_semantic_generate_v1.py), [seal/RQ1/RQ2](../scripts/course_semantic_evaluate_v1.py), [worker opt-in](../src/egis_soc/homelab_course_semantic_v1.py). Model và dữ liệu chỉ được xử lý local. Phán quyết semantic không tự thành operational fact, không tự đóng incident.

## 1. Root cause: serialization có ảnh hưởng; không thấy lỗi index

| Kiểm tra | Actual result | Kết luận |
|---|---|---|
| Checkpoint distilRoBERTa bản pin | contradiction = 0; entailment = 1; neutral = 2; 3/3 sanity cases khớp expected | Không đảo mapping |
| Direct forward vs adapter | Logits trùng từng giá trị trên ba sanity case và một claim thật natural-18 | Không thấy adapter đảo thứ tự |
| Token budget | Natural-18 observation v2 tối đa 190 token trên giới hạn adapter 512; 18/18 forward, không cắt | Truncation không giải thích 0/18 |
| A/B cùng 18 claim/evidence | Observation JSON: 0 S / 18 C / 0 I argmax. Compact: 2 S / 16 C / 0 I. Typed prose: 2 S / 10 C / 6 I | Representation thay đổi kết quả nhưng distil vẫn bỏ sót 16/18 S; domain/reasoning còn hạn chế |
| D03 CLS/LR | Kiểm checkpoint, tokenizer cùng encoder, pinned compact-v1, frozen final-layer CLS float32: 768 features, class order C/I/S; danh tính artifact đã pin | Không feed representation mới vào head đã train |

[NLI mapping và head audit](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-start-v1-20261207-01/nli-backend-audit.json) · [A/B natural-18](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-natural18-audit-v1-20261207-01/natural18-distil-representation-audit.json). Thay serialization không chữa hết lỗi; không suy diễn nguyên nhân chi tiết trong weights. Evidence verbalisations chỉ mô tả record và clock order cùng host/sensor, không suy ra attack outcome, hành vi nhân quả hay execution từ kết nối.

## 2. Dữ liệu, leakage và cách train/selection

| Population | Cặp/claim | S/C/I | Scope và vai trò |
|---|---:|---:|---|
| Existing training, nguyên trạng | 1.335 | 528/451/356 | Head đã tồn tại; không train lại |
| Development challenge | 168 | 56/56/56 | 8 SOCBED bundle run 01/02, chỉ chọn representation/backend/gate |
| Locked three-class challenge | 168 | 56/56/56 | 8 SOCBED bundle run 06/10, cohort tổng hợp tách khỏi natural |
| New Qwen S1 | 48 | 48/0/0 | 8 SOCBED Windows/Suricata + 2 PDS tái sử dụng lineage đã phơi nhiễm |
| S0* phụ | 9 | 8/0/1 | Chỉ 3 bundle đã ấn định, đã annotate source-first |
| Historical replays | 424 | Theo từng cohort | 150 weak, 20 draft, 200 controlled, 36 natural, 18 natural |

Challenge có **48 cặp nhiều evidence** trong mỗi split và các trường hợp paraphrase, thuộc tính sở hữu, connection protocol, phủ định bằng giá trị ghi đè, thứ tự clock, missing fields và suy diễn compromise. Rubric “semantic-hard” là paraphrase ngoài biểu mẫu chuẩn, thuộc tính thiếu hoặc hai record; không xác định bằng V0 failure. Đây là challenge kiểm soát trên trường đã minimize: không dựng auth/module/destination fields thật khi scope không có. PDS natural có record tải module thực; fixture auth là synthetic, không đưa vào challenge. Không bơm claim để đạt target 300/60.

- [Manifest leakage/role](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-dataset-v1-20261207-02/dataset-split-manifest.json): không trùng incident, text, pair ID, mutation family, template family, evidence ID hoặc raw digest giữa development/challenge; không giao evidence ID với 1.335 cặp train đã có. Natural SOCBED khác run; PDS cùng ancestry với train, không gọi unseen. Vẫn còn một SOCBED lineage và cùng loại predicate/template scenario; **0 independent test**.
- References challenge được dựng từ source trước suy luận; natural dùng audit nguyên câu so với record rồi agent duyệt 9 câu không theo mẫu, trước predictions. `AI_ASSISTED_REFERENCE / NOT_GOLD`; không human gold. Dùng deterministic check và mẫu câu để lập nhãn vẫn có thiên lệch grammar; báo cáo tách.
- Không fit mới. Hai gate 0,60/0,15 và 0,80/0,20 được thử trên development, **không** calibration probability. Challenge, natural và old diagnostic không dùng chọn model. New authored pairs đều development-validation hoặc locked evaluation, không phải eligible train-only. D03/Expanded giữ hợp đồng compact CLS và head cũ. Mục tiêu sprint không biện minh train lại trên chính cặp đánh giá.
- [Development comparison](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-bench-v1-20261207-01/semantic-backend-comparison.csv) · [Natural reference seal](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-natural-references-v1-20261207-01/natural-reference-seal.json). Các archive cửa sổ thực, claims và review chỉ lưu ở private storage.

## 3. Verification và thao tác tái lập

Các runner tạo thư mục mới, không ghi đè output. Từ worktree phase-4, dùng cùng interpreter, model cache local và pins dưới đây. Đánh giá lại từ generation/reference seal không gọi lại Qwen; dùng output private mới. Phiên triển khai thông thường vẫn theo [quickstart D03+R2 đã khóa](homelab-pilot-v1-deployment.md); worker thử nghiệm chỉ được đưa vào app qua entry point opt-in của fixture.

```powershell
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$egisDev = 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_CACHE = "$env:LOCALAPPDATA/EGIS-SOC/model-cache/hub"
$g = "$egisDev/course-semantic-generation-v1-20261207-01"
$d = "$egisDev/course-semantic-dataset-v1-20261207-02"
$s = "$egisDev/course-semantic-bench-v1-20261207-01/selected-semantic-backend-config.json"
$r = "$egisDev/course-semantic-natural-references-v1-20261207-01/natural-reference-seal.json"
& $egisPy -B scripts/course_semantic_evaluate_v1.py evaluate `
  --generation $g --pin (Get-FileHash "$g/manifest.json").Hash.ToLower() `
  --dataset $d --dataset-pin (Get-FileHash "$d/manifest.json").Hash.ToLower() `
  --selection $s --selection-pin (Get-FileHash $s).Hash.ToLower() `
  --references $r --references-pin (Get-FileHash $r).Hash.ToLower() `
  --output "$egisDev/REPLACE-with-new-private-evaluation"
& $egisPy -B scripts/course_semantic_smoke_v1.py --selection $s `
  --selection-pin (Get-FileHash $s).Hash.ToLower() `
  --output "$egisDev/REPLACE-with-new-private-fixture"
& $egisPy -B -m unittest discover -s tests -p 'test*.py'
& $egisPy -B scripts/context_status.py --check
git diff --check
```

Tái lập phải dùng các manifest SHA đã lưu ở receipt chốt; tính hash như trên chỉ có ý nghĩa sau khi so sánh với seal gốc. Không dùng live endpoint/credentials để chạy hai lệnh trên. Để kích hoạt pilot ở target: owner cung cấp CA đáng tin, endpoint Splunk được duyệt, role/token read-only giới hạn đúng index/host/source, tenant và incident đã triage. Dùng quy trình readiness/STOP/rollback của [lock v2](../experiments/course-natural-homelab-lock-v2.json); giữ 15 s / 50 events / 1 MB / 15 phút. Không gửi secret vào chat. Live không phải bằng chứng cần để hoàn thành phép thử offline và không được tính PASS.

## 4. Backend đã khóa và fixture vận hành

Development chọn **ModernBERT NLI + relation-aware premise**, gate **0,80 / margin 0,20**. V2/V3 dùng chung exact source membership, thứ tự, checkpoint, tokenizer, premise và forward; khác nhau ở typed proof/refutation và gate source binding. Trên development, V3 Macro-F1 **92,77%**, thêm **100** quyết định đúng, **0** quyết định sai so với V0; đó không phải kết quả locked challenge. Prose đóng gói sự kiện và có thể diễn giải thứ tự từ timestamp cùng host/provider/channel; không coi đó là suy luận đa nguồn tổng quát.

[Actual fixture receipt](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-operational-v1-20261207-01/selected-semantic-runtime-receipt.json): transport fixture → private quarantine → exact canonical admission → RET5 → Qwen thật → ModernBERT relation thật → novel4 → reverify → authenticated API → Streamlit AppTest. Hai dòng analyst review, một repair recheck. 401 khi thiếu auth; foreign tenant 403; foreign evidence 404; STOP 503; raw XML không xuất report. Watchdog/cancellation/atomic output còn nguyên và được regression suite kiểm tra. Không sinh action từ text log không đáng tin, không auto-admit hay auto-confirm incident.

Wall **44,62 s**; sampled worker/Ollama peak **6,14 GiB**. Model load **16,94 s**; retrieval **1,26 ms**; Qwen **13,97 s**; verify **0,20 s**; repair **0,18 s**; phần còn lại gồm supervision/API/UI. Ảnh chụp bộ nhớ host 31,16 GiB hữu dụng, khoảng 12,81 GiB free tại một thời điểm giữa các job, không thay cho deployed memory check. Fixture chạy cạnh các job đánh giá local; không dùng phép so với 30,48 s cũ làm causal latency gain hoặc chênh SLA. Không chạy live, không kiểm chứng target network/TLS liên máy hay cold/warm benchmark lặp.

## 5. RQ1 — kết quả locked challenge, 168 cặp

| Arm | Accuracy | Macro-F1 (S/C/I) | S precision | S recall | C recall | I recall | FSR |
|---|---:|---:|---:|---:|---:|---:|---:|
| V0 — typed rules cũ | 33,33% | 16,67% | NA | 0/56 | 0/56 | 56/56 | 0/112 |
| V1 — TF-IDF/LR | 33,33% | 16,67% | 56/168 | 56/56 | 0/56 | 0/56 | 112/112 |
| V2 — matched ModernBERT | **76,79%** | **76,62%** | 37/45 | 37/56 | 36/56 | 56/56 | 8/112 |
| **V3 — ModernBERT + source gates** | **72,02%** | **72,23%** | **37/37** | **37/56** | **28/56** | **56/56** | **0/112** |
| D03+R2 | 50,60% | 48,66% | 14/14 | 14/56 | 42/56 | 29/56 | 0/112 |
| Structured+R2 | 69,05% | 64,24% | 48/56 | 48/56 | 12/56 | 56/56 | 8/112 |
| Expanded CLS/LR | 53,57% | 52,95% | 19/19 | 19/56 | 41/56 | 30/56 | 0/112 |

Confusion V3, hàng reference và cột prediction S/C/I: `[[37,0,19],[0,28,28],[0,0,56]]`. V2: `[[37,0,19],[8,36,12],[0,0,56]]`. V3 giảm false support **8 → 0 trên 112**, nhưng giữ lại ít phán quyết C đúng hơn. V2/V3 đều không có false contradiction trên challenge; D03+R2 có **43/112** false contradiction (27 I→C trên 56 I) trên **cùng challenge**. V3 đạt precision S, I recall và FSR target mô tả; không đạt accuracy, Macro-F1, S recall hay C recall.

- V3 đổi **65/168** so với V0, tất cả đúng (37 Supported, 28 Contradicted); không ở đây có false support hoặc false contradiction do ML mới thêm. Đây là cải thiện so với bộ rules **cũ** vốn abstain toàn bộ phrasing này. Không phải ML làm tốt hơn cả các kiểm tra source mới.
- Đối chứng gate-only, dùng đủ cùng source conditions nhưng bỏ yêu cầu model đồng ý, đổi thêm **35** phán quyết đúng; model lọc mất 35 câu đúng và không sửa câu sai nào do gate trong challenge này. Các gate có vai trò quyết định lớn; chưa chứng minh ML đóng góp hữu ích vượt source-gate baseline mạnh hơn. Gate-only chỉ là ablation sau khóa, **không** phải model được chọn hay thay đổi live policy.
- H1 **không được hỗ trợ về overall Macro-F1/accuracy** trong phép so V3–V2; chỉ hỗ trợ trade-off an toàn (giảm FSR với recall C thấp hơn). ModernBERT relation được chọn theo development chứ không theo điểm ở bảng này. Không tuning tiếp trên phenotypes locked.

Các profile trên development, V2/V3 Macro-F1: distil observation **26,5/22,7%**, distil compact **22,5/27,8%**, distil typed **47,3/44,7%**, distil relation **51,1/48,6%**, Modern structured **46,4/46,4%**, Modern typed **91,6/87,7%**, Modern relation đã chọn **97,6/92,8%**, D03 raw compact **42,1/46,7%**, Expanded raw compact **47,7/53,3%**. Không cắt token trong benchmark; observation distil trung bình 201,1 token/pair, Modern relation 141,4. Đổi cả model và premise không phải hiệu ứng riêng trên weights; so A/B cùng model ở §1 và các dòng Modern structured/typed/relation.

Hai kiểm tra khó được chốt trước scoring, không trộn vào mẫu số 168: (1) subset quan hệ thời gian / parent ownership **60** cặp, V3 Macro-F1 **28,65%** so với V2 **40,28%**; tăng bốn quyết định đúng so với V0 nhưng không nhận đúng reference C nào trong subset. (2) probe giữ nguyên claim, đảo thứ tự hai citation thật, **16 S / 16 C**: V3 giữ **16/16 S** và trả **I cho 16/16 C**, không false support nhưng không xử lý đủ phản chứng temporal. Macro-F1 ba lớp không xác lập trên probe hai lớp. Đây là điểm nghẽn còn lại dù representation có diễn giải clock order; không quy cho truncation hay map sai. Trên exact paraphrase kết nối có protocol, host và giờ được bind, model đã đổi V0-I thành S; với port/compromise không có trường hoặc source authority, giữ I. Đối chiếu các trường hợp qua [error traces](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-evaluation-v1-20261207-01/challenge-errors.jsonl).

## 6. RQ1 tự nhiên

Qwen thực chạy **13/13** lượt thành công. S1 có **48 claim trên 10 bundle** (12 ở Windows/Sigma, 24 ở Suricata, 12 ở 2 PDS-01). Cả 48 claim S1 là Supported qua source check. V2 giữ **45/48**, V0 và V3 đều giữ **48/48**; D03+R2 **28/48**, Structured+R2 **36/48**, Expanded **34/48**. Không có C/I tự nhiên trong S1: không báo FSR hoặc Macro-F1 ba lớp là 0 hay 1. V3 không tạo phán quyết mới so với V0 trên S1; cả hai xử lý được câu dạng source field mà Qwen produce. S0* phụ 3 case có **8 S / 1 I**; lỗi còn lại gán process image ở một PDS event chỉ giữ ParentImage.

S1 actual median/p95 **38,58/49,75 s**, tổng **15.898 input / 4.839 output tokens**. S0* phụ **33,20/35,15 s**, **2.025/1.339 tokens**. Peak combined sampled RSS batch **5,11 GiB**. Không claim cohort S1 lớn bằng 60/100 hoặc có independent main test. [Generation manifest](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-generation-v1-20261207-01/manifest.json).

## 7. RQ2 — exact S2 fork, không thay novelty cap 4

| Arm | CFR (SOCBED) | Omission rate | UCR (claims) | CSA | Citation validity |
|---|---:|---:|---:|---:|---:|
| S0* phụ, chỉ 3 bundle đã ấn định | 1/7 | 6/7 | 1/9 | 8/9 | 9/9 |
| S1, whole new cohort | 12/28 | 16/28 | 0/48 | 48/48 | 48/48 |
| S2, proof-eligible retained | 12/28 | 16/28 | 0/48 | 48/48 | 48/48 |
| **S3 novel4** | **28/28** | **0/28** | **0/83** | **83/83** | **83/83** |

CFR dùng 28 fact source-first SOCBED đã có: **28 available → 28 retrieved → 28 extractable → 12 generated và retained → 16 repaired/reverified → 28 covered**. UCR/CSA gồm claim của cả 10 report S1/S2/S3. Không có PDS reference inventory tương thích, vì vậy **PDS CFR = NA**, không phải 0%. Giữ **48/48** Supported gốc. **35/35** repair có support; 16 thuộc rubric và 19 là quan sát có nguồn ngoài rubric, gồm PDS. S3 chép nguyên prefix của S2 đã hash; mới bổ sung observation có typed proof. **ΔCFR +57,14 điểm %**, ΔUCR/ΔCSA **0 điểm %** và absolute unsupported mới **0**. Đây là mô tả phù hợp H2 trong cohort đã phơi nhiễm, không phải non-inferiority thống kê với δ=0,03. Không dùng S0* khác scope để suy nhân quả.

[Exact S2 archives/rechecks và coverage funnel](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-evaluation-v1-20261207-01/rq2-new/). Windows/Sigma, Suricata và PDS đã thực sự chạy Qwen + selected verifier và scorable report trong cohort này; synthetic fixture ở §4 mới là lộ trình operational API/dashboard, không gọi ba nguồn là live transport case.

### Replay cùng input và phương án ghép D03+R2

Với 4 draft cũ đã khóa (không gọi Qwen lại), selected verifier giữ đúng kết quả trước: **S2 6/14 → S3 14/14**, **0/32 UCR**, **32/32 CSA và citations**. Trên chính natural-18, ModernBERT argmax cho **18/18 S** với structured, typed và relation; gate 0,80/0,20 giữ **16/18** ở V2 và typed proof khôi phục **18/18** ở V3. Điều này xác nhận representation/checkpoint giúp đối chứng điều trị sentinel, không khẳng định cắt giảm lỗi trên mọi loại claim.

Phương án ghép **RET5 + observation v2 + D03+R2 + novel4** cũng được chạy thật trên cùng draft cũ. Nếu chỉ cho proof đủ điều kiện trở thành fact, **S2/S3 không giữ được claim nào**, CFR **0/14**, UCR/CSA **NA (0/0)**. Không promote composite: kết quả cho thấy không thể gán CFR 14/14 từ verifier khác sang D03+R2 nhờ ghép linh kiện. Không suy kết quả đó sang pipeline D03+R2 có cấu hình đã khóa v2 và đường runtime khác. [Matched historical replay](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-evaluation-v1-20261207-01/rq2-historical/) · [D03 composite replay](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-evaluation-v1-20261207-01/rq2-d03-composite/).

## 8. Hồi quy lịch sử — 424 lượt inference đã seal

| Population | V3 accuracy | V3 F1 | V3 recall S/C/I | V3 FSR | Confusion S/C/I (hàng reference) |
|---|---:|---:|---:|---:|---|
| Controlled-200 | 200/200 | 1,000 | 40/40 · 40/40 · 120/120 | 0/160 | `[[40,0,0],[0,40,0],[0,0,120]]` |
| PDS draft-20 | 14/20 | 0,457 | 10/15 · 0/1 · 4/4 | 0/5 | `[[10,0,5],[0,0,1],[0,0,4]]` |
| Natural-36 | 22/36 | 0,591 chỉ S/I | 7/21 · NA · 15/15 | 0/15 | `[[7,0,14],[0,0,0],[0,0,15]]` |
| Natural-18 | 18/18 | 1,000 chỉ S | 18/18 · NA · NA | NA | `[[18,0,0],[0,0,0],[0,0,0]]` |
| PDS weak-150 | 86/150 | 0,556 | 18/50 · 18/50 · 50/50 | 0/100 | `[[18,0,32],[0,18,32],[0,0,50]]` |

V0 và V3 đồng nhất trên **424/424** cặp lịch sử. So với D03+R2 gốc trên cùng weak-150, S recall **44/50 → 18/50**, F1 **0,947 → 0,556**; giữ FSR 0/100 nhưng abstain 114/150. Natural-36 giảm FSR **5/15 → 0/15** so với D03+R2, đổi lại S recall **18/21 → 7/21**. Đây không phải non-regression: thiếu khả năng bind toàn bộ câu, nhiều paraphrase về ownership và quan hệ vẫn nằm ngoài gate; có 64 cặp S/C chuyển I trên weak-150 và 14 S chuyển I trên natural-36. Temporal counter-probe xác nhận lỗi nhận phản chứng, không phải đọc nhầm timestamp field. Controlled-200 chủ yếu exact typed grammar, không dùng nó thay thế weak/natural. V2 trên controlled-200 có 45 I→C, V3 bỏ hết nhưng kết quả đó không đảo kết luận trên challenge chính.

Đối chứng **source-gate-only** trên challenge: accuracy **156/168 = 92,86%**, Macro-F1 **92,77%**, confusion `[[56,0,0],[0,44,12],[0,0,56]]`, FSR **0/112**. So với gate-only, ML agreement gây **0 wrong→correct, 35 correct→wrong, 0 wrong→different-wrong**, net **−35**; riêng 19 S và 16 C bị lọc về I. Đối chứng không được dùng để thay model sau khóa. [Gate-only artifact](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-gate-audit-v1-20261207-01/gate-only-ablation.json) · [aggregate v2](../experiments/course-semantic-verification-results-v2-20261207.json). Challenge V3 precision S/C/I lần lượt **37/37, 28/28, 56/103**. Aggregate chứa weighted/macro metrics, từng confusion và toàn bộ numerator/denominator; không điền 0 cho lớp không quan sát được.

## 9. Acceptance cuối và homelab

| Gate khóa trước | Thực đo | Trạng thái |
|---|---:|---|
| Locked challenge accuracy ≥90%; Macro-F1 ≥90% | 72,02%; 72,23% | **FAIL cả hai** |
| S precision ≥95%; S recall ≥90% | 37/37; 37/56 | **PASS / FAIL** |
| C recall ≥80%; I recall ≥80% | 28/56; 56/56 | **FAIL / PASS** |
| FSR <5% | 0/112 | **PASS trên challenge** |
| Weak-150 S recall ≥83%; F1 ≥89,7% | 36%; 55,62% | **FAIL cả hai** |
| Natural-36 S recall ≥75,7%; FSR <5% | 7/21; 0/15 | **FAIL / PASS** |
| Natural-18 S recall ≥95% | 18/18 | **PASS** |
| Natural-48 FSR, full three-class F1 | Không có C/I | **NOT ESTABLISHED** |
| RQ2 S3 CFR ≥90%; UCR <5%; CSA ≥95%; citation validity 100% | 28/28; 0/83; 83/83; 83/83 | **PASS các gate mô tả** |
| Technical failures = 0; scope violations = 0 | 0; 0 trên scope và receipts đã kiểm | **PASS trong scope** |
| Useful ML beyond strong source gate | −35 net | **Không xác lập đóng góp hữu ích** |
| Local selected fixture | Qwen + 2 ModernBERT forwards, auth/canonical/API/dashboard/STOP | **PASS, fixture only** |

**Quyết định:** ứng viên ModernBERT relation-aware vẫn **`MODEL_QUALITY_TARGET_NOT_MET`**. Không promote source-gate-only hay D03 composite. Giữ nguyên **D03+R2 – `PROVISIONAL_REVIEW_ONLY_MODEL_ACCEPTED`**, analyst review bắt buộc, runtime mặc định tắt, rollout và rollback theo lock v2. Không cần train tiếp trong continuation này. Điểm nghẽn model còn là coverage/paraphrase và explicit temporal refutation; không phát hiện lỗi kỹ thuật local ngăn thực thi fixture. Giới hạn đánh giá là không có test lineage độc lập và natural thiếu C/I. Heuristic gate hữu ích cho challenge nhưng không đủ để suy rộng hay xác nhận sự cố thật.

- **RQ1 execution COMPLETE;** H1 overall không được hỗ trợ so với matched V2 (`72,23% < 76,62% Macro-F1`), dù FSR giảm. **RQ2 execution COMPLETE;** H2 phù hợp mô tả nhưng không có thống kê non-inferiority.
- Local review-only D03+R2 **`READY_FOR_AUTHORIZED_HOMELAB_INTEGRATION`** trong phạm vi runbook hiện có. Experimental worker chỉ PASS opt-in offline; không đi qua ordinary pilot startup. **LIVE_HOMELAB_ACCEPTED NOT RUN**. [Quickstart cập nhật](homelab-semantic-review-quickstart-2026-12-07.md) nêu đúng CA/endpoint, role/token read-only, exact triaged scope và các bước STOP/rollback. RQ3 **DEFERRED / NOT RUN**.

## 10. Recovery, kiểm integrity và W1–W8

- Resume không tạo lại dataset, không gọi lại Qwen/NLI, không retrain/retune. Khi tiếp tục, locked evaluation đã seal đủ tất cả populations; hai terminal inference/smoke không còn chạy. Kiểm lại sáu pin checkpoint và mọi member của manifest, source hash runner có semantic-hard và order probe, 33 baseline source pins và 9 historical roots, selected runtime receipt, old deployment lock. Evaluation trước nghiệm thu không bị chỉnh sửa.
- V1 aggregate/figures đã hoàn tất trước khi tiếp tục. Correction v2 chỉ bổ sung strong-gate ablation, exact fork/source QA và bảng acceptance, không đổi predictions hay metrics gốc. Đã kiểm lại **10 + 4 + 4** exact S2 forks, **115** citation membership trong S3 của các replay; từng repair giữ lại audit nguyên câu/field với record gốc mà không lấy verifier verdict làm reference. Cùng ngữ nghĩa record và field inventory vẫn giới hạn độc lập của repair assessment.
- Native receipts: **64/64 focused** (lặp sau correction: 33,655 s) và **979/979 full** (199,442 s), exit 0; operational fixture exit 0. [Logs](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-verification-v1-20261207-01/). [Evaluation manifest](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-evaluation-v1-20261207-01/manifest.json) · [Final decision receipt](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-acceptance-v2-20261207-01/manifest.json).
- Figures: [RQ1, replay và CFR](figures/course-semantic-results-20261207.png) · [Representation, safeguards và fixture](figures/course-semantic-diagnostics-20261207.png). “ML-induced changes from V0” trong figure chỉ là đối chứng legacy; không phải so với gate-only.

| Giai đoạn | Course-project status |
|---|---|
| W1 Scope/protocol | D-052 giữ nguyên; không kiểm định confirmatory |
| W2 Corpus | 50 bundles / 165.306 evidence members giữ nguyên; không tiếp nhận thêm dữ liệu |
| W3 Retrieval | RET5 vẫn giữ phạm vi và bound đã pin |
| W4 Verifier | NLI audit và RQ1 thật hoàn thành; model quality không đạt |
| W5 Summarization | Qwen thật, exact matched S2–S3, CFR +57,14 điểm % |
| W6 Robustness | Citation-order probe và local resource checks; RQ3 deferred |
| W7 Experiments | Đủ conditional/challenge, historical replay, gate-only; không có independent test |
| W8 Handoff | Offline API/dashboard fixture PASS; D03+R2 review-only mặc định tắt; live NOT RUN |

**Chốt SHA-256:** policy `e17e42bd13de07d5c4ce9a4ceb73fee8f2b2af8c48d4d4632c076fec0d464d69`; dataset `78f98157a5b45955e871b1b2d345b5a9bfe138b1aad92a9a6310f564d2c6392b`; generation `d6de7b2e3d7f95fa316d05f0f1e6033b34b403da804990acb51df2045f9a7431`; natural references `89c6a5727ce19b084b0f27bc9d31102203badb7f3dc37d4b656654e057a7adec`; evaluation `0820a34f5b818f680deb716c7416116920c4742d8a0ee44abda8c6d85c76843c`; aggregate v2 `18b2012aca4c282b438e96ca2f47c255b217826c2b83cef5aab8ba781b306795`. [Correction runner](../scripts/course_semantic_closeout_v2.py) chỉ đọc kết quả seal và ghi thư mục private/output version mới.
