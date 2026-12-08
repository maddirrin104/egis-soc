# Operational pre-deployment quality protocol v1

Engineering acceptance only, declared before new runs in this session. Not a
change to the confirmatory RQ1–RQ3 protocol, thresholds or frozen populations.
Original Phase3-48 is exposed development, NOT_GOLD, and must not be replayed as
fresh validation. No optimization is selected on that cohort or Blind10.

## Gates (unchanged after observing new results)

| Gate | Required | Preferred |
|---|---:|---:|
| Three-class macro-F1 | >= .80 | >= .85 |
| Supported precision | >= .95 | >= .98 |
| Supported recall | >= .80 | >= .90 |
| Contradicted / Insufficient recall, each | >= .80 | — |
| False support / all reference C+I | <= .05 | <= .02 |
| False contradiction / all reference S+I | <= .10 | <= .05 |
| Citation ID validity | 1.00 | — |
| Cross-incident/tenant violations | 0 | — |
| Critical false-support observations | 0 | — |
| CFR / UCR / CSA | >= .85 / <= .05 / >= .95 | — |
| Gold omission rate / repair iterations | <= .15 / <= 2 | — |
| Newly introduced critical unsupported claims | 0 | — |
| End-to-end p50 / p95 | <= 60s / <= 120s | — |
| Peak combined application/model runtime RAM | <= 12 GiB | — |
| Crashes / invalid schemas / scope violations in pilot | 0 / 0 / 0 | — |

Class order S/C/I. Per-class precision/recall/F1, 3x3 matrix, all failure counts
and integer numerators/denominators are mandatory. Prediction failure remains in
the enrolled denominator, represented by an explicit FAILED prediction (zero
true positives, no relabel to I); do not silently drop it. Unobserved classes
have recall NA, not 1. ID validity is not semantic citation support.

Wilson 95% intervals may describe per-pair observed proportions, with explicit
within-incident dependence caveat; they are not generalization guarantees.
Incident-cluster uncertainty needs enough incidents; do not present one lineage
as independent environments. No target adjustment, class balancing, synthesized
negatives or favorable case exclusions after prediction.

## Populations and order

1. **Runtime smoke:** authored native normalized fixture, real Qwen4B + ModernBERT;
   additionally an admitted PDS-01 incident when source gates pass. NOT accuracy
   evidence. Source hash, exact configuration, stage latency, errors and combined
   memory sample recorded. Max one in-flight run; batch=1; 8 Torch threads.
2. **Fresh development feasibility batch:** ten already admitted PDS01 incidents
   S01/S02/S03/S05/S06/S07/S08/S10/S11/S12 in that order; same BM25 query and top3
   incident-scoped evidence; one independent generator call each, up to6 naturally
   occurring claims. At most60 pairs, not a promised minimum. No negative synthesis
   or class quota. Zero claims and failures remain in incident accounting. Fresh
   claims on previously exposed sources are NOT fresh independent validation.
3. **Human review:** first inspect the source-only worksheet and independently
   annotate critical facts. Then label every generated claim S/C/I with reviewer,
   rationale, exact source spans, criticality, atomicity and citation support.
   References must be finalized and hashed before scoring. No predictions, rules
   or AI reference labels in the reviewer packet. Actual human judgments only.
4. **Fair component scoring (pending human references):** rules, ModernBERT-only,
   V5 share each original claim and exact cited set. Modern/V5 use identical
   checkpoint2048, compact serialization, context cap and native argmax/abstention;
   no threshold fitting. Rules may inspect provenance; disclose capability vs
   equal-information strata and opaque-ID visibility, never claim equal information
   from pointer-free classification alone. Stratify direct fields, multi-evidence,
   time, entities, contradiction, insufficiency, outcomes and pointer-free semantics
   as naturally observed; missing strata remain NOT COVERED.
5. **Calibration:** no fit/check cohort exists. No fitted thresholds/confidence
   calibration or automatic acceptance. A separate candidate may be proposed only
   from genuinely separate authorized development evidence, then frozen before an
   unexposed operational validation cohort. No V6 without evidence.
6. **Frozen operational validation:** not yet supplied or enrolled. Obtain fresh
   authorized incident sources and blind human references; 60–100 pairs is a solo
   feasibility target, not power certification. Distinct from (2), calibration and
   independent scientific test. No source or annotation fabrication.

## Matched summarization

Operational S2-v1 and S3-v1 fork from one generated draft, fixed retrieval, selected
verifier and evidence. S2 retains predicted-supported candidates for analyst review;
S3 may add up to two source-exact candidate facts and re-verifies each addition.
This is a separately versioned engineering pipeline, not a rerun/renaming of frozen
historical S2/S3. An operational candidate inventory is never evaluation gold.
Human source-first fact inventory and independent claim/citation assessments are
required for CFR/UCR/CSA/omission; absent these, metrics are NA. Empty reports do
not earn perfect safety/completeness. Atomicity remains explicitly unreviewed until
human annotation; native generation schema does not certify atomicity.

## Workload, timing and memory

Configured Qwen4B digest and native2048 ModernBERT revision are in the runtime
config and existing V5 candidate lock. Batch/concurrency=1, retrieval<=3 events,
generation<=6 claims, repairs<=2, Qwen context4096/output768, model timeout180s.
No model-error retry or mock substitution. A 180s transport deadline is not a
120s p95 success. Report actual single-run durations; do not estimate pilot p95
from one observation. Engineering smoke may be cold; record model-load separately.

Smoke measurement: 50ms summed process working-set/RSS samples for worker plus
descendants and all local Ollama-named roots **plus their runner descendants**,
per PID deduplicated; model files,
OS cache, Splunk VM, Streamlit/API sibling processes excluded. Record baseline,
sample count, observed PID set, polling errors, and observed peak. This partial
boundary cannot PASS the combined *deployed* application/model RAM gate. Controlled
pilot must include FastAPI, Streamlit and model processes for >=20 predeclared
incident runs (one-at-a-time; no accuracy/power claim from n20); cold/warm strata and
all attempts retained, empirical quantiles method specified as linear interpolation.

## Live integration prerequisites

Owner authorizes host, alert identity, UTC boundary, indexes/sourcetypes and use/
retention. Trusted TLS CA and least-privilege token stay private. Read-only network/
TLS preflight is authorized by the current task; no server/index/rule/network
changes. Existing adapter covers only XmlWinEventLog 4624/4625/1; returned search
rows are NOT admitted canonical evidence. Live normalization/identity/source gate
must be implemented and tested for the actual scoped export before live inference.
No attack simulation, no new infrastructure, no exposed non-loopback application.
Only after applicable quality and runtime gates pass, perform controlled live E2E.
Automatic admission remains disabled; analyst reviews the final report.
