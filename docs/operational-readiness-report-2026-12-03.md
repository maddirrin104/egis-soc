# EGIS-SOC — Báo cáo pre-deployment operational readiness

**Khuyến nghị: NOT READY cho live Splunk / homelab pilot.** Local actual-model
integration đã hoạt động; chưa đủ bằng chứng chất lượng, live connectivity và
application exposure control để chuyển sang pilot. Không dùng D-047, AIT hoặc
scientific OOD làm blocker chung cho công việc vận hành này.

## A. Runtime architecture đã kiểm tra

- Entry point cũ: [FastAPI](../api/w8_fastapi.py), CLI
  [w8_fastapi_server](../api/w8_fastapi_server.py), [Streamlit](../dashboard/w8_streamlit.py).
  Chúng chỉ phục vụ demo synthetic, không mặc nhiên chạy V5/telemetry live.
- Đường mới, opt-in: [API operational](../api/operational_v1.py),
  [UI operational](../dashboard/operational_v1.py),
  [runtime](../src/egis_soc/operational_runtime.py).
- Admitted PDS-01 evidence: loader kiểm acceptance/hash, canonical v3 IDs, tenant/
  incident membership; [retriever](../src/egis_soc/pds01/development_runtime.py)
  tái sử dụng BM25; query cố định, tối đa3 event, không truy xuất xuyên incident.
- Qwen4B sinh JSON claims+citation_ids+uncertainties; mỗi claim là một **candidate**
  cần human kiểm atomicity. Không coi schema là chứng nhận atomicity/factuality.
- Scoped VerifierInput → rule/ModernBERT/V5 → operational S2-v1 giữ các claim
  predicted-supported để review → inventory source-field NOT_GOLD → tối đa2 add
  source-exact candidates → V5 reverification → S3-v1 → analyst assessment.
- Inventory không phải gold critical facts. Coverage heuristic chỉ chứng nhận
  một số exact predicates; prose chưa chứng nhận có thể bị đánh dấu unresolved,
  và repair có thể tạo câu lặp ý. Không tuyên bố prose completeness đã được sửa.
- [Splunk transport](../src/egis_soc/w8_splunk.py) tồn tại nhưng **chưa được nối**
  tới ingestion/source admission/runtime. Không đánh tráo live data thành synthetic.

## B. Verifier/model thực sự được dùng

- Runtime mới được khởi động với `--verifier v5-seh`, configuration revision3;
  V5-SEH frozen `V5-SEH-development-1`, ModernBERT native2048, compact, revision
  `de4ab7e77845098b7fab7f6ab9d370ddff27b19c`, FP32/eager/8Torch threads.
- Generation: `qwen3.5:4b-q4_K_M`, digest
  `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`.
  Config3: context16384/output1536, seed31/temperature0, timeout180s.
- V5 và Modern semantic-only trong cùng inference dùng **cùng bound request,
  checkpoint, compact representation, context cap và native argmax/abstention**.
  Không fit confidence/threshold; mandatory review, automatic admission=false.
- Rollback `historical-v3` đã thực sự nạp pinned DistilRoBERTa512 và chạy một
  synthetic request; semantic=S, hybrid=I (`MALFORMED_CLAIM` theo grammar cũ).
  Đây là kiểm tra đường rollback, không phải accuracy/superiority. Chọn verifier
  cũ trong pipeline mới khác với tái lập toàn bộ historical summarization experiment.
- Không có mock fallback. Unit tests dùng doubles có nhãn rõ;
  runtime smoke/API/UI dùng actual local models. Health chỉ báo selection,
  không báo model đã chạy nếu chưa có request.

## C. Các lỗi vận hành đã xử lý

1. V5 chưa được nối với FastAPI/Streamlit: bổ sung entrypoints riêng; giữ nguyên
   demo, historical S2/S3, release và V5 implementation.
