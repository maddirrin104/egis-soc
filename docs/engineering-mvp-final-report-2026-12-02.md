# EGIS-SOC — Final Engineering MVP Delivery

**Chọn Remediated Hybrid v3 (`remediation-candidate-3`) cho development engineering delivery.** Cấu hình, model revision/digest, prompt/schema, rule/fusion và dependencies đã được pin trong [release manifest](../configs/engineering-release-2026-12-02.json), kiểm tra bằng [release checker](../scripts/check_engineering_release.py). Đây không phải confirmatory research lock hoặc phê duyệt vận hành SOC. Không có candidate mới, model fine-tuning, threshold tuning hay mở rộng dataset trong phiên này.

Internal development delivery **READY**: actual-model S0–S3 đã có archive, 15 final claims có source assessment và read-only review view, 603/603 regression PASS. Live Splunk end-to-end **NOT RUN / chưa có bridge cho newly admitted live bundle**. Independent research evaluation **INCOMPLETE**. Không đánh dấu original M1–M4/RQ1–RQ3 DONE.

## 1. Kiến trúc thực tế

```mermaid
flowchart LR
  A[Accepted incident evidence + immutable provenance] --> B[Incident/tenant scoped BM25 top 3]
  B --> C[Local Qwen structured observed-field claims]
  C --> D[Complete field rules + pinned NLI + conservative fusion]
  D --> E[S2 fork: supported non-review claims]
  B --> F[Source-only operational fact candidates]
  E --> G[Omission comparison + at most 2 repairs]
  F --> G
  G --> H[Reverify each repair]
  H --> I[Final report + review packet + manifest]
  I --> J[Local source assessment + read-only analyst view]
```

Python CLI/modules, strict typed contracts, JSON/JSONL archives, BM25, Ollama loopback, local Transformers NLI, WSGI W8 historical dashboard và HTML export cho v3 là stack thực tế. Không xây lại FastAPI/Streamlit. S0 dùng ba events đầu; S1 dùng retrieved evidence, cùng cấu hình generation; S2 không đọc operational inventory, S3 bắt đầu từ fork đã hash. Retrieval không vượt incident/tenant. Source logs là dữ liệu không đáng tin, không phải instruction.

[Runner v3](../scripts/remediation_actual_v3.py) đã tích hợp đầy đủ đường chạy accepted-development. [Review exporter](../scripts/final_claim_review.py) bổ sung view cho final report, evidence excerpts, verification status, review warnings và repair trace, tái sử dụng [W8 CSS](../dashboard/w8_demo.css). View read-only; không giả mạo analyst approval hoặc ghi đè packet. W8 authenticated synthetic review store lịch sử không bị thay đổi.

## 2. Dataset inventory và phạm vi

| Population | Inventory | Vai trò / giới hạn |
|---|---|---|
| PDS-01 accepted development | 10 bundles, 162,320 unique evidence IDs; 50 reviewed pairs (46 S / 1 C / 3 I); 20 reviewed facts | NOT_GOLD; một `PDS01_ALL` lineage component; original M1 vẫn 0/10 |
| Structured train diagnostic cũ | 18 authored cases, 6/6/6 | Engineering/template consistency; không phải tập v3 |
| Remediation v2 engineering | 60 authored cases, 20/20/20; 3 representations | Fixed saved cohort; không có Outcome hoặc natural fallback |
| Remediation v3 engineering | 60 authored cases, 20/20/20; 3 representations | Có 12 Outcome cases và 12 natural-text cases; không trùng hoàn toàn cohort v2 |
| Actual v3 final reports | S05/S08/S12, 9 generated retained + 6 repairs = 15 claims | Local development execution, không phải independent gold |
| Independent Environment B / held-out gold | Chưa đủ điều kiện/hoàn thành | Confirmatory RQ1–RQ3 chưa thực hiện |

Số lượng development không được diễn giải thành số incidents độc lập nghiên cứu. Gold critical facts không được sinh từ generator hay source-only operational inventory. Historical data/labels, split specs và baseline archives giữ nguyên.

## 3. Algorithms, model configuration và selection

