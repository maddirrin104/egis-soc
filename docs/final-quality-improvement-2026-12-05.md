# EGIS-SOC — Cải thiện chất lượng và chuẩn bị nghiệm thu offline

**PARTIAL / NOT READY — NO QUALIFIED CANDIDATE.** Phiên này hoàn thành chẩn đoán
và preparation độc lập có thể làm trong authority hiện hành; không đánh dấu dự án
DONE. Không training, inference mới, acquisition, truy cập Windows cases/mappings,
reserved AIT-B, Splunk live, merge hoặc publication.

## A. Công việc thực tế đã hoàn thành

- Tìm đúng worktree Phase4 có artifacts04–05/12; checkout ban đầu chỉ đến03/12.
  Session sở hữu worktree đang idle khi kiểm tra; không ghi đè các thay đổi sẵn có.
  HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`, branch
  `agents/egis-soc-phase-4-v5-validation-and-ood`; không đổi workspace/branch hoặc Git history.
- Đọc lại actual48 predictions,192 semantic score/token traces, applicability,
  fusion/review routes, AI rationales và spans; tái tính confusion/transition counts.
- Kiểm tra đúng10 historical S2/S3 archives và fork/file hashes; truy vết từng fact
  trong8 uncovered facts đến vị trí omission/repair selection.
- Quét đầy đủ422,649 SOCBED raw occurrences từ archive sẵn có, check40member hashes,
  phân loại conflict/privacy/repeat candidates và ghi private quarantine ledger.
- Tạo64-row AI-assisted review packet: Operational48 +Priority12 +4SOCBED seeds;
 31priority rows, first batch12. Hai compound parents có proposed atoms riêng,
  không đổi denominator hoặc nhãn lịch sử. Human fields mặc định null.
- Thêm parser engineering development riêng cho JSON decode-once cùng regression
  tests; không nối vào V5/runtime, không gọi V6 hoặc promote candidate.

Chi tiết: [model failure analysis](model-failure-diagnosis-2026-12-05.md),
[SOCBED qualification](socbed-qualification-diagnosis-2026-12-05.md),
[RQ2 diagnosis](rq2-omission-diagnosis-2026-12-05.md),
[remediation/checklist](offline-acceptance-remediation-plan-2026-12-05.md).

## B. Root causes và mức chắc chắn

**Đã xác minh về execution:** rules không applicable48/48; frozenV5 fallback48/48
và bằngOriginal. Inputs334–1087tokens, truncation0/192, semantic abstentions0.
Review100% do uncalibrated mandatory-review policy, không phải abstention100%.

**Observed errors, phụ thuộc AI reference semantics:** C recall0/2 ở cả4models;
Original/V5 false support6/10,FullC8/10. Model dễ đồng ý endpoint/token overlap nhưng
không xử lý đúng localInitiated=false, loaded-module/host-process attributes,
MuiCache/service effects và description/capability. FullC tăngSrecall nhưng tăngFS.

**Implementation defect tái hiện:** legacy quote stripping không JSON-unescape
Windows strings. Fix mới chỉ cho whole single-field observation grammar, preserve
original spans, decode1lần; không sửa parserfrozen hoặc nâng nhãn thànhgold.

**Dataset limitations:** AI38S/2C/8I,2compound parents,uncertain criticality,
onecorrelatedPDSlineage,human0. Training finite/rule-derived vs natural-draft
distribution khác thật, nhưng causal effect của mismatch chưa được ablate.

## C. Dataset và annotation status

SOCBED:322,741normalized =321,950nonflagged HOLD +791credential-like excluded;
98,960unsupported +948conflictsDetails quarantined. Raw-total regex flags**2,413**,
gồm thêm1,622trongunsupported; không cộng trùng vào raw total. Ledger100,699rows,
không ghi credential values.40runlocators không phải40independent incidents;
qualified incidents/components/selection records đều0. S/C/I prevalence cho
qualified selection:NA. Existing overlap0 chỉ thuộc reservoir scope, không phải
full-source/template independence proof.

Review packet có original claims/evidence IDs/raw digests/source fields/spans,
proposed labels/reasons/ambiguities/uncalibrated confidence và PENDING actual review.
SOCBED4seeds làsource-projected, không giả arm-independent LLM draft population.
AI-assisted page không blind; export không authenticate/import/approve decisions.
Không tạo reviewer identity, human timestamp, human agreement hay independentgold.

## D. Engineering fixes và validation

- [Parserdevelopment](../src/egis_soc/pds01/development_claim_contract_v1.py),
  [tests](../tests/test_development_claim_contract.py),
  [create-only diagnosis](../scripts/final_quality_diagnosis_v1.py).
- Focused parser tests **7/7 PASS**; full offline regression **801/801 PASS**,
  135.943s, nativeexit0. Log và exitreceipt được hash trongvalidationmanifest.
- ExistingV5**173pins PASS** và engineeringrelease**158pins PASS**.
- Private diagnosis manifest **PASS**; original artifacts không overwrite.
- HTML cấu trúc64articles/64decision controls PASS; JavaScript syntaxexit0;
  actual human fields allnull. Browser visualQA **BLOCKED** vì privatefolder không
  thuộc trustedfolders; không bypass/copy dữ liệu sang nơi ít bảo vệ hơn.
- Context/diff/artifact closeout: xem
  [machine-readable validation](../experiments/final-quality-validation-20261205-01.json)
  cho commands/exitcodes/hashes chính xác. Không suy successful test từ docs cũ.

## E. RQ2 failure analysis

8/8missing facts đềuImage, đãretrieved/inventory/omission-detected. Ranks2/4
(zero-based), ngoài first-two repair cap.10archives thực tế repairProcessGuid/
ProcessId,khôngrankcriticality. Đây làrepairselection failure; không phải tám
verifierrejections hoặc retrievalfailure.20valid repairs nhưngAIcoverage22/30→22/30.
Không regenerate hoặc đưa independentgold vào detector. Proposalversioned có trong
[RQ2 report](rq2-omission-diagnosis-2026-12-05.md),chưa triển khai lên historicalpipeline.

## F. Metrics trước/sau

Không có after-evaluation hợp lệ,không claim qualitygain. Recomputed historical
AIparent Macro-F1:Original/V5.428692,Pilot.418333,FullC.363855,D.390597.
Formal selection/acceptance/RQmetrics vẫnNA. Không dùng việc parsertestsPASS hoặc
testcount tăng để suyF1improvement. Frozenqualitygates/denominators không thay đổi.

## G. Blockers còn lại

Source/run/incident/UTC/privacy/overlapqualification; actualhumanreferences;
naturalarm-independentdevelopmentpopulation; finalmatchedselection vàfreeze;
fresh acceptance source custody. Windows payload path vẫnmissing; budget
remaining51,518,502<fullCSV247,934,817bytes. Không restore/Defenderexclusion/retry,
không khẳng địnhfalsepositive. Originalindependentgold/OOD/methodgates chưađủ;
AIT-Buntouched. Finalruntimeintegration/profile/releasepackaging chưathực hiện.

## H. Owner decisions cần thiết — một batch

1. Genuineitem-levelreview cho first12prioritycases, gồm label/reason/span hoặc
   undecided; mở rộng31priorityrows khi cần, không bắt review toàn64 hoặc hàngnghìnlogs.
2. SOCBEDsource/run/triage/privacyjudgments và securityoperator disposition cho
   Windows; giữHOLD hoặc cho metadata-onlyreplacementscreening. Newacquisition cần
   exactgrant/budget,cấm bypass protection.
3. Chỉ sauqualifiedhumanfailureevidence mới quyết định boundedno-trainingstudy;
   conditionalSFTplan vẫnPROPOSED,không tựretrain/newcandidate/calibration.

Authority boundaries được dẫn tại [remediation plan](offline-acceptance-remediation-plan-2026-12-05.md).
Không yêu cầu lại các approvalA/C/T/source26/JSONconvention/AIreview đãcó.

## I. Số giai đoạn còn lại

**11logicalgates** theo [checklist](offline-acceptance-remediation-plan-2026-12-05.md),
không phải estimate11sessions. Scientificcompletion/exploratoryfeasibility/
offlinereadiness/homelabreadiness được táchbiệt. CurrentofflineRC NOTREADY.

## J. Prompt cho session kế tiếp

> Tiếp tục worktreePhase4,đọc final-quality-improvement-2026-12-05 và newesthandoff;
> verify validationmanifest/Git/privatepacket hashes trước sửa. Ưu tiên xử lý genuine
> first12itemresponses và SOCBEDlineage/triage/UTC/privacyevidence nếu owner đãcungcấp;
> kiểm tra immutableclaim/spanbindings,không tự tạo reviewer/timestamp/gold. Giữ mọi
> unknownHOLD. Không retrain/newV6/calibration/acquisition/Windowscase hoặc mapping
> reads/AIT-Baccess;không thay frozenV5/protocol/gates. Nếu đủ source+humanrefs và
> actualstudygrant,mới freeze một boundeddevelopmentcomparison; nếu chưađủ,hoànthiện
> sourceproof/reviewpreparation và báo đúng blocker. Không reuseOps48 làmfreshacceptance.
