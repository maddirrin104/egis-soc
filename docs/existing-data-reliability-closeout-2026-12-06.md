# EGIS-SOC — Existing-data expansion và reliability closeout (06/12/2026)

**PARTIAL.** Không tải raw mới. Hoàn tất quét KYPO, nối bằng chứng Sigma–Windows
cho hai run SOCBED và bổ sung **26 cặp train-only** từ bốn source scope đã được
duyệt. Hai mô hình đã fit trên **1.134 cặp**. Không có bundle được admit mới,
không có validation độc lập và **không có fresh reliability metrics**.

## A. Admission và sử dụng dữ liệu hiện có

[Amendment Phase5 v1](phase5-owner-review-and-admission-amendment-v1.md) SHA-256
`a6ed08a98558bfadab0a7cbf62d049f2a2ed27ad8bc819ebb888875156fca903` được đối
chiếu với D-020, D-021, D-026, D-028/D-029 và D-043. Chỉ thị hiện tại cấp quyền
cho xử lý cơ học, hồ sơ review và supervision trên dữ liệu đã eligible. Không
cấp tự động căn cứ pháp lý, privacy, chứng thực sensor/tenant, exact incident
membership, profile REAL hay review người. Điều khoản quyết định riêng gắn
manifest/incident của v1 chưa được phê duyệt toàn văn; giữ **PROPOSED**.
Không sửa protocol hay tiêu chí evaluation.

| Nguồn | Raw có sẵn | Run/capture hoặc scope xác minh | Ứng viên incident mới | Bundle admitted | Disposition |
|---|---:|---|---:|---:|---|
| PDS-01 | 15 XML / 375.340.453 B | 10 scenario scopes; 0 original runs được chứng minh | 0 | 10 | Giữ train; S04 thiếu artifact bắt buộc, S09 chưa giải quyết membership chéo file. |
| Splunk/EVTX V2 | 28 / 41.712.561 B | 26 scope train-only / 25.266 unique members; 0 original runs | 0 | 0 | Khai thác thêm 4 scope đã admit: SP06, SP12, SP13, SP19. Source scope không phải incident. |
| SOCBED | 1 ZIP / 77.984.817 B | 40 iteration công bố; 2 iteration–export có exact alert replay | 2 | 0 | Sau triage/QA cơ học vẫn cần owner và source attestation. |
| Cyber Czech/KYPO | 1 TGZ / 73.135.303 B | 1 exercise, 2 khoảng công bố; 11 hồ sơ quan sát | 0 | 0 | Đã quét hết Windows member; chưa có incident membership. |
| IoT-23 CTU 34-1 | 1 Zeek TSV / 2.926.718 B | 1 capture; 23.145 dòng parse trước đây | 0 | 0 | Exact standalone rights, sensor/clock, privacy và triage chưa xác minh. |
| Splunk D-026 staging | 16 XML / 247.386.156 B | 0; 13 group chỉ là catalog | 0 | 0 | Chưa xử lý continuity/custody, activation và A14 triage; không mở raw. |
| OTRF O5 | 2 ZIP / 10.470 B | 0 | 0 | 0 | MIT/GPL/third-party và custody/lineage còn xung đột; không mở raw. |
| BOTSv3 | 1 TGZ / 335.251.397 B | 0; native event total chưa biết | 0 | 0 | Thiếu authenticated native export/route và membership; không thử login hay quét lại. |
| AIT v2.0/v2.1 và formal reserves | Không đếm/đọc payload | Không đổi | 0 | 0 | **DEFERRED**: keep protected role. |

Các nguồn chưa admit không bổ sung lineage độc lập. PDS/D02/D03 giữ cùng
nhóm train bảo thủ; các nguồn chưa xác minh overlap không được gán train hay
validation. Hai ngày KYPO thuộc **một** exercise; hai iteration SOCBED giữ
chung lineage lab/template. 10 là số bundle có thể bảo vệ **hiện tại**, không
phải cận trên của số có thể admit sau khi có chứng cứ mới.

### KYPO: quét đến EOF và đối chiếu hai đồng hồ

- Đã stream `tar → gzip → JSONL` theo batch khoảng 300 MB, không stage raw
  ra disk. Archive SHA-256 khớp pin. Một lần dừng giới hạn đã phát hiện trailer
  gzip ISIZE chỉ ghi modulo 2³²; phép đọc block 1 MiB đến EOF/CRC xác định đúng
  **7.854.842.802 decoded bytes**. Giữ checkpoint 3.300.015.471 byte và
  1.227.189 dòng, chỉ sửa giới hạn CLI sau khi có byte-count thực tế và kiểm
  lại hash prefix; không parse lại prefix. Các pass kết thúc ở EOF đúng extent.
- **2.901.154** JSONL envelopes và XML System hợp lệ: **2.756.705** ngày 1,
  **144.449** ngày 2. Scope/time từ event và ingest được ghi riêng; chúng
  bằng nhau ở độ phân giải ms trong export này, không chứng thực đồng hồ
  sensor hoặc không có lag.
