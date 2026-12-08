# Homelab quickstart — semantic sprint, 07-12-2026

**Mặc định không đổi:** D03+R2, analyst-review only, disabled. Candidate ModernBERT relation-aware là MODEL_QUALITY_TARGET_NOT_MET, chỉ có đường chạy fixture opt-in và không thay lock v2. Phương án ghép RET5 + Qwen observation v2 + D03+R2 + novel4 không promote: replay proof-only giữ 0 claim, CFR 0/14; đây không phải kết quả của pilot D03+R2 gốc. Kết quả PASS fixture không phê duyệt truy cập live.

## Kiểm tra local không cần Splunk

Dùng worktree thực nghiệm và cache model local đã pin. Không đổi endpoint, credential hay config system để chạy smoke:

```powershell
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$egisDev = 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_CACHE = "$env:LOCALAPPDATA/EGIS-SOC/model-cache/hub"
$s = "$egisDev/course-semantic-bench-v1-20261207-01/selected-semantic-backend-config.json"
& $egisPy -B scripts/course_semantic_smoke_v1.py --selection $s `
  --selection-pin e17e42bd13de07d5c4ce9a4ceb73fee8f2b2af8c48d4d4632c076fec0d464d69 `
  --output "$egisDev/REPLACE-with-new-private-fixture"
```

[Receipt fixture đã chạy](../../../egis-w2-backup/pds01/development-experiments-v1/course-semantic-operational-v1-20261207-01/selected-semantic-runtime-receipt.json): actual Qwen và exact ModernBERT, watchdog worker, auth/scope boundary, một repair recheck, dashboard render, STOP. Không có credential hoặc raw XML trong receipt chia sẻ.

## Pilot D03+R2 trên target được cấp quyền

1. Theo [runbook v1 bất biến](homelab-pilot-v1-deployment.md#2-cô-lập-và-kiểm-tra-ollama-owner-làm-trên-deployment-target): pin đúng model digest, Ollama chỉ loopback, isolation no proxy/no redirect và chạy `python -B -m api.homelab_pilot_v1 --readiness` bằng interpreter phía trên.
2. Owner xác nhận endpoint, TLS CA, role/token read-only và đúng triaged scope tenant/host/index/source và window; cung cấp token theo kho bí mật local, không dán vào chat. Không nới cap **15 s / 50 events / 1 MB / 15 phút**. Tạo quarantine và exact canonical admission theo [mục 4 của runbook](homelab-pilot-v1-deployment.md#4-splunk-validation-không-cấp-quyền-live-chỉ-bằng-tài-liệu).
3. Chỉ sau readiness/admission mới bật API analyst và dashboard theo [mục 4.2](homelab-pilot-v1-deployment.md#42-chạy-analyst-api-và-dashboard). Scope chuẩn là analyst review, không tự động xác nhận/remediate/đóng incident.
4. Khi dừng, dùng STOP và tắt các cờ runtime theo [rollback](homelab-pilot-v1-deployment.md#5-kill-switch-và-rollback). [Lock v2](../experiments/course-natural-homelab-lock-v2.json) nguyên byte. Fixture local PASS; `LIVE_HOMELAB_ACCEPTED` **NOT RUN**.

[Kết quả và giới hạn chất lượng](course-semantic-verification-2026-12-07.md).
