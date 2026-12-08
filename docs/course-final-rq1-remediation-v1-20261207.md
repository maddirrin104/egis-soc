# EGIS-SOC — Final RQ1 remediation và model acceptance

**Disposition: `MODEL_QUALITY_TARGET_NOT_MET`**. Kết quả chỉ là mô tả trên các cohort đã phơi nhiễm. Không đủ cơ sở confirmatory hoặc thay pilot; D03+R2 vẫn review-only, mặc định tắt. Live homelab NOT RUN; RQ3 DEFERRED; lock v2 nguyên byte.

## Population, lineage và model

- **50 bundles, 165,306 evidence members, 1,335 train pairs** (528 S / 451 C / 356 I), không mở rộng. Không có trùng exact claim text, pair ID hoặc evidence ID giữa train và development; không suy ra độc lập lineage.
- Actual fit: cls, cls-shrunk. Pinned vectors dùng lại: 1134; vectors mới: 201; feature extraction/load 223.82 s, toàn job 225.97 s. Không fine-tune encoder hay Qwen. Thử nghiệm trích xuất toàn bộ bị dừng theo ngân sách CPU; không có head fitted từ lần thử đó.
- Selected `pretrained-legacy-0.60-0.15`, ModernBERT revision `de4ab7e77845098b7fab7f6ab9d370ddff27b19c`; temperature 0.5, confidence 0.6, margin 0.15. Chọn trên development-168, calibration mô tả bằng fold holdout theo incident trong cùng lineage; không phải calibration production.
- Private namespace: `D:\ml-for-cs\egis-w2-backup\pds01\development-experiments-v1\course-final-rq1-v1-20261207-01`. Pin selection: `c3e7bf0c4d1f127bea07fc3215c360f81057a3d2b3695cf79d3a64fdb925b0ff`; training: `46108fd8d1cc6d82d64aa4b39f10b99e2e94cdd0ec427200e887e639a3f3d85a`; retrospective: `7d9ce96ddfc2ee1151e099e20d0e172a100a8aab89c66485af8ad6545faa92cd`.

## Matched RQ1: exposed challenge-168 (56 S / 56 C / 56 I)

| Metric | Previous V3 | New ML-only | New rules-only | New hybrid | Δ vs previous V3 | Target | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
| Accuracy | 72.02% | 88.69% | 33.33% | 45.24% | -26.79 pp | ≥90.00% | FAIL |
| Macro-F1 (3 lớp) | 72.23% | 88.15% | 16.67% | 35.84% | -36.38 pp | ≥90.00% | FAIL |
| Supported precision | 100.00% | 77.78% | NA | 100.00% | +0.00 pp | ≥95.00% | PASS |
| Supported recall | 66.07% | 100.00% | 0.00% | 35.71% | -30.36 pp | ≥90.00% | FAIL |
| Contradicted recall | 50.00% | 66.07% | 0.00% | 0.00% | -50.00 pp | ≥80.00% | FAIL |
| Insufficient recall | 100.00% | 100.00% | 100.00% | 100.00% | +0.00 pp | ≥80.00% | PASS |
| FSR | 0.00% | 14.29% | 0.00% | 0.00% | +0.00 pp | <5.00% | PASS |

## Development: so sánh backend và chọn candidate

| Backend (setting tốt nhất của arm) | ML-only Macro-F1 | Hybrid Macro-F1 | Net ML | Log loss trước → sau OOF |
|---|---:|---:|---:|---:|
| pretrained-legacy-0.60-0.15 | 98.21% | 100.00% | 0 | 0.090 → 0.040 |
| pretrained-0.60-0.15 | 92.76% | 100.00% | 0 | 0.180 → 0.124 |
| cls-0.60-0.15 | 23.91% | 100.00% | 0 | 1.673 → 1.000 |
| cls-shrunk-0.60-0.15 | 20.28% | 100.00% | 0 | 1.200 → 0.962 |

Hai head là compact joint premise/claim CLS + StandardScaler + balanced logistic regression. Backend pretrained thử cả legacy relation và prose role/clock mới; tie hybrid được phân giải bằng matched ML-only Macro-F1. Không dùng domain/template ID, split, gold-like metadata hoặc explicit proof/annotation label làm feature. Các phép hiệu chỉnh dùng chung giữa V2/V3.