2. Generation không hoàn tất trên S03/config1: FAIL giữ nguyên, không retry để
   thay kết quả. Bổ sung budget/usage/done_reason diagnostics và config2 riêng.
   Do lần FAIL không giữ done_reason, output exhaustion chỉ là giả thuyết.
   Một S03/config2 hoàn tất có904 output tokens, lớn hơn budget768 trước đó;
   đây là bằng chứng về nhu cầu budget của **lần mới**, không khôi phục được
   done_reason của lần FAIL.
3. Generator từng thấy tenant/source_ref nhưng semantic compact không thấy:
   smoke synthetic tạo claim provenance rồi V5 trả Contradicted. Config3 đưa
   generation về cùng factual view với compact, giữ citation sidecars/provenance
   gốc riêng. Không sửa verifier hay serializer frozen; không chứng minh đã loại
   toàn bộ false contradictions.
4. Probe RAM đầu tiên có thể thiếu runner con: sửa enumeration toàn cây Ollama;
   số RAM lần1 không được dùng nghiệm thu. PID churn/poll errors được báo rõ.
5. Scope/schema failures không trả demo thay thế; API single-flight, exclusive
   private archives/hash verification, analyst writes cần authenticated sessions.

## D. Actual results trước/sau — không trộn populations

| Run | Source / config | Kết quả | Wall time | RAM boundary worker+Ollama |
|---|---|---|---:|---:|
| Smoke01 | Authored synthetic / config1 | Completed;3claims, S=2/C=1 |44.216s|Không hợp lệ cho acceptance do probe thiếu runner|
| Smoke02 | Admitted exposed S03 / config1 | **FAILED**, incomplete generation |53.172s|4.51GiB observed|
| Smoke03 | Admitted exposed S03 / config2 | Completed;6claims, S=5/C=1; S2=5,S3=7;2repairs |105.375s|5.06GiB observed|
| Smoke04 | Authored synthetic / config3 | Completed;3claims,S=2/I=1; S2=2,S3=4;2repairs |65.768s|4.95GiB observed;2poll errors|
| HTTP/UI | Authored synthetic / config2 | Actual Qwen+V5 through Streamlit→HTTP→API; final report displayed |Không dùng làm pilot quantile|Không đo combined deployed RAM|

S/C/I trong bảng là **model verdict counts**, không phải ground-truth accuracy.
S2/S3 là matched forks trong từng run, không phải pooling giữa các config/run.
Smoke04 không phải cùng generated claims với Smoke01; giảm C không chứng minh
giảm true error. Synthetic source có thể được kiểm tra thủ công như diagnostic,
nhưng không tự tạo human labels/gold từ nhận xét của agent.

Historical Phase3-48 **không replay trong session này**: V5 F1 .822222, false
support0/32, false contradiction8/32=.25. Tám lỗi đã được archived audit chia
3negative/missing,1unobserved outcome,4causal, có temporal ambiguity cần human
adjudication. References AI-authored NOT_GOLD; FC proxy không đạt engineering
target .10, không phải kết quả fresh acceptance. Không tune V5/V6 từ48/Blind10.

**New operational development packet đã seal:**10/10 admitted incidents,10 actual
generation calls,48 naturally generated claim-evidence pairs,0failed incidents,
0human labels,0verifier predictions. S01/S02/S03/S05/S10/S12 mỗi incident6claims;
S06/S07/S08/S11 mỗi incident3claims. Không thêm claim để đạt60–100; đây chỉ là
feasibility target. **Không phải replay Phase3-48** dù số lượng48 trùng nhau.
Inputs/config/source snapshots được khóa trước call1, outputs/checkpoints đều
create-only, không xem model predictions để tạo nhãn.

[Worksheet private](../../../egis-w2-backup/pds01/development-experiments-v1/operational-blind-development-20261203-01-review.html)
có source-first critical facts rồi48 S/C/I items, exact spans, atomicity và
citation support. Browser QA:10sources/48claims, claim stage hidden initially,
0nonblank decisions/0source confirmations. Integrated file preview bị chặn vì
ngoài trusted folder; đã verify qua một hash-bound read-only loopback preview,
không copy telemetry vào repository hoặc upload dịch vụ ngoài. Không ghi bất kỳ
human judgment nào trong QA.

