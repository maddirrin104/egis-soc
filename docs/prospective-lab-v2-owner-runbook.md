# Prospective lab v2: thu, chuyển và kiểm tra telemetry

**Mục đích:** tạo quan sát Windows có nguồn gốc kiểm tra được cho development validation.
Đây không phải tập cyberattack, gold, OOD hoặc incident đã được admission. Chỉ chạy
trong một Windows VM disposable, workgroup, có authorization riêng, ngắt tất cả NIC,
không dùng credential/dữ liệu production hoặc chạy trên development host.

## 1. Chuẩn bị VM và copy package

Copy nguyên [prospective-lab-v2](../scripts/prospective-lab-v2/) vào
`C:\EGIS\prospective-lab-v2` qua cơ chế chuyển riêng đã được duyệt; ngắt thiết bị
chia sẻ/adapter trước khi thu. Dùng Windows PowerShell 5.1 64-bit, chạy dưới tài khoản
được phép đọc đúng các event log. Tạo trước `C:\EGIS-private\out` trên fixed drive của
VM, không symlink/junction, ACL chỉ cho người thu và custodian. Không dùng workspace
Git, thư mục đồng bộ cloud hoặc share.

Tạo `C:\EGIS-private\scope.json` từ [scope.example.json](../scripts/prospective-lab-v2/scope.example.json)
và giữ một bản gốc riêng bên development host. Điền ID authorization thật,
environment ID ổn định theo VM/sensor/clock, tên máy dev, tên VM và UUID.
Chỉ đặt `authorized_offline_disposable_guest=true` sau khi kiểm tra điều kiện trên.
Không giả định scope template tự cấp quyền. Lệnh lấy hai trường đọc-only trong guest:

```powershell
$env:COMPUTERNAME
(Get-CimInstance Win32_ComputerSystemProduct).UUID
```

| Scenario | Instrumentation cần có trước | Quan sát có thể kiểm tra |
|---|---|---|
| `process` (**chạy trước**) | Security 4688; Success Audit Process Creation; command-line inclusion; `auditpol /get /r` có cột English `Inclusion Setting` | Hai record riêng của parent/child có Creator PID liên kết, thêm một sibling có run token riêng; CommandLine nguyên gốc của từng record. Không gán CommandLine parent sang child. |
| `auth` | Security 4624/4625; Success + Failure Audit Logon; tài khoản **local** ít quyền, tên `egislab...`, khác tài khoản thu. Owner xác nhận một lần nhập sai không khóa tài khoản và đặt `one_failed_logon_authorized=true`. | Một interactive LogonUser thành công và một sai mật khẩu; chỉ giữ record khớp PID, actor, account và logon type; thành công còn phải có test account SID. Không ghi password, không có network logon. |
| `objects` | Sysmon Operational đã hoạt động; filter phải xuất đúng ID 11 (FileCreate), 26 (FileDeleteDetected, không archive) và 13 (RegistryEvent SetValue) từ Windows PowerShell cho paths dưới output/registry test | File create/delete và exact Registry `Probe` value dưới HKCU riêng theo run; append chỉ có hash tiền/hậu trong execution receipt, **không** được tính là event Sysmon xác nhận. Không mở rộng schema/verifier để giả định typed proof cho các event này. |

Sử dụng một guest và snapshot do owner quản lý; đừng thay instrumentation để đạt
quota, đừng clear audit log. Script chỉ đọc policy/listener guest, không thay
firewall/audit/Sysmon. Preflight của Sysmon kiểm tra channel đọc được; filter
coverage chỉ được chứng minh khi đủ exact event sau khi run. Tùy bản Windows,
provider có thể không trả đủ trường hoặc không bind được PID; lúc đó giữ run
FAILED, không nới matcher.

## 2. Preflight và collect

Trong **guest** (trước mỗi scenario, từng run một; chỉ thực hiện scenario đã đủ
prerequisite):

```powershell
Set-Location C:\EGIS\prospective-lab-v2
$egisScope = 'C:\EGIS-private\scope.json'
$egisOut = 'C:\EGIS-private\out'
$egisScenario = 'process'   # 'auth' hoặc 'objects' khi đã đủ điều kiện
.\Preflight.ps1 -ScopeFile $egisScope -PrivateOutput $egisOut -Scenario $egisScenario
$egisRun = .\Collect.ps1 -ScopeFile $egisScope -PrivateOutput $egisOut -Scenario $egisScenario
(Get-FileHash -LiteralPath (Join-Path $egisRun 'receipt.json') -Algorithm SHA256).Hash.ToLowerInvariant()
```

