# Prospective validation và homelab v1 — bàn giao 2026-12-06

## A. Executive summary

Gói Windows collector v2, intake kiểm hash/nguồn, connector quarantine,
worker watchdog và API review riêng đã được triển khai. Không có authorized
guest/transfer receipt để chạy collection hoặc so sánh empirical. Pilot API
mặc định tắt và chỉ nhận incident development PDS-01 đã được admission.
Splunk chưa từng được liên hệ trong sprint; không nối quarantine với report.
Một blocker thực tế vẫn mở: Ollama trên development host listen
`0.0.0.0:11434` (process `ollama`), không phải loopback. Không đổi
listener, firewall, credentials hoặc network configuration.

Worktree: `agents/egis-soc-phase-4-v5-validation-and-ood`, HEAD
`0228669522df4eb2197a1bd982f9fa5e519d7986`. Worktree đã có thay đổi trước
session; không checkout/reset/clean/stash/commit. Giữ nguyên v1 collector,
preview synthetic, D03, V5/V6/R1/R2, experiment/split/gold protocol và
historic receipts. Không tải thêm raw data hoặc lặp lại audit exposed-150.

## B. Collection package

Copy thư mục [prospective-lab-v2](../scripts/prospective-lab-v2/) với
[preflight](../scripts/prospective-lab-v2/Preflight.ps1),
[collector](../scripts/prospective-lab-v2/Collect.ps1),
[scenario manifest](../scripts/prospective-lab-v2/scenarios.json) và
[scope template](../scripts/prospective-lab-v2/scope.example.json).
[Runbook](prospective-lab-v2-owner-runbook.md) ghi chính xác guest prerequisites,
PowerShell commands, private output và intake command. [Intake CLI](../scripts/prospective_lab_v2_intake.py)
kiểm membership chặt, hash digest riêng, UTC window, original host,
event IDs/Record IDs/provider, locator, XML fields và thực thi khai báo.

- `process`: Security 4688, parent/child/sibling, command line riêng theo record.
- `auth`: Security 4624/4625; local account, một success và một failure có chủ đích.
- `objects`: scoped file create/delete và registry set, Sysmon 11/26/13 đã có cấu hình.
  Append chỉ có operation hashes, không có record proof cho modification.
- Temporal/entity/missing endpoint là các claim families của observation
  scope, không phải “attack” hoặc bằng chứng về absence. Không có XML mới để
  dùng làm factual reference. Guest prerequisites fail closed.

Đã chạy PowerShell **fixture** xác nhận host không được phép bị từ chối trước
khi mở collection, chỉ chọn ba exact records (bỏ unrelated noise), từ chối
truncated query và không xuất XML trên nhánh lỗi. Đây không phải đã chạy
lệnh recipe hoặc đã xác nhận guest instrumentation. Collection thật **NOT RUN**.

## C. Fresh validation dataset

| Chỉ số triển khai mới | Kết quả đã xác minh |
|---|---:|
| Actual guest runs đã nhận receipt hợp lệ | 0 |
| Observation scopes mới từ telemetry thật | 0 |
| Admitted incident bundles mới | 0 |
| Atomic S/C/I pairs mới | 0 |
| Lineage-disjoint development components mới | 0 |

Hồ sơ synthetic test không được tính. Baseline PDS/D03 lịch sử giữ nguyên
(10 admitted development bundles, 1 shared component, 1.134 train-only D03 pairs).
Rights/custody/privacy/incident membership và đối chiếu authorized lineage
metadata phải có trước khi freeze. Benign VM data không đại diện corpus incident
thực tế; một component disjoint nếu có chỉ hỗ trợ mô tả development. Không mở
protected test/OOD hoặc suy diễn human reviews.

## D. Final model comparison

| Candidate | Fresh matched comparison |
|---|---|
| V6 Structured | NOT RUN |
| D03 + unchanged V6 | NOT RUN |
| D03 + R2 | NOT RUN |
| Structured + R2 | NOT RUN |
| Rules-only / pretrained NLI-only | NOT RUN; thêm khi matched hợp lệ |

