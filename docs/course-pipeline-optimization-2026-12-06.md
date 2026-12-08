# EGIS-SOC — Tối ưu pipeline và đánh giá lại RQ1/RQ2

**Kết luận:** retrieval đạt **28/28** fact có evidence, từ **3/28** trên đúng corpus đã dùng trước đây. Trên bốn bundle khóa trước trong lineage SOCBED đã phơi nhiễm, S3 khôi phục **8 fact** so với đúng bản S2 đã khóa, nâng CFR từ **6/14 lên 14/14**, không thêm claim thiếu support. V3 giữ **18/18** claim Supported, nhưng V0 cũng giữ đúng **18/18**. Chưa chứng minh ML làm thay đổi phán quyết có ích, chưa đo được FSR tự nhiên trên cohort khóa. **Không promote**: giữ D03+R2 review-only, mặc định tắt; ứng viên mới chạy được qua API/dashboard offline, không phải nghiệm thu live.

[Xem biểu đồ](figures/course-optimization-v1-20261206.png) · [Kết quả máy đọc và câu trả lời acceptance](../experiments/course-optimization-results-v1-20261206.json) · [Runbook D03+R2 đã khóa](homelab-pilot-v1-deployment.md).

## 1. Phạm vi, khóa và tính độc lập

- D-052: giữ nguyên 50 bundle / 1.335 training pair; không fit lại, không sửa nhãn, split, ngưỡng chính thức hay artifact lịch sử. Không mở Environment B, protected test, hoặc RQ3. Không cần export BOTSv3 cho sprint này; không kết nối guest/SIEM.
- Git: branch `agents/egis-soc-phase-4-v5-validation-and-ood`, HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`; worktree có 644 thay đổi tồn tại trước sprint. Các changes mới có version riêng và không sửa các runner / API / dashboard cũ.
- Bốn SOCBED run 03 dùng chọn retrieval (hai case host1 gọi Qwen development). Bốn run 08, mỗi host/config một case, khóa trước thử nghiệm; cả hai nhóm đã có exposure qua diagnostic-200 và dùng chung template. Population: `LOCKED_POST_REMEDIATION_WITHIN_EXPOSED_LINEAGE`. Không có test độc lập. PDS không có mới CFR tương thích, không gán zero.
- [Baseline lock](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-baseline-v1-20261206-01/baseline-lock.json) khóa roster, mục tiêu, byte gốc của code, cấu hình, prompt, cap repair và receipt cũ. [Final plan](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-final-design-v1-20261206-01/final-plan.json) khóa RET5, prompt v2, shared NLI/threshold và novel4 trước Qwen run 08. [Reference seal](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-locked-references-v1-20261206-01/references.json) chứa 30 nhận định của agent đối chiếu claim với **cited source records trước inference verifier**, không phải human review/gold. Fact RQ2 lấy từ inventory source-first trước đó, không được cấp cho retriever, generator, verifier hay ranker.

## 2. Retrieval — điểm nghẽn được xử lý trên cohort đo

| Profile | Chiến lược | Fact có đủ evidence | Recall evidence | Record | Duplicate | Tổng byte context chiếu |
|---|---|---:|---:|---:|---:|---:|
| RET0 | BM25 top-3, baseline chính xác | 3/28 | 3/28 | 24 | 5 | 9.984 |
| RET1 | Source time top-3 | 15/28 | 15/28 | 24 | 9 | 10.006 |
| RET2 | BM25 top-5 | 3/28 | 3/28 | 40 | 16 | 16.652 |
| RET3 | BM25 top-10 | 9/28 | 9/28 | 80 | 38 | 32.246 |
| RET4 | BM25 top-20 | 14/28 | 14/28 | 136 | 69 | 54.001 |
| **RET5** | Anchor sớm nhất mỗi event family | **28/28** | **28/28** | 92 | 0 | 37.548 |
| RET6 | Lexical trước, thêm anchor, deduplicate | 17/28 | 17/28 | 112 | 0 | 44.056 |
| RET7 | Anchor trước, thêm lexical, cap 10 | 28/28 | 28/28 | 72 | 0 | 27.216 |
| RET8 | Anchor + lexical, cap theo byte/record | 28/28 | 28/28 | 112 | 0 | 44.056 |

Runner cũ dùng query cố định tổng quát, ghi đúng ba hit; runtime fixture cũng có config top-3, nhưng dùng adapter admission khác. Các field lặp khiến BM25 ưu tiên nhiều record cùng chữ / cùng signature: tăng từ 3 lên 20 vẫn bỏ 14 fact. Tất cả 28 source record tham chiếu có mặt trong membership và projection đã cấp quyền; không có bằng chứng bị xóa do privacy hay mất sau packing ở nhóm này. Đây không phải kết luận cho field nằm ngoài projection hoặc source chưa admitted.

RET5 và RET8 cùng đạt 14/14 trên selection development và phủ 46 event families cộng gộp; RET5 nhỏ hơn. RET7 cũng đủ fact nhưng có 26 families development. Đây là tie-break định trước về độ đa dạng, không khẳng định RET5 là phương án rẻ nhất. Ceiling đo được **28/28** ở cohort cũ và **14/14** ở cohort khóa. Rubric fact source-first ưu tiên các quan sát sớm ở từng family nên số này không ngoại suy sang fact hiếm, đa nguồn hoặc sự kiện muộn. Cấu hình không đọc fact ID để lấy anchor. Whole-record packing giữ UUID/hash nguồn, tối đa 20 record/10.000 byte, không cắt thuộc tính giữa chừng; field bên ngoài projection có chủ đích bị loại. Latency retrieval-only của RET5 xấp xỉ 1,3 ms/case trên cohort cũ, gồm chi phí dựng thứ tự dùng chung. Model token không được ước lượng từ byte; token thực đo ở §6. Có helper mở rộng tối đa hai record cùng host/family trong admission; không dùng mở rộng ở arm chính hay tăng cap connector.

## 3. Generation và đóng góp thành phần

Hai case cùng scope run 03, không phải so theo claim ID giữa các lần sinh:

| Giai đoạn | Evidence | UCR draft | CFR draft | Giải thích |
|---|---:|---:|---:|---|
| P0 / historical BM25 top-3 + prompt cũ | 1/7 | 3/6 | 0/7 | Revision cũ nhầm khởi tạo kết nối với chạy executable |
| P1 / RET5 + prompt cũ | 7/7 | 2/9 | 1/7 | Thay retrieval; response Windows khớp byte được phục hồi, không gửi lại sau lỗi ghi receipt |
| V1 observation + prompt ràng buộc (loại) | 7/7 | 10/11 | 1/7 | Lẫn alias với mã sự kiện và ghép vai trò field vào giá trị |
| P2 / RET5 + observation và prompt v2 | 7/7 | 0/9 | 3/7 | Tách numeric event code, alias, giá trị và attribute owner |
| P3 / P2 + V3 mới | 7/7 | 0/9 | 3/7 | Rule proof giữ 9/9, không ghi công ML |
| P4 / P3 + novel4 | 7/7 | 0/16 (final) | 7/7 (final) | Cùng S2 hash; bổ sung bốn reference fact |

G0 vs P1 tách tác động retrieval trên cohort này; serializer và prompt v2 được thay cùng nhau, **không** có ước lượng riêng cho từng phần. Bản v2 vẫn thiếu ưu tiên nội dung: hai draft Suricata chú trọng `SignatureRevision` hơn `Priority`. Nhìn văn bản có kiểm soát dễ trace hơn nhưng ít phong phú hơn một bản tường thuật tự do. Không thay Qwen bằng template renderer: cả 8 S0*/S1 call khóa là transport thực, raw response được archive, tất cả parse. Repair nguồn trực tiếp được báo riêng, không tính là generation Qwen.

## 4. RQ1 — matched inference: cải thiện so với NLI, nhưng ML chưa đóng góp

V2 và V3 dùng chung đúng một forward trên ordered evidence/cùng projection, cùng checkpoint và tokenizer distilRoBERTa `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd`. Cả hai dùng gate probability 0,60 và margin 0,15; V2-argmax là đối chứng phụ không gate. Các output ML là uncalibrated; V3 chỉ chấp nhận refutation có evidence trực tiếp. Semantic support có điều kiện frame/host/time/event type, luôn review-only và không xác nhận incident.

| Arm | Accuracy | F1 lớp quan sát S | Precision S | Recall S | FSR | False contradiction |
|---|---:|---:|---:|---:|---:|---:|
| V0 typed rules | 18/18 | 1,000 | 18/18 | 18/18 | NA (0 C/I) | 0/18 |
| V1 TF-IDF/LR | 18/18 | 1,000 | 18/18 | 18/18 | NA | 0/18 |
| V2 shared gate | 0/18 | 0,000 | NA | 0/18 | NA | 13/18 |
| V2-argmax | 0/18 | 0,000 | NA | 0/18 | NA | 18/18 |
| **V3** | **18/18** | **1,000** | **18/18** | **18/18** | **NA** | **0/18** |
| D03+R2 | 12/18 | 0,800 | 12/12 | 12/18 | NA | 0/18 |
| Structured+R2 | 12/18 | 0,800 | 12/12 | 12/18 | NA | 0/18 |
| Expanded CLS/LR | 16/18 | 0,941 | 16/16 | 16/18 | NA | 0/18 |

Actual NLI median 134 ms/pair (forward + gate + proof); 18 V2/V3 forwards chia sẻ. V2 nhầm nặng với representation/câu mới, không phải bằng chứng mọi NLI-only đều kém. Confusion chính, một hàng S: V2 = `[0 S, 13 C, 5 I]`, V3 = `[18 S, 0 C, 0 I]`. Không có reference C/I nên I→C, contrast C recall và macro-F1 ba lớp không được xác lập. V0 và V3 verdict trùng 18/18, 18 deterministic overrides so với V2, 0 correct/incorrect change do ML. Chênh lệch observed so với V2 không đủ xác lập H1: không có đóng góp ML vượt rules, draft bị bias về cú pháp record, và thiếu lớp phụ/independence. Không suy từ 7/21 historical sang 18/18 locked như một hiệu ứng matched verifier; xem replay same claims ở §7.

## 5. RQ2 — sửa omission giúp ích trong phạm vi mô tả

Cùng một draft và source scope, archive nguyên byte S2 mỗi incident; mọi S3 giữ prefix S2, chỉ thêm source-projected claim qua verifier thực. 26 repair rechecks khác nhau cho toàn bộ ranking/cap arms, dùng lại exact result cho các ứng viên trùng nhau. Không có query tới source ngoài incident.

| Arm | CFR | Omission rate | UCR | CSA | Citations hợp lệ | Unsupported tuyệt đối |
|---|---:|---:|---:|---:|---:|---:|
| S0* – source time, prompt cũ | 4/14 | 10/14 | 3/12 | 9/12 | 12/12 | 3 |
| S1 – RET5 + Qwen v2 | 6/14 | 8/14 | 0/18 | 18/18 | 18/18 | 0 |
| S2 | 6/14 | 8/14 | 0/18 | 18/18 | 18/18 | 0 |
| S3 category-first / role-aware cap 2 (mỗi arm) | 6/14 | 8/14 | 0/26 | 26/26 | 26/26 | 0 |
| S3 novelty cap 2 | 10/14 | 4/14 | 0/26 | 26/26 | 26/26 | 0 |
| **S3 novelty cap 4 (đã chọn trước)** | **14/14** | **0/14** | **0/32** | **32/32** | **32/32** | **0** |
| S3 novelty cap 6 | 14/14 | 0/14 | 0/36 | 36/36 | 36/36 | 0 |

Funnel: **14 available → 14 retrieved → 14 extractable → 6 generated → 6 retained → 8 targeted/selected → 8 reverified/recovered → 14 covered**. S3 cap 4 giữ 14/14 repair proposal (8 fact trong reference, 6 quan sát ngoài rubric nhưng có support). Cap 6 thêm bốn claim ngoài rubric, không tăng CFR. Một ví dụ điển hình: candidate không thêm revision trùng lần hai mà sửa thiếu `Priority` ở một Suricata alert có same-host, exact time, exact signature và giá trị hiện diện; dữ liệu nhạy cảm và trace đầy đủ giữ ở [archive RQ2](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-locked-scoring-v1-20261206-01/rq2-repair-traces.json). Không có incident để quan sát false support của S1 hay repair rejected trong arm đã chọn; không tạo ví dụ giả làm kết quả.

Δ CFR = **+57,1 điểm %**; Δ UCR = **0 điểm %**, Δ CSA = **0 điểm %**; unsupported mới **0**, đổi tuyệt đối **0**. Kết quả phù hợp H2 mô tả trên rubric khóa, không chứng minh statistical non-inferiority với δ=0,03 hay khái quát ra SOC mới. So sánh S0* với S1 đổi cả context và prompt; không gán nhân quả riêng cho S0*/S1.

## 6. Model acceptance và homelab

| Target định trước | Kết quả khóa | Kết luận |
|---|---|---|
| Retrieval ≥95%, zero scope loss | 14/14; 0 vi phạm quan sát | Đạt cho scope này |
| Draft UCR ưu tiên <10%, parse 100% | 0/18; S1 4/4 và S0* 4/4 | Đạt mô tả |
| Accuracy ≥90%, S precision ≥95%, recall ≥90% | 18/18 cho cả ba | Đạt mô tả, một lớp |
| Macro-F1 ≥90%, FSR <5% | Không có C/I tự nhiên | **NOT ESTABLISHED** |
| CFR ≥90%, omission <10%, UCR <5%, CSA ≥95%, citation validity 100% | 14/14, 0/14, 0/32, 32/32, 32/32 | Đạt mô tả, không phải production acceptance |
| Technical faults / leakage | Không thấy trong locked requests và fixture đã khóa | Chỉ scope đã chạy |

**Ứng viên tối ưu:** RET5 → Qwen `qwen3.5:4b-q4_K_M` observation v2 / context 16.384 / output 1.536 → shared distilRoBERTa + typed/evidence-gated V3 → source-only novelty cap 4 → actual reverify → analyst review. **`MODEL_QUALITY_TARGET_NOT_MET`** vì không có bằng chứng phù hợp cho cả ba lớp/FSR và không có hiệu ứng ML. Không retrain: nghẽn lớn xác định là retrieval/prompt/ranking, còn khoảng trống là class support/validation chứ không phải số lượng parameter. D03+R2 vẫn **`PROVISIONAL_REVIEW_ONLY_MODEL_ACCEPTED`**, lock v2 và default disabled không đổi.

[Synthetic admission → actual Qwen/NLI → API/dashboard smoke](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-operational-v1-20261206-01/receipt.json) PASS: listener loopback/digest, exact authorized member, foreign tenant 403, unauthenticated 401, foreign evidence 404, no raw XML, STOP 503, dashboard AppTest. Có 2 dòng review, 1 actual repair recheck. Fixture auth record có text không đáng tin, projection không chuyển thuộc tính đó cho generator. Windows fixture chỉ là smoke, không phải live Splunk. Suricata dùng bốn nhóm research run đã khóa, không phải network transport fixture. Watchdog, cancellation, TLS/redirect, bounded import tiếp tục theo guard và regression hiện hành.

- S1 p50/p95 **46,05/66,10 s**, 6.923 input / 1.928 output token, 46 selected record; S0* **40,86/48,28 s**, 2.846 / 1.928 token, 12 record. 4 requests/arm, percentile mô tả. Qwen historical p50/p95 32,73/53,31 s là **cohort khác**.
- Peak sampled combined RSS **5,12 GiB** locked generation, **1,54 GiB** scoring, **5,82 GiB** fixture. Fixture **30,48 s** wall, model load 9,45 s, retrieval <1 ms, generation 11,50 s, verification 74 ms, repair/recheck 65 ms. Baseline 66,56 s/6,13 GiB không phải cùng input/stack, không gọi là speedup matched. Không đo cold/warm nhiều lần hay peak deployment đủ OS/API/UI.
- Local fixture đạt readiness; **LIVE_HOMELAB_ACCEPTED NOT RUN**. Owner chỉ cần xác nhận endpoint/CA, role/token read-only, exact incident/tenant/host/time scope và quyền chạy trên target nếu muốn chạy pilot D03+R2. Tuân thủ 15 giây / 50 event / 1 MB / 15 phút, không đổi config mặc định. [Runbook gốc](homelab-pilot-v1-deployment.md) chứa lệnh readiness, startup API/UI, STOP và rollback; được giữ byte-exact vì v2 đang pin file này. Candidate mới chỉ có entry point opt-in offline đã kiểm tra, không có live activation.

## 7. Reproducibility, hồi quy và W1–W8

- Source: [retrieval/generator](../src/egis_soc/course_optimization_v1.py), [verifier/ranker](../src/egis_soc/course_optimization_verifier_v1.py), [operational runner opt-in](../src/egis_soc/homelab_course_optimization_v1.py). Runners: [generation](../scripts/course_opt_generate_v1.py), [scoring](../scripts/course_opt_score_v1.py), [diagnostics](../scripts/course_opt_diagnostics_v1.py), [fixture](../scripts/course_opt_logon_fixture_v1.py), [aggregate/figure](../scripts/course_opt_summary_v1.py).
- Private manifests: [retrieval](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-retrieval-v1-20261206-03/manifest.json), [actual generation requests/responses/inputs](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-locked-generation-v1-20261206-01/manifest.json), [RQ1/RQ2 outputs](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-locked-scoring-v1-20261206-01/manifest.json), [matched S2 fork hashes](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-locked-scoring-v1-20261206-01/rq2-common-s2-archives.json), [per-fact funnel](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-locked-scoring-v1-20261206-01/rq2-coverage-funnel.json).
- W1 scope/gates giữ; W2 không đổi custody/corpus; W3 RET5 và trace; W4 matched V2/V3 actual; W5 Qwen thực và exact S2 forks; W6 resource fixture, RQ3 deferred; W7 budget/role/ML ablation mô tả, không suy diễn thống kê; W8 API/AppTest/STOP offline, pilot target NOT RUN.

Tái lập scorer trên artifact đã khóa, **không gọi lại Qwen**, dùng output mới và private:

```powershell
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$egisDev = 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_CACHE = "$env:LOCALAPPDATA/EGIS-SOC/model-cache/hub"
$gen = "$egisDev/course-opt-locked-generation-v1-20261206-01"
$refs = "$egisDev/course-opt-locked-references-v1-20261206-01/references.json"
& $egisPy -B scripts/course_opt_score_v1.py score --generation $gen `
  --generation-pin c9f36c8b60fce0562d4a0b2c4a1911ee53149006854d793edabd0c5891333f7b `
  --references $refs --references-pin 0438f4ba0f32f3b8208850884fc52aef49126e2430f1076c61a3d09f70848647 `
  --output "$egisDev/REPLACE-create-only-output"
& $egisPy -B scripts/course_opt_logon_fixture_v1.py --output "$egisDev/REPLACE-new-fixture"
& $egisPy -B -m unittest discover -s tests -p 'test*.py'
& $egisPy -B scripts/context_status.py --check
git diff --check
```

