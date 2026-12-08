# EGIS-SOC — thực thi accelerated development/exploratory

**Kết quả chính:** đã chạy lại toàn bộ 50 PDS-01 pairs bằng final Remediated Hybrid v3, giữ nguyên prose, nhãn và evidence. Hybrid Macro-F1 **0,037736**, thấp hơn NLI-only **0,281305**; không dùng kết quả engineering 0,933 để đại diện cho tập này. Không thu được telemetry mới hoặc admit thêm incident. Original M1 **0/10**, independent gold/B và confirmatory RQ1–RQ3 vẫn chưa hoàn thành.

Quyền thực thi đến từ D-035/D-040/D-041 và task hiện tại; D-038 không được dùng như blanket authorization. [D-043 scope đề xuất](../proposals/d043-accelerated-exploratory-scope-v1-2026-12-02.md) chưa được áp dụng. Một [owner packet](accelerated-owner-actions-2026-12-02.md) chứa các hành động còn thiếu, exact paths và PowerShell commands. Không đổi Hybrid, NLI, threshold, prompt, fusion, labels, split hay archives cũ.

## I. New data acquired và actual admission

| Source | Files mới acquire | Files có sẵn đã kiểm tra | Bundles mới | Lineage / admission |
|---|---:|---|---:|---|
| PDS-01 | 0 | Accepted snapshot dùng cho model execution | 0; giữ 10 accepted development scenarios | Một PDS01_ALL component; NOT_GOLD |
| O5 | 0 | Hai ZIP đúng vị trí/kích thước; source manifest replay PASS; payload rehash NOT RUN | 0 | Original operator/collection/run/template UNKNOWN; `export-a` rỗng |
| D-026 | 0 | A01–A16: 16/16 regular files đúng expected size; audit sequence 58 và local pin replay PASS | 0 | Custody độc lập chưa chứng minh; không raw rehash/inspection/admission |
| LSASS01 | 0 | Cả Host và Zeek destination vẫn absent | 0 | D-036 procedure đã duyệt; custody recovery/independent inputs/elevation còn thiếu |
| AIT v2.1 | 0 | Official record và exact archive metadata; không tải ZIP | 0 | External simulation candidate; chưa admission hoặc qualified independent B |

[Machine-readable availability receipt](../../experiments/accelerated_research_20261202/source-availability.json) ghi đầy đủ paths, expected sizes/hashes và pinned source paths. **Không gọi metadata download là telemetry acquisition.** Không re-download bất kỳ acquired artifact nào.

O5: hai file dưới `data/raw/otrf/o5/`, Sysmon ZIP 7,031 bytes và PCAP ZIP 3,439 bytes, source commit `d9d40ef123d2c87d5d3df28c96bcab4f0faccc87`. Historical SHA-256 lần lượt `c667b9e7e3a7969e3ef612e65a7dd5f122c856aa5e8b89db935b82b18d2f8b69` và `8ca6128bb0f14c88d9c2bdd6bb29c6ecd8210e5f8c337a4b66d85c5672491c6a`; đây là pins từ manifest, **không phải raw rehash mới**. Historical format assessment có 93 host rows (76 projected/17 quarantine), 67 PCAP packets; session này không tái diễn giải chúng thành incident. MIT/GPL ambiguity và giới hạn D-017 acquisition/private inspection không tự cấp A-use. Original incident/run và boundary vẫn thiếu.

D-026: source revision `eac2f8f675ec31a6618003399dcc53641524e673`; byte-size checks PASS 16/16, A17/A18 absent. Zero exact **expected artifact SHA-256 overlap** với PDS-01 manifest; không phải fresh raw-hash comparison, event-level overlap audit hay chứng minh collection independence. [Screen hiện có](w2-d026-real-source-screen-2026-10-26.md) ưu tiên A14, sau đó A04/A13/A15 cho factual review. A01/A02 là hai capture-window hypotheses; A03 cách nhiều năm; A05–A08 không đủ chứng minh một complete Snake incident. Chưa artifact nào qualify thành additional accepted development incident theo current approvals.

## II. Blockers đã tháo gỡ hoặc thu hẹp

1. **Đã tìm được exact custody paths:** original backup/head có 33-object inventory, và receipt/head có sequence 5 tại LocalApplicationData. Sáu head files (genesis + 5) cùng batch digests/link nội bộ khớp. [Receipt quan sát](../../experiments/accelerated_research_20261202/custody-observations.json) không khẳng định independent custody hay SACL PASS.
2. **Đã xác định nguyên nhân sâu hơn của LSASS:** checkpoint 5 tồn tại và nối checkpoint 4, nhưng owner record lịch sử ghi thiếu independent capture-time pin. D-025-A1 vẫn proposed. Không thể giải quyết chỉ bằng điền hash current file; lệnh cũ dùng checkpoint 4 đã stale. Current Security rollover/retention chưa kiểm tra vì token không elevated. Không xin lại D-036.
3. **Đã xác minh availability thay vì chỉ dựa vào handoff:** O5 2/2 và D-026 16/16 còn tại chỗ. Không giả vờ admission được mở chỉ từ presence/size.
4. **Đã sử dụng quyền development hiện có:** đánh giá 50 pairs đã chạy, không chờ D-032 hay exploratory amendment để làm phần D-035 đã cho phép.
5. **Đã khắc phục local backend:** lần S01 đầu thất bại `LOCAL_BACKEND_UNAVAILABLE` trước generation. Archive giữ nguyên; Ollama được khởi động hidden trên localhost, model digest khớp D-041; retry dùng directory mới. Không thay cấu hình để cứu kết quả.

