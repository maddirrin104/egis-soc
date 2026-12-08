# EGIS-SOC — Fast Track execution, 06/12/2026

Phiên này dùng worktree Phase 4, branch `agents/egis-soc-phase-4-v5-validation-and-ood`,
HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`; baseline có 574 dirty paths.
Không reset/clean/stash/commit, không sửa frozen V5/V6 hoặc research controls.
Không lấy count thực nghiệm từ Git history. [Inventory + eligibility](fasttrack-dataset-inventory-2026-12-06.md)
và [offline replay runbook](fasttrack-homelab-offline-2026-12-06.md) là hai deliverables cùng phiên.

## Fit thực tế và model identity

| Candidate development mới | Training thực tế | Đo thời gian |
|---|---|---:|
| TF-IDF (word 1–2 grams) + Logistic Regression | **1.108** pairs sạch contract từ D v02 (399 S / 354 C / 355 I); vectorizer và LR chỉ fit train | 0,95 s fit |
| Frozen ModernBERT CLS + supervised Logistic Regression head | **120** pairs D (40 mỗi class; cố định theo seed/hash trước khi chạy); premise/hypothesis compact, ≤2.048 tokens, không truncate | 212,14 s trích features + fit |
| CLS head + V6 typed rules | Dùng cùng fitted head và exact request/citation binding; áp dụng nguyên fusion/abstention review-only, không fit threshold hay weights của rule | Không phải lần train thứ ba |

Windows, Python 3.14.7; CPU 8 threads trong Torch, GPU CUDA không khả dụng.
Máy Ryzen AI 7 H 450 / Radeon 860M, RAM vật lý 33.459.724.288 bytes, lúc kiểm
ổ D trống khoảng 236 GB. Không tải model mới. Frozen baseline và V6 dùng
`tasksource/ModernBERT-base-nli` rev `de4ab7e77845098b7fab7f6ab9d370ddff27b19c`;
checkpoint context2.048, HF ID 0 entailment→S, 1 neutral→I, 2 contradiction→C.
V6 Structured dùng structured source-role serialization; learned arms dùng
compact premise/hypothesis. CPU worker peak working set của fit **2.355.806.208 bytes**;
không bao gồm API/UI/Ollama. scikit-learn 1.9.1, torch 2.15.0, Transformers 5.22.1,
joblib 1.6.0; config, đầu vào, versions, seed 31 và SHA-256 là trong training plan.

Đây là **supervised fit của classification head mới**, không phải full fine-tuning
encoder, inference đơn thuần hay đổi prompt. Không có validation loss, early
stopping, threshold fitting hay validation-based checkpoint selection. Historical
[D-budget540](dataset-d-final-report-2026-12-04.md) đã thật sự có 68 AdamW updates;
không chạy lại hoặc cộng run đó vào kết quả mới.

### Split / leakage disposition

D v02 (SHA-256 manifest
`6878bbbc537f7da02b0fe4d1004497d6b10cc7e2bedce3789206c2432aa0b069`)
gồm 33 scopes train-only dưới `DEVELOPMENT_UNRESOLVED_ALL`. Head subset kế thừa
role train; 988 pairs không dùng cho head vẫn là train-only. Exact pair/evidence
IDs của matched diagnostic và D không giao nhau, nhưng 10 diagnostic source
groups nằm trong một lineage PDS đã exposed và cùng ancestry với training.
Khác evidence ID không suy ra khác run, không dùng làm independent validation.
References tách khỏi input; predictions được hash/seal trước khi tính metrics.
Không đọc formal held-out/OOD, không sửa split, denominator formal hay gold.

## Đối chiếu sáu arm — weak diagnostic, không phải validation

Cùng 150 cặp đã exposed (50 S / 50 C / 50 I), 10 nhóm PDS-01 trong **một lineage
phụ thuộc**; 120 pointer-free và 30 source-binding probes. Tất cả các arm nhận
cùng claim và membership evidence. NLI pretrained và V6 dùng cùng Structured
representation và semantic forward; các learned arm dùng compact. Không suy
hiệu ứng thuần training khi serialization/khả năng nhìn provenance khác nhau.

| Arm | Macro-F1 | Supported precision / recall | False support / 100 | Abstain / 150 | Mean ms/pair |
|---|---:|---:|---:|---:|---:|
| V6 rules only | 0,556 | 1,000 / 0,360 | 0 | 101 | 0,42 |
| Pretrained Structured NLI | 0,468 | 0,515 / 0,700 | 33 | 0 | 1.020,50 |
| V6 Structured | 0,662 | 0,577 / 0,900 | 33 | 20 | 1.021,86 |
| TF-IDF + LR | 0,264 | 0,314 / 0,540 | 59 | 0 | 2,40 |
| Frozen CLS + LR | 0,599 | 0,639 / 0,780 | 22 | 0 | 923,17 |
| Frozen CLS + LR + V6 rules | 0,790 | 0,690 / 0,980 | 22 | 20 | 924,02 |

**Tất cả 150/150 routed analyst review cho mỗi arm**, 0 failed predictions.
Abstain là rule không có proof, semantic unavailable hoặc fusion fallback theo
trace của từng arm; không đồng nghĩa review hay class I. Latency đo per-pair
trong quá trình diagnostic, không gồm load/retrieval, không phải deployed p95.
Diagnostic peak worker working set 1.856.229.376 bytes.

- **False support:** V6 14 C→S + 19 I→S; hybrid mới 13 + 9; TF-IDF 27 + 32.
  V6 và NLI Structured có cùng số false-support ở đây; thêm rule giúp một số
  trường hợp khác, không tự chứng minh giảm false support. Rule-only không
  false-support nhưng abstain trên **32/50** weak S. Hybrid mới vẫn có 22 false
  supports; F1 cao hơn không đủ cơ sở promote.
- **Temporal và missing endpoint:** 60 probes; 28 false supports ở V6, 19 ở
  hybrid mới, nên bài toán chưa được giải quyết. Các kết quả này chỉ là
  consistency với observed-time/field references, không phán causal order.
- **Multi-evidence:** 40 pointer-free pairs; V6 Macro-F1 0,249. Head/hybrid
  Macro-F1 `null` theo metric hiện có vì một class không có ref lẫn prediction
  trong stratum; không thay `null` bằng 0 hoặc tự đổi metric. Các confusion matrices
  và per-class denominators giữ nguyên.
- **Entity mismatch / unsupported causal outcomes:** field checks và missing
  endpoint không tạo thành một cohort entity/causal outcome độc lập ở đây.
  Không tuyên bố error rate riêng; genuine natural-claim audit vẫn thiếu.

[Metrics overall](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-d02-diagnostic-20261206-01/metrics-overall.json),
[per-class và strata](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-d02-diagnostic-20261206-01/metrics.json),
[predictions seal](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-d02-diagnostic-20261206-01/prediction-seal.json),
[failure analysis](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-verification-20261206-01/weak-diagnostic-failure-analysis.json).

## Reproduction

```powershell
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$egisPython = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
& $egisPython -B scripts/fasttrack_inventory.py --output '<new private development child>'
& $egisPython -B scripts/fasttrack_verifier.py train --output '<new private training child>'
& $egisPython -B scripts/fasttrack_verifier.py diagnostic --training '<verified training child>' `
  --training-manifest-sha256 '<trusted manifest SHA256>' --output '<new private diagnostic child>'
& $egisPython -B -m unittest test_fasttrack_offline_replay test_offline_v6 test_engineering_preview test_w8_splunk test_accepted_development test_dataset_d
& $egisPython -B -m unittest discover -s tests -p 'test*.py'
& $egisPython -B scripts/context_status.py --check
git diff --check
```