## 8. Replay và xác minh cuối

| Population đã phơi nhiễm | Baseline lịch sử → V3 mới: Supported recall | FSR trước → sau | Macro-F1 trước → sau |
|---|---:|---:|---:|
| SOCBED controlled-200 (V3 cũ) | 0/40 → 40/40 | 0/160 → 0/160 | 0,250 → 1,000 |
| PDS draft-20 (V3 cũ) | 0/15 → 10/15 | 0/5 → 0/5 | 0,111 → 0,457 |
| Natural-36 (Course V3 cũ) | 7/21 → 7/21 | 0/15 → 0/15 | 0,591 → 0,591 **chỉ S/I** |
| PDS weak-150 (D03+R2) | 44/50 → 18/50 | 0/100 → 0/100 | 0,947 → 0,556 |

Actual replay **406** ordered pairs, không dùng để tuning sau khi khóa. V0=V3 trên cả bốn nhóm. Trên weak-150, V2 có 2/100 false support và 21 I→C; V3 bỏ cả hai nhưng bỏ sót nhiều claim S và C. Diagnostic-200 có grammar kiểm soát, không thể dùng 1,000 thay natural full-class quality. Negative replay weak-150 là lý do độc lập để giữ D03+R2 thay vì thay default. [Replay metrics/confusions](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-diagnostics-v1-20261206-01/regression-diagnostics.json).