Không có mẫu số cho metric mới, không thay bằng cached known-case/exposed-150.
[Runbook validation](prospective-lab-v2-owner-runbook.md#4-từ-observation-đến-quyết-định-mô-hình)
ghi gates, pre-score seals và metric (S/C/I, support/FSR, abstention/failure,
typed proof, per-scenario/per-lineage và latency/RSS).

## E. Model selection decision

**PROVISIONAL:** D03 + R2 cho gated development review; Structured + R2 là
challenger. Không empirical winner, không đổi default, không train lại D03/D04,
không promote từ tập exposed. Freeze reference và same-input candidate plan
trước khi chạy cohort hợp lệ; không tuning sau khi xem kết quả.

## F. Security và runtime blockers

| Blocker | Trước | Sau | Verification |
|---|---|---|---|
| Ollama isolation | Wildcard listener historical | Guard yêu cầu loopback, đúng PID/executable/account/digest, render không proxy/redirect; host **vẫn wildcard** | `netstat` + guard từ chối; không HTTP request tới service thật; local identity/digest readiness và external isolation chưa được nghiệm thu |
| Splunk read-only scope | Existing W8 bounded search; caller chưa buộc scope chặt | [Versioned connector](../src/egis_soc/homelab_splunk_v1.py) thêm physical mapping, exact endpoint và quarantine; [CLI](../scripts/homelab_splunk_v1.py) có hard 15s, one run, 50 events / 1 MB / 15 min | Mock transport PASS; effective Splunk RBAC và export thật NOT RUN |
| TLS verification | Chưa có approved CA + no-redirect wrapper | Exact CA SHA-256, cert/hostname verification, TLS 1.2+, không proxy/redirect | Fixture HTTPS loopback: trusted hostname PASS; wrong hostname và 302 bị chặn. Target CA/server NOT RUN |
| Host/tenant binding | Host do caller cung cấp | Owner-bound disjoint physical scopes; đối chiếu host/index/source/clock trong kết quả, XML, duplicate IDs; API so incident/tenant với pin admission | Foreign tenant/incident/host/index/source và XML ngoài scope fail closed trong tests |
| Runtime watchdog | Các phase chạy in-process, token cap không phải hard deadline | [Supervisor](../src/egis_soc/homelab_worker_v1.py): process, per-stage + total wall deadline, RSS sampling, cancellation, redacted technical failures, atomic commit | Tests timeout/stage deadline/cancel/crash/model/hash failure/memory limit/partial output/cleanup PASS; target pressure/latency NOT RUN |
| Dedicated pilot path | Preview synthetic-only | [Auth API](../api/homelab_pilot_v1.py) riêng, loopback only, disabled by default. PDS-01 sealed admission khi chạy; separate review types | API test fixtures PASS; exact PDS Ollama→pipeline pilot run và live-source adapter NOT RUN |
| Kill switch | Manual shutdown | Private `STOP` marker cho API + quarantine, cancellation in flight; rollout/rollback procedure riêng | Start/in-flight STOP và không có report sau cancel PASS với worker fixture; live rollback NOT RUN |

S12 limitation được giữ: parent/child command-line hypothesis không được
hiển thị như confirmed fact. Evidence-proven / evidence-refuted, semantic
hypothesis, insufficient và unresolved có trạng thái riêng; lỗi kỹ thuật
không được chuyển thành verdict. Không auto-close, remediation hoặc write-back.

## G. Deployment và verification

[Runbook deployment](homelab-pilot-v1-deployment.md), [env template](../configs/homelab-pilot-v1.env.example.ps1),
[Splunk policy template](../configs/homelab-pilot-splunk-v1.example.json) và
[Ollama/claim guard](../src/egis_soc/homelab_runtime_v1.py) sử dụng model
configuration đã pin, dependencies offline, local startup/readiness, auth,
TLS, smoke, đo tài nguyên và STOP/rollback. Không tuyên bố portable clean
install, measured SLA hay production readiness.

```powershell
$env:PYTHONPATH='.;src;scripts;tests'
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
& .\tests\powershell\test_prospective_lab_v2.ps1
& $egisPy -B -m unittest -q test_homelab_pilot_v1 test_w8_splunk test_final_reliability test_reliability_candidate_v6_r1 test_development_candidate_v6 test_offline_v6 test_temporal_grounding_v3
& $egisPy -B -m unittest discover -s tests -p 'test*.py'
& $egisPy -B scripts/context_status.py --check
git diff --check
```

Verification receipts: `development-experiments-v1/homelab-prospective-v2-verification-20261206-01/`.
PowerShell synthetic collector PASS; focused unittest 93 PASS;
frozen source pins PASS; offline loopback TLS positive and negative cases PASS.
Full regression: **943 PASS** (166.404 s, exit 0; `unittest-full.log` and
`unittest-full.exit`). Context check and `git diff --check`: exit 0.
IDE diagnostics: no errors reported for the eight added Python files.

### W1–W8: thay đổi thực tế (bổ sung, không thay lịch sử)

| Tuần | Verified delta | Trạng thái gốc còn thiếu |
|---|---|---|
| W1 | Threat boundary cho guest, source, deployment; protocol/metrics không đổi | Formal pre-test and role qualification chưa đạt |
| W2 | Executable collector, receipt/hash/XML intake; chưa có run thật | Bundle/gold/independent population chưa thêm |
| W3 | Existing retrieval/admission được tái sử dụng trong supervised runtime | Không có Recall@k hay matched F1 trên cohort mới |
| W4 | Candidate locks re-verified; claim display giữ proof/hypothesis riêng | RQ1 NOT RUN |
| W5 | Auth review-only API, no automatic action, partial-report rejection test | RQ2 CFR/UCR/CSA và human critical facts chưa đánh giá |
| W6 | Local isolation guard và RSS/deadlines kiểm offline | Tài nguyên target, controlled real lab và independent B chưa xác nhận |
| W7 | Sẵn protocol source-first/freeze workflow; không thay mẫu số | Không agreement/calibration/paired fresh scoring |
| W8 | Runbooks, scopes, templates, offline smoke và kill/rollback | Live role/network/membership acceptance và deployment chưa chạy |

M1–M4 vẫn partial theo [W1–W8/55 historical tasks](final-reliability-w1-w8-v1-2026-12-06.md);
không có protocol amendment hay broad publication.

## H. Exact actions còn cần owner

1. Chọn **VM cụ thể** và ghi scope authorization/custody. Copy v2, preflight và
   chạy `process` trước; `auth`/`objects` chỉ khi đủ instrumentation và scope.
   Chuyển nguyên private run + guest receipt digest + owner scope gốc theo
   [lệnh intake](prospective-lab-v2-owner-runbook.md#3-chuyển-riêng-và-intake).
2. Cung cấp vị trí private và factual evidence về rights/privacy/custody cùng
   authorized role/lineage metadata. Codex adjudicate source-first; không cần
   owner click cho từng annotation và không sinh gold.
3. Với deployment target được ủy quyền, chủ động bind Ollama loopback, check
   reachability/identity/approved model digest, chạy `--readiness` và đo target.
   Giữ API disabled tới khi đạt các bước đó. Không cần đổi listener trên
   development host nếu không chọn host này.
4. Nếu muốn thử Splunk thật, cấp authorization riêng cho đúng endpoint/tenant,
   CA và restricted search role sau offline policy validation. Vẫn cần
   xác minh canonical live-source admission trước khi sử dụng data để review.

## I. Final readiness

| Hạng mục | Trạng thái |
|---|---|
| Model Reliability Remediation | **COMPLETE — scoped offline engineering** |
| Prospective Validation | **NOT RUN**; package sẵn cho guest đã ủy quyền |
| Final Model Acceptance | **PROVISIONAL** |
| Integration Security Readiness | **PARTIAL**; Ollama target isolation, live RBAC và canonical live-source bridge chưa đạt |
| Homelab Pilot Preparation | **CONDITIONALLY READY** cho controlled setup, chưa được bật |
| Live Operational Acceptance | **NOT RUN** |
| Confirmatory Scientific Evaluation | **NOT RUN**; RQ1–RQ3 giữ nguyên |
