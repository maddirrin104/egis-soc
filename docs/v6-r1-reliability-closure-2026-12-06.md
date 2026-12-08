# EGIS-SOC — Delegated development admission và V6-R1 (06/12/2026)

## A. Kết luận

Đã thi hành quyền review development, adjudicate batch exact và đánh giá
V6-R1 trên **150 cặp chẩn đoán đã lộ**, rồi chạy pipeline **offline trên S12**.
Không có incident hoặc lineage độc lập mới đủ điều kiện. **Giữ D03 và V6
Structured provisional; không promote R1.** R1 giảm false support trên mẫu
chẩn đoán nhưng coverage không-abstain giảm, chưa có fresh validation.

## B. Quyền và quyết định theo nguồn

[V1](phase5-owner-review-and-admission-amendment-v1.md) khớp SHA-256
`a6ed08a98558bfadab0a7cbf62d049f2a2ed27ad8bc819ebb888875156fca903`
và được duyệt giới hạn ở development. [V2](phase5-delegated-ai-development-review-v2.md)
SHA-256 `baeef4a85248e27b055e643d99ec37e801e624415eeb901dc9e336d997e71239` áp dụng quyền mới theo chỉ thị §§1, 4–17.
Quyết định item ghi **Codex / AI_AGENT / OWNER_DELEGATED**, thời điểm UTC, pin của
manifest, locator, rationale, uncertainty và eligibility; không có phê duyệt
từng mục của người được gán thay. Không đổi protocol, frozen V5/V6, protected
test/OOD hoặc chuẩn gold độc lập.

- **Exact batch: 13**, 11 ACCEPT ở cấp **quan sát**, 0 CORRECT, 0 REJECT,
  2 HOLD ở cấp incident. Không có canonical admission. 17 nhận định
  source-first NOT_GOLD (13 S / 2 C / 2 I) gồm 11 KYPO và 6 SOCBED; không dùng
  train, validation hay làm human reference.
- **SOCBED:** replay 4 Windows locators và 4 Sigma joins gắn ứng viên, dùng
  receipt đã xác minh 88/88 joins ở hai exports. Cùng agent/computer/process
  entity và thứ tự theo đồng hồ ghi nhận không xác nhận đồng bộ giữa sensors,
  nhân quả hay compromise. 40/40 iteration có exact member inventory và
  Windows mechanical receipt; 38 iteration còn lại được xét bằng index,
  không chạy raw joins vì vẫn vướng điều kiện chung. Giữ nguyên **948 conflict
  dispositions** trong ledger 100.699 rows. Hai candidate HOLD: custody/use
  selection-only, sensor/clock/tenant, privacy và role/lineage chưa đủ cho admit.
- **KYPO:** replay 12 locator duy nhất bằng decoded offsets, một lượt forward
  decompression đến anchor cuối; không quét lại 2.901.154 dòng. Hai quan hệ
  fail→success là thứ tự ghi nhận trong cùng scope và account/domain **được
  ghi**, không phải liên kết session, actor hay causality. 11 hồ sơ vẫn thuộc
  một exercise qua hai receipt intervals; chưa có exact triaged membership,
  exclusions, attested mapping và privacy/role đủ để admit.
- **V2/PDS:** 26/26 restricted train scopes có receipt membership/card khớp
  pin; không scope nào có original run đã biết và đủ triaged boundary/
  completeness trong hồ sơ. Giữ nguyên quyền train, không chuyển vai trò hay
  biến thành incidents. PDS giữ nguyên 10 bundles, không clone; S04 thiếu
  artifact cần thiết, S09 chưa xác minh đủ cross-file membership.
- **Nguồn khác:** IoT-23 thiếu exact standalone grant và export/scope;
  D-026 chưa có custody continuity và exact source đủ để kích hoạt; OTRF O5
  thiếu artifact rights/custody và lineage disposition; BOTSv3 thiếu
  authenticated native offline export có membership. AIT vẫn reserved, không
  mở. Không có raw mới, không có live SIEM.

QA ghi 0 trùng exact claim+evidence, 7 dòng lặp text (locator khác), 33 cặp
text không giống hệt nhưng char 3–4 gram cosine ≥0,90. Đây chỉ là proxy tương
đồng câu mẫu, không phải independent evidence hoặc leakage PASS. Toàn bộ 17
nhận định vẫn ở khâu observation/review; giữ D03 QA và lineage audit đã pin.

## C. Dataset trước/sau