[Training plan](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-d02-fit-20261206-01/training-plan.json),
[fit result](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-d02-fit-20261206-01/training-result.json),
[TF-IDF + LR](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-d02-fit-20261206-01/tfidf-lr.joblib),
[CLS + LR](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-d02-fit-20261206-01/modernbert-cls-lr.joblib),
[training manifest](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-d02-fit-20261206-01/manifest.json)
(SHA-256 `a855d752beae6c743b75faf28c4eb3bbb150ab709e0fe71a6789522f7ce3a180`).
Chỉ load joblib đã verify trong private custody; model vectorizer có vocabulary
phái sinh từ telemetry. Không export hoặc publish weights/raw.

## Verification và trạng thái nghiệm thu

| Kiểm tra | Kết quả |
|---|---|
| Focused unittest | **51/51 PASS** sau khi sửa test harness kiểm redirect qua đúng opener chain; lần đầu test harness fail, không sửa frozen runtime. |
| Full unittest discovery | **896/896 PASS**, 135,404 s; exit 0, không fail/error/skip. |
| Integrity, môi trường | Manifest quarantine/fit/diagnostic/replay PASS; V5 173 source pins, V6 5 freeze source pins, engineering release 158 pins; PowerShell parser, `pip check`, `context_status.py --check` và `git diff --check` PASS. |
| Chưa chạy | Fresh validation, formal RQ1–RQ3, live Splunk, target homelab workload/p95 và operational acceptance. Không chạy lại packaged suite closure vì ZIP02 không đổi. |

[Focused log](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-verification-20261206-01/focused.log),
[full log](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-verification-20261206-01/full.log)
và [artifact check](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-verification-20261206-01/artifact-check.log).

| Readiness | Trạng thái |
|---|---|
| Engineering prototype | PASS trong phạm vi local/same-host; không tuyên bố clean install hoặc production. |
| Development training | DONE với train-only D v02, fixed exploratory fit; không có independent validation. |
| Development evaluation | Weak diagnostic DONE; fresh eligible validation BLOCKED. |
| Scientific research | INCOMPLETE, formal test/OOD không mở. |
| Controlled homelab pilot | Offline replay READY trên PDS S12; live pilot còn thiếu prerequisites. |
| Operational acceptance | NOT ACCEPTED; analyst review Pending, không promote model. |

## Provisional recommendation và owner actions

Giữ **V6 Structured** cho preview/replay kỹ thuật; không đổi operational baseline
V5, không chọn model khoa học và không promote learned candidates. Một replay thật
không thay thế live least privilege, privacy/incident gate hoặc human acceptance.

1. Review report S12 và ghi genuine analyst review; đừng dùng report này làm
   independent benchmark. Với BOTSv3, cung cấp authenticated guest route đã có
   hoặc chạy preflight từ console; bổ sung native event→original run / reviewed
   membership / clock evidence trước qualification. SOCBED chỉ tiếp tục khi có
   run-to-export/sensor metadata, không cần lặp full scan.
2. Thu một cohort độc lập unused, có quyền sử dụng và source-first reviews;
   preassign roles theo original run/collection/template/environment trước khi
   mở dữ liệu hoặc inference. Giữ test/OOD sealed tới khi đạt protocol gate.
3. Trước homelab live: harden Ollama, xác nhận TLS/CA và read-only Splunk
   identity/index/source allowlist, cung cấp đúng một approved scoped export.
   Không gửi token trong chat.
