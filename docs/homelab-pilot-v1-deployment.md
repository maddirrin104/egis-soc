# EGIS-SOC homelab v1 — runbook triển khai giới hạn

**Không tự bật.** Pilot có hai đường riêng: sealed PDS-01 development và
operational review từ **một exact receipt** đã được owner pin. API không nhận
raw upload, không gửi search tới Splunk, không phát hiện incident, write-back,
đóng incident hoặc remediation. Connector chỉ xuất quarantine; approval riêng
mới cấp chính xác những records được dùng. Operational evidence không vào
PDS-01/train/test/OOD. Synthetic preview và historical candidates không đổi.

**Trạng thái local 06-12-2026:** `READY_FOR_AUTHORIZED_HOMELAB_INTEGRATION`
với **D03+R2 provisional/review-only**; không phải model production đã đạt
quality targets. Listener IPv4 loopback và official readiness PASS; actual
Qwen → verifier → authenticated job → report/evidence → dashboard PASS
trên transport fixture. **Live Splunk, TLS/RBAC của target, topology và
target RAM chưa được đánh giá.** Không bật mặc định hoặc dùng candidate
course grammar làm verifier operational. Xem [kết quả](course-natural-final-remediation-2026-12-06.md).

## 1. Chuẩn bị offline

- Windows bản/kiến trúc và tài nguyên do owner kiểm tra trên máy đích; chưa
  chọn topology hoặc SLA. Python 3.14.7, [ML/runtime requirements](../requirements-w8.txt)
  và [API dependencies](../requirements-w8-ui.txt); cùng dependency pins đã có.
  Không tải model/dataset khi chạy. Nếu cài môi trường mới, dùng wheelhouse đã
  duyệt trên máy đích với `--no-index`; chưa xác nhận portability của các private path pins.
- Dùng [candidate config](../configs/engineering-preview-structured-20261205.json)
  với mode opt-in `d03-r2`. [Source lock](../experiments/final-reliability-development-lock-v1.json)
  SHA-256 `9062047f1f7928fa64498f12edc7d31df72bde6616837d3a84a0ae09e16147c9`.
  ModernBERT `tasksource/ModernBERT-base-nli@de4ab7e77845098b7fab7f6ab9d370ddff27b19c`,
  2,048 tokens, float32 CLS không truncation, pinned LR
  `bc65338bd40849987e26ed6c5168b940511990747a0be3d4fbf0929d9383feeb`.
  Qwen `qwen3.5:4b-q4_K_M` digest
  `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`;
  context 16,384, output 1,536, socket timeout 180s. Top 3, tối đa 6 draft claims
  và 2 reverified repairs. Không có mock fallback. Không đổi freeze để chạy trên
  máy khác; **chưa** xác nhận khởi chạy trên máy mới.
- Tạo private fixed-volume `D:\private-egis\pilot-reports` và
  `D:\private-egis\splunk-quarantine`, không link/junction, không shared/Git/cloud,
  ACL chỉ cho dịch vụ/reviewer/custodian tương ứng; xác nhận retention và quota.
  Copy [env template](../configs/homelab-pilot-v1.env.example.ps1) ra ngoài Git;
  fill executable/hash/account đã đối chiếu với bản cài đã duyệt. Không tự
  xem hash từ executable không tin cậy là expected identity.

```powershell
$env:PYTHONPATH = '.;src;scripts;tests'
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
. 'D:/private-egis/pilot-v1.env.ps1'
$egisLock = Get-Content -Raw -LiteralPath experiments/course-natural-homelab-lock-v2.json | ConvertFrom-Json
foreach ($entry in $egisLock.files_sha256.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath $entry.Name -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw "Pilot file digest mismatch: $($entry.Name)"
    }
}
# Nếu cần cài lại từ wheelhouse được duyệt:
# & $egisPy -m pip install --no-index --find-links D:/private-egis/wheelhouse -r requirements-w8.txt -r requirements-w8-ui.txt
& $egisPy -B -m unittest -v test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_final_reliability
& .\tests\powershell\test_prospective_lab_v2.ps1
```

## 2. Cô lập và kiểm tra Ollama (owner làm trên deployment target)

