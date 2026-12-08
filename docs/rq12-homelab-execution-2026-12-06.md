# EGIS-SOC — Kết quả RQ1/RQ2 và tích hợp homelab

## A. Tóm tắt

Đã chạy RQ1 trên 20 claim từ ba draft Qwen có sẵn và RQ2 trên 10 S2 fork
đã khóa, với actual NLI/ModernBERT/LR inference mới. Kết quả chỉ là
**EXPLORATORY_DEVELOPMENT / KNOWN_CASE / EXPOSED_LINEAGE / NOT_GOLD**.
Đã đưa Splunk quarantine qua operational admission riêng tới analyst report
trong kiểm thử offline. Chưa chạy Qwen qua đường pilot vì Ollama nghe trên
`[::]:11434`; chưa có authorization, CA/role/credentials và exact live scope
cho Splunk đích. Không coi code readiness là deployment acceptance.

## B. Dataset và nguồn

| Population | Trước | Sau | Delta | Eligibility |
|---|---:|---:|---:|---|
| PDS-01 admitted development bundles | 10 | 10 | 0 | Known cases, 162.320 evidence members |
| Connected development components | 1 | 1 | 0 | Shared lineage, không phải 10 independent cụm |
| Qualified independent original components | 0 | 0 | 0 | Không đủ formal hoặc fresh validation |
| Owner-reviewed development facts / pairs | 20 / 50 | 20 / 50 | 0 / 0 | Giữ nguyên, không nhận là gold |
| D02 train pairs (S/C/I) | 1.108 (399/354/355) | 1.108 | 0 | Train-only |
| D03 train pairs (S/C/I) | 1.134 (417/361/356) | 1.134 | 0 | Train-only |
| Historical weak diagnostics | 150 | 150 | 0 | Exposed, không dùng làm independent test |
| New draft-derived RQ1 development pairs | 0 | 20 | +20 | 3 known incidents; 15 S / 1 C / 4 I |
| RQ2 historical forks / medium source-first proxies | 10 / 30 | 10 / 30 | 0 / 0 | Reused, cùng component; 20 fixed repair proposals |
| Fresh prospective eligible bundles / gold | 0 / 0 | 0 / 0 | 0 / 0 | Không tìm thấy actual v2 guest transfer receipt ở roots hiện có |

RQ1 dùng 15 parent assertions từ S03/S06/S12 (tất cả claims từ ba bản
archive, không cherry-pick theo label hay prediction). Tách hash/signature,
direction/endpoint và quan hệ cha/con khi cần; giữ original draft immutable.
Archive pin được kiểm; evidence IDs, order, exact bytes và raw provenance
đối chiếu với canonical admitted PDS. References gồm evidence IDs,
rationale, `AI_AGENT / OWNER_DELEGATED / NOT_GOLD`; tách file, khóa hash trước
outputs và scoring. Đây không phải ngẫu nhiên hoặc human-blind cohort.
RQ2 source-first references được tạo trong sprint trước, tách riêng khỏi
operational inventory và không đưa vào inference. Raw holds, rights/custody
và dataset roles của các nguồn khác giữ nguyên theo
[source eligibility](final-reliability-source-eligibility-v1-2026-12-06.md);
không rescan hoặc tải thêm data. Track B bị chặn bởi thiếu actual export
đủ điều kiện, không phải thiếu script. Track C không mở sealed data.

## C. RQ1 — actual matched development inference

V2/V3 trong bảng là **released D-035 historical verifier**, không phải
formal arms đã được approved/frozen riêng cho final evaluation. Dùng cùng
distilRoBERTa, tokenizer, ordered serialized evidence, claim và policy;
một forward được chia sẻ cho cả hai. Không cấp typed certificate từ
expected label. 3/20 bị truncation trong released V2, được giữ ở cả hai arm
và trong mẫu số. Các engineering arms dùng ModernBERT riêng; V1 ở đây là
TF-IDF/LR D03 diagnostic, không phải mô hình train lại trên bộ 20.

