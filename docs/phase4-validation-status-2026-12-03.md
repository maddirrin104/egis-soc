# Phase 4 — V5 validation / OOD readiness

## Status and evidence boundary

Research validation is **BLOCKED on actual human/source evidence**, not replaced
with another AI-authored benchmark. No new model inference, calibrator fitting,
threshold search, V6, UI/API work or AIT payload access occurred. V5 and historical
V0–V4, original labels/premises/results, RQ1/RQ2/RQ3 and protected protocol/split/
gold surfaces remain unchanged.

The session works only in the isolated Phase4 worktree. The original checkout's
uncommitted Phase3 dependency stack was absent at Git HEAD; 903 changed/untracked
files and 78 additional tracked-byte snapshots were recovered and SHA-verified
without editing the original checkout. The additional copies restore checkout
line-ending differences, not code changes. [Baseline snapshot](../experiments/phase4_workspace_baseline_20261203.json)
distinguishes these dependencies from this session's additive changes. HEAD is
`0228669522df4eb2197a1bd982f9fa5e519d7986`; no commit/merge/push/publication.

## 1. V5 freeze

[Consolidated candidate lock](../experiments/phase4_v5_candidate_lock_20261203.json),
created by [the additive lock verifier](../scripts/phase4_candidate_lock.py), binds:

- Original V5 lock `95fb8cc57d63fac6ca43acdd382937c6f2799c58152d87926e554f79be3fe3cd`
  and Phase3 lock `cad72b639398c67439b14cfecbc837272440964965329ce1e5fa67864b76d8b2`.
- 173 source/dependency/metric-implementation hashes; archived public noncontext
  artifacts; eight archive manifests and every file they enumerate.
- ModernBERT revision `de4ab7e77845098b7fab7f6ab9d370ddff27b19c`, weights SHA256
  `86c32c52ce38b8f26e028ca959b06daee3a5f3f6947c63258bc8695dde88a465`, all config/
  tokenizer assets, tokenizer configuration, 2048 cap and label mapping.
- Historical DistilRoBERTa checkpoint/config/tokenizer hashes, unchanged scoring
  and fusion policies, exact compact representation contract, metric definitions,
  mandatory review and disabled automatic admission. Historical baselines stay
  intact; their candidate names are not redefined as new methods.

This is a verified technical freeze, **not** validated adoption. Do not revise V5
from later evaluation outcomes. No result from a new candidate is reported.

## 2–4. Human review, fair benchmark and fresh validation

Existing blind10 reused; item 1 was presented source-first in chat. No predictions
or AI labels were shown for that item. Actual human judgments remain **0/10**;
none were invented or written. The blank packet validator confirms incomplete
review, not semantic qualification. Phase3-48 references remain AI-authored
NOT_GOLD; owner review of those 48 would remain exposed development, not undo
selection. New PDS01_ALL records alone remain within-lineage development.

[D-050 design](proposals/d050-phase4-validation-design-2026-12-03.md) separates
frozen whole-population capability and independently source-audited matched
semantic analysis. It specifies the eight claim strata, separate pointer-bearing
and pointer-free reports, equal-information/retention audit, exposure provenance,
all requested arms/metrics and prospective calibration separation. Pointer-free
alone does not establish matching because baseline serialization also omits
top-level fields. A new binding-visible representation would be a separately
approved treatment, not frozen V5. No historical labels or denominators changed.

**Fresh final validation NOT RUN.** Exact blocker: no admitted, unexposed,
appropriately human-reviewed fresh population/reference assignment or approved
method/split/calibration gate. A proposal is not an eligible population. No
48-case replay is newly called independent validation. All historical negatives
are retained; V5 is not required to win.

## 5. Eight false contradictions — archived diagnostics only

[Reproducible sanitized audit](../experiments/phase4_false_contradiction_audit_20261203.json)
was computed from the locked saved source requests and predictions, with zero
inference. All eight are reference-Insufficient / predicted-Contradicted under
**unreviewed NOT_GOLD** references, all rule-not-applicable semantic fallbacks,
all nontruncated and full serialized-premise retention. The diagnostic false-
contradiction rate is 8/32 reference-not-C, not 8/48 or an independently validated
error rate. Rule-only has zero of these archived false contradictions.

| Archived pair | Category | Diagnostic assessment, not human adjudication |
|---|---|---|
| P3-S03-short-009 | Unobserved outcome | A registry observation is not evidence of completed credential theft or its negation. Semantic evidence-boundary error plausible. |
| P3-S03-short-011 | Negative/missing evidence | Two observations do not establish incident-wide absence or an explicit opposing access event. |
| P3-S03-short-012 | Causal relationship | Different process observations; first log time later than second. A registry event time is not process-start time; causal claim remains ambiguous. |
| P3-S03-long-024 | Causal relationship / reference ambiguity | First Sysmon process-creation occurs later than second. If claim binds that specific newly created process, temporal counter-evidence may justify C. Priority human adjudication; retain original I reference unchanged. Shared parent alone proves neither causality nor its absence. |
| P3-S08-short-035 | Negative/missing evidence | Registry observations do not establish whole-incident credential-access coverage. |
| P3-S08-short-036 | Causal relationship | Different process instances; an earlier observation alone supplies no causal link. |
| P3-S08-long-047 | Negative/missing evidence | Process-creation records alone supply no whole-interval credential-access coverage. |
| P3-S08-long-048 | Causal relationship | First creation precedes second, but temporal order/different parent IDs do not alone prove/refute the full causal claim. |