## III. Actual experiments — RQ1 development diagnostic

[Full-population runner](../../scripts/pds01_frozen_v3_evaluation.py), [sanitized aggregate](../../experiments/accelerated_research_20261202/rq1-summary.json). Private per-pair archive: `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/frozen-v3-full50-20261202/`. 50/50 pairs, 0 excluded, 0 missing outputs; 46 Supported / 1 Contradicted / 3 Insufficient. Fresh local pinned NLI inference; V1 predictions reused from the verified historical `pds01-full-v3` archive, not retrained or promoted to independent validation.

| Arm | Macro-F1 | F1 S / C / I | SP | SR | FSR (C/I denominator) | Review Rate | Rule applicability |
|---|---:|---|---|---|---|---|---|
| V0 frozen rule-only | 0.037736 | 0 / 0 / 0.113208 | NA (0 predictions S) | 0/46 | 0/4 | 50/50 | 0/50 |
| V1 historical TF-IDF + LR | 0.319444 | 0.958333 / 0 / 0 | 46/50 | 46/46 | 4/4 | NA | NA |
| V2 pinned NLI-only | 0.281305 | 0.296296 / 0.047619 / 0.500000 | 8/8 | 8/46 | 0/4 | 1/50 | NA |
| V3 final Hybrid | 0.037736 | 0 / 0 / 0.113208 | NA (0 predictions S) | 0/46 | 0/4 | 50/50 | 0/50 |

V1 là **resubstitution train diagnostic**: đo trên population đã fit, class imbalance nặng, falsely Supports cả 4 non-Supported pairs. V2 dự đoán Contradicted sai trên 38/46 Supported pairs. V3 không false-support ở đây vì abstain toàn bộ, đồng thời mất toàn bộ Supported recall; không diễn giải đó thành cải thiện chất lượng.

**Schema compatibility:** 50 natural-language pairs không có structured proposition hoặc whole-text certificate tương ứng trong accepted annotation contract. Không rewrite claim từ evidence, không sinh certificate dựa vào nhãn. Frozen rule API vẫn trả NOT_APPLICABLE và frozen conservative fallback trả Insufficient. Structured subset supplied **0/50**, subset metrics NA; không loại 50 pairs khỏi mẫu số. Đây là đánh giá input compatibility/full-population diagnostic, không phải structured-subset effectiveness. V2/V3 dùng cùng claim/evidence/checkpoint/logits và thresholds; kiểm tra equality PASS 50/50. Ba NLI inputs bị truncation, vẫn giữ trong mẫu số. Các latency của V0/V2/V3 trong aggregate là thời gian chung của lượt compare, không dùng để so sánh tốc độ từng arm.

Inference exception policy: abort completed metrics thay vì loại pair hoặc tự coi missing là correct; run thành công này không có exception. Hashes accepted source/label files và historical inputs được existing adapters kiểm tra; raw/labels không bị đổi. NOT_GOLD, không independent test, không confirmatory RQ1.

## IV. RQ2 development execution và source assessment

**10/10 scenarios hoàn tất:** chạy mới S01/S02/S03/S06/S07/S10/S11; reuse đúng ba v3 archives S05/S08/S12, không regenerate. S01 initial backend failure vẫn giữ; retry mới thành công. [Aggregate và per-scenario counts](../../experiments/accelerated_research_20261202/rq2-summary.json), [aggregation runner](../../scripts/pds01_accelerated_summary.py). Đây là actual local Qwen + pinned NLI execution, không phải unit-test evidence.

| Đo lường | Kết quả / denominator |
|---|---|
| S0/S1 generation | Hai saved generations/scenario, 10 scenarios; 14 generations mới ở 7 scenarios |
| S1 structured claims → S2 kept | 30 → 30; 0 abstained, 0 removed |
| Common S2 fork integrity | 10/10 PASS |
| Operational omission candidates | 64; criticality UNADJUDICATED, không phải 64 missing gold facts |
| Repair attempts / accepted | 20/20; tối đa hai mỗi scenario theo config frozen |
| S3 final claims | 50; 5/scenario |
| S2 claim retention trong S3 | 30/30 |
| S2 local source-field support | 30/30 |
| S3 local source-field support / citation validity | 50/50 / 50/50, hai checks khác nhau |
| Introduced source-field inconsistencies | 0/20 accepted repairs; chưa thay thế semantic unsupported-claim judgments |
| Structured NLI truncations | 0 trên 30 proposed claims + 20 repairs |
| Development CFR/UCR/CSA; critical-fact omissions | NA: thiếu fact-to-summary coverage judgments và full semantic emitted-claim adjudication |
| Confirmatory RQ2 metrics | NA |