Mỗi run thành công: `out\egis-lab-v2-<runid>\plan.json`, `receipt.json` và chỉ
các XML member được liệt kê. Receipt bind run/template/authorization/guest UUID,
host nguyên gốc, provider/channel, clock, thời điểm UTC, watermark, planned
operations, actual execution status và exact post-watermark members. Raw XML là
UTF-8 không BOM của chính `EventLogRecord.ToXml()`; SHA-256 và member/byte locator
không phải EVTX hash. Thiếu bản ghi, phải cắt query hoặc có matching mơ hồ ⇒
không được ingest. Giữ failed receipt riêng để chẩn đoán; không upload công khai.

## 3. Chuyển riêng và intake

Ghi receipt hash bên guest vào bản ghi custody riêng; xác nhận ai chuyển, lúc nào,
quyền sử dụng nội bộ, thời hạn lưu và vị trí nhận ACL-only. Chuyển nguyên thư mục
run bằng phương tiện riêng/được duyệt (ví dụ encrypted virtual data disk offline).
Không sửa XML, không thêm file vào run và không lấy digest dự kiến từ bản sao vừa
nhận. Giữ scope owner gốc tách khỏi run. Không gửi raw logs qua chat, repo hoặc cloud.

Tạo trước các thư mục ACL-only `D:\private-egis\incoming`,
`D:\private-egis\normalized` ngoài worktree. Trong **development worktree**:

```powershell
$env:PYTHONPATH = '.;src;scripts'
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$egisRunName = 'egis-lab-v2-REPLACE_WITH_RUN_ID'
& $egisPy -B scripts/prospective_lab_v2_intake.py --run "D:/private-egis/incoming/$egisRunName" --scope 'D:/private-egis/owner-scope.json' --receipt-sha256 'REPLACE_WITH_ORIGINAL_GUEST_RECEIPT_HASH' --output "D:/private-egis/normalized/$egisRunName.json"
```

Output là observation scope có hash, XML locator, event ID, độ chính xác timestamp
gốc và event fields, không phải bundle. Hash xác nhận bytes nhận đúng với custody
digest, không tự chứng minh quyền/độc lập. Đưa cho Codex vị trí private và các
receipt rights/privacy/custody; không cần duyệt từng item nếu có đủ factual evidence.

## 4. Từ observation đến quyết định mô hình

1. Adjudicate quyền, custody/privacy, sensor/clock scope và exact included/excluded
   membership. Nếu thiếu incident-level semantics, giữ observation, không tạo
   incident ID giả; record bị thiếu không chứng minh operation không xảy ra.
2. Tạo đồ thị theo environment + guest/snapshot + source ancestry + concrete
   template + raw hash overlap. Nối run chung bất kỳ binding nào; kiểm tra
   authorized metadata của D03/exposed và các role được bảo vệ mà không mở
   protected labels. Không đếm số run như số independent components, không phóng
   số pairs bằng duplicate mutations.
3. Chỉ cố định role khi có incident/scoped evidence đủ hợp lệ và đủ căn cứ
   disjoint. Tạo atomic S/C/I references từ raw logs **trước khi** xem output;
   ghi evidence spans, rationale, uncertainty, actor, UTC, manifest,
   `AI_AGENT` hoặc `DETERMINISTIC_QA`, `OWNER_DELEGATED`, `NOT_GOLD`.
   Bao gồm entity mismatch, timestamp/order (không suy causal), missing
   endpoints, parent/child field distinction, direct refutation, unsupported
   outcome và multi-evidence. Khoảng 100–300 pairs chỉ là mục tiêu nếu đủ đa dạng.
4. Trước inference, seal population, serialization, exact evidence membership,
   references, candidate/model/prompt/config/source hashes và selection rules.
   Chạy cùng population cho V6 Structured, D03 + unchanged V6, D03 + R2 và
   Structured + R2; thêm rules-only và pretrained NLI-only nếu so sánh matched
   hợp lệ. Không tái dùng cached exposed results hay sửa model/threshold sau
   khi thấy kết quả. Một component đủ disjoint chỉ cho phân tích mô tả, không
   phải confirmatory evidence.
5. Báo cáo Macro-F1, accuracy, per-class P/R/F1, S P/R, FSR và C→S/I→S,
   confusion, valid insufficient vs semantic/final abstention, technical failure,
   review, typed proof/refutation, theo scenario/lineage, elapsed/RSS. Giữ
   mẫu số cố định và báo lỗi riêng. Không tìm winner khi empirical tradeoff
   chưa rõ; tiếp tục D03 + R2 provisional và Structured + R2 challenger.
   Không dùng validation để train, không thay split/protected labels, không mở formal OOD.
