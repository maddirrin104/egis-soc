# W2-09 synthetic development lineage audit

**Status:** bounded technical implementation on generated synthetic fixtures only. W2-09 is **not** accepted for real pilot data or final evaluation. The W1-07 framework was accepted for W1 design/prototype scope under D-012; the operational choices in [policy §13](../split-freeze-policy.md) remain pending owner review. This module does not change the approved [protocol](../research-protocol.md), [W1-03 schemas](../../src/egis_soc/schemas.py), metrics, gold, source roles or final-test gates.

## Gap assessment and reused controls

| W2-09 criterion | Existing W1-07 control | Added W2 synthetic behavior / remaining limit |
| --- | --- | --- |
| Original incident and parent/descendant ancestry | Frozen `LineageRecord`, explicit parent IDs, cycle/scope checks | [Development adapter](../../src/egis_soc/development_lineage.py) revalidates a W2-04 synthetic incident, binds each event record to its accepted W2-03 ID, source-event key and snapshot SHA-256, then uses the W1 graph. Reviewer-supplied original keys remain assertions. |
| Collection, run and concrete template | Exact namespaced `GroupKey` fields and reviewed links; broad scenario family creates no edge | The adapter compares the root collection key with the registered synthetic collection. Run and concrete-template keys must be supplied by the synthetic reviewer; code does not infer them from a broad label or authenticate their real-world meaning. Missing required keys quarantine the component. |
| Connected components and partition inheritance | `LineageGraph` joins exact originals, run/template/collection/source-event identities, parents and reviewed links; `assign_components` proposes one partition per component | Descendants follow the component's proposed partition. A mutation request is allowed only for an unblocked train parent; the W2-11 mutation generator is still absent. |
| Cross-partition contamination and duplicates | `audit_leakage` checks exact and candidate overlap, including source-event and snapshot hashes | A newly linked component with conflicting prior active assignments, changed prior assignment, material cross-partition overlap or unresolved within-partition duplicate withholds the proposed manifest and training/mutation release. The dated log records reason categories. No automatic dispute resolution is claimed. |
| Unknown lineage, B and sealed gold | Missing provenance quarantines; mixed A/B lineage quarantines; development role cannot read held-out/gold | This adapter accepts only `SYN-` A pilots and synthetic proposed policy inputs, rejects unbound incidents/events and `gold_fact` descendants, and never opens B or gold. A renamed A perturbation remains with A; it cannot establish independent B. |
| Reproducibility and audit | Deterministic W1 graph, proposed assignment, leakage report and `Manifest.proposed` | The adapter saves an ID-free UTC-dated JSON audit by exclusive create and SHA-256; identical reruns reuse identical bytes, while a changed existing file fails closed. The proposed manifest stays in memory and is withheld on blocked audits. No W7 freeze call occurs. |

The synthetic input must supply the currently replay-verifiable W2-03 policy-bound event, a W2-04 validated bundle, a root lineage record, exact event lineage records, explicit reviewed links if any, and a caller-chosen **synthetic proposed** assignment/audit policy. The adapter does not choose a real seed, thresholds, template equivalence, B source or allocation. W2-03 evidence identity and raw snapshots are not rewritten. Its `train_artifact_ids` and `require_train_mutation` methods refuse a blocked proposal, recheck the graph digest and replay accepted pilot evidence before release; a later source revocation or snapshot change invalidates the earlier audit for development use.

## Observed privacy-safe audit excerpt

Generated from one temporary synthetic Windows event on 2026-10-22; this is a test fixture result, not a pilot count or research finding. The saved JSON also includes SHA-256 digests of the graph, plan, overlap report and proposed manifest, but no incident/evidence IDs or raw content.

```json
{
  "version": "synthetic-w2-09-audit-v1",
  "recorded_at_utc": "2026-10-22T00:00:00+00:00",
  "state_counts": {"train": 1, "validation": 0, "heldout_a": 0, "heldout_b": 0, "reserved": 0, "quarantine": 0},
  "finding_count": 0,
  "blocked_reasons": [],
  "final_evaluation_frozen": false
}
```

## Validation and remaining gates

Run focused synthetic tests with `PYTHONPATH=src` and `PYTHONDONTWRITEBYTECODE=1`:

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_development_lineage.py -q
```

The [new tests](../../tests/test_development_lineage.py) verify accepted evidence binding, parent inheritance, exact run/template/collection grouping, separable independent components, prior-partition conflicts, missing-lineage quarantine, duplicate hash detection, B perturbation rejection, train-only mutation gating, repeatable manifests/logs, stored and in-memory tamper rejection, post-audit source revocation, and gold/held-out denial. Existing [W1-07 tests](../../tests/test_split_freeze.py) and F/N regressions still cover the underlying prototype.

Real W2-09 acceptance still needs a reviewed source/incident/run/template inventory for authorized pilots, operational append-only lineage and audit custody, authenticated reviewer dispositions, approved key/equivalence/allocation/audit policies under §13, actual partition/access controls, and a dated audit over the accepted pilot dataset. O5 D-018 and Environment A development access remain pending. No real or final split, independent Environment B, sealed label use, W7 freeze or empirical result follows from these fixtures.
