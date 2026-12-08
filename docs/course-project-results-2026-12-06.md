# EGIS-SOC — Kết quả sprint đồ án, 06-12-2026

## 1. Kết quả thực hiện

[Amendment D-052](course-project-scope-amendment-v1.md) ghi nhận phạm vi
đồ án: cho phép dữ liệu và đánh giá development NOT_GOLD, không thay giao thức
confirmatory hoặc quyết định lịch sử. Sprint nâng dataset từ **10 lên 50 bundle
đã admit** (+40), với **165.306 canonical evidence members**. Hai mô hình
supervised đã được fit thực tế trên **1.335 train pairs** (+201 so với D03).
Không mở nhãn niêm phong, RQ3 hay Environment B; không kết nối Splunk live.

## 2. Dataset và split

| Nguồn/role | Trước | Mới | Tổng | Members |
|---|---:|---:|---:|---:|
| PDS-01 — giữ nguyên train/development | 10 | 0 | 10 | 162.320 |
| SOCBED — Sigma/Windows, best-practice logging | 0 | 20 | 20 | 280 |
| SOCBED — Suricata/syslog, default logging | 0 | 20 | 20 | 2.706 |
| **Tổng** | **10** | **40** | **50** | **165.306** |

SOCBED có 10 lần chạy trong mỗi tổ hợp 2 host × 2 cấu hình theo
[README đúng revision của publisher](https://github.com/fkie-cad/socbed-eval-acsac-2021/blob/c264060f0e65ea69c2d891525ae835a543f851ca/README.md).
Mỗi run tối đa một bundle. Hai đường admission: ghép chính xác đối tượng JSON
từ Sigma vào Windows trong cùng run và kiểm lại quarantine/clock; khi default
không có Sigma, dùng đúng Suricata alerts thuộc tập rule-name publisher dùng
khi phân loại mô phỏng và timestamp bên trong khoảng console ghi nhận.
Không thực thi mã của publisher. Bản course giữ locator/digest của archive,
member, số dòng và raw bytes; không mang raw message, lệnh, địa chỉ hay tài
khoản sang retrieval. Alert và run membership không xác nhận compromise,
clock synchronization hoặc timeline đầy đủ.

- **2 họ nguồn bundle, 2 nhóm lineage bảo thủ**: một nhóm historical
  PDS/restricted train và một nhóm SOCBED dùng selection/validation.
  Bốn cấu hình SOCBED cùng template, không phải bốn component độc lập.
- **10 train bundles / 40 validation bundles / 0 untouched test bundles.**
  0 overlap exact ID và 0 overlap exact raw digest ở QA train ↔ validation;
  không suy từ đó rằng khác định dạng hoặc cùng template là độc lập. Validation
  gồm 200 S/C/I pairs (40/40/120), 140 source-first NOT_GOLD fact proxies.
- **KYPO**: 11 observation packets và một exercise; chưa xác lập đủ incident
  membership và phạm vi cảm biến cho vai trò mới. **V2 Splunk/EVTX**:
  26 exact restricted train scopes; không đổi role hay gọi là 26 incident.
  **IoT-23**: chưa giải quyết được quyền standalone và ranh giới triage.
  **BOTSv3**: chưa có exact bounded native incident export đủ điều kiện.
  **OTRF còn lại**: không mở payload chưa đủ lineage/quyền sử dụng. Các nguồn
  reserved không được đọc. 50 đạt preferred target, không báo 80.
- Một lần chạy cap 32 MiB fail-closed; metadata ZIP pin xác nhận member lớn nhất
  37.093.486 bytes, đặt bound 40 MiB và chạy create-only lại. Một lần chạy
  thử nhánh Suricata gặp biến chưa định nghĩa trước khi có kết quả; bản mới
  chạy thành công và giữ nguyên các lần chạy trước.

## 3. Supervision và training

| Dataset | Tổng | S | C | I | Vai trò |
|---|---:|---:|---:|---:|---|
| D02 (lịch sử) | 1.108 | 399 | 354 | 355 | Train |
| D03 (lịch sử) | 1.134 | 417 | 361 | 356 | Train |
| Course expanded | 1.335 | 528 | 451 | 356 | Train |
| SOCBED validation | 200 | 40 | 40 | 120 | NOT_GOLD authored diagnostic |
| Untouched test | 0 | 0 | 0 | 0 | Không có |

Thêm 111 S và 90 C từ 7 exact train-only scopes (6 Splunk, 1 EVTX), một
claim mới mỗi source event, cùng provider/code khi đổi explicit field value.
Không thêm I không đủ căn cứ. Có kiểm tra bằng chứng ngược, giữ parent lineage,
không đưa vào 150 historical exposed diagnostics. 1.335 dưới mục tiêu 2.000;
cap 36/scope và giới hạn unique, anchored, role-correct input được giữ, không
nới để đạt số lượng. 1.134 vector CLS cũ đã pin được tái sử dụng; 201 vector
thực sự được encode mới, không truncation. Fit CLS/LR 0,79 s, TF-IDF/LR 1,88 s,
feature extraction 227,70 s, cả worker 262,29 s; peak sampled worker + Ollama
1,79 GiB, không phải peak target. Encoder `tasksource/ModernBERT-base-nli`
`de4ab7e77845098b7fab7f6ab9d370ddff27b19c`, seed 31, fixed fit.
Không fine-tune model weights, không calibrate hoặc thay deployment default.

## 4. RQ1 — matched inference trên diagnostic có kiểm soát

200/200 cặp chạy actual distilRoBERTa với một forward chia sẻ cho V2/V3;
cùng checkpoint, evidence, serializer và policy, không có technical failure.
Bộ này là **source-authored/controlled**, không trộn với 20 known claims hoặc
150 exposed weak pairs lịch sử. Không có natural Qwen claims mới.

| Arm | Accuracy | Macro-F1 | S precision | S recall | FSR | p50 ms |
|---|---:|---:|---:|---:|---:|---:|
| Released V2 logic | 46,0% | 0,306 | 0% | 0% | 3/160 | 125 |
| Released V3 logic | 60,0% | 0,250 | NA | 0% | 0/160 | 125 |
| TF-IDF/LR cũ và mới | 20,0% | 0,111 | 20,0% | 100% | 160/160 | 1–2 |
| D03+R2 | 61,5% | 0,661 | 87,0% | 100% | 6/160 | 457 |
| Structured+R2 | 49,0% | 0,501 | 38,8% | 100% | 63/160 | 551 |
| Expanded CLS/LR | 63,0% | 0,673 | 88,6% | 97,5% | 5/160 | 457 |
| Bounded typed rules | 100% | 1,000 | 100% | 100% | 0/160 | <1 |

V3 hạ FSR bằng cách trả I cho **200/200**; F1 giảm 0,056, S recall vẫn 0.
Không coi accuracy tăng 14 điểm % là cải thiện đáng tin cậy. Expanded CLS/LR
là learned arm tốt nhất ở đây: +0,013 Macro-F1 và giảm một false support so
với D03 CLS/R2, đổi lại mất một Supported đúng. Không đạt các mốc accuracy/F1
90% và Supported precision 95%; không promote. Cả hai TF-IDF heads gọi mọi
claim Supported trên tập này. Với Expanded CLS/LR, cả năm false supports có
host của claim không khớp citation; ví dụ run host1_default/04 nhận Supported
cho Priority trên host không quan sát được. Tất cả là I, không phải C.

Confusion matrices (hàng S/C/I, cột S/C/I/FAILED):
V2 `[[0,6,34,0],[0,17,23,0],[3,42,75,0]]`;
V3 `[[0,0,40,0],[0,0,40,0],[0,0,120,0]]`;
D03+R2 `[[40,0,0,0],[0,35,5,0],[6,66,48,0]]`;
Expanded CLS `[[39,0,1,0],[0,35,5,0],[5,63,52,0]]`.
Macro-F1 Expanded theo cấu hình: 0,638 / 0,676 / 0,724 / 0,649
(host1 best-practice/default, host2 best-practice/default); cả bốn thuộc cùng
một source/template lineage. Không dùng claim như independent sample để tạo CI.

Typed check không trộn Image, ParentImage, ImageLoaded, Initiated; bắt buộc
cùng citation/host/time/code, đối xử missing fields là I. Bỏ entity hoặc
time làm FSR 40/160; bỏ typed proof F1 còn 0,250; bỏ abstention làm FSR 5/160.
Bộ authored theo đúng grammar đang test, vì vậy 100% không phản ánh văn tự
nhiên, multi-event temporal order, endpoint/command-line attribution hay
module hash ownership. Các lỗi đó mới có kiểm soát schema/ablation từng phần;
không tuyên bố đã sửa trong release. Không chạy learning curve, calibration,
untouched test hoặc RQ1 natural mới.

## 5. RQ2 — matched replay trên 12 SOCBED bundles

12 run (`02/04/06` trên mỗi cấu hình) khóa trước scoring. 42 facts trong
cohort, không cấp reference inventory cho S3. Mỗi incident có đúng S2 fork,
S3 thêm tối đa hai proposals và actual Structured/ModernBERT reverify; không
thay claim S2. S0*/S1* dùng source-authored có/không BM25, **không phải LLM**;
S2*/S3* là matched repair replay thực tế nhưng không phải trial mới dùng Qwen.

| Metric (proxy) | S0* | S1* | S2* | S3* | Δ S3−S2 |
|---|---:|---:|---:|---:|---:|
| CFR | 1/42 | 0/42 | 0/42 | 6/42 | +14,3 điểm % |
| Omission | 41/42 | 42/42 | 42/42 | 36/42 | −14,3 điểm % |
| UCR | 0/24 | 0/18 | 0/18 | 0/42 | 0 điểm % |
| CSA | 24/24 | 18/18 | 18/18 | 42/42 | 0 điểm % |
| Citation validity | 24/24 | 18/18 | 18/18 | 42/42 | 0 điểm % |
| Unsupported claims | 0 | 0 | 0 | 0 | 0 |
| Introduced unsupported | — | — | — | 0 | 0 |
| Actual model rechecks | 0 | 0 | 18 | 24 mới | 24 mới |
| Verifier time | — | — | 9,84 s | +12,77 s | +12,77 s |

Giữ 24/24 repairs, nhưng chỉ sáu thêm coverage, đều từ best-practice; mỗi
run best-practice có một proxy fact mới. Ví dụ host1_bestpractice/02 từ 0/3
lên 1/3; host1_default/02 vẫn 0/4 dù có repairs đúng field. Trên default,
draft và repairs ưu tiên Protocol, references ưu tiên Priority ở bản ghi cùng
loại. Đây là mismatch coverage/ranking, không phải incorrect citation. Không
thay reference, rule hay ranking sau kết quả. CFR 14,3% và omission 85,7%
không đạt 90% / <10%; 0 unsupported là kết quả của proxy trên claim bound,
không chứng minh UCR non-inferiority. Toàn worker RQ1/RQ2 291,39 s, peak RSS
sampled 1,54 GiB, không phải target RAM; không có Qwen call. Các kết quả
[replay PDS lịch sử](rq12-homelab-execution-2026-12-06.md) như 22/30→28/30
không trộn với cohort SOCBED.

## 6. Model selection và homelab

**MODEL_QUALITY_TARGET_NOT_MET.** Điểm 1,000 trên grammar hẹp không chứng minh
model deployment. Giữ D03+R2 **provisional**, chỉ review, không auto-admit;
Expanded CLS/LR là learned challenger trên validation. Không tiếp tục train
để đuổi theo cohort hiện tại; cần natural draft trên nhóm disjoint và phân
tích ranking/host-binding, rồi mới quyết định thêm supervision.
[Selected-model config](../../../egis-w2-backup/pds01/development-experiments-v1/course-model-acceptance-v1-20261206-01/selected-model-config.json)
pin encoder/tokenizer/head/config và mô tả giới hạn; không thay runtime gốc.

| Thành phần | Xác minh trong sprint | Trạng thái |
|---|---|---|
| Expanded bundle, retrieval, verifier | Exact loader trên cả 40, actual 200 RQ1 / 42 RQ2 rechecks | PASS offline |
| Analyst report và dashboard | Actual replay của một bundle mới, 3 rechecks/3 claims, hiển thị bằng dashboard hiện hữu | PASS offline/AppTest |
| API/auth | API hiện hữu tiếp tục disabled; ASGI health và scope denial kiểm tra, không cài route live cho course dataset | PASS offline |
| Splunk/canonical quarantine, watchdog, STOP, rollback | Regression pass; không thay startup/guard và không kết nối target | PASS fixture / live NOT RUN |
| Ollama | Listener thực tế vẫn `[::]:11434`; guard trả `ollama_not_loopback_only`. Công cụ từ chối lệnh mở instance loopback tạm (lý do trả về: “blocked by policy”), không có thay đổi service/persistent config | BLOCKED |
| Actual Qwen → analyst end-to-end, target RAM, TLS/RBAC/export | Không chạy khi guard fail; không dùng fixture để đánh dấu PASS | NOT RUN |

Việc owner còn phải làm: trên đúng target, dùng
[quy trình loopback và readiness](homelab-pilot-v1-deployment.md#2-cô-lập-và-kiểm-tra-ollama-owner-làm-trên-deployment-target)
để kiểm process/account/executable/tag digest. Khi readiness PASS mới thử
actual Qwen và capture deadline/RSS; chỉ kết nối Splunk sau khi có endpoint,
CA, role, token private và phạm vi triaged cụ thể.
[Kill switch và rollback](homelab-pilot-v1-deployment.md#5-kill-switch-và-rollback)
giữ nguyên. Không cần owner phê duyệt lại từng item development.

## 7. W1–W8 và completion matrix

| Tuần | Kết quả đồ án | Phần chưa đạt |
|---|---|---|
| W1 | D-052, provenance và split course tách riêng | Original confirmatory policy giữ nguyên |
| W2 | 50 bundle, 165.306 evidence, 1.335 train, 200 validation | 0 untouched test; không có gold |
| W3 | Actual lexical/CLS fit, matched cached local checkpoint | Chưa chứng minh generalization |
| W4 | 200 matched pairs, per-class/ablation/errors | RQ1 natural end-to-end NOT RUN |
| W5 | 12 common S2 forks, 24 actual repair rechecks | RQ2 coverage chưa đạt; Qwen mới NOT RUN |
| W6 | Latency + sampled RSS; offline dashboard | RQ3 DEFERRED; chưa đo deployed RAM |
| W7 | Hash-locked inputs, scope audit, descriptive metrics, 955 tests | Không calibration / independent inference |
| W8 | Reproducible scripts, API-disabled checks, analyst preview | Ollama target và live Splunk BLOCKED |

| Workstream | Status |
|---|---|
| Scope amendment, admitted bundle expansion | COURSE_PROJECT_COMPLETE (50; không đạt extended 80) |
| Annotation, train and grouped validation | ENGINEERING_COMPLETE cho development NOT_GOLD; untouched test NOT RUN |
| Training, reliability remediation | PARTIAL — đã fit và có ablation; targets không đạt |
| RQ1 | EVALUATION_COMPLETE cho supplemental diagnostic; natural course primary PARTIAL / NOT RUN |
| RQ2 | EVALUATION_COMPLETE cho matched verifier replay; full Qwen-based comparison PARTIAL / NOT RUN |
| Original confirmatory evaluation | NOT ESTABLISHED / NOT RUN |
| RQ3 | DEFERRED / NOT RUN |
| Model/platform | D03+R2 PROVISIONAL; deployment readiness PARTIAL; live acceptance NOT RUN |
| **Toàn bộ course project** | **PARTIAL** |

## 8. Artifacts và tái lập

Các đường dẫn sau nằm trong private experiment storage; không commit telemetry
hoặc output có claim-level evidence.

| Artifact | Path |
|---|---|
| Admission, roster, split & lineage | [incident-expansion-manifest.json](../../../egis-w2-backup/pds01/development-experiments-v1/course-project-v1-20261206-04/incident-expansion-manifest.json) |
| Inventory & QA | [source-inventory.csv](../../../egis-w2-backup/pds01/development-experiments-v1/course-project-v1-20261206-04/source-inventory.csv), [dataset-quality-report.json](../../../egis-w2-backup/pds01/development-experiments-v1/course-project-v1-20261206-04/dataset-quality-report.json) |
| Training and checkpoints | [training-receipt.json](../../../egis-w2-backup/pds01/development-experiments-v1/course-training-v1-20261206-03/training-receipt.json), [manifest.json](../../../egis-w2-backup/pds01/development-experiments-v1/course-training-v1-20261206-03/manifest.json) |
| Locked inputs, reference facts, validation, empty untouched set | [freeze.json](../../../egis-w2-backup/pds01/development-experiments-v1/course-eval-freeze-v1-20261206-02/freeze.json) |
| Predictions, run metrics, confusion, ablations, reports and repair traces | [manifest.json](../../../egis-w2-backup/pds01/development-experiments-v1/course-eval-run-v1-20261206-01/manifest.json) |
| Analyst UI compatibility | [course-analyst-smoke.json](../../../egis-w2-backup/pds01/development-experiments-v1/course-analyst-preview-v1-20261206-01/course-analyst-smoke.json) |
| Model and observed target acceptance | [model-acceptance-report.json](../../../egis-w2-backup/pds01/development-experiments-v1/course-model-acceptance-v1-20261206-01/model-acceptance-report.json) |
| Tests | [regression.log](../../../egis-w2-backup/pds01/development-experiments-v1/course-verification-v1-20261206-01/regression.log), [pins.log](../../../egis-w2-backup/pds01/development-experiments-v1/course-verification-v1-20261206-01/pins.log) |

Figures: [dataset](figures/course-project-v1/course-dataset.png) ·
[RQ1/ablation](figures/course-project-v1/course-rq1.png) ·
[confusion matrices](figures/course-project-v1/course-rq1-confusion.png) ·
[RQ2/repair/RSS](figures/course-project-v1/course-rq2.png) ·
[latency](figures/course-project-v1/course-runtime.png).

Chạy từ worktree chứa báo cáo. Với reproduction dùng tên private child mới;
không overwrite archived run. So sánh các digest member cố định, không lẫn
với hash receipt có timestamp.

```powershell
$py = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$base = 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_CACHE = "$env:LOCALAPPDATA/EGIS-SOC/model-cache/hub"
$data = "$base/REPLACE-course-data"
$fit = "$base/REPLACE-course-fit"
$freeze = "$base/REPLACE-course-freeze"
$run = "$base/REPLACE-course-run"
& $py -B scripts/course_socbed_v1.py --base $base --output $data
& $py -B scripts/course_train_v1.py --output $fit
$dataPin = (Get-FileHash "$data/incident-expansion-manifest.json").Hash.ToLower()
& $py -B scripts/course_rq12_v1.py --dataset $data --dataset-pin $dataPin --output $freeze
$freezePin = (Get-FileHash "$freeze/freeze.json").Hash.ToLower()
$fitPin = (Get-FileHash "$fit/manifest.json").Hash.ToLower()
& $py -B scripts/course_rq12_v1.py --dataset $data --dataset-pin $dataPin --prepared $freeze --freeze-pin $freezePin --training $fit --training-pin $fitPin --output $run
$runPin = (Get-FileHash "$run/manifest.json").Hash.ToLower()
& $py -B scripts/course_review_preview_v1.py --data $data --data-pin $dataPin --result $run --result-pin $runPin --output "$base/REPLACE-course-review"
& $py -B scripts/course_results_figures.py --data $data --prepared $freeze --fit $fit --result $run --output "$base/REPLACE-course-figures"
& $py -B -m unittest -v test_course_project_v1
& $py -B -m unittest discover -s tests -p 'test*.py'
& $py -B scripts/context_status.py --check
git diff --check
```

Focused regression **5/5 PASS** (exit 0). Full regression **955/955 PASS**,
0 failures/skips, exit 0 (222,679 s unittest; 233,107 s shell). SHA-256
preservation PASS cho frozen V5, V6, D03+R2 và hai historical RQ archives;
course admission, freeze và training manifests replay verified. Inference,
figures và offline analyst preview exit 0. Hai lần thử training trước không
hoàn tất: tập supplement không đủ cả ba class ở delta và cache filename chưa
dùng đúng historical canonical JSON; lần fit báo cáo dùng parent ba class
không đổi, chỉ admit cặp bổ sung có căn cứ, xác nhận đủ 1.134 cached vectors.

SHA-256 của các manifest đã lưu:

| Manifest | SHA-256 |
|---|---|
| Corpus | `ce1d38d0312eb54947c34c5f7e4b1583e9860ec434dc7954c5d873c7abedf946` |
| Validation freeze | `5609b6c849faabb13da6b02498db0b1ca92485fe8b10592f7e0d3514885e1c3f` |
| Training | `29f0767665d7501e025ac609ea69d8f765d00fa3989e24ec818934e7446ff56a` |
| Inference | `a33458a8f8d3077ab593c278d4d713fca6cdc2f72278eb63a956e2864020e56e` |
| Model acceptance | `6f96bcfda20e61a12fe4c3933b4a6218d22caa555198e628db1a9679d0f2a16a` |

Context check, Git whitespace check và diagnostics cho các tệp Python mới
không báo lỗi. Không có commit/push/merge.