Không tiếp tục nếu `Get-NetTCPConnection` cho thấy `0.0.0.0`, `::` hoặc IP
non-loopback. Dùng service manager đúng với cách Ollama được cài để dừng
instance đang chạy; với tray app thì Quit trước. Owner được phép cấu hình lại
đúng launcher/service account đã duyệt. Ví dụ foreground trong **shell của
service account** (không dùng khi instance cũ vẫn chiếm cổng):

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11434'
& 'C:/REPLACE/approved/ollama.exe' serve
```

Chạy lệnh sau từ shell kiểm tra và đối chiếu PID/process path, account,
file signature/digest với approved release. Nếu cần chứng minh external
unreachability cho vận hành, owner dùng một host kiểm soát được trên segment
đã cấp phép thử **đúng IP/cổng đích** TCP 11434; cần kết quả không reachable,
không scan các địa chỉ khác. Không thay firewall để làm cho test pass.

```powershell
Get-NetTCPConnection -State Listen -LocalPort 11434 | Select-Object LocalAddress,LocalPort,OwningProcess
# Có thể đối chiếu với: netstat -ano -p tcp | Select-String ':11434'
& $egisPy -B -m api.homelab_pilot_v1 --readiness
```

Readiness cần cả source/config pins, listener chỉ loopback có đúng PID/executable
digest/account, tag digest đã pin, local tokenizer/encoder/head load. Không dùng
proxy/redirect. Probe không tạo incident report và không kết nối Splunk.
`/health` là trạng thái gate, **không** thay probe readiness.

Sau probe, chạy smoke offline với đúng runtime D03+R2 đã pin, từ cùng
worktree và shell identity ở trên. Không cần token Splunk; fixture dùng
ASGI in-process và thư mục tạm, output là private development receipt.
Chọn một tên output mới không tồn tại:

```powershell
$egisDev = 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
& $egisPy -B scripts/course_operational_smoke_v1.py --output "$egisDev/REPLACE-new-operational-smoke"
```

Nếu chạy ở máy mới, kiểm tra private path pins và các model files trước.
Không dùng hash của executable chưa xác minh để làm approved identity.
`ollama_not_loopback_only`: kiểm listener/SID và launcher. `ollama_service_identity_mismatch`:
đối chiếu executable path, SHA-256 và account độc lập. Lệch tag/source lock:
dừng, đối chiếu đúng pinned build/model; không bỏ guard, tải model hoặc
chuyển backend tự động. Job `TECHNICAL_FAILURE_NO_REPORT`: kiểm receipt
worker và local stage limits, không coi lỗi là kết luận Insufficient.

## 3. Bật API có chủ đích và thử một incident đã admitted

Chỉ sau khi owner chấp nhận target controls và probe PASS. Trong shell private
(nhập ẩn, không echo verifier, không dùng credential thật trong lệnh/script):

```powershell
$env:EGIS_REVIEW_PASSWORD_HASH = & $egisPy -B scripts/w8_review_password.py
$env:EGIS_PILOT_ENABLED = '1'
& $egisPy -B -m api.homelab_pilot_v1 --port 8773
```

CLI bind cố định `127.0.0.1`, một Uvicorn worker, không tin forwarded headers,
không access log; không reverse proxy/port forward. Analyst gửi `POST /login`
(JSON password) qua client loopback, giữ bearer token trong RAM; gửi
`POST /incidents/review` với JSON `incident_id` và `tenant_id` của sealed
bundle trong allowlist. Ví dụ đã biết `PDS01-DEV-S12-v1` và
`PDS01-AR-eac2f8f675ec`; URL `http://127.0.0.1:8773/incidents/review`.
Kết thúc với `POST /logout`, JSON `{}` và bearer token. Không gửi credential
qua URL, không in token/report ra terminal log hoặc chuyển artifact sang UI
synthetic. Claim states gồm proven/refuted, hypothesis not confirmed,
insufficient, unresolved. Technical failure không phải một S/C/I label
và không tạo accepted/report. Parent/child command lines xem từng record.