| Đơn vị | Trước | Sau | Delta |
|---|---:|---:|---:|
| Admitted incident bundles | 10 | 10 | 0 |
| Canonical evidence members | 162.320 | 162.320 | 0 |
| Connected components trong admitted dataset | 1 | 1 | 0 |
| Independently qualified original components | 0 | 0 | 0 |
| Original runs xác minh trong admitted bundles | 0 | 0 | 0 |
| New admitted collections / environments | 0 / 0 | 0 / 0 | 0 / 0 |
| KYPO observation packets | 11 đề xuất | 11 AI-reviewed | 0 packet mới |
| SOCBED catalog iteration locators (không phải independent runs) | 40 | 40 | 0 |
| Training pairs | 1.134 | 1.134 | 0 |
| New batch AI-reviewed development annotations | 0 | 17 NOT_GOLD | +17 |
| Independent validation bundles | 0 | 0 | 0 |
| New human-reviewed gold references | 0 | 0 | 0 |

Các source HOLD không thêm connected component **đã admit**. V2/D03 kế thừa
train ancestry; exposed-150 chia sẻ PDS lineage. SOCBED và KYPO giữ nhóm
chưa assign, không giả định non-overlap. Không tạo split hay D04 rỗng, không
đụng niêm phong formal.

## D. Training và selection

D03 hiện có 417 S / 361 C / 356 I; lần fit trước đã chạy TF-IDF/LR và frozen
ModernBERT CLS/LR trên 1.134 cặp (1.108 cached + 26 embeddings mới). Phiên này
không fit lại, không SFT/PEFT hoặc Qwen tune. Đã nạp hai D03 artifacts sau
kiểm SHA, dự đoán đủ 150 hàng bằng cùng cached CLS revision/serialization,
và seal baseline trước R1; seal predictions trước đọc reference labels
trong runner. Đây là cohort đã lộ từ trước, không phải blind/fresh.

Pin D03 train `bad36ee44544fc1a334765716500fdb2a482bbe6616a76f8fa35c1308b9db706`,
fit `5f7978e3742706d50b9408fa5a57d9ddcbd7a278f978ea91ce33bc7924ed6d44`.
R1 là versioned logic/fusion, không phải encoder hoặc head mới.

## E. Remediation

[Candidate](../src/egis_soc/pds01/reliability_candidate_v6_r1.py) là opt-in,
không sửa baseline. [Tests](../tests/test_reliability_candidate_v6_r1.py)
gồm 10 synthetic regression tests, không phải independent empirical cohort.

| Mechanism | Quyết định |
|---|---|
| Temporal | Xác minh hai endpoint bằng citation hoặc host/event/time và ProcessGuid; đối chiếu recorded clocks trong domain đã bind, precision theo timestamp gốc. Strict order đảo chiều → C; equal/overlap, unknown clock hoặc không so sánh được → I. |
| Missing endpoint | Thiếu/ambiguous endpoint hoặc thiếu field để bind process → I/review; không cho semantic S thay thế bằng chứng bắt buộc. Không áp yêu cầu hai events cho observation một event. |
| Field verification | Chỉ diễn giải field đã biết đúng provider/channel/event type và exact unique record. Hỗ trợ giá trị tương đương theo type; giá trị trực tiếp xung đột → C; không có/không rõ field → I. Không lấy giá trị của record khác. |
| Entity/scope | Kiểm host, ProcessGuid, evidence provenance và incident/tenant; không nối theo bare PID. Cross-incident/tenant và citation sai scope không đi qua verifier. |
| Evidence-aware fusion | Giữ typed proof/refutation, route semantic conflict/thiếu bằng chứng đến review. Causal, outcome hoặc session hypothesis không có proof không được biến thành S chỉ từ semantic score. Không blanket abstention; các family chưa được xác minh vẫn cần analyst review. |

Grammar cố ý hữu hạn: không tuyên bố giải được mọi prose, cross-sensor time,
session identity hoặc attack outcome. [Runner](../scripts/v6_r1_reliability.py)
so sánh ablation và replay offline; dùng baseline V6/retrieval/generation/
repair hiện hành với injection explicit. Không thay default runtime.

## F. Matched results — exposed 150, không dùng để chọn model

50 S / 50 C / 50 I; 10 PDS source groups, **1 dependent lineage**. Không có
pairwise inferential CI. V6 Structured dùng view khác; SFT là checkpoint
khác, nên không quy mọi chênh lệch cho training hoặc fusion. Test case
membership giống nhau. Review 150/150 và failures 0/150 ở mọi arm.

