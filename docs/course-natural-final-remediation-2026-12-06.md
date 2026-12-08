# EGIS-SOC — Kết quả remediation và homelab readiness, 06-12-2026

**Ollama readiness PASS · RQ1/RQ2 course evaluation đã chạy thật ·
MODEL_QUALITY_TARGET_NOT_MET · READY_FOR_AUTHORIZED_HOMELAB_INTEGRATION
(review-only) · Live Splunk NOT RUN · RQ3 DEFERRED.**

## A. Checkpoint và phạm vi

Tiếp tục tại worktree Phase 4, branch
`agents/egis-soc-phase-4-v5-validation-and-ood`, HEAD
`0228669522df4eb2197a1bd982f9fa5e519d7986`. Đã dùng lại cả 20 attempts
của batch đang chạy, sau khi xác minh manifest và 83 members. Không phát lại
request đã chạy, không retry output bất lợi. Run smoke course trước đó cũng
được dùng lại: đúng một Qwen call, ba claims parse, ba kết quả D03+R2 chỉ là
hypotheses. Không đổi corpus 50 bundles, 1.335 train pairs, checkpoint training,
frozen split, reference lịch sử, thresholds hoặc metric definitions. Không
mở Environment B, sealed test/OOD, không kết nối live SIEM.

Cohort mới: 8 SOCBED (runs 03/05 của bốn host/logging configurations) và
2 PDS-01 (S03/S12), 10 trên 50 bundles. Hai lineage đều đã phơi nhiễm.
Không gọi claims mới là independent test. 66 source-only annotations được
Codex ghi trước candidate scoring, với rationale, cited anchors, scope, thời
gian và coverage keys; `AI_AGENT / AI_ASSISTED_REFERENCE / OWNER_DELEGATED /
NOT_GOLD`. Compound claims được đánh giá toàn bộ. Verifier predictions
không dùng để gán reference. Extension grammar dùng review cases 01–05;
cases 06–10 chỉ giữ lại cho kiểm tra **claim-level trong lineage đã
phơi nhiễm**, không phải untouched test.

## B. Actual runtime

| Chỉ số | Quan sát |
|---|---:|
| Ollama listener | `127.0.0.1:11434`, một PID |
| Readiness chính thức | PASS: loopback/executable/account, digest, source locks và D03 model load |
| Batch S0* và S1 | 20 attempted / 20 actual archived responses / 20 parsed |
| Failed / chưa chạy / gọi lại | 0 / 0 / 0 |
| Natural claims | S0*: 30 (18 S, 0 C, 12 I); S1: 36 (21 S, 0 C, 15 I) |
| Qwen batch | 13.837 input / 10.117 output tokens; tổng thời gian requests 676,8 s |
| Qwen latency p50/p95 | 32,73 / 53,31 s |
| Peak sampled worker + Ollama | 5,08 GiB batch; 6,02 GiB smoke course |
| Scoring nhẹ hơn Qwen | 1,56 GiB sampled peak; không gọi Qwen lại |

Executable local có Authenticode **Valid**, publisher Ollama Inc.; executable
digest  `9eaec399fd941073f8ddfbd56e0447f77fca5c006b26b8b1874a7fb12719b2a0`.
Đối chiếu account của owner trên cùng host dùng cho development; không phải
attestation của release/service account trên target. Guard hiện hữu đã dùng
no proxy/no redirect và check PID/process lifetime quanh requests. Không thử
reachability từ segment khác. Tag Qwen đã pin, context 16.384 / output cap
1.536, top-3, seed 31, temperature 0. RSS là mẫu quan sát worker và Ollama,
không gồm toàn OS/VM hay API/UI bên ngoài, không phải deployed peak.

## C. RQ1 — natural end-to-end, matched actual inference

36/36 claims S1 nhận đúng một actual distilRoBERTa forward được chia sẻ
V2/V3: cùng checkpoint/tokenizer, claim, ordered cited records, serializer,
context và thresholds. Không truncation, không technical failure. V1 và
các engineering arms dùng actual local heads/encoder. Không ghép exposed-20,
exposed-150 hoặc authored-200 vào kết quả này.