[Matched component runner](../scripts/operational_component_validation.py) đã có
reference/input/source-first gates, shared semantic inference và separate sealed
prediction/scoring phases; chưa chạy prediction/scoring do references0/48.
No new human benchmark score exists. Không gọi development packet này là frozen
operational validation hoặc independent scientific test. Freshness chỉ là sinh
claim ở lượt mới; source vẫn exposed PDS01_ALL, không đảm bảo mọi text đều khác
mọi archive lịch sử hoặc đủ cả8phenomena/class strata.

## E. Scientific validity và limitations

- Protocol engineering được khai báo trước fresh batch trong
  [quality protocol](./operational-quality-protocol-v1-2026-12-03.md), cùng hai
  revision notes [budget2](./operational-generation-budget-v2-2026-12-03.md) và
  [factual view3](./operational-generation-view-v3-2026-12-03.md).
- Ten-source PDS01_ALL vẫn là một lineage, đã dùng cho development; claims mới
  không làm các source trở thành độc lập/unexposed. Không ép class balance hoặc
  synthesize negatives. Thiếu class/stratum phải ghi NA/NOT COVERED.
- Chưa có frozen, unexposed, independently human-reviewed operational validation
  population hoặc separate calibration set. Không có independent accuracy,
  critical false-support clearance, calibrated confidence hay research superiority.
- Original RQ1 V3/V2, RQ2 historical S3/S2, gold/splits/thresholds/prompt fixtures/
  hypotheses và artifacts frozen giữ nguyên. D-047/EnvironmentB độc lập với
  local integration, không bị dùng làm lý do dừng runtime work.
- Raw telemetry và worksheet nằm ở existing protected private development root;
  không commit/publish hoặc tải lên dịch vụ ngoài. Không đổi credentials, ACL,
  Splunk/index/network/firewall/detection rules hay chạy attack simulation.

## F. Quality gate acceptance matrix

| Gate / target | Actual ở population đủ điều kiện | Status |
|---|---|---|
| Macro-F1>=.80 (preferred .85) |NA, chưa có completed human refs|BLOCKED|
| Supported precision>=.95 (.98); recall>=.80 (.90) |NA|BLOCKED|
| Contradicted/Insufficient recall>=.80 each |NA|BLOCKED|
| FS<=.05 (.02); FC<=.10 (.05) |NA fresh; historical NOT_GOLD FC8/32=.25 không đạt proxy|BLOCKED; historical warning|
| ID citation validity=1.00 |S03 smoke7/7 initial citations valid; không chứng minh support|PASS chỉ smoke, pilot NOT RUN|
| Cross-incident/tenant leakage=0 |New rejection tests PASS; pilot chưa chạy|PASS tests, pilot NOT RUN|
| Critical false support=0; new critical unsupported repairs=0 |Không có human criticality/support refs|BLOCKED|
| CFR>=.85,UCR<=.05,CSA>=.95,omission<=.15 |NA; operational inventory không phải gold|BLOCKED|
| Repair iterations<=2 |2 tại các completed smoke|PASS smoke|
| p50<=60s,p95<=120s |Chưa có declared20-incident pilot; cold smoke44–105s|NOT RUN|
| Combined deployed app/models RAM<=12GiB |Worker+Ollama observed4.51–5.06GiB; API/UI siblings excluded|NOT RUN full boundary|
| Zero crashes/invalid schemas/scope failures in pilot |Có generation FAIL ở smoke02; fail-closed, không che giấu|NOT RUN pilot; smoke failure retained|
| API/UI/Ollama not exposed to attacker |API/UI127.0.0.1; existing Ollama:::11434|PARTIAL / binding unresolved|
| TCP/TLS/auth/search preflight |TCP timeout; remaining stages NOT RUN|FAIL / BLOCKED|

