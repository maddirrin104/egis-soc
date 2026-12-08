# Pre-homelab pilot và prospective collection — chưa thực thi

**Preparation only.** Không kết nối SIEM, chạy attack/simulation, đổi topology,
firewall, credentials hoặc services. Future data chưa qualified. BOTSv3 native export,
SOCBED qualification, acquisition và formal independent evaluation hiện DEFERRED/HOLD
theo owner; BOTSV3-ANALYST-STUDY-v1 không áp dụng.

## 1. Existing adapter so với contract cần cho pilot

[Splunk transport](../src/egis_soc/w8_splunk.py) là opt-in, default disabled; HTTPS,
bearer token, fixed export endpoint, validated index/host, aware earliest/latest,
timeout1–30s, count≤100 và response≤1MB. Không nhận arbitrary SPL hoặc write command.
Không coi HTTP POST search/export là write permission lên index.

Actual limitations: query hiện chỉ `sourcetype="XmlWinEventLog"` và codes4624/4625/1;
chưa general Sysmon sourcetype mapping, explicit tenant filter hoặc exact reviewed
incident membership. Aware timestamps không có maximum-window check hoặc independent
sensor clock proof; auth token chỉ là transport, không source-use authority.
Adapter trả raw result rows, **không tự canonical-ingest/admit incident**. Default TLS
validation có; custom CA/redirect behavior và actual server integration cần test riêng.
Không quảng cáo mọi CA env var là đã được transport hỗ trợ.

## 2. Prospective read-only API contract

- Owner chọn exact endpoint/certificate trust, host/port, index và source/sensor allowlists.
  Service account chỉ cần search trên designated indexes, không admin/index edit,
  app install, saved-search changes, delete/write hoặc global search quyền thừa.
  Exact capability names phụ thuộc actual Splunk version và role; owner xác minh trên
  server. Minimum expected capability là `search`, với index restrictions; chưa có
  least-privilege execution proof ở đây.
- Token trong OS secret/process environment, không URL/CLI/Git/logs; rotation/revocation
  do owner. Không yêu cầu password trong chat hoặc tắt TLS/host checks.
- Request phải có incident_id, tenant/environment, original_run_id, exact approved
  UTC interval, index/source/sensor/event membership restrictions và max_events.
  Không chỉ host/time để tự khẳng định incident. Boundary end inclusivity phải lock
  trước query; đề xuất [start,end) cho prospective contract, **chưa thay frozen policy**.
- Export giữ `_raw`, original `_time`, host/source/sourcetype, provider/channel/record ID,
  export ordinal và bucket/event locator nếu có. Không fabricate fields server thiếu.
- Byte SHA-256 trước normalization; normalize provider+channel+event semantics, giữ
  original timestamp text/timezone/precision và raw/event locator. Schema conflict
  hoặc ambiguity → quarantine, không chọn nguồn thuận lợi cho model.
- Canonical evidence identity theo existing immutable provenance/incident/tenant policy;
  retrieval ACL đóng trước ranking. Query scope không tự tạo accepted evidence IDs.
- Exact evidence membership được owner review/freeze; compare export count, missing/
  duplicate records, exclusions/privacy and cross-incident references trước inference.

## 3. Network và deployment preparation

API/UI bind127.0.0.1; không expose unauthenticated inference/review service qua LAN.
Ollama URL client loopback nhưng actual listener `::` chưa hardened. Owner cần đặt
loopback binding và restricted origins, kiểm tra firewall/listeners và actual
reachability trước pilot. Không tự sửa các cấu hình trong session này.

Pilot ban đầu read-only, một bounded request; no remediation. Record exact config,
TLS/server/model identities, query hash/parameters, timeout/count caps, receipts,
source-use/privacy approval và rollback. Không automatic source admission hay report
approval. Stop criteria: unknown scope, hash mismatch, unexpected tenant, privacy
flag, unsupported schema, backend failure hoặc resource violation.

## 4. Prospective incident record — yêu cầu trước khi scenario chạy

| Record | Evidence cần giữ |
|---|---|
| incident_id | Unique analyst-triaged incident ID, không tái dùng storage bucket ID |
| original_run_id | Operator run ID, collection/session identity và source receipt |
| scenario_id | Versioned planned scenario, rationale, expected sensors; không S/C/I gold |
| environment_id / tenant_id | Exact lab/environment boundary, owner/custodian |
| hosts / sensors | Host identity, agent/provider/version, sensor-to-run mapping |
| actual UTC start/end | Controller timestamps + per-sensor clock offset/NTP evidence |
| action timeline | Actual operator action/UTC/return status, failures giữ nguyên |
| evidence membership | Every included/excluded raw locator, ordinal, reason and hash |
| provenance | Immutable raw bytes, acquisition/export command/config/version/receipts |
| privacy | Screening/quarantine/redaction disposition, access ACL/retention/owner |
| source-first critical facts | Genuine reviewer/time/support spans/criticality/observability, trước drafts |
| claim annotations | Natural draft atoms, fixed evidence, genuine S/C/I/reasons/adjudication |
| lineage_component_id | Shared collection/run/template/environment ancestry, không random event split |
| exposure ledger | Who saw source/facts/drafts/predictions, when and for which role |

Đây là collection contract đề nghị cho future controlled incidents, **không** synthetic
proof rằng scenarios đã chạy. Không tạo records với fabricated timestamps/actions.

## 5. Tách populations trước collection/inference

1. Owner preassign whole run/collection/environment/template lineage components cho
   **development**, **selection**, **operational acceptance**, **formal test/OOD**.
   Shared ancestor phải cùng role; reserve acceptance/test content trước tuning.
2. Không random-split events/hosts/windows từ một shared run để gọi independent.
   Same scenario template cần ancestry disposition; khác label/corpus name không đủ.
3. Freeze source membership, hashes và exposure ledger trước predictions; source-first
   facts separate storage/access khỏi inference inventory. Không feed gold facts cho S3.
4. Model/prompt/threshold development chỉ development; chọn existing frozen candidates
   bằng unused selection cohort theo fixed gates; sau final freeze mới mở disjoint
   operational acceptance population. Formal OOD cần actual independent environment.
5. Protocol-approved annotation/blinding/double-coding/calibration/statistical gates vẫn
   riêng; thiếu dữ liệu → NA/DEFERRED, không hạ denominator hoặc tạo negatives test.

## 6. Minimum owner actions, đúng thứ tự

Review engineering preview và genuine local analyst workflow; supply/approve offline
dependency wheelhouse nếu cần clean install. Trước pilot, harden Ollama/network,
xác nhận isolated read-only identity/TLS/index/source constraints và prospective
collection/lineage allocation. Sau đó mới cấp exact live read-only pilot authority.
Không cần SSH credentials, dataset acquisition hoặc source qualification loop để
hoàn thành phần preparation hiện tại.