| Arm | Accuracy | Macro-F1 | S Precision | S Recall | FSR | p50 ms |
|---|---:|---:|---:|---:|---:|---:|
| Released V0 | 20% | 0,111 | NA | 0% | 0/5 | <1 |
| V1 D03 TF-IDF/LR | 30% | 0,160 | 60,0% | 40,0% | 4/5 | 2 |
| Released V2 | 10% | 0,075 | 100% | 6,7% | 0/5 | 315 |
| Released V3 | 20% | 0,111 | NA | 0% | 0/5 | 315 |
| V6 rules-only | 70% | 0,457 | 100% | 66,7% | 0/5 | <1 |
| Pretrained compact only | 65% | 0,341 | 80,0% | 80,0% | 3/5 | 1.094 |
| Pretrained compact + V6 | 75% | 0,437 | 86,7% | 86,7% | 2/5 | 1.094 |
| Pretrained structured only | 70% | 0,363 | 81,3% | 86,7% | 3/5 | 1.213 |
| Structured + V6 | 80% | 0,468 | 87,5% | 93,3% | 2/5 | 1.214 |
| Structured + R2 | 80% | 0,468 | 87,5% | 93,3% | 2/5 | 1.213 |
| D03 + V6 | 45% | 0,418 | 75,0% | 40,0% | 2/5 | 1.118 |
| D03 + R2 | 45% | 0,418 | 75,0% | 40,0% | 2/5 | 1.117 |

Confusions (hàng S/C/I, cột S/C/I/FAILED):

| Arm | Matrix |
|---|---|
| V0 / V3 | `[[0,0,15,0],[0,0,1,0],[0,0,4,0]]` |
| V1 D03 | `[[6,5,4,0],[1,0,0,0],[3,1,0,0]]` |
| V2 | `[[1,14,0,0],[0,1,0,0],[0,4,0,0]]` |
| V6 rules | `[[10,0,5,0],[0,0,1,0],[0,0,4,0]]` |
| Pretrained compact only | `[[12,0,3,0],[0,0,1,0],[3,0,1,0]]` |
| Pretrained compact + V6 | `[[13,0,2,0],[0,0,1,0],[2,0,2,0]]` |
| Pretrained structured only | `[[13,0,2,0],[0,0,1,0],[3,0,1,0]]` |
| Structured + V6/R2 | `[[14,0,1,0],[0,0,1,0],[2,0,2,0]]` |
| D03 + V6/R2 | `[[6,3,6,0],[0,1,0,0],[2,0,2,0]]` |

Per-class P/R/F1 cho V2: S 1,000/0,067/0,125; C 0,053/1,000/0,100;
I NA/0/0. Cho V3: S NA/0/0; C NA/0/0; I 0,200/1,000/0,333.
Đầy đủ per-class, macro P/R, p50/p95, FSR counts, review/abstention,
per-incident và errors trong JSON. Không có technical failures; 160,09 s
gồm 33,04 s load, peak sampled worker + Ollama processes 2,21 GiB,
không có Qwen call mới. Latency của matched arms dùng chung thành phần
forward; không phải đo tốc độ độc lập.

**Kết quả âm cần giữ:** V3 tăng F1 khoảng 0,036 chỉ do trả I cho 20/20
(cùng V0); S recall từ 1/15 xuống 0/15, S precision NA, cả hai FSR 0/5.
Không coi đây là cải thiện factual correctness/safety. Tất cả V3 fallback
có lý do `NLI_FALLBACK_SUFFICIENCY_UNVERIFIED`. Matched compact fusion
giảm false support 3→2 và tăng S recall 12→13/15; structured 3→2 và 13→14/15.
Hai R2 variants không đổi verdict so với chính V6/backend của chúng trên
bộ này. Rules-only giữ 0 false supports nhưng bỏ 5 S vào I, gồm các ngữ
cảnh không được typed parser chứng minh. Không sửa entity/time/typed rules
hay tắt review để làm ablation sau khi thấy kết quả; ablation riêng theo
từng rule family **NOT RUN** trên bộ mới này.

