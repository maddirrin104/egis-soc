# EGIS-SOC — Dataset Expansion, Model Reliability & Research Completion Sprint v1

## A. Tóm tắt

Đã chuyển sang **dataset-centric development** trên worktree Phase 4. Không dùng
live Splunk/homelab, SOAR, UI, deployment hoặc dữ liệu test/OOD niêm phong.
Bản nghiệm thu khoa học vẫn **PARTIAL**: validation độc lập chưa đủ điều kiện;
không đổi provisional V6 Structured hoặc frozen V5. Kết quả model bên dưới là
development diagnostics, không phải bằng chứng generalization.

## B. Dataset trước/sau

Số snapshot (không cộng các phiên bản/copy hoặc mẫu có thể overlap):

| Đơn vị | Trước | Sau sprint |
|---|---:|---:|
| Raw families có custody (Splunk Attack Data, EVTX, OTRF, BOTSv3, SOCBED) | 5 | 5 |
| Raw files hạch toán trong inventory cũ, không tính bản sao/fixtures | 63 | 63 |
| PDS parsed occurrences trên 12 artifacts (historical, không phải toàn bộ raw) | 231.408 | 231.408 |
| V2 raw frames / normalized / admitted unique members | 25.553 / 25.537 / 25.266 | Không đổi |
| SOCBED raw / normalized (không admit) | 422.649 / 322.741 | Không đổi |
| BOTSv3 native event count | UNKNOWN | UNKNOWN |
| PDS accepted evidence member count | 162.320 | 162.320 |
| Original independent runs chứng minh mới | 0 | 0 |
| Independent qualified components chứng minh mới | 0 | 0 |
| Incident candidates mới có membership kiểm chứng / admitted mới | 0 / 0 | 0 / 0 |
| Scoped accepted/train-designated development bundles (PDS) | 10 | 10; **1 lineage phụ thuộc** |
| Independent development validation incident bundles | 0 | 0 |
| PDS owner-reviewed development facts / pairs | 20 / 50 | 20 / 50 (*NOT_GOLD*); pairs 46 S / 1 C / 3 I |
| D v02 train-only rule-derived pairs | 1.108 | 1.108; 399 S / 354 C / 355 I |
| Human judgments, AI incident labels, và gold mới | 0 | 0 |
| Formal test / OOD | Niêm phong / NOT RUN | Niêm phong / NOT RUN |

Sprint lấy **733.050 byte publisher metadata**, 13 HTTP responses (gồm một
HEAD), **0 telemetry bytes**. IoT-23 và Splunk NVM là 2 exact source objects
được stage để xét, không phải 2 incident bundles. Các collections/environments
mới admit = 0; scenario/source scopes không phải independent units. Không biết
tổng số original runs trong các artifact không đủ provenance, và không cộng
422.649 SOCBED với các nguồn chỉ có số đếm một phần hoặc UNKNOWN.

Dataset D v02 được reuse bằng exact SHA-256 manifest
`6878bbbc537f7da02b0fe4d1004497d6b10cc7e2bedce3789206c2432aa0b069`;
33 source scopes, 5 claim families, 20 finite frames, maximum 2.041 tokens.
Đối chiếu train authority, mode, nhãn, provenance và SHA-256; QA cũ có 0 lỗi
contract, exact duplicate inputs, conflicting same-input labels và single-label
frames. Không gộp 540 historical pairs hoặc trích 50 owner-reviewed development
pairs thành dữ liệu train khác với exact D02 authority. New dataset manifest
trỏ về các bundles/pairs đã verify, **không** tạo một bản sao hoặc tuyên bố có
payload mới. Không đổi Dataset D v02 hoặc mint REAL incident/evidence IDs.

### Split và lineage

Predeclare seed 31 và nested training budgets trước fit; prefix 120 dùng đúng
historical IDs. Không chọn validation từ các claim pairs của cùng lineage.
Audit train vs exposed diagnostic: 0 exact pair-ID, evidence-ID, normalized
claim, hoặc normalized claim+evidence overlap; **9/150** có hàng xóm train với
cosine 3–4-gram ≥0,90 (max 0,920), đây chỉ là proxy gần-trùng. Cạnh shared PDS
nối `DEVELOPMENT_UNRESOLVED_ALL` và `PDS01_ALL`; không suy từ exact-ID-zero
thành independent validation. QA authority/exclusion cũ được verify; không mở
protected payload để tự audit contamination bằng cross-comparison. Validation
split mới **NOT CREATED**, chưa thể freeze một cohort hợp lệ.

