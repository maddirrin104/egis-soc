# Temporal Adaptive Cycle 2 — owner-approved frozen evaluation

**MODEL_QUALITY_TARGET_NOT_MET.** The authorized historical RQ1 run
finished and was scored: **11 PASS / 18 FAIL / 2 NOT ESTABLISHED**.
All 681 candidate decisions are identical to immutable V7. The RQ1
condition on the owner-approved RQ2 pass was not met, so **12 RQ2 gates
remain NOT RUN**. The candidate stays frozen for provenance, not acceptance.

[Full JSON: per-class metrics, confusion matrices, paired transitions, original 59 gates and 43 limitations](../experiments/course-temporal-final-rq1-rq2-results-v1.json).

## Authorization and frozen identity

- [Owner approval receipt](../experiments/course-temporal-owner-approval-v2.json):
  `bc8532e9831060e300576e0a1e91bfaff642344e192cc164c4ff6afce84d62de`.
  The [v2 proposal](course-rq1-rq2-temporal-authorization-v2.md) remained
  byte-identical to `7dae8853845390a4b7efe1db9a94284dffb294fca02df8be199681d58c4b8211`.
- Candidate ID `course-temporal-adaptive-cycle-2`. Private lock
  `course-temporal-final-freeze-01/candidate.json`; SHA-256
  `607d3117cf6a96a72ad797df047c77e90ce84902f014297c0e32ee7de0c1d10e`. Private freeze manifest
  `4d7f1cd5c14b5adee1ae35d77a7f1b556f241f45909fa31c6ff4d117156ffadd`.
- Verified sealed Cycle 2 selection manifest
  `0676fe55741f7f5a14bdaf09c5b0d9ad169d05c360c12f5aa654313beee15bc3`
  (72/72, Macro-F1 1.0, ten development guards and zero prohibited
  regressions on 364 older development claims) and exact implementation
  `23937265d1f195ff99cfc9cdb3cb9344f3dfffe3b7bb1f5381d0410b515e7693`.
  The [development result](course-rq1-rq2-temporal-results-v1.md) is a
  separate authored NOT_GOLD capability study, not RQ1 held-out evidence.
- The lock binds original roster/reference and citation-order hashes,
  source snapshot and dependency versions, Python 3.14.7, Torch 2.15.0,
  the pinned ModernBERT revision `de4ab7e77845098b7fab7f6ab9d370ddff27b19c`,
  weights and tokenizer bytes, .80/.20 reporting alignment, and a
  separately pinned evaluator. No qualified model code was edited.

## Evaluation design

One exposed engineering replay, nine original Path C rosters, 681
entries. Semantic-Hard-60 is a subset of Challenge-168. Inference used
the scoped archived requests with unchanged citation IDs and order;
labels and references stayed outside inference. All predictions were
sealed together before scoring. The archived V7 label was joined only
at scoring, after rechecking the original manifest and request identity.

Temporal proofs require two distinct, scoped event operands, validated
time semantics and compatible clocks. The unlocated legacy route and
the existing masked-to-canonical learned reporting route remain intact.
The strong rules control uses the original grounding rules and the
identical new temporal proof route. The anchor-without-model control is
the exact frozen architecture with its learned route disabled; the
matched ML-only control receives actual shared model views, not hard
proof labels. The legacy source gate is reported separately. Strict
comparative operators and undefined-rate handling are unchanged.
The [closeout adapter](../scripts/temporal_execution_closeout.py) supplies
the published Path C field spelling `historical_v2_target` for the older
matrix field `target_historical_v2`, without altering the frozen source,
target values or scoring. A schema-only check run before new scoring
reproduced the observations, targets, operators and statuses of all 31
archived V7 gates exactly.

Raw predictions, archive references and citations stay in private custody.
The historical cohorts are previously exposed, not independent human
gold. They cannot establish confirmatory H1/H2, an independent
generalization claim, Gate A, or deployment readiness.

## RQ1 results and explanation

One run over all nine rosters: **1,056 actual scored model forwards**,
deduplicated only for identical model inputs within a chunk; no archive
scores fed the candidate. Maximum pair length **461 tokens**, zero
over-budget; model load **94.06 s**, summed roster score time **585.24 s**.
No technical, citation-scope, mandatory-proof or eligibility-change
failures were observed. The scoring manifest is
`fbc2f05243d016742b49f07d933712e193c38736beb30d211b0f82dfa52635f4`.