S06-D3-A2 có `Initiated=false` nhưng Structured+R2 không chứng minh trực
tiếp refutation. S12-D1-A2 và D2-A1 thiếu chứng cứ remote initiation hoặc
source hostname; cả hai R2 gọi S về mặt semantic, nên chỉ được hiện là
**hypothesis**, không phải fact. S12 parent command line chỉ có thể gắn với
parent; child có command line riêng. S03 Sysmon 7 hash/signature thuộc
loaded module, không suy sang process executable.

## D. RQ2 — actual repair replay trên common S2

Khóa lại 10 archive manifests và S2 fork digests, giữ 30 S2 claims nguyên.
Dùng đúng 20 ranked proposals từ [actual ranking replay trước](v6-development-remediation-2026-12-05.md)
thay vì chạy lại unchanged historical ranking; hiện tại chạy actual
ModernBERT trên cả hai arms, chỉ giữ repair nếu R2 có deterministic proof.
S0/S1 dưới đây chấm lại actual Qwen outputs đã lưu, không generate mới:
S0* dùng first three records với citation schema, không phải LLM-only
không context. S1 dùng BM25 top 3. Cùng 30 AI-medium reference facts.

| Metric (NOT_GOLD) | S0* | S1 | S2 | S3 D03 + R2 | S3 Structured + R2 | S3 − S2 |
|---|---:|---:|---:|---:|---:|---:|
| CFR proxy | 1/30 | 22/30 | 22/30 | 28/30 | 28/30 | +6/30 (+20 điểm %) |
| Omission proxy | 29/30 | 8/30 | 8/30 | 2/30 | 2/30 | −6/30 |
| UCR proxy | 8/30 | 0/30 | 0/30 | 0/48 | 0/48 | 0 điểm % |
| CSA proxy | 22/30 | 30/30 | 30/30 | 48/48 | 48/48 | 0 điểm % |
| Citation validity | 30/30 | 30/30 | 30/30 | 48/48 | 48/48 | 0 điểm % |
| Factual claims | 30 | 30 | 30 | 48 | 48 | +18 |
| Unsupported count | 8 | 0 | 0 | 0 | 0 | 0 |
| Introduced unsupported count | NA | NA | — | 0 | 0 | 0 |
| Repair proposals giữ sau reverify | — | — | — | 18/20 | 18/20 | 18 thêm |
| New ModernBERT / LR forwards | 0/0 | 0/0 | 0/0 | 20/20 | 20/0 | Chỉ treatment |
| New repair wall time (tổng) | — | — | — | 14,82 s | 16,60 s | Không gồm model load |

S0*/S1 actual archived Qwen latency tổng lần lượt 333,52/343,59 s; không
so trực tiếp với repair-only cost. RQ2 worker mới 138,42 s, model load
33,24 s, peak sampled 1,75 GiB; 0 technical failures và 0 Qwen calls mới.
Không có per-arm independent peak. Relative to historical unranked S3
(22/30, 50 claims), ranked historical verifier đạt 30/30 (50 claims);
cả hai R2 variants đạt 28/30 và 48 claims. Đây là khác biệt retention,
không phải do retrieval đổi.

S06/S07/S08/S10: Image proposals phục hồi 6 facts. S05: cả hai Image repairs
có semantic S nhưng thiếu deterministic proof nên bị từ chối; hai facts còn
missing. Không có removed/reworded S2 claim, qualifying repair hay new
unsupported addition trong replay; không dựng case không xảy ra. S0* có
8 unsupported trong khi 30 citation IDs hợp lệ, minh họa hai khái niệm khác
nhau. Không claim giảm analyst time. Facts/coverage, per-case và repair trace
trong private receipts; 30 facts là source-first AI-medium proxies chứ
không phải independent human criticality. Full formal CFR/UCR/CSA là NA.

