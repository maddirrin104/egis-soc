# D-050 — Phase 4 validation design (PROPOSED, not protocol adoption)

The owner authorizes freezing/auditing V5, annotation assistance, diagnostics and
an additive runner adapter. The following population, analysis and calibration
choices remain **PROPOSED** until the owner approves a concrete version and its
data. No original protocol, metric, threshold, split or historical label changes.

## 1. Reference and exposure tiers

| Population | Permitted use | Not permitted |
|---|---|---|
| Existing blind10 (archived V4 items) | Source-first owner-reviewed development; validate actual attributed judgments | Independent gold, Phase3-48 coverage or sufficient V5 validation |
| Phase3-48 after genuine source-first human review | Correct a separately versioned development reference, record disagreements/exposure | Reclassify selection data as independent evaluation; overwrite historical references |
| New PDS01_ALL incidents/claims | Within-lineage development only, even when exact IDs/text are new | Independent validation by claim novelty alone |
| Fresh, admitted, unexposed A runs/templates | Candidate calibration OR evaluation, mutually exclusive at run/template/lineage level | Selection/tuning on the evaluation subset |
| Qualified B | Reserved external evaluation after all gates | Model development, policy selection, calibration or threshold selection |

Source-first independent annotation means independently produced judgments with
reviewer identity, relevant exposure disclosure, decisive spans, reasons and UTC.
Independent gold additionally needs source/collection independence, separately
assigned blinded annotators, disagreement/adjudication records, source rights,
immutable reference/version pins and sealed custody. Merely renaming the owner's
review or using two agents is not independent annotation/gold. Critical facts must
be annotated independently of generated summaries if RQ2 is later evaluated.

For a fresh population: select triaged incident bundles without verifier scores;
document upstream run/operator/template/sensor/tenant boundaries; audit exact and
near duplicates and shared ancestors against *all* exposed development cohorts;
lock the claim-construction rules before predictions. Keep every eligible claim,
including missing/conflicting evidence and failures. Do not force a favorable
class mixture. Report class/incident/run/template counts and class-absent metrics.
Use incident-level paired intervals, not correlated claims as independent units.
No fresh human-reviewed population is presently supplied or approved.

## 2. Equal-information comparisons without changing frozen V5

The archived 16 pointer-bearing claims include exact evidence/source bindings
that HF original/compact premises omit; rules see sidecars. A shared underlying
event bundle alone does **not** establish equal model-visible information.

Two separately labelled analyses are proposed:

1. **Frozen capability table:** whole locked denominator, original claims,
   original per-arm serializers and policies. Report pointer-bearing and
   pointer-free strata. Structured/source-binding proofs count as capability,
   not evidence of semantic-reasoning improvement. The additive adapter supports
   this route only; it explicitly marks unequal information access.
2. **Matched semantic primary (pending source review/method lock):** an unexposed
   population whose asserted identity, entity, time, relation and source
   information is genuinely visible to each relevant semantic arm. Eligibility
   is independently source-reviewed *before* predictions, not selected by model
   accuracy. Pointer-free is necessary for opaque-binding control but is **not
   sufficient**: baseline original serialization also omits top-level time/host
   metadata. Check every required field/span against each actual premise and
   tokenizer retention. Cases failing this visibility audit stay in the
   capability table and a prespecified visibility stratum, never silently drop.

A fully binding-visible premise for all arms would require a separately named
representation treatment and approved method delta, **not frozen V5**. Do not
modify V5's claim text, model mapping, input serialization or fusion to obtain
that treatment. No representation treatment is implemented or evaluated here.
The adapter cannot certify the matched semantic primary from a pointer regex.

Preassign multi-label strata (with source rationale): structured field
verification; exact source binding; natural-language semantic claims; temporal
relationships; multi-event reasoning; negation; missing evidence; conflicting
evidence. Stratum totals may overlap; do not sum them as disjoint populations.
Keep pointer-bearing and pointer-free as a separate exhaustive partition. Keep
token-length and complete-premise visibility flags separately. A category's name
is not a claim-support label and must not be assigned from predictions.

Matched arms requested: V2 historical, ModernBERT-2048 compact semantic-only,
NCARules-only, **original** V3 (not RemediatedVerifier), V4-AAH, frozen V5-SEH,
V5 without rules, without semantic, without applicability. Original RQ1 remains
V3 versus V2 with the same DistilRoBERTa/evidence/thresholds; V5 versus V2 changes
multiple components and is not that primary causal contrast. Modern semantic
versus frozen V5 is also confounded by sidecar proofs on pointer-bearing cases.

Full outputs: 3-class Macro-F1/per-class P/R/F1/confusion; Supported recall;
false support over reference-not-S; false contradiction over reference-not-C;
prediction coverage, abstention, applicability, fallback, review, latency and
memory, with explicit denominators/NA for unavailable observations. Separate
historical routing from the mandatory-review overlay. Retain abstained outputs
in classification denominators. Do not infer operational abstention from an
Insufficient verdict. No winner is required.

## 3. Contradiction-grounding research — design only