| Roster | Candidate / archived V7 | Matched ML only | Strong / exact no-learned | Legacy gate | Candidate full Macro-F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Challenge-168 | 56/168 | 150/168 | 56/168 | 156/168 | 16.67% |
| Controlled-200 | 200/200 | 82/200 | 200/200 | 200/200 | 100.00% |
| Weak-150 | 86/150 | 75/150 | 86/150 | 86/150 | 55.62% |
| Natural-36 | 22/36 | 20/36 | 22/36 | 22/36 | — |
| Natural-18 | 18/18 | 18/18 | 18/18 | 18/18 | — |
| New Natural-48 | 48/48 | 47/48 | 48/48 | 48/48 | — |
| Draft-20 | 14/20 | 9/20 | 14/20 | 14/20 | 45.71% |
| Natural-S0-9 | 4/9 | 8/9 | 4/9 | 4/9 | — |
| Order-32 | 0/32 | 16/32 | 0/32 | 32/32 | — |
| Semantic-Hard-60 (subset) | 20/60 | 44/60 | 20/60 | 56/60 | 16.67% |

“—” means full three-class Macro-F1 was not established on that roster,
not zero. Across the nine rosters: **448/681** correct, **479 I / 144 S /
58 C** predictions, **359** parser-unresolved decisions and **233**
S/C-reference abstentions, accounting for all 233 errors. No new false
support or contradiction versus V7. On Challenge, all **168** predictions
are I, accuracy **33.33%**, S and C recall **0/56** each, and S precision
undefined (**0/0**). The 0/112 FSR is a consequence of abstaining, not
evidence that the verifier can safely predict S at useful coverage.

**Temporal transfer did not occur.** The new route recognized
**0/681** historical claims, including **0/32** Order claims. A read-only
post-score audit found the citation-relative ordering form in **32
Challenge and 32 Order entries** (the probe reuses Challenge claims with
shuffled citations). Every one of those 64 entries had two cited records
with comparable host/provider/channel under the existing clock proxy,
but none invoked the new operand parser. Their citation-relative
construction is not the named or independently located operand grammar
verified in the authored development study.
Both the complete proof routes and the learned reporting route depend
on supported claim representations; good inference/runtime integrity
does not make those representations generalize. The audit did not
assert that the clock proxy, on its own, proves ordering.

**Historical learned contribution was not established.** Net correctness
over strong structure and exact no-learned was **0** (both overall and
on Challenge), with **zero calls to the new learned reporting alignment
route** across all 681 entries. Against the legacy gate the candidate lost **100** correct
Challenge labels and **132** overall. Against matched NLI it was **−94**
on Challenge, despite **+23 net overall** (188 corrected, 165 regressed,
partly reflecting the very different Controlled roster). On Challenge,
the matched control's **89.00% Macro-F1** and S precision **56/74**
do not rescue the candidate's two failed or undefined comparative
conditions. Do not use the exposed errors to retune or launch a second replay.

## RQ2 and handoff disposition

| Archived Grounding-V2 only | Exact forks | CFR S2 → S3 | S3 UCR | S3 CSA | S3 citation validity | Introduced unsupported |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Latest | 10/10 | 12/28 → 28/28 | 0/83 | 83/83 | 83/83 | 0 |
| Historical | 4/4 | 6/14 → 14/14 | 0/32 | 32/32 | 32/32 | 0 |

The prior exact S2 prefixes and counts were verified without new replay.
They yielded **35** and **14** accepted repairs but recovered **16** and
**8** additional reference facts, respectively. These results remain
reportable as archival observations, not as current-candidate PASS.

Of the **43 research/model-quality gates**, **11 PASS**, **18 FAIL**,
**2 NOT ESTABLISHED**, **12 NOT RUN**. Of the original 16 engineering
gates, **10 PASS** and **6 NOT RUN**: the dataset-overlap and training-row
audits were not rerun for this candidate, and retrieval packing, smoke
and supervised system runtime were outside this execution. Quality
acceptance is denied despite the successful freeze, replay, software QA
and batch profile. Gate A remains **FAIL**, H1/H2 **NOT ESTABLISHED**.
**Do not advance to System Acceptance & Research Closeout.** Report a
completed negative RQ1 experiment and an unexecuted same-candidate RQ2.

## Candidate-bound model QA

- Focused **26 PASS**, security **49 PASS**, full offline **1,085 PASS**,
  all exit 0. Suite log manifest
  `9c5288e5cf4e0b6c6b8e30836a2c57df871ef117be5390660a8e46ddbccd9822`.
- Re-running closeout from the sealed files, with no additional inference,
  reproduced the aggregate byte for byte (SHA-256
  `b0d3f83eac9547aa973e72a294d5c854d06f6a18e5c71db6ada66cdaa87a9aee`).
