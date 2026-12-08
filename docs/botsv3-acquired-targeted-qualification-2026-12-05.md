# BOTSv3 acquired: targeted qualification thực tế — 05/12/2026

## Native-export continuation: authenticated access blocker và go/no-go

**Latest execution:** current owner đã cấp quyền kiểm tra existing guest binary và
offline export trên private copy. Không thiếu acquisition/privacy hoặc operation
scope approval; hiện thiếu **authenticated route khả dụng**, không phải cần approve
lại các quyền đó.

- Local `vmrun list/checkToolsState/getGuestIPAddress`: đúng VM `splunk`, running,
  Tools running, IP `192.168.1.101`.
- Một TCP/22 banner check nhận `SSH-2.0-OpenSSH_9.6p1 Ubuntu-3ubuntu13.20`.
  Đây là **SSH server banner**, không phải Splunk version hoặc authenticated login.
- Không thấy active SSH client/session/connection trên host. User chưa cung cấp
  authorized SSH Host alias hoặc guest username. Không tìm keys/password/token,
  không guess username, không thử auth, không đọc VM memory hoặc bypass guest auth.
- Native binary path/version/usage, guest disk/access controls: **UNKNOWN, chưa
  truy cập được**. Không nói chúng không tồn tại.
- Bucket transfer, native export, export stdout/stderr/exit, actual CSV bytes/hash/
  record count/metadata columns: **NOT RUN / null**. Không gọi 27 XML previews là
  native exported events; chưa thể kết luận exporttool thiếu trường nào.

### Bước xác thực chính xác cần owner thực hiện

Chọn một route đang được phép, không gửi password/private key/token trong chat:

1. Cung cấp **SSH Host alias đã cấu hình và xác thực sẵn**; agent dùng normal
   authenticated access và host-key checking. Không tự tạo credential hoặc sửa SSH
   security configuration. Hoặc cung cấp username đã được cấp quyền rồi thực hiện
   authentication trực tiếp trong terminal, không qua chat.
2. Hoặc mở console của **VM đang chạy**, đăng nhập Ubuntu bằng account được phép,
   mở Terminal và chạy private `execution-03/guest-preflight.sh`. Script tạo một
   directory owner-only mới, ghi exact binary/version/disk/access/usage/exit/stdout/
   stderr, không copy bucket hoặc export khi capability chưa được kiểm tra.

Để tự mở SSH từ PowerShell, owner dùng username thực tế thay placeholder:

```powershell
ssh <approved-guest-user>@192.168.1.101
```

Xác minh host key theo route đã tin cậy nếu được hỏi; không tắt host-key checking.
Password chỉ nhập trực tiếp vào terminal. Terminal riêng của owner không mặc nhiên
trở thành session agent có thể điều khiển; nếu không attach được route đó, chạy
preflight/export qua owner console và giữ outputs trong private storage.

Preflight đã **PASS `bash -n`**, nhưng **chưa chạy trong guest**. Không yêu cầu mở
firewall, đổi topology, thêm SSH keys, bật service, cài legacy software, import index
hay restart Splunk. Native copy 20 files đã stage từ phiên trước vẫn nguyên vẹn.

### Qualification decision — NO-GO dưới protocol hiện tại

| Bằng chứng | Có gì thực tế / giới hạn |
|---|---|
| Acquisition/custody/license/raw bytes | Có và hash-pinned. Không cần acquire lại. |
| Provider và source event identity | Có trong bounded XML/source metadata. Native indexed associations chưa xác minh. |
| Scenario context | Có publisher Tools/Training, Cloud, APT và published hunt; không phải exact incident membership. |
| Source-triaged incident membership/boundaries | **Chưa được cung cấp** trong project intake/metadata đã xem. Không chứng minh không tồn tại ở publisher. |
| Original-run → sensor → event mapping | **Chưa được cung cấp**; bucket IDs/Computer fields không thay original-run map. |
| Environment/tenant scope | Source context có; reviewed exact incident/tenant/environment disposition còn thiếu. |
| Clock alignment | 1.078 XML có explicit UTC; chưa có sensor clock alignment hay timezone cho toàn relevant evidence. |
| Privacy | Policy approved và bounded screening đã làm; full exact incident export chưa có disposition. |
| Overlap/exposure | Existing bounded zero-match receipts có; không whole-lineage clearance hoặc independent acceptance proof. |
| Companion Q&A / external run records | Chưa acquire/access trong phạm vi này; không tự tải thêm hoặc email publisher. |