| Arm | Macro-F1 | S precision | S recall | FSR / 100 | C→S + I→S | Coverage |
|---|---:|---:|---:|---:|---:|---:|
| V6 Structured (archive) | 0,6620 | 57,7% | 90% | 33 | 14+19 | 86,7% |
| ModernBERT SFT 540 (archive) | 0,7133 | 73,5% | 72% | 13 | 11+2 | 100% |
| D02 hybrid 120 (archive) | 0,7904 | 69,0% | 98% | 22 | 13+9 | 86,7% |
| D02 hybrid 600 (archive) | 0,8047 | 72,7% | 96% | 18 | 9+9 | 86,7% |
| D02 hybrid 1.108 (archive) | 0,7998 | 77,8% | 84% | 12 | 6+6 | 86,0% |
| D02 proof-required (archive) | 0,6548 | 100% | 34% | 0 | 0+0 | 61,3% |
| D03 TF-IDF/LR | 0,2645 | 31,4% | 54% | 59 | 27+32 | 100% |
| D03 + unchanged V6 | 0,8065 | 78,2% | 86% | 12 | 5+7 | 86,7% |
| Temporal only | 0,8472 | 86,3% | 88% | 7 | 0+7 | 82,7% |
| Missing endpoint only | 0,8653 | 89,6% | 86% | 5 | 5+0 | 73,3% |
| Field only | 0,8338 | 78,2% | 86% | 12 | 5+7 | 77,3% |
| Entity/scope only | 0,8065 | 78,2% | 86% | 12 | 5+7 | 86,7% |
| Fusion only | 0,8065 | 78,2% | 86% | 12 | 5+7 | 86,7% |
| **R1 combined** | **0,9345** | **100%** | **88%** | **0** | **0+0** | **60,0%** |

FSR = (C→S + I→S)/(C + I) trên cùng denominator 100. Baseline và R1,
hàng true S/C/I, cột predicted S/C/I/FAILED:
`[[43,6,1,0],[5,39,6,0],[7,4,39,0]]` →
`[[44,0,6,0],[0,46,4,0],[0,0,50,0]]`.
R1 F1 S/C/I: .9362/.9583/.9091. Abstentions 20→60 trên 150: tăng 40 cases,
coverage giảm **26,7 điểm %**. Không bỏ denominator và không biến NA thành 0.
Full per-class, per-source, per-lineage, per-kind/format và latency trong
`metrics.json`; entity/scope và fusion không có measured gain trên cohort này.

D03+V6 p50/p95: 1.117,53/2.225,43 ms; R1: 1.117,30/2.225,23 ms, gồm encoder
timing **lưu trước** cộng head+fusion mới. Head+fusion mới riêng: 1,10/1,83 ms
và 1,12/1,71 ms. Cached scoring worker peak 828.604.416 B; encoder worker
lưu trước 1.877.831.680 B, không phải combined runtime RAM.

## G. False support trước/sau

Hybrid 120 lịch sử có 22 lỗi (10 reversed order, 9 missing endpoint, 3 field
conflict); cả 22 là unsupported pattern có semantic S, **không phải** semantic
ghi đè hard C. D03 unchanged trên cùng 150 còn 5 C→S + 7 I→S đều thuộc
temporal-family. Temporal-only xử lý 5 C→S, endpoint-only xử lý 7 I→S; combined
0/100 với weak references. Field-only cải thiện F1 nhưng không làm giảm
false support của D03, do D03 baseline không còn field false-S trên cohort.
Không dùng các kết quả này làm acceptance threshold hoặc tuyên bố ngoài mẫu.

## H. Offline replay — S12, actual models

184 accepted events → 3 retrieved; Qwen gọi thực tế, 8 ModernBERT calls.
6 draft claims: 4 S (3 typed, **1 semantic hypothesis cần review**) và 2 I.
Hai repair được kiểm lại và có typed support, không thấy lỗi citation,
isolation hoặc mất raw provenance. Không có đánh giá người để xác nhận mọi
factual verdict hay absence of repair-induced errors. 20→18 operational
omissions, không phải CFR. PENDING_ANALYST_REVIEW; CFR/UCR/CSA và accuracy NA.
Replay dùng **pretrained Structured** với R1, không phải D03 CLS/LR arm.

Pipeline 72,75 s (Qwen 60,73 s, verification 9,08 s, repair/reverify 2,92 s);
model load riêng 34,29 s. Peak worker tree + Ollama 6.423.355.392 B (5,98 GiB),
953 samples, 0 poll errors; không gồm API/UI siblings, OS hoặc VM. Không
suy diễn đạt RAM gate triển khai. Không kết nối Splunk hoặc homelab.

## I. W1–W8 readiness

