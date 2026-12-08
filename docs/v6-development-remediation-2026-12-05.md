# V6-dev remediation — kết quả implementation và bounded replay, 2026-12-05

**Engineering/replay đã thực hiện; NOT READY cho final selection/acceptance.**
Tất cả điểm dưới đây là **known-case exploratory với AI-assisted references**, không
phải human gold, fresh validation hay formal RQ1–RQ3. Không chọn/promote model từ
điểm 1.0000. Hai compound parents vẫn nằm trong denominator 48; 46 extracted atoms
ở population riêng, không kế thừa parent labels hoặc được chấm F1.

[Machine-readable results](../experiments/v6-dev-results-20261205-01.json) ·
[Validation manifest](../experiments/v6-dev-validation-20261205-01.json) ·
[Owner authority](context/DECISION_LOG.md).

## A. Implementation thực tế

- [Natural Claim Adapter v2](../src/egis_soc/pds01/natural_claim_adapter_v2.py):
  claim-only whole-clause grammar, decode-once finite JSON contract, literal raw
  paths/backticks, explicit event/entity/action/attributes/time/source references,
  shared-subject compound atoms, exact parent spans; negation/modality/attribution
  giữ nguyên và trả explicit unsupported state thay vì bỏ qualifier.
- [SOC rules](../src/egis_soc/pds01/semantic_rules_v6.py): provider/event roles,
  process vs module hash/signature, network observation vs local initiation,
  authentication, registry observation vs service effect, exact same-event field
  refutation, entity/time binding và cited-set quantification. Missing field hoặc
  không bind được scope là Insufficient, không phải Contradicted. Mixed parent
  states không tự động trở thành Contradicted.
- [V6-dev candidate/fusion](../src/egis_soc/pds01/development_candidate_v6.py): hai
  evidence views cố định, toàn bộ source fields giữ lại; source proof/refutation,
  rule–NLI conflict review, partial/qualified claim guard; không fit threshold.
  Every output có cited IDs, rule traces, semantic scores và decision reason.
- [Omission prioritizer v2](../src/egis_soc/pds01/omission_repair_v2.py): source-only
  event-role relevance, interpretability, novelty, incident context, observability;
  không cố định Image luôn cao nhất. Budget vẫn tối đa 2; tất cả additions re-verify.
- [Create-only inference runner](../scripts/v6_development_remediation.py),
  [SOCBED extension](../scripts/v6_socbed_qualification.py),
  [32 synthetic regression tests](../tests/test_development_candidate_v6.py).
  Frozen adapters/runtime/API/protocol/splits/labels/thresholds không sửa.

## B. Before/after: matched 48 parent claims

AI prevalence giữ nguyên: 38S / 2C / 8I. Một existing Original ModernBERT checkpoint,
cùng ordered permitted evidence cho mọi matched arm. 96 fresh semantic calls;
không chạy lại Pilot/C/D, không đào tạo hoặc regenerate drafts. Fresh frozen-V5
predictions khớp archive 48/48. Không loại difficult cases khỏi denominator.

|Arm (same 48 parent claims)|Macro-F1|Supported P / R|C recall|I recall|FSR|FCR|
|---|---:|---|---|---|---|---|
|frozen-v5|0.428692|35/41; 35/38|0/2|3/8|6/10|0/46|
|adapter-compact|0.428692|35/41; 35/38|0/2|3/8|6/10|0/46|
|rules-compact|0.975948|37/37; 37/38|2/2|8/8|0/10|0/46|
|full-compact|0.975948|37/37; 37/38|2/2|8/8|0/10|0/46|
|nli-structured|0.477661|34/37; 34/38|0/2|5/8|3/10|0/46|
|full-structured|1.000000|38/38; 38/38|2/2|8/8|0/10|0/46|

**Ablation:** adapter-only giữ legacy finite-rule surface nên applicability vẫn
0/48 và không cải thiện riêng trên natural prose. Thêm semantic rule families đạt
44/48. `rules` và `full` giống predictions trên cả hai views: **không có bằng chứng
incremental gain riêng của revised fusion trên batch này**. Structured NLI-only
giảm false support 6/10 → 3/10 nhưng C recall vẫn 0/2; rules tạo gain chính.
Không suy rộng từ nC=2 hoặc correlated PDS lineage. Pairwise descriptive intervals
trong JSON không phải incident-independent/generalization confidence intervals.

|Arm|Class|Precision|Recall|F1|
|---|---|---|---|---:|
|frozen-v5|supported|35/41|35/38|0.886076|
|frozen-v5|contradicted|0/0|0/2|0.000000|
|frozen-v5|insufficient|3/7|3/8|0.400000|
|full-compact|supported|37/37|37/38|0.986667|
|full-compact|contradicted|2/2|2/2|1.000000|
|full-compact|insufficient|8/9|8/8|0.941176|
|full-structured|supported|38/38|38/38|1.000000|
|full-structured|contradicted|2/2|2/2|1.000000|
|full-structured|insufficient|8/8|8/8|1.000000|

Matrices: rows S/C/I; columns S/C/I/FAILED, fixed n=48:

- frozen-v5: `[[35, 0, 3, 0], [1, 0, 1, 0], [5, 0, 3, 0]]`
- full-compact: `[[37, 0, 1, 0], [0, 2, 0, 0], [0, 0, 8, 0]]`
- full-structured: `[[38, 0, 0, 0], [0, 2, 0, 0], [0, 0, 8, 0]]`

## C. Adapter, applicability, extraction quality và costs

- Full parse: 0/48 → 44/48 (91.67%); any atom extraction 44/48; 46 atoms.
- Unsupported pattern: 48/48 → 4/48. Structural parent-span errors: 0.
  Semantic extraction error rate **NA**, thiếu genuine reviewed extraction refs.
- Rule applicability: 0/48 → 44/48. Parse/guard applicability không đồng nghĩa
  source support: ambiguous role/effect cases vẫn Insufficient.
- Priority12 engineering-only replay: full parse **4/12 → 4/12**, không phải tăng
  lên 12/12. Cả 4 finite quoted values theo decode-once; source-positive defects
  được xác minh trước ở cases5/6 đã sửa. Case7 vẫn sai source value, case8 vẫn thiếu
  field; không đổi reference labels, không thêm inference hoặc human annotations.
- 0/96 truncations; inference failures 0. Native NLI abstention compact/structured
  0/48; fusion abstention ghi riêng trong JSON; mandatory review 48/48 cho mọi arm.
  Review100% không phải model abstention100% hoặc measured human effort.
- Compact NLI: 35.586s / 23,502
  input tokens; structured: 39.645s /
  25,548 input tokens. Shared semantic calls không cộng lại cho từng fusion ablation.
  Fusion overhead sums compact/structured 0.0271s /
  0.0243s. Worker audit wall 391.442s
  gồm source revalidation và SOCBED scan; không phải deployed p95 hay isolated RAM gate.

## D. RQ2: same S2 fork, same budget, same historical verifier

|AI source-projection proxy; same 10 S2 forks|S2|Historical S3|New ranked S3|
|---|---|---|---|
|CFR|22/30|22/30|30/30|
|Omission|8/30|8/30|0/30|
|UCR|0/30|0/50|0/50|
|CSA|30/30|50/50|50/50|
|Factual claims|30|50|50|

20/20 repairs được re-verify/accepted; khôi phục 8/8 previously uncovered Image facts;
AI-introduced unsupported 0. Không đọc AI/gold fact criticality khi xếp hạng. Inventory,
historical S2 claims/fork, 3 retrieved events/case và verifier giữ nguyên. Do đó thay
đổi được cô lập ở repair selection; **lỗi 22/30 → 22/30 đã được sửa trên exact replay**.
Không sửa historical S2/S3 archives hoặc original review packet.

60 fresh NLI backend calls / 12,037 input tokens; generation/output tokens 0.
Re-verification latency sum 6.139s, ranking
0.001673s. Không so sánh latency như cùng host-load với
archive cũ. Historical checkpoint thực tế là `cross-encoder/nli-distilroberta-base`
revision `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd`; nickname `DEBERTA` trong sealed plan
là metadata typo, không phải model được load. Formal CFR/UCR/CSA vẫn **NA** vì facts/
criticality/support/coverage là AI source-projection proxies, không independent gold.
Fresh end-to-end generalization: **NOT RUN**, chưa có qualified unused incidents.

## E. Residual errors và giới hạn

- Compact còn 1 S→I: joint assertion về process execution + registry event trên
  cùng host chưa thuộc grammar, semantic fallback không support. Structured fallback
  đúng AI label ở case này nhưng không tạo source-proof certificate.
- Tổng 4 unparsed parents: joint-event assertion, hai command lines có natural
  quote/JSON ambiguity và một parent-command-line form; không silently strip text.
  Hai compound parents đã tách thành 4 atoms nhưng chưa có atomic gold để score.
- Source-guard fixes giải quyết known typed-role errors; NLI-only vẫn bỏ lỡ 2/2 C.
  Chưa chứng minh natural unseen coverage, calibration, source completeness hoặc
  annotation correctness. Ambiguous timestamps/outcome/attribution cần human review.
- Không post-score edit/rerun candidate để cứu kết quả; không thay reference/gates.

## F. SOCBED qualification và annotation

Đã mở rộng overlap audit từ reservoir sang **321,950 nonflagged normalized SOCBED
occurrences vs toàn bộ 162,320 accepted PDS records**. Observed overlap theo raw
digest, all-normalized-fields fingerprint và legacy projection đều 0. Không tự nhận
đây là full raw-field equality, template ancestry hay full Dataset-D independence.

- 422,649 raw = 322,741 normalized + 98,960 unsupported + 948 Details conflicts.
- 2,413 credential-like regex flags = 791 normalized + 1,622 unsupported; excluded,
  không coi flags là credential thật. 948 Details conflicts vẫn quarantine.
- Full-normalized-fields grouping: 314,650 unique groups / 321,950 occurrences;
  7,118 repeated groups / 7,300 extra occurrences. Khác projection-only53,705 và
  template-proxy199,644; không delete raw hoặc suy ra independent runs từ duplicates.