**0 qualified incidents / 0 independent components.** BOTSv3 giữ HOLD,
selection-only conservative whole ancestry. Native export thành công sau login
cũng **không tự giải quyết** missing original-run/triage/clock/tenant evidence.
Không lặp mechanical/provider/overlap scans để cố biến UNKNOWN thành PASS.

### BOTSV3-ANALYST-STUDY-v1 — phương án có điều kiện, PROPOSED ONLY

Task D cho phép đánh giá một route exploratory riêng, nhưng **chưa approve/apply
methodology amendment**. [D-043 Option B](d043-exploratory-academic-scope-amendment-v1-2026-12-03.md)
chỉ cover bounded PDS-01 population; không tự admit BOTSv3 hoặc waive source gates.

Proposed bounded amendment v1, chỉ trình owner nếu nguồn không bổ sung đủ provenance:

- Một analyst-constructed retrospective case từ exact native export, giữ toàn BOTSv3
  một ancestry group. Gọi đúng constructed case, không independently sourced original
  incident; UNKNOWN run/clock metadata phải giữ và disclose rõ.
- Human analyst làm source-only triage và freeze exact membership/evidence/privacy
  disposition **trước** generator/predictions. Không dùng host/window/attack label làm
  bằng chứng duy nhất, không lựa chọn claims theo V6.
- Source-first facts và atomic references phải có genuine reviewer/provenance;
  AI suggestions tách biệt, không fabricated gold. Natural drafts/pairs freeze
  arm-independent; no synthetic test negatives hoặc forced class balance.
- Chỉ descriptive exploratory matched frozen V5/V6/rules/NLI/hybrid/S2–S3 khi export
  và actual annotation gates đạt. Missing class/denominator/coverage giữ NA; một
  component không hỗ trợ independent-cluster inference hoặc formal RQ1–RQ3.
- Không sửa frozen metrics/quality gates hoặc inferential protocol; không training,
  tuning, same-lineage acceptance, automatic final selection hoặc final promotion từ
  case-study scores. Source/gold constraints thay đổi chỉ trong explicit separately
  versioned exploratory scope được owner duyệt, không đổi historical results.

Đây là **đề xuất scope có thể review**, không approval, không new admitted population
và không lý do chạy model lúc này. Đường ngắn nhất để software/report closure đã có
là D-038/D-043 engineering/exploratory deliverable: dùng existing verified actual
pipeline/RC, báo cáo đủ negative findings và formal RQs NA/incomplete. Không cần một
dataset/model-development loop mới để viết báo cáo trung thực; final model selection
và independent operational acceptance vẫn là các gate chưa hoàn thành.

### Kiểm chứng continuation

Không model/source runtime thay đổi, nên historical **56 PASS không rerun**; không
claim có native integration tests khi guest chưa login. Guest shell syntax check,
existing staged/source/frozen pins, context/whitespace/preservation checks được ghi
ở private `execution-03/`. Source/profile/overlap/SOCBED mechanical scans không lặp.

---

## Historical acquisition/targeted-probe execution below

**Acquisition DONE; qualification HOLD; final model NOT SELECTED.**
Đây là kết quả thực thi sau owner policy approval, thay trạng thái pending trong
[báo cáo trước](botsv3-acquisition-annotation-closure-2026-12-05.md).

## 1. Acquisition, policy và actual integrity

Owner hiện tại đã tự xác nhận trách nhiệm privacy, restricted private storage,
không raw sharing/upload/redistribution, screening/quarantine/exclusion và ngày
**rà soát 2027-01-31, không tự động xóa**. Approval được ghi trong private
`owner-grant.json` từ chính user reply; không xin lại acquisition/privacy approval.