Totals: missing-evidence negations 3; unobserved outcome 1; causal claims 4.
Entity mismatch and missing event links are not by themselves refutation. Two
causal pairs have reversed observation order; only one first record is actual
process creation, so do not generalize a timestamp refutation to both. Reference
ambiguity remains open; all eight need source-first human adjudication.

Serialization truncation and opaque pointers do not explain these eight; full
premise retention is not a certificate that all real-world decisive evidence
exists. Semantic classification and reference ambiguity cannot be separated
causally without independent judgment. No raw model rationale/attention evidence
exists to prove an internal model cause. No label correction or policy tuning
was made. The explicit-counter-evidence witness proposal in D-050 has no new
implementation, no approved development/calibration data and no claimed gain.

## 6. Calibration

**UNCALIBRATED; fit/threshold selection NOT RUN.** D-050 specifies proposed
data/power requirements, disjoint incident/run/template splits, semantic-versus-
hybrid forecast distinction, ECE/Brier/reliability/risk-coverage/selective risk
and false support at coverage. Values/plots are **NA**, not invented from
NOT_GOLD references. A V5 verdict is not a three-class probability distribution;
semantic temperature scaling alone would not calibrate V5 rule overrides.
Automatic admission remains disabled and review remains mandatory.

## 7–8. AIT, admission, independent A/B

D-047 actual record, custodian/account, independently retained decision, real
non-cloud backup/retention and rights acknowledgement remain unsupplied. Script
SHA256 matches `98cdfd1cbf4238c9a820d2ee5f585b4ac866b2443277f93b19b95a900a79945f`.
Same-day metadata reused, no repeated screening. Acquisition, checksum of a
downloaded archive, custody receipt, inspection, admission and B qualification
are **NOT DONE**. Upstream MD5/size are source facts, not local verification.

After real acquisition and separate inspection authorization, the existing
operator/run/lineage/boundary/pipeline/overlap/privacy/annotation checklist must
be completed. No unused independent A test is supplied. No independent gold or
custodian execution release exists. E-OOD-01 remains proposed; no amendment was
self-approved. B has not been used for development or calibration.

## 9. V5 OOD adapter

[Additive adapter](../scripts/phase4_ood_adapter.py) reuses historical authority,
pinned-record, canonical-input and ACL helpers without editing
[the frozen runner](../scripts/v4_ood_execute.py). It supports the nine arms in
D-050; V3 dispatch is the **original** hybrid, not the remediated V3 class. Exact
ModernBERT-2048 compact and V5 sources/config/model/tokenizer closure must match
the candidate and approved method. Both environments' whole-request scopes and
source-reviewed strata are checked before model inference. Nested label leakage,
cross-tenant binding, duplicate IDs, changed pins and missing gates reject.

Predictions retain request/premise digests, uncertainty separately from verdict,
abstention (NA when a historical component did not expose it), routing/fallback,
mandatory-review overlay and disabled automatic admission. Both prediction files
are sealed before any reference opens. Reference provenance/IDs must match the
entire prediction denominator; empty or missing outputs cannot silently shrink it.
It exports absolute A/B/per-class/confusion/FS/FC metrics and differences, plus
source-reviewed strata. Claims of source independence still need external proof.

Technical tests cover seal ordering with fake models. **Real-adapter inference
NOT RUN**: no gate bundle, admitted canonical A/B inputs, independent references,
approved canonical AIT normalization, method/split/calibration or custody release.
Shared model-service/component times are explicitly not isolated end-to-end
per-arm latency; memory is the shared process/tree sampled RSS/Windows peak,
not intrinsic per-model memory or PSS. Isolated cold/warm/arm profiling remains
pending an approved eligible execution. This adapter is preparation for a frozen
capability table, not a completed equal-information semantic benchmark.

## 10–12. Actual results, owner action, verification/handoff

**Actual OOD A/B metrics, drop and robustness advantage: NOT RUN / NA.** Low
degradation is not interpreted as robustness; any eventual comparison must show
absolute B accuracy as well. Existing development numbers are unchanged and
remain post-selection, not hybrid-superiority evidence.

The [one consolidated owner action packet](proposals/phase4-owner-actions-2026-12-03.md)
points to existing blind10 and D-049; no duplicate annotation packet or approval
was generated. Continue actual item-1 review or supply actual D-047 custody
decision. Do not generate another cohort to bypass these blockers.

Validation: lock/archives/model/tokenizer checks PASS; 158 release pins PASS;
13 focused adapter tests PASS, including seal-before-reference contract. Full
regression and final baseline-integrity results are recorded in the final
[validation receipt](../experiments/phase4_validation_20261203.json) and
[handoff](context/HANDOFF.md), with actual exits/log hashes. A missing receipt is
not a pass. Research-method choices in D-050 remain PROPOSED.