## C. Blockers và acquisition

| Phần | Trạng thái | Evidence và dependency |
|---|---|---|
| Metadata/provenance triage | **RESOLVED** trong phạm vi metadata | Có checksummed private receipt cho Splunk LFS pointer, OTRF, AIT, IoT-23 và SOCBED aggregate. Không payload download chưa được cấp riêng. |
| BOTSv3 | **BLOCKED** | Đối chiếu exact native-status pin với inventory; thiếu authenticated guest route hoặc scoped native export. Còn cần original run/sensor/clock, tenant, explicit triage membership và privacy. Không hỏi lại acquisition/privacy đã cấp. |
| SOCBED | **BLOCKED** | Pinned publisher aggregate xác nhận có Dataset/Data source/Iteration, không có receipt mapping actual export/sensor/UTC/triage. Giữ 948 conflicts và flags theo receipt cũ, không quét lại 422.649 occurrences. |
| IoT-23 | **BLOCKED** tại acquisition/role | Exact Zeek object 2.926.718 bytes; publisher archive CC BY 4.0. Chờ exact-object rights/custody quyết định, capture→Zeek export provenance và triage/lineage/privacy. Không đoán tệp rời trùng archive, không lấy PCAP hoặc binaries. |
| Splunk NVM / D-026 | **DEFERRED** | Pinned LFS object 255.780 bytes; custom-generated flow dataset không có source-triaged run proof. D-026 A17/A18 còn owner custody continuity/disposition. |
| OTRF | **DEFERRED** | Pin rev và repo-level MIT không gỡ artifact-specific rights/custody hoặc protected-lineage checks. |
| AIT-LDS v2.0 | **BLOCKED** | Nguy cơ shared testbed lineage với v2.1 reserve, license CC BY-NC-SA 4.0. Cần custodian metadata separation; không mở payload. |
| Independent development validation | **BLOCKED / P0** | 0 eligible; cần triaged exact membership, source/run/sensor clocks và owner privacy/rights, whole-component lineage audit và genuine source-first labels. |

Chi tiết evidence, đề xuất và quyết định duy nhất cần owner xem: [batch nguồn](dataset-sprint-owner-batch-2026-12-06.md).

## D. Training thực tế

**PASS (exit 0).** TF-IDF + Logistic Regression fit lại đủ 1.108 pairs
(0,98 s theo log, gồm fit + ghi checkpoint), word 1–2 grams, learned
preprocessing chỉ trên train. ModernBERT CLS giữ nguyên frozen checkpoint
`tasksource/ModernBERT-base-nli` rev `de4ab7e77845098b7fab7f6ab9d370ddff27b19c`,
eager FP32, no-truncation 2.048 cap. Mỗi ngân sách có classification head,
không phải encoder fine-tuning. Model cache đầy đủ; CPU 8 threads, CUDA không
khả dụng, RAM vật lý 33.459.724.288 bytes. Khóa seed/config/dependencies/pair IDs
trước extraction (Python 3.14.7, torch 2.15.0, transformers 5.22.1,
scikit-learn 1.9.1, numpy 2.5.4, joblib 1.6.0).

| Prefix train | S/C/I | Source scopes | Wave mới (embedding + fit) | LR fit | Train log loss |
|---:|---:|---:|---:|---:|---:|
| 120 | 40/40/40 | 25 | 152,31 s | 0,057 s | 0,00986 |
| 300 | 100/100/100 | 30 | 243,30 s | 0,110 s | 0,00894 |
| 600 | 200/200/200 | 32 | 410,84 s | 0,277 s | 0,00958 |
| 1.108 | 399/354/355 | 33 | 659,53 s | 0,369 s | 0,01290 |

277 checked, content-addressed batches, toàn bộ loop train 1.466,99 s (không
gồm initial model load/tokenization); peak worker working set **6.004.547.584
bytes**. Wave time là chi phí bổ sung để đi tới budget, không phải cumulative.
Có thể resume folder incomplete bằng đúng script và `--resume` nếu worker cũ
đã thoát; không resume folder đã seal. Train loss gần 0 chỉ cho thấy head
khớp weak templates. Không validation loss, early stopping, threshold
calibration hoặc chọn best checkpoint.

