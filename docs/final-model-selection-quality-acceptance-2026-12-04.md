# EGIS-SOC — Final selection / acceptance readiness: A–J

**Trạng thái: NOT READY cho nghiệm thu; chưa có human-reviewed selection winner.**
Frozen V5 chỉ là operational baseline giữ nguyên. Không training, thêm candidates,
tải training data, replay exposed60/150, regenerate48 hoặc sửa runtime/API trong phiên.

## A. QA/reference status và semantic batch tối thiểu

Tái sử dụng12 preliminary checks, không chạy lại dataset QA hàng loạt.
Ca1–4/9–10 đã có mechanical checks; không yêu cầu owner làm lại. Không đổi các
machine checks thành human judgments. Chưa nhận actual semantic responses.

| Decision | Evidence gốc / phần còn thiếu | Phản hồi cần |
|---|---|---|
| Q-JSON, ca5–8 | Claim và premise serialize Windows strings bằng JSON. Ca5/7/8: event3, win-host-ctus-attack-range-102,2022-09-15T12:53:26.878577+00:00, User serialize `"NT AUTHORITY\\SYSTEM"`. Claim5 nêu cùng User,7 nêu `"ATTACKRANGE\\Administrator"`,8 nêu ParentImage nhưng record không có trường đó. Ca6:event7,win-dc-ctus-attack-range-403.attackrange.local,2022-09-15T15:08:20.525581+00:00; claim/evidence Image cùng serialize splunk-netmon.exe. | Xác nhận JSON decode một lần hay literal giữ nguyên backslashes. Đây là quyết định interpretation, không tự tạo4human labels. |
| Q-11 | Claim “Hoạt động được quan sát đã gây ra việc xâm nhập thành công vào host.” Event1,win-dc-ctus-attack-range-403.attackrange.local,2022-09-15T12:53:24.264322+00:00; Image splunk-powershell.exe/--ps2, User SYSTEM. ProcessGuid `{6820D070-2044-6323-0414-000000007402}`, ParentProcessGuid `{6820D070-D358-6322-A300-000000007402}`. | S/C/I+reason/span hoặc chưa quyết định. Dùng original worksheet, không dùng GUID chép sai trong chat trước. |
| Q-12 | Cùng outcome claim. Event3,win-host-ctus-attack-range-102,2022-09-15T12:52:44.194151+00:00; streamfwd.exe, TCP initiated10.0.1.15:53727→10.0.1.12:8000. | S/C/I+reason/span hoặc chưa quyết định. Không suy ra successful compromise từ network observation. |
| Review mode | Chưa có quyền tạo AI-assisted Operational48 references trong phiên này. | Blind human review, hoặc cho phép separate AI-assisted exploratory artifact. Không tự dùng lựa chọn mặc định như approval. |

[Worksheet12 gốc](../../../egis-w2-backup/pds01/development-experiments-v1/dataset-v2-short-human-QA-20261204-01/priority-12.md)
và preliminary artifact riêng được giữ nguyên. AI suggestions không trở thành human
review/gold, không chứng nhận toàn bộ weak labels. Nếu literal/JSON dẫn đến sửa
method/labels, chỉ làm trong version mới sau quyết định thực tế, không sửa lịch sử.

## B. Population: phương án public ngắn nhất, một quyết định owner

Đối chiếu [fresh-A proposal hiện có](proposals/phase4-fresh-a-validation-v1-2026-12-03.md):
không chọn đường xây thêm lab. Chỉ tìm public telemetry đã thu thập; không execute
framework hoặc attack scripts. Metadata dưới đây được xác minh online; payloads
downloaded/admitted/qualified hiện đều0.

