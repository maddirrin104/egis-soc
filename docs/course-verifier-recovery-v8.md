# Verifier recovery V8 — root cause, architecture, and development evidence

Scope: D-052 offline development only. No historical tuning, protected data,
new acquisition, RQ2/RQ3, SIEM, API/dashboard, or homelab work. Path C v1 is a
retained negative result, not permission to replay; see the
[proposed Path C v2](course-rq1-path-c-v2-verifier-recovery-proposal.md).

## Root cause: the same parse had to succeed before NLI could help

Hash-verified the [V7 candidate](../experiments/course-rq1-path-c-v1-candidate-lock.json),
its pinned source files, private replay manifest and predictions, and the
[sealed Path C v1 result](../experiments/course-rq1-path-c-v1-results.json).
No V1 retrospective inference or per-pair outcome analysis was repeated.
V7 had 11 PASS / 18 FAIL / 2 NOT ESTABLISHED across 31 gates, 56/168 Challenge
(all I), 200/200 Controlled, 86/150 Weak, 0/32 Order and 20/60 Semantic-Hard.
All 233 historical mistakes were parser-unresolved; no local eligibility,
technical failures, scope failures, or over-budget pairs. V7’s separate
diagnostic-196 score was 194/196.

1. **Adapter and views.** Historical [runner](../scripts/course_rq1_path_c_v1.py)
   and development [runner](../scripts/course_rq1_observation_development_v1.py)
   build the same typed and graph premises through the same grounding design.
   Source/tenant/citation checks precede semantic rendering. The rosters
   differ in claim/evidence distribution and request construction; that is
   not evidence of an adapter defect. Invoked the frozen historical runner on
   **38 new authored development requests only**, with stub scores solely to
   inspect inputs: all 38 legacy, graph and V7-local **input hashes** matched
   the new development compiler. No claim of parity for all historical or
   external input schemas follows from this check.
2. **Parser to planner.** For a valid cited record with a complete port
   witness, “the trace shows the destination port as …” yields
   unresolved → OPEN_SEMANTIC_CLAUSE → PARSER_UNRESOLVED. The exact wording
   “the destination port was …” on the same record yields
   typed_role_slot → SOURCE_FUNCTIONAL_ATTRIBUTE → COMPLETE_SUPPORT.
   Foreign, missing, and ambiguous evidence are separate preconditions;
   the first case was not evidence missing.
3. **Eligibility and fusion.** [V6/V7 plan](../src/egis_soc/course_integrated_hybrid_verifier_v6.py)
   only provides a local view for a single already-bound attribute with the
   exact bound-attribute reason, known direction, and one evidence ID.
   [Legacy grounding](../src/egis_soc/course_evidence_grounding_v2.py) can
   propose a weaker locator/alias input, but it lacks full role and direction
   verification; V7 refuses to use that weaker condition as proof.
   Global NLI reaches the matched control and is checked for technical errors;
   a directional global vote alone cannot produce S/C in V7. Consequently
   the old fusion output I masked **which** obligation remained open.
4. **What to reuse.** [Semantic-first](../src/egis_soc/course_semantic_first_v1.py)
   already renders scoped typed/graph evidence and has a useful review-only
   path; [legacy compatibility](../src/egis_soc/course_proof_compatibility_v3.py)
   remains useful as a comparator. Neither a legacy lexical match nor a
   whole-input NLI vote is allowed to fill an absent mandatory witness.

| New authored trace | V7 | V8 pre-inference |
| --- | --- | --- |
| Active recording paraphrase | Parser unresolved; no local input | One exact binding; propose S after alignment |
| Passive same-record wrong numeric value | Parser unresolved; no local input | Same-record explicit refutation; propose C after alignment |
| Exact + paraphrased roles in one conjunction | Partial; no local input | Two roles on one source record; require learned alignment on the open atom |
| Conjunction spanning unrelated observations | Parser unresolved; no local input | No common record; no alignment |
| Requested initiating account omitted from the record | Parser unresolved; no local input | Missing decisive field; no alignment |

