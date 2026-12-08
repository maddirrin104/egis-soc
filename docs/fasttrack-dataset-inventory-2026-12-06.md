# EGIS-SOC — kiểm kê dataset và eligibility, 06/12/2026

**Không có incident mới đủ điều kiện.** Kiểm kê xác minh snapshot train-only
hiện có, không mở formal test/OOD, không tải lại, không sao chép raw và không đoán
incident từ file, host, thời gian, số bucket hay mô tả scenario.

## Kiểm kê và eligibility matrix

| Nguồn / quyền sử dụng | Số file và bytes | Raw → normalized → bundle | Annotation, lineage, vai trò |
|---|---:|---|---|
| [Splunk Attack Data PDS-01 raw](../../../project/data/public-dev-raw), XML trong `.log`; Apache-2.0 cấp repo và quyền local development theo từng source | 15 / 375.340.453 | Audit trước: 231.408 occurrences parse trên 12 artifacts của 10 candidate hoàn chỉnh; không phải toàn bộ 15 files. [Bundle đã accept](../../../egis-w2-backup/pds01/reviewed-development-v1): 162.320 evidence members / 10 scoped scenario bundles. | 20 facts (19 đủ điều kiện *development* theo tiêu chí đã ghi), 50 pairs **46 S / 1 C / 3 I** qua solo owner review. `NOT_GOLD`, 10/10 bundles có facts và pairs; `PDS01_ALL` là 1 nhóm phụ thuộc bảo thủ, 0 original/independent incidents đã chứng minh. Chỉ train-designated development; được replay offline. |
| [Splunk Attack Data D-026 staging](../../../project/data/public-pilot-raw), XML trong `.log`; source-specific activation chưa có | 16 / 247.386.156 | [D-026 screen](datasets/w2-public-fast-track-run-screen-2026-10-26.md): 160.313 physical XML lines trên 16 files đã tải; không phải accepted events. 13 catalog groups không phải 13 incidents; 0 bundle đủ điều kiện. | Candidate HOLD; chưa có review membership, original run, annotation hay train/validation. Chỉ kiểm file metadata phiên này, không đọc payload. |
| [V2 Splunk + EVTX](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-20261203-01); rights/privacy theo owner grant, chỉ exact train membership; không redistribute | 20 XML `.log` + 8 EVTX / 41.712.561 | Ingest receipt: 25.553 framed records (25.453 XML + 100 EVTX), 16 quarantined, 25.537 normalized. **26/28** source scopes được admit, 25.268 admitted occurrences → 25.266 unique members; SP07/SP15 HOLD. Không có incident bundle đủ điều kiện từ các scope này. | Original runs UNKNOWN; 0 independent incidents, 0 fresh validation. Cùng PDS, 33 scopes đóng góp Dataset D v02; corpus D có 584 PDS / 406 Splunk / 118 EVTX pairs, không phải 33 incidents. |
| [OTRF O5 ZIP](../../../project/data/raw/otrf/o5); quyền hạn chế theo D-017, MIT/GPL còn mâu thuẫn; không redistribute | 2 / 10.470 | Syslog/XML và capture; diagnostic cũ ghi 93 Syslog records, 76 parse được; không phải event total toàn source. 0 bundle. | HOLD, không có original-run/triage/rights release cho development hoặc labels. Hai OTRF V2 chưa acquire theo grant SP20+EV8. Phiên này không mở ZIP hoặc capture. |
| [BOTSv3](../../../egis-w2-backup/pds01/development-experiments-v1/botsv3-acquisition-20261205-01/botsv3_data_set.tgz); CC0-1.0, restricted local, retention review 31/01/2027 | 1 / 335.251.397 | Native index TGZ, 352 members; historic bounded probe 1.078 XML, 39 flagged, 27 previews; native event total UNKNOWN. 0 qualified bundle. | Selection-only HOLD: 0 eligible labels, 0 original/independent incidents đã chứng minh. Staged copy 20 files chỉ là bản sao một bucket, không cộng vào số raw. |
| [SOCBED](../../../egis-w2-backup/pds01/development-experiments-v1/eval-public-acquisition-20261204-01/socbed/dataset.zip); repository MIT, không phải third-party/privacy clearance toàn corpus | 1 / 77.984.817 | ZIP, 40 Windows JSONL iteration locators / 4 host-config groups; 422.649 raw occurrences → 322.741 normalized, 321.950 không bị regex flag vẫn HOLD; 948 conflicts; 0 qualified bundle. | 40 iterations không chứng minh 40 runs độc lập. Một lineage bảo thủ, 0 independent qualified; 4 source-observation seeds chưa human-reviewed, không tạo S/C/I prevalence hoặc train/validation. |
| [Repository fixtures](../tests/fixtures), JSON | 15 fixture files, không phải 15 incidents | Synthetic/authored engineering fixtures và phụ trợ. | Không đưa vào fit D, held-out hoặc homelab acceptance. |
| Reserved Windows/APT, AIT-B, formal test/OOD | Không mở payload; số eligible mới **0**, tổng protected population không xác minh ở phiên này | Không lấy count từ tên file/corpus; không dùng để training/evaluation. | Không đổi role. Không có export homelab mới đủ điều kiện được cung cấp cho phiên này. |