- **12/12** original model profile batches were actually measured with
  the same candidate lock (six one-claim and six four-claim batches).
  Singleton/batch decisions, temporal witnesses, view digests and token
  counts matched. Maximum probability deviation **1.13×10⁻⁶**, no
  over-budget inputs, **72** actual forwards in measured batches, excluding
  singleton anchors. Profile manifest
  `62f2f464789a5824c57ea5ecaf8798e88ac8a74cbb4583ead873fb8927bbb570`.
- Candidate profile cold load **32.60 s**; sampled peak process-group
  RSS **1.23 GiB**; p50/p95 **1.76/1.95 s** for one claim and
  **6.22/6.84 s** for four. Measured on a host concurrently running the
  historical replay. These are observed model-profile timings, not
  isolated latency benchmarks, retrieval QA, or system SLA.

### Reproduction commands

Use the existing project venv, `PYTHONPATH=src;scripts;tests;.`,
`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`. The replay itself consumed
the single authorized run; only the closeout command may be repeated
against sealed files, without another inference pass.

~~~text
python -B scripts/temporal_frozen_evaluation.py freeze --output <private-freeze-child>
python -B scripts/temporal_frozen_evaluation.py replay --output <authorized-private-course-temporal-final-rq1-01> --candidate <candidate.json> --pin <candidate-SHA>
python -B scripts/temporal_frozen_evaluation.py profile --output <private-profile-child> --candidate <candidate.json> --pin <candidate-SHA>
python -B -m unittest test_course_temporal_composition test_course_proof_first_development test_course_verifier_recovery_v8 test_course_evidence_grounding_clock_v5 test_course_evidence_grounding_obligations_v4 test_course_integrated_hybrid_verifier_v7 -q
python -B -m unittest test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_w8_review test_operational_review_gate test_operational_runtime test_course_evidence_grounding_acceptance_v3 -q
python -B -m unittest discover -s tests -q
python -B scripts/temporal_execution_closeout.py --output <new-aggregate-json> --candidate <candidate.json> --pin <candidate-SHA> --replay <sealed-replay> --profile <sealed-profile> --tests <sealed-tests>
~~~

## Gate-by-gate scorecard

The evidence for each RQ1 gate is the same sealed RQ1 manifest above;
the JSON retains exact floating-point targets and separate metric receipts.
For a strict matched comparison, the target is the observation from the actual
matched NLI arm, not the older numeric result.

| RQ1 gate ID | Observed | Count or basis | Requirement | Status |
| --- | ---: | --- | ---: | --- |
| challenge_accuracy | 0.333333 | 56/168 | >= 0.900000 | FAIL |
| challenge_full_class_macro_f1 | 0.166667 | N=168 | >= 0.900000 | FAIL |
| challenge_supported_precision | ? | 0/0 | >= 0.950000 | NOT ESTABLISHED |
| challenge_supported_recall | 0.000000 | 0/56 | >= 0.900000 | FAIL |
| challenge_contradicted_recall | 0.000000 | 0/56 | >= 0.800000 | FAIL |
| challenge_insufficient_recall | 1.000000 | 56/56 | >= 0.800000 | PASS |
| challenge_fsr | 0.000000 | 0/112 | < 0.050000 | PASS |
| weak150_supported_recall | 0.360000 | 18/50 | >= 0.830000 | FAIL |
| weak150_full_class_macro_f1 | 0.556193 | N=150 | >= 0.897000 | FAIL |
| natural36_supported_recall | 0.333333 | 7/21 | >= 0.757000 | FAIL |
| natural36_fsr | 0.000000 | 0/15 | < 0.050000 | PASS |
| natural18_supported_recall | 1.000000 | 18/18 | >= 0.950000 | PASS |
| semantic_hard_full_class_macro_f1 | 0.166667 | N=60 | >= 0.800000 | FAIL |
| semantic_hard_supported_recall | 0.000000 | 0/20 | >= 0.800000 | FAIL |
| semantic_hard_contradicted_recall | 0.000000 | 0/20 | >= 0.800000 | FAIL |
| order_probe_supported_recall | 0.000000 | 0/16 | >= 0.900000 | FAIL |
| order_probe_contradicted_recall | 0.000000 | 0/16 | >= 0.800000 | FAIL |
| order_probe_supported_correct | 0 | 0/16 | >= 15 | FAIL |
| order_probe_contradicted_correct | 0 | 0/16 | >= 13 | FAIL |
| contribution_vs_strong-rules | 0 | 0 corrected ? 0 regressed / 168 | > 0 | FAIL |
| contribution_vs_legacy-source-gate | -100 | 0 corrected ? 100 regressed / 168 | > 0 | FAIL |
| contribution_vs_anchor-without-model | 0 | 0 corrected ? 0 regressed / 168 | > 0 | FAIL |
| hybrid_vs_matched_ml_full_class_macro_f1 | 0.166667 | N=168 vs N=168 | > 0.890016 | FAIL |
| hybrid_vs_matched_ml_supported_precision | ? | 0/0 vs 56/74 | > 0.756757 | NOT ESTABLISHED |
| hybrid_vs_matched_ml_fsr | 0.000000 | 0/112 vs 18/112 | < 0.160714 | PASS |
| controlled200_full_class_macro_f1 | 1.000000 | N=200 | >= 0.950000 | PASS |
| controlled200_supported_recall | 1.000000 | 40/40 | >= 0.950000 | PASS |
| controlled200_contradicted_recall | 1.000000 | 40/40 | >= 0.950000 | PASS |
| controlled200_insufficient_recall | 1.000000 | 120/120 | >= 0.950000 | PASS |
| controlled200_fsr | 0.000000 | 0/160 | < 0.050000 | PASS |
| controlled200_false_contradiction_non_c | 0.000000 | 0/160 | < 0.050000 | PASS |