## E. Thống kê và confirmatory status

1 component phụ thuộc, 0 independently qualified, 0 independent gold
hoặc double annotation. Không đủ cho paired lineage-cluster inference;
CI, bounds, invalid-resample rate và calibration **NA / NOT RUN**.
Không suy H1 từ point estimates. Formal RQ1 chặn ở W1-07/W7/D-032,
gold, frozen design và calibration; formal RQ2 cũng thiếu human gold và
không thiết lập UCR non-inferiority 3 điểm %. Bất kỳ pre-test Environment B
gate nào vẫn giữ nguyên, không mở hoặc mở rộng RQ3 để chạy A. RQ3 **DEFERRED**.

## F. Model selection

Giữ **D03 + R2 provisional engineering**, **Structured + R2 challenger**,
không đổi default hay formal V3/S3. Structured có S recall tốt hơn trên
20 known claims (14/15 so với 6/15), nhưng hai arm đều 2/5 false supports
và cùng RQ2 28/30. Kết quả exposed-150 lịch sử 94,72% và 98,67% Macro-F1
không đại diện fresh safety; độ lệch giữa cả hai populations là lý do giữ
review/uncalibrated thay vì promote. Không retrain thêm trước khi có sample
độc lập và phân tích failure parent/child, directional fields, typed
coverage cùng verifier thresholds. Dùng [candidate plan](../configs/final-reliability-development-v1.json),
[runtime config](../configs/engineering-preview-structured-20261205.json),
[frozen candidate source](../experiments/final-reliability-development-lock-v1.json)
và [deployment lock](../experiments/rq12-homelab-integration-lock-v1.json).

## G. Homelab

| Component | Trước → sau | Actual verification | Trạng thái |
|---|---|---|---|
| Splunk connector | Scoped TLS quarantine → refuse exact cap saturation | Mock export; read/count/bytes tests | Offline PASS |
| TLS/role | CA pin, no redirect/proxy → giữ; explicit scoped approval | Loopback TLS cert/hostname tests; target role/CA chưa kiểm | Live NOT RUN |
| Admission | Không có bridge → pin policy/receipt/member XML, stable IDs, duplicate policy, immutable locator | Mock export to private admission/retrieval, tamper/foreign IDs/duplicates tests | Offline PASS |
| Ollama | Wildcard → vẫn wildcard; không đổi host | `Get-NetTCPConnection` và actual guard từ chối | BLOCKED |
| Actual inference | Historical offline runs → dedicated operational bridge ghi evidence/trace | Fixture Splunk/Qwen + actual ModernBERT/LR/R2 2/2; không truncation | Mixed smoke PASS; full Stage III BLOCKED |
| API/auth | Local PDS review → separate auth jobs/status/cancel/report/evidence/review | Actual disabled API startup on loopback; ASGI fixture auth, cross-scope denial, report commit | Offline PASS |
| Dashboard | Chưa có operational UI → loopback Streamlit client | Actual server health on loopback + Streamlit AppTest sign-in render; không login vào target | Offline smoke PASS |
| Watchdog / STOP / rollback | Dedicated process → shared one active worker, cancel và STOP ở hai roots | Timeout/crash/memory/partial/STOP fixture; rollback procedure, không target rollback | Offline PASS |
| Stage IV/V | Không kết nối Splunk | Không có actual endpoint/CA/RBAC/token/scope acceptance | BLOCKED / NOT RUN |

Operational bundle chỉ là một approved subset của incident đã triage,
không phải research dataset. API không gọi Splunk hay gửi lệnh vận hành;
private report chỉ chứa normalized fields, scoped provenance và review
states. Analyst review không đóng incident. Không thêm write-back, SOAR
hoặc automatic remediation.

## H. Kiểm thử