Full/PEFT **không chạy mới**: 1.108 pairs vẫn cùng conservative lineage,
rule-derived và không có validation hoặc thêm đối chứng chất lượng. Đã tái sử
dụng actual historical **D-budget540** (68 AdamW updates, 540 train pairs,
loss 0,4791, 2.565,67 s, peak 4.025.749.504 bytes); prediction seal xác nhận
cùng case population để đưa vào so sánh. Không suy generalization từ
historical SFT, không sửa checkpoint hoặc frozen pretrained baseline.

## E. So sánh matched và false support

**Cùng 150 pairs**, 50 S / 50 C / 50 I, 10 source/scenario scopes PDS,
**một lineage phụ thuộc và 0 validation components**. 120 pointer-free và 30
source-binding probes. Evidence membership/claim giữ nguyên; pretrained
Structured NLI và V6 Structured dùng chung forward đã lưu. CLS/LR và historical
SFT dùng compact, nên khác serialization giữa họ arm không thể quy hết cho
training. Predictions mới seal trước khi đọc references, reuse prior arms theo
exact population/manifest/prediction pins. TF-IDF fit lại cho **150/150** dự đoán
giống baseline đã lưu. 0 failed predictions; **100% analyst review** cho mọi arm.

| Arm | Macro-F1 | S precision / recall | FSR / 100 (C→S + I→S) | Abstain / 150 | p95 ms/pair |
|---|---:|---:|---:|---:|---:|
| V6 rules only (archived) | 0,5562 | 1,000 / 0,360 | 0 (0+0) | 101 | 0,4 |
| Pretrained Structured NLI (archived) | 0,4679 | 0,515 / 0,700 | 33 (14+19) | 0 | 1.978,9 |
| V6 Structured (archived) | 0,6620 | 0,577 / 0,900 | 33 (14+19) | 20 | 1.980,6 |
| TF-IDF + LR, 1.108 | 0,2645 | 0,314 / 0,540 | 59 (27+32) | 0 | 2,8 (archived) |
| Historical ModernBERT SFT, 540 | 0,7133 | 0,735 / 0,720 | 13 (11+2) | 0 | 1.747,3 |
| CLS+LR, 120 (refit matches archived) | 0,5989 | 0,639 / 0,780 | 22 (13+9) | 0 | 2.224,6 |
| CLS+LR + V6, 120 | 0,7904 | 0,690 / 0,980 | 22 (13+9) | 20 | 2.225,6 |
| CLS+LR, 300 | 0,5593 | 0,607 / 0,740 | 24 (12+12) | 0 | 2.224,4 |
| CLS+LR + V6, 300 | 0,7430 | 0,662 / 0,940 | 24 (12+12) | 20 | 2.225,5 |
| CLS+LR, 600 | 0,6108 | 0,679 / 0,760 | 18 (9+9) | 0 | 2.224,4 |
| CLS+LR + V6, 600 | 0,8047 | 0,727 / 0,960 | 18 (9+9) | 20 | 2.225,2 |
| CLS+LR, 1.108 | 0,6125 | 0,721 / 0,620 | 12 (6+6) | 0 | 2.224,3 |
| CLS+LR + V6, 1.108 | 0,7998 | 0,778 / 0,840 | 12 (6+6) | 21 | 2.225,0 |
| CLS+LR + V6, 1.108, yêu cầu typed proof cho S | 0,6548 | 1,000 / 0,340 | 0 (0+0) | 58 | 2.225,0 |

FSR là C/I reference→S / 100 C/I references, không thay denominator. Mỗi
arm có per-class P/R/F1, confusion matrix (gồm FAILED), median/p95, coverage,
abstention và review-routing trong [metrics.json](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-sprint-comparison-20261206-01/metrics.json),
chia theo source group, claim mechanism, format và multi-evidence.
Timing mới gồm single-pair CLS extraction trong khi fit chạy đồng thời + head
và fusion; không phải deployed p95 hoặc so sánh hiệu năng chuẩn hóa giữa job.
Peak output worker chạy CLS diagnostic 1.877.831.680 bytes, không phải peak
riêng cho từng arm hoặc chung toàn máy. Historical diagnostic peak
1.856.229.376 bytes; SFT training peak riêng được ghi ở §D.
[Biểu đồ learning curve](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-sprint-learning-curve-20261206-01/learning-curve.png)
và [JSON](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-sprint-learning-curve-20261206-01/learning-curve.json)
tách khỏi metrics formal. Hai đường FSR CLS và hybrid trùng nhau trên 4 budgets.

### Phân tích 22 lỗi lịch sử và kiểm chứng giảm lỗi

