# W2/W6 dataset fast-track — 2026-12-02

## Kết luận và phạm vi

**PARTIAL — technical preparation completed; original research gates remain blocked.** Phiên này xác minh lại PDS-01 đã có, tạo công cụ preparation chạy được, kiểm tra catalog chính thức và chuẩn bị một gói review. Không có telemetry mới được download/admit, normalized bundle mới, gold mới hoặc split mới. Original M1 vẫn **0/10**, thiếu **10**; không có incident nào đủ mọi điều kiện kỹ thuật original M1 để chỉ còn chờ ký duyệt. Mười development pilots đã được owner duyệt trước đây không cần duyệt lại.

Authority: D-008/D-020/D-028/D-031/D-035/D-036/D-038/D-040/D-041; D-032 method lock vẫn chưa được duyệt. Yêu cầu mới tiếp tục W2/W6, không hủy accepted engineering delivery hoặc thay đổi protocol. Quyết định/historical artifacts và mọi thay đổi chưa commit trước phiên được giữ nguyên. Git `main`, HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`.

## Công việc thực thi và artifact map

1. [Preparation CLI](../../scripts/dataset_fasttrack_prepare.py) tái sử dụng accepted-development inventory để kiểm tra bundle/annotation hashes, schemas và scope; tạo mới, không overwrite. [Tests](../../tests/test_dataset_fasttrack_prepare.py) kiểm tra không promote development thành gold/test, không pre-label gold, phát hiện tampering và file thừa.
2. [Preparation packet](../../experiments/dataset_fasttrack_20261202/manifest.json): inventory, lineage graph, split proposal, blank fact/pair forms, existing development review index, B custodian template, B categorical screen và readiness. Chín artifacts có SHA-256; đây là preparation manifest, không phải signed split seal.
3. [OTRF metadata acquisition receipt](../../experiments/dataset_source_screen_20261202/otrf-catalog-screen.json): bảy URL commit-pinned, hash response, UTC và trường catalog đã lọc. Full YAML không được lưu: có transcript/credential-like values trong catalog. Không thực thi lệnh trong dữ liệu nguồn. Việc đọc catalog là development exposure được ghi nhận; không tự gọi các catalog này là held-out untouched material.
4. [AIT metadata receipt](../../experiments/dataset_source_screen_20261202/ait-catalog-screen.json): DOI/version/license, exact filenames/size/upstream MD5 từ Zenodo API. Không có local ZIP SHA-256 hoặc telemetry acquisition. Đây là snapshot metadata, không phải checksum của raw payload.
5. [Annotation/W7 instructions](w2-w6-annotation-w7-packet-2026-12-02.md): workflow blinded, workload, method amendment đề xuất và một owner checklist.

Các timestamp máy dùng UTC; tên phiên dùng ngày địa phương 2026-12-02 (UTC+7). Không backdate receipt.

## Dataset inventory: phân biệt mẫu, events và provenance

| Source | Local availability / raw files-events | Bundles | Original runs / independent components | Rights/custody | Eligible usage / blocker |
|---|---|---:|---|---|---|
| PDS-01, Splunk Attack Data | Current metadata replay: 15 acquired entries, sequence 97. Historical acquisition 375,340,453 bytes; 12 files in ten-case normalized cohort, 231,408 source records; 162,320 included unique scoped IDs | 10 accepted development | Original runs UNKNOWN; one conservative `PDS01_ALL`, not one independently verified run | Apache-2.0 repository; exact private source-use/owner reviews and local same-host custody; current custody Verify PASS | DEVELOPMENT ONLY / NOT_GOLD; exposed to method development, no held-out promotion |
| D-026 Splunk A01–A16 | Historical 16 acquired artifacts; A17–A18 not acquired in recorded state; raw event total not verified this session | 0 accepted original M1 | UNKNOWN; do not add to PDS counts without cross-register overlap audit | Separate sequence-58 independent preservation gap unresolved | QUARANTINED for new use pending custody and source-specific activation; no payload reads this session |
| O5 OTRF Log4Shell | Historical two registered ZIPs; diagnostic 93 host rows (76 projected, 17 quarantined), 67 PCAP packets; not fresh raw rehash | 0 accepted | UNKNOWN; host/network correspondence is not run identity | Private acquisition under D-017; MIT/GPL conflict retained, no A release | Acquisition/private diagnostic only; rights, lineage, source boundary and A activation outstanding |
| O2 LSASS 01 Host + Zeek | Both exact destination paths absent in current filesystem probe; upstream 3,405,389 and 14,474 bytes | 0 | UNKNOWN; two modalities do not make two incidents | D-022 acquisition and D-036 exact procedure approved; current token not elevated and independent custody inputs unavailable | CONDITIONALLY ELIGIBLE for private intake only; not A/B or incident admission |
| LSASS 02–07 / other OTRF candidates | Catalog only; six additional catalogs re-fetched; no raw acquired here | 0 established | UNKNOWN, shared campaign/testbed/template risks | Separate artifact rights/intake decisions needed | CONDITIONALLY ELIGIBLE screening, not six independent incidents |
| O1 Golden SAML | Existing reserved metadata-only source; raw untouched in this session | 0 established | UNKNOWN | A/B role reservation and mixed rights unresolved | CONDITIONALLY ELIGIBLE B screening; preserve exclusion from A |
| Splunk B1–B3 | Existing reserved catalogs; no raw accessed here | 0 established | UNKNOWN; same Attack Range source channel as A | Custodian/rights review outstanding | QUARANTINED from evaluation; not presumed independent B |
| AIT-LDS v2.1 | Official catalog rechecked; no raw acquired. Eight full/no-PCAP testbed pairs are archive variants, not sixteen independent incidents | 0 established | UNKNOWN; common testbed/attack design dependence | CC BY-NC-SA 4.0; exact artifact/privacy/derivative sharing disposition and custody pending | CONDITIONALLY ELIGIBLE external-source screen only |
| Homelab / EVTX samples | No new original collection; homelab remains deferred; EVTX parser examples are not incident populations | 0 established | UNKNOWN | Separate live/collection authority needed | No executable acquisition scope in this session |

Historical counts above are explicitly historical unless a fresh check is named. No general private-store search, sensitive telemetry export, raw mutation or sealed B read was performed. PDS-01 source state was read through its metadata API; accepted data through the already approved adapter. No source-wide sum is reported because D-026/PDS source overlap is unresolved.

### Accepted PDS-01 checks

Fresh adapter result: ten bundles; 162,320 unique scoped IDs; 50 reviewed development pairs (46 supported, 1 contradicted, 3 insufficient); 20 reviewed facts. IDs do not overlap across the ten bundles. Acceptance report SHA-256 is `496289b2203d9162a93fc2c49ec7f5bd3f74335d38e7b2c5e5a99ee38f453ec9`; 30 accepted per-scenario artifact hashes verified. These are existing AI-assisted solo-development annotations, not independent gold or new judgments.

The [existing acceptance record](w2-pds01-development-acceptance-2026-11-21.md) records 19 supported/observable high-or-medium development facts after the low-criticality correction. This does not establish independent CFR gold. [Fresh inventory](../../experiments/dataset_fasttrack_20261202/inventory.json) retains exact per-scenario membership counts.

### Original M1 acceptance

| Criterion | Result |
|---|---|
| Technically valid development bundles | 10, hashes/schema/scoped membership validated |
| Source-grounded development annotations and owner review | Existing 50 pairs + 20 facts, ten source decisions accepted |
| Verified original incident/run provenance | 0 established; UNKNOWN run fields are not repaired by fabricated IDs |
| Independent lineage qualification / original complete-incident acceptance | 0 established |
| Official original M1 acceptance | **0/10** |
| READY_FOR_HUMAN_REVIEW for original M1 final acceptance | **0**; provenance is substantive missing evidence, not just a signature |
| Additional qualifying accepted incidents required | **10** |

## Environment A/B selection and independence dossier

**A development:** reuse PDS-01 as one development component. O5 remains the closest acquired source to resolve for prospective original A admission, with the existing private-use boundary. LSASS 01 is the next approved acquisition procedure. Neither is presently usable as held-out A. The previous catalog screen's O5 + seven LSASS entries are eight screening groups at most, not a verified yield of eight independent incidents; they cannot establish M1 or 50–60 feasibility.

**B selection:** no source is selected as qualified B. Retain O1 as reserved screening candidate; inspect OTRF metadata first as requested, but do not reassign O2–O7 from their existing A-candidate roles without a reviewed allocation. The separately published AIT collection is a useful next rights/independence screen if OTRF cannot qualify. Splunk Attack Range is deprioritized for B because A already uses that channel. Same-operator homelab parameter changes cannot establish an independent environment.

| Dossier field | OTRF LSASS screening | O1 reserved B option | AIT external option |
|---|---|---|---|
| Official source / version | [OTRF](https://github.com/OTRF/Security-Datasets/tree/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87), exact commit in receipt | Same OTRF commit, GoldenSAMLADFSMailAccess catalog in existing B dossier | [Zenodo](https://zenodo.org/records/19483937), DOI 10.5281/zenodo.19483937, v2_1 |
| Rights | Repository MIT/GPL signals conflict; private LSASS01 inspection approved only | Artifact-level rights unresolved | CC BY-NC-SA 4.0; no new redistribution authorization inferred |
| Collection operator | Catalog contributors are not verified operator identity | UNKNOWN | AIT publisher attribution; actual per-run operator review pending |
| Collection dates | Catalog creation 2023/08/15 for LSASS01 is not capture date | UNKNOWN | Per-run capture dates not verified here |
| Original runs | UNKNOWN for all seven catalog rows | UNKNOWN | Eight testbeds reported historically; original incident/run count unverified |
| Pipeline/sensors | Catalog VirtualBox, Host/Zeek/PCAP modalities; actual versions/config not established | Catalog Azure SimuLand/cloud-M365-Windows mix; actual pipeline unverified | Host/network testbed logs per existing screen; actual sensors/schema inspection pending |
| Scenario/template family | Multiple LSASS collection techniques; common family/collection possible | Golden SAML; concrete ancestry unresolved | Shared simulation design; attack-window count is not cluster count |
| Source-event provenance | Pinned catalog URLs and response hashes only; no new source events | No raw accessed | Published archive MD5; no local persisted-byte hash |
| Known A overlap | Existing OTRF A candidates and exposed catalogs require role/lineage audit | Must compare with O5/O2–O7; reserve all descendants | No demonstrated shared events; absence of an observed link is not proof of independence |
| Meaningful shift hypothesis | Different operator/pipeline and host/network mix from Splunk could matter if proven | Cloud identity/audit pipeline could matter if independently operated | Separate testbed operation and log-source/schema mix could matter if proven |
| Verdict | CONDITIONALLY ELIGIBLE for existing private acquisition scope; **not B accepted** | CONDITIONALLY ELIGIBLE metadata screening | CONDITIONALLY ELIGIBLE metadata screening |

The smallest AIT no-PCAP artifact is `russellmitchell_no-pcaps.zip`, 522,084,364 bytes, upstream `md5:abb43a46c70939ad9f98669e3510d2b7`. It is a concrete future intake candidate, not downloaded data; full/no-PCAP variants share ancestry. Download/use/processing/redistribution are separate rights questions. Do not use bundled attack labels as EGIS gold.

### Environment B readiness

Independent collection pipeline, meaningful shift, artifact rights, original-run provenance, independent groups, no A overlap, normalization, evidence provenance, independent annotation, independent review and enforced custody: **UNKNOWN/PENDING**, not PASS. OOD evaluation: **BLOCKED**. [Existing categorical checker output](../../experiments/dataset_fasttrack_20261202/environment-b-screen.json) is UNKNOWN / NOT_APPROVED_FOR_EVALUATION. Do not label this PREPARED_PENDING_APPROVAL: technical eligibility itself remains missing.

## Lineage/leakage and dataset sizing

[Graph](../../experiments/dataset_fasttrack_20261202/lineage-proposal.json) connects all ten PDS scenarios to `PDS01_ALL` as a conservative unresolved grouping. S01/S02 possible common ancestry is retained through this grouping. Historical S06 exact duplicate exclusions remain unchanged. This graph is a grouping proposal supported by current records, not a full verified original-run graph.

PASS: accepted evidence-ID uniqueness across incidents and no proposed development/test split of this component. UNKNOWN/NOT RUN: fresh all-source raw-hash comparison, near-duplicate audit, original-run/template/collection adjudication, D-026/PDS overlap and protected B comparison. These require permitted source identities and custodian metadata; no claim of complete cross-source leakage clearance is made.

| Partition | Original target | Actual eligible population | Components | Disposition |
|---|---:|---:|---:|---|
| A development/train-designated | 40 | 10 development scenarios, not ten original-run-qualified incidents | 1 conservative | Existing development only |
| A validation | 10 | 0 established | 0 established | No assignment |
| A independent test | 15 | 0 established | 0 established | Gated |
| B independent test | 15 | 0 established | 0 established | Gated |

Recommend staged feasibility: (1) finish O5 provenance/admission and LSASS01 intake using existing work; (2) verify actual original-run yield before acquiring many related archives; (3) reserve unused A/B sources with independent review; (4) decide 50–60 allocation only after real component counts. There is no defensible quantitative yield forecast yet. Pair/claim count cannot replace independent clusters.

The immediately feasible smaller scope is the already approved ten-scenario development feasibility study under D-038, with no confirmatory RQ1–RQ3 claim. It is not a new completion of original research. Any smaller independent study needs a versioned owner-approved allocation/estimand amendment before assignment; statistics remain exploratory if required classes/components/calibration fail. No artificial 40/10/15/15 allocation or arbitrary reduced split was created.

## Validation and remaining execution limits

Commands and final outcomes are recorded in [validation receipt](../../experiments/dataset_source_screen_20261202/validation.md). Preparation is metadata-only; no parser needed changing because no newly admitted raw format was available. Existing normalized development artifacts were reused rather than rewritten. The original 603-test checkpoint is historical; this session's full-suite count includes four new tests.

D-036 script hash still matches `d2c8fe8c2bf703b0fa36928fd14384bcf064d285b5d579115c2235747372bc86`; current token is not elevated. The exact [approved intake commands](w2-01-source-register.md) require independently preserved backup/head and Security receipt/head values. The owner was asked for these inputs while other tasks continued; no new procedural approval is requested. They cannot be inferred from unrelated current PDS metadata heads.

No full final evaluation, statistical calibration, method tuning, gold generation, live SIEM, external LLM telemetry, new credential or destructive Git action occurred. Remaining human work is consolidated in the [annotation/W7 packet](w2-w6-annotation-w7-packet-2026-12-02.md).
