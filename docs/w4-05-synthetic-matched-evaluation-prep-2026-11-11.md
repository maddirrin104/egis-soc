# W4-05 engineering preparation — synthetic matched scoring, 2026-11-11

## Scope and authority

This adds a **no-write, synthetic-only execution path** in
[`matched_evaluation.py`](../src/egis_soc/development/matched_evaluation.py).
It does not admit PDS-01, create a research evaluation population, approve
D-032, or close W4-05. The approved [research protocol](research-protocol.md)
controls the eventual RQ1 population and metrics; [D-031 and D-032](context/DECISION_LOG.md)
remain development-only authorization and a proposed fusion policy,
respectively. The existing [W4-03 result](w4-03-matched-synthetic-diagnostic-2026-11-08.md)
and its pinned fixture/manifest are unchanged.

## Interface and safeguards

`run_synthetic_matched` accepts fixed, ordered `(VerifierInput, authored answer)`
cases. `VerifierInput` itself accepts only synthetic train evidence, verifies
incident/tenant scope, and excludes gold-bearing fields. The authored answer
does not enter `SyntheticV3Verifier.compare`. One call produces the paired V2
and V3 results, using the same NLI scores, model revision, evidence ordering,
and serialization. A mismatch in request identity or shared NLI output fails
closed. Every pair has a SHA-256 of its ordered input record.

Timeouts, backend exceptions, missing arm outputs, and malformed arm outputs
retain the attempted pair with predicted Insufficient, `review_required=true`,
and a separate failure tag. An error message is not copied into the report.
This is an **engineering fallback**, not an approved timeout/retry policy or
final-run wrapper. A future evaluation executor must lock those operational
choices and reject a full confirmatory RQ1 claim when any arm fails, as the
protocol requires.

`score_matched` computes a pooled three-class confusion matrix, per-class
TP/FP/FN and F1, Macro-F1, Supported Precision/Recall, proposed-denominator
False Support Rate with C→S and I→S counts, review/failure rates, error counts,
per-incident attempt/review/failure counts, case-level decision traces, and
rule evaluability/contradiction counts. Zero denominators return `None`
(`NA`) with counts retained; routed and failed pairs stay in the fixed
denominator. False rule triggers remain `NA` until independent adjudication.
The report says `DESCRIPTIVE_NOT_CONFIRMATORY` and
`PROPOSED_AWAITING_PRETEST_APPROVAL` for the FSR denominator. The older W3
synthetic benchmark's zero-filled class metrics are **not** used for this
protocol-shaped W4 interface.

The scorer is pure arithmetic over `MatchedRow` records. A future human-gold
manifest adapter can reuse it after separate source rights, fixed draft-pair
manifest, lineage, independent annotation, blinding, model/configuration,
metric and test-access gates. `MatchedRow` provenance validation rejects
`AI_REVIEWED_DEV`; constructing a row or calling the scorer does not itself
prove human review or grant access. The current execution adapter remains
synthetic-only because the W4 verifier contract has no authorized real input.

## Existing synthetic finding and rule coverage

The saved W4-03 ten-case check still reports V0 0 errors, V2 4 errors and V3
5 Supported→Insufficient errors with V3 review on 10/10. V3's four
confidence-gated and one truncated Supported cases reflect the current
conservative, **uncalibrated** D-032 defaults. The two direct refutations also
route to review because of low confidence or V2 disagreement; unresolved
records route to Insufficient. On those authored examples there is no observed
false V0 rule trigger. This does not establish real free-form rule coverage.

The existing V0 grammar handles one explicit record with `event`, `actor`,
`host`, UTC time and `outcome`. It abstains on missing/conflicting evidence,
case-only identity changes and unsupported prose. It does not implement
source-specific Event ID semantics, account/IP relation rules, multi-event
ordering or inferred-outcome ontology. Adding those requires a versioned
rule specification and suitable independently reviewed development evidence;
the synthetic fixture is already exposed and is not a calibration set.

## Verification and open gates

- Focused W4 tests: `PYTHONPATH=src;scripts .venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_w4_*.py' -q`.
- Saved W4-03 check: `PYTHONPATH=src;scripts .venv/Scripts/python.exe -B scripts/w4_synthetic_diagnostic.py --check`.
- Full offline suite: `PYTHONPATH=src;scripts .venv/Scripts/python.exe -B -m unittest discover -s tests -q`.
- Historical W2 development checkpoint is immutable; its `--check` currently
  fails from a pinned older Git HEAD, while the pinned code hashes match.

W4-05 real pilot comparison and original M2 remain **BLOCKED / NOT MET**.
Required gates include source-specific D-020 activation, accepted REAL/W1
incident scope and lineage, actual human-reviewed S/C/I, separate PDS-01
V0/V3 authorization if that cohort is used, and an approved pre-test RQ1
configuration/metric lock. Held-out test/OOD/B remain sealed. W5 may begin
synthetic contract work while these research gates remain open.

## 2026-11-21 synthetic archive continuation

The existing pure [matched evaluator](../src/egis_soc/development/matched_evaluation.py) now has a create-only [archive CLI](../scripts/w4_synthetic_matched.py), [focused archive tests](../tests/test_w4_synthetic_matched_archive.py), and [v1 result](../experiments/w4_05_synthetic_matched_v1/). Manifest SHA-256: `809fd7239a7f7d77f97cf1478ddd4ae32f3565a3066727b6e0f8e856d55638e3`. The archive contains `input-manifest.json`, `config.json`, `result.json`, `report.md`, and `manifest.json`; the checker verifies the exact file set, current code/fixture and W4-03 source pins, file bytes and deterministic replay. Tests reject mutated result bytes, even with a recomputed self-consistent result hash, an extra file, unapproved test partition and changed W4-03 source pin. Authored answers are absent from the verifier input manifest.

The backend replays **pinned W4-03 V2 probabilities** from the existing synthetic result; it does not load or execute the NLI model again. `config.json` names the pinned model/revision and uncalibrated policy, records `model_executed_in_this_run=false`, `seed=null`, `rng_used=false`, source hashes and one shared V2 score call per pair. This is deterministic synthetic engineering, not a new model benchmark or a source of independent gold. The ten case V2/V3 predictions match W4-03; V2 had four authored-case errors, V3 five Supported→Insufficient errors and 10/10 review routing. Negative results and `NA` denominator behavior remain visible. D-032 thresholds are unchanged.

Reproduce from the repository root with the configured virtual environment and `PYTHONPATH=src;scripts`:

```powershell
$env:PYTHONPATH='src;scripts'
& '.venv/Scripts/python.exe' -B -m unittest discover -s tests -p 'test_w4_*.py' -q
& '.venv/Scripts/python.exe' -B scripts/w4_synthetic_matched.py --check
```

The no-argument CLI creates `experiments/w4_05_synthetic_matched_v1/` only when it does not exist; it never overwrites the saved archive. Focused W4 tests **28/28 PASS**; create and `--check` each returned exit 0. W4-05 **synthetic matched-evaluation implementation is DONE** for this scoped engineering acceptance; the formal real pilot/M2 row remains blocked by the separate gates above.