| Trường | Kết quả thực tế |
|---|---|
| Publisher/version | `splunk/botsv3`, Boss of the SOC v3; documentation revision `5f556f8b4c4ce0bd7498e642fdb52801e89bee0f` |
| Exact payload | `https://botsdataset.s3.amazonaws.com/botsv3/botsv3_data_set.tgz` |
| Transfer | **1 GET, 335.251.397 bytes**, không redirect/retry; budget charged trước GET, cap 340.000.000 bytes |
| Completed UTC | `2026-12-05T10:24:02.483700+00:00` |
| Publisher MD5 | **PASS** `d7ccca99a01cff070dff3c139cdc10eb` |
| Actual SHA-256 | **`734b7af174347a1c0bda8bec4ed5d2e073c6075d98ff07cafac55c75b5153df1`** |
| Last-Modified / ETag | `2020-06-01T19:42:59Z` / `449754311eb35ba52ea57e8b41327632-20`, khớp proposal |
| License | Archive LICENSE byte-identical với pinned publisher CC0-1.0; SHA-256 `36ffd9dc085d529a7e60e1276d73ae5a030b020313e6c5408593a6ae2af39673` |
| Custody | Local same-host private; ACL owner `TUY-EM\tongtai`, SYSTEM và Administrators only. Không phải independent third-party custody. |

SHA-256 là local content pin mới, không phải publisher signature. CC0 không thay
privacy screening hoặc bảo đảm quyền của mọi bên thứ ba. Raw/probes/staging đều ở
ngoài public repository, không upload hoặc execute telemetry.

Private root:
`D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/botsv3-acquisition-20261205-01`.
Các output mới ở `execution-02/`; original pre-approval receipts được giữ nguyên
làm historical snapshot, không diễn giải chúng là trạng thái mới nhất.

## 2. Archive inventory thực tế

- **352 members**, tổng file bytes **630.532.823**, expanded TAR stream
  **630.811.648 bytes**; outer gzip CRC và safe path/member scan **PASS**.
- Không traversal/absolute/ADS/reserved-path, casefold collision, link/device/FIFO/
  sparse member bị phát hiện. Không general untar hoặc app installation.
- **5 configuration files**, 7.064 bytes, được copy thành numeric private text files.
- **17 bucket journal members: 16 active, 1 DISABLED**. Đây là storage buckets,
  không phải 17 incidents, 17 simulation runs hoặc independent components.
- Một complete active bucket được stage private để native export compatibility:
  **20 files / 67.137.087 bytes**, tất cả file hashes được recheck PASS.
  Journal của bản stage PASS gzip CRC, **103.147.033 decompressed bytes**,
  SHA-256 `1262c92356eeac15072b76f89897b6ea9ebb5f0f4affb9040a3ed8d0f5f7eb9a`.
- Archive LICENSE, README, configs và bucket metadata được kiểm tra; chưa thấy
  source-triaged incident membership/original-run manifest trong phần metadata này.

## 3. Actual telemetry availability

Đã đọc **17 actual `SourceTypes.data` files**, ghi nhận **107 unique indexed
sourcetypes** trên toàn archive (bao gồm disabled bucket metadata), không chỉ
dựa trên publisher README. Có Windows Security/System/Application, Sysmon,
AppLocker/PowerShell, AWS/Azure/O365, Linux/osquery, network stream và endpoint data.

Targeted probe: đúng **8 MiB đầu của mỗi journal thuộc 5 active Windows-bearing
buckets**, tổng **41.943.040 bytes**; không full-corpus normalization.

| Actual observation trong bounded probe | Count |
|---|---:|
| Complete Sysmon XML payloads parse được | **1.078** |
| Sysmon event IDs | 1: **934**; 3: **131**; 6: **1**; 11: **4**; 13: **8** |
| XML có explicit UTC offset | **1.078/1.078** |
| Duplicate exact XML hashes / host-channel-record IDs | **0 / 0** trong probe |
| `LogName=Security` và legacy Security source-name markers | **3.522 mỗi loại** |
| Source-preserving XML previews lưu private, không flagged | **27** |

Security text có EventCode markers gồm 4624, 4688, 4689 và các codes khác; markers
không phải native event counts và chưa được gắn tất cả vào native Splunk records.
Không gán các EventCode khác provider thành Security chỉ dựa trên con số.

XML SystemTime range trong probe:
`2018-08-20T09:04:38.907628000+00:00` đến
`2018-08-20T14:53:53.852464100+00:00`.
UTC tường minh trong XML không chứng minh mọi sensor đồng bộ clock hoặc timezone
đúng cho Security text, cloud data hay publisher narrative.

