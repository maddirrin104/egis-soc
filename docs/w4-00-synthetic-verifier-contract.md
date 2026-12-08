# W4-00 synthetic verifier contract — 2026-11-05

**Scope:** development engineering on authored synthetic, train-partition evidence only. This contract does not authorize PDS-01 V0/V3 use, real pilot scoring, a test/OOD run, or an RQ1 result. W1 schemas, the pinned W3 V2 implementation and protected metric definitions are unchanged.

## Input

`VerifierInput` in [`contract.py`](../src/egis_soc/development/contract.py) holds one caller-asserted atomic claim via the unchanged W3 `NLIPair`, a `DevelopmentData` synthetic train corpus, an ordered tuple of `OrderedEvidence(evidence_id, text, incident_id, tenant_id)`, and emitted citation IDs. `from_synthetic_data` resolves each pair ID inside the exact incident/tenant and derives its text using the same `_passage` representation that V2 joins in order with `\n---\n`. The input snapshots caller-owned event mappings before V2 inference so later caller mutation cannot change the fixed premise. It never reads the W3 fixture's `expected` labels. Atomization remains an author/reviewer judgment; this adapter cannot prove atomicity from prose.

The boundary rejects empty/duplicate pair evidence IDs, duplicate or blank citation IDs, absent evidence, foreign incident/tenant records, altered text or order, gold-bearing evidence fields, non-`NOT_GOLD` pairs, non-synthetic sources and partitions other than synthetic `train`. An unknown emitted citation is represented by an invalid `CitationCheck`; it cannot enlarge the permitted evidence set. Citation validity is separate from claim support and requires review when invalid.

## Output

`VerifierOutput` contains the arm (`V0`, `V2`, `V3`), one S/C/I prediction, a separate boolean `review_required`, an explicit decision reason, citation checks, ordered per-rule traces for V0/V3, and optional pinned NLI scores/model identity for V2/V3. A rule trace names its rule, outcome, reason and in-set evidence IDs. The output validator rejects a fourth label, missing or duplicate rule traces, trace references outside the fixed set, citation-check alteration, invalid citations without review, V0 carrying NLI, and V2/V3 with the wrong NLI model identity or score shape. V2 cannot claim a prediction that disagrees with its NLI argmax. `run_v2` calls the original `DevelopmentV2.predict(data, pair)` and wraps its result; it adds no threshold or rule policy. W4-01 and W4-02 own actual rule and fusion behavior.

## Guardrail check

| Check | Finding |
|---|---|
| V3/V2 matched evidence and checkpoint | **PASS at contract level:** one ordered input is shared; V2 uses the existing pinned interface, and V3 output must name the same model revision. No V3 execution yet. |
| Gold/test/OOD leakage | **PASS in focused tests:** non-synthetic, non-train and gold-bearing inputs are rejected. W3 authored fixture answers are read only by tests, never by the contract. |
| S/C/I semantics and citation separation | **PASS at contract level:** only three predictions; unknown citation is a separate validity warning. Semantic support/refutation rules are **NOT IMPLEMENTED** in W4-00. |
| Independent human gold and real RQ1 comparison | **NOT RUN / UNKNOWN:** no eligible human-reviewed pilot or final-test population is available. Accepted development pilots and original M1 remain 0/10. |

The authored W3 synthetic evaluation incident is adapted to a synthetic train input **only inside tests** to check wiring; its known answers are not passed into verifier inputs or promoted to research gold.
