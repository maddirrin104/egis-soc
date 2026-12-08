# V4-AAH research — root cause, implementation and actual development results

2026-12-03. New owner execution instruction authorizes additive development research, not an amendment of frozen V3/NCA or official RQ1/RQ3. **V4-AAH** is the requested Applicability-Aware Hybrid; it is not the original plan's optional V4 fine-tuned NLI. Packaging is paused. [Phase checkpoint](execution-checkpoint-2026-12-03-v4-ood.md), [one owner packet / pending OOD amendment](proposals/d046-d047-v4-ood-owner-packet-2026-12-03.md).

## 1. Root cause backed by archived traces

[Machine-readable full50 diagnostic](../experiments/v4_root_cause_20261203.json) verifies the unchanged private NCA full50 archive against its manifest, then records pair IDs/hashes and component reasons without exposing text or running V4 on those pairs. Original 46/1/3 labels, bytes, outputs and denominators remain unchanged. The historical V0/V1/V2/V3/NCA F1 remain .037736/.319444/.281305/.037736/.037736; V1 is resubstitution.

| Failure mechanism | Observed distribution; counts overlap | Evidence and interpretation |
|---|---|---|
| Claim representation / frozen grammar contract | Rules inapplicable50/50 | [Structured rules](../src/egis_soc/pds01/structured_candidate.py#L268) require an exact whole-proposition object/text/citation binding. Original prose pairs have none. |
| Grammar coverage |42/50 `CLAUSE_NOT_IN_VALIDATED_GRAMMAR` | [Finite parser](../src/egis_soc/pds01/natural_claim_adapter_v1.py#L82). This is coverage failure, not proof all underlying claims are unsupported. |
| Span alignment |8/50 `NONEXACT_CLAUSE_SPAN` | [Independent proposal validator](../src/egis_soc/pds01/natural_claim_adapter_v1.py#L189) rejects nonexact spans rather than silently rewriting originals. |
| Semantic extraction |0/50 validated whole-claim extractions; no extraction runtime failure | All50 local-model attempts completed. Whether rejected proposals were semantically correct paraphrases or extraction errors cannot be established without independent equivalence references; factual S/C/I labels are not such references. |
| Binding |Full NCA source-proof binding not reached for50/50 | [NCA proof boundary](../src/egis_soc/pds01/hybrid_nca_candidate_v1.py#L77). Missing validated structure is not an observed evidence-semantic mismatch. |
| NLI errors |38/46 Supported references predicted Contradicted;8/46 correctly Supported | Same fixed citations/input/checkpoint/logits. NLI/domain/representation sensitivity is a separate problem from rules. No new model or label mapping was selected. |
| Fusion rejection |50/50 `NLI_FALLBACK_SUFFICIENCY_UNVERIFIED`; **8 true Supported lost**,1 of those truncated | [Remediated fusion](../src/egis_soc/pds01/remediation_candidate_v2.py#L65) refuses arbitrary-prose fallback; [v3](../src/egis_soc/pds01/remediation_candidate_v3.py#L89) only rescues an exact supplied whole-claim certificate. The unstructured pairs have none. |
| Threshold rejection |Not the primary rejection branch on50/50 | For NOT_APPLICABLE, frozen fusion enters insufficiency before a generic NLI rescue. No threshold sweep was performed. |
| Truncation |3/50;47/50 not truncated | Cannot explain applicability0/50. One lost true Supported also faces an independent truncation gate; do not claim a new fallback would rescue all8. |
| Scope/provenance |No new full50 scope rejection established | Fixed accepted input contracts remain intact. Separate pipeline S12 citation rejection in the prior NCA report is not relabeled a full50 failure. |
| Retrieval |Causal failure count **NA** for this fixed-set comparison | Earlier separate ranks37/46 top5 and39/46 top10 remain descriptive. Verifier replay uses fixed cited evidence, so rank misses cannot automatically explain its errors. |

**NOT_APPLICABLE is not Contradicted.** Internally it is a `not_applicable` rule trace; the outward class is conservatively Insufficient/review. The architecture conflates absent proof with abstention at the classification boundary, not with refutation. This loses semantic coverage. It does not justify blindly trusting NLI, which also makes substantial errors. Claim atomization/semantic decomposition must retain negation, modality, quantifiers, time, identities and relationships; unsupported clauses cannot be dropped to obtain support.

V0 rules and V1 TF-IDF/LR are unchanged. V1's larger historical score is majority-class in-sample behavior, not evidence that supervised training generalizes. V2 still uses premise first/original claim second, pinned DistilRoBERTa and C/E/N mapping. The legacy passage includes scalar fields but omits top-level source locator/time; token budget512 and multirecord concatenation can hide decisive fields. No side received additional evidence or a favorable serializer.

## 2. Fresh authorized data and honest validation boundary

[Preparation runner](../scripts/v4_research.py) produced a private36-claim set at `D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/v4-aah-fresh-20261203-01/`:12S/12C/12I **AI-authored source-contract references**,8 distinct source records from S03/S06/S08/S10. It excludes76 evidence IDs from the original70 reviewed facts/pairs and saved fixed-RQ2 citations. Exact claim texts were checked against full50 and authored72; other historical exposure has not been exhaustively excluded. Repeated templates/claims across source windows remain correlated; do not describe36 unique independent incidents.

Types include source-bound field observations/mismatches, fresh natural syntax, negation, two-event temporal support/refutation, missing fields, causal outcomes and universal/entity ambiguity. No original event is edited or invented. References were constructed before inference and are not verifier predictions; they nevertheless require human review before empirical correctness claims.

All records remain **one PDS01_ALL component**, original incident yield0. S03/S06 is a design-development batch; S08/S10 is an additional within-lineage checking batch, **not independent validation** or a held-out split. A legitimate independent development/validation split is unavailable, not manufactured from scenario names. B was not used. The private ten-item [review packet](proposals/d046-d047-v4-ood-owner-packet-2026-12-03.md#2-minimal-new-review-not-the-original70) has source excerpts and blank answers, with no expected label or prediction shown. No new human judgment was recorded.

## 3. Candidate architecture and frozen policies

[Additive candidate](../src/egis_soc/pds01/applicability_hybrid_v1.py#L40), [runner](../scripts/v4_research.py), [8 safety tests](../tests/test_applicability_hybrid_v1.py). Whole original text always reaches the same NLI; deterministic NCA decomposition is reused only as a finite proof certificate. Unsupported negation/quantifiers/modality/relations stay intact in the original text rather than being invented or positively reinterpreted. Broad semantic representation remains **PARTIAL**: no new general-purpose extractor or claimed arbitrary-prose semantic validator was implemented.

Explicit rule states: APPLICABLE_SUPPORTED / APPLICABLE_CONTRADICTED / APPLICABLE_INSUFFICIENT / NOT_APPLICABLE / BINDING_FAILED / SCOPE_VIOLATION. Only NOT_APPLICABLE can use whole-original-text NLI fallback after scope/citation/provenance checks, nontruncation and unchanged .60 top-probability/.15 margin gates. Missing decisive evidence after applicable interpretation stays Insufficient. Direct deterministic refutation has mandatory precedence; conflicts require review. No new NLI or fine-tuning; thresholds are engineering defaults, **not calibrated research settings**.

Four policies were predeclared: applicability proof precedence, confidence-gated, agreement-only, conflict-aware. **Default conflict-aware was locked before scores**, not selected for maximum F1 afterward. Direct refutation and security guards remain active in ablations. Candidate source/config/corpus/release/NLI-weight hashes and flat source snapshots were saved before inference. [Sanitized result](../experiments/v4_aah_results_20261203.json) binds private lock SHA `434c602d911e1756eeb8203eef1d150570a5eb3e066a97705671642bb0d9f4a2` and archive manifest SHA `3190dcc1f2c8ecdc322daa7d4eda6ffc01fb433e349e4a95bdc2de3ac7237144`. No post-result candidate edits or full50 V4 scoring.

## 4. Actual matched36 results — NOT independent gold

Native exit0. All36 retained, zero inference exceptions/exclusions;36 unique actual NLI inputs shared across arms. Same evidence order, original claims, serializer, model and thresholds. Full per-class P/R/F1, confusion, false-support denominator, review, applicability, abstention and selective metrics are in the sanitized JSON.

| Arm | Macro-F1 | Supported recall | False support | Review | Prediction coverage / selective risk |
|---|---:|---:|---:|---:|---|
| V0 |.166667|0/12|0/24|36/36|0 / NA|
| V2 NLI |.166667|0/12|0/24|0/36|1 / .666667|
| Frozen V3 |.166667|0/12|0/24|36/36|0 / NA|
| V4 applicability |.783333|8/12|0/24|36/36|0 / NA|
| V4 confidence |.466667|0/12|0/24|36/36|0 / NA|
| V4 agreement |.466667|0/12|0/24|36/36|0 / NA|
| **V4 default conflict-aware** |**.724183**|**6/12**|**0/24**|**36/36**|**0 / NA**|
| No-NLI classification/proof ablation† |.783333|8/12|0/24|32/36|4/36 /0 on4 authored refs|
| No-positive-rule ablation‡ |.466667|0/12|0/24|36/36|0 / NA|
| No applicability fusion (agreement route) |.466667|0/12|0/24|36/36|0 / NA|

† Not a NLI-free runtime: shared NLI was computed for the experiment and direct-refutation review still receives its flags. ‡ Mandatory contradiction guard retained, not all-rules-off. Full semantic-decomposition-off was **NOT RUN**; safety guards cannot silently be disabled. V1 NOT RUN because no independent training/validation population exists; old resubstitution is not a matched new arm.

Default V4 confusion S/C/I: S `[6,0,6]`, C `[0,8,4]`, I `[0,0,12]`; Supported precision6/6, recall6/12, contradiction recall8/12. Semantic full16/36; rules8 Supported +8 Contradicted +20 Not Applicable. Scope/citation/provenance binding passes36/36, which is distinct from16 successful semantic proofs. Default reasons:6 deterministic proofs,8 direct refutations,2 rule/NLI conflicts,20 NLI confidence/truncation abstentions.

Review counts are software routing flags, not measured analyst time/workload or correctness. V2's zero Review flags do not make its24/36 classification errors safe; V4's six Supported classifications do not mean any automatic retention when all36 carry review flags.

**Critical negative finding:** all36 legacy NLI inputs were846–1046 tokens before truncation to512; all36 NLI predictions were Contradicted. New fallback executed **0 times**. Gains come from existing finite source/temporal proofs plus changed conflict handling, **not demonstrated fallback efficacy or a new prose extractor**. Default V4 still requires review36/36; it has not reduced operational review workload. Zero false supports over24 authored non-S references, with zero automatic coverage, is not safety assurance. The candidate fails the broad natural-prose/remediation objective at this checkpoint despite better descriptive classification on constructed references.

No held-out inference, significance, CI, independent improvement, generalization or production-safety conclusion follows. No policy is promoted from this comparison. NLI score+token-audit p50 **247.130ms**, total wall including cold load **104.123s**. V4 arm timers are cached decision-only overhead; V2/V3 raw timer placeholders are reported as NA by the post-run exporter, not speed measurements. System/Ollama peak and cost are not measured here.

## 5. OOD and perturbation readiness

[AIT dossier](datasets/v4-ait-environment-b-qualification-2026-12-03.md) contains current official metadata, exact archive identity, reserved custody proposal and unverified fields. **No B payload acquired or opened.** [Count-only comparison tool](../scripts/v4_ood_compare.py) validates arm/reference counts, shared construction/method hashes and declared source/component separation, then computes A/B drops and relative robustness. It explicitly cannot authenticate those declarations or grant held-out access. It is not an admitted-source inference adapter or final RQ3 runner. Actual A/B result **NOT RUN**, because A independent test, B qualification, gold/split/method/calibration/custodian gates are absent.

Existing [R1–R6 framework](../src/egis_soc/w6_robustness.py) correctly refuses PDS as synthetic input. Focused W6 tests passed; no guard was removed or private telemetry relabeled synthetic to run it. Readiness: R1 bijective entity/claim mapping and R3 equivalent timezone changes can preserve semantics only under checked identity mapping; R2 schema renaming requires a matched frozen adapter; R4 benign noise is not universally label-preserving for universal/existential claims; R5 missing evidence and R6 source mix require source-first re-review, not old labels. An authorized detached-variant adapter preserving original hashes and per-variant label provenance is still missing for real PDS experiments. Thus actual PDS perturbation results are **NOT RUN**, not synthetic OOD evidence.

## 6. Next executable research task

Do not retune the frozen full50 or this saved candidate. Review the ten new failure-mode items; separately specify a versioned matched evidence-serialization/context-budget study on new authorized development records, preserving whole-claim meaning and ordered source provenance. The36-truncation result motivates that study, but changing context after seeing this result must be a new version/population, not an overwritten improvement claim. Preserve failed/negative results. AIT should remain reserved from development pending explicit acquisition/custody and independent-role decisions in the single owner packet.