- Các ID mục tiêu: **52.223** Security 4624, **6.378** Security 4625,
  **1** 4740, **355** 4688 và **1.047** account-management occurrences.
  Không thấy match exact provider/channel cho Defender 1116 hoặc audit
  clear 1102 trong profile này. Có **106** liên hệ fail→success giới hạn
  theo scope/account khai báo và thời gian ghi nhận; không chứng minh session
  hay quan hệ nhân quả. Giữ 11 hồ sơ review, không suy compromise từ 4625
  hay tạo incident từ cửa sổ thời gian.

### SOCBED: định vị hai scope ứng viên, không quét lại corpus

Publisher README mô tả Sigma được tạo từ Windows export cùng iteration.
Kiểm tra đúng hai iteration `host1_bestpractice/01` và
`host2_bestpractice/01`: đọc **25.021** Windows rows, khớp hash từng member;
**88/88** Sigma rows (41 và 47) nối duy nhất tới full event JSON sau bỏ
`pre_detection_id` riêng của Sigma. Lượt đầu không có kết quả vì truy vấn
`winlog.event_data.ProcessGuid` không hiện diện; kết quả sửa dùng
`process.entity_id` hữu hình ở schema, với agent/computer và source clock.
Mỗi ứng viên gồm một nhóm process-entity hai sự kiện Sysmon (1 rồi 13),
ít nhất một anchor Sigma, không vướng quarantine trong membership đề xuất.
Không dùng alert label làm verdict về compromise. Giữ nguyên **948** conflicts
toàn corpus; không suy sạch privacy từ absence của cờ cũ. Chưa có chứng cứ
clock alignment, tenant, complete triage scope, privacy, role/lineage
disposition. Grant cũ của SOCBED là selection-only; không train từ hai nhóm này.

### Blockers khác

- **RESOLVED:** exact-file rights basis của KYPO (CC BY 4.0 ở release với file
  được liệt kê), gzip extent và locator/replay kỹ thuật; không đồng nghĩa
  privacy hay quyền admit. Mechanical QA/processing đã được thực thi.
- **BLOCKED:** v1 exact approval cho quy trình admission, các quyết định
  source/factual/clock/tenant/privacy của ứng viên, canonical profile cho
  KYPO, overlap disposition và validation source-first trước predictions.