Watchdog: hard 300s/request; stage caps startup 35s, service 25s, source 35s,
model load 75s, retrieval 15s, generation 210s, mỗi verification 30s,
finalize 30s; caps ban đầu, không phải SLA. Một worker tại một thời điểm,
quan sát RSS mỗi ~50ms, 8 GiB cho worker/process tree quan sát được, JSON
response 4 MB. Stop/client disconnect hủy worker; lỗi/cancel/crash không trả
partial JSON report. Watchdog không giết Ollama daemon (service riêng) và
giới hạn RSS polling không phải OS hard quota. Trên máy đích đo cold/warm
wall time, CPU/GPU/RAM khả dụng; sample API + worker + Ollama + runner
combined RSS theo PID bằng Windows Task Manager/performance counter hoặc
psutil; ghi riêng peak, timeout, retries và report stage timings. Dừng và
đánh giá lại nếu memory pressure hoặc daemon không nhả tài nguyên sau stop.

## 4. Splunk validation, không cấp quyền live chỉ bằng tài liệu

Điền bản private từ [policy template](../configs/homelab-pilot-splunk-v1.example.json).
Owner chốt hostname HTTPS chính xác + cổng management + PEM CA/hash, role
least privilege chỉ có quyền search trên indexes được duyệt (không write,
không quản trị, không edit jobs/objects ngoài hành vi export cần thiết);
bind trước tenant/incident → index/host/sourcetype + UTC `[start,end)`.
Không map overlapping physical scopes giữa các bản ghi tenant/incident.
Client không nhận SPL tùy ý, không proxy/redirect, xác minh TLS hostname/cert
trên approved CA, không dùng certificate bypass. Phạm vi code: chỉ
`XmlWinEventLog` 4624/4625/1; request timeout/wall deadline 15s, ≤50 events,
1,000,000 bytes, cửa sổ UTC ≤15 phút, một export đồng thời mỗi quarantine root.

```powershell
& $egisPy -B scripts/homelab_splunk_v1.py --policy D:/private-egis/splunk-policy.json --tenant REPLACE-TENANT --incident REPLACE-ALREADY-TRIAGED-INCIDENT --private-root D:/private-egis/splunk-quarantine --validate-only
```

`--validate-only` kiểm CA/policy, không mở socket. Chỉ sau authorization riêng
cho đúng deployment: nạp `EGIS_SPLUNK_READ_TOKEN` từ private OS secret mechanism
vào **shell riêng**; owner set `EGIS_SPLUNK_PILOT_ENABLED=1` và chạy cùng lệnh
không có `--validate-only`. Trước operational acceptance phải xác minh role
thực sự từ chối read ngoài policy và mọi write cấp dữ liệu/quản trị bằng
role configuration và phương pháp kiểm tra đã được owner cho phép; không
ghi thử vào dữ liệu SOC. Scope có đúng 50 rows bị từ chối vì không chứng
minh được kết quả đầy đủ. Thu hẹp window theo triage và duyệt scope mới;
không tăng cap hoặc ghép trang không có policy.

### 4.1. Admit đúng records của một incident đã triage

Trong custody store private, xác nhận rights, privacy, retention, nguồn và
mapping tenant/index/host/channel. Dùng exact XML provenance xác định record
nào thuộc incident; không mặc định mọi row trong cửa sổ là member. Tạo approval
private theo [template](../configs/homelab-operational-admission-v1.example.json).
`quarantine_file` là tên UUID JSON do connector tạo; `quarantine_sha256` và
`policy_sha256` hash exact file bytes. `members` liệt kê **chỉ** exact channel,
decimal `record_id` dạng string và `source_payload_sha256` của approved row.
Giữ approval digest ở custody record riêng do owner kiểm soát, rồi inject pin
đã bảo quản vào shell pilot; không dùng hash tính lại từ file vừa nhận như một
attestation. Không chỉnh receipt/approval tại chỗ sau khi pin.

```powershell
& $egisPy -B -m egis_soc.homelab_admission_v1 --approval $env:EGIS_PILOT_ADMISSION_FILE --sha256 $env:EGIS_PILOT_ADMISSION_SHA256 --policy $env:EGIS_PILOT_SPLUNK_POLICY --quarantine-root $env:EGIS_PILOT_QUARANTINE_ROOT
```

Lệnh chỉ đọc local files. Bridge kiểm lại policy/hash/source/host/tenant,
half-open UTC window, record metadata và XML bytes. Giữ XML trong receipt private
và chỉ lộ normalized fields theo allowlist. `raw_message_ref` trỏ receipt hash,
row ordinal và field `exported_xml`; đối chiếu `raw_sha256` với UTF-8 bytes của
field. Việc include subset không chứng minh tính đầy đủ hay attack outcome.
Record cùng ID nhưng khác bytes bị từ chối; không tạo research labels.