## Blockers theo ưu tiên

1. **Validation / scientific — phương pháp và human review.** Không có population
   development validation độc lập đủ điều kiện. Cần thu nhận incident đã triage,
   original run/sensor/clock/membership/tenant, role theo component trước inference,
   source-first facts và genuine S/C/I. Không tách claim pairs ngẫu nhiên.
2. **BOTSv3 — external access + provenance/human.** SHA-256 archive đã kiểm lại,
   vẫn **HOLD**. Bản copy bucket đã chuẩn bị; intake chưa có authenticated guest
   route hoặc metadata native đủ để qualification. Không reapprove acquisition/
   privacy; quyền hiện có không thay thế authenticated route. Native export, kể cả
   khi chạy được, không tự chứng minh triage/membership/run/clock hoặc riêng tư.
   [Receipt và bước owner](botsv3-acquired-targeted-qualification-2026-12-05.md).
3. **SOCBED — thiếu metadata + human/role.** SHA-256 archive đã kiểm lại; dùng số
   đếm từ [qualification](socbed-qualification-diagnosis-2026-12-05.md), không quét
   lại raw. Còn thiếu liên kết run→export/sensor, cửa sổ xuất/clock, membership,
   privacy và overlap/lineage. Không sửa source conflicts bằng quy tắc tùy ý.
4. **OTRF/D-026 — phạm vi nguồn và triage.** Byte presence không gỡ quyền sử dụng,
   custody hoặc original-run boundaries. PDS-01 S04 vẫn thiếu modality và S09
   có hai thời đoạn không đủ căn cứ để ghép hoặc nhân thành hai incident.
5. **Homelab — live prerequisites.** Read-only endpoint, effective TLS/CA, token
   scope, allowlists, canonical membership và Ollama listener chưa được thực chứng
   ở môi trường pilot. Không dịch training eligibility thành permission live.

## Before / after và QA

| Đơn vị đã xác minh | Trước | Sau |
|---|---:|---:|
| Scoped development bundles | 10 | 10 |
| Bundles có facts / có pairs | 10 / 10 | 10 / 10 |
| Reviewed development facts / pairs | 20 / 50 | 20 / 50 |
| Dataset D v02 train-only pairs | 1.108 | 1.108 |
| D v02 S / C / I | 399 / 354 / 355 | 399 / 354 / 355 |
| Original independent incidents / fresh validation incidents đủ điều kiện | 0 / 0 | 0 / 0 |
| Human judgments mới / admissions mới | 0 / 0 | 0 / 0 |

Các scope mới của V2 không tự tạo incident. D01 (992 pairs, lỗi casing) vẫn
`DO_NOT_TRAIN`; historical C (540 pairs) không cộng với D, hoặc dùng làm validation.
[Dataset D v02 manifest](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-d-train-20261204-02/manifest.json)
đã verify; [QA cũ được xác minh hash](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-d-train-20261204-02/quality-review.json):
0 lỗi contract, 0 exact duplicate inputs, 0 conflicting same-input labels,
0 single-label templates; 5 claim families, 20 finite frames, max 2.041 tokens.
Đây là **RULE_DERIVED**, không có human QA mới, không chứng minh hiểu prose tự nhiên;
observed field/order không đồng nghĩa causal outcome, evidence thiếu không phải C.

Metadata-only snapshot mới [inventory.json](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-quarantine-20261206-01/inventory.json),
[quarantine.json](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-quarantine-20261206-01/quarantine.json)
và [manifest.json](../../../egis-w2-backup/pds01/development-experiments-v1/fasttrack-quarantine-20261206-01/manifest.json)
ghim archive và receipt đã dùng; không chứa raw, không thay quarantine ledger cũ.
Số bytes cho OTRF/D-026/PDS raw đến từ filesystem metadata; counts lịch sử được ghi
riêng với counts xác minh mới. Không cộng các bộ con hoặc versions có thể overlap.