- V0: deterministic full-proposition rules kiểm tra field/value, host, event và timestamp được khẳng định trên cùng record. Missing evidence → Insufficient. Contradiction chỉ khi có explicit evidence identity và immutable source locator. Citation validity không đồng nghĩa support.
- V2: `cross-encoder/nli-distilroberta-base`, revision `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd`, order premise→hypothesis, labels 0=C/1=E/2=N; 512-token budget, source-only semantic rendering. Candidate V2 nghĩa là NLI-only arm, **khác** remediation version 2.
- Hybrid v3: full deterministic proof giữ class khi NLI yếu; strong disagreement/truncation yêu cầu review. NOT_APPLICABLE chỉ được support qua exact whole-text certified template + đầy đủ source proof + strong nontruncated entailment. Thresholds giữ 0.60 top probability / 0.15 margin. Arbitrary prose abstains.
- Generation: Qwen `qwen3.5:4b-q4_K_M`, digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`; seed 31, temperature 0, context 4096, output 768, timeout 180 s. Schema tối đa ba observed-field claims. Outcome/Status là field được ghi nhận, không phải suy diễn thành công của tấn công.
- Retrieval query development cố định `Image`, top 3. Repair tối đa hai, source-only, mỗi repair được verify lại. Source/checksum pins gồm prompt, schema, renderer, rules, fusion, generator, runner và supporting modules.

Lý do chọn v3: source-bound safety, zero false support trong các authored checks này, hỗ trợ Outcome/Status, bounded fallback, không truncation trên ba incident đã chạy, đã tích hợp pipeline/archives/review. Rule-only vẫn là lựa chọn nhẹ hơn hợp lý cho structured-only scope; chưa đo latency riêng để khẳng định tốc độ. Không ép Hybrid phải thắng mọi baseline. D-040 và yêu cầu hiện tại đủ cho development selection; operational acceptance/public release và D-032 research adoption vẫn cần owner action riêng.

## 4. Original versus remediated — không trộn populations

Historical PDS-01 50 reviewed development pairs: Original V0/V1/V2/V3 Macro-F1 = **0.038 / 0.319 / 0.281 / 0.038**; V1 in-sample, false support 4/4; V2 recall 8/46, ba NLI truncations; V3 applicability 0/50, review 50/50. Đây là kết quả âm lịch sử, không thay bằng score engineering mới. Retrieval fixed-reference Recall@5 37/46, Recall@10 39/46, MRR 0.6002. Xem [report lịch sử](w8-academic-feasibility-report-2026-11-27.md).

Structured 18-case train diagnostic cũ: baseline/candidate V2 F1 .538/.560; V3 .167/.944. Không dùng để tuyên bố improvement trên PDS-01 hay independent test.

## 5. Rule-only / NLI-only / Hybrid matched comparison

Trên **60 authored v3 engineering cases, semantic representation**, số tính lại từ [saved rows/logits](../experiments/remediation_matched_v3_01/result.json) và [consolidated replay](../experiments/final_engineering_comparison_20261202_02/result.json):

| Arm | Macro-F1 | Supported precision | Supported recall | False support rate | Review rate | Rule applicability |
|---|---:|---:|---:|---:|---:|---:|
| Original V0 | .166667 | NA (không S; scorer ghi 0) | 0/20 | 0/40 | 60/60 | 0/60 |
| Original V2 = Candidate NLI-only V2 | .375008 | 20/41 = 48.78% | 20/20 | 21/40 = 52.5% | 2/60 = 3.33% | NA |
| Original V3 | .166667 | NA (không S; scorer ghi 0) | 0/20 | 0/40 | 60/60 | 0/60 |
| **Remediated Rule-only V0** | **.870370** | **16/16 = 100%** | **16/20 = 80%** | **0/40 = 0%** | **28/60 = 46.67%** | **48/60 = 80%** |
| **Remediated Hybrid V3** | **.932660** | **20/20 = 100%** | **20/20 = 100%** | **0/40 = 0%** | **31/60 = 51.67%** | **48/60 = 80%** |

Confusion matrices (rows/reference, columns/predicted S/C/I): V0 `[16,0,4];[0,16,4];[0,0,20]`; Hybrid `[20,0,0];[0,16,4];[0,0,20]`. **0.933 là rounded authored engineering score, không phải independent test performance.** Rule applicability tính từ rule trace trên 60 cases, không phải coverage tổng quát. Review rate là cờ của từng arm trên tất cả cases, không phải tỷ lệ lỗi hay tỷ lệ Supported bị loại; Hybrid có 20 Supported non-review.

Đóng góp quan sát được của nhánh NLI/certificate: bốn natural supported cases đổi I→S; F1 +.062290, recall +20 điểm phần trăm, false support không đổi. Bốn fallback cần cả certificate/source proof lẫn NLI, nên **không thể quy toàn bộ lợi ích cho NLI reasoning**; chưa có ablation certificate-only riêng. Bảy source-bound contradictions có strong NLI disagreement thêm review, bốn fallback support bỏ review, net review tăng 28→31. Trên cohort v2 cũ, V0 và Hybrid đều F1 1.000; NLI không tăng classification, review 20→26. Negative result này được giữ nguyên.

Representation sensitivity trên v3 cohort:

| Representation | NLI-only F1 / false support | Hybrid F1 / S recall / review |
|---|---|---|
| Raw | .351 / 4/40 | .870 / 16/20 / 50/60 |
| Canonical JSON | .169 / 39/40 | .933 / 20/20 / 33/60 |
| Semantic | .375 / 21/40 | .933 / 20/20 / 31/60 |

### Matched remediation version 2 versus version 3

[Replay tool](../scripts/final_engineering_compare.py) dùng đúng archived claims, evidence, representations và actual logits; **0 new model inferences**, không tuning. V3 replay khớp archived decisions/review/reasons cho mọi row. Không so trực tiếp score khác cohort để suy ra improvement.

| Fixed population | Remediation v2 | Remediation v3 | Diễn giải |
|---|---|---|---|
| 60 cases cohort v2 cũ, semantic | F1 1.000; recall 20/20; review 26/60 | Như v2 | Không regression trên scope cũ |
| 48 common-schema cases từ cohort v3 | F1 .838095; recall 12/16; review 29/48 | F1 .915344; recall 16/16; review 25/48 | Matched shared interface; bốn bounded fallback support |
| 60 cases cohort v3, end-to-end interface routing | F1 .738095; recall 12/20; review 41/60 | F1 .932660; recall 20/20; review 31/60 | V2 schema từ chối 12 Outcome cases; route I/review được ghi rõ, không giả là model prediction |

Không thêm Outcome vào schema v2 để làm đẹp comparison. Không loại schema rejection khỏi báo cáo; bảng 48 là comparison bổ sung có denominator rõ.

### Bốn Contradicted cases abstain

| Case | Mâu thuẫn explicit source-bound | NLI semantic | Hybrid |
|---|---|---|---|
| CHECK-01-contradicted | Host khác | Supported (sai) | Insufficient + review |
| CHECK-06-contradicted | Event code khác | Supported (sai) | Insufficient + review |
| CHECK-11-contradicted | Timestamp khác | Supported (sai) | Insufficient + review |
| CHECK-16-contradicted | Field value khác | Supported (sai) | Insufficient + review |

Cả bốn là natural-text template. Rule direct interface NOT_APPLICABLE; fallback chỉ cấp Supported khi source certificate đầy đủ, không cấp Contradicted. Certificate không đạt support nên abstain, ngăn bốn false support của NLI nhưng mất contradiction recall (16/20). Không tuning rule/parser sau khi xem benchmark để sửa bốn cases này.

## 6. Actual-model incident summarization

| Incident | S1 | S2 retained | Reverified repairs | Final | Original V3 S trên cùng S1 | NLI truncation |
|---|---:|---:|---:|---:|---:|---:|
| S05 | 3 | 3 | 2 | 5 | 0 | 0 |
| S08 | 3 | 3 | 2 | 5 | 0 | 0 |
| S12 | 3 | 3 | 2 | 5 | 0 | 0 |

Nine certified-natural probes cũng Supported. Đây là actual local Qwen/NLI runs đã lưu ngày 01/12, được integrity-check lại, không tuyên bố inference mới ngày 02/12. Synthetic Outcome run giữ hai claims. Baseline mười incident lịch sử có zero final claims; generation contract khác, không phải matched full-pipeline causal comparison. Structured v2 lịch sử: 49 final claims/10 incidents cũng giữ nguyên.

## 7. Factual quality

[Review report](final-claim-quality-review-2026-12-02.md): 15/15 full observed-field source consistency; 15/15 valid/relevant citations; 6/6 repairs khớp nguồn; chín asserted timestamps khớp, sáu repairs không assert time; zero outcome assertion. Không có added prose inference trong text đã kiểm tra. Đây là local deterministic AI-authored assessment, không dùng verifier làm gold, không giả independent human review. Owner cần xem cả 15, ưu tiên sáu repairs và critical omissions. **CFR/UCR/CSA: NA.**

## 8. Latency, memory và resources

| Run | Wall s | Retrieval ms | NLI cold-load s | Point Python-tree RSS MiB | S0/S1 prompt tokens | S0/S1 output tokens |
|---|---:|---:|---:|---:|---|---|
| S05 | 76.516 | 155.085 | 13.904 | 760.207 | 607/711 | 445/397 |
| S08 | 73.635 | 281.518 | 12.750 | 773.887 | 579/677 | 416/406 |
| S12 | 75.166 | 14.696 | 13.036 | 753.379 | 820/733 | 446/395 |

Ba quan sát, median wall 75.166 s; không đủ cho khẳng định production p95. RSS là point observation, **không peak**, không gồm Ollama service/VRAM. Tổng prompt/output tokens 4,127/2,505. Không đo cost tài chính hoặc power. Benchmark v3 có 189 unique actual inferences gồm diagnostic probes: 12.467 s tổng score/token-count time, mean 65.96 ms, range 18.82–255.06 ms, không gồm load. Shared cache làm arm timers không phải latency comparison độc lập. Long-input probe 1,963→512 tokens mất decisive tail; hai-evidence entailment probe bị Neutral. Không suy ra memory fit cho VM 4/8/12 GB.

## 9. Demo và Splunk

[Hướng dẫn runnable](engineering-mvp-demo-2026-12-02.md) gồm setup, check manifest/archive, mở synthetic/private review, fresh-output actual inference, rollback và Splunk configuration/transport command. Review synthetic đã browser-check và mở evidence thành công. Private views được tạo/check tại custody; không đưa telemetry vào browser tool hoặc remote model.

Splunk adapter hiện là bounded HTTPS read-only search transport, test bằng fake transport trong suite. Không có live credentials/scope authorization trong phiên; live **NOT RUN**. Cần owner cấp read-only scope, custody/admission và bridge accepted live bundle vào runner trước full live E2E; không báo transport smoke là integration hoàn tất. Không trì hoãn internal engineering delivery vì live/research extension này.

## 10. Validation và packaging

- Full offline regression **603/603 PASS**, native exit 0, unittest 127.108 s / wrapper wall 131.988 s. [Log](../experiments/final_engineering_validation_20261202/regression.log), [execution receipt](../experiments/final_engineering_validation_20261202/regression.json).
- Năm source-assessment adversarial tests PASS. Editor diagnostics không lỗi trên comparison/review/test mới.
- [11 archive/release checks](../experiments/final_engineering_validation_20261202/artifact-checks.json) PASS: v2/v3 benchmarks, comparison replay, synthetic actual/review, release pins, W8 v17/package v6 và ba private review archives (gồm kiểm tra original actual archives).
- [Checkpoint inventory](engineering-delivery-checkpoint-2026-12-02.md) giữ lịch sử/uncommitted work; không stage/commit/push. Hash manifest là checkpoint engineering có thể review, không phải Git commit mới. Source tree ban đầu còn nhiều changes từ các phiên trước; không gom chúng vào commit mà chưa review.
- Lần replay đầu không khớp semantic renderer của cohort v2 nên cache lookup fail; đã dùng đúng archived renderer, replay thành công và giữ thư mục thử đầu rỗng. PowerShell inspection lỗi cú pháp đã chạy lại; manifest creation lần đầu thiếu thư mục configs đã tạo lại thành công. Không có model/rule fix hoặc benchmark tuning, không có unexplained test failure.

## 11. Limitations

Authored repeated templates, observed benchmark reuse và một lineage development group không chứng minh generalization. Narrow structured/certified-text scope; arbitrary prose và nhiều evidence vẫn hạn chế. NLI nhạy representation, bốn natural contradictions abstain. Rule-only có review rate thấp hơn; hybrid benefit chỉ thuộc bounded certificate branch. Source-only omission inventory chưa phải independent critical facts, hai repairs không chứng minh coverage. Analyst view read-only, không tự động operational approval. Không chạy fresh-machine install, live SIEM, load/concurrency study hoặc complete end-to-end peak-memory measurement trong phiên.

## 12. Công việc còn lại và kết luận scope

| Loại | Còn thiếu thực sự | Có chặn internal engineering delivery? |
|---|---|---|
| Owner review | Xem 15 claims, sáu repairs và completeness; xác nhận operational suitability | Không, nhưng chặn dùng operational tự động |
| Owner/release | Review mixed dirty tree, quyền public redistribution/D-039, staged diff trước Git commit/publication | Chặn public release; không chặn local handoff |
| Engineering có điều kiện | Live Splunk credentials/scope + custody/admission bridge → runner; full live demo | Không cho offline/accepted-data MVP |
| Optional engineering | Writable v3 analyst decision store, broader prose/multi-evidence handling, isolated Rule-only latency | Extension; không mở sprint trong phiên này |
| Research | Independent human claim/fact gold, lineage/split eligibility, independent Environment B, D-032/W7 pre-test lock, frozen matched RQ1/RQ2/RQ3, uncertainty/ablation | Chặn confirmatory research, không chặn engineering |

Development candidate đã chọn và pin, comparisons và negative results đã tổng hợp, claims có assessment đúng provenance, demo có thể mở/chạy, regression đã pass. Engineering MVP được bàn giao với phạm vi trên; **original confirmatory research vẫn chưa hoàn thành**.
