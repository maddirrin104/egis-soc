# EGIS-SOC — Admission, Dataset D và kiểm chứng model: báo cáo A–M

**Tổng thể: PARTIAL.** Đã hoàn tất admission có giới hạn, dataset D mới, một run
SFT exploratory khớp budget C và matched weak diagnostic. Chưa nghiệm thu chất
lượng bằng human references, chưa hoàn thành live SOC Homelab hoặc nghiên cứu
confirmatory. Frozen V5-SEH vẫn là operational baseline, không promote candidate.

## A. Actual source admission — DONE

Owner decision thực tế được lưu riêng, dùng identity Minh An đã xác nhận tại D020;
UTC là thời điểm ghi nhận, không phải chữ ký hoặc chứng nhận đã đọc từng raw record.
Batch SHA256 `9d57361fe432c0469a7aed3318a38ae0c88cc55f088b442ac9d32b60d9a19300`:
**26 nguồn, 25,268 normalized
occurrences, 25,266 members; loại 2 duplicates**.
Khớp số lượng owner dự kiến, không có chênh lệch.

Exact IDs: V2-SP-01–06,08–14,16–20; V2-EV-1–8 (EV không zero-pad).
SP07/SP15/OTRF giữ HOLD. Chỉ exact source hash/include-evidence membership đã ghim;
không mở rộng theo toàn bộ khoảng thời gian. Raw bytes, quarantine16 và exclusions
bất biến. Không tải lại hoặc lặp XML/EVTX qualification đã PASS.

Receipt01 giữ EV ở HOLD do proposal cũ để SHA256=null; receipt02 đối chiếu đúng
Git blob và acquisition receipt/bytes hiện có, thay thế kết quả check đó nhưng
không overwrite receipt01. Không cộng18 của receipt01 với26 của receipt02.

Rights/privacy ACCEPT trong approved restricted local academic development/train-only
envelope; root license không chứng nhận mọi third-party rights hay dữ liệu PII-free.
Không cloud/raw/model redistribution; retention đến hết2027-01-31UTC, cutoff độc
quyền2027-02-01T00:00Z. Giữ physical-backup waiver. Original-run UNKNOWN, số original
incidents/qualified independent components mới đều0; không kích hoạt REAL allocator.

## B. Inventory trước/sau — DONE, không cộng trùng versions

| Đơn vị | Trước | Sau |
|---|---:|---:|
| Source files đã acquire |28|28, không tải lại|
| Normalized occurrences mới |25.537|25.537, không đổi|
| Nguồn mới được admit |0|26|
| Members mới được admit |0|25.266|
| PDS membership đã được chấp nhận |162.320|162.320, không đổi|
| Historical sealed training pairs |540|540, không đổi|
| Dataset D mới nhất |0|1,108, RULE_DERIVED|
| D anchor IDs / cited evidence IDs |0|821 / 1182|
| Human judgments mới |0|0|
| Qualified validation/gold/B mới |0|0|

D01 có992 pairs nhưng **DO_NOT_TRAIN / chưa train** vì lỗi `.capitalize()` làm đổi
host/timestamp trong câu. D02 là version sửa riêng, regression test đã kiểm chứng.
Disposition receipt thu hồi eligibility D01 mà không sửa artifacts cũ. Không cộng
992+1108 thành dataset usable. Số pairs/IDs không phải số independent incidents.

## C. Phân bố và sampling — DONE; đa dạng ngôn ngữ PARTIAL

| Claim family | Pairs | S | C | I |
|---|---:|---:|---:|---:|
| authentication_binding | 57 | 20 | 19 | 18 |
| conjunction | 392 | 140 | 119 | 133 |
| field | 180 | 76 | 55 | 49 |
| process_binding | 197 | 68 | 66 | 63 |
| temporal | 282 | 95 | 95 | 92 |

Tổng **399S / 354C / 355I**.
Collections: PDS584, Splunk mới406, EV118. Có33 scopes sinh pairs; V2-SP-01,
V2-SP-19,V2-EV-4 đã admit nhưng không có safe short-field/relationship examples,
đóng góp0; không nhân bản hoặc tạo mutations vô nghĩa để bù số lượng.

