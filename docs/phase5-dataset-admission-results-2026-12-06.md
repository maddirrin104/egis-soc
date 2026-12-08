# EGIS-SOC — Phase 5: admission, lineage và model acceptance

## A–B. Kết quả và chênh lệch dataset

Phase 5 đã thu nhận **2 tệp log / 76.062.021 byte** từ hai publisher và
lưu ngoài Git. **Không có incident mới được admit.** Cyber Czech/KYPO là
nguồn ưu tiên tiếp theo vì có exercise, khoảng giờ, trường phân đoạn, dữ
liệu Windows gốc trong JSON và rights evidence cho đúng tài liệu phát hành.
IoT-23 có quyền acquisition/quarantine cụ thể nhưng chưa đủ quyền sử dụng
standalone hoặc provenance/boundary để admit. Không tăng mẫu bằng chia
window; không retrain trên D02.

| Metric | Before | After | Delta |
|---|---:|---:|---:|
| Byte telemetry thu mới trong Phase 5 | 0 | 76.062.021 | +76.062.021 |
| Raw artifacts thu mới trong Phase 5 | 0 | 2 | +2 |
| Parsed telemetry occurrences trong Phase 5 | 0 | 148.668 | +148.668 |
| Normalized events mới theo canonical incident contract | 0 | 0 | 0 |
| Publisher original exercise runs mới (hai ngày cùng một run) | 0 | 1 | +1 |
| Publisher capture sessions mới (không phải simulation run) | 0 | 1 | +1 |
| Draft source/incident review slices có exact locators, chưa duyệt | 0 | 1 | +1 |
| Incident candidates có verified triage membership | 0 | 0 | 0 |
| Admitted development bundles | 10 | 10 | 0 |
| Admitted development evidence members | 162.320 | 162.320 | 0 |
| Lineage components có dữ liệu đã admit (PDS phụ thuộc nội bộ) | 1 | 1 | 0 |
| Newly qualified independent components / environments | 0 / 0 | 0 / 0 | 0 / 0 |
| D02 training pairs (S/C/I 399/354/355) | 1.108 | 1.108 | 0 |
| Admitted incident bundles train-eligible | 10 | 10 | 0 |
| Independent development validation bundles | 0 | 0 | 0 |
| Human-reviewed development references, NOT_GOLD | 20 facts / 50 pairs | 20 facts / 50 pairs | 0 |
| Human-reviewed references cho fresh validation | 0 | 0 | 0 |

## C. Acquisition và admission

### IoT-23: CTU-IoT-Malware-Capture-34-1 / conn.log.labeled

- Owner §2.1 đúng URL. GET 200 lúc 05:41:09–05:41:13 UTC; 2.926.718
  bytes và ETag `"2ca87e-60c44ac76eebd"` khớp HEAD. SHA-256
  `d69e49b2aae8c1bd33286936531658202dec47d989f0439bad3f8be180467a6e`.
  ETag không phải integrity hash của publisher.
- Parser xác nhận Zeek TSV 23 fields, 23.145 occurrences (dòng 9–23.153),
  0 exact row / UID repeats, 1.886 timestamp regressions theo thứ tự dòng.
  `ts` là epoch của bản ghi flow, biểu diễn UTC
  2018-12-21 14:50:16.870900 → 2018-12-22 14:50:13.942227.
  Độ dài 86.397,071327 giây khớp README; đây là corroboration, không
  phải clock attestation. README ghi RPi02, start local 15:49:28 CET ngày
  21/12/2018; header `#open/#close` là marker export tháng 03/2019 không
  ghi timezone, không dùng làm capture clock. Identity môi trường/sensor
  ID và generation settings của file cụ thể chưa độc lập xác minh.
- `id.orig_*`/`id.resp_*` là endpoint được ghi, không phải attacker/victim;
  `orig_bytes/resp_bytes` khác IP bytes; `-` là unset, không phải 0/False.
  Hai trường local direction flags unset toàn bộ. Inventory có 22.950
  endpoint occurrences global và 23.340 non-global; không xuất IP/UID.
  `label`/`det_label` không phải S/C/I hoặc proof of outcome.
