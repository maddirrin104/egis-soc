# Phase 5 — batch quyết định nguồn và admission v1

**PROPOSED — chưa duyệt amendment.** Acquisition/quarantine đã được chủ dự
án cấp quyền trong chỉ thị Phase 5: §2.1 cho đúng tệp IoT‑23, §2.2 cho log
public thỏa các điều kiện của batch. Không cần cấp lại hai quyền đó. Không
có approval admission, privacy release, nhãn người hoặc quyền phân phối.

## 1. Một batch cần owner xem xét

| Hạng mục | Quyết định / chứng cứ cần bổ sung | Không đề nghị |
|---|---|---|
| **Phase5-Batch-Dev-Admission-v1** bên dưới | `Accept` / `Correct` / `Reject` cho đúng phiên bản. Nếu chấp thuận, ghim SHA-256 tài liệu và chọn phạm vi thử nghiệm private cho đúng candidate IDs đã review; vẫn cần các predicate nguồn. | Không amend protocol hiện hành, không mở protected, không duyệt labels qua nút duyệt policy. |
| **Cyber Czech/KYPO** — Zenodo 3746129 v1.0.0, `cz.muni.csirt.WinlogEntry.tgz`, 73.135.303 bytes, MD5 upstream `15a57cf0aa84bd5cb8cb2032dfe69a1d`, SHA-256 lưu local `02f03503981149cfde1635e43b1da024ab9ede27294a9be96783ba32a21c3771`, CC BY 4.0 | Ưu tiên một operator/owner-reviewed incident slice: xác nhận exact source locator, scope/segment + sensor/clock provenance, alert/triage reason, membership và loại trừ, tham chiếu lưu trữ, privacy/retention và permitted local purpose. Nếu chọn cohort validation, chỉ custodian trả disposition metadata về ancestry/non-overlap; người xem evidence lập reference trước mọi dự đoán. | Không xin tải lại. Không trộn hai ngày hoặc host/segment thành nhiều independent runs. Không duyệt Windows corpus toàn phần. |
| **IoT‑23** — CTU 34‑1 `conn.log.labeled`, 2.926.718 bytes, SHA-256 local `d69e49b2aae8c1bd33286936531658202dec47d989f0439bad3f8be180467a6e` | Bổ sung liên kết/chứng từ publisher rằng exact standalone file đã hash thuộc grant nào và allowed local research; cung cấp capture-export/sensor/clock attestation, privacy và exact scoped triage membership nếu muốn dùng làm incident. | Không xin tải lại, không yêu cầu owner tự thay thế quyền của publisher. Không lấy label flow làm verdict cho một incident. |
| **Các lead acquisition chưa đủ điều kiện** | Chỉ review batch sau khi có sẵn artifact-level rights, exact revision/size/hash, original-run/scope và custody. [Báo cáo nguồn](./phase5-dataset-admission-results-2026-12-06.md) ghi các exact leads và lý do không tải. | Không xin duyệt blanket Splunk/OTRF; không mở AIT/BOTSv3/SOCBED/protected để tìm overlap. |

## 2. Amendment đề xuất: Phase5-Batch-Dev-Admission-v1

**Hiện tại.** D-020 yêu cầu factual authorization riêng gắn với source,
rights, lineage, custody, boundary và identity trước A dùng thật; D-021
không tự cấp một profile REAL cho Zeek TSV hoặc Winlog đóng gói. D-026,
D-028/D-029 và D-043 là allowlist/phạm vi có tên, không phải quyền kích hoạt
nguồn bất kỳ. D-023 vẫn giữ quyền truy cập và lưu trữ private.
Không có đường tự động chuyển một raw capture sang admitted development
incident chỉ vì parse hoặc checksum PASS.

**Đề xuất.** Một batch review cho nhiều candidate, nhưng quyết định tường
minh gắn với **từng manifest/hash/incident ID**. Giữ source catalog, review
candidate và admitted ledger tách biệt. Cho phép research-defined boundary
khi nguồn cung cấp original exercise/run, timeline và ít nhất một
triage anchor có thể kiểm tra; publisher không bắt buộc phải có bản báo cáo
SOC hoàn chỉnh. Không dùng toàn bộ collection, window tùy tiện, label TTP
hoặc suffix tên capture để chứng minh incident. Mỗi row phải nêu scope
(bao gồm tenant/logical segment có căn cứ), clock domain, sensor mapping,
inclusion & exclusions, case reason, cùng byte/source locator có thể replay.
Một source alert là mốc review, không tự chứng minh attack success.

| Loại gate | Gate giữ nguyên | Có thể thực hiện tự động |
|---|---|---|
| Legal/security | Artifact rights/use/attribution, third-party restrictions, privacy disposition, approved retention, ACL/audit và no-egress. Rights conflict hoặc privacy unexplained là HOLD. | Bind URL/revision/size/publisher digest và local SHA-256; inventory dữ liệu nhạy cảm mà không ghi giá trị; kiểm ACL, path, isolation, receipt/audit head. |
| Scientific validity | Run/tenant/sensor/time/membership có căn cứ; phân biệt quan sát với suy luận; whole connected components, no-near-duplicate/no exposure; reference review độc lập trước predictions. | So clock domains, replay locators và membership, so exact/near duplicates trong các tập **được phép** truy cập, lập đồ thị và đề xuất vai trò; non-overlap UNKNOWN không thành PASS. |
| Source/owner | Một phê duyệt attributable cho exact artifacts/incident manifests, role, allowed-use và scope; owner hoặc reviewer có thẩm quyền xem xét triage/privacy và mọi exception thực tế. | Chuẩn bị một bảng batch, xử lý Accept/Correct/Reject/Ambiguous theo từng mục, kiểm lại hash sau correction; không tự gán người duyệt hoặc tự ký. |
| Engineering | Canonical profile đã duyệt, deterministic ID/replay, append-only manifest, quyền đọc đúng incident/tenant, không đổi frozen contracts. | Nếu **toàn bộ** authority/predicates đã đủ: chạy verifier độc lập, staged validation, seal hồ sơ rồi mới publish nội bộ con trỏ version; rerun idempotent theo digest, sai pin thì fail-closed. Không có fallback tự động sang runtime. |

**Guardrails không đổi.** Deterministic/AI proposals chỉ là
`NOT_GOLD`; nếu được duyệt dùng supervision thì chỉ train và thừa hưởng
lineage. Validation references cần người review source-first thật; cohort
selection/remediation không dùng lại làm fresh assessment. Final held-out
và OOD tiếp tục sealed; double annotation, blinding, adjudication, split,
metrics, denominators, calibration, thresholds và RQ1–RQ3 không đổi.
Không tự nhận ISO clock equality, effective denial, OS audit, no-overlap
hoặc publication rights từ SHA-256 và ACL alone.

**Phản hồi một lần:** ghi disposition amendment và, nếu có chứng cứ, đính
kèm exact triaged slice KYPO cùng source/clock/privacy metadata. Chỉ các
mục review thật mới được ghi nhận. Không gửi raw XML/tài khoản qua chat.