| Arm | Accuracy | Macro-F1 3 nhãn | F1 nhãn có reference (S/I) | S precision | S recall | FSR | I→C |
|---|---:|---:|---:|---:|---:|---:|---:|
| V0 course rules | 61,1% | NA | .591 | 100% | 33,3% | 0/15 | 0 |
| V1 D03 TF-IDF/LR | 58,3% | .259 | .389 | 63,6% | 100% | 12/15 | 3 |
| V2 NLI | 41,7% | .279 | .418 | 57,1% | 19,0% | 3/15 | 1 |
| V3 course | 61,1% | NA | .591 | 100% | 33,3% | 0/15 | 0 |
| V3 initial (bỏ extension) | 41,7% | NA | .294 | NA | 0% | 0/15 | 0 |
| Released V3 | 41,7% | NA | .294 | NA | 0% | 0/15 | 0 |
| D03+R2 | 63,9% | .431 | .647 | 78,3% | 85,7% | 5/15 | 5 |
| Structured+R2 | 50,0% | NA | .438 | 55,6% | 71,4% | 12/15 | 0 |
| Expanded CLS/LR | 61,1% | .400 | .600 | 75,0% | 85,7% | 6/15 | 5 |

Không có reference C tự nhiên; C recall luôn NA. Macro-F1 ba nhãn NA khi
cả reference lẫn output không có C. Giá trị có số ở những arm dự đoán C
là quy ước metric hiện hữu (F1_C=0), không có nghĩa cohort kiểm được
Contradicted recall. V3 S precision 7/7, S recall 7/21, F1_S=.500;
I precision 15/29, I recall 15/15, F1_I=.682. V3 route review 36/36, chỉ
7/36 decisive, 29/36 unresolved; NLI latency gồm pair/logic p50 130,6 ms,
p95 191,5 ms.

Confusion matrices, hàng S/C/I, cột S/C/I/FAILED:

- V2: `[[4,3,14,0],[0,0,0,0],[3,1,11,0]]`.
- Released V3: `[[0,0,21,0],[0,0,0,0],[0,0,15,0]]`.
- V3 course / V0: `[[7,0,14,0],[0,0,0,0],[0,0,15,0]]`.
- D03+R2: `[[18,2,1,0],[0,0,0,0],[5,5,5,0]]`.

| Population | S/C/I | V2 accuracy | V3 accuracy | D03+R2 accuracy | V3 S recall |
|---|---:|---:|---:|---:|---:|
| SOCBED Windows | 0/0/12 | 75,0% | 100% | 33,3% | NA |
| SOCBED network | 18/0/0 | 22,2% | 38,9% | 88,9% | 7/18 |
| PDS-01 | 3/0/3 | 33,3% | 50,0% | 50,0% | 0/3 |
| Cases 06–10, không dùng cho extension | 12/0/6 | 50,0% | 33,3% | 77,8% | 0/12 |

**H1:** lợi ích mô tả khi gộp cohort (+19,4 điểm % accuracy, −3 false
supports) không lặp lại trên subset 06–10; không đủ để kết luận giả thuyết.
V0 và V3 cho **cùng verdict 36/36**. NLI đóng góp dấu hiệu disagreement và
trace review, không tạo cải thiện phân loại trong fusion này. Để tách lỗi:
bỏ extension trả lại 21 missed S; bỏ typed rules còn V2, với 3 false S và
1 I→C. Không promote dựa vào lookup grammar.

Host/time/code sai hoặc thiếu decisive field → I, không C; C đòi explicit
opposite value trên bound record hoặc counterexample trong exact cited set.
Kiểm tra riêng ParentImage/Image/ImageLoaded, clock order khác host, missing
fields, conflict và universal claims. Sysmon 3 quan sát kết nối, không chứng
minh start của executable; direction/endpoint và cause không suy từ flag.
Suricata parsing bổ sung exact syslog/signature/revision, nhưng diễn đạt
alert khác cú pháp, liên kết temporal/cross-event, và PDS initiation prose
vẫn thiếu proof coverage. Không dùng NLI hoặc hypothesis để xác nhận fact.

## D. RQ2 — actual Qwen initial drafts, fork S2 chính xác

S0* chọn ba source-time records (không BM25) nhưng vẫn Qwen và citations.
S1 chọn BM25 top-3; S2 chỉ giữ whole-claim deterministic Supported và viết
ra archive riêng có digest. Hai S3 forks cùng S2 bytes/prefix, cùng evidence
access và cap 2. Repair là **deterministic source-projected claim**, sau đó
actual matched verifier recheck, không phải Qwen repair. 40 proposals qua
hai arms, 36 distinct actual rechecks (trùng exact fact reuse chỉ trong cùng
incident/inputs), 4,70 s inference cộng dồn; giữ 20/20 trong mỗi arm. Không
có unsuccessful generation, technical repair failure, hay scope escape.