- **HOLD.** [Trang publisher](https://www.stratosphereips.org/datasets-iot23)
  mô tả `bro/conn.log.labeled` là labeled flows từng capture, JSON-LD
  ghi CC BY 2.0. [Zenodo 4743746](https://zenodo.org/records/4743746) v1.0.0
  ghi CC BY 4.0, chỉ liệt kê tarball đầy đủ, không pin member riêng.
  README cùng directory yêu cầu authorization từ Stratosphere Lab và
  các hash trong README là hash mẫu malware, không phải tệp log.
  Không chọn một license theo suy đoán. Thiếu exact-file grant,
  export identity/source sensor và authorized use/privacy/retention;
  chưa có tenant, alert anchor/triage và exact incident membership.
  Không normalize canonically hoặc tạo annotation gold.

### Cyber Czech / KYPO: Windows Event Log export

- Masaryk University, [Zenodo 3746129](https://zenodo.org/records/3746129)
  v1.0.0 / CC BY 4.0, đúng file publisher đã liệt kê. GET 200 lúc
  05:46:32–05:47:16 UTC, 73.135.303 bytes; publisher MD5
  `15a57cf0aa84bd5cb8cb2032dfe69a1d` khớp local; SHA-256
  `02f03503981149cfde1635e43b1da024ab9ede27294a9be96783ba32a21c3771`.
  Tovarňák, Špaček, Vykopal, [data paper DOI](https://doi.org/10.1016/j.dib.2020.105784);
  [NÚKIB](https://nukib.gov.cz/cs/infoservis/aktuality/1330-probehlo-dalsi-technicke-cviceni-cyber-czech/)
  corroborates một exercise ngày 19–20/03/2019.
- Archive chỉ chứa thư mục Winlog với dictionary, hai schema và gzip JSONL.
  Không extract vào filesystem. Dictionary phân biệt `timestamp` (epoch
  ms) và `orig_timestamp` (ISO) đều là giờ **nhận** tại central server;
  XML `System/TimeCreated` là giờ **ghi event** của Windows. `host_ip` là
  sender, `exercise_segment` dựa vào IP sender; đây chưa phải tenant
  authorization, đồng hồ đồng bộ hoặc ground truth.
- Bounded prefix **299.997.341 decoded bytes**, 125.523 envelopes và
  XML System records đọc được, 10:00:00.051–13:34:36.958 UTC ngày 19/03.
  Đây **không phải toàn archive**; chưa đếm ngày 2. Trong prefix:
  0 mismatch giữa hai representations của receipt clock, XML source
  và receipt bằng nhau ở độ phân giải ms (không khẳng định offset = 0),
  15 exact repeated JSON line occurrences, 19 repeated source coordinates,
  61 declared host/segment pairs không phải tenants hay runs.
  Có 180 Security 4625; draft review chọn một source observation ở line
  **8.021** (offset decoded **19.629.116**, 4.085 bytes) theo locator
  đầu tiên; không suy luận compromise, causal relation, hay incident
  completeness. Một typed normalized **review view** được lưu riêng,
  không phải `EvidenceEvent` canonical, gold, hoặc training supervision.
- **HOLD.** Cần xác nhận privacy trên raw XML (account/host/command và
  dữ liệu ứng dụng có thể xuất hiện), sender/segment→sensor/tenant,
  source clock và một incident triage anchor/boundary được review với
  exact membership. Hai ngày/segment/host không sinh hai independent
  units. Có publisher-supplied observed windows, không có public
  attestation cho các candidate cụ thể.

### Nguồn khác đã mở đường hoặc loại trừ

| Nguồn | Chứng cứ và disposition |
|---|---|
| IoT-23 | CTU 43-1 HEAD 404, CTU 52-1 là 3.070.319.722 bytes, CTU Honeypot 4-1 là 61.653 bytes nhưng README vẫn yêu cầu authorization và thiếu exact licensed scope. Không tải thêm. |
| Splunk pinned `282ddc739c551822584515f10fc7849d1f736bba` | Ba lead mới: T1135 rapid authentication (2.683.521 bytes, YAML nói Sysmon dù tên file Windows Security), T1078 special logon (2.333.829), T1048.003 long DNS (35.488.685). Chưa thấy exact paths/blobs trong inventories đã kiểm; Apache-2.0 ở repo không xác nhận exact contributor payload; cả ba YAML ghi `attack_range` nhưng không có original execution ID, triage/membership và protected-family clearance. D-026 allowlist/continuity không mở rộng; NVM không rescreen. |
| OTRF | Không thấy evidence mới giải quyết exact artifact license MIT/GPL/third-party và reserved Windows/APT lineage; không tải lại hoặc mở payload. |
| BOTSv3/SOCBED/AIT | Giữ HOLD trước: authenticated native export; đúng run/export/sensor/clock/membership; hoặc v2.0/v2.1 protected ancestry. Không scan hoặc mở sealed payload. |
| Alternatives bổ sung | [LANL](https://csr.lanl.gov/data/cyber1/) DNS nhỏ nhất 177M, log chính vượt cap, red-team annotations riêng không có telemetry tương ứng; [Multi-source Cybersecurity LAN](https://zenodo.org/records/23388937) host-log archive 460.724.720 bytes; [SOC-MLD](https://zenodo.org/records/23116148) <100 MB nhưng archive trộn scripts với log, chưa có exact standalone telemetry được phép. Giữ làm lead, không tải. |

## D. Independent development validation và source-first review

- PDS01_ALL nối D02 và 150 exposed weak diagnostics qua ancestry; cả hai
  không làm validation. Historical lexical proxy có 9/150 gần trùng
  training ở mức ≥0,90; đây không phải kết quả leak audit mới.
- Hai source mới là unassigned quarantine; khác publisher/testbed chưa đủ
  chứng minh độc lập. Chưa có bằng chứng non-overlap toàn linh kiện với
  training/reserved; không đọc protected payload để tìm. Metadata graph
  và manifest eligibility là *pre-admission*, không phải split lock.
- File review private tách raw/source locator, đề xuất fact, claim, S/C/I
  và reason khỏi human decisions. Review bằng **Approve / Correct /
  Reject / Ambiguous** từng item hoặc batch những item đã kiểm thực sự.
  Chưa có human review, curated eligible references hay gold từ hai nguồn.
- Khi đủ điều kiện: gán whole components cho expanded train hoặc
  validation trước predictions. Một cohort dùng để điều chỉnh rules/fusion
  không làm assessment; chỉ dự trữ thêm cohort nếu số component thật đủ.
  Target 10 independent validation components là mục tiêu, không phải
  điều kiện để đổi labels/hạ threshold. Không bootstrap theo cặp claim.

## E–F. Training, temporal reliability và fresh evaluation

- **NOT RUN:** không có expanded train supervision mới hoặc validation
  eligible. D02 immutable; six prior manifests và 318 member SHA-256
  pins đối chiếu PASS, gồm fit/checkpoints và 277 embedding batches
  trong fit archive. Không unpickle, refit, tải model, hoặc chạy lại
  150 historically exposed predictions. Không chọn model từ F1/FSR cũ.
- [TemporalGroundedHybrid](../src/egis_soc/temporal_grounding_v3.py) được
  tái sử dụng như ứng viên development **chưa chọn**: chỉ exact
  Sysmon/Windows frames, binding host + ProcessGuid, cặp endpoint
  duy nhất, UTC rõ ràng; thiếu/mơ hồ → Insufficient; trực tiếp đảo
  thứ tự → Contradicted; semantic không ghi đè hard contradiction.
  Không áp dụng Sysmon-specific witness cho KYPO/Zeek tùy tiện. Các
  clock differences vừa quan sát là lý do phải khóa nguồn clock trước
  khi thử rule portability. Không thêm biến thể fusion từ historical
  outcomes hoặc sửa V5/V6.
- **Fresh matched evaluation, model acceptance và newly admitted
  multi-incident replay: NOT RUN.** Metrics, resource profiles và CI
  Phase 5 là NA (không phải 0). Khi có eligible cohort, giữ cùng
  claim/evidence, cùng serialization khi đo tác động training; so rule,
  TF-IDF/LR, pretrained-only, V6, historical SFT/CLS, expanded và
  remediated nếu có. Report per-class, Macro-F1, S precision/recall,
  FSR (C→S/I→S), confusion matrix, coverage/abstention/failure, p50/p95,
  RAM và source/environment; đăng ký floor trước fresh assessment.
  Source qualification chạy CPU là không phải model resource profile.

## G. W1–W8

| Week | Phase 5 disposition |
|---|---|
| W1 | Protocol, schemas, model/RQ definitions giữ nguyên, 10 accepted dev không chứng minh original M1 (0/10). |
| W2 | Acquisition thực tế và two-source qualification; review candidate chuẩn bị; admission và mục tiêu 50–60/80 còn thiếu. |
| W3 | Frozen retrieval và baseline reuse, no retrain; không có eligible additional supervision. |
| W4 | RQ1 primary vẫn V3 vs V2 cùng NLI/evidence, human-reviewed; formal NOT RUN, weak/exploratory không thay thế. |
| W5 | Giữ archived S2/S3; formal CFR/UCR/CSA/introduced unsupported NOT RUN, inference-time inventories không là gold. |
| W6 | RQ3 independent B chưa qualify/unseal; absolute OOD/drop NOT RUN; không đổi hostname/schema rồi gọi là OOD. |
| W7 | Giữ lineage-cluster protocol, floors và calibration/pre-test gates; 0 fresh eligible units, không CI. |
| W8 | Engineering prototype/draft reuse; no new incident E2E, no live SIEM/homelab, không nghiệm thu model hoặc science. |

## H–J. Artifacts, validation và quyết định

Private base `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/`:

- `phase5-iot23-acquisition-01/`: HTTP receipts, raw hash/size/ETag,
  readonly raw, qualification JSON, prior-artifact verification.
- `phase5-kypo-acquisition-01/`: pinned release metadata, preflight,
  receipt/HTTP metadata, readonly raw và qualification JSON.
- `phase5-execution-01/`: versioned aggregate, graph/eligibility,
  review slices và decisions template, additional source disposition,
  source/payload pins và context-preservation proof. Không ghi raw vào Git.

**Commands/results:** GET + size/checksum/reopen PASS cho 2 tệp.
`PYTHONPATH=.;src;scripts;tests`, `python -B -m unittest
test_phase5_zeek_qualification test_phase5_kypo_qualification
test_temporal_grounding_v3 test_offline_v6`: **29/29 PASS, exit 0**.
`scripts/phase5_zeek_qualification.py` và
`scripts/phase5_kypo_qualification.py` chạy trên đúng publisher-bound
raw SHA của acquisition receipt. Hai lần thử scan toàn member dừng exit 1 tại decoded cap 2,0 và 3,6 GB,
không dùng partial counts. ISIZE 3.559.875.506 là modulo 2³², không phải
chứng cứ kích thước đầy đủ. Chạy lại **prefix 300 MB** PASS, ghi rõ
completeness = false; không nâng cap tải 100 MB.
`scripts/context_status.py --check` và `git diff --check`: xem receipt validation trong private execution manifest.
Full regression NOT RUN: không thay runtime/security boundary; 899/899
là kết quả lịch sử, không phải lần chạy này.

**Một [owner batch](./phase5-owner-review-and-admission-amendment-v1.md).**
Ưu tiên confirm một triaged KYPO slice có provenance/membership/privacy
thật và review amendment nếu phù hợp; IoT rights do publisher giải quyết.
Không duyệt lại acquisition; không đánh dấu machine proposals làm human.
Nếu cần nguồn tiếp theo: thu prospective telemetry từ một isolated lab
do owner vận hành, với benign documented test actions, explicit run ID,
sensor clock/offset, privacy consent và membership ground truth ghi
ngay lúc chạy; chưa kết nối homelab.

**NOT READY** cho controlled homelab integration. Hai raw logs đã giữ
quarantine, nhưng không có thêm admitted incident, independent
validation hoặc fresh acceptance. Prototype offline không thay thế ba gate này.
