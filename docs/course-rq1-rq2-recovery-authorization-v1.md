# RQ1/RQ2 recovery: development design and consolidated owner decision

**Proposed for freeze and replay only; not active.** Offline authored development below
uses the existing [D-052 authorization](course-project-scope-amendment-v1.md). This
proposal neither replaces [Path C v1](course-rq1-path-c-v1-results.md) nor activates
the ineligible, V8-only [Path C v2](course-rq1-path-c-v2-verifier-recovery-proposal.md).

## Prespecified development experiment

- Optimization: 21 authored cases in four source/claim lineages. Prospective
  selection screen: 26 cases in five different source/claim lineages. All are
  source-backed software fixtures, NOT_GOLD; construction patterns and event
  schemas are related. References are authored before scoring and not inputs to
  the model or proof planner. No historical item, outcome, label or phrasing
  selected from an error trace is a development input. Keep both populations
  separate; archive every attempt and its source/reference/prediction hashes.
- Four architecture families: unchanged V8 (including V7 control), strict
  compositional structural, adaptive proof-first with exact structural
  no-learned ablation, and existing semantic-first anchored. Legacy source
  gate is reported separately. Matched NLI gets identical requests and shared
  actual evidence views, but not hard equality directions or counterfactual
  asserted-value prompts. Adaptive's new canonical clause asserts the same
  role, value and polarity and tests reporting interpretation only. Learned
  agreement cannot replace source binding. Keep the pinned ModernBERT,
  confidence .80 and margin .20, and do not fit a new model.
- Budget: one first optimization pass, at most two additional rounds on
  optimization **only** if a specific remediable defect is identified, one
  prospective pass and no second pass on that population. Maximum 320 model
  pairs and eight minutes per cohort pass excluding model load and eight
  dedicated parity measurements; failed or excessive runs stay in the record.
  Stop early if remaining errors require unbounded semantics or data outside
  this scope. A runner/packaging fix with no completed scoring is not a model
  remediation round. Preserve any partial receipts and record why they stopped.
- A selection screen is not candidate selection or freeze authorization.
  Only adaptive hybrid can qualify here: accuracy and full-class Macro-F1
  ≥.90, each recall ≥.90, S precision ≥.95, FSR/FCR each <.05. Require no
  technical failures, truncation, scope/eligibility changes or unsupported
  directional decisions; no correct-to-wrong vs V7; no new false S/C vs
  V7 or exact structure; positive net correctness vs V7, matched NLI and
  exact structure; at least one learned correct S and C over structure.
  These are new prospective development gates, not edits to original gates.
  With one hybrid the ranking is eligible/ineligible, not a post-score
  choice among architectures. Structural outcomes can motivate a separate
  engineering fallback proposal, not qualify the structural ablation as
  this hybrid or provide evidence of complementary ML. An ineligible
  candidate is retained as a negative result. No outcome-based tuning on
  prospective selection, no reuse as unseen selection, and no automatic
  retrospective remediation/replay.

## One owner decision: approve, decline, or revise this exact package

The requested authorization applies only to a hash-bound qualifying
development snapshot under the design above. Approval alone does not override
a failed screen. Record this document's SHA-256, the eligible receipt, source,
environment/model/tokenizer hashes, fixture role hashes, adapters, proof,
routing, thresholds/fusion and evaluator/metric contracts before locking a
candidate. Freeze is an offline engineering action, not deployment approval.

1. **RQ1:** authorize one complete transfer replay across the same nine
   Path C v1 rosters (681 entries; Semantic-Hard-60 subset only), fixed archived
   inputs, evidence/citation order, references, denominators and original
   31 gates. Keep references outside inference, seal predictions first and
   compare with unchanged V7 receipts and actual matched NLI and strong
   structure. Record every technical abort; zero automatic retries or further
   replay attempts. Historical rosters remain exposed **evaluation only**,
   not development regression or tuning surfaces. No access to a new
   protected partition or independent-test interpretation.
2. **RQ2:** authorize one same-candidate exact-fork replay on the already
   archived latest 10 and historical 4 forks, only once RQ1 passes the
   applicable gates on that hash. Keep S2 immutable; do not regenerate or
   drop its claims to improve the comparison. Use the existing bounded
   omission inventory and novelty-cap-4 repair path; reverify added
   claims through the frozen verifier with scope checks, actual pinned
   inference and no operational override. Keep source-first references
   out of inference. Record preserved S2 claims, recovered facts, rejected
   repairs, introduced claims, evidence validity, support and failures.
   Compare CFR/UCR/CSA and exact coverage against the unchanged 12 gates.
   No final RQ2 from a different candidate or exploratory replay under
   this authorization. No further retry, candidate change or repair
   optimization from these outcomes.
3. **Reporting:** retain the original 59-gate matrix (31 RQ1, 12 RQ2 and
   16 engineering), including exact operators, undefined values and failed
   or unexecuted entries. Record development screens and model-only runtime
   separately. Neither this proposal nor a positive engineering replay
   establishes Gate A, independent human gold, confirmatory H1/H2, broader
   generalization, system acceptance or deployment readiness.

No protected data, Environment B, RQ3, new acquisition, SIEM, API/dashboard,
live execution or homelab integration is authorized here.
