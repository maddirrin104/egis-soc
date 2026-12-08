# EGIS SOC research report and closure assessment

**Status: DEVELOPMENT / PREVIEW. Engineering smoke verified; scientific completion,
final selection and operational acceptance NOT READY.** Ngày 05/12/2026.

**Final Engineering Closure update:** current full regression **893 collected /
893 passed**,0failed/errors/skipped/expected failures. Additive synthetic JSON
import/API/UI preview dùng frozen V6 Structured theo provisional demo permission;
không final-select model. Ba actual extracted HTTP runs mới48,7383/25,6848/22,4803s,
peak sampled controller+API/UI-server+Ollama RSS5.869GB; không p95/physical RAM proof.
Xem [validation/security/resource report](engineering-preview-validation-2026-12-05.md)
và [installation guide](engineering-preview-installation-2026-12-05.md). Engineering
scoped demo verified, clean offline dependency install chưa đạt; scientific/operational
acceptance vẫn chưa hoàn thành. Native export/source loops DEFERRED theo current owner.

## 1. Introduction

EGIS-SOC hỗ trợ analyst viết báo cáo từ incident bundle đã được triage. Hệ thống
truy xuất evidence trong cùng incident/tenant, sinh draft, kiểm tra factual claims,
phát hiện thiếu thông tin và repair có giới hạn. Incident detection từ luồng chưa
phân loại, autonomous remediation và production SOC deployment không thuộc phạm vi.

Kết quả quan trọng của phiên đóng dự án là chạy được **Qwen thật → ModernBERT/V6 →
S2/S3 report**, kể cả từ source-only RC giải nén. Điều đó giải quyết blocker thực thi
generator trước đây, nhưng không tạo bằng chứng chất lượng trên dữ liệu độc lập.

## 2. Related Work

