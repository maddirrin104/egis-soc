# RQ1/RQ2 recovery — proof-first development results

**Verdict: no eligible final candidate.** On the prespecified prospective
development screen, adaptive proof-first reached **24/26 accuracy (92.31%)**,
**92.44% Macro-F1**, and corrected four cases that the exact structural
comparator missed, with no regressions against that comparator. Two
temporal claims abstained; Supported recall **7/8 (87.50%)** and Contradicted
recall **6/7 (85.71%)** each miss the 90% requirement. No candidate selection,
freeze, historical replay, candidate-bound RQ2, full-system acceptance or
deployment took place.

[Aggregate results, confusion matrices, paired transitions, original 59 gates and 43 limitations](../experiments/course-proof-first-recovery-results-v1.json) ·
[Proposed owner decision](course-rq1-rq2-recovery-authorization-v1.md) ·
[Authored fixture references](../experiments/course-proof-first-fixtures-v1.json).

## Root cause and remedy

- **V7:** The source-scoped adapter was not the demonstrated failure. V7
  conditioned local learning on an already parsed and bound proposition.
  Unresolved syntax prevented that path from running and an unbound global
  vote did not suffice. The immutable historical run remains 56/168 on
  Challenge (all I), 200/200 Controlled, 86/150 Weak, 0/32 Order, and 20/60
  Semantic-Hard. Its 31 gates remain **11 PASS, 18 FAIL, 2 NOT ESTABLISHED**.
- **V8:** Bounded role/value binding recovered coverage, but even some
  unambiguous reporting clauses had to pass learned entailment.
  Recovery-38 was 31/38, with all seven directional misses already source
  bound, and the prespecified S recall gate failed. The explanatory
  post-score 38/38 control was not a candidate. Neither older result was
  overwritten or used as tuning data.
- **Adaptive proof-first:** Validate the scoped citations, full clause
  coverage, role/provider/event/channel/time, polarity, and the unique
  shared source record. An unambiguous reporting grammar can decide without
  a learned veto. An explicitly bounded but open reporting predicate can
  invoke NLI; structural proof still determines truth using the real
  observed value. Missing/conflicting fields, invalid joins, causal/modal
  statements and unsupported quantifiers cannot be repaired by an NLI vote.
  A technical failure abstains. New research verdicts remain review-only
  without changing operational eligibility. Existing licensed clock proofs
  are retained; the new functional grammar does not license a new temporal join.

## Design and actual inference

The [runner](../scripts/course_proof_first_development.py) assigned 21
optimization and 26 prospective NOT_GOLD cases to disjoint authored
source/claim lineages, with related schemas and construction practices.
References with source hashes were sealed separately from model input.
All arms used the same incident, claim and fixed cited evidence; matched NLI
received actual evidence views but not structural directions or hypothetical
alignment inputs. ModernBERT revision
`de4ab7e77845098b7fab7f6ab9d370ddff27b19c`, model/tokenizer bytes and .80/.20
alignment thresholds remained fixed. No fit or calibration. Predictions were
sealed before scoring; there were 213 actual model pairs across the four
scored passes, excluding 44 pairs in dedicated runtime parity.

| Optimization pass — same 21 cases | Correct | Macro-F1 | S/C abstentions | Outcome |
| --- | ---: | ---: | ---: | --- |
| 1. Canonical → literal clause | 20/21 | 95.48% | 1/13 | C recall missed. Changing only the account string moved entailment .8033 → .5452. |
| 2. Canonical → clause with co-referential value mask | 19/21 | 90.70% | 2/13 | Removed the lexical sensitivity, but made both account clauses neutral (.6405); worse. |
| 3. Masked clause → canonical report | 21/21 | 100.00% | 0/13 | All 10 optimization checks passed. This exact source snapshot proceeded to prospective screening. |

Pass 3 tests whether the offered wording licenses the canonical report,
not whether a generic report entails the offered, potentially stronger verb.
The co-referential mask appears in both logical inputs; the real role,
value and polarity are still required for factual binding and comparison.
The bounded optimization budget is exhausted; prospective outcomes were
not used for code, threshold or roster changes.

| Matched arm | Optimization, pass 3 | Prospective | Prospective Macro-F1 |
| --- | ---: | ---: | ---: |
| V7 | 10/21 | 11/26 | 19.82% |
| V8 | 12/21 | 13/26 | 36.69% |
| Strong compositional structure / exact no-learned | 17/21 | 20/26 | 76.07% |
| Matched NLI-only | 17/21 | 18/26 | 70.42% |
| Semantic-first anchored | 17/21 | 17/26 | 66.48% |
| Legacy source gate | 8/21 | 11/26 | 19.82% |
| **Adaptive proof-first** | **21/21** | **24/26** | **92.44%** |

Prospective confusion matrix (rows S/C/I, columns S/C/I/FAILED):
`[[7,0,1,0],[0,6,1,0],[0,0,11,0]]`. Precision / recall / F1: S
**100 / 87.50 / 93.33%**; C **100 / 85.71 / 92.31%**; I
**84.62 / 100 / 91.67%**. FSR **0/18**, FCR **0/19**. Directional
abstentions fell **15/15 → 2/15** vs V7, and **13/15 → 2/15** vs V8.
Nine fresh cases received exact structural proof and four used learned
alignment after complete binding. No directional result lacked a mandatory
proof; no technical failures, over-budget inputs or operational eligibility
changes were observed. Scope-invalid cases fail before scoring; separate
regression tests exercised cross-incident/tenant rejection.