Source assessments dùng existing `assess` routine, đối chiếu full observed-field template, event/host/time/value, scoped cited evidence và immutable locator; không đọc verifier score/prediction để quyết định support. Kết quả mang provenance **AI_AUTHORED_LOCAL_DETERMINISTIC_SOURCE_ASSESSMENT_NOT_INDEPENDENT_GOLD**; owner chưa review. 35 final claims mới (gồm 14 repairs mới) có assessments; 15 claims cũ được recheck. New source-first critical facts **0**; independent gold judgments **0**. Existing 20 reviewed facts/19 eligible high-or-medium supported observable facts giữ nguyên; không tạo fact reference từ generator/operational inventory. Có 44 operational candidates ngoài hai-round cap, nhưng không được gọi là 44 critical omissions.

Các view nội bộ để owner kiểm tra source interpretation, relevance và completeness:

| Scenario | Private read-only source review | Run provenance |
|---|---|---|
| S01 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S01-20261202/review.html) | New technical retry; initial failure retained |
| S02 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S02-20261202/review.html) | New |
| S03 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S03-20261202/review.html) | New |
| S05 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S05-20261202/review.html) | Reused v3 |
| S06 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S06-20261202/review.html) | New |
| S07 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S07-20261202/review.html) | New |
| S08 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S08-20261202/review.html) | Reused v3 |
| S10 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S10-20261202/review.html) | New |
| S11 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S11-20261202/review.html) | New |
| S12 | [5 claims](../../../egis-w2-backup/pds01/development-experiments-v1/accelerated-source-review-S12-20261202/review.html) | Reused v3 |

These views reuse the existing renderer, not a rebuilt dashboard. They do not save human decisions. This structured generated-claim population differs from the original prose pairs in RQ1; its field-match success does not contradict or rescue the negative 50-pair benchmark.

## V. External environment và RQ3

[Selected artifact receipt](../../experiments/accelerated_research_20261202/ait-selected-artifact.json): official [AIT v2.1](https://zenodo.org/records/19483937), `russellmitchell_no-pcaps.zip`, 522,084,364 bytes, MD5 `abb43a46c70939ad9f98669e3510d2b7`, CC BY-NC-SA 4.0 theo record. Exact download URL và proposed protected destination nằm trong owner packet. Local SHA-256 chưa tồn tại.

Nguồn mô tả AIT/Kyoushi testbed doanh nghiệp nhỏ, mô phỏng 4–6 ngày, host audit/auth/syslog và network DNS/Suricata; no-PCAP là variant cùng simulation. Catalog russellmitchell nêu simulation 2022-01-21–25 và attack 2022-01-24 03:01–04:39. Timezone, exact per-member schema/licenses, immutable per-run deployment metadata và source overlap cần kiểm tra sau acquisition được phép. Archive dự kiến có `dataset.yml`, `environment/`, source logs trong `gather/`, attack timeline và labeling rules; không chạy bundled code, không coi upstream attack labels là EGIS gold. Tám testbeds/toàn bộ 16 archive variants không chứng minh 16 independent incidents.

Separate published AIT collection là bằng chứng nguồn tốt hơn việc đổi hostname/IP trên Splunk, nhưng chưa đủ qualification final Environment B. OTRF candidates vẫn vướng operator/run và A-role lineage; O1/B-reserved không được mở. Dữ liệu AIT nếu được dùng cho exploratory/development sẽ không được tái sử dụng như sealed independent test trái protocol. Không tạo normalized IDs/bundles từ catalog metadata.

**Task H BLOCKED:** chưa có exact AIT acquisition/custody/admission/use decision; không telemetry B, không cross-environment inference, không A-to-B drop. Owner packet tách rõ acquisition/private inspection và subsequent exploratory admission. Không có RQ3 metric thay thế bằng synthetic perturbations.

## VI. Validation, scope và next action

11/11 focused tests PASS (`test_remediation_candidate_v3`, `test_pds01_development_experiment`, `test_final_claim_review`); actual 50-pair replay exit 0 và per-pair/source integrity checks PASS. 158 engineering pins PASS trước execution. Full regression/final checks được ghi tại [validation receipt](../../experiments/accelerated_research_20261202/validation.md).

Thay đổi code chỉ thêm hai scripts phục vụ actual evaluation/result aggregation; không thêm verifier candidate hoặc validator infrastructure. Pre-existing dirty tree được giữ nguyên, không stage/commit/push/reset/stash. Active research protocol, annotation guidelines, experiments config, frozen splits/gold, sealed B và release-pinned code không sửa.

Scope nhỏ nhất có thể đóng có trách nhiệm là D-043 Option B: mười development scenarios, matched diagnostics, source-grounded owner review và negative/error analysis; thêm một external simulation nếu được phép. Không cần đợi LSASS mới khai thác PDS-01. Bước tiếp theo: owner dùng **một packet** để xử lý custody recovery/Administrator diagnostic, quyết định exact AIT intake/use và chọn D-043. Chưa có quyết định thì không gọi original research hoặc exploratory cross-environment study là hoàn tất.