Partition/lineage map khóa trước khi sinh samples: mọi component chưa rõ quan hệ
đều train-only. Source cap60, provider/event anchor cap18, seed107, round robin
source/family/class. SP10+SP20 từ94,38% membership mới xuống120/1108=10,83% pairs D.
Direct-field180/1108=16,25%; hai evidence922, một evidence186; cả3nhãn xuất hiện
ở hai cardinalities. Process/auth families so sánh trường được ghi nhận, không
khẳng định causal execution, compromise hay independent authentication sessions.
Một auth-field pair chỉ so sánh placeholder literal, không nằm trong540 đang train.

20 finite language frames được counterbalance S/C/I; không có single-label template.
Đây vẫn là weak-supervision hạn chế, không chứng nhận free natural-language hoặc
unseen-template generalization. Conjunction training units không thay thế atomic
primary evaluation. Các nguồn nhỏ không được upsample bằng lặp mẫu.

### Phân bố theo source/scope

| Source/scope | D pairs | S | C | I |
|---|---:|---:|---:|---:|
| PDS-S01 | 60 | 20 | 20 | 20 |
| PDS-S02 | 60 | 20 | 20 | 20 |
| PDS-S03 | 60 | 20 | 20 | 20 |
| PDS-S05 | 60 | 20 | 20 | 20 |
| PDS-S06 | 60 | 20 | 20 | 20 |
| PDS-S07 | 60 | 20 | 20 | 20 |
| PDS-S08 | 60 | 21 | 20 | 19 |
| PDS-S10 | 60 | 20 | 20 | 20 |
| PDS-S11 | 60 | 20 | 20 | 20 |
| PDS-S12 | 44 | 15 | 15 | 14 |
| V2-EV-1 | 12 | 6 | 4 | 2 |
| V2-EV-2 | 21 | 8 | 8 | 5 |
| V2-EV-3 | 4 | 3 | 0 | 1 |
| V2-EV-5 | 9 | 3 | 3 | 3 |
| V2-EV-6 | 8 | 5 | 1 | 2 |
| V2-EV-7 | 60 | 21 | 20 | 19 |
| V2-EV-8 | 4 | 3 | 0 | 1 |
| V2-SP-02 | 3 | 3 | 0 | 0 |
| V2-SP-03 | 39 | 18 | 6 | 15 |
| V2-SP-04 | 9 | 4 | 3 | 2 |
| V2-SP-05 | 8 | 4 | 3 | 1 |
| V2-SP-06 | 60 | 20 | 20 | 20 |
| V2-SP-08 | 1 | 1 | 0 | 0 |
| V2-SP-09 | 1 | 1 | 0 | 0 |
| V2-SP-10 | 60 | 21 | 20 | 19 |
| V2-SP-11 | 8 | 5 | 1 | 2 |
| V2-SP-12 | 60 | 20 | 20 | 20 |
| V2-SP-13 | 60 | 20 | 20 | 20 |
| V2-SP-14 | 4 | 3 | 0 | 1 |
| V2-SP-16 | 28 | 10 | 10 | 8 |
| V2-SP-17 | 1 | 1 | 0 | 0 |
| V2-SP-18 | 4 | 3 | 0 | 1 |
| V2-SP-20 | 60 | 20 | 20 | 20 |

### Phân bố provider/event

| Provider:event | D pairs |
|---|---:|
| Microsoft-Windows-Security-Auditing:4624 | 34 |
| Microsoft-Windows-Security-Auditing:4625 | 21 |
| Microsoft-Windows-Security-Auditing:4648 | 14 |
| Microsoft-Windows-Security-Auditing:4670 | 13 |
| Microsoft-Windows-Security-Auditing:4688 | 35 |
| Microsoft-Windows-Security-Auditing:4720 | 18 |
| Microsoft-Windows-Security-Auditing:4722 | 8 |
| Microsoft-Windows-Security-Auditing:4724 | 10 |
| Microsoft-Windows-Security-Auditing:4727 | 7 |
| Microsoft-Windows-Security-Auditing:4728 | 3 |
| Microsoft-Windows-Security-Auditing:4732 | 9 |
| Microsoft-Windows-Security-Auditing:4738 | 8 |
| Microsoft-Windows-Security-Auditing:4769 | 2 |
| Microsoft-Windows-Security-Auditing:4776 | 61 |
| Microsoft-Windows-Sysmon:1 | 299 |
| Microsoft-Windows-Sysmon:11 | 25 |
| Microsoft-Windows-Sysmon:12 | 55 |
| Microsoft-Windows-Sysmon:13 | 86 |
| Microsoft-Windows-Sysmon:17 | 5 |
| Microsoft-Windows-Sysmon:18 | 17 |
| Microsoft-Windows-Sysmon:22 | 17 |
| Microsoft-Windows-Sysmon:23 | 142 |
| Microsoft-Windows-Sysmon:3 | 122 |
| Microsoft-Windows-Sysmon:5 | 25 |
| Microsoft-Windows-Sysmon:7 | 72 |