Focused **35 PASS**, 0 failed/skipped (30,251 s, exit 0). Full regression
**950 PASS**, 0 failed/skipped (174,788 s unittest; 182,27 s shell, exit 0).
PowerShell collector fixture PASS, exit 0. Mixed actual-model + dashboard
smoke PASS (35,59 s gồm model load; ~1,19 GiB sampled); lần đầu
AppTest dùng relative path từ private script và fail, retry với absolute
path pass (không thay dashboard để che lỗi). Context, Git whitespace and
frozen artifact pins verified. Full suite và pin receipts ở mục L.
Actual disabled API `127.0.0.1:8773` và dashboard `127.0.0.1:8774` startup/
health PASS; dừng cả hai sau test. Không bật operational scope hoặc Qwen.

## I. W1–W8

| Tuần | Tiến triển xác minh | Chưa đạt |
|---|---|---|
| W1 | Giữ protocol, thêm operational trust boundary riêng | Final design lock chưa đạt |
| W2 | Hash-bind development examples; bridge XML operational | M1 original/gold, prospective receipts chưa có |
| W3 | Baseline retrieval, TF-IDF và matched actual pretrained reranking | Independent performance chưa biết |
| W4 | Actual V2/V3, V6/R2 engineering comparison + negative result | Formal RQ1 và per-family ablation mới chưa chạy |
| W5 | 10 matched S2 forks, 40 actual R2 rechecks và analyst review path | Formal CFR/UCR/CSA chưa đạt |
| W6 | New sampled RSS/latency; guard thực tế từ chối wildcard | Target capacity và fresh VM intake; RQ3 deferred |
| W7 | Versioned manifests, fixed denominators, actual error traces | Gold/cluster/calibration/unseal còn chặn |
| W8 | Offline deployment package, API + dashboard + STOP guide | Live rollout/operational acceptance chưa chạy |

Không đánh dấu hoàn tất 55 historical tasks hoặc M1–M4 vì sprint này;
xem [matrix gốc](final-reliability-w1-w8-v1-2026-12-06.md)
và [board cập nhật](context/TASK_BOARD.md).

## J. Blockers còn lại

- **Fresh validation:** chưa có eligible guest transfer + original pin/custody
  hoặc qualified untouched source. Không cần duyệt lại mỗi development claim.
- **Formal RQ1/RQ2:** split đủ independent clusters, human double review/
  adjudication, custodian, pre-test locks và calibrated confidence bounds.
- **Activation:** owner chọn deployment host, bind Ollama loopback đúng
  executable/account/digest, xác nhận unreachable từ segment khác; actual
  local Qwen + ModernBERT qua dedicated path, monitor target RAM/deadline.
- **Live:** authorize exact Splunk policy/CA, restricted role và token
  private, exact triaged members; rồi chạy one bounded export/admission/job
  và lưu live smoke/rollback receipts.

## K. Owner actions

1. Chỉ định disposable guest thực sự được phép, chạy [collector + intake
   commands](prospective-lab-v2-owner-runbook.md), giao receipt riêng với
   original digest và factual rights/privacy/custody. Delegated review
   chỉ chạy khi đã nhận nguồn mới.