The root cause is a proof-coverage/eligibility bottleneck reproduced with
healthy, identical scoped inputs. It is not a demonstrated checkpoint,
tokenizer, truncation, retrieval, or authorization bug. V7’s historical I
labels stay unchanged; they do not distinguish unsupported factual content
from coverage failures.

## Recovery architecture

[V8](../src/egis_soc/course_verifier_recovery_v8.py) keeps the entire V7
deterministic and existing local route. For an open functional observation:

1. Reuse the locator parser and the existing role schema. Split explicit
   conjunctions, recognize a typed role/value/negation and one bounded
   reporting frame per clause, and account for every clause. Decline modal,
   causal, unlocated, invalid, repeated-role and unsupported frames.
2. Independently bind the actual observed value on one unique, validated
   cited record using the exact role/provider/event code/host/time and
   scalar normalization. Require all clauses to share that record; a
   missing field never establishes C. Pinned numerical comparison, negation
   and full path semantics yield the proposed direction, not NLI.
3. NLI tests whether a canonical assertion with the **asserted** value and
   polarity entails the original clause; it checks an open reporting
   predicate, not the fact. If any learned obligation is uncertain, keep I.
   Only a completely bound, aligned proposition can return S or C.
   Separate **observed-value** factual local inputs go to the matched NLI
   control, which never receives the hard comparison direction.

Architecture A keeps V7 and checks the adapter hypothesis; no common input
defect was found. Architecture B tests the existing semantic-first anchored
and legacy source-gate controls on the same requests; these may reach more
claims, but review-only scores are not proof. Architecture C uses compositional
scope/role/value binding with bounded predicate alignment. Its exact
no-learned ablation does not promote aligned proposals. The scope is still
functional observation wording, not unrestricted language, arbitrary clock
joins, causal interpretation, or inferred identity.

## Actual development inference

[Source-backed fixture design](../experiments/course-verifier-recovery-v8-fixtures-v1.json) ·
[metrics, matched transitions and acceptance matrix](../experiments/course-verifier-recovery-v8-development-results-v1.json).
ModernBERT revision de4ab7e77845098b7fab7f6ab9d370ddff27b19c, unchanged local
confidence .80 and margin .20. Model/tokenizer byte hashes verified. **659
actual forwards for 402 cases**, 0 over-budget, 0 technical or scope failures,
0 operational eligibility changes. No fit. Design and reference digests were
sealed before inference, predictions before scoring. Do not pool the
development cohorts as independent evidence.

| Population | V7 Compact | Exact no-learned | Matched NLI | Semantic-first anchored | Legacy gate | V8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Authored recovery | 18/38 | 18/38 | 26/38 | 24/38 | 15/38 | **31/38** |
| Diagnostic-196 | 194/196 | 186/196 | 126/196 | 134/196 | 90/196 | **194/196** |
| Development-168 (not Challenge-168) | 168/168 | 168/168 | 164/168 | 164/168 | 156/168 | **168/168** |

Authored accuracy **81.58%**, Macro-F1 **81.75%**. Confusion, rows S/C/I,
columns S/C/I/FAILED: **[[9,0,4,0],[0,7,3,0],[0,0,15,0]]**. Precision /
Recall / F1: S **100% / 69.23% / 81.82%**, C **100% / 70% / 82.35%**,
I **68.18% / 100% / 81.08%**. FSR **0/25**, FCR **0/28**; S/C/I
prediction distribution **9/7/22**. JSON contains the same metrics and
denominators for every arm and cohort.

- **Parser coverage and abstention:** V7 tagged 32/38 parser-unresolved;
  V8 found 20 complete candidate bindings and aligned 13 (7 S, 6 C), 11 of
  them strictly parser-unresolved and two partial/open. Reference S/C
  abstentions fell **20/23 → 7/23**.