| Role | Exact source đề nghị | Lineage / giới hạn |
|---|---|---|
| Development model selection | `fkie-cad/socbed-eval-acsac-2021` tại commit `c264060f0e65ea69c2d891525ae835a543f851ca`, chỉ `dataset.zip`; Git blob `270ea757ade54a9fe6f6cf730658c053a04f4460`, listed77,984,817bytes. Chỉ extract Windows `winlogbeat_??.jsonl` và metadata không executable. | 40 iterations thuộc các host/configuration lặp; không phải40independent components. Gộp conservative shared-template component; không tách repeats thành selection/calibration/acceptance. Root MIT chỉ là basis, không blanket third-party rights clearance. |
| Calibration | **Hoãn, không fit**: native argmax, confidence uncalibrated, mandatory review, automatic admission disabled. | Nếu thật sự cần threshold/confidence calibration sau này, cần role fit/check riêng theo whole audited lineage, không dùng repeats/selection hoặc acceptance. |
| Fresh operational acceptance | Windows-APT2025 **v4**, DOI `10.17632/b8fmtzvpy8.4`; chỉ `combined.csv` (publisher listed236MB), README/checksums/scenario-mapping metadata. Không tải thêm per-period CSV trùng nội dung hoặc scripts. | 36scenarios không mặc định36independent incidents/components. Audit collection/lab/template/run ancestry với toàn bộ training và SOCBED. Acceptance payload giữ sealed/custodian-only; không developer preview trước candidate+adapter freeze. |

