# Temporal composition recovery — development results and approval checkpoint

**Development eligible, not frozen.** Cycle 2 passed all 10 numerical
selection guards on **72/72 new authored NOT_GOLD claims** (24 per class)
and the no-prohibited-regression check across 364 existing development
claims. No freeze or historical inference was performed without the
required owner decision. Historical transfer, RQ2 on this verifier and
model-quality acceptance remain unestablished.

[Revised authorization](course-rq1-rq2-temporal-authorization-v2.md) ·
[Results, receipts, 59 original gates and 43 limitations](../experiments/course-temporal-recovery-results-v1.json).
Proposal SHA-256:
`7dae8853845390a4b7efe1db9a94284dffb294fca02df8be199681d58c4b8211`.
Development receipt SHA-256:
`0676fe55741f7f5a14bdaf09c5b0d9ad169d05c360c12f5aa654313beee15bc3`.
Neither is a final candidate SHA-256.

## Implementation and separate populations

The [composer](../src/egis_soc/course_temporal_composition.py) adds typed
left/right event operands to the existing research-only Adaptive Proof-first
verifier, without editing the frozen code paths. It supports scoped
active and passive order, named noun-phrase and exact record locators,
negation, bounded before/after and equality of **recorded** timestamps.
Each operand must bind uniquely in the cited incident and tenant. The
composer checks provider, channel, host, timestamp kind and any explicit
clock domain, and uses the existing exact clock and role comparators.
Source precision determines whether an inequality is proved; overlapping
source time windows do not support a strict order. It never uses evidence
rank, ingestion time, or a raw ML vote as a clock witness. A mixed
temporal/functional claim requires the exact functional witness on one
of the two bound records. No new release eligibility is assigned.

Each cycle had 24 optimization claims and a different prospective 72
(48 temporal, 24 non-temporal; 24 S, 24 C, 24 I). Families, references,
source evidence hashes and model/threshold contracts were captured before
scoring. These are purpose-built capability and hard-negative fixtures,
not representative natural claims or independent human gold. The matched
control receives the same actual evidence views without hard proof
directions. Exact structure has the same temporal proof with learned
reporting resolution disabled. The existing mask → canonical ModernBERT
route and .80/.20 policy remain unchanged.

| Cycle | Optimization | Prospective | Eligibility disposition |
| --- | ---: | ---: | --- |
| 1 | 24/24 | 70/72 | 10/10 prospective guards, but rejected: 12 previously correct unlocated temporal claims became I on older development evidence. |
| 2 | 24/24 | 72/72 | 10/10 prospective guards and zero prohibited older-development regressions. No further cycle. |

The first regression was reproduced with sealed older development
receipts, not with prospective-26 or any historical benchmark: the new
route intercepted unlocated atomic temporal syntax otherwise proved by
the previous parser. The fix lets that syntax reach the old verifier
without inferring a missing host. An independent fresh optimization
regression also verifies that an explicit shared locator is composed
correctly after a comma. Cycle 2 used a fresh prospective population;
the cycle 1 receipts and the prior Adaptive 24/26 result remain unchanged.

## Cycle 2 results and interpretation

| Matched arm | Correct overall | Correct on temporal subset |
| --- | ---: | ---: |
| V7 | 30/72 | 22/48 |
| V8 | 30/72 | 22/48 |
| Prior Adaptive Proof-first | 46/72 | 22/48 |
| Strong structure with full temporal proof | 64/72 | 48/48 |
| Matched NLI-only | 45/72 | 23/48 |
| Temporal Adaptive | **72/72** | **48/48** |

Confusion matrix S/C/I with a separate FAILED column:
`[[24,0,0,0],[0,24,0,0],[0,0,24,0]]`. Precision, recall and Macro-F1
were 100% on this authored cohort; FSR **0/48**, FCR **0/48**. S/C
abstentions fell **26/48 → 0/48** versus prior Adaptive. The new route
recognized 40/48 temporal claims, resolved 76/96 operands uniquely
(all temporal claims in the denominator), and produced 28 complete new
temporal or compound proofs; other correct decisions include existing
proofs and correctly abstained negatives. One cannot infer that all 48
temporal cases acquired a new proof.

**Learned contribution is complementary, not temporal.** The improvement
over prior Adaptive is 26 correct with zero regressions, all on temporal
claims. Learned reporting alignment corrected an additional **8 non-temporal
S/C cases** versus the strong structural comparator with no losses or
new false S/C. Compared with matched NLI-only, the full verifier netted
**+27**; it prevented 13 false S and one false C, introducing neither.
No mandatory-proof, eligibility, scope or technical failures occurred
on the admitted inputs. The separate older-development audit reused
sealed score receipts where the old route was unchanged; zero regressions
on 364, not a new ML pass or evidence of historical transfer.

## QA and decision

- Actual offline runs: **374 scored model pairs** across four runs; no
  over-budget inputs or truncation (maximum 413 tokens).
- Final prospective: eight functional and two temporal repeat/batch
  checks, identical decisions and matching input hashes/token counts;
  max score drift **1.32×10⁻⁶**. Cold load **27.40 s**, scoring wall
  **71.97 s**, sampled peak model process RSS **1.23 GiB**. Warm
  functional p50/p95 **0.46/0.48 s** per one-claim batch and
  **1.54/1.65 s** per four-claim batch (four samples per size).
  These are model-only observations, not a system SLA.
- Final tests: **26 focused, 49 security, 1,085 full offline PASS**,
  exit 0. All four scored runs and the receipt recount also exited 0.

Run with project venv, `PYTHONPATH=src;scripts;tests;.`,
`HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`. The scored prospective
cohorts are closed; do not rerun them for a new selection. Cycle 1's
source snapshot lives beside its private manifests. Recounting is allowed
and does not rerun inference:

~~~text
python -B scripts/temporal_recovery_receipt.py --output <new-aggregate-json>
python -B -m unittest test_course_temporal_composition test_course_proof_first_development test_course_verifier_recovery_v8 test_course_evidence_grounding_clock_v5 test_course_evidence_grounding_obligations_v4 test_course_integrated_hybrid_verifier_v7 -q
python -B -m unittest test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_w8_review test_operational_review_gate test_operational_runtime test_course_evidence_grounding_acceptance_v3 -q
python -B -m unittest discover -s tests -q
~~~

| Gate set | Candidate-specific disposition |
| --- | --- |
| RQ1, original 31 | **0 PASS, 31 NOT RUN**. V7's historical 11 PASS / 18 FAIL / 2 NOT ESTABLISHED is unchanged. |
| RQ2, original 12 | **0 PASS, 12 NOT RUN**. Older archived 10 + 4 exact S2 forks verified without replay; their S3 CFR 28/28 and 14/14 are not transferable. |
| Engineering, original 16 | **16 NOT RUN** for a final candidate; development QA above is separate. |

**Next permitted transition:** once the owner approves the exact revised
proposal hash, freeze the verified development snapshot and run the
single authorized historical RQ1 replay. Run RQ2 only if all applicable
RQ1 gates pass, using that same candidate SHA-256. No retuning or replay
outside the approved budget. Until those results exist, do not promote
to System Acceptance & Research Closeout, claim historical remediation,
or claim confirmatory H1/H2, independent gold, or deployment readiness.