- Bounded targeted expansion là nhánh retrieval-only: thêm hai record trên bốn case development, vẫn **14/14 → 14/14** coverage. Không promote; không reverify hoặc tuyên bố CFR gain từ nhánh này. [Expansion receipt](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-targeted-expansion-v1-20261206-01/retrieval-only-expansion.json).
- Validation: **55/55 focused** (20,357 s), **970/970 full regression** (146,258 s), **406/406 actual replay**, **actual operational fixture PASS**, mọi exit 0; [verification logs](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-verification-v1-20261206-01/). Peak RAM trong từng receipt là sampled, không dùng làm giới hạn live.
- Kết quả pin: 33 source/runtime paths và 9 archived manifest roots verify lại nguyên byte; [disposition và version dependencies](../../../egis-w2-backup/pds01/development-experiments-v1/course-opt-acceptance-v1-20261206-01/pipeline-disposition.json). Không có revision mới của production/deployment lock vì ứng viên không được chấp nhận. [Khóa v2](../experiments/course-natural-homelab-lock-v2.json) là rollback reference.
- Không chạy: independent fresh/OOD, live Splunk hoặc target Linux/VM, empirical calibration, cold/warm lặp nhiều lần, final Qwen rewrite của repair, Qwen trên PDS trong sprint này. PDS được kiểm tra bằng replay thật trên 170 claim có sẵn (weak-150 + draft-20), không phải cohort mới. Không suy số PDS này là số case độc lập.