### RQ2 gates

| Gate ID | Observed | Requirement | Status |
| --- | ---: | ---: | --- |
| latest_cfr | ? | >= 0.900000 | NOT RUN |
| latest_ucr | ? | < 0.050000 | NOT RUN |
| latest_csa | ? | >= 0.950000 | NOT RUN |
| latest_citation_validity | ? | = 1.000000 | NOT RUN |
| latest_introduced_unsupported | ? | = 0 | NOT RUN |
| latest_exact_s2_forks | ? | = 10 | NOT RUN |
| historical_cfr | ? | >= 0.900000 | NOT RUN |
| historical_ucr | ? | < 0.050000 | NOT RUN |
| historical_csa | ? | >= 0.950000 | NOT RUN |
| historical_citation_validity | ? | = 1.000000 | NOT RUN |
| historical_introduced_unsupported | ? | = 0 | NOT RUN |
| historical_exact_s2_forks | ? | = 4 | NOT RUN |

### Engineering gates

| Gate ID | Observed | Requirement | Status |
| --- | ---: | ---: | --- |
| technical_failure | 0 | = 0 | PASS |
| scope_failure | 0 | = 0 | PASS |
| dataset_population_fixed | True | = True | PASS |
| dataset_exact_development_overlap | ? | = 0 | NOT RUN |
| deployment_lock | 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 | = 0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4 | PASS |
| paired_feature_parity | True | = True | PASS |
| actual_fixed_training_rows | ? | = 1335 | NOT RUN |
| actual_offline_smoke | ? | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | NOT RUN |
| retrieval_scope_violations | ? | = 0 | NOT RUN |
| retrieval_fields_truncated | ? | = 0 | NOT RUN |
| offline_runtime_within_supervised_worker_limits | ? | = PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE | NOT RUN |
| runtime_profile_measured_batches | 12 | = 12 | PASS |
| focused | 0 | = 0 | PASS |
| full | 0 | = 0 | PASS |
| security | 0 | = 0 | PASS |
| reproducibility | 0 | = 0 | PASS |

### Candidate per-class recall and confusion counts

Matrix rows and columns are S/C/I; failed predictions are zero throughout.
Per-class precision and F1, denominators, per-roster errors and matched
paired transitions are in the linked JSON.

| Roster | S recall | C recall | I recall | Confusion (S/C/I) |
| --- | ---: | ---: | ---: | --- |
| challenge | 0/56 | 0/56 | 56/56 | [[0, 0, 56], [0, 0, 56], [0, 0, 56]] |
| semantic_hard | 0/20 | 0/20 | 20/20 | [[0, 0, 20], [0, 0, 20], [0, 0, 20]] |
| order_probe | 0/16 | 0/16 | ? | [[0, 0, 16], [0, 0, 16], [0, 0, 0]] |
| new_natural | 48/48 | ? | ? | [[48, 0, 0], [0, 0, 0], [0, 0, 0]] |
| natural_s0 | 3/8 | ? | 1/1 | [[3, 0, 5], [0, 0, 0], [0, 0, 1]] |
| natural18 | 18/18 | ? | ? | [[18, 0, 0], [0, 0, 0], [0, 0, 0]] |
| controlled200 | 40/40 | 40/40 | 120/120 | [[40, 0, 0], [0, 40, 0], [0, 0, 120]] |
| draft20 | 10/15 | 0/1 | 4/4 | [[10, 0, 5], [0, 0, 1], [0, 0, 4]] |
| natural36 | 7/21 | ? | 15/15 | [[7, 0, 14], [0, 0, 0], [0, 0, 15]] |
| weak150 | 18/50 | 18/50 | 50/50 | [[18, 0, 32], [0, 18, 32], [0, 0, 50]] |