| Arm | CFR trên SOCBED | Omissions trên SOCBED | UCR (cả 10 cases) | CSA | Citation validity | Introduced unsupported |
|---|---:|---:|---:|---:|---:|---:|
| S0* | 9/28 (32,1%) | 19/28 | 12/30 | 18/30 | 30/30 | — |
| S1 | 1/28 (3,6%) | 27/28 | 15/36 | 21/36 | 36/36 | — |
| S2 | 0/28 | 28/28 | 0/7 | 7/7 | 7/7 | — |
| S3 category-first | 3/28 (10,7%) | 25/28 | 0/27 | 27/27 | 27/27 | 0 |
| S3 role-aware | 1/28 (3,6%) | 27/28 | 0/27 | 27/27 | 27/27 | 0 |

PDS CFR **NA**, không có compatible frozen reference cho projection đã
minimize; PDS claims vẫn nằm trong UCR/CSA và citation validity. Coverage
funnel SOCBED: **28 source-first proxies → 3 evidence IDs tại top-3 →
3 facts có thể extract → 1 đề cập trong S1 → 0 giữ trong S2 → 3/1 khôi
phục**. S3 ceiling vẫn 3/28 khi giả định cap 2, 4 hoặc 6 dưới cùng evidence
access; 4/6 **không chạy thực nghiệm**. Ranking role-aware chuyển ưu tiên
sang Priority (8) và Initiated (12). Nó phục hồi một Priority ở
host1_default/05, nhưng bỏ hai Image proxies có sẵn ở best-practice/03
mà baseline khôi phục. 17/20 baseline và 19/20 role-aware repairs không
phủ proxy mới dù support đúng. Không đổi criticality references để làm đẹp
CFR. Nguyên nhân lớn nhất là retrieval theo query so với source-first scope;
ranker và parser còn góp phần. Đề xuất kiểm tra retrieval source/category
diversity và field trade-off trên cohort mới; không đổi baseline vừa khóa.

CFR tăng mô tả so với matched S2, nhưng thấp hơn mục tiêu 90%; 0 unsupported
không chứng minh UCR non-inferiority. S2 loại bỏ 29/36 claims, nên tỷ lệ UCR
thấp phải đọc cùng denominator và omissions. CSA và citation validity là
hai phép đo khác nhau.

[Biểu đồ matched RQ1/RQ2 và Qwen latency](figures/course-natural-v1/matched-results.png).

## E. Model acceptance và triển khai

**MODEL_QUALITY_TARGET_NOT_MET:** không arm nào đạt đồng thời accuracy và
Macro-F1 ≥90%, S precision ≥95%, recall ≥90%, FSR <5% và CFR ≥90%; V3 giảm
FSR nhưng hụt recall, D03+R2 và Expanded CLS có false support. Không train
lại hoặc tune trên cohort này. Giữ **D03+R2 PROVISIONAL_REVIEW_ONLY_MODEL_ACCEPTED**
cho pilot được ủy quyền. Runtime thực tế vẫn opt-in, không auto-admit,
không đổi default. Pin cấu hình runtime, encoder/tokenizer, classifier,
class order và model/candidate locks trong
[deployment lock](../experiments/course-natural-homelab-lock-v2.json);
grammar course và role-aware ranker không triển khai operational.

## F. Operational acceptance

**PASS** synthetic Splunk transport → scoped quarantine → exact canonical
member → actual Qwen → actual D03+R2 → omission/repair/reverify →
authenticated job/report/evidence → Streamlit AppTest. 1 actual Qwen call,
5 analyst rows (4 hypotheses, 1 evidence-proven repair pending review),
1 recheck, 66,56 s wall-clock, 6,13 GiB sampled process
peak. Job dùng existing worker watchdog; unauthenticated 401, foreign
tenant 403, foreign evidence 404, STOP 503; normalized evidence, no raw XML,
confirmed outcome hoặc automatic admission. Private report và receipt được
hash pin. Không phải TLS/RBAC/backup/portability hay live SIEM acceptance.
API vẫn disabled by default, không thêm live route cho dữ liệu course.

## G. Verification và artifacts

- [Kế hoạch cố định](course-natural-evaluation-plan-v1.md), [generation runner](../scripts/course_natural_generate_v1.py),
  [source-bound verifier](../src/egis_soc/pds01/course_natural_v1.py),
  [alert extension](../src/egis_soc/pds01/course_natural_observation_v2.py),
  [matched scoring](../scripts/course_natural_score_v1.py),
  [operational smoke](../scripts/course_operational_smoke_v1.py).
- [Generation manifest](../../../egis-w2-backup/pds01/development-experiments-v1/course-natural-generation-v1-20261206-01/manifest.json),
  [reference seal](../../../egis-w2-backup/pds01/development-experiments-v1/course-natural-references-v1-20261206-01/references.json),
  [scoring manifest](../../../egis-w2-backup/pds01/development-experiments-v1/course-natural-scoring-v1-20261206-01/manifest.json),
  [operational receipt](../../../egis-w2-backup/pds01/development-experiments-v1/course-natural-operational-v1-20261206-01/receipt.json),
  [selected-model config](../../../egis-w2-backup/pds01/development-experiments-v1/course-natural-acceptance-v1-20261206-01/selected-model-config.json).
  Các file có source snapshots, reviewer notes hoặc claim text giữ private.