- 40/40 member hashes và explicit-timezone metadata giữ nguyên. Original-run lineage,
  triaged incident/tenant boundaries, scenario membership, clock agreement, privacy
  disposition và whole-component sampling chưa được human xác minh: **HOLD**.
- Qualified incidents0, independently qualified components0, scoring eligible0.
  Không tạo/score fresh source claims khi qualification chưa đạt.
- Tái sử dụng packet64 / first12 priority; giữ genuine-human fields nguyên trạng;
  new human decisions0. Windows vẫn reserved/missing, AIT-B sealed; không đọc payload/
  acceptance mapping, không restore/Defender bypass/acquisition hay live SIEM.

## G. Validation thực chạy

- Focused `84/84` **PASSED**, gồm32 tests mới.
- Full offline `833/833` **PASSED**, 116.884s, native exit0.
- Historical diagnosis/private V6 integrity, frozen V5 **173 pins**, release
  **158 pins**, context validator và `git diff --check`: **PASSED**.
- Editor Problems: không có diagnostics trên7 implementation/test paths mới.
- New tests gồm positive/refutation/missing/ambiguous/multi-evidence, JSON/path/time,
  foreign scope/binding, event-dependent ranking, no automatic admission. Existing
  authorization/leakage/injection/human-reference guards được chạy trong full suite.
- Fresh independent evaluation, formal acceptance, training, final API integration,
  live SIEM và homelab deployment: **NOT RUN**. Test PASS không phải quality acceptance.

Logs/hashes/commands được ghi trong [validation manifest](../experiments/v6-dev-validation-20261205-01.json).
Recheck (PowerShell, đúng worktree; không rerun create-only experiment):

```powershell
$env:PYTHONPATH='src;scripts;tests'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' -m unittest test_development_candidate_v6 -v
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' -m unittest discover -s tests -v
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' scripts/v6_development_remediation.py --check
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' scripts/final_quality_diagnosis_v1.py --check
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' scripts/phase4_candidate_lock.py --verify experiments/phase4_v5_candidate_lock_20261203.json
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' scripts/check_engineering_release.py
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' scripts/context_status.py --check
git diff --check
```

## H. Có cần training mới / backbone mới?

**Chưa có căn cứ đủ để training hoặc thay backbone ngay.** Known-case hybrid gains
chủ yếu do engineering; residual compound/quoting là grammar coverage, NLI-only
C0/2 là capability diagnostic trên n rất nhỏ. Cần qualified, chưa tuning development
partition + genuine atomic references để đo residual errors trước. Không dùng score
1.0000 của exposed AI packet làm bằng chứng model đã đủ tốt hoặc training không cần
về dài hạn. Không đề xuất concrete SFT run khi qualified training data/failure evidence
chưa có; existing conditional proposal vẫn chưa được cấp quyền chạy.

## I. Final-selection readiness

**NOT READY / NO QUALIFIED FINAL CANDIDATE.** V6-dev-1 runnable, versioned và có
before/after measurements; frozen V5 giữ nguyên như baseline. Chưa chọn view/candidate
cho final deployment từ known-case scores. Các operational targets Macro-F1≥.80,
SP≥.95, SR/CR/IR≥.80, FSR≤.05, FCR≤.10, citation validity1.00 và zero cross-scope/
critical false support vẫn giữ nguyên; không suy ra acceptance từ AI agreement.

## J. Việc còn lại trước offline release candidate

1. Qualify một whole-lineage development component với actual run/triage/privacy/
   membership/UTC evidence; freeze sampling/exclusions trước new inference.
2. Review source/atomic claim labels, exact spans và independent critical facts;
   dựng unused arm-independent natural-claim population, không manufacture C/I quotas.
3. Chạy matched fresh development evaluation; chỉ sau đó quyết định grammar/fusion/
   checkpoint và có cần SFT; giữ research RQ1/RQ2/RQ3 controls riêng.
4. Freeze selected candidate/config/tokenizer/serializer/cache identity, chuẩn bị
   fresh operational acceptance với source custody hợp lệ và genuine references.
5. Hoàn tất selected-candidate offline API/UI integration, matched resource/security
   checks và release packaging. Không live/homelab deployment trước các gates riêng.

## K. Batch thật sự cần owner intervention

- Review first12 priority items ở packet đã có, item-specific S/C/I + reason/spans;
  không blanket approval hoặc coi AI suggestion là human decision.
- Cung cấp/xác nhận actual SOCBED run/boundary/scenario/time/privacy evidence; unknowns
  có thể tiếp tục exclude/HOLD, không bắt buộc admit toàn bộ source.
- Windows custody: quyết định qua security operator hoặc exact replacement source
  grant sau metadata screening; chưa restore/acquire trong session này.

Không cần phê duyệt lại engineering/inference đã cấp quyền. Training, acquisition,
controlled amendments, final acceptance/promotion và deployment cần authority riêng
khi có concrete evidence; session này không tự cấp các quyền đó.
