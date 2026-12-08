# EGIS-SOC — Source eligibility và validation tiers v1

**Quyết định:** Không tạo fresh assessment cohort khi chưa có nguồn thực sự đủ điều kiện. D03 giữ nguyên: 1.134 train-only, S/C/I = 417/361/356. 10 PDS bundles, 162.320 canonical members, một component phụ thuộc và 0 component gốc được xác nhận độc lập. Không D04, không retrain D03. Không mở payload test/OOD. Ghi nhận ngày 2026-12-06 dựa trên hồ sơ đã seal, không chạy lại review 13 items.

| Tier | Phạm vi | Điều kiện score | Hiện tại |
|---|---|---|---|
| 1 — observation-level development | Atomic S/C/I từ exact source observation; không suy incident outcome | Quyền evaluation cho artifact, raw locator/hash và scope, clock phù hợp, custody và privacy; role disjoint với train/exposed và không đụng protected theo metadata custodian | **NOT RUN** |
| 2 — incident-level development | Bundle đã admit, retrieval → summary → verification → repair | Bao gồm Tier 1 và manifest incident/tenant membership, original run/template/source grouping, source-first references | **NOT RUN** cho fresh assessment; PDS replay riêng chỉ là engineering |
| 3 — confirmatory | RQ1/RQ2/RQ3 đúng protocol | Protected custodian, independent human-reviewed gold, double annotation/adjudication, sealed design và inference gates | **NOT RUN** |

## Source eligibility / lineage

Nguồn: [delegated review amendment](phase5-delegated-ai-development-review-v2.md), [existing-data closeout](existing-data-reliability-closeout-2026-12-06.md), delegated sealed manifest `13439487d52d2e32c85fb828d639b5a3f374673e36bbb062db77d2bf0546b6cd`. Không diễn giải “no protected payload access” thành “đã chứng minh không overlap”.

| Nguồn | Căn cứ đã có | Disposition |
|---|---|---|
| KYPO exact observations | Rights basis của exact archive và raw locators; 11 accepted observation scopes; cùng một exercise, đã nhìn trong quá trình development | Chỉ observation QA NOT_GOLD; không dùng 17 reviewed labels làm fresh cohort. Unused scopes chưa có mapped tenant/sensor, privacy/role, non-overlap disposition đủ để score. |
| SOCBED Sigma/Windows | Hai scoped iterations có exact event joins, 40 indexed; 948 dispositions bảo toàn | HOLD. Quyền hiện có selection-only; chưa có granted evaluation use, privacy, role và run/clock/scope cần thiết. Không suy compromise từ Sigma. |
| PDS / 26 V2 scopes | D03 kế thừa D02 và authorized train-only V2 ancestry; exposed-150 chung PDS lineage dù kiểm tra exact IDs trước đây không thấy overlap | TRAIN/EXPOSED; không nới 26 restricted scopes. S04/S09 không có bằng chứng admission mới. |
| D026, IoT-23, OTRF O5, BOTSv3 | Các receipt không bổ sung continuity, exact rights/source mapping hoặc native scoped export cần thiết | HOLD; không thêm audit/scan hoặc tải dữ liệu. |
| Protected roles | Không truy cập AIT/test/OOD; overlap ngoài metadata không biết | Không sử dụng. |

**Một bounded alternative:** kiểm tra có guest offline/disposable đã được owner chỉ định với instrumentation và quyền đọc Windows Security hay không. Không có xác nhận cho một guest cụ thể; không coi VM đang chạy hay một listener là authorization. Collection **NOT RUN**. Không tạo VM hoặc đổi host configuration.

## Collection package có thể chạy

[scripts/collect_benign_lab_telemetry_v1.ps1](../scripts/collect_benign_lab_telemetry_v1.ps1), SHA-256 `e71059b57ec5b416a1d4f769ff0724381b092a69e2bdbc6d2473edf484c3334b`. PowerShell parser PASS; execution NOT RUN. Owner chỉ cần cung cấp/chỉ định **một disposable offline Windows guest với tài khoản test**, đường dẫn custody và mã authorization; không gửi mật khẩu. Điều kiện: Windows PowerShell 5.1+, Security log đọc được, Audit Process Creation (Success) và Include command line đã bật, NIC ngắt, đồng hồ UTC có thể đối chiếu, không shared production data, thư mục private local có ACL. Chạy trong guest:

~~~powershell
.\scripts\collect_benign_lab_telemetry_v1.ps1 -EnvironmentId '<guest-id>' -AuthorizationId '<receipt-id>' -PrivateOutput '<existing-private-folder>' -AuthorizedOfflineDisposableGuest
~~~

Chỉ hai tiến trình local `cmd.exe /d /c echo` với run nonce; quan sát phải khớp process ID, SID, executable, token, provider/channel và record watermark. Không export log không khớp, không dùng expected action làm bằng chứng actual. Lưu pre-execution plan, UTC timestamps, SHA-256 của exact XML export, raw member/record IDs và unresolved coverage. Collection nhỏ này không tự tạo 100–300 items hay nhiều component độc lập. Trường identifier trong exact raw cần private custody; lọc export quyền sử dụng trước chuyển ra guest. Không thêm hành động tấn công.

## Khi có lawful evidence mới, trước scoring

1. Xác nhận per-artifact evaluation rights, exact digest/locator, scoped evidence và privacy; tạo provenance cho original run, environment, sensor/clock, collection và concrete template. Freeze assignments sau khi custodial metadata xác nhận không overlap; shared template/run/ancestor là một component.
2. Chọn observation theo deterministic scoped roster **trước khi xem outputs**, sau đó viết atomic claims và S/C/I source-first. Missing ≠ contradiction. Ghi actual actor, UTC, evidence rationale, manifest SHA-256, `AI_AGENT` hoặc `DETERMINISTIC_QA`, `OWNER_DELEGATED`, `NOT_GOLD`. Không tự ký attestation của publisher/custodian.
3. Freeze immutable cohort labels/IDs/evidence memberships, candidates và [selection policy](../configs/final-reliability-development-v1.json); scope một component chỉ được descriptive, không broad generalization. Ghi thresholds/decision rule cụ thể và role trước khi mở bất kỳ fresh predictions. Không đưa cohort validation vào training.
4. So sánh cùng population, giữ representation/backend khi đổi fusion; FSR và S recall được xét cùng proof integrity, failure, abstentions, review policy. Không lựa chọn vì exposed Macro-F1, không calibrated thresholds từ cohort đang chấm. Nếu cohort ảnh hưởng mô hình thì chuyển sang tuning, không gọi untouched. Không coi các tiers thay thế lẫn nhau.
