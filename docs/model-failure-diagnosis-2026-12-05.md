# Operational48: failure diagnosis, development version 1

Status: **VERIFIED HISTORICAL DIAGNOSIS / NOT FINAL ACCEPTANCE**. All metrics below
are against the existing AI-assisted parent labels, not human gold. The two compound
parents stay in the original denominator. No new inference or model selection.

## Inputs and reproducibility

Read the sealed original 48 claims, source spans and AI rationales, all saved
192 semantic predictions/scores/token diagnostics, ten arm outputs, rule applicability
and fusion decisions. Their manifests and claim hashes are checked by
[the create-only diagnosis script](../scripts/final_quality_diagnosis_v1.py).
The exact private artifact path and digest are in the
[aggregate receipt](../experiments/final-quality-diagnosis-20261205-01.json).
Case text and source excerpts remain private. The prior
[execution report](eval-public-execution-and-exploratory-validation-2026-12-05.md)
is unchanged.

## Recomputed results

AI prevalence: 38 Supported, 2 Contradicted, 8 Insufficient. Row order S/C/I;
matrix entries below use prediction columns S/C/I (FAILED is zero everywhere).
Macro-F1 gives each class equal weight despite the skew; a missing C class is costly.

| Arm | Matrix S row; C row; I row | Macro-F1 | Supported P / R | C recall | I recall | FSR | FCR |
|---|---|---:|---|---|---|---|---|
| Original / frozen V5 |35,0,3; 1,0,1; 5,0,3|.428692|35/41; 35/38|0/2|3/8|6/10|0/46|
| Pilot |33,1,4; 1,0,1; 3,2,3|.418333|33/37; 33/38|0/2|3/8|4/10|3/46|
| Full C |37,0,1; 2,0,0; 6,1,1|.363855|37/45; 37/38|0/2|1/8|8/10|1/46|
| D-budget540 |35,0,3; 1,0,1; 5,1,2|.390597|35/41; 35/38|0/2|2/8|6/10|1/46|

Full C's higher Supported recall is accompanied by more false support, not a
general improvement. None of these AI points qualifies a candidate. Correlated PDS
lineage and nC=2 make population-level generalization particularly unsupported.

## Twelve requested failure categories

| Category | Observed evidence | Classification / limits |
|---|---|---|
| S → I | Original/D: S03-06, S06-02, S11-03; Pilot additionally S10-04; Full C only S06-02 | Observed semantic errors conditional on AI interpretation, not proven parser failures |
| S → C | Pilot S01-06 only; other three models zero | Unsupported contradiction of a three-evidence event-type assertion; missing evidence must not become C |
| C → S | S02-02 in all models; Full C also S06-03 | Local process initiation claim conflicts with exact `Initiated=false`; endpoint overlap does not establish initiation |
| I → S | Original5, Pilot3, Full C6, D5 | Host-process vs loaded-module binding; MuiCache write vs service reconfiguration; recorded description vs real capability |
| Atomicity | S03-05 hash + signature; S05-06 parent PID + product | Two compound parents, not an atomic primary set. New packet offers two atoms per parent without rescoring/removing parents |
| Entity/time/event semantics | Loaded module attributes are not host-process attributes; unknown SourceHostname is not a known source identity; UtcTime and system-record time are separate | Source-supported ambiguities need actual adjudication. S10-04 can be S for actor identity or I if service-effect semantics inherited; S12-01 has tuple-only S alternative |
| JSON/aliases/normalization | Actual Priority12 cases5/6 and a minimal Windows-string repro show legacy quote stripping retains serialized backslashes | Reproduced engineering defect in the finite literal contract, not a causal explanation of all free-prose Ops48 errors. New isolated parser decodes JSON once; raw strings remain immutable |
| Multi-evidence |41 single, 4 three-evidence, 3 two-evidence claims; S03-06 and Pilot S01-06 fail aggregation assertions | Joint context is supplied. A source-proof relation parser is a proposal, not a demonstrated score gain. Never pool event-wise entailment as proof of a joint relation |
| NLI input representation/truncation |334–1087 tokens, 0/192 truncations, no hypothesis loss | Truncation excluded as a mechanical cause in this batch. Full field retention is not semantic sufficiency. Structured-data interpretation remains plausible but untested without controlled ablations |
| Applicability/fusion |48/48 `RULE_NOT_APPLICABLE`; V5 routes48/48 to bound semantic fallback | Frozen V5 equals Original on these inputs. It has no applicable proof to veto the observed semantic mistakes. Temporal arm also does not cover these free-language predicates |
| Train/eval mismatch | D is rule-derived20-frame supervision with399S/354C/355I and conjunction/temporal/direct-field families; Ops48 are natural drafts with38S/2C/8I | Verified population/construction difference. Causal explanation for SFT regression remains a hypothesis, not proof that more training or class reweighting will fix it |
| Abstention / review100% |0 semantic abstentions for all4 checkpoints;48/48 policy-review per arm; calibration unavailable; automatic admission false | Review is a deliberate policy flag, not48 model failures, not48 abstentions, and not measured human effort. Lowering review requires separate validated authority, not deleting the flag |

Short IDs above mean the corresponding `OPS-FRESH-` IDs. All individual transitions,
scores, rule reasons, rationales and reference spans are retained in private
`Operational48-failure-analysis.json` under the receipt's output directory.

## What is established, and what is not

**Reproduced implementation defect:** JSON-quoted Windows values are not decoded
by the frozen literal parser. [New engineering-only parser](../src/egis_soc/pds01/development_claim_contract_v1.py)
and [regression tests](../tests/test_development_claim_contract.py) preserve raw token
spans, decode once, reject invalid JSON and reject extra causal/compound text.
This is not installed into a verifier, not V6, and not a changed frozen V5.

**Dataset/annotation limitations:** no new human labels; two compound parents;
provisional criticality; nonblind AI semantic choices and correlated lineage.
These are reference-quality limitations, not permission to relabel favorable cases.
No confirmed human annotation error or independent agreement is claimed.

**Observed model behavior:** all models miss both C references; Full C's S score
on S02-02 is about.964 despite the initiation mismatch (Original about.646).
Softmax confidence is uncalibrated. S06-02 remains I across all four despite
the AI-supported registry observation; S03-06 and S11-03 become S only in Full C.
These support targeted human review, not a checkpoint promotion.

**Hypotheses requiring new authorized development evidence:** event-specific verbalization,
explicit attribute roles, full-claim relation parsing and noncircular natural-language
supervision might help. No ablation here proves which intervention would help.

## Next action

Review the bounded nonblind packet's first12 actual items and ambiguity alternatives,
then qualify a separate development population. Do not tune on these48, use them as
fresh acceptance, retrain Pilot/C/D, or reduce the frozen gates.