- **BLOCKED:** [publisher IoT-23](https://www.stratosphereips.org/datasets-iot23)
  xác nhận cấu trúc file tách lẻ; [directory CTU](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/IndividualScenarios/CTU-IoT-Malware-Capture-34-1/bro/)
  xác nhận file được công bố, không giải quyền standalone. Metadata v1 ghi grant
  cho tarball; bản v2 đổi labels/organization và không chứng minh byte identity.
- **DEFERRED:** AIT, Splunk NVM chưa acquire và sources không có quyền/custody
  hiện tại. Không mở sealed data để giải quyết validation.

## B. Dataset, lineage và fit

| Đơn vị | Trước | Sau | Delta |
|---|---:|---:|---:|
| Accepted development/train-eligible incident bundles | 10 | 10 | 0 |
| Connected components của bundles đã admit | 1 phụ thuộc | 1 phụ thuộc | 0 |
| Qualified independent original components/runs | 0 | 0 | 0 |
| Canonical evidence members trong admitted bundles | 162.320 | 162.320 | 0 |
| Eligible train pairs | 1.108 | 1.134 | +26 |
| Validation bundles / independent validation components | 0 / 0 | 0 / 0 | 0 / 0 |
| Reviewed development facts / pairs, NOT_GOLD | 20 / 50 | 20 / 50 | 0 / 0 |
| Human-reviewed fresh references | 0 | 0 | 0 |

D03 giữ prefix D02 **byte-for-byte**. Delta 18 S / 7 C / 1 I, tổng
**417 S / 361 C / 356 I**; 6 loại cơ chế quan sát (account control,
authentication mechanism/status, cross-record account, process token,
scheduler). Không dùng prediction làm supervision. QA kiểm exact scope,
compact round-trip, bound proof/label, giữ 27 parent evidence IDs mới không
reuse, 0 exact evidence/claim/input overlap của delta với exposed150 và
0 exposed row có similarity ≥0,90 với delta theo proxy cũ. Đây không phải
audit độc lập hay full overlap OOD. 13 hồ sơ KYPO/SOCBED có 17 proposed claims
(13/2/2 S/C/I), hoàn toàn ngoài train và evaluation; 0 human judgments mới.
Không cấp REAL IDs hay tạo canonical evidence dataset mới; manifest trỏ đúng
dataset admitted cũ. Không thay vai trò hoặc split nào đã khóa.

**PASS fit** TF-IDF + Logistic Regression, ModernBERT CLS + LR: seed 31,
train-only preprocessing, same frozen compact input/encoder revision
`de4ab7e77845098b7fab7f6ab9d370ddff27b19c`. Tái sử dụng 1.108 vector
(277 batch cache được kiểm pin lúc sử dụng); trích 26 vector mới. TF-IDF/LR
0,918 s; CLS head 0,328 s; wall 28,47 s; CPU worker peak **1.299.615.744 B**.
Không tune hyperparameter, SFT/PEFT hoặc Qwen. Một integration smoke dùng
một dòng train để kiểm head + V6 fusion bất biến, không tính accuracy và
không dùng lại historical prediction population cho scoring.

## C. Pre-remediation baseline và false support

Fresh weak-label independent, human-reviewed development và formal RQ1–RQ3
**NOT RUN**: không có eligible validation component hoặc source-first
evaluation reference để freeze. Không ghép historical metrics với dataset
mới. Freeze hash-bound predictions, confusion matrices, per-class/source,
latency/resource và mechanism logs của **150 historical exposed weak-label
pairs**. D03 checkpoints được freeze riêng ở trạng thái **unscored**.
Structured vs compact serializations khác nhau; chỉ so effect expansion
trên representation tương đương khi có cohort.

- Hybrid 120: **22/100 false supports**, 13 C→S (10 temporal order, 3 field
  contradictions) + 9 I→S (missing endpoint). Cả 22 là rule unsupported
  pattern với semantic S, không phải semantic ghi đè một hard contradiction.
  Không suy causal/impact, label noise hay lỗi serialization chỉ từ 22 mẫu.
- Hybrid 120 → 1.108: FSR **22% → 12%** nhưng Supported Recall
  **98% → 84%**. Proof-required historical ablation **0% FSR / 34% recall**;
  blanket abstention không phải cải thiện reliability. Không promote model.
- Backlog: generic binding hai endpoint với clock/source scope, phân biệt
  thiếu khỏi refutation, typed same-record fields, và source-first adjudication
  để phân biệt label noise với semantic/fusion. Theo dõi FSR, C→S/I→S,
  Supported precision/recall, coverage, abstention, failure, p50/p95 và RSS
  trên cohort disjoint. Không thực hiện fixes, thresholds hoặc calibration.

## D. Artifacts, validation, giao việc

[Private versioned folder](../../../egis-w2-backup/pds01/development-experiments-v1/existing-data-reliability-20261206-01/)
chứa manifest SHA-256 `1398176ff7b6b027c0675da3108e9523c9de015b32e859a5b2541e1900ff42c8`
và các deliverables: utilization/qualification, candidate manifest và
owner-review, D03/no-new-bundle snapshot, annotation QA, graph/split/leakage,
expanded model checkpoints và logs, metrics/confusion + baseline, mechanisms
và backlog. [Owner review duy nhất](../../../egis-w2-backup/pds01/development-experiments-v1/existing-data-reliability-20261206-01/owner-review.md)
ưu tiên xác nhận exact two SOCBED scopes và chọn một KYPO lead có record
triage, clock/sensor/tenant, privacy, exclusions và custody. Duyệt/correct/reject/
ambiguous theo exact manifest hash, không review lại PDS đã được duyệt.
Sau khi admit: cần custodian disposition về non-overlap và reviewer source-first
trước predictions, giữ whole components; không cần tải raw mới.

- PASS 12 focused tests: `python -B -m unittest -v test_phase5_kypo_observations test_phase5_kypo_qualification test_phase5_zeek_qualification test_dataset_sprint`
  với `PYTHONPATH=.;src;scripts;tests`, exit 0. PASS replay byte locators
  (12 KYPO, 4 SOCBED unique), 25 output pins + 5 training receipts + 31 baseline
  links + 5 frozen/controlled source pins; expanded QA, fit và fusion smoke exit 0.
- Tái tạo fit/QA từ private scripts `expand_train.py` (`generate`, `fit`)
  và `verify_expanded_train.py` (`qa`, `smoke`), cùng interpreter
  `D:/ml-for-cs/project/.venv/Scripts/python.exe`, private versioned folder
  là đối số sau mode. Tái tạo KYPO: [script](../scripts/phase5_kypo_observations.py)
  với archive đã pin, `--archive-sha256 02f03503981149cfde1635e43b1da024ab9ede27294a9be96783ba32a21c3771`,
  `--expected-decoded-bytes 7854842802 --max-batches 4 --output <private-new-folder>`;
  invoke lại trên đúng folder chưa seal để resume. Không chạy lại các tác vụ
  này chỉ để bàn giao; full regression **NOT RUN** (không đổi runtime/security).
- Không reset/stash/clean/commit, không open sealed test/OOD, không kết nối
  homelab, không triển khai, không sửa V5/V6.

**Dataset Expansion & Model Reliability: PARTIAL.**

**Model Reliability Remediation readiness: CONDITIONALLY READY**, chỉ
development trên baseline EXPOSED/NOT_GOLD và artifact phiên bản mới. Chưa
được phép kết luận generalization, scientific completion, model acceptance
hoặc homelab acceptance.