## 4. Source-preserving export: phần đã chứng minh và phần còn thiếu

**Đã thực thi:** bounded gzip decompression không cần Splunk; exact complete XML
spans → existing guarded XML normalizer, giữ original provider/channel/host/
record ID/time text/fields. 27 previews có archive SHA, member path, uncompressed
start/end offsets, raw XML hash và prefix hash; **27/27 được đối chiếu lại từ chính
archive bytes**. Không fabricated incident IDs hoặc thay raw values.

**Chưa chứng minh:** full native record framing, indexed `_time`/host/source/
sourcetype association và compatibility của official native export tool. Binary
journal không phải JSONL; XML extraction là **SOURCE PREVIEW, NOT ADMITTED**, không
được gọi là complete canonical/native event export. Không coi preview là fresh claims.

Local checks không thấy native Windows Splunk trong PATH/services/processes/common
install paths đã kiểm tra; đây không phải full-machine absence proof. Tìm thấy
existing Ubuntu VM `splunk`, **running**, VMware Tools **running**. Guest Splunk
binary path/version/capabilities chưa được kiểm tra vì chưa có guest-session access
hoặc bounded authority cho live-homelab operations. Không login, API/SSH, power-on,
restart, index/app changes, legacy install hoặc credential change.

Private `execution-02/OWNER-OFFLINE-EXPORT.md` đã có đúng staged bucket, required
outputs và command template cho **compatible existing binary trên isolated copy**:
`splunk cmd exporttool <private-bucket-copy> <new-private.csv> -csv`.
Template **NOT RUN / version compatibility NOT VERIFIED**. Không cần cài BOTSv3
app vào live Splunk để thử route này. Nếu không có compatible binary, owner chọn
isolated loader riêng; không tự cài legacy Splunk.

## 5. Privacy screening và quarantine

- Reuse existing project's credential regex và CLI-argument rule, không đổi policy.
- Scope **40 MiB prefixes**, không toàn corpus: **0** key/value credential-pattern
  occurrences và **384** CLI credential-like pattern occurrences. Đây là pattern
  occurrences, không phải 384 records hay confirmed secrets.
- Trong 1.078 complete XML payloads, **39 credential-like payloads excluded** khỏi
  preview sampling. Broad `-p`/password heuristics có thể false-positive; không suy
  rằng đây là 39 real credentials.
- **1.065 XML** có identity/user fields, **934 XML** có CommandLine fields. Raw
  identities/commands không được đưa vào public report hoặc coi là PII-cleared.
- 27 saved previews không match hai credential rules khi recheck; vẫn local-only,
  **NOT PII CLEARED**, `selection_eligible=false`, `inference_allowed=false`.
- Original archive/prefixes giữ restricted quarantine, hash-pinned, không rewrite;
  cần privacy disposition trên exact incident export trước admission. Owner policy
  approval đã đủ cho acquisition/screening, không đồng nghĩa mọi row đều privacy-safe.

## 6. Boundaries, scenarios, lineage, overlap và isolated roles

