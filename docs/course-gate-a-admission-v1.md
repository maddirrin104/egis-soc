# EGIS-SOC — Thực thi admission và Gate A

**Gate A: FAIL.** Có dữ liệu thật mới và ba nhóm nguồn đang thẩm định,
nhưng **0 bundle được admit và 0 lineage component đủ điều kiện selection**.
Không gán role, không tạo reference selection, không tạo grouped manifest
hay pre-score seal, và không chạy Phase 2–5. Gate A không được nâng lên
từ số tệp, số host hoặc kết quả preflight.

[Aggregate và SHA-256 receipts](../experiments/course-gate-a-admission-v1.json)
· [Hồ sơ Path B trước sprint](course-selection-only-acquisition-proposal-v1.md).

## Đã acquisition và qualification

| Nguồn | Byte và phương pháp thực tế | Kết quả qualification | Disposition |
| --- | --- | --- | --- |
| **Cyber Czech/KYPO**, Masaryk University, [Zenodo 3746129](https://zenodo.org/records/3746129), CC BY 4.0 | **1.985.434 bytes** auxiliary-material.tgz, đối chiếu size, MD5 của publisher và local SHA-256. Không tải lại Winlog 73.135.303 bytes. | Dùng official NetJSON topology và replay đúng locator Phase 5 review; case-level check bên dưới. | Một exercise tháng 3/2019. Có mapping tốt hơn, chưa có exact incident membership/role. |
| **CSE-CIC-IDS2018**, CSE/UNB, [license & provenance](https://www.unb.ca/cic/datasets/ids-2018.html), [AWS registry](https://registry.opendata.aws/cse-cic-ids2018/) | Parent Wednesday-14-02-2018 logs.zip **140.178.796 bytes**. Không tải full ZIP: conditional HTTP 206 với ETag và Content-Range, ZIP CRC32, size và SHA-256 trên **4 EVTX** tổng **11.812.864 bytes** sau giải nén. Bốn member chọn trước phân tích: tên đầu tiên mỗi mẫu hostname sau khi bỏ IP suffix. Exact ZIP offsets, checksums, names nằm trong receipts nội bộ. | Windows native Get-WinEvent trên file offline đọc **16.041 records**, không trùng source coordinate bên trong member. Chứa event có trước ngày archive; không dùng cả file làm incident. Không quan sát được auth events trong bốn member đã chọn. Source-first pass System xác định **2 candidate 7045**, mỗi candidate có một row trong bounded same-service window; không suy diễn service đã chạy hoặc liên quan attack schedule. | Một collection bảo thủ, không coi bốn host là bốn run. Cần scope/tenant mapping và incident membership vượt quá anchor. |
| **LLNL Wintap ACME3**, [publisher release](https://gdo-wintap.llnl.gov/data/newdocs/) và [data dictionary](https://gdo-wintap.llnl.gov/data/newdocs/datadict/) | Bốn object trong partition ACME3/stdview-20231109-20231111: [host](https://gdo168.llnl.gov/data/ACME3/stdview-20231109-20231111/host.parquet) 4.936 B, [host_ip](https://gdo168.llnl.gov/data/ACME3/stdview-20231109-20231111/host_ip.parquet) 2.690 B, [process_net_summary](https://gdo-wintap.llnl.gov/data/ACME3/stdview-20231109-20231111/process_net_summary.parquet) 466.250 B, [process_exe_file_summary](https://gdo-wintap.llnl.gov/data/ACME3/stdview-20231109-20231111/process_exe_file_summary.parquet) 169.576 B. Publisher nêu Creative Commons 4.0 và cho nghiên cứu; ghi công LLNL, không suy diễn biến thể license hay quyền phân phối riêng. | **26 host / 26 interface / 3.102 process-network summary / 2.539 executable-file summary**. Cả 3.102 summary khớp đúng host+agent, khóa host/agent/PID không trùng, timestamps UTC có thứ tự. Một row source-first hash-bound, không join summary theo executable basename hoặc suy individual connection từ aggregate. | Một ACME3 collection, không đếm lại theo host/period. Object granular 79.164.584 B tải chậm, dừng sau 12.582.912 B, giữ partial riêng, không dùng. Chuyển sang hai summary đã pin đủ byte; direct/range copies có hash giống nhau. Thiếu case/run membership để admit. |

Tổng **9 object hoàn chỉnh duy nhất** (8 object log/telemetry/host metadata và
1 auxiliary KYPO), **14.441.750 bytes** sau giải nén EVTX. Tổng byte payload
quan sát được trên đường truyền, gồm range retries và phần LLNL đã giữ:
**16.915.793**; không tính HTTP overhead hoặc byte dở đang trong socket.
Không tải lại Winlog hay IoT-23/BOTSv3 archive. Không dùng partial
Parquet, không mở PCAP hoặc malware binary. Không ghi raw/XML/host
identifiers hoặc dữ liệu nhạy cảm vào Git.

### KYPO: đã giải quyết predicate nào?

- **Identity và rights:** publisher liệt kê exact Winlog và auxiliary
  cùng CC BY 4.0. Receipt Winlog SHA-256
  02f03503981149cfde1635e43b1da024ab9ede27294a9be96783ba32a21c3771;
  auxiliary SHA-256
  b1659e600af923446d33fa05c7ac22ee1fe4f6792a224d9ced1d57b78a82226c.
  Đối chiếu [data paper](https://is.muni.cz/publication/1658076/2020-DiB-traffic-log-data-cyber-defense-exercise-paper.pdf)
  và receipts acquisition, qualification, EOF/CRC, delegated review:
  **2.901.154 Winlog envelopes**, 11 observations ACCEPT ở mức phát triển,
  không phải 11 incident. Phạm vi data paper là một exercise với hai
  receipt intervals và các Blue Team segment tách nhau nhưng chung
  cấu hình/template; không tách thành nhiều independent lineages.
- **Sensor và clock:** paper mô tả Winlogbeat → central Logstash. Hash
  và replay **12 exact locators** đã review, không quét lại toàn corpus.
  Cả 12 có sender khớp đúng một entry trong 167 topology nodes. **10**
  khớp đồng thời XML Computer, Beat hostname, envelope hostname; **2**
  không khớp cả ba, giữ unresolved thay vì tự suy alias.
  Central receipt và Windows event time bằng nhau đến mili giây cho
  12 locator; đây không phải xác nhận NTP, cross-host sync hay offset bằng 0.
- **Scope/triage:** projection hiện có replay một số event và hai
  quan hệ fail→success đã review, không chứng minh cùng session,
  account compromise hay đủ membership của incident. Collector sender và
  physical topology không tự cấp quyền tenant. Topology/schedule là
  chứng cứ nguồn để định vị; không đưa schedule labels vào reference
  S/C/I. Hai locator có mapping conflict không được dùng làm witness.
- **Authority:** Phase 5 Batch v1 **đã** được approve trong quyết định
  PHASE5-DELEGATED-R1-20261206; v2 cho phép
  AI_AGENT / OWNER_DELEGATED / NOT_GOLD source-first review khi đủ
  predicate, không cần 11 human clicks hoặc phê duyệt lại amendment.
  Quyền đó không tự xử lý privacy disposition, exact membership,
  canonical source profile hoặc role của source mới.

### IoT-23 CTU34-1: tiến triển từ nguồn chính thức

[Dataset README](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/README.html)
dẫn CC BY 2.0 và liệt kê đúng capture; [publisher](https://www.stratosphereips.org/datasets-iot23)
nêu chính xác đường dẫn standalone theo từng capture. [Capinfos chính thức](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/IndividualScenarios/CTU-IoT-Malware-Capture-34-1/2018-12-21-15-50-14-192.168.1.195.capinfos)
chứng minh một capture Ethernet, 233.865 packets, microsecond precision.
Sau khi đối chiếu CET từ README, first/last packet time khớp first/last
flow time ở receipt Zeek trước. Capinfos không tự ghi timezone; đây là
corroboration, không phải sensor/host clock attestation. README định danh
origin device RPi02, không xác nhận sensor ID hoặc bản build Zeek của đúng
standalone bytes.

**HOLD:** [folder README](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/IndividualScenarios/CTU-IoT-Malware-Capture-34-1/README.md)
vẫn yêu cầu authorization, [Zenodo 4743746](https://zenodo.org/records/4743746)
CC BY 4.0 chỉ liệt kê full tarball, không chứng minh cùng standalone bytes
đã thay vào năm 2023. Không tải lại file 2.926.718 B sha
d69e49b2aae8c1bd33286936531658202dec47d989f0439bad3f8be180467a6e;
chưa có tenant/membership/clearance để mở raw hoặc qualification sequence
mới. Câu hỏi đúng cho Stratosphere Lab ở hồ sơ owner bên dưới.

### BOTSv3: native route đã kiểm tra

Existing authorized **staged complete bucket** có manifest từ archive pin
734b7af174347a1c0bda8bec4ed5d2e073c6075d98ff07cafac55c75b5153df1.
Host không có Splunk service/process hay binary ở PATH/các Windows install
paths đã kiểm. Ubuntu WSL được liệt kê, nhưng không có distro đang chạy;
không có Docker CLI hay đã xác minh compatible loader. Không start
distro/VM, install Splunk/app, mở live Splunk hay thử SSH. Phân tích gzip/
rawdata hiện có không làm ra native row+index metadata một cách đã xác
minh. SSH không bắt buộc: bản sao offline với compatible binary đã cài,
hoặc owner mở local VMware guest console và chạy on an isolated copy,
đều là đường hợp lệ nếu không ảnh hưởng live indexes.

### Leads không acquisition

[COMISET](https://zenodo.org/records/15375146) có Windows Security
event data nhưng ZIP LAB nhỏ nhất được liệt kê 4,9 GB, ngoài budget.
[ToN_IoT](https://research.unsw.edu.au/projects/toniot-datasets) hữu dụng
cho network/Linux; Windows Performance Monitor không thay thế auth/
process evidence. [Digital Corpora](https://digitalcorpora.org/) cho phép
nghiên cứu public disk/memory/PCAP, nhưng chưa thấy exact standalone
endpoint member phù hợp trong budget. CSE‑CIC‑IDS2018 đã thay cho việc
lặp lại route network-only CICIDS2017 không pin được. Giữ OTRF/reserved
holds riêng; không mở hoặc kết luận non-overlap dựa trên tên nguồn.

## Incoming preflight, overlap và selection

- CLI nhận **28 entries thực**: KYPO 22, CSE 4, LLNL 2. Tổng **3 whole
  components HOLD**, không phải ba component đã chứng minh độc lập.
  Schema dùng kind incident để biểu diễn root của hồ sơ review, không phải
  admission. Không đặt normalized-text hash giả cho source row thiếu
  text cùng chuẩn so sánh; do đó preflight vẫn báo incomplete fingerprint.
- Exact review trên 14 Windows observations so với **165.306 normalized
  admitted EGIS records** (không truy cập raw reserved): **0** trùng coarse
  provider/channel/event ID/UTC millisecond; **0** trùng hash byte cho
  KYPO. CSE digest XML serialization không tương đương raw source-byte
  hash, chỉ được báo như kiểm tra bổ trợ. Non-overlap ở các signature này
  không phải proof rằng lineage/catalog đều độc lập.
- Lexical SequenceMatcher và DistilRoBERTa pinned mean-pooled cosine:
  **7 descriptor loại event** so với **1.335 train + 168 dev claims**;
  normalized exact hits **0**, lexical max **0,397**, semantic nearest
  top **0,950–0,968**. Các điểm cao chỉ dùng xếp ưu tiên review (văn bản
  ngắn cùng loại chức năng), **không threshold hay kết luận duplicate/
  clearance**. Không chạy RQ hay verifier, không áp dụng semantic cho
  LLNL summary như Windows Event ID, chưa có catalog semantic đầy đủ
  cho historical/protected/hard cases.
- DACL cơ bản trên private custody: không có Allow principal ngoài
  owner/SYSTEM/Administrators và không reparse point. SACL test trả
  PrivilegeNotHeldException; auditpol File System trả 0x522. Không suy
  audit/retention verification từ DACL, không đổi ACL/policy/credential.
- Không có role, proposal nhãn chính thức, class coverage hay prescore
  seal. Các source observations được giữ tách khỏi independent gold.
  Không thêm approval click cho nhãn NOT_GOLD sau khi scope hợp lệ.
  Mục tiêu Path B 12–24 bundles từ ít nhất 3 lineage là mục tiêu intake
  dự kiến; không hạ tiêu chuẩn chỉ vì đã thấy 3 collection ứng viên.
  Không tự kích hoạt Path C hoặc amendment.

## Hồ sơ owner-action duy nhất

Chỉ yêu cầu các quyết định/attestation bên dưới nếu nguồn tương ứng
được dùng tiếp; không yêu cầu chủ dự án tải lại, normalize, làm overlap
audit hay duyệt lại v1/v2. Hai tuyến được ưu tiên để gỡ ngay là
**KYPO source-scope** và **BOTSv3 scoped native export**, đồng thời
xác nhận scope chọn lọc CSE/LLNL nếu owner muốn dùng.

1. **KYPO exact scope / privacy / role (Phase5 v1/v2, D-020/D-023).**
   Dùng manifest SHA trong [aggregate](../experiments/course-gate-a-admission-v1.json)
   và hồ sơ nội bộ kypo-topology-assessment.json /
   kypo-forwarder-role-crosscheck.json. Xác nhận hoặc chỉnh disposition
   do owner/custodian chịu trách nhiệm: logical tenant/team cho exact
   observation scope và retention/no-egress cho projection, không phải
   mọi Winlog. Nếu không có alias/attestation cho hai locator bất đồng,
   giữ loại chúng khỏi phần candidate được xét trước scoring. Để lại
   event witness review, canonical ID/scope checks và exact membership
   compilation cho agent; nguồn phải có căn cứ ranh giới/loại trừ trước
   khi compilation hoàn tất.
2. **CSE/CIC và LLNL source-scope decision.** Review exact member receipts
   và proposed boundary từ CIC System 7045 thay vì chấp thuận toàn daily
   log; xác nhận tenant/run và incident context phù hợp, loại pre-window
   records. Với ACME3, cần scenario/capture→host+agent mapping hoặc một
   source-triaged bounded slice có source witness, không dùng một process
   summary hay label graph làm incident. Xác nhận source-specific
   local selection-only/privacy/retention nếu bằng chứng đạt; agent
   sẽ xây exact replay manifest và so chồng lặp từ source tư liệu.
   Nếu nguồn chứng minh được research-defined boundary dưới v1/v2,
   dùng route đó thay vì đòi publisher phải có original SOC report.
3. **D-023 và reserved catalog.** Cung cấp kết quả custody/audit đã xác
   minh từ owner/custodian có quyền đọc SACL cho exact private root;
   kiểm tra read-only bằng auditpol /get /subcategory:"File System"
   và Get-Acl -Audit trên root được duyệt. Cung cấp metadata disposition
   về protected source/collection/role collisions; không cung cấp hoặc
   unseal held-out payload. Nếu có course-private exception đã phê duyệt,
   chỉ dùng exact scope có receipt, không tự suy từ current DACL.
4. **IoT‑23 nếu tiếp tục.** Câu hỏi cho
   [Stratosphere Lab](mailto:stratosphere@aic.fel.cvut.cz):
   “For the standalone CTU-IoT-Malware-Capture-34-1/bro/conn.log.labeled
   object (2,926,718 bytes; SHA-256
   d69e49b2aae8c1bd33286936531658202dec47d989f0439bad3f8be180467a6e),
   does the dataset license authorize local academic reuse of these exact
   bytes despite the capture README's authorization notice; which version
   of the license applies? Can you identify the capture sensor, clock
   basis, and exact Zeek export revision or manifest?” Không gửi dữ liệu
   thô, không tự liên hệ bên ngoài từ phiên này.
5. **BOTSv3 exact native export — không xin duyệt lại grant.** Trên local
   VMware guest console hoặc shell đã xác thực của một **isolated,
   compatible, existing Splunk loader**, giữ originals; dùng bản COPY
   của db_1534778280_1534776480_307 đã pin trong native-export-stage.
   Xem version và xác nhận binary support trước khi export. Chỉ export
   staged OFFLINE bucket copy, không chỉnh index/app hoặc SIEM live:

~~~sh
"$SPLUNK_HOME/bin/splunk" version
"$SPLUNK_HOME/bin/splunk" cmd exporttool \
  '<private-copy>/db_1534778280_1534776480_307' \
  '<new-private-output>/bucket307.csv' -csv
sha256sum '<new-private-output>/bucket307.csv'
~~~

   Mẫu chưa chạy, syntax phải được đối chiếu với installed version.
   Giữ multiline-safe CSV, exit code/stderr, actual headers,
   hash/rows/version, archive/bucket copy SHA-256 và source ordinal;
   cần _raw, _time, host, source, sourcetype (hoặc mapping native
   equivalent) và locator nếu có; giữ _indextime riêng nếu có.
   Đi cùng exact source-triaged boundaries, inclusion/exclusion, clock,
   run/scenario, sensor, tenant và privacy disposition. Đặt CSV và
   hash-bound manifest trong thư mục riêng mới dưới
   D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1;
   không gửi credential, không upload raw. Sau khi có export, agent
   xác minh CSV schema/digest/bucket provenance tại chỗ và tạo hai
   manifest metadata cho lệnh dưới đây; không coi bucket/time window
   là independent group.

## Lệnh tiếp tục và bằng chứng

Dùng venv project, PYTHONPATH=src;scripts;tests;. Phiên này dùng folder
private course-gate-a-admission-20261207-01; receipts có hash trong
aggregate. Đã chạy với incoming-qualified-projections.json và
partial-exposure-catalog.json pin từ phiên trước; với incoming mới thay
digest bằng trusted manifest SHA và dùng catalog do custodian xác nhận:

~~~powershell
python -B scripts/course_selection_intake_v1.py --incoming <incoming-metadata.json> --incoming-sha256 <trusted-incoming-sha> --exposure-catalog <catalog.json> --catalog-sha256 <trusted-catalog-sha> --output <new-private-preflight.json>
~~~

Sau HOLD→đủ điều kiện: xây incident membership/operational facts trước
prediction; gán whole-component selection-only; thực hiện blind
owner-delegated proposals NOT_GOLD với evidence refutation tường minh
(missing evidence là I, không phải C); xác minh train/dev/historical/
protected overlap và class coverage, sau đó khóa roster, strata và
pre-score seal trước scoring. Không chuyển AUTH, privacy hoặc lineage
UNKNOWN thành PASS.

Thực thi đã xác minh: KYPO publisher digest/replay, 4 EVTX ZIP CRC và
Windows native parse, LLNL exact byte range + Parquet joins, CLI actual
incoming và exact/lexical/semantic screening. Không rerun 196 diagnostic,
historical V2/V6 hay full test suite: không đổi verifier/runtime. Giữ
authoritative 1.335 train pairs, benchmark/protocol, D03+R2 deployment
lock và Environment B nguyên trạng. **Candidate gates tiếp tục NOT RUN.**