**Learned contribution:** On both authored populations, the exact
no-learned comparator preserved the structural route and removing its
learned alignment cost four correct labels (2 S, 2 C) with no corrections
gained. On prospective cases, adaptive versus matched NLI corrected seven,
regressed one, and changed one wrong label to a different wrong label:
net **+6**, with five false S and one false C prevented and none introduced.
This shows complementary ML value on these authored cases; it does not
show historical transfer. The two prospective misses are noun-phrase
process-launch order claims with a shared trailing host/time locator.
Neither clock parser established both named temporal operands; the
functional parser did not cover the construction and never invoked
learned alignment. The residual bottleneck is temporal representation,
not a low-confidence vote in these two cases. Do not tune on this cohort.

**Existing development parity:** Re-bound 196 diagnostic and 168
development requests, checksummed the same inputs/references and reused
sealed V8 model scores only where no new route applied. All 364 decisions
were unchanged (194/196 and 168/168 correct). This is a routing regression
check, not a second inference pass or new independent evidence.

## Final acceptance and RQ2

| Surface | Current recovery | What is established |
| --- | --- | --- |
| Prospective screen | **9 PASS, 1 FAIL** | Recall gate is conjunctive: S short **2.50 pp**, C short **4.29 pp**. No lock SHA exists. Implementation SHA is not a candidate lock. |
| RQ1 original model gates | **0 PASS / 0 FAIL / 31 NOT RUN** | V7 historical evidence and gaps remain separate. The 681-entry historical transfer check is not authorized for this development candidate, and its screen failed. |
| RQ2 original quality gates | **0 PASS / 0 FAIL / 12 NOT RUN** | No same-candidate RQ2 replay or gate gaps can be computed. |
| Engineering gates | **16 NOT RUN** for a final candidate | Model-only QA below is separate; full-system acceptance and deployment are not approved. |
| Confirmatory H1/H2 | **NOT ESTABLISHED** | Neither authored nor exposed archive cohorts establish independent human gold or confirmatory inference. |

The archived grounding-V2 RQ2 run is a verified descriptive result, not
new candidate evidence. Rechecked sealed manifest members, exact S2/S3
prefixes and archived metrics without regenerating S2 or replaying a model:

| Older cohort | Forks | CFR S2 → S3 | S3 UCR | S3 CSA | S3 citation validity | New unsupported | Repairs accepted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Latest | 10/10 | 12/28 → 28/28 | 0/83 | 83/83 | 83/83 | 0 | 35/35 |
| Historical | 4/4 | 6/14 → 14/14 | 0/32 | 32/32 | 32/32 | 0 | 14/14 |

S3 preserved the exact 48 and 18 S2 claims, respectively. The archived
gain was 16 and 8 reference facts, not 35 and 14: accepted repairs may
also convey source-backed facts outside the reference inventory. The
positive historical omission signal is reportable, but RQ2 for this
verifier is not closed. The independent-gold and natural class coverage
limitations are unchanged. All 59 original operators and thresholds are
retained in the aggregate, separate from the development screen.

## Validation and handoff

Commands below use the existing project venv, `PYTHONPATH=src;scripts;tests;.`,
`HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`. Each actual development run
requires a new child in the private development root. Before rerunning an old
optimization version, restore its exact source into a separate work area, not
into the active branch or an existing receipt directory.

~~~text
python -B scripts/course_proof_first_development.py optimization --output <new-private-child>
python -B scripts/course_proof_first_development.py selection --output <new-private-child> --optimization-manifest <retained-optimization-manifest>
python -B scripts/course_proof_first_closeout.py --output <new-aggregate-json>
python -B -m unittest test_course_proof_first_development test_course_verifier_recovery_v8 test_course_integrated_hybrid_verifier_v7 test_course_integrated_hybrid_verifier_v6 test_course_evidence_grounding_v2 test_course_evidence_grounding_witness_v3 test_course_evidence_grounding_obligations_v4 test_course_evidence_grounding_clock_v5 test_course_evidence_grounding_acceptance_v3 -q
python -B -m unittest test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_w8_review test_operational_review_gate test_operational_runtime test_course_evidence_grounding_acceptance_v3 -q
python -B -m unittest discover -s tests -q
~~~

All four development executions and the receipt closeout exited 0.
Final focused **50 PASS**, security/regression **49 PASS**, full offline
**1,078 PASS**, each exit 0. An initial focused run failed because the
test built an invalid scoped request before entering its expected-exception
assertion; corrected the test and reran. No protected or full-system
evaluation was run.
Eight repeat/batch tests used identical feature hashes and token counts:
max absolute probability drift **3.58×10⁻⁷**. Selection model load
**25.68 s**; sampled peak **1.14 GiB** under the existing process sampler;
p50/p95 **0.33/0.36 s** for one claim and **1.37/1.49 s** for four (four
samples each; model comparison path only, not an SLA). No tokenizer
truncation or over-budget input on these cohorts (max 235 tokens).

Preserved private receipts: `course-proof-first-opt-01` through
`course-proof-first-opt-03` and `course-proof-first-selection-01` under the
existing private development root. The aggregate records each exact
manifest/source digest; earlier changed implementations are separately
archived there. Prospective manifest
`7a7da7c583c4a03df1d0634b4b07816d1ffaf0f0afb4dbc6fe5cab7ff21622e1`.

**Handoff decision:** Report this bounded development result and the prior
negative historical and positive exact-fork archival findings separately.
Do not proceed to System Acceptance & Research Closeout as if the model
passed. The next research decision is whether to fund a new, separately
prespecified temporal-composition development cycle with fresh source
lineages, or retain a negative engineering disposition. The consolidated
proposal SHA-256 is
`e5ea6d5e878e668fdb744de4f52f195e13ed350f683d80ce1de7ea440d64eb5b`.
Even approval of that plan does not make this ineligible model replayable.