[Publisher release](https://www.splunk.com/en_us/blog/security/botsv3-dataset-released.html)
ghi nhận Tools/Training, Cloud và APT scenarios.
[Published BOTSv3 hunt](https://www.splunk.com/en_us/blog/security/hypothesis-driven-cryptominer-hunting-with-peak.html)
cung cấp thêm source context dùng perfmon/DNS. Đây là scenario context/prior
development exposure, không exact event-membership, original-run proof hoặc S/C/I
gold. Không mượn scenario labels của BOTS v1/v2/v4/v5; không email/contact publisher.

Bounded overlap thực tế:

- 1.078 XML raw hashes: **0 matches** với provenance hash references của historical
  C training **540 rows** và D1 training **1.108 rows**. D1 vẫn có conservative
  `DEVELOPMENT_UNRESOLVED_ALL`; không tuyên bố mọi D lineage đã rõ.
- Đối chiếu PDS development **162.320 events**: **0 exact raw matches**, **0 nonzero
  ProcessGuid matching occurrences**; corrected canonical source-field comparison
  cũng **0 exact normalized-field matches**.
- Initial one-off normalized comparator stringified frozen mappings; field đó
  **không dùng**. Đã lưu correction và rerun dictionary-canonical comparison với
  pinned source files; original receipt giữ nguyên để không che lỗi.
- Những số 0 trên là bounded checks, không whole-lineage independence clearance.
  Reserved test/OOD không mở, chưa có complete global exposure/ancestry disposition.

**Qualified incidents = 0; qualified independent components = 0.** Toàn BOTSv3 giữ
một **conservative provisional whole-distribution ancestry group**, selection-only,
không training/tuning, acceptance hoặc formal test/OOD. Bucket/time/host không
được tự nâng thành incident. Missing exact triage/membership, original-run/sensor,
tenant/environment scope và clock alignment giữ qualification **HOLD**.

## 7. Fresh population, evaluation và human-review separation

**0 qualified fresh incidents, 0 Qwen drafts, 0 atomic evaluation claims, 0 new human
annotations.** Không freeze population dựa trên unqualified previews. Chưa chạy
V5/V6 matched inference, rules/NLI/hybrid hoặc S2/S3; fresh metrics đều **NA**,
formal RQ1–RQ3 **NA**, final candidate **NOT SELECTED**.

Human first12 + S12-01 vẫn Pending; owner policy prompt không có item-level semantic
decisions. Không fabricated review fields, importer call, AI-to-human agreement hoặc
new UI. Human-review blockers **không ngăn** acquisition, inventory, private staging,
privacy screening và targeted overlap đã thực thi trong phiên này.

Khi source gates PASS: freeze exact component/incident membership và evidence,
source-first critical fact review độc lập generator, arm-independent natural Qwen
drafts/atomic claims, freeze sampling trước V5/V6 predictions; sau genuine references
mới matched scoring. Không synthetic negatives, forced class balance hoặc inference
access tới gold facts. Independent acceptance cần unused component/source khác.

## 8. Validation và preservation

**PASS:** acquisition `acquire/inventory/stage/check`; **56 focused tests** cho archive
safety, targeted spans/privacy, XML normalizer, human importer và offline V6; exact
27 XML byte locators, 20 staged file hashes và staged journal CRC. Frozen/source,
context, whitespace, final artifact/preservation checks có receipt riêng dưới
`execution-02/`. Không full historical engineering/model/SOCBED regression lặp lại.

Command prefix: `D:/ml-for-cs/project/.venv/Scripts/python.exe`;
`PYTHONPATH=.;src;scripts;tests`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUTF8=1`.
Relevant suite:
`-m unittest tests.test_botsv3_qualify tests.test_botsv3_targeted_qualification tests.test_dataset_v2 tests.test_automated_review64 tests.test_offline_v6 -v`.

[Acquisition/staging CLI](../scripts/botsv3_qualify.py),
[targeted source probe](../scripts/botsv3_targeted_qualification.py),
[targeted tests](../tests/test_botsv3_targeted_qualification.py).
Existing V5/V6/config/protocol/gold/splits/historical outputs không thay đổi.

## 9. Owner intervention thực sự cần và critical path còn lại

1. **Native compatibility/export:** vận hành isolated copy bằng existing compatible
   Splunk binary, hoặc cung cấp bounded guest-session/export route được phép. Dùng
   staged bucket và exact instructions đã có; không cần acquisition/privacy reapproval.
   Trả local private CSV + version/command/exit/stderr/source locators/hashes.
2. **Một source-triaged incident:** exact membership/scenario basis, original-run/
   sensor/tenant/environment scope và clock/timezone evidence/disposition. Không
   yêu cầu normalize hết corpus hoặc biến storage bucket thành incident.
3. Sau exact source/privacy/exposure qualification, complete minimal source-first
   fact và atomic reference review; tạo/freeze fresh population và chạy existing
   frozen candidates. Historical first12 + S12-01 import là task độc lập khi có
   genuine decisions, không substitute fresh references.
4. Nếu candidate qua fixed gates, final selection/freeze; independent acceptance
   trên unused separately-qualified lineage khác. Không mở reserved datasets hay
   acquire nguồn khác trong grant hiện tại, không V7/training hoặc protocol change.