## Đóng góp ròng trên challenge

False supports hybrid: 0/112; abstentions trên reference S/C: 92. Strong source gate cũ: 92.77% Macro-F1.
Matched hybrid − ML-only Macro-F1: -52.31 pp. H1 mô tả trên scope này: **NOT FULLY SUPPORTED**.

Net correct cũ **−35** so với strong gate cũ. So với đúng cùng proof-first rules, hybrid đổi 20 quyết định: 20 sai→đúng, 0 đúng→sai, 0 sai→sai khác, net **+20**, thêm 0 false support và 0 false contradiction. Unresolved: 168 cặp, 20 được phép semantic review; net +20.
Proof-first rules quyết định S/C cho 0/168 cặp trên challenge. Development đúng không chứng minh grammar/role binding bao phủ một family khác. Nếu fallback thêm quyết định đúng so với rules mới nhưng vẫn kém strong source gate lịch sử, đó không phải bằng chứng ML vượt strong deterministic control. Không khai thác lỗi challenge để sửa parser rồi chấm lại.

| Cohort | N | V3 cũ F1 | V3 mới F1 | S recall cũ → mới | C recall cũ → mới | FSR mới |
|---|---:|---:|---:|---:|---:|---:|
| semantic_hard | 60 | 28.65% | 28.65% | 20.00% → 20.00% | 0.00% → 0.00% | 0.00% |
| order_probe | 32 | NA | NA | 100.00% → 0.00% | 0.00% → 0.00% | 0.00% |
| weak150 | 150 | 55.62% | 55.62% | 36.00% → 36.00% | 36.00% → 36.00% | 0.00% |
| draft20 | 20 | 45.71% | 45.71% | 66.67% → 66.67% | 0.00% → 0.00% | 0.00% |
| controlled200 | 200 | 100.00% | 100.00% | 100.00% → 100.00% | 100.00% → 100.00% | 0.00% |
| natural36 | 36 | NA | NA | 33.33% → 33.33% | NA → NA | 0.00% |
| natural18 | 18 | NA | NA | 100.00% → 100.00% | NA → NA | NA |
| new_natural | 48 | NA | NA | 100.00% → 100.00% | NA → NA | NA |
| natural_s0 | 9 | NA | NA | NA → 37.50% | NA → NA | 0.00% |

D03+R2 từ prediction archive: weak-150 S recall 88.00%, Macro-F1 94.72%; natural-36 S recall 85.71%, FSR 33.33%.
Một cohort thiếu nhãn C/I không thể xác lập chất lượng ba lớp. Các subset giao nhau không được cộng như một test độc lập.

## RQ2: exact S2 forks

| Cohort | Forks | CFR S2 → S3 | UCR S3 | CSA S3 | Citation validity | Accepted / proposed | Unsupported mới |
|---|---:|---:|---:|---:|---:|---:|---:|
| latest | 10 | 12/28 → 28/28 | 0/83 | 83/83 | 83/83 | 35/35 | 0 |
| historical | 4 | 6/14 → 14/14 | 0/32 | 32/32 | 32/32 | 14/14 | 0 |

Cohort trước: latest 12/28→28/28 CFR, UCR 0/83, CSA 83/83; historical 6/14→14/14. PDS CFR = NA vì không có reference inventory tương thích. S2 mới dựng lại từ cùng archive/prompt, S3 chỉ thêm repair reverified theo novel4; không đưa evaluation reference vào inference.
Giữ 48/48 và 18/18 Supported gốc. Reverify 35 + 14 repair, không reject; omission rate giảm từ 57,14% xuống 0% ở cả hai cohort.

## Xác minh phần mềm và vận hành

- Focused: 65 PASS; full: 992 PASS (unittest; xem receipt).
- Actual offline fixture: **PASS**. RQ1/2 model load 41.54 s; peak sampled RSS 6.39 GiB.
- 681 forwards RQ1 theo roster (semantic-hard là subset không chạy lại), 49 forwards cho repair. Offline API/auth, foreign tenant/evidence, STOP và AppTest: PASS. Watchdog/cancellation/atomic output được kiểm bằng suite; RSS mẫu không phải tổng RAM deployment.