[Literature matrix v0.4](literature-matrix.md) ghi nguồn, full-text locators và giới
hạn của các công trình liên quan. Kramer và cộng sự, *Integrating Large Language
Models into Security Incident Response* ([USENIX SOUPS 2025](https://www.usenix.org/conference/soups2025/presentation/kramer)),
nghiên cứu hỗ trợ tổng hợp incident và rủi ro omission/factuality; số liệu của tác giả
không phải kết quả EGIS-SOC. Các hướng Cognitive SOC, evidence-backed narratives và
retrieval/attribution trong matrix là tiền lệ cần đối chiếu, không phải baseline
đã được thực nghiệm lại trong dự án này.

EGIS-SOC không tuyên bố RAG/citations tự thân là novelty. So sánh công bằng cần
đối chứng verifier trên cùng evidence và nguồn facts đánh giá độc lập với generator.

## 3. Research Gap

Ba vấn đề cần kiểm nghiệm là: citation hợp lệ không đồng nghĩa support đầy đủ;
lọc claims sai không đảm bảo bao phủ critical facts; và thay entity không chứng minh
generalization sang môi trường telemetry độc lập. C1–C3 trong
[protocol](research-protocol.md) vẫn là đóng góp được đề xuất kiểm nghiệm, chưa phải
ba kết luận đã chứng minh.

## 4. Methodology

Chỉ có ba labels `supported`, `contradicted`, `insufficient`. Thiếu evidence không
phải contradiction. Atomic claims giữ nguyên entity/time/modality; compound parents
không được tự chia rồi kế thừa nhãn để tăng denominator. Review-routing là cờ riêng.

Operational fact inventory lấy từ source fields để định hướng repair, **không phải
gold critical facts**. Gold facts phải source-first, human-reviewed và độc lập với
draft. S2/S3 formal dùng cùng archived S2 fork; S3 mới được omission/repair, tối đa
hai lượt và re-verify mọi claim thêm/sửa. Quy tắc annotation và metric nằm trong
[guideline](annotation-guidelines.md) và [protocol](research-protocol.md), không sửa
trong phiên này.

## 5. System Architecture

### Evidence verification và omission-aware repair

Verifier làm việc trên exact cited incident/tenant evidence. Rule applicability là
khả năng kiểm tra typed source observations; NLI scores không phải calibrated factual
probabilities, và citation validity được kiểm riêng khỏi support. Claim thiếu support
hoặc có ambiguity vẫn routed review; không suy contradiction từ missing evidence.
Natural adapter trả atomization/compound diagnostics, không tự tạo human gold labels.

Operational inventory chỉ được xây từ permitted source evidence; S3 chọn tối đa hai
repair candidates rồi chạy lại cùng verifier trên exact citations. Evaluation facts
phải source-first, lưu riêng và không truy cập từ inference. New synthetic API/CLI
runs chứng minh bounded execution/recheck, không thay thế reference-based CFR/UCR/CSA.

```mermaid
flowchart LR
    A[Already triaged bundle] --> B[Normalization and provenance]
    B --> C[Incident and tenant scoped retrieval]
    C --> D[Pinned Qwen draft]
    D --> E[Claim parsing and atomicity diagnostics]
    E --> F[V6 rules plus ModernBERT]
    F --> G[S2 retained claims]
    C --> H[Source only operational inventory]
    G --> I[Omission priority]
    H --> I
    I --> J[Bounded repair and re verification]
    J --> K[S3 report with citations and warnings]
    K --> L[Pending genuine analyst review]
```

[Offline runtime](../src/egis_soc/offline_v6.py),
[API](../api/offline_v6.py) và [UI](../dashboard/offline_v6.py) là opt-in development
surfaces. Frozen V5 và năm source V6 đã khóa không đổi. Synthetic smoke dùng fixture
**đã ở dạng normalized**, nên không kiểm nghiệm raw Windows/SIEM ingestion ở lượt
này; ingestion có các validation trước đó riêng. Atomicity diagnostics có trong
report, nhưng không có human segmentation/adjudication mới.

## 6. Dataset and Annotation

| Population | Vai trò và trạng thái |
|---|---|
|Operational48|48 exposed parent claims, AI references 38 S / 2 C / 8 I; known-case diagnostic, không phải fresh atomic gold|
|Historical RQ2 ten forks|10 archived S2 states; AI criticality/coverage proxies, không phải full fresh V6 generalization|
|Synthetic E2E|Một fixture / một evidence event; historical3 + new3 HTTP profile + finalZIP CLI1; không phải7 independent incidents|
|SOCBED|HOLD; 0 qualified fresh incidents/components; giữ exclusions/quarantine|
|BOTSv3|Acquired335251397bytes/MD5+SHA PASS;qualification HOLD0/0;native export DEFERRED, không new evaluation population|
|64-item packet|Giữ nguyên AI-assisted nonblind proposals; genuine new human judgments 0|
|AIT-B / Windows-APT reserved|Không mở payload, scenario mappings hoặc reserved labels|

**SOCBED final bounded verdict: HOLD.** Với đúng revision
`c264060f0e65ea69c2d891525ae835a543f851ca`, publisher mô tả 10 iterations × hai hosts ×
hai logging configurations, không chứng minh 40 independent components.
Phiên này chỉ kiểm tra metadata stdout của `host1_bestpractice` iteration 01
(424 dòng; 0 UUID-shaped strings, 0 explicit-timezone ISO timestamps), tái sử dụng
attackconsole metadata đã có (18/06/2021, 14:48:50–15:09:50, offset +02:00).
Đó là activity log range, **không phải actual export window/incident boundary**.
Regex counts không chứng minh mọi run receipt đều không tồn tại.

Chưa có actual run-to-sensor/export receipt, actual window gắn run, reviewed
incident/scenario/tenant membership, clock alignment, privacy disposition và
whole-lineage role/ancestry/D-overlap disposition. Không dựng boundary từ filename,
iteration, template hay trừ thời gian tùy ý. Giữ 948 field-conflict quarantine và
2.413 credential-like flags theo audit cũ; không chạy lại 422.649-event scan.

[Publisher README](https://github.com/fkie-cad/socbed-eval-acsac-2021/blob/c264060f0e65ea69c2d891525ae835a543f851ca/README.md)
là provenance phương pháp, không thay thế receipt của một run. Dừng lặp audit;
chỉ reopen qualification khi có chứng cứ mới. Source-use grant cũ vẫn hiệu lực
trong phạm vi đã cấp, không yêu cầu lại grant đó.

BOTSv3 acquisition đã hoàn tất dưới explicit source/privacy grant; SHA-256
`734b7af174347a1c0bda8bec4ed5d2e073c6075d98ff07cafac55c75b5153df1`.
[Actual qualification report](botsv3-acquired-targeted-qualification-2026-12-05.md)
giữ source-triaged membership/original-run/sensor/tenant/clock/privacy/exposure gaps.
107sourcetypes và1.078boundedXML previews không phải qualified incidents. Không lặp
mechanical audits; acquisition/native export/source qualification hiện DEFERRED/HOLD,
không áp dụng proposed analyst-constructed study amendment.

## 7. Experimental Design

Formal RQ1 giữ V3 vs V2 cùng NLI/evidence; RQ2 giữ S3 vs S2 cùng incidents/fork;
RQ3 cần independent Environment B. Method/splits/prompts/thresholds phải lock trước
final evaluation theo protocol. Không truy cập reserved B để chọn candidate.

Fresh development plan so sánh frozen V5, V6 Compact, V6 Structured, matched rules,
matched NLI và hybrid trên cùng unused qualified natural atomic population và
permitted evidence. Đóng population trước predictions; source-first facts,
AI suggestions, human decisions và label-free predictions tách riêng.

Phiên này **không chạy lại known-case inference**. Ba smoke mới dùng đúng pinned
Qwen config (context 16.384, output cap 1.536, timeout 180s) và ModernBERT revision
`de4ab7e77845098b7fab7f6ab9d370ddff27b19c`, cap 2.048. Hai execution từ extracted RC
dùng source và dependency environment hiện có. Ba draft hashes khớp nhau.

## 8. Known-case Results

Các số dưới được đọc từ [saved V6 results](../experiments/v6-dev-results-20261205-01.json),
không phải experiments mới của phiên đóng dự án.

| Verifier | AI Macro-F1 | Supported precision / recall | Contradicted recall | Insufficient recall | AI FSR / FCR |
|---|---:|---|---|---|---|
|Frozen V5|0.428692|35/41; 35/38|0/2|3/8|6/10; 0/46|
|V6 Compact|0.975948|37/37; 37/38|2/2|8/8|0/10; 0/46|
|V6 Structured|1.000000|38/38; 38/38|2/2|8/8|0/10; 0/46|

Rule applicability/grammar coverage từ 0/48 lên 44/48; 46 extracted atoms lưu riêng
**UNSCORED**. Mandatory policy review 48/48, không diễn giải thành native NLI
abstention. Chỉ hai AI contradiction parents; không đủ chứng minh safety/generalization.

Historical replay: AI-CFR 22/30 → 30/30, recovered 8/8; 20/20 repairs reverified,
S3 AI-UCR 0/50, AI-CSA 50/50 và introduced unsupported proxy 0. Đây là exact ten
historical forks, không phải full fresh V6 RQ2. Formal CFR/UCR/CSA vẫn **NA**.

## 9. Ablation Study

| Matched exposed-parent arm | AI Macro-F1 |
|---|---:|
|NLI compact / adapter compact / frozen V5|0.428692|
|Rules compact / full compact|0.975948|
|NLI structured|0.477661|
|Rules structured / full structured|1.000000|

New rules là nguồn gain quan sát trên batch; không chứng minh fusion có incremental
gain độc lập khi rules và full cùng predictions. Không tune tiếp trên batch này
rồi gọi là xác nhận. Full per-class precision/recall/F1 và confusion matrices nằm
trong [machine-readable tables](figures/final-closure-20261205-02/tables.json).

![Known-case AI descriptive ablation](figures/final-closure-20261205-02/known-case-ablation.png)

## 10. Fresh Evaluation Results

**NOT RUN:** qualified unused development incidents/components = 0; genuine new
human judgments = 0. Không tính Macro-F1, class metrics, FSR/FCR, CFR/UCR/CSA hoặc
confidence bounds cho population chưa tồn tại. Không dùng known-case results hoặc
synthetic smoke để promote V6 Structured. **Final candidate NOT SELECTED.**

Giữ operational gates hiện có: Macro-F1 ≥ .80; Supported precision ≥ .95;
recall từng S/C/I ≥ .80; FSR(C+I) ≤ .05; FCR(S+I) ≤ .10; citations = 1;
cross-scope leakage = 0; observed critical false support trên acceptance = 0.
Undefined/NA không phải PASS. Formal protocol confidence gates vẫn áp dụng riêng.

## 11. Resource and Security Evaluation

### Latest engineering preview experiment

Ba Structured runs mới từ extracted API dùng cùng declared normalized synthetic
JSON input và frozen models:3Qwen +15ModernBERT,6/6repairs reverified,0inference errors/
timeouts. Each244prompt+128outputtokens. First/newAPIworker48,7383s; hai repeated same-worker
cache-warm runs25,6848s và22,4803s. Qwen-stage22,4380/19,4706/16,6064s;
model-load/integrity24,7946/4,9477/4,5925s. Source retrieval/rule/adaptation/repair
timings và NLI latency_ns giữ trong actual archives. Không thay policy giữa runs.

Sample50ms cover controller +ownedAPI/UI-server children +Ollama trees; max5.868.990.464
bytes summedRSS, không unique physical deployment RAM, browser/OS/VM/VRAM không nằm
trong scope. UI ban đầu idle; host33.460GBRAM, không phải target4/8/12GB. Các target
topologies và full-resident-warm vẫn NOTMEASURED; không p95 từ3observations.

893/893 full current regression PASS; actual Host/Origin/HOLD source/real-input/path/
busy negative checks PASS. Browser mở saved actual report/evidence không gọi thêm model.
Default review mutations disabled; synthetic auth tests không tạo real judgments.
New clean venv thiếu FastAPI, verified offline wheelhouse chưa có; clean-install/
portable proof chưa đạt. [Detailed engineering evidence](engineering-preview-validation-2026-12-05.md)
phân biệt actual observations với doubles, historical scores và limits.

### Historical first actual model pipeline (preserved, not rerun)

| Lượt | Nơi chạy | Total s | Qwen s | Integrity/import/NLI load s | Verify s | Repair/reverify s | Sampled peak RSS GB |
|---|---|---:|---:|---:|---:|---:|---:|
|Compact cold|Workspace|63.929|24.199|37.982|1.104|0.572|5.415|
|Compact cache-warm|Extracted RC|42.383|14.879|26.047|0.915|0.476|5.430|
|Structured cache-warm|Extracted RC|42.531|14.032|26.599|1.104|0.722|5.424|

RSS GB dùng 10^9 bytes. Boundary là worker tree + observed Ollama roots/descendants,
không gồm API/UI sibling processes, OS/VM, VRAM/shared iGPU allocations đầy đủ.
Mỗi lượt có hai process-poll errors do biến động process; sampled peak là quan sát,
không phải exact instantaneous peak hay RAM toàn deployment. Tần suất 50ms là target,
không phải bảo đảm độ phân giải thực tế. Không suy ra đạt thiết bị 4–12GB.

![Observed stage latency](figures/final-closure-20261205-02/actual-stage-latency.png)

Mỗi lượt Qwen 244 prompt + 128 output tokens; tổng phiên 732 + 384 generation tokens.
15 actual ModernBERT semantic calls, gồm 6 repair reverifications. Không cộng NLI
input tokens vào token generation; detailed NLI diagnostics giữ trong private reports.
Đây là một quan sát mỗi condition, **không p50/p95**. `keep_alive="0"` unloads Qwen
sau mỗi request: cache-warm vẫn khởi tạo model/new worker, **không resident-model
warm-start**. Không thay policy chỉ để đưa latency đẹp hơn vào báo cáo.

| Lượt | Generated / S2 / final S3 claims | Reverified repairs |
|---|---|---|
|Compact cold|3 / 2 / 4|2/2|
|Compact extracted|3 / 2 / 4|2/2|
|Structured extracted|3 / 1 / 3|2/2|

Ba drafts giống nhau. Claim về logon type/network authentication bị route
`insufficient`; Structured còn không retain claim về user mà Compact retain.
Đó là khác biệt cần human review, không phải nhãn lỗi đã xác nhận. Final reports
và citations đã lưu; **analyst review PENDING**, không tạo approval hoặc giả timestamps.

### Qwen diagnosis and security

Lần cũ thất bại tại `/api/tags`, trước generation, với
`GenerationFailure: LOCAL_BACKEND_UNAVAILABLE`; backend che nested transport error,
nên không thể kết luận lịch sử là refused connection, timeout hay resource exhaustion.
Hiện API `http://127.0.0.1:11434` trả 200, Ollama **0.40.2** có đúng
`qwen3.5:4b-q4_K_M`, **Q4_K_M**, digest
`d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`.
Không model missing/config digest mismatch hoặc timeout/OOM trong ba lượt mới.
Log ghi server start 11:47:45 +07:00; phiên này không start/restart service.

Ollama 0.40 manifest local có wrapper runner/format SHA khác API digest. API digest
trỏ original-manifest blob trong wrapper; đã verify SHA-256 của config và toàn bộ
layer blobs, bao gồm weights/projector/original manifest. Không sửa digest config.
Snapshot bổ sung giữ cả hai identity. HF model/tokenizer pins vẫn từ frozen V5 lock.

Server hiện listen `[::]:11434`, config host `0.0.0.0` và origins `*`; LAN/firewall
reachability **chưa đo**. Loopback URL phía client không chứng minh server loopback-only.
Owner cần giới hạn binding/origins và kiểm tra host firewall trước homelab; không
đổi Defender, credential, service config hoặc kết nối SIEM trong phiên này.

**PASS tại historical closure:** ba actual smokes; 335 extracted pins; 173 V5 pins; 158 release pins;
`pip check`; report/figure consistency checks; IDE Problems cho script mới không lỗi.
**Older historical PASS:** 853/853 full regression, 20 focused, HTTP6/AppTest2;
full suite mới893/893 được báo ở đầu mục này, không cộng các counts lại.
**NOT RUN ở historical closure:** clean dependency reinstall, browser visual QA/API deployment load,
resident-warm/p95, combined full-deployment RAM và genuine analyst approval.

## 12. Discussion

Engineering đã vượt qua lỗi generator unavailable mà không mock hoặc thay model.
Current engineering closure còn bổ sung synthetic JSON import/export, saved-run
reopen và integration không cần PDS custody cho synthetic API route. Đây là scoped
software readiness; không mở real-source admission hoặc analyst/source approval giả.
Extracted execution chứng minh RC có thể chạy bằng môi trường/archives đã có trên
cùng host, mạnh hơn import-only verification trước đây; không chứng minh portable
installation trên máy sạch. Chênh lệch Compact/Structured trên cùng natural generated
draft là lý do giữ selection mở, không phải căn cứ mở V7/training mới.

SOCBED blocker hiện là bằng chứng qualification và review, không phải thiếu thêm
một vòng full overlap scan. BOTSv3 là phương án chuẩn bị, chưa phải dataset được
admit. Annotation first12 có thể giảm backlog development, nhưng không tự biến
Operational48 thành independent fresh acceptance population.

## 13. Threats to Validity

Known-case exposure và remediation trên cùng 48 parents gây risk overfitting; AI
labels không độc lập và compound claims làm estimand khác primary atomic draft
pairs. Các repetitions/SOCBED snapshots có thể chung template ancestry. Scenario
labels không phải S/C/I gold. Source-field inventory có circularity khi dùng làm
coverage reference, nên chỉ là operational proxy. Class C rất nhỏ; descriptive
Wilson intervals không phải incident-cluster confirmatory confidence bounds.

Latency chịu OS cache, host contention, backend runner và import/integrity overhead;
cache-warm condition còn confounded với execution root. Ba runs một fixture không
ước lượng production throughput, analyst effort hay cross-environment robustness.
Corpus rights, privacy, custody và reviewer identity không được chứng minh chỉ bằng
JSON có trường `human_reviewed` hoặc source license.

## 14. Limitations

Formal RQ1/RQ2/RQ3 chưa hoàn tất; genuine fresh gold, independent acceptance và model
selection còn thiếu. Raw ingestion → normalization và analyst approval không được
thực thi trong smoke normalized fixture mới. Chưa có clean-install/portable proof,
deployment p95/unique physical full memory, live-Splunk execution hoặc production acceptance.
Sampled API/UI-server/controller/Ollama RSS và actual browser read workflow đã được
đo/test trong engineering closure, không phải complete deployment certification.
Code pinning còn phụ thuộc existing caches/private archive paths; dependency version
inventory không thay thế verified offline wheelhouse hoặc hermetic installed-code lock.

Original V6 freeze chỉ khóa năm candidate sources và V5 lock. Bản
[supplement](../experiments/v6-development-freeze-supplement-20261205-02.json)
thêm 433 source/config/evaluation pins, model/tokenizer/weight references, Qwen blob
proofs và environment inventory; **không overwrite frozen artifacts, không final
selected-model freeze**. Config methodology được nhắc tên `configs/experiments.yaml`
chưa tồn tại trong worktree; không tự tạo một protocol/config lock giả.

## 15. Conclusion

Offline actual-model execution và extracted same-host RC đã được xác nhận.
Versioned Structured engineering preview có full current regression và bounded actual
API/UI/resource evidence; installation guide, prospective collection/pilot contract và
closure matrix đã chuẩn bị. Đây là software/report draft completion trong scope D-038/
D-043, không final scientific model selection hoặc owner operational acceptance.
Scientific completion, final candidate, operational acceptance và homelab integration
vẫn chưa đủ điều kiện. Không có kết quả dương nào được bịa để đóng gates.

Đi tiếp theo chuỗi tối thiểu: qualified unused component + genuine annotation →
fresh matched selection → final freeze → disjoint independent acceptance → deployment
resource/security/installation checks → owner-authorized read-only homelab integration.
Không mở thêm model development hoặc training khi chưa có fresh residual-error evidence.
Current owner đã DEFER dataset/native-export/qualification loops; software prototype
và report có thể được review trong scope engineering hiện tại, không đợi tạo thêm
dataset hoặc hạ các research gates. [Prospective pilot plan](pre-homelab-pilot-and-collection-2026-12-05.md)
chỉ là preparation, chưa chạy scenario/attack hoặc kết nối live SIEM.

Xem [closure checklist](project-closure-checklist-2026-12-05.md),
[reproduction/deployment guide](offline-v6-reproduction-and-deployment-2026-12-05.md),
[actual receipts](../experiments/final-closure-results-20261205-02.json) và
[validation receipt](../experiments/final-closure-validation-20261205-01.json).
