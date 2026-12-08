# EGIS-SOC — Final Reliability, independent validation, model acceptance v1

Ngày 2026-12-06 · worktree `agents/egis-soc-phase-4-v5-validation-and-ood` ·
HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`. Phạm vi **OFFLINE, REVIEW ONLY**.
Không mở protected test/OOD; không đổi frozen V5/V6/R1, formal metric definitions,
thresholds, dataset roles, preview API/UI hoặc default runtime. Không tải thêm
raw datasets, retrain D03, kết nối SIEM, commit hoặc triển khai.

## A. Executive summary

R1 historical coverage không phải tỷ lệ semantic inference thành công.
Audit đã tái dựng khớp toàn bộ 150 verdict/reason/flag trước khi đọc weak
references. Đã tạo V6-R2 opt-in và adapter chạy thật D03 CLS/LR; parity PASS 150/150.
Ba admitted incidents đã chạy end-to-end với D03 + R2. Đây là evidence về
engineering, không phải independent validation. Candidate freeze chỉ phục vụ
offline review và pilot preparation có điều kiện.

## B. Metric semantics correction

Cột D03+V6 và R1 dưới đây lấy từ archive đã kiểm manifest/prediction seal và
tái dựng; R2 từ actual forward trên cùng population. Các giá trị correct I
là so với **weak references**, không phải gold.

| Metric | D03 + V6 | D03 + R1 | D03 + R2 |
|---|---:|---:|---:|
| Macro-F1 | 0,8065 | 0,9345 | 0,9472 |
| Supported Precision | 78,2% | 100,0% | 100,0% |
| Supported Recall | 86,0% | 88,0% | 88,0% |
| False Support Rate | 12/100 | 0/100 | 0/100 |
| Original coverage / same legacy formula for R2 | 130/150 (86,7%) | 90/150 (60,0%) | 92/150 (61,3%) |
| Semantic backend abstention | 0/150 | 0/150 | 0/150 |
| Final decision availability | 150/150 | 150/150 | 150/150 |
| Decisive S/C | 104/150 | 90/150 | 92/150 |
| Final I verdict | 46/150 | 60/150 | 58/150 |
| Resolved I (no verifier abstention) | 26/150 | 43/150 | 43/150 |
| Correct I (ref I) | 39/50 | 50/50 | 50/50 |
| S/C → I (ref S/C) | 7/100 | 10/100 | 8/100 |
| Final verifier abstention | 20/150 | 17/150 | 15/150 |
| Technical failure | 0/150 | 0/150 | 0/150 |
| Scope rejection | 0/150 | 0/150 | 0/150 |
| Analyst-review required | 150/150 | 150/150 | 150/150 |
| Automatic admission | 0/150 | 0/150 | 0/150 |
| Typed S/C proof or refutation | 36/150 | 86/150 | 88/150 |

- Legacy `Decision.semantic_abstained` là cờ fusion; backend
  `SemanticVerdict.abstained` là cờ inference riêng. R1 gán cờ legacy
  khi typed proof trả I. Cả 50 correct I bị tính vào historical abstention,
  nhưng 43/150 là I có giới hạn rõ ràng: 20 missing/scoped-out endpoint,
  18 field không có schema attestation cho event type đó, 5 field không ghi nhận.
  Bảy opaque ID còn lại là unresolved. Với D03+V6, 20/39 correct I mang
  cờ legacy; 19 là semantic I không mang cờ.
- R1 final verifier abstention 17/150 gồm sáu xung đột proof/semantic, bốn
  invalid typed field compares và bảy opaque-ID cases. Hai arm đều có 0/150
  actual semantic abstentions, 150/150 nhãn final và 150/150 review-required.
  Decisive S/C giảm 104→90 (−9,3 điểm %), không phải coverage cũ 130→90
  (−26,7 điểm %). Deterministic S/C tăng 36→86. Không sửa denominator,
  không biến “trả được nhãn I” thành “có verdict S/C”.
- Trace tách backend abstention, I có rationale, unresolved/ambiguous, scope
  rejection, failure, type/IDs của proof, review-required, auto admission.
  Review-required trong archive là cờ routing, không phải số analyst đã review.
  Failure giữ nguyên trong population ở cột FAILED; tỷ lệ không có denominator
  là NA. No automatic admission. Nhiều record cùng một lineage không biến
  thành mẫu độc lập; không báo CI suy luận.

## C. Remaining remediation và provenance

[R2 và decision trace](../src/egis_soc/pds01/reliability_decision_v2.py)
giữ typed predicates R1, timestamp/clock precision, tenant scope và opaque
binding. Khi hai deterministic proofs xung đột: I + review, không chọn S.
Hard refutation còn hợp lệ không bị đổi sang semantic S hoặc R1 support,
và proof IDs lấy từ exact proof chứ không dùng toàn bộ citations làm proof.
Ordering theo projected timestamp của V6 không được kế thừa nếu strict clock
guard R1 không chứng minh được. Semantic C chỉ tạo conflict với typed S nếu
semantic call hợp lệ, không abstain/truncated. Không blanket-abstain mọi semantic S.

Receipt của 10 lượt S/C→I: sáu S có strict two-endpoint support nhưng semantic
C; giữ review conflict. Bốn C đều có literal GUID toàn số 0 ở assertion và
observed ProcessGuid nonzero. Null GUID không phải identity proof; weak C khả
dĩ khi đọc như so sánh literal. Hai claim có explicit baseline same-record
refutation; R2 không bỏ proof đó. Hai claim còn lại vẫn unresolved thay vì
mở rộng parser hoặc giả định null là identity. Không relabel/sensitivity
“cải thiện” weak references; reviewer Codex, AI_AGENT, OWNER_DELEGATED, NOT_GOLD.

Ở S12, một semantic S về process và command line có role ambiguity: exact
argument khớp **ParentCommandLine**, không khớp **CommandLine** của child.
Diễn giải gán argument cho child không được hỗ trợ. Giữ riêng trong
`hypotheses_not_confirmed` / `SEMANTIC_HYPOTHESIS_NOT_CONFIRMED`, giữ raw
provenance và analyst review. Không coi proof hay một hypothesis là accepted fact.
Không mở rộng grammar bằng cách hardcode exposed cases; cần private human
review nếu muốn xác nhận workflow/quality ngoài engineering.

## D. Fresh validation và dataset

[Eligibility, lineage/leakage audit và collection package](final-reliability-source-eligibility-v1-2026-12-06.md).
10 bundles, 162.320 evidence, một dependent component, 0 eligible independent
components; D03 train-only 1.134 (417/361/356). Observation QA 17 NOT_GOLD
không chuyển role. KYPO/SOCBED không đủ quyền/role/metadata cho unused-observation
assessment. Một bounded alternative: disposable benchtop guest; package Windows
parser PASS, collection NOT RUN vì chưa xác nhận guest/authorization và instrumentation.
Tier 1 observation-level, Tier 2 new incident-level, Tier 3 confirmatory tách riêng;
không có fresh validation manifest khi không có nguồn hợp lệ. Không D04, không
thay đổi scope protected. Mọi quyết định eligibility mới phải diễn ra trước khi score.

## E. Actual model backend integration

[Adapter](../src/egis_soc/pds01/d03_review_runtime.py) dùng đúng tokenizer theo
model lock, ordered compact premise + original claim, final-layer float32 CLS
tại vị trí 0 và pinned scikit LR, class order C/I/S. No truncation at 2.048
tokens; over-budget → backend abstention không gọi classifier. Artifact bytes
và fit manifest được xác minh trước deserialization. Same-request/evidence
binding được tính lại. Backend exception không đổi thành I. Per-call CPU wall
timeout chưa có in-process; prospective worker watchdog là integration gate.
[Opt-in modes & selection plan](../configs/final-reliability-development-v1.json)
và [source lock](../experiments/final-reliability-development-lock-v1.json).
Actual vs cached D03: 150/150 availability, label, fusion status and proof-ID matches; max absolute score difference 0 (prelocked tolerance 1e-5), max absolute float32 embedding difference 0. Không dùng cached embeddings cho new runtime requests. Token-cap, missing evidence và backend exception có regressions; không suy ra actual CPU deadline từ token cap.

## F. Actual matched model performance

Same 150 exposed weak pairs, 50/50/50, 10 groups, một dependent lineage.
Rule only/lexical/encoder arms cùng evidence membership. Khi đổi R1/R2 giữ
cùng backend/view; khi so pretrained vs learned head dùng cả compact control.
Không so performance chênh giữa structured và compact như riêng training effect.
Predictions seal trước weak-label scoring; full per-class P/R/F1, confusion matrix,
per-source/per-component, FSR numerator/denominator, coverage and sampled latency
ở các JSON dưới J. Không loại failures khỏi denominator. Latency là run sample,
shared forward đo thực tế rồi dùng cùng phép đo cho từng fusion arm, không phải
các lần infer độc lập; không chuyển kết quả này sang formal RQ.

| Arm | Macro-F1 | Accuracy | S P / R | FSR | C→S / I→S | S→I / C→I | p50 / p95 (ms) |
|---|---:|---:|---|---:|---|---|---|
| rules-v6 | 0,5562 | 57,3% | 100,0% / 36,0% | 0/100 | 0 / 0 | 32 / 32 | 0,39 / 0,66 |
| d03-tfidf-lr | 0,2645 | 32,7% | 31,4% / 54,0% | 59/100 | 27 / 32 | 2 / 1 | 2,63 / 42,17 |
| pretrained-compact-nli | 0,4828 | 50,7% | 53,9% / 82,0% | 35/100 | 17 / 18 | 9 / 19 | 1.795,50 / 3.937,51 |
| pretrained-compact-v6 | 0,6587 | 67,3% | 58,8% / 100,0% | 35/100 | 17 / 18 | 0 / 6 | 1.796,23 / 3.938,69 |
| structured-v6 | 0,6620 | 66,7% | 57,7% / 90,0% | 33/100 | 14 / 19 | 5 / 8 | 1.878,10 / 4.328,87 |
| structured-r1 | 0,9733 | 97,3% | 100,0% / 100,0% | 0/100 | 0 / 0 | 0 / 4 | 1.878,01 / 4.328,82 |
| structured-r2 | 0,9867 | 98,7% | 100,0% / 100,0% | 0/100 | 0 / 0 | 0 / 2 | 1.877,90 / 4.328,93 |
| d03-v6 | 0,8065 | 80,7% | 78,2% / 86,0% | 12/100 | 5 / 7 | 1 / 6 | 1.773,82 / 4.285,23 |
| d03-r1 | 0,9345 | 93,3% | 100,0% / 88,0% | 0/100 | 0 / 0 | 6 / 4 | 1.773,73 / 4.276,33 |
| d03-r2 | 0,9472 | 94,7% | 100,0% / 88,0% | 0/100 | 0 / 0 | 6 / 2 | 1.773,64 / 4.276,18 |
| sft-540 | 0,7133 | 71,3% | 73,5% / 72,0% | 13/100 | 11 / 2 | 9 / 5 | 2.832,84 / 5.947,43 |

Matrices (rows S/C/I; cols S/C/I/FAILED): D03+V6 `[[43,6,1,0],[5,39,6,0],[7,4,39,0]]`; D03+R1 `[[44,0,6,0],[0,46,4,0],[0,0,50,0]]`; D03+R2 `[[44,0,6,0],[0,48,2,0],[0,0,50,0]]`; Structured+R2 `[[50,0,0,0],[0,48,2,0],[0,0,50,0]]`. Hai case C được phục hồi bởi D03+R2 là thay đổi verdict thật, không phải do đổi cách tính coverage. SFT540 chạy thật với compact inputs và weights đã pin, nhưng dùng 4 threads thay vì 8 của backend chung; latency không phải so sánh tốc độ có kiểm soát. Peak worker + local Ollama của matched comparison (~6,72 GiB) bao gồm hoạt động đồng thời, không gán cho từng arm.

## G. Multiple-incident replay và tài nguyên

Actual D03+R2, một verifier load, Qwen local giữ cấu hình pin. Đọc canonical
already-admitted PDS bundles và kiểm source bytes/provenance; không phải
admission mới hay raw-ingestion benchmark. Retrieval, generation, atoms,
verification, omission, bounded repair/recheck và citations chạy thật.

| PDS | Events → retrieved | Qwen / encoder / LR | Draft S/C/I | Typed draft / semantic S hypothesis | Repairs kept/rechecked | Retrieval / generation / verification / repair (s) | Pipeline (s) | Combined peak GiB |
|---|---|---|---|---|---|---|---:|---:|
| S12 | 184 → 3 | 1 / 8 / 8 | 3/0/3 | 2 / 1 | 2/2 | 0,075 / 74,12 / 12,25 / 3,98 | 90,44 | 6,06 |
| S03 | 6.949 → 3 | 1 / 8 / 8 | 3/1/2 | 3 / 0 | 2/2 | 1,549 / 80,17 / 10,86 / 3,04 | 95,62 | 6,19 |
| S06 | 74.669 → 3 | 1 / 5 / 5 | 0/1/2 | 1 / 0 | 2/2 | 15,027 / 52,02 / 5,22 / 3,54 | 75,82 | 6,70 |

3 Qwen calls, 21 encoder + 21 LR, sáu repair reverifications, 0 technical
failures, scope/citation/original provenance PASS, pending analyst review.
Cold verifier load **49,41 s**, 1,15 GiB sampled combined lúc load; pipeline
sau load là verifier-warm, Qwen `keep_alive=0` nên không claim warmed generator.
Side sample sau khi process đã chạy (1.405 poll, 2 poll errors): worker tree
peak **1,88 GiB**, Ollama tree **5,04 GiB**, simultaneous combined **6,70 GiB**.
Không cộng independent maxima thành combined. Giới hạn: local physical CPU host,
so sánh khác cũng đang chạy, loại OS/VM/API/UI và các process không liên quan;
không có clean-host deployment SLA hay p95 ổn định từ 3 runs. CFR/UCR/CSA và
human-reference accuracy NA; source inventory không phải gold.

## H. Model selection decision

**Các kiểm tra engineering đều đạt cho candidate offline, chỉ dùng để review.** Freeze D03+R2 ở vai trò phương án đã kiểm trên ba incident; giữ Structured+R2 làm đối chiếu vì S recall/F1 cao hơn trên exposed-150 (100%/0,9867 so với 88%/0,9472, cả hai FSR 0/100). Không chọn model cuối từ so sánh này. **Structured + R2 đối chiếu S12:** 1 Qwen, 8 NLI calls, 2 repairs rechecked, 1 semantic S hypothesis; 70,23 s pipeline, 34,52 s load, 6,01 GiB peak. Không có LR call ở pretrained Structured. Hypothesis và citations trùng trường hợp parent/child đã review, vẫn không xác nhận. Cùng incident nhưng giờ chạy khác; chỉ là đối chiếu kỹ thuật.

**ENGINEERING_PILOT_PREPARATION_READY — PROVISIONAL_MODEL — HUMAN_REVIEW_REQUIRED** for off-box planning; pilot execution remains conditional on target isolation, watchdog, TLS/read-only scoping and owner authorization.
Không đổi default Structured. R2 freeze là kỹ thuật và có thể tái lập, không
phải chọn model vì tỉ lệ FSR thấp trên exposed data. Không promotion hoặc live
connection. Tách riêng được engineering acceptance trong PDS rehearsal,
development acceptance cần disjoint Tiers 1/2, và scientific acceptance cần
human gold và protocol lock.

## I. W1–W8 completion matrix / updated research report

[Xem W1–W8, 55 task và M1–M4](final-reliability-w1-w8-v1-2026-12-06.md).
Đây là supplement cập nhật [research report](final-research-report-2026-12-05.md).
RQ1 V3/V2 cùng inputs + NLI, RQ2 S3/S2 archived forks và CFR/UCR/CSA, RQ3
genuinely independent B; cả ba NOT RUN. Không thay approved clustered inference
hoặc gọi một exposed lineage là independent.

## J. Artifact paths và reproduction

Custody root `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/`.
Mỗi execution là output child mới theo ACL, không ghi đè prior runs:

| Child folder | Starting artifact | Manifest SHA-256 |
|---|---|---|
| `final-reliability-audit-20261206-01/` | coverage.json / reconstructed-traces.json | `548f50df247fa62e4654c8cbbc9d3b2627cf7ab3eda7e40c8461352680943e76` |
| `final-reliability-case-review-20261206-01/` | case-review.json (AI_AGENT, OWNER_DELEGATED, NOT_GOLD) | `522536f2753f75824fb539d90cfa8e04f86cc79d0cd347ab1829b1453d7539bc` |
| `final-reliability-compare-20261206-01/` | matched-predictions.json / matched-metrics.json / runtime-parity.json | `772db9e553f4c4d3158d3afe2e20fc2ff80cdda6c67bc4699a18bb985aaab715` |
| `final-reliability-sft540-20261206-01/` | predictions.json / metrics.json / summary.json | `42bbedbc9ddd84d1e81a36bf4a0703e39137889ac59725960341c6ffc9a5900c` |
| `final-reliability-replay-d03-r2-20261206-01/` | summary.json / S12, S03, S06 reports | `ab5fc9172cf7d71eb556d48991cb0fae695b806de519b203a093e7f7270f6740` |
| `final-reliability-replay-structured-r2-s12-20261206-01/` | summary.json / S12-report.json | `ccd9fefff381486ca029bd0ac434af041eb52e4ad1e9fa88a5db62b41304ae51` |
| `final-reliability-replay-memory-breakdown-20261206-01/` | resources.json (late attach; worker/Ollama separately) | `1a691f32bac09bf090336d5827cd053c80ce70f39056630ae758a8bbd1c7f09b` |
| `final-reliability-replay-review-20261206-01/` | hypothesis-review.json (scoped NOT_GOLD QA) | `2b0459a7ec5c039cec4f797d21e75fb0120d5f81693855316cd5f80a2f217712` |
| `final-reliability-verification-20261206-01/` | unittest logs/exits, context and Git verification | `d796703a8407741bd8c8a2d83773f505ba1f26088095818ccf0f151ac7f78f77` |

Reproduce ở worktree trên, thay bằng **new** private output directories:

~~~powershell
$egisPy = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$env:PYTHONPATH = '.;src;scripts;tests'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $egisPy -B scripts/final_reliability.py audit --output '<new-private-audit>'
& $egisPy -B scripts/final_reliability_case_review.py --output '<new-private-case-review>'
& $egisPy -B scripts/final_reliability.py compare --output '<new-private-comparison>'
& $egisPy -B scripts/final_reliability_sft.py --output '<new-private-sft-comparison>'
& $egisPy -B scripts/final_reliability.py replay --mode d03-r2 --output '<new-private-replay>'
& $egisPy -B -m unittest -v test_final_reliability test_reliability_candidate_v6_r1 test_development_candidate_v6 test_offline_v6 test_temporal_grounding_v3
& $egisPy -B -m unittest discover -s tests -p 'test*.py'
& $egisPy -B scripts/context_status.py --check
git diff --check
~~~

Validation: **77 focused PASS**, **930 full PASS** (182,568 s; exit 0), context/Git checks PASS. VS Code diagnostics: no errors in the six new Python files. Collection requires an authorized disposable guest;
its syntax PASS does not mean collection executed. Initial failed synthetic
fixture / shell launch were corrected before final verification; no published
candidate source changed after lock.

## K. Remaining owner actions

- Chỉ định một offline/disposable guest được phép dùng với instrumentation và
  exact scope/custody; hoặc cung cấp external rights/role/lineage evidence thực
  sự mới. Không cần duyệt lại 13 delegated items.
- Cho phép và bố trí custodian/human double annotation cùng các gate theo protocol
  khi quyết định chạy confirmatory study. Không thay thế bằng NOT_GOLD review.
- Khi tiến hành sprint live riêng: cấp quyền scoped read-only/TLS/secret provisioning,
  cô lập/harden listener, xác nhận target resource limits và analyst acceptance.
  [Exact integration handoff](final-reliability-homelab-handoff-v1-2026-12-06.md).

## L. Final readiness decisions

| Hạng mục | Quyết định |
|---|---|
| Dataset Expansion & Model Reliability | **PARTIAL** — không thêm nguồn/independent cohort trong sprint |
| Model Reliability Remediation | **COMPLETE** — scoped engineering và review-only; không calibrated |
| Runtime Backend Parity | **PASS** — actual run trên exposed inputs, không generalization |
| Independent Development Validation | **NOT RUN** |
| Final Model Acceptance | **PROVISIONAL** — không empirical final acceptance, default không đổi |
| Confirmatory Scientific Evaluation | **NOT RUN** |
| Homelab Pilot Preparation | **CONDITIONALLY READY** — chỉ staging/engineering, không phải live approval |
| Live Operational Acceptance | **NOT RUN** |