- **13 C→S** = 10 đảo thứ tự quan sát (hai evidence) + 3 mâu thuẫn trường
  quan sát (một evidence); **9 I→S** = thiếu endpoint thời gian (một evidence).
  Cả 22 có `UNSUPPORTED_PATTERN` và rule không applicable; semantic S đi qua
  nhánh «hypothesis chưa được chứng minh, review-only». Không có hard
  contradiction nào bị semantic ghi đè; không có truncation của compact head.
  Tái kiểm tra binding không phát hiện drift, nhưng không chứng minh mọi
  serialization giữ đủ quan hệ/role. Shortcut dựa trên wording hoặc weak-label
  noise vẫn là giả thuyết, chưa có human adjudication.
- **Scale-up có đánh đổi:** hybrid 120→1.108 giảm FSR **22/100→12/100** và tăng
  S precision **69,0%→77,8%**, nhưng S recall **98%→84%**. 9/22 lỗi cũ vẫn
  lặp, 3 lỗi mới xuất hiện. Trong phần temporal (60 probes), FSR 19/40→12/40
  và S recall 19/20→13/20; ở strata field FSR 3/40→0/40 với S recall 20/20
  không đổi. Nhóm multi-evidence: 10/20→6/20, S recall 19/20→13/20.
  Không đổi thước đo khi Macro-F1 trong một stratum thiếu lớp là null.
- **Proof-required ablation** loại S chỉ khi semantic không có typed source
  proof; giữ nguyên hard contradictions, không calibrate threshold hoặc
  hardcode theo case. FSR 12→0 nhưng recall **84%→34%**, coverage
  129/150→92/150 và temporal S recall **0/20**. Không đạt mục tiêu vừa giảm
  lỗi vừa giữ useful support; **không chọn/promote**. Không đồng nhất
  analyst review (tất cả) với abstention.
- **Không monotonic và không chọn model:** 300 thấp hơn 120, 600 có Macro-F1
  mô tả cao hơn 1.108, và 1.108 có FSR thấp hơn nhưng recall thấp hơn.
  Không dùng ranking này để chọn checkpoint. Chưa có cohort độc lập cho
  entity mismatches, natural causal claims hoặc impact; không ngoại suy từ
  probes. Giữ V6 Structured provisional và V5 frozen.

Chi tiết theo row: [false-support.json](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-sprint-comparison-20261206-01/false-support.json).
Dấu vết artifact cho các source/case cụ thể không rời kho private.

## F. Research readiness / closure

| Phạm vi | Evidence có thể dùng | Thiếu để hoàn thành |
|---|---|---|
| W1 / M1 | Methodology, schemas và source policy đã có; 10 scoped **development** bundles | Original M1 independent/reviewed cohort chưa đạt; source and rights gates không được thay đổi. |
| W2 | D02 QA/train manifest và metadata/quarantine mới; 1.108 training pairs | 0 independent incident mới; chưa thể nhắm 50–60/80 bằng cách chia log/window hoặc trộn scope. |
| W3–W4 / M2; RQ1 | Matched rules/pretrained Structured NLI/V6 Structured và compact learned arms trên 150 exposed; giữ V3-v2 cùng NLI/evidence là primary. Rule-only và proof gate là ablations mô tả, không phải independent score. | Formal V2/V3 **NOT RUN/NA**: chưa có independent human-reviewed references, locked usable test và gates. Không thay primary bằng best CLS/SFT. |
| W5; RQ2 | Đối chiếu archived 10 S2 forks và matching S3. Historical old-S3 AI-CFR 22/30→22/30; re-ranked new-S3 22/30→30/30, AI-UCR 0/30→0/50, AI-CSA 30/30→50/50, introduced unsupported 0 theo AI proxy; 20/20 repairs reverified. Hai kết quả S3 khác phiên bản, không mâu thuẫn. | Formal CFR/UCR/CSA **NOT RUN/NA**: source-first facts không phải independent human gold; không đưa evaluation gold vào inference. Không chạy fresh S2/S3. |
| W6; RQ3 | Screening SOCBED, BOTSv3, AIT và source-separated lead IoT-23; perturbations lưu riêng theo lịch sử. | Environment B chưa qualify/unseal. Absolute/drop OOD **NOT RUN/NA**, không dùng known-case/swap dữ liệu làm OOD. |
| W7 / M3 | Seals, same-population accounting, errors/ablation và pre-test methodology giữ nguyên. | Không CI claim ở cấp independent incident (0 units); giữ missing-output/denominator/threshold nguyên trạng. |
| W8 / M4 | Prototype/research draft đã có, latest handoff lưu artifacts và blockers. | Không nghiệm thu science/production; live/packaging/homelab **DEFERRED** theo yêu cầu. |