Không suy ra PASS tổng thể từ regression tests hoặc một incident thành công.

## G. Splunk connectivity

[Receipt](../experiments/operational-splunk-preflight-20261203-01.json):
`192.168.1.101:8089` TCP timeout5s; TLS NOT RUN; token/CA env chưa được cấu hình;
authentication, effective read-only permissions, permitted indexes/sourcetypes,
alerts, Windows/Sysmon/network coverage và search NOT RUN. Không tắt TLS.

## H. Actual deployment commands

[Deployment guide](./operational-deployment-v1-2026-12-03.md) chứa các lệnh đã đối
chiếu source: activate/direct interpreter, private environment, Ollama/catalog,
ModernBERT/source pins, FastAPI/Streamlit loopback, runtime health, explicit verifier
selection, authenticated assessment và rollback. Không có invented live-ingestion
endpoint hoặc credential CLI. Existing task tool trả `No invocation context`;
đã dùng persistent terminal với cùng lệnh.

## I. Live end-to-end results

**NOT RUN.** Chưa qua TCP, scoped source/alert/time/index/sourcetype/CA/token,
live normalization/admission hoặc human quality gates. Không tự thay scope bằng
PDS/synthetic, không khẳng định một smoke là production readiness/OOD validation.

## J. Công việc thực sự còn thiếu

1. Hoàn thành source-first facts và blind S/C/I batch bằng reviewer thực; validate/
   hash references rồi mới chạy matched three-arm scoring, giữ failure denominators.
2. Human đánh giá matched S2/S3 original/final claims, citation support, independently
   annotated critical facts và repaired claims; CFR/UCR/CSA hiện NA.
3. Fresh unexposed operational validation/calibration populations nếu cần đánh giá
   generalization/optimization; không sửa frozen V5 từ dữ liệu đã expose.
4. Khôi phục đường quản trị Splunk từ host hiện tại; trusted TLS, read-only token
   và scope incident cụ thể. Chỉ sau đó kiểm rights/telemetry, thêm đúng normalization/
   provenance/identity/source adapter cho export thực, test scope trước live inference.
5. Xử lý existing Ollama wildcard binding. Chưa restart shared daemon khi chưa có
   xác nhận vì có thể ngắt phiên khác. New API/UI không mở LAN.
6. Controlled pilot với tất cả attempts, stage latency/p50/p95 và full application+
   model RAM boundary, reviewer thực; automatic admission vẫn DISABLED.

## K. Final recommendation

**NOT READY cho live homelab pilot.** Đã có local actual-model runtime tích hợp V5,
rollback, fail-closed model/schema/scope handling và review tooling. Chất lượng
thực tế và pilot readiness vẫn chưa được chứng minh; không che giấu negative
results hoặc thay thế human judgments. Scientific confirmatory evaluation là
workstream riêng, không cản việc tiếp tục các bước operational cụ thể trên.

## Verification receipts và phạm vi Git

- Final offline regression: `python -m unittest discover -s tests -q`, **748/748
  PASS**,110.468s,native exit0. Exact interpreter/environment trong deployment guide.
  Trước đó743/743 PASS và19focused PASS; không cộng thành số test độc lập.
- `scripts/check_engineering_release.py`:158pins PASS; candidate lock `--verify`:
  173sources + model/tokenizer/archives PASS. Editor Problems trên các implementation
  và test paths mới trống. Context/whitespace checks được ghi trong receipt cuối.
- Private run manifests giữ source/config hashes; từ smoke04 và fresh batch có
  source-byte snapshots. Early smoke01–03 chỉ có source hashes, không có full source
  snapshots; không khẳng định chúng tái lập bit-identical mọi phiên bản runtime cũ.
- HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`, branch
  `agents/egis-soc-phase-4-v5-validation-and-ood`. Original main vẫn382 status paths;
  không stage/commit/reset/clean/stash/checkout/merge/push. Existing inherited edits
  được giữ nguyên; frozen research/release files không bị sửa bởi task này.
