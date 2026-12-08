# EGIS-SOC — batch quyết định nguồn, Dataset Sprint v1

**PENDING — không phải approval, human judgment, hay bộ incident.** Đây là
một batch duy nhất. Không yêu cầu review lại 20 facts/50 pairs đã được duyệt.
Chỉ yêu cầu các dependency làm thay đổi eligibility; không tải PCAP, binary
hoặc cả collection để tìm bằng chứng.

## 1. Ưu tiên: IoT-23, một tệp Zeek

Đề nghị **acquisition/quarantine only** đúng một tệp
[`conn.log.labeled`](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/IndividualScenarios/CTU-IoT-Malware-Capture-34-1/bro/conn.log.labeled)
của capture `CTU-IoT-Malware-Capture-34-1`. HEAD trả HTTP 200,
**2.926.718 bytes**, ETag `"2ca87e-60c44ac76eebd"`; đây không phải payload hash.
[Zenodo 4743746](https://zenodo.org/records/4743746) ghi CC BY 4.0 cho release
1.0.0; full archive 21.510.801.277 bytes **không** nằm trong yêu cầu.
Chưa có chứng cứ file rời trùng byte với member Zenodo; không kết luận quyền
tái phân phối tệp riêng hay model phái sinh từ license cấp record.

Cần owner xác nhận URL chính xác, local-only evaluation preparation, nơi
custody và retention/privacy/quarantine; không quyền normalize/admit, train,
score, công bố, egress hay cấp development/validation role. Sau acquisition được
duyệt, ghi actual size/SHA-256/UTC, đối chiếu publish/export policy, sau đó
xin disposition admission riêng nếu có đủ boundary evidence. Trước khi gán
vai trò, so whole component với ancestry danh mục đã dùng và custodian metadata
không chứa payload của protected cohorts.

| Mục hỏi source-first | Evidence hiện có | Đề xuất hiện tại, **không dùng làm S/C/I incident labels** |
|---|---|---|
| Tên và nguồn capture có xác định trên publisher? | README capture được tải riêng, SHA-256 `940e8778cba292b4c9d2f8b7e10d77976c8eccfc8b6b8bfa79faa53230203f7f`; ghi lab capture, device ID và timeline date/offset | S đối với phát biểu hẹp «publisher ghi tên capture/date/device». Chưa xác minh đồng hồ Zeek hoặc đồng nhất UTC cho membership. |
| Tệp Zeek có gắn với đúng session và được phép sử dụng để review? | Cùng publisher directory, README và HEAD; không có original file hash độc lập trong HEAD | I: cần mapping capture → export, version/range provenance, allowed-use và privacy review. |
| Có incident đã triage hoặc kết quả ảnh hưởng được chứng minh không? | Capture label và metadata không phải analyst triage hoặc proof of outcome | I: cần exact incident/tenant membership, evidence locators, source facts. Không suy ra C khi telemetry thiếu. |
| Đây có phải component validation độc lập? | Collection/network modality khác PDS; không thấy IoT-23 trong các source register/docs/manifests repo đã rà | I: cần audit non-overlap bằng ancestry và source evidence. Khác collection/device không tự xác nhận độc lập. |

Khi có một slice đủ điều kiện, source-first annotator làm fact inventory từ
evidence snapshot (không xem draft/predictions): evidence ID, field/time scope,
proposed S/C/I, rationale, observable/ambiguous, criticality và disambiguation.
Tách unknown/triage khỏi label. Sau đó giao một reviewer thật xác nhận; giữ
review source, identity và adjudication riêng. Không tạo bản ghi human giả.

## 2. Các nguồn chưa cần cấp lại quyền hoặc chưa đáng lấy payload

| Nguồn | Kết quả lượt tập trung | Chỉ cần bổ sung nếu muốn tiếp tục |
|---|---|---|
| BOTSv3 | Auth/native status receipt khớp digest inventory cũ. Native export count vẫn unknown, không có route xác thực dùng được; không thử login, không quét lại bucket. | Một route guest đã xác thực **hoặc** owner cung cấp scoped native export từ workflow offline hiện có; kèm original run/sensor, clock, tenant, triage membership, privacy. Không gửi credential trong chat; **không** cấp lại acquisition/privacy đã có. |
| SOCBED | Tải đúng aggregate `True Positives.fods` từ rev `c264060…`, Git blob khớp. Các sheet có labels Dataset/Data source/Iteration và thống kê deviations; không cung cấp receipt event→run/session/export/sensor hoặc UTC membership. 40 iteration locators và 422.649 raw occurrences không đổi; không rescan. | Một run-slice có manifest/receipt gắn exact export, source clocks và triage, privacy và lineage. Không yêu cầu duyệt toàn bộ corpus. |
| Splunk NVM | Chỉ tải metadata 407 bytes và Git LFS pointer của candidate mới. Revision `282ddc739c551822584515f10fc7849d1f736bba`, object 255.780 bytes, SHA-256 upstream `ee31bebad80056a8ffc9c289f85c852a437c7bbee21f495e7507926c01f9c4cb`. Apache-2.0 ở repo; metadata ghi `environment: custom` và generated flow event type. | DEFERRED: chọn lọc LFS khi có source-specific approval/custody và run/triage có thể kiểm. Không kết luận độc lập với Splunk lineage. D-026 A17/A18 vẫn thiếu disposition về continuity pin sequence 58; không lặp tải hoặc mở A14. |
| OTRF | Repository metadata rev `d9d40ef…` trả MIT và atomic/compound, không gỡ artifact-level MIT/GPL/third-party discrepancy. | DEFERRED: không ưu tiên hơn CTU cho tới khi exact artifact rights, applicable custody và protected Windows/APT non-overlap được giải quyết. |
| AIT-LDS v2.0 | Zenodo 5789064, CC BY-NC-SA 4.0; nhỏ nhất `russellmitchell.zip` 7.132.670.599 bytes, publisher MD5 được ghim. Có cùng testbed name với v2.1 đã dự trữ. | BLOCKED: custodian phải resolve ancestry/role với AIT v2.1; metadata không chứng minh khác run. Không tải, giải nén hoặc đổi vai trò AIT. |

Không dùng Splunk live/homelab. Không có sự kiện telemetry mới được normalize;
không có incident candidate có verified membership; các hàng trên là candidate
**source objects**, không phải bundles. Không dùng attack-step labels làm S/C/I
hoặc làm bằng chứng về compromise/execution/impact.

Biên nhận: [acquisition-receipt.json](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-sprint-source-screen-20261206-01/acquisition-receipt.json),
[candidate-quarantine.json](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-sprint-source-screen-20261206-01/candidate-quarantine.json)
và [manifest.json](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-sprint-source-screen-20261206-01/manifest.json)
(SHA-256 `6e9785caf1927fe7118cd25bd3a220783834b447707e33055d3c4eb100a990e9`).