| Acceptance gate | Quan sát | Điều kiện | Trạng thái |
|---|---:|---:|---|
| accuracy | 0.4523809523809524 | >= 0.9 | FAIL |
| full_class_macro_f1 | 0.35844513243894055 | >= 0.9 | FAIL |
| supported_precision | 1.0 | >= 0.95 | PASS |
| supported_recall | 0.35714285714285715 | >= 0.9 | FAIL |
| contradicted_recall | 0.0 | >= 0.8 | FAIL |
| insufficient_recall | 1.0 | >= 0.8 | PASS |
| fsr | 0.0 | < 0.05 | PASS |
| weak150_supported_recall | 0.36 | >= 0.83 | FAIL |
| weak150_full_class_macro_f1 | 0.5561932089909134 | >= 0.897 | FAIL |
| natural36_supported_recall | 0.3333333333333333 | >= 0.757 | FAIL |
| natural36_fsr | 0.0 | < 0.05 | PASS |
| natural18_supported_recall | 1.0 | >= 0.95 | PASS |
| rq2_latest_cfr | 1.0 | >= 0.9 | PASS |
| rq2_latest_ucr | 0.0 | < 0.05 | PASS |
| rq2_latest_csa | 1.0 | >= 0.95 | PASS |
| rq2_latest_citation_validity | 1.0 | = 1.0 | PASS |
| rq2_latest_introduced_unsupported | 0 | = 0 | PASS |
| rq2_historical_cfr | 1.0 | >= 0.9 | PASS |
| rq2_historical_ucr | 0.0 | < 0.05 | PASS |
| rq2_historical_csa | 1.0 | >= 0.95 | PASS |
| rq2_historical_citation_validity | 1.0 | = 1.0 | PASS |
| rq2_historical_introduced_unsupported | 0 | = 0 | PASS |
| technical_failures | 0 | = 0 | PASS |
| scope_violations | 0 | = 0 | PASS |
| operational_smoke | True | = True | PASS |
| useful_ml_vs_matched_rules | 20 | > 0 | PASS |

Fixture timings (s): model_load=21.32, retrieval=0.00, generation=25.38, verification=0.42, repair_and_reverification=0.28; total 58.18; sampled peak 6.05 GiB.

## Tái lập

Chạy từ worktree lịch sử; đặt `PYTHONPATH=.;src;scripts;tests`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` và dùng interpreter đã pin.

- `python -B scripts/course_final_rq1_baseline_v1.py --output <new-private-baseline>`.
- `python -B scripts/course_final_rq1_train_v1.py --reuse-cls --output <new-private-training>`.
- `python -B scripts/course_final_rq1_experiment_v1.py development --artifact <training> --pin <training manifest SHA> --output <new-private-development>`.
- `python -B scripts/course_final_rq1_experiment_v1.py retrospective --artifact <selected.json> --pin <selected.json SHA> --output <new-private-retrospective>`.
- `python -B scripts/course_final_rq1_smoke_v1.py --selection <selected.json> --pin <selected.json SHA> --output <new-private-offline-fixture>`.
- `python -B -m unittest discover -s tests -q`.

So sánh SHA với seal đã lưu trước khi dùng artifact có sẵn; chỉ chạy target fixture offline.

## Giới hạn và quyết định

Không có independent test hoặc independent human gold. Reference AI-assisted NOT_GOLD, đa dạng nguồn và lineage thấp, natural S1 thiếu C/I, và các failure ở phép thử hồi cứu không được dùng để chỉnh lại chính benchmark. Semantic Support không đủ operational eligibility.

Giữ lock D03+R2. Không promote candidate từ báo cáo này. Ưu tiên sửa các lỗi có fixture development tái lập được; không tối ưu lại trên challenge đã xem. Nếu đánh giá khái quát, cần cohort/reference độc lập theo protocol và phê duyệt phù hợp.

[Biểu đồ kết quả](./figures/course-final-rq1-remediation-v1-20261207.png)
