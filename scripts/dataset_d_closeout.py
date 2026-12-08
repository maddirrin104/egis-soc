"""Finalize factual A-M report only after completed D training and sealed diagnostics."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path

from egis_soc.dataset_v2 import sha
from operational_component_validation import verify_files
from dataset_d_complete import ROOT, BASE, ADMISSION, DATASET
from dataset_d_train import OUTPUT as TRAINED
from dataset_d_evaluate import OUTPUT as EVALUATION


def read(path):
    return json.loads(Path(path).read_bytes())


def frac(value):
    if value is None:
        return 'NA'
    return f'{value:.4f}'


def run():
    for folder in (ADMISSION, DATASET, TRAINED, EVALUATION):
        verify_files(folder)
    admission = read(ADMISSION / 'admission.json')
    qa = read(DATASET / 'quality-review.json')
    result = read(TRAINED / 'result.json')
    completion = read(TRAINED / 'completion.json')
    selection = read(TRAINED / 'budget-selection.json')
    metrics = read(EVALUATION / 'metrics.json')
    rows = [json.loads(x) for x in (DATASET / 'pairs.jsonl').read_bytes().splitlines()]
    c_rows = [json.loads(x) for x in (BASE / 'dataset-v2-labeled-train-20261204-01/pairs.jsonl').read_bytes().splitlines()]
    selected_ids = set(selection['pair_ids'])
    selected_rows = [r for r in rows if r['pair_id'] in selected_ids]
    if result['samples_seen'] != 540 or result['optimizer_steps'] != 68 or result['reload_logits_allclose'] is not True:
        raise ValueError('actual_completed_budget_and_reload_required')
    counts = Counter(r['label'] for r in rows)
    sources = sorted(set(r['source_id'] for r in rows))
    source_table = ['| Source/scope | D pairs | S | C | I |', '|---|---:|---:|---:|---:|']
    for source in sources:
        cls = Counter(r['label'] for r in rows if r['source_id'] == source)
        source_table.append(f'| {source} | {sum(cls.values())} | {cls["supported"]} | {cls["contradicted"]} | {cls["insufficient"]} |')
    family_table = ['| Claim family | Pairs | S | C | I |', '|---|---:|---:|---:|---:|']
    for family in sorted(qa['claim_type_counts']):
        cls = Counter(r['label'] for r in rows if r['claim_type'] == family)
        family_table.append(f'| {family} | {sum(cls.values())} | {cls["supported"]} | {cls["contradicted"]} | {cls["insufficient"]} |')
    provider_table = ['| Provider:event | D pairs |', '|---|---:|']
    provider_table += [f'| {name} | {n} |' for name, n in sorted(qa['provider_event_counts'].items())]
    names = [('rule-original', 'Rule-only'), ('original-modernbert', 'Original ModernBERT'), ('frozen-v5', 'Frozen V5-SEH'),
        ('pilot-modernbert', 'Pilot'), ('full-modernbert', 'Full C'), ('expanded-D-budget540', 'D-budget540'),
        ('original-plus-temporal-v3', 'Original + TW'), ('pilot-plus-temporal-v3', 'Pilot + TW'),
        ('full-hybrid-temporal-v3', 'Full C + TW'), ('expanded-D-budget540-plus-temporal-v3', 'D-budget540 + TW')]
    comparison = ['| Arm | Macro-F1 | Supported P | Supported R | False support /80 | False contradiction /80 |',
                  '|---|---:|---:|---:|---:|---:|']
    pointer = metrics['strata']['pointer_free']['metrics']
    for key, label in names:
        m = pointer[key]
        s = m['per_class']['supported']
        comparison.append(f'| {label} | {frac(m["macro_f1"])} | {frac(s["precision"]["value"])} | {frac(s["recall"]["value"])} | {m["false_support"]["numerator"]}/80 | {m["false_contradiction"]["numerator"]}/80 |')
    report = f'''# EGIS-SOC — Admission, Dataset D và kiểm chứng model: báo cáo A–M

**Tổng thể: PARTIAL.** Đã hoàn tất admission có giới hạn, dataset D mới, một run
SFT exploratory khớp budget C và matched weak diagnostic. Chưa nghiệm thu chất
lượng bằng human references, chưa hoàn thành live SOC Homelab hoặc nghiên cứu
confirmatory. Frozen V5-SEH vẫn là operational baseline, không promote candidate.

## A. Actual source admission — DONE

Owner decision thực tế được lưu riêng, dùng identity Minh An đã xác nhận tại D020;
UTC là thời điểm ghi nhận, không phải chữ ký hoặc chứng nhận đã đọc từng raw record.
Batch SHA256 `9d57361fe432c0469a7aed3318a38ae0c88cc55f088b442ac9d32b60d9a19300`:
**{admission['admitted_source_count']} nguồn, {admission['normalized_occurrences']:,} normalized
occurrences, {admission['admitted_unique_members']:,} members; loại {admission['excluded_duplicates']} duplicates**.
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
| Dataset D mới nhất |0|{len(rows):,}, RULE_DERIVED|
| D anchor IDs / cited evidence IDs |0|{len(set(r['parent_id'] for r in rows))} / {len(set(e for r in rows for e in r['evidence_ids']))}|
| Human judgments mới |0|0|
| Qualified validation/gold/B mới |0|0|

D01 có992 pairs nhưng **DO_NOT_TRAIN / chưa train** vì lỗi `.capitalize()` làm đổi
host/timestamp trong câu. D02 là version sửa riêng, regression test đã kiểm chứng.
Disposition receipt thu hồi eligibility D01 mà không sửa artifacts cũ. Không cộng
992+1108 thành dataset usable. Số pairs/IDs không phải số independent incidents.

## C. Phân bố và sampling — DONE; đa dạng ngôn ngữ PARTIAL

{chr(10).join(family_table)}

Tổng **{counts['supported']}S / {counts['contradicted']}C / {counts['insufficient']}I**.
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

{chr(10).join(source_table)}

### Phân bố provider/event

{chr(10).join(provider_table)}

## D. Automated QA và human QA — DONE cơ học / PARTIAL semantic

Re-resolve proofs từ đúng authorized source scope: errors0, duplicate premise/claim
inputs0, conflicting same-input labels0, locator drift0, JSON round-trip mismatch0;
max input{qa['max_input_tokens']}tokens, không quá2048. Windows path/case equivalents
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
**{result['samples_seen']} samples, {result['optimizer_steps']} AdamW updates**,216S171C153I,
LR1e-5/seed31/acc8/batch1/FP32/eager/CPU8/gradient checkpointing/clip1/native2048.
Nhóm cuối4 samples được normalize đúng. Không truncation, LR search, early stopping,
score-based checkpoint selection hoặc train lại Full C.

Moving-weight training loss **{result['mean_training_loss']:.6f}**, không phải validation loss.
Loop/save/reload **{result['seconds_loop_save_reload']:.3f}s**;
model-init/train/save/reload **{completion['seconds_model_init_training_save_reload']:.3f}s**.
Peak worker đến final verification **{completion['peak_wset_bytes']:,}bytes**;
optimizer tensors **{result['optimizer_tensor_bytes']:,}bytes**. Đây không phải RAM
combined deployed API/UI/models. Gradients được ghi đều finite; save/reload logits
allclose1e-6. D weights SHA256:
`{result['candidate_weights_sha256']}`.
Sáu original model/tokenizer pins không đổi; Pilot/C giữ nguyên. Model-only checkpoint,
không lưu optimizer state, không tuyên bố exact optimizer resume.

**Không train toàn bộ1108 trong run này:**568rows chưa dùng vẫn train-only, không
phải validation. Chọn540 trước losses/scores để khớp sample/class/update budget C.
Token exposure, semantics, wording, source và annotation mix không khớp hoàn toàn.
Selected families: `{json.dumps(selection['family_counts'], sort_keys=True)}`.
Direct selected160/540=29,63%, khác fullD16,25% nhưng giảm so với C field-heavy.

Joint tokens C={sum(r['input_tokens'] for r in c_rows):,}, D={selection['total_tokens']:,};
cited unique evidence IDs C={len(set(e for r in c_rows for e in r['evidence_ids']))},
D={len(set(e for r in selected_rows for e in r['evidence_ids']))}; cited occurrences
C={sum(len(r['evidence_ids']) for r in c_rows)}, D={sum(len(r['evidence_ids']) for r in selected_rows)}.
C gồm490RULE+50historical owner-assisted reviews; D-budget540 toànRULE_DERIVED.
Do đó chỉ là data-mix comparison ở cùng example/update budget, không phải causal
estimate riêng cho tăng số samples hoặc token-matched experiment.

## F. Matched model comparison — DONE weak diagnostic, không acceptance

Cùng exposed150 hiện có; pointer-free120 (40S40C40I) tách source-binding30.
Tái sử dụng450 Original/Pilot/C semantic calls đã seal; chỉ thêm150 D calls.
Pilot+TW được compose từ saved semantic verdicts, không reload/re-infer Pilot.
Predictions seal trước scoring; model input token IDs khớp từng case.

{chr(10).join(comparison)}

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

- [Admission thực tế](../../../egis-w2-backup/pds01/development-experiments-v1/{ADMISSION.name}/admission.json).
- [D quality audit](../../../egis-w2-backup/pds01/development-experiments-v1/{DATASET.name}/quality-review.json),
  [train manifest](../../../egis-w2-backup/pds01/development-experiments-v1/{DATASET.name}/train-manifest.json).
- [Actual training result](../../../egis-w2-backup/pds01/development-experiments-v1/{TRAINED.name}/result.json).
- [Matched metrics](../../../egis-w2-backup/pds01/development-experiments-v1/{EVALUATION.name}/metrics.json).
- Commands: `scripts/dataset_d_complete.py admit --instruction <actual-owner-attachment>`;
  `scripts/dataset_d_complete.py build`; `scripts/dataset_d_train.py`;
  `scripts/dataset_d_evaluate.py`. Outputs create-only: KHÔNG rerun mù.
- Focused unittest13 PASS, py_compile PASS, V5 source/model173pins và release158pins PASS.
  Full regression NOT RUN vì code mới additive, frozen implementations không đổi.
  Final receipts/context ghi observed commands và trạng thái riêng.
'''
    report_path = ROOT / 'docs/dataset-d-final-report-2026-12-04.md'
    with report_path.open('x', encoding='utf-8') as stream:
        stream.write(report)
    pins = {str(folder.name): sha((folder / 'manifest.json').read_bytes()) for folder in (ADMISSION, DATASET, TRAINED, EVALUATION)}
    receipt = {'created_utc': datetime.now(timezone.utc).isoformat(), 'scope': 'ACTUAL_RESTRICTED_ADMISSION_AND_EXPLORATORY_D_NOT_PROJECT_ACCEPTANCE',
        'artifact_manifest_sha256': pins, 'report_sha256': sha(report_path.read_bytes()),
        'admitted_sources': admission['admitted_source_count'], 'admitted_members': admission['admitted_unique_members'],
        'D_pairs': len(rows), 'D_class_counts': dict(counts), 'D_actual_training_samples': result['samples_seen'],
        'D_optimizer_steps': result['optimizer_steps'], 'D_checkpoint_sha256': result['candidate_weights_sha256'],
        'D_reload_verified': True, 'new_D_semantic_calls': 150, 'historical_semantic_calls_reused': 450,
        'new_actual_human_QA': 0, 'source_owner_decision_is_not_label_review': True,
        'selected_operational_baseline': 'FROZEN_V5_UNCHANGED', 'new_candidate_promoted': False,
        'operational_quality': 'NA_NO_FRESH_HUMAN_REFERENCES', 'summarization_quality': 'NA_NO_COMPLETE_REFERENCES',
        'independent_scientific_evaluation': 'NOT_RUN', 'live_splunk': 'NOT_RUN_SERVER_OFF',
        'reserved_B_accessed': False, 'original_C_retrained': False, 'historical_artifacts_overwritten': False,
        'source_sha256': {name: sha((ROOT / name).read_bytes()) for name in ('src/egis_soc/dataset_d.py',
            'scripts/dataset_d_complete.py', 'scripts/dataset_d_train.py', 'scripts/dataset_d_evaluate.py',
            'scripts/dataset_d_root_cause.py', 'scripts/dataset_d_priority_qa.py', 'scripts/dataset_d_closeout.py',
            'tests/test_dataset_d.py', 'docs/dataset-d-validation-and-deployment-2026-12-04.md')}}
    target = ROOT / 'experiments/dataset-d-final-validation-20261204-01.json'
    with target.open('x', encoding='utf-8') as stream:
        json.dump(receipt, stream, indent=2, ensure_ascii=False)
        stream.write('\n')
    print(json.dumps({'report': str(report_path), 'receipt': str(target), 'admitted': 26, 'D_pairs': len(rows),
        'D_checkpoint': result['candidate_weights_sha256'], 'promoted': False}), flush=True)


if __name__ == '__main__':
    run()