## D. Automated QA và human QA — DONE cơ học / PARTIAL semantic

Re-resolve proofs từ đúng authorized source scope: errors0, duplicate premise/claim
inputs0, conflicting same-input labels0, locator drift0, JSON round-trip mismatch0;
max input2041tokens, không quá2048. Windows path/case equivalents
không dùng làm counter-evidenceC. Kiểm tra bổ sung không thấy account khác biệt
chỉ do case trong auth comparisons. UTC integer-nanosecond order chỉ là thời gian
quan sát được ghi nhận, không phải physical causality.

Evidence-ID overlap với excluded540/old60/new150/Operational48 bằng0; đây không
phải chứng nhận content/lineage independence. Sáu candidate attempts quá budget
và3unsafe/ambiguous candidates bị loại trước training, không loại sau scores.
13 focused contract tests PASS; locator regression đã tái hiện FAIL trước khi sửa,
sau sửa PASS. Test count không phải annotation count.

Packet12 gốc giữ nguyên;12 preliminary checks lưu riêng, RULE_DERIVED/AI_ASSISTED;
**actual human judgments mới0**. Quy ước JSON/literal và compromise-outcome còn cần
semantic adjudication. Không đổi nhãn historical540/150 hoặc dùng proposals làm gold.
Security-outcome HOLD không được train.12cases không đủ chứng nhận toàn dataset.

Bản chép ca11 trong chat trước có2GUID sai; đã đính chính theo packet gốc trước
human judgment và lưu correction receipt. Packet không đổi; preliminary QA đọc
packet gốc, không dùng bản chat. Cả4 temporal QA identity checks trên gốc PASS.

## E. Actual training/checkpoints — DONE exploratory, không adoption

Khởi tạo original pinned ModernBERT, không resume Pilot/C. Run D-budget540 thực tế:
**540 samples, 68 AdamW updates**,216S171C153I,
LR1e-5/seed31/acc8/batch1/FP32/eager/CPU8/gradient checkpointing/clip1/native2048.
Nhóm cuối4 samples được normalize đúng. Không truncation, LR search, early stopping,
score-based checkpoint selection hoặc train lại Full C.

Moving-weight training loss **0.479096**, không phải validation loss.
Loop/save/reload **2565.672s**;
model-init/train/save/reload **2569.995s**.
Peak worker đến final verification **4,025,749,504bytes**;
optimizer tensors **1,196,857,920bytes**. Đây không phải RAM
combined deployed API/UI/models. Gradients được ghi đều finite; save/reload logits
allclose1e-6. D weights SHA256:
`b45422610e0459f3bde0ed464251e5d210a67606fa8ae0470fad18a0b107dcab`.
Sáu original model/tokenizer pins không đổi; Pilot/C giữ nguyên. Model-only checkpoint,
không lưu optimizer state, không tuyên bố exact optimizer resume.

**Không train toàn bộ1108 trong run này:**568rows chưa dùng vẫn train-only, không
phải validation. Chọn540 trước losses/scores để khớp sample/class/update budget C.
Token exposure, semantics, wording, source và annotation mix không khớp hoàn toàn.
Selected families: `{"authentication_binding": 24, "conjunction": 153, "field": 160, "process_binding": 90, "temporal": 113}`.
Direct selected160/540=29,63%, khác fullD16,25% nhưng giảm so với C field-heavy.

Joint tokens C=230,651, D=365,420;
cited unique evidence IDs C=217,
D=641; cited occurrences
C=580, D=914.
C gồm490RULE+50historical owner-assisted reviews; D-budget540 toànRULE_DERIVED.
Do đó chỉ là data-mix comparison ở cùng example/update budget, không phải causal
estimate riêng cho tăng số samples hoặc token-matched experiment.

