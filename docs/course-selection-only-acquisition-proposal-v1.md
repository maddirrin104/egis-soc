# EGIS-SOC — Hồ sơ quyết định nguồn selection-only v1

**Đề xuất, chưa duyệt nguồn mới.** Gate A **FAIL** với nguồn hiện có; không có
selection hoặc candidate freeze. [Kiểm kê theo bundle và nguồn](../experiments/course-selection-source-inventory-v1.json)
là metadata đã đối chiếu, không phải dữ liệu đầu vào mô hình.

## Quyết định cần owner

1. **Ưu tiên: cung cấp 12–24 bundle đã triage từ ít nhất 3 collection/template
   lineage mới, tương thích Environment A.** Dùng các export *đã có* từ kho
   offline do owner quản lý, không kết nối live hay chạy giả lập tấn công. Đề
   xuất telemetry Windows Security/Sysmon và một nguồn quan sát mạng nếu có.
   Nguồn chưa được cung cấp; quyền sử dụng là giấy phép nội bộ có chữ ký của chủ
   nguồn, không suy từ quyền truy cập. Owner cung cấp manifest ký/xác nhận:
   collection, run, sensor/export identity, template gốc, incident/tenant,
   cửa sổ UTC và clock semantics, raw/event membership, SHA-256, quyền riêng tư
   và điều kiện lưu giữ. 12–24 bundle không đồng nghĩa số lineage độc lập.
2. **Dùng lại quyền BOTSv3 nếu metadata bổ sung có sẵn.** Archive CC0-1.0 đã
   có SHA-256 `734b7af174347a1c0bda8bec4ed5d2e073c6075d98ff07cafac55c75b5153df1`;
   không tải lại, không xin lại quyền acquisition/privacy. Owner có thể cung
   cấp export đã giới hạn scope và hồ sơ triage/run/sensor/clock/tenant/membership
   từ bản sao offline. Quyền selection-only đã có, nhưng native export vẫn
   NOT RUN và chưa có bundle đủ điều kiện. Coi toàn bộ archive là **một** thành
   phần ancestry bảo thủ; không chia cùng archive thành tuning/selection, không
   tự dùng một lineage làm toàn bộ selection.
3. **Phương án công khai bổ sung, chỉ acquisition:** duyệt riêng [IoT-23
   CTU34-1 Zeek conn.log.labeled](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/IndividualScenarios/CTU-IoT-Malware-Capture-34-1/bro/conn.log.labeled),
   [release DOI 10.5281/zenodo.4743746](https://doi.org/10.5281/zenodo.4743746).
   Metadata đã ghi nhận 2.926.718 bytes và CC-BY-4.0 ở cấp release; cần xác
   nhận giấy phép áp dụng cho đúng standalone file, source identity, và owner
   custody trước khi tải. Đề xuất tối đa 3.000.000 bytes một lần cho đúng file,
   xác minh size và SHA-256, chưa có hash payload. Một capture mạng, tối đa
   một thành phần candidate trước audit; không cung cấp process/registry
   witnesses, không đủ một mình. Không dùng trường malware/CTI hoặc answer
   key làm nhãn claim. Không capture, chạy payload hoặc trao đổi dữ liệu thô.

Không đọc lại quarantine raw, không thay grant khác, không lấy AIT/Windows
reserved, và không mở Environment B. Không cần phê duyệt lại các quyền đang có.
Nếu owner chỉ cung cấp nguồn đã phơi nhiễm, cần một quyết định **Path C** riêng:
exploratory debugging có disclosure, không dùng cho fresh selection, H1 hoặc
deployment. Chưa kích hoạt Path C.

## Intake và phương pháp selection dự kiến

- Namespace riêng `EGIS-COURSE-SELECTION-V1` trong private development custody;
  raw chỉ đọc, không upload/redistribute. Receipt lưu publisher/custodian,
  acquisition UTC, byte hash, notice, chain of custody, role, và lý do
  triage. Owner xác nhận retention/privacy và quota đề xuất 1 GiB cho
  projection/annotation ngoài raw. Hash pin snapshot trước annotation.
- Liên kết whole components qua archive, run, sensor/export, template, replay,
  evidence lineage, canonical event-ID, raw hash, digest chuẩn hóa không gồm
  scoped ID, và fingerprint gần trùng cho claim/slot/clock. So với cả 1.335
  train pairs, các corpus train-designated, development đã phơi nhiễm và
  catalog lịch sử được phép. Kiểm tra thủ công các cặp gần trùng; không coi
  lexical overlap bằng 0 là bằng chứng độc lập. UNKNOWN ancestry không được
  admit; được chuyển sang diagnostics nếu được phép.
- Assign theo whole component **trước** làm claim: tuning, grouped selection,
  và reserved engineering check nếu đủ nguồn. BOTSv3 chỉ selection. Không dùng
  protected test hay retrospective để chọn. Nếu không thể tách tuning và
  selection, chỉ chạy một cấu hình đã khóa trên selection, không chỉnh theo
  kết quả. Nếu điều chỉnh, cần roster mới; roster cũ đổi trạng thái exposed.
- Mục tiêu 180–360 cặp là dự kiến, không là phép tính power hay quota để tạo
  paraphrase. Giữ tách natural verifier-blind drafts, source-derived
  diagnostics, authored contrasts và synthetic tests. Ghi provenance claim,
  permitted IDs, exact spans, obligations, S/C/I, rationale và ambiguity.
  Thiếu evidence ghi I; C phải có direct refutation trong đúng subject/role.
  Annotator không xem predictions; có thể dùng owner-delegated NOT_GOLD,
  không gắn nhãn independent human gold nếu chưa có người thực hiện.
- Seal inputs, danh sách groups, resource budget và criteria trước inference.
  Reference file lưu riêng với quyền scorer, verifier chỉ đọc claim/evidence.
  Báo cáo count theo component và label, coverage đối với cases rules không
  giải được, ambiguity và no-ceiling checks. Không dùng selection cho train,
  cập nhật riêng danh mục exposure sau scoring.
- Điều kiện chọn: cùng checkpoint/tokenizer, cùng evidence và views với exact
  ML; exact sound rules thực thi cùng logic như hybrid; so thêm gate mạnh
  lịch sử. Yêu cầu net correctness dương so với cả exact ML và exact rules,
  không tăng false S/C, không tăng quyền release, không scope/technical
  failure; kiểm tra đầy đủ evidence sufficiency, temporal/semantic-hard và
  các ngưỡng frozen applicable. Trong các cấu hình đủ điều kiện: xếp theo
  Macro-F1, rồi ít false S, ít false C, rồi p95 latency thấp hơn. Không
  suy ra PASS khi mẫu thiếu lớp/metric undefined.
- Sản phẩm intake: source/license manifest, lineage graph/overlap receipt,
  grouped roster, reference provenance và tệp freeze. Sau khi có manifests
  thực sự, chốt budget/criteria và pin hash; **chưa freeze roster vắng mặt**.
  Không đổi historical manifests, training pairs, nhãn, denominator, ngưỡng,
  lock mặc định hay RQ2 evidence route.

**Owner có thể trả lời một lần:** cung cấp manifest/export offline cho nguồn
ưu tiên (hoặc BOTSv3), chỉ định quyền local selection-only và retention, hoặc
duyệt riêng exact IoT-23 transfer với privacy custodian đã ghi. Nếu chỉ chuyển
sang exploratory, phê duyệt đúng amendment đó; không ngầm hiểu là nghiệm thu.