Nguồn chính thức: [SOCBED pinned repository](https://github.com/fkie-cad/socbed-eval-acsac-2021/tree/c264060f0e65ea69c2d891525ae835a543f851ca),
[SOCBED root license](https://github.com/fkie-cad/socbed-eval-acsac-2021/blob/c264060f0e65ea69c2d891525ae835a543f851ca/LICENSE),
[Windows-APT v4 data/CC BY4.0](https://data.mendeley.com/datasets/b8fmtzvpy8/4),
[publisher lab description](https://cybersciencelab.com/datasets/windows-apt-2025/).
SOCBED JSONL và Windows CSV không đòi một SIEM/lab mới. Không chọn BOTS hiện tại
vì official distribution là pre-indexed Splunk, không phải đường offline JSONL
ngắn nhất khi server đangoff ([official BOTS v3](https://github.com/splunk/botsv3)).

**Một quyết định cụ thể `EVAL-PUBLIC-2SOURCE-20261204`:** cho phép bounded acquisition/
qualification hai sources đúng allowlist trên, tổng<=400,000,000bytes, private local
academic evaluation-only/no training/no cloud/no redistribution, retention hết
2027-01-31UTC, dùng existing protected custody và waiver không hỏi lại physical backup.
SOCBED chỉ selection; Windows-APT chỉ reserved operational acceptance, không phải
reservedAIT-B/RQ3 replacement. Nguồn nào chưa đủ rights/privacy/lineage/schema thì
HOLD, không tự chuyển role hoặc tuyên bố independent. SHA256 payload chưa có local:
pin Gitblob/publisher checksums trước dùng, không bịa trustedSHA.

Đây là grant cho **nguồn evaluation mới**, không yêu cầu lại A/C/T hoặc admission26.
Chưa có response nên chưa tải/admit telemetry. Reviewer/owner có thể giữ HOLD.

### Chuỗi thực thi sau approval (không phải thêm proposal)

1. Metadata/checksum/rights/custody; custodian records raw digest và ancestry.
2. Source-aware source/incident/tenant boundaries; audit whole connected components.
   Không coi repo khác, ngày khác, host khác hoặc40runs là độc lập mặc định.
3. Qualify lossless input adapter trên published schema/synthetic fixtures; không
   giả nguồn mới là synthetic/PDS để bypass source gates. Current loader chưa
   nhận hai nguồn này: schema-specific integration còn pending sau grant.
4. SOCBED: tạo arm-independent claims, atomization, fixed evidence và actual blind
   human S/C/I+spans/criticality; freeze inputs/references trước scoring. Không dùng
   Sigma/scenario labels làm claim gold. Không synthesis để ép C/I đủ quota.
5. Compare theo criteria khóa bên dưới, freeze winner+adapter/rules/tokenizer trước
   acceptance. Custodian giữ Windows payload/reference sealed đến đúng bước;
   không analyst/model-developer chọn cases dựa trên scores.
6. Acceptance một lần trên fresh human references. Fail→NOT READY; không tuning hoặc
   chọn model khác bằng cùng acceptance set. Lỗi adapter sau unseal là deviation,
   không âm thầm sửa pipeline rồi giữ population như chưa expose.

Feasibility target60–100 actual claims/role, không phải observed counts hoặc power
certification. Actual qualified counts selection0/calibration0/acceptance0. Mọi class
required phải có reference; thiếu class→NA/BLOCKED, không synthetic negatives bù vào
acceptance. Với0errors/n, Wilson95 upper bound vẫn khoảng3.84/(n+3.84):0/40≈8.76%,
0/80≈4.58%; không chứng minh preferredFSR<=2%. Đây là giới hạn diễn giải, không thêm
CI threshold/sample-size gate sau scoring. Correlated lineage còn giảm effectiveN.
Public/fresh-to-project không chứng minh chưa từng có trong model pretraining.

## C. Matched candidate evaluation — NOT RUN hợp lệ trong phiên này

10 candidates giữ nguyên: rule-only, original, V5, Pilot,C,D-budget540 và4model+TW.
Không chạy lại exposed weak diagnostic. Các metric human-reviewed mới đềuNA.
[Pre-scoring lock](../experiments/final-selection-readiness-20261204-01.json) ghi roles,
gates, ranking/cache/freeze policy trước bất kỳ scoring mới nào.

Cache chỉ reuse khi ordered evidence/source raw digests, incident/tenant, exact
hypothesis/span, serializer/tokenizer/checkpoint/config/context/argmax và strategy
hashes khớp. Không chỉ match pairID. Across selection/acceptance trùng input là
contamination, không thể dùng cache để gọi acceptance là fresh. Original48 manifest
ghi model_predictions0: không có completed verifier predictions trong sealed packet
để giả vờ đã reuse. Chỉ infer các missing components sau actual references; không
regenerate Qwen drafts/48cases hoặc overwrite outputs. Original/V5 share one semantic
call; TW branches reuse semantic; tối đa4semantic checkpoints/case nếu chưa có cache.

Report per-class P/R/F1,3x4matrix cóFAILED, original denominators, FSR/FCR, applicability,
temporal/multi-evidence/pointer-free/opaque binding, native+mandatory review routing,
actual timing và worker RAM. Cached runtime không được ghi0 latency hoặc so cold/warm
khác nhau như công bằng. Shared inference không bị đếm thành nhiều actual calls.
NLI/rules dùng cùng fixed evidence; opaque identifiers/provenance rule-only visibility
tách capability khỏi equal-information semantic results. TW-reference circularity
không thay independent human evidence. Không thêm rules/training trong phiên này.

## D. Selection criteria trước scoring — chưa có winner

Screen toàn bộ minimum gates trong operational protocol, complete references và
required classes; NA không PASS. Có critical false support hoặc cross-scope violation
thì ineligible. Giữa eligible candidates: FSR thấp hơn→FCR thấp hơn→Macro-F1 cao hơn→
Supported Recall cao hơn→comparable p95 latency thấp hơn→comparable worker RAM thấp hơn.
Không có comparable resource measurement thì không tự gán zero advantage; giữ tie
đến criteria tiếp theo. Exact tie ưu tiên giữ V5 nếu có; còn lại fixed candidate order.
Preferred targets report riêng, không sửa minimum. Đây là operational selection plan,
không đổi confirmatory RQ baselines/method. Freeze winner trước fresh acceptance;
không chuyển serving hoặc promote chỉ vì selection winner.

## E. Operational acceptance gates

| Gate | Minimum / preferred | Actual fresh-human | Status |
|---|---|---|---|
| Macro-F1 |>=.80 / .85|NA|BLOCKED refs0|
| Supported Precision |>=.95 / .98|NA|BLOCKED|
| Supported Recall |>=.80 / .90|NA|BLOCKED|
| Contradicted Recall |>=.80|NA|BLOCKED|
| Insufficient Recall |>=.80|NA|BLOCKED|
| FSR, denominator referenceC+I |<=.05 / .02|NA, no eligible denominator|BLOCKED|
| FCR, denominator referenceS+I |<=.10 / .05|NA|BLOCKED|
| Citation Validity |1.00|NA on fresh acceptance|BLOCKED|
| Cross-incident/tenant violations |0|NA on fresh acceptance|BLOCKED|
| Critical false support |0|NA|BLOCKED|

Operational48 mechanical ID check **59/59 citation links in allowed scope**, foreign0;
không phải citation support/CSA hoặc fresh acceptance PASS. No candidate declared
qualityFAIL without valid references; current NOT READY means thiếu evidence, không
phải kết luận mọi model đã fail population chưa tồn tại. No automatic admission.

## F. Operational48 và summarization — actual human0, metricsNA

[Original worksheet preview](http://127.0.0.1:49207/) vẫn10sources/48claims, claimsẩn,
source confirmations0. Quy trình tối thiểu:

1. Reviewer thực tế; từng source tự ghi facts với statement/evidence_ids/exact_quote/
   criticality, hoặc reason nếu thực sự không có. Không fact quota, không dùng250
   operational candidate facts làm độc lập gold. Hoàn thành source-first trước claims.
2.48claims: S/C/I+reason+span, citation support, atomicity, criticality. Không ép
   `requires_split` thành atomic hoặc loại compound cases để scoring được. Existing
   checker block nếu không đủ atomic population; cần versioned blind atomization,
   giữ input gốc và không regenerate packet/outputs.
3. Export qua HTML hiện có; gửi local JSON path. Helper mới import exact bytes,
   kiểm tra input/evidence/source membership, pending fields và provenance; partial
   import không score subset. JSON reviewer markers không authenticate human.
4. Fact coverage/repair review là bổ sung **sau khi source-first facts khóa**:
   mỗi eligible fact↔mỗi savedS2/S3 cần full/partial/ambiguous/not-covered +reason/span;
   mỗi changed/added atom cần S/C/I/citation correctness, S2predecessor equivalence.
   Chỉ full faithful coverage vàoCFR numerator; introduced dùng predecessor-existence
   theo guideline, không keyword matching. Giữ original occurrence denominators.

Operational48 là original draft48, không tự chứa matched S2/S3 fork outputs. Existing
D043 review có50claim/38coverage rows nhưng population/scope khác: không nhập facts
từ Operational48 vào đó nếu evidence/fork hashes không khớp. Không regenerate để
che missing fork. Khóa actual permitted evidence/facts/atomic reports/coverage và
predecessors trước tính metrics. Actual CFR/UCR/CSA/omission/introduced/repair đềuNA.
Targets CFR>=.85,UCR<=.05,CSA>=.95,omission<=.15; thiếu refs không tính0 hoặc1.

```powershell
$egisPython='D:/ml-for-cs/project/.venv/Scripts/python.exe'
$env:PYTHONPATH='src;scripts;.'
& $egisPython scripts/final_quality_review.py
# Sau actual owner-supplied export, đổi placeholder thành path/output thực tế mới:
& $egisPython scripts/final_quality_review.py --review '<actual-local-export.json>' --origin owner_supplied_export --output '<new-private-child>'
& $egisPython scripts/operational_component_validation.py check-review --packet 'D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/operational-blind-development-20261203-01' --review '<actual-local-export.json>'
```

AI-assisted mode chỉ tạo separate exploratory refs khi owner chọn thật; chưa được
chọn trong phiên này, không tạo48AI labels hoặc report human completion. AI không
được đặt reviewer/time/status human; source-first blinding breach nếu có phải ghi rõ.

## G. Deployment readiness — source-checked, chưa nghiệm thu live

Giữ [deployment commands hiện có](operational-deployment-v1-2026-12-03.md), không chạy
old guide `Ollama serve` hoặc Splunk preflight khi chưa được phép. API module dùng
`--config configs/operational-runtime-v3.json --verifier v5-seh --port 8771`, bind
127.0.0.1. Streamlit module/dashboard hiện có dùng loopbackAPI8771, bind127.0.0.1:8503.
Generation backend cố định `http://127.0.0.1:11434`, không proxy; đây là code-level
restriction, **không chứng minh Ollama service OS listening chỉ loopback**. Không
restart hoặc thay environment/firewall trong phiên này.

Runtime config buộc mandatory analyst review và automatic_admission=false. Review
mutations disable nếu chưa có actual ReviewIdentity/authentication; report read
kiểm tra archive SHA. API health không chứng minh model đã chạy. Dependencies/model
lock hiện có giữ nguyên, không install hoặc load lại models để tạo thêm benchmark.
Splunk transport chỉ HTTPS, read-only bounded export allowlist, default TLS validation;
existing preflight không gửi token hoặc chứng minh authenticated search. Không tự
coi EGIS_SPLUNK_CA_FILE là cấu hình custom opener cho mọi transport: trusted CA/
actual TLS integration còn phải xác minh khi server bật. Adapter chỉ4624/4625/1,
không có live canonical ingestion route. Live auth/CA/index/source admission vẫnpending.

Không runtime/model integration changes nên không full-regression/release rerun
vô ích; nếu sau acceptance có integration changes, full suite là release gate.
Actual deployment latency/p95/combinedAPI+UI+modelRAM vẫn NOT MEASURED ở phiên này.

## H. Scientific completion

| Lớp | Trạng thái |
|---|---|
| Engineering feasibility | Baseline/canonical PDS/tooling hiện có; live ingestion và controlled liveE2E chưa complete |
| Exploratory model development | C/D/checkpoints đã hoàn tất phiên trước; hiện dừng, không new runs |
| Operational acceptance | NOT READY, freshhuman refs/populations0 |
| RQ1 | Cần independent primary draft-derived pairs, same-checkpoint V3/V2, approved locks/cluster uncertainty; không thay primary bằng SFT winner |
| RQ2 | Cần independent source-first fact inventory, actual support/citation/coverage/predecessor refs, locked forks và noninferiority/count diagnostics |
| RQ3 | Independent A/B qualification, source/method/custodian release, sealed human gold/frozen evaluation; không đọc reservedAIT-B ở đây |
| AuxiliaryE4 | Actual approved study hoặc labeled effort proxies; không claim analyst-time saving từ proxy |

Public evaluation-only grant đề nghị không tự hoàn thành independent scientific
gold/double annotation/power/MonteCarlo/W7 gates hoặc đổi approved methodology.

## I. Owner actions tối thiểu

- SemanticQ-JSON,11,12 và choice actual human vs AI-assisted exploratory; không review
  lại mechanical checks và không mặc định source approval là label review.
- Operational48 actual source-first+claim export; coverage/repair chỉ đúng savedfork
  scope sau facts, không hàng nghìn annotation requests.
- Một decision cho hai public evaluation sources ở mụcB, không xin lại admission26.

## J. Next executable steps và kiểm chứng

Sau actual responses: ghi đúng reviewer/provenance/UTC/rationale; import/check exact
review export, không invent judgments. Sau new-source grant: acquisition/qualification
đúngrole, source-specific lossless adapter, actual blind selection refs, selection,
freeze, fresh acceptance. Nếu không đủ lineage/fields/references thì NOT READY;
tiếp tục evidence preparation được phép nhưng không quay lại training để né gate.

Đã chạy7focused review-transport tests PASS và blank status tool exit0 (10pending
sources/48pending claims, no metrics/scoring). Chưa chạy model selection/acceptance,
training, weak replay, AI annotation hoặc live/network probes. Runtime/frozen files
và original review packet không đổi. Đây là evaluation readiness, không project completion.
