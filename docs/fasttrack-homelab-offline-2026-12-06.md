# EGIS-SOC — replay offline cho controlled homelab pilot

**Trạng thái: replay development thật PASS; live pilot chưa sẵn sàng.** Entry point
này nhận đúng 10 group PDS-01 đã accept, không nhận đường dẫn raw hay mở tập HOLD.
Nó đọc phiên bản normalized/redacted đã lưu, kiểm acceptance/hash và recompute
stable scoped evidence IDs. Không phát lại command, network traffic hoặc sự kiện
vào SIEM. Không nới contract synthetic-only của Engineering Preview.

## Chạy trên host đã có Python và model cache

Từ root worktree, chọn một output **chưa tồn tại** dưới restricted development root:

```powershell
& ./scripts/start_fasttrack_offline_replay.ps1 -Source S12 `
  -Output 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/<new-child>'
```

[CLI](../scripts/fasttrack_offline_replay.py) dùng [config Structured](../configs/engineering-preview-structured-20261205.json)
đã có: top-3 evidence, ≤6 claims, ≤2 repairs, giới hạn model 180s. Launcher đặt chế
độ HF/Transformers offline trong phiên chạy rồi restore biến môi trường; Ollama
là client loopback, proxy và redirect bị tắt. Không tải model, không khởi động lại
service và không gửi raw đến model ngoài máy. Input path chính thức là approved
bundle đã lưu; arbitrary Splunk JSON/JSONL chưa có đường admission và không được
chấp nhận mặc định.

Archive create-only có plan, report, summary, SHA-256 manifest hoặc receipt
thất bại. Analyst mở report trong restricted local storage, đối chiếu từng claim
với original evidence locator, timestamp và raw hash, ghi nhận xét trong workflow
riêng. Report vẫn `PENDING_ANALYST_REVIEW`. Không upload report PDS vào preview
synthetic. Không sửa raw, V6, default deployment hoặc tự approve claim.

## Kết quả đã đo: PDS-01 S12

- **184** normalized accepted events, lấy **3** trong cùng incident/tenant.
  Original source refs, byte offsets, raw SHA-256, scoped IDs và membership
  được đối chiếu sau khi chạy. Tất cả citation IDs nằm trong retrieval scope.
- **1 Qwen / 8 ModernBERT** thật: 6 draft claims → 4 S2 → 6 S3;
  2 repairs được kiểm lại. Source-only omission candidates 20 → 18; không suy
  CFR/UCR/CSA hoặc chất lượng factual từ count hoặc citation validity.
- **94,00 giây** trong pipeline, gồm 52,31 giây generation, 30,31 giây model load,
  8,61 giây verification, 2,74 giây repair/reverification. Peak sampled RSS tổng
  **5.941.137.408 bytes** cho worker + Ollama tree, không phải unique physical
  RAM, VRAM, API/UI hay workload p95. Không đo throughput triển khai từ một case.
- [Summary](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-s12-replay-20261206-01/summary.json),
  [report private](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-s12-replay-20261206-01/report.json)
  và [manifest](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-s12-replay-20261206-01/manifest.json).

## Phần live được chuẩn bị, chưa chạy

[Template Splunk](../configs/fasttrack-splunk-readonly-plan.example.json) mặc định
disabled và không là config mà runtime hiện tại nhận. [Connector](../src/egis_soc/w8_splunk.py)
có TLS verification mặc định, endpoint export cố định, index/host validation,
timeout ≤30s, events ≤100 và response ≤1 MB; chỉ query các EventCode giới hạn
trong `XmlWinEventLog`. **Chưa** có enforcement cho custom CA pin, redirect policy,
max time window, source/sensor/tenant allowlist và exact membership ở connector này.
Không nối output transport trực tiếp vào verifier. FastAPI/Streamlit preview vẫn
chỉ synthetic; auth/saved-report tests không chứng minh authentication của Splunk.

Trước kết nối controlled pilot, owner cần (1) xác nhận endpoint/certificate,
effective search-only identity/index allowlist và cất token ngoài repo/chat;
(2) harden Ollama, hiện quan sát listener `::` dù client replay gọi
`127.0.0.1`; (3) cung cấp một incident đã triage từ homelab với UTC window, exact
membership, tenant/run lineage và privacy disposition. Ưu tiên export offline đã
được cấp quyền trước một bounded live read. Không VM/firewall/index/credential
changes, không kết nối live SIEM, không claim operational acceptance.