Require an inspectable candidate counter-evidence witness tied to the same
entity/event, asserted relation, scope and time; preserve the original source
span and explain the incompatible proposition. Missing fields, different
entities, unrelated records, shared parents and absent causal links alone do
not establish contradiction. Timestamps can refute *explicitly bound* temporal
claims if clock/identity semantics are sound; they cannot casually refute a
different claim about a process's entire lifetime.

Proposed future experiment: on separately approved development/calibration data,
test whether a review-only grounding requirement reduces false contradictions
without losing real contradiction recall or increasing false supports. Preserve
the no-witness semantic hypothesis separately from abstention/review. Do not
reinterpret an unvalidated absence-of-witness heuristic as correct Insufficient.
Before any implementation: freeze witness schema, acceptance rules, endpoints,
failure handling and fresh independent evaluation assignment. Implement only as
an additive candidate if approved; frozen V5 remains unchanged. The eight exposed
errors may motivate this hypothesis, not select parameters or measure efficacy.

## 4. Calibration proposal and minimum planning requirements

No approved population exists; **no calibrator fit or threshold selected**.
Pretrained NLI softmax and rule proofs are not calibrated correctness probabilities.
V5 exposes a verdict/route, not a native three-class hybrid probability vector.
Do not assign a rule proof confidence 1 or substitute semantic confidence after
a rule override. Calibrating the semantic backend alone does not calibrate V5.

Proposed separation: model/policy development → approved calibration-fit A →
separate A threshold-selection/verification → untouched A/B evaluation.
Separate by run/template/lineage, not random claim rows. B is never a calibration
source. An A-only operating policy and its abstention/review semantics must be
approved and frozen before any B access; review-only/no-fit must be explicitly
accepted in a calibration gate if used, never silently treated as calibrated.

Planning floor (proposal, **not** a proof of statistical adequacy): at least 300
source-reviewed calibration-fit claims, at least 50 in each class, spread across
at least 30 independent incident/run units; separately collected threshold-check
data with at least the same class/unit coverage. First audit grouping and class
balance; if independence/power is insufficient, restrict the result to exploratory
calibration or gather more data. Ten owner judgments or 48 selection claims do
not meet this proposal. Require a prospective power/precision review before
adopting any actual sample size or automatic-admission safety target.

Start with one predeclared low-capacity semantic temperature calibrator (fit NLL
on approved fit data only). Any route-aware V5 correctness calibrator needs its
own reviewed target, inputs, fit population and sample-size analysis before use;
there is no automatic extension from temperature scaling. Keep calibration
assessment separate from fitting and operating-point choice.

| Endpoint | Proposed definition / display |
|---|---|
| ECE | Top-label correctness ECE, 10 fixed equal-width bins; disclose counts/empty bins and sensitivity, not a guarantee of calibration |
| Brier | Mean sum over S/C/I of `(q_k - 1[y=k])²` (range 0–2), only when a genuine three-class forecast exists; otherwise NA for V5 |
| Reliability diagram | Bin mean confidence vs observed accuracy, counts and incident-bootstrap uncertainty; no fictitious plot before data |
| Risk-coverage | Error fraction among nonabstained selections at coverage k/N; ties handled as complete groups, no truth-based sorting |
| Selective risk | Errors among selected / selected; NA at coverage zero; class-S acceptance risk reported separately |
| False support by coverage | Predicted-S and ref-not-S numerator; both full ref-not-S denominator and selected ref-not-S denominator, each explicitly named |
| Automatic support risk | Wrong automatic Supported / automatic Supported, distinct from the above false-support rate |

Report A and B calibration error after the frozen A policy without refitting B;
use incident-cluster uncertainty. A zero-error observation is not zero risk.
For illustration only, 0 errors among 299 **independent** trials gives a one-sided
95% binomial upper bound `1 - 0.05^(1/299) ≈ 0.00997`; 299 correlated claims do not
justify that bound. The owner must choose the acceptable risk, confidence and
effective-unit requirement before safety testing. This is not a new approved
threshold or an assertion that 300 claims enable automatic admission.

Always distinguish semantic verdict, uncertainty, abstention, mandatory analyst
review and automatic admission. Automatic admission remains **disabled**, even
if a future descriptive calibration plot appears favorable, until separate
safety evidence and explicit approval exist.

## 5. A/B admission and bounded alternative

Reuse the [existing qualification checklist](../datasets/v4-phase2-ood-runner-readiness-2026-12-03.md).
After actual D-047 acquisition and separately authorized private inspection:
document operator/original run/config ancestry; incident/tenant/time boundaries;
actual telemetry/sensor/schema shift; exact/near overlap; rights/privacy;
source-first independent annotations/adjudication; independent unused A test;
split/config/method/calibration locks and separate custodian release. No payload
inspection or new metadata screening is performed in this preparation.

Existing E-OOD-01 remains PROPOSED. Before approval it must identify actual admitted
populations, comparison construction, reference provenance and bounded outputs.
Owner-reviewed exploratory references never become independent gold. If compatible
A/B populations or independent A cannot be established, do not report an RQ3 drop;
for incompatible construction, drop/robustness advantage = NA. A smaller performance
drop is not high robustness when absolute B performance is poor.