## F. Matched model comparison — DONE weak diagnostic, không acceptance

Cùng exposed150 hiện có; pointer-free120 (40S40C40I) tách source-binding30.
Tái sử dụng450 Original/Pilot/C semantic calls đã seal; chỉ thêm150 D calls.
Pilot+TW được compose từ saved semantic verdicts, không reload/re-infer Pilot.
Predictions seal trước scoring; model input token IDs khớp từng case.

| Arm | Macro-F1 | Supported P | Supported R | False support /80 | False contradiction /80 |
|---|---:|---:|---:|---:|---:|
| Rule-only | 0.1667 | NA | 0.0000 | 0/80 | 0/80 |
| Original ModernBERT | 0.4985 | 0.5333 | 1.0000 | 35/80 | 10/80 |
| Frozen V5-SEH | 0.4274 | 0.4776 | 0.8000 | 35/80 | 8/80 |
| Pilot | 0.7590 | 0.7949 | 0.7750 | 8/80 | 13/80 |
| Full C | 0.6667 | 0.5000 | 1.0000 | 40/80 | 0/80 |
| D-budget540 | 0.7613 | 0.7292 | 0.8750 | 13/80 | 16/80 |
| Original + TW | 0.7780 | 0.9143 | 0.8000 | 3/80 | 8/80 |
| Pilot + TW | 0.8375 | 1.0000 | 0.7000 | 0/80 | 0/80 |
| Full C + TW | 0.8704 | 1.0000 | 0.8000 | 0/80 | 0/80 |
| D-budget540 + TW | 0.7727 | 1.0000 | 0.6750 | 0/80 | 7/80 |

Private metrics giữ per-class precision/recall/F1, confusion matrix3x4 cóFAILED,
numerators/denominators, descriptive intervals và temporal/multi-/single-evidence,
opaque binding, referenceC/I subsets. Các control rule+TW/full-plain có sẵn cũng
được giữ. Rules thấy provenance mà NLI không thấy trong opaque binding: capability
khác equal-information semantic accuracy. TW và weak references dùng chung
source-order logic: agreement cơ học có circularity, không chứng minh superiority.

Root-cause audit xác nhận C có40temporal S/C nhưng thiếu temporal missing-endpointI;
JSON/literal parser mismatch được tái hiện; saved FullC dự đoánS cả60temporal cases.
Claim-type metadata không đưa vào NLI: correlation của metadata không phải input
leakage proof. Visible-frame/cardinality lookup chỉ là resubstitution audit, không
validation. Overfitting, catastrophic forgetting, LR và cơ chế neural temporal
vẫn **UNRESOLVED**; không kết luận nguyên nhân chỉ từ loss hoặc weak scores.

## G. Operational quality gates — BLOCKED / NA

Giữ nguyên minimum/preferred protocol gates. Chưa có fresh suitable human-reviewed
operational population nên không xác nhận F1/SP/SR/FSR/FCR, citation-validity,
critical false-support hay zero-leakage operational acceptance từ weak diagnostic.
Software/scope tests không phải production clearance. Automatic model/report
admission **DISABLED**. Không sửa thresholds/labels/denominators để đạt mục tiêu.

## H. CFR/UCR/CSA và S2/S3 — NA / BLOCKED

Operational48 gốc có10source sections/48claims, chưa có actual source-first/claim
references. Independent evaluation facts tách250operational candidates NOT_GOLD.
Matched S2/S3 archives giữ nguyên. CFR/UCR/CSA/omission/newly-introduced unsupported/
repair effectiveness đềuNA khi thiếu claim/citation/coverage/predecessor judgments.
Không fine-tune Qwen hoặc regenerate outputs để tạo references.

## I. Selected candidate — giữ frozen V5

Không promote candidate mới. V5 giữ làm operational baseline theo owner và do thiếu
human acceptance evidence, **không phải vì weak scores chứng minh V5 tốt nhất**.
Pilot/C/D/TW là candidates exploratory riêng, giữ checkpoints/rollback; không
thay frozen runtime/config. Fine-tuned model không bắt buộc được chọn.

## J. Deployment readiness — baseline IMPLEMENTED / LIVE NOT RUN