- Tests: **47/47 focused PASS** (35,08 s) và **962/962 full PASS**
  (190,49 s), cả hai exit 0, không failures/skips.
  [Focused log](../../../egis-w2-backup/pds01/development-experiments-v1/course-natural-verification-v1-20261206-01/focused.log),
  [full log](../../../egis-w2-backup/pds01/development-experiments-v1/course-natural-verification-v1-20261206-01/full.log),
  [pins log](../../../egis-w2-backup/pds01/development-experiments-v1/course-natural-verification-v1-20261206-01/pins-final.log).
  Dùng `PYTHONPATH=.;src;scripts;tests`, Python 3.14.7 venv, model cache
  offline. Commands: `python -B -m unittest -v test_course_natural_v1
  test_course_project_v1 test_homelab_operational_v1 test_homelab_pilot_v1
  test_w8_splunk test_final_reliability`; `python -B -m unittest discover -s
  tests -p 'test*.py'`; `python -B scripts/context_status.py --check`;
  `git diff --check`. Context, Git whitespace, Python compile/editor diagnostics,
  frozen V5/V6/D03 and development artifact pins đều PASS.
- Old deployment v1 lock untouched. Verified original runbook bytes were
  preserved in private verification folder before updating the runbook;
  lock v2 pins the updated runbook, prior core runtime bytes and offline
  smoke command. Không có commit/push/merge.

Tái lập scoring từ archive mà không gọi Qwen lại. Dùng output private mới;
các digest dưới đây lấy từ execution lock, không suy từ operational results.

```powershell
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$egisBase = 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_CACHE = "$env:LOCALAPPDATA/EGIS-SOC/model-cache/hub"
$frozen = Get-Content -Raw -LiteralPath "$egisBase/course-natural-scoring-v1-20261206-01/score-lock.json" | ConvertFrom-Json
& $egisPy -B scripts/course_natural_score_v1.py `
    --generation "$egisBase/course-natural-generation-v1-20261206-01" `
    --generation-pin $frozen.generation_sha256 --output "$egisBase/REPLACE-new-score" score `
    --references "$egisBase/course-natural-references-v1-20261206-01/references.json" `
    --references-pin $frozen.references_sha256 --candidate-pin $frozen.candidate_sha256 `
    --extension-pin $frozen.extension_sha256 --training "$egisBase/course-training-v1-20261206-03" `
    --supplemental "$egisBase/course-eval-freeze-v1-20261206-02"
```

## H. Completion matrix và bước tiếp theo

| Workstream | Kết quả |
|---|---|
| D-052, dataset, frozen actual natural outputs | COMPLETE cho development; 50 bundles giữ nguyên; 20/20 requests |
| Verifier remediation | IMPLEMENTED developmental; 0/15 FSR nhưng recall 7/21 và subset 06–10 âm |
| Critical-fact ranking | IMPLEMENTED/MEASURED; role-aware kém baseline, không promote |
| RQ1 natural course | EVALUATION_COMPLETE; không khẳng định H1 |
| RQ2 Qwen-based course | EVALUATION_COMPLETE; low CFR, không kết luận non-inferiority |
| Model empirical / pilot | QUALITY_TARGET_NOT_MET / PROVISIONAL_REVIEW_ONLY |
| Actual local operational path, API/dashboard and STOP | PASS với fixture transport, actual Qwen/D03+R2 |
| Homelab package | READY_FOR_AUTHORIZED_HOMELAB_INTEGRATION, activation vẫn disabled |
| Live Splunk và target controls | NOT RUN |
| Confirmatory research / RQ3 | NOT ESTABLISHED / DEFERRED |

Không còn blocker local để bắt đầu **controlled review-only** integration.
Chưa đủ điều kiện để dùng như bộ xác nhận tự động. Session sau có thể đi thẳng
vào activation theo [runbook](homelab-pilot-v1-deployment.md), với hostname
HTTPS + management port, PEM CA đã pin, restricted read-only role và token
inject riêng, một tenant/incident đã triage, exact index/host/sourcetype và
window UTC ≤15 phút. Chạy `--validate-only` trước, export/admit exact
membership chỉ sau authorization target, rồi thử một job, đối chiếu citations,
TLS/RBAC và RAM/latency thật. Không gửi token trong chat; không dùng status
local thay cho `LIVE_HOMELAB_ACCEPTED`.