### 4.2. Chạy analyst API và dashboard

Sau `--readiness` PASS và admission command PASS, trong shell API đã dot-source
env private và đã nhập password hash như §3:

```powershell
$env:EGIS_PILOT_OPERATIONAL_ENABLED = '1'
$env:EGIS_PILOT_ENABLED = '1'
& $egisPy -B -m api.homelab_pilot_v1 --port 8773
```

Trong shell UI không cần Splunk token hoặc analyst hash:

```powershell
$env:PYTHONPATH = '.;src;scripts'
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
& $egisPy -B -m streamlit run dashboard/homelab_pilot_v1.py --server.address 127.0.0.1 --server.port 8774 --server.headless true --browser.gatherUsageStats false
```

Mở `http://127.0.0.1:8774`, Sign in → Review approved evidence → Refresh job →
đối chiếu từng citation với report / private receipt → Record review.
API: authenticated `GET /operational/scope`, `POST /operational/jobs`,
`GET /operational/jobs/{id}`, `POST /operational/jobs/{id}/cancel` (JSON `{}`),
`GET /operational/jobs/{id}/report`, `GET /operational/jobs/{id}/evidence/{eid}`,
`POST /operational/jobs/{id}/review`. Job state giữ tối đa 32 IDs trong process;
archive không tự xóa, không được phục hồi qua API sau restart. UI trả về
normalized evidence, không raw export/token/Splunk secret. Dùng dashboard
local-only cùng API; không tunnel, proxy hoặc mở firewall.

**Thứ tự activation:** kiểm telemetry Windows Security/Sysmon trong Splunk
bằng quyền đã cấp; xác minh TLS/CA và role read-only của target; validate
policy; probe Ollama và smoke offline; export đúng một triaged incident; pin
exact admission receipt; bật API/dashboard; sinh báo cáo và đối chiếu từng
evidence pointer. Capture wall-clock và mẫu RSS cho Windows AI worker/Ollama;
đo riêng API/UI, OS và VM nếu có. Không dùng mẫu RSS của fixture làm số đo
target. Một phép lấy mẫu Windows theo PID lấy từ job/process đã được xác định:

```powershell
$egisTargetProcessIds = @( <# REPLACE with approved worker/API/UI/Ollama PIDs #> )
Get-Process -Id $egisTargetProcessIds -ErrorAction SilentlyContinue |
    Select-Object Id, ProcessName, WorkingSet64, PeakWorkingSet64
```

Lấy mẫu cả cold và warm; đối chiếu timestamps để không cộng peak ở các
thời điểm khác nhau. Nếu report trống, giữ review pending và kiểm source
coverage, không tăng cap tùy ý. Nếu watchdog/STOP hoặc một security gate
không đạt, không nối live tiếp; rollback theo §5.

## 5. Kill switch và rollback

```powershell
New-Item -ItemType File -Path 'D:/private-egis/pilot-reports/STOP'
New-Item -ItemType File -Path 'D:/private-egis/splunk-quarantine/STOP'
$env:EGIS_PILOT_ENABLED = '0'
$env:EGIS_PILOT_OPERATIONAL_ENABLED = '0'
$env:EGIS_SPLUNK_PILOT_ENABLED = '0'
```

File `STOP` mới là runtime switch; đổi biến trong shell khác không sửa
process đang chạy. Stop API; xác nhận process/job đã dừng. Owner revoke token
Splunk nếu đã cấp, giữ private receipts và quyền truy cập tối thiểu.
Nếu holding file `ACTIVE` sót lại sau crash, chỉ owner xóa **sau** xác nhận
không còn export đang chạy. Rollback về preview Structured **chỉ cho
synthetic/offline**; không fallback tự động trên dữ liệu thật. Khi muốn bật lại,
sửa nguyên nhân và thử lại offline. Giữ API đã dừng, enablement ở 0, bỏ marker
STOP của đúng pilot root để chạy readiness; tạo lại STOP nếu probe thất bại.
Chỉ khởi động API mới (không tái dùng session cũ) khi probe PASS. Giữ STOP ở
Splunk quarantine cho tới khi connector được tái ủy quyền riêng.
