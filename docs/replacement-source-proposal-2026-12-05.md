# BOTSv3 replacement source proposal

**PROPOSED — metadata-screened, NOT acquired, NOT qualified.** 05/12/2026.
SOCBED giữ HOLD sau final bounded qualification; không lặp full-event/overlap audits.

## Exact source and transfer scope

| Trường | Giá trị đã xác minh |
|---|---|
|Publisher|[splunk/botsv3](https://github.com/splunk/botsv3)|
|Documentation revision|`5f556f8b4c4ce0bd7498e642fdb52801e89bee0f`|
|Version|Boss of the SOC dataset version 3; pre-indexed Splunk dataset|
|Payload file list|**Một file duy nhất:** `botsv3_data_set.tgz`|
|Exact payload URL|https://botsdataset.s3.amazonaws.com/botsv3/botsv3_data_set.tgz|
|Size|Publisher 320.1MB; HEAD Content-Length **335251397 bytes**, khoảng 319.72MiB|
|HEAD version metadata|Last-Modified `2020-06-01T19:42:59Z`; multipart ETag `449754311eb35ba52ea57e8b41327632-20`|
|Publisher checksum|README MD5 `d7ccca99a01cff070dff3c139cdc10eb`; multipart ETag không phải content MD5|
|SHA-256|Chưa có verified payload SHA-256; phải tính sau acquisition và trước admit|
|Metadata file list|[README.md](https://github.com/splunk/botsv3/blob/5f556f8b4c4ce0bd7498e642fdb52801e89bee0f/README.md), [LICENSE](https://github.com/splunk/botsv3/blob/5f556f8b4c4ce0bd7498e642fdb52801e89bee0f/LICENSE), HEAD receipt|
|License basis|CC0-1.0, không bảo đảm third-party rights/privacy clearance|

Phiên này chỉ đọc repository metadata/README/license và gửi **HEAD**, không GET
payload. Revision pin documentation không làm S3 URL trở thành immutable object.
MD5 dùng kiểm tra publisher consistency, không phải chữ ký xác thực hay SHA-256 pin.
Nếu sau grant checksum/length thay đổi, giữ quarantine và xin disposition, không
tự thay expected checksum.

## Feasibility and role isolation

README liệt kê `wineventlog`, Sysmon operational XML và nhiều cloud/network sources.
Dataset được phân phối pre-indexed, không phải JSONL trực tiếp. Publisher nêu
Splunk Enterprise **7.1.7** và exact add-on versions, ví dụ Microsoft Windows **4.8.4**,
Microsoft Sysmon **8.0.0**; compatibility với bản hiện tại chưa kiểm tra. Không cài
software cũ lên live homelab hoặc tự restart Splunk. Cần isolated disposable offline
loader do owner vận hành; software/license/install authority riêng, không nằm trong
payload grant giả định. Uncompressed disk/RAM requirement chưa xác minh; 320.1MB
compressed không chứng minh phù hợp 4–12GB deployment.

| Evaluation role | Verdict và prerequisites |
|---|---|
|A Fresh development selection|CONDITIONAL: pin acquisition/export, triage một unused run/component/incident, xác minh timeline/clock/tenant, license/privacy, exposure/ancestry và genuine source-first facts/atomic S/C/I|
|B Independent operational acceptance|NOT READY: chỉ dùng whole component hoàn toàn disjoint với selection/tuning; nếu source chỉ một shared-lineage component thì dành toàn source cho **một** role, không random-split events/windows để đóng hai gates|
|C Formal RQ3 OOD|NOT QUALIFIED: cần protocol-compliant Environment B independence, unused/reserved role, frozen paired population, genuine gold và statistical gates; khác tên corpus không tự chứng minh independent environment|

README là dataset/CTF documentation; không cung cấp cho phiên này một reviewed
incident-membership manifest hoặc đầy đủ actual run/clock/ancestry proof. Scenario
và CTF answers nếu được cung cấp sau này vẫn không phải claim-level S/C/I gold.
Không hứa acquisition tự giải quyết qualification. Metadata BOTSv3 đủ để lập proposal;
chưa cần screen thêm hai nguồn fragmentary để thay thế các gates còn thiếu.

## Concrete owner decision for acquisition

Nếu chọn route này, owner cần cấp **grant mới, source-specific**, chỉ cho file/URL
và version metadata ở trên, tổng payload budget tối đa **340000000 bytes cho một
lượt** cộng metadata allowance riêng. Budget cũ còn 51518502 bytes, không đủ;
không tự chuyển budget từ reserved Windows hoặc retry vượt grant. Mỗi response
attempt tính vào budget, kể cả failed transfer; thay đổi identity phải dừng.

Đề xuất custody: restricted local academic/development storage dưới private parent
hiện có; archive immutable sau hash verification; không raw redistribution/upload,
không execute nội dung archive, credential/sensitive-command review trước export.
Owner phải xác định retention/deletion date và người chịu trách nhiệm privacy.
Chưa tạo hoặc kích hoạt grant; không acquisition trong phiên này.

Sau acquisition được duyệt: verify size + publisher MD5 + newly computed SHA-256;
inventory offline/quarantine; xác định whole-lineage components rồi **chọn đúng một
role trước candidate inference**; tạo bounded canonical export với raw/event locators,
UTC metadata và source provenance; source-first human review. Nếu không xác minh
được boundaries/independence, giữ HOLD, không tạo artificial incidents.

Lựa chọn tối thiểu để tránh leakage: BOTSv3 whole component dành A selection;
acceptance dùng một nguồn unused khác được cấp quyền và qualify riêng. Không mở
AIT-B hoặc Windows-APT reserved để đáp ứng proposal này.