- **Matched ablations:** 13 corrected, zero regressed vs V7 and exact
  no-learned. Vs matched NLI, 11 corrected and six regressed, net **+5**;
  eight false S and four false C prevented, none introduced. Zero correct
  predictions lost on diagnostic-196 or development-168 vs V7.
- **Negative ML result:** The post-score offline control that accepts
  every fully source-bound proposal without NLI alignment scores **38/38**.
  All seven residual V8 errors (4 S, 3 C) have complete bindings but a model
  alignment vote of I. The model helped relative to disabling recovery,
  **not relative to the structural control**. This ablation is not a
  selected/frozen candidate and does not justify removing the gate or
  retuning on this cohort.

## Selection, limitations and the 31 gates

The preregistered authored recall guard failed: **S 9/13 = 69.2308%**, short of
70% by **0.7692 percentage points**; C was **7/10 = 70%**. The other six
development guards passed. **No selected/frozen V8, no historical replay.**
All 31 V8 historical gates are **NOT RUN**; the V7 historical 11/18/2
disposition is unchanged. Gate A, confirmatory H1 and the deployment lock
are unchanged.

| [Original limitation](../experiments/course-integrated-hybrid-limitations-v1.json) | Recovery disposition |
| --- | --- |
| L05 excessive abstention | Partially mitigated in new authored cases; learned alignment rejects seven valid bindings. |
| L21 learned component | +13 vs disabling recovery, −7 vs post-score structural ablation; complementary learned value not established. |
| L23 saturation | Older development-168 still saturated; 38 authored fixtures discriminate arms, not independence. |
| L24 candidate selection | Failed prespecified recall guard; no freeze. |
| L25 historical regression | V7 failure retained; V8 historical transfer unmeasured. |
| L28/L31/L32 data limitations | NOT_GOLD, independent lineage and natural coverage unchanged. |

A prospective follow-up would compare strict deterministic composition with
learned predicate disambiguation on **new** sealed development cases. It
would not reselect an offline ablation based on the current scores, lower
thresholds, or bypass the recall guard to replay this V8.

## Reproducibility and validation

**45 focused, 49 security, 1,073 full offline tests PASS**, exit 0.
12 repeat/batch parity measurements pass; max probability difference
**3.28×10⁻⁷**. p50/p95 wall **0.57/0.63 s** for one-claim and
**3.57/3.67 s** for four-claim workloads (six samples each, interpolated
p95); cold load **34.74 s**, sampled peak **1.17 GiB**. This includes
matched views, not an endpoint/SLA or deployment measurement.

Project venv with PYTHONPATH=src;scripts;tests;., HF_HUB_OFFLINE=1,
TRANSFORMERS_OFFLINE=1:

~~~text
python -B scripts/course_verifier_recovery_v8_development.py --output <new-private-development-child>
python -B -m unittest test_course_verifier_recovery_v8 test_course_integrated_hybrid_verifier_v7 test_course_integrated_hybrid_verifier_v6 test_course_evidence_grounding_v2 test_course_evidence_grounding_witness_v3 test_course_evidence_grounding_obligations_v4 test_course_evidence_grounding_clock_v5 test_course_evidence_grounding_acceptance_v3 -q
python -B -m unittest test_homelab_operational_v1 test_homelab_pilot_v1 test_w8_splunk test_w8_review test_operational_review_gate test_operational_runtime test_course_evidence_grounding_acceptance_v3 -q
python -B -m unittest discover -s tests -q
~~~

Private folder course-verifier-recovery-v8-20261208-01 under
development-experiments-v1. Manifest SHA-256
f8ebf5b1ec5a5abf66cdc141e4e681784ed5ac4a05b9de44f231e70895c97955;
prescore design ed7b0ce04201d703d0c8456ac5082c7c7fd0a01713b26f1987f91572085b049c.
Pins and metrics were recounted from sealed receipts; no private per-pair
predictions or private evidence exported to Git.