2. Làm [Ollama loopback + readiness](homelab-pilot-v1-deployment.md#2-cô-lập-và-kiểm-tra-ollama-owner-làm-trên-deployment-target)
   trên target được chọn, không gửi credentials vào chat.
3. Khi có authorization riêng, đi qua [Splunk offline policy check, bounded
   export, exact receipt admission, API và dashboard](homelab-pilot-v1-deployment.md#4-splunk-validation-không-cấp-quyền-live-chỉ-bằng-tài-liệu).
   Chỉ bật sau readiness; STOP/rollback theo §5. Formal study là track riêng.

## L. Artifacts và reproduction

[Figure RQ1/RQ2](figures/rq12-development-v1-2026-12-06.png).
Private root: `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1`.

| Private path tương đối | Nội dung | Manifest SHA-256 |
|---|---|---|
| `rq12-draft-evaluation-20261206-01/` | `rq1-freeze.json`, inputs, refs, predictions, seal, metrics/matrices, errors | `3d007587f1ba314cc7d84cc83421511914e9d8ab56346f5803f81f09c2e876d3` |
| `rq2-repair-verifier-20261206-01/` | `rq2-plan.json`, prediction seal, actual repair traces, claim/coverage assessments, metrics | `1e274ac0b8cae2840860d6aefb5819ea81c695e48450a82ffde97c8e71cdf2ae` |
| `rq2-context-20261206-01/` | Archived S0*/S1 context/claim diagnostics and metrics | `6451d24eb15df03b713221ce8cd1139bbc25cfb02de50bba377afcf0fc36d8ef` |
| `v6-dev-remediation-20261205-01/` | Existing archived S2 and historical/first ranked S3 outputs | `1d9de3d59d4529a6be659c84dd9366ec90489c83afdab2bff68ea1b1546dc2bc` |
| `rq12-homelab-verification-20261206-01/` | Test logs/exits, resource smoke and plot script | Local verification receipts |

Original Qwen reports: `final-reliability-replay-d03-r2-20261206-01/S{03,06,12}-report.json`
and exact archival generation paths listed in the source bridge.
Reference review file `rq12-draft-reference-20261206-01.json` pin
`707930b2de89d9e88bea75c2b721c8b57bd71a96a97168d9afa14c07c1e95bc1`.
Run from named worktree; outputs must be new private folders:

```powershell
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$egisPrivate = 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_CACHE = "$env:LOCALAPPDATA/EGIS-SOC/model-cache/hub"
& $egisPy -B scripts/rq12_development_v1.py --output "$egisPrivate/REPLACE-new-rq1" --reviews "$egisPrivate/rq12-draft-reference-20261206-01.json" --reviews-sha256 707930b2de89d9e88bea75c2b721c8b57bd71a96a97168d9afa14c07c1e95bc1
& $egisPy -B scripts/rq2_repair_replay_v1.py --output "$egisPrivate/REPLACE-new-rq2"
& $egisPy -B scripts/rq2_archived_context_v1.py --output "$egisPrivate/REPLACE-new-context"
& $egisPy -B -m unittest -q test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_final_reliability
& $egisPy -B -m unittest discover -s tests -p 'test*.py'
& $egisPy -B scripts/context_status.py --check
git diff --check
```

Bridge [admission module](../src/egis_soc/homelab_admission_v1.py),
[Splunk connector](../src/egis_soc/homelab_splunk_v1.py),
[runtime](../src/egis_soc/homelab_runtime_v1.py),
[pilot API](../api/homelab_pilot_v1.py), [operational routes](../api/homelab_operational_v1.py),
[dashboard](../dashboard/homelab_pilot_v1.py), [runbook](homelab-pilot-v1-deployment.md).
Context: [current state](context/CURRENT_STATE.md), [task board](context/TASK_BOARD.md),
[handoff](context/HANDOFF.md), [decisions](context/DECISION_LOG.md).

## M. Kết luận

| Hạng mục | Verdict |
|---|---|
| RQ1 / RQ2 development | **ACTUAL, EXPLORATORY, NOT_GOLD**; RQ1 hybrid trade-off âm, RQ2 proxy tăng 20 điểm % |
| RQ1 / RQ2 confirmatory | **BLOCKED / NOT RUN** |
| RQ3 | **DEFERRED / NOT RUN** |
| Model reliability | **VERIFIED trong scoped offline execution**, evidence limitations còn |
| Model acceptance | **PROVISIONAL** D03+R2; Structured+R2 challenger, không retrain/promotion |
| Canonical live-source bridge | **IMPLEMENTED, OFFLINE FIXTURE VERIFIED**, disabled by default |
| Integration security | **OFFLINE PASS**, không suy ra RBAC/network trên target |
| Homelab deployment / live acceptance | **BLOCKED / NOT RUN**; chưa đạt `READY_FOR_AUTHORIZED_HOMELAB_INTEGRATION` |
| Project engineering | **Scoped offline integration working**, activation/target verification còn mở |