## G. Artifact và kiểm chứng

| Evidence | Nơi lưu |
|---|---|
| Source manifest/receipt/quarantine | Private `dataset-sprint-source-screen-20261206-01/` |
| Incident bundle dataset (reuse), training dataset (reuse) | Private `../reviewed-development-v1/`; `dataset-d-train-20261204-02/pairs.jsonl`, `train-manifest.json` |
| Versioned dataset manifest, annotation QA, split/lineage, SFT and RQ2 receipts | Private `dataset-sprint-science-receipts-20261206-01/` |
| Training checkpoints, content-addressed cache, fit plan/results | Private `dataset-sprint-d02-fit-20261206-01/` |
| Label-free diagnostic feature timings and traces | Private `dataset-sprint-diagnostic-embeddings-20261206-01/` |
| Sealed predictions, all confusion matrices/per-class/source metrics, false support | Private `dataset-sprint-comparison-20261206-01/` |
| Acceptance / review pending | [Batch nguồn và câu hỏi source-first](dataset-sprint-owner-batch-2026-12-06.md) |

Private base: `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/`.
Không tải weights mới, không publish models/raw. Các artifact tạo theo
create-only; historical and protected files unchanged. Reuse receipts names are
pinned trong manifest; no raw/labels in public report beyond aggregates.

```powershell
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$egisPython = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
& $egisPython -B scripts/dataset_sprint_source_screen.py --output '<new private child>'
& $egisPython -B scripts/dataset_sprint_fit.py --output '<new private child>'
& $egisPython -B scripts/dataset_sprint_diagnostic.py extract --output '<new private child>'
& $egisPython -B scripts/dataset_sprint_diagnostic.py compare --output '<new private child>' `
  --training '<verified new fit child>' --training-pin '<fit SHA-256 manifest>' `
  --embeddings '<verified extracted features child>' --embeddings-pin '<feature SHA-256 manifest>'
& $egisPython -B -m unittest test_dataset_sprint test_dataset_d test_offline_v6
git diff --check
```

| Validation | Observed result |
|---|---|
| Metadata acquisition, diagnostic extraction, history/QA receipts, actual fit, matched compare, chart | **PASS**, exit 0; raw source transfer/admission NOT RUN. |
| Focused `unittest test_dataset_sprint test_dataset_d test_offline_v6` | **34/34 PASS**, 6,232 s, exit 0. |
| Full `unittest discover -s tests -p 'test*.py'` | **899/899 PASS**, 207,943 s, exit 0, một lần. |
| Project context + Git whitespace | **PASS** (`context_status.py --check`, `git diff --check`). |
| Independent validation, formal RQ1–RQ3, live integration | **NOT RUN**; thiếu eligibility hoặc ngoài sprint. |

Artifact pins: fit `8ea6cd28cbfbe86fe1b694f817a394d7c37b1165ec8ca81908bf0c727168767c`;
comparison `38edc6b812c493b9b2762cb8ea8978c327bc087bad1607007005c57b5345f7ba`;
science receipts `2f6f0085f9c94c295f9330fe572f9d26baa4018daf93d188cd98846f318a19db`.
Logs ở private base: `dataset-sprint-*-20261206-01.log`.
Không tuyên bố test pass từ phiên trước. Không thay data, test fixtures,
frozen V5/V6, protocol, seals, thresholds hoặc denominator.

## H. Chỉ các thao tác cần project owner

1. Quyết định acquisition/quarantine cho đúng IoT-23 Zeek tệp nêu trong
   [batch](dataset-sprint-owner-batch-2026-12-06.md), hoặc cung cấp một prospective
   component đã triage và cleared. Đây không phải approval admit/training.
2. Nếu muốn gỡ hai source HOLD thay vì chuyển disposable compute sang nguồn
   tốt hơn: cung cấp authenticated offline BOTSv3 export hoặc run/sensor/UTC
   receipt SOCBED, với triage membership và privacy. Không quét lại corpus.
3. Sau khi có component hợp lệ: xác nhận source-first judgments thực tế, giữ
   second-reader/adjudication cho formal gold, freeze whole-component roles.
   Giữ nguyên provisional model và toàn bộ formal held-out tới khi qua pre-test gates.