[Bản validation/deployment và exact commands](dataset-d-validation-and-deployment-2026-12-04.md)
đối chiếu FastAPI/Streamlit/V5/localhost/scoped retrieval/generation/verification/
omission/repair từ source thật. Actual-model local E2E hiện có là evidence lịch sử;
không rerun runtime không đổi rồi gọi đó là kiểm chứng candidate mới. D chưa được
wire vào serving vì chưa promote. Combined RAM, workload latency và quality gates
chưa được nghiệm thu. Splunk server đangoff: không network/firewall troubleshooting,
không liveE2E. Không Ollama restart, tải/thêm NLI models, cài dependencies, cloud
hoặc reserved Environment B access.

## K. Remaining RQ1–RQ4 — nghiên cứu gốc CHƯA HOÀN THÀNH

- RQ1: independent human draft-derived primary pairs; matched V3/V2 cùng NLI/evidence,
  method/threshold locks, cluster-valid uncertainty và safety hierarchy.
- RQ2: independent source-first evaluation facts; actual S2/S3 atom/citation/coverage/
  predecessor judgments; CFR/UCR/CSA, pooled-UCR noninferiority và absolute introduced counts.
- RQ3: separately authorized qualified independent A/B, sealed labels/custodian release,
  matched frozen OOD execution. AIT-B vẫn ngoài training/selection/calibration và chưa đọc.
- “RQ4” trong yêu cầu đối chiếu với auxiliaryE4 analyst-review/efficiency của approved
  plan, không tự tạo primaryRQ4. Cần real study hoặc proxies được ghi rõ, không suy ra
  giảm analyst time từ proxy.
- Independent units, double annotation/agreement/adjudication, split/W7 locks, cluster
  bootstrap và fixed-budget MonteCarlo validity/power vẫn là gates riêng.

D038/D043 exploratory scope không thay confirmatory research completion.

## L. Việc owner thực sự còn cần làm

1. Chỉ semantic adjudication những quy ước/outcome còn mơ hồ trong existing12; không
   yêu cầu review thủ công hàng nghìn pairs. Chỉ actual responses mới thành human labels.
2. Hoàn thành Operational48 source-first facts rồi claim review; cung cấp đường dẫn
   JSON export thực tế. Blind worksheet không có AI labels/model predictions.
3. Cung cấp actual eligible populations và lineage/role authorization cho selection,
   calibration/acceptance/scientific study theo existing fresh-A plan. Grant26 train-only
   hiện tại không tự mở các role này.
4. Khi muốn live test, bật Splunk và cung cấp actual scope/CA/least-privilege authorization;
   không paste credentials vào chat hoặc tracked files.

Không xin lại A/C/T, batch admission hoặc physical-backup approval.

## M. Khuyến nghị và next executable steps

Giữ frozenV5 và mandatory analyst review; giữ negative results và D exploratory.
Không tăng epochs/tune trên exposed60/150/Operational48/finalB. Tiếp theo: nhận
actual review export qua guarded component validator, seal eligible references
trước matched scoring; thiếu references thì metric tiếp tụcNA. Fresh acceptance
và nghiên cứu độc lập cần actual authorized populations riêng. **Không tuyên bố
project đã hoàn thành hoặc đạt SOC deployment acceptance.**

## Artifacts/lệnh đã kiểm chứng

- [Admission thực tế](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-d-admission-20261204-02/admission.json).
- [D quality audit](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-d-train-20261204-02/quality-review.json),
  [train manifest](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-d-train-20261204-02/train-manifest.json).
- [Actual training result](../../../egis-w2-backup/pds01/development-experiments-v1/modernbert-d-budget540-20261204-01/result.json).
- [Matched metrics](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-d-matched-diagnostic-20261204-01/metrics.json).
- Commands: `scripts/dataset_d_complete.py admit --instruction <actual-owner-attachment>`;
  `scripts/dataset_d_complete.py build`; `scripts/dataset_d_train.py`;
  `scripts/dataset_d_evaluate.py`. Outputs create-only: KHÔNG rerun mù.
- Focused unittest13 PASS, py_compile PASS, V5 source/model173pins và release158pins PASS.
  Full regression NOT RUN vì code mới additive, frozen implementations không đổi.
  Final receipts/context ghi observed commands và trạng thái riêng.