| Mốc | Trạng thái có thể bảo vệ |
|---|---|
| W1 scope/protocol | Đủ cơ sở engineering; protocol chính thức không đổi. |
| W2 ingestion/annotation | 10 development bundles có provenance; dataset expansion PARTIAL. Không gold mới. |
| W3–W4 verifier | TF-IDF, learned CLS và baseline có artifact; matched known-case ablations có kết quả. Không phải RQ1. |
| W5 generation/repair | Actual offline S12, citations/repair routing đã kiểm; không có gold để tính RQ2. |
| W6 OOD/resources | Có local resource measurement; independent development validation/OOD NOT RUN. |
| W7 stats/frozen evaluation | Descriptive known-case only; không có inference CI từ 1 lineage, RQ1–RQ3 NOT RUN. |
| W8 reproducibility/demo | Replay và receipts tái lập offline; không operational/live acceptance. |

## J. Artifacts và tái lập

Private custody root: `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/`

| Child folder | Tệp bắt đầu / SHA-256 manifest |
|---|---|
| `delegated-review-r1-20261206-02/` | `owner-authorization.json`, `ai-review-ledger.json`, `source-first-annotations.json`, `development-admission.json` (empty delta), `socbed-index-qualification.json`, `v2-scope-adjudication.json`, `lineage-and-role-audit.json`; manifest `13439487d52d2e32c85fb828d639b5a3f374673e36bbb062db77d2bf0546b6cd` |
| `existing-data-reliability-20261206-01/` | D03 `expanded-train/`, `expanded-fit/`; historical baseline/backlog; artifacts unchanged |
| `v6-r1-exposed-150-20261206-01/` | `run-plan.json`, `pre-remediation-predictions.json` và seal, `predictions.json` và seal, `metrics.json`, `false-support-deltas.json`, `resources.json`; manifest `d0b09bbea92427f7721cc78594eb179fda4d5226cd1a2ae1bee7bbed2ee733fd` |
| `v6-r1-offline-s12-20261206-01/` | `summary.json`, `report.json`; manifest `c194f221091c89e84bd7bd88cf08247bc105f5b3d703464f10531fa2bdae3f76` |
| `v6-r1-verification-20261206-01/` | `review-annotation-qa-v2.json`, pre-change context copies, git status, test/context logs |

Amendment/candidate scope verification dùng SHA-256 đọc trực tiếp, không
mở protected. Worktree branch `agents/egis-soc-phase-4-v5-validation-and-ood`,
HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`; có dirty work từ trước,
không reset, stash, clean, commit hoặc ghi đè artifacts đã seal. Reproduction
dùng output child **mới** trong custody, nếu cần kiểm drift hoặc tái lập:

~~~powershell
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $egisPy -B scripts/phase5_delegated_review.py --output '<new private child>' --owner-directive '<exact provided owner snapshot>'
& $egisPy -B scripts/v6_r1_reliability.py compare --output '<new private child>'
& $egisPy -B scripts/v6_r1_reliability.py replay --source S12 --output '<new private child>'
& $egisPy -B -m unittest -v test_reliability_candidate_v6_r1 test_temporal_grounding_v3 test_development_candidate_v6 test_offline_v6 test_phase5_kypo_observations test_phase5_kypo_qualification test_dataset_sprint
& $egisPy -B -m unittest discover -s tests -p 'test*.py'
& $egisPy -B scripts/context_status.py --check
git diff --check
~~~

Review, compare, replay và focused 74 tests **PASS** (exit 0).
Full unittest **918 PASS** (148,346 s, exit 0). Context và Git whitespace checks **PASS** (exit 0).

## K. Final Model Acceptance handoff

| Hạng mục | Kết luận |
|---|---|
| Dataset Expansion & Model Reliability | **PARTIAL** — delegated batch đã đóng; không có canonical admission hoặc independent validation mới. |
| Model Reliability Remediation | **PARTIAL** — code, tests, ablations và replay offline đã chạy; coverage regression và chưa xác minh fresh. |
| Final Model Acceptance readiness | **NOT READY** — giữ V6 Structured provisional; R1 chỉ là development candidate. |
| Confirmatory Scientific Evaluation | **NOT RUN** — formal RQ1–RQ3 vẫn niêm phong; không có independent human gold/double annotation mới. |
| Homelab Integration readiness | **NOT READY** — có đường replay local, chưa có accepted model hoặc bằng chứng operational. |

**Hành động kế tiếp duy nhất:** Khi có source evidence mới đủ điều kiện, xác
minh một component thật sự disjoint với train/exposed ancestry bằng
metadata disposition, rồi freeze source-first AI development references và
selection policy **trước** scoring. Không duyệt lại per-item đã ủy quyền,
không dùng exposed-150 để promote, không phối hợp hiệu chỉnh với một cohort
được gọi là untouched. Formal human-gold workflow là cổng riêng.
