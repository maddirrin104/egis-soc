# W2-04 synthetic incident and tenant scope validation

**Status:** bounded synthetic-only implementation; W2-04 is **IN_PROGRESS**. This validator checks references for a caller-supplied, already-triaged candidate. It does not detect an incident, authenticate a reviewer, confirm an attack, build a real O5 pilot, generate gold, assign splits or train a model. Real O5 remains outside Environment A development; [D-018](../context/DECISION_LOG.md) remains PROPOSED.

## W1 contract and internal lifecycle

The approved [`IncidentBundle`](../../src/egis_soc/schemas.py) has `incident_id`, `tenant_id`, `environment_id`, `source_dataset`, `scenario_family`, `alert_ids` and `evidence_ids`. It has **no** time-window or review-state fields. The [W2-04 validator](../../src/egis_soc/incident_scope.py) therefore uses sidecars:

1. `UnverifiedIncidentCandidate` holds caller-asserted W1 identity/reference fields and an inclusive UTC start/end window. It is **not** a confirmed security incident.
2. `review_scope(candidate, review)` records a separately supplied `ScopeReview` with reviewer ID, UTC time, reason and evidence references, producing `ScopeReviewedCandidate`. The function never creates a reviewer identity or signature; the review is a synthetic assertion whose human authenticity remains external.
3. `SyntheticIncidentScopeValidator.validate(reviewed, source_access=...)` verifies each evidence ID through its own [W2-03 store](../../src/egis_soc/evidence_store.py) path. Legacy synthetic IDs retain the original `evidence` table verification. Policy-bound `SYN-EV1-` IDs remain in the separate `synthetic_accepted_events` table and use its authoritative [replay lookup](../../src/egis_soc/accepted_evidence.py) with the current source manifest, exact snapshot and a caller-supplied trusted authorization head. The validator never copies an accepted row into the legacy table. It then constructs an unchanged W1 `IncidentBundle` plus a `ValidatedSyntheticIncident` sidecar holding the verified timeline/window/review. A passing result means **synthetic scope and byte integrity passed**, not that a real security incident or its critical facts were human confirmed.

No W1 schema was changed. W1 `IncidentBundle` forbids extra gold fields; the validator supplies only its approved fields. The internal validator rejects a second use of the same incident ID **within that validator instance**. Durable, cross-process identity reservation remains an operational decision.

## Scope, time and provenance checks

- Evidence IDs must be unique, nonblank, present in their matching W2-03 index and no more than 1,000 per candidate. An unknown ID is rejected; a legacy ID with only a scoped quarantine attempt is `quarantined_evidence`. A policy-bound ID with no accepted row is never promoted from an attempt record. A later failed attempt against an already accepted ID does not by itself replace or invalidate the accepted snapshot; exact bytes are reverified.
- Tenant and incident IDs must match the **persisted** W2-03 index and the returned W1 [`EvidenceEvent`](../../src/egis_soc/schemas.py). Cross-tenant and cross-incident references fail before a bundle is built. The policy-bound path checks the accepted payload checksum before using its source ID, then replays W2-01 authorization, source/member/record binding, parser version and exact raw snapshot. The legacy path retains its prior source-record, artifact and snapshot checks. Missing, tampered or revoked material fails closed.
- Each `SourceAccess` identifies a synthetic manifest/root. The validator loads its unique current private head and predecessor chain, checks the requested head digest, applies the existing synthetic A source gate, and requires the source's `parent_dataset_id` and `scenario_family` to match the candidate. All contributing source records need one explicit `collection_id`. Distinct synthetic sources in that collection can contribute; unrelated collection IDs are rejected. This is source-record metadata consistency, not proof of original upstream event membership.
- Start/end must carry UTC offset zero and `start <= end`. Each verified W1 event timestamp must lie inside the **inclusive** window. Evidence IDs stay in caller-supplied chronological order; ties are allowed and retain their order. The validator does not invent missing events, stages, outcomes or timestamps. One event and absent optional telemetry are permitted.
- Nonempty `alert_ids` are currently rejected as `unverifiable_alert_references` because no approved alert snapshot/index path exists here. Empty alert references are valid under W1. The original W1 bundle field remains available for a later reviewed integration.
- A `zip-sha256:` O5 provisional locator, a key present in the O5 staging table, or a non-string locator object cannot become accepted W1 evidence. A **separately policy-accepted** synthetic O5 Syslog event can be replayed into a bundle; staging alone cannot. Real `O5-JNDI-*` IDs are rejected before manifest/ZIP access by this synthetic validator; B-reserved, O1 metadata-only and unacquired sources fail the existing role/lifecycle gate. The O5 [staging bridge](../../src/egis_soc/o5_binding.py) does not populate W2-03's legacy `evidence` table.

The synthetic source-root, trusted authorization-head digest and review inputs are still caller/custodian assertions; Python cannot authenticate an owner signature, filesystem principal or the truth of an incident. The legacy W2-03 path verifies the registered artifact and exact snapshot, but does not prove that an individual Windows JSONL line appeared inside its registered upstream artifact. The policy-bound path does verify exact source-record membership against its synthetic artifact. Real-source custody, production authorization and durable incident identity require separate approval and controls.

## Tests and next gate

The [W2-04 tests](../../tests/test_incident_scope.py) generate synthetic source manifests, rights files, snapshots and events only. They cover one and multiple source candidates, same-time events, optional missing fields, explicit timezone conversion, window/order failures, cross-scope references, duplicate IDs, source lineage/lifecycle, missing/tampered bytes, fingerprint mismatch, quarantine, provisional O5 references and W1 gold separation.

The [policy-bound integration tests](../../tests/test_accepted_evidence.py) cover accepted Windows and O5 events entering a bundle without legacy-table copying, repeat replay with the same ID, bundle-to-annotation task creation, unknown/cross-scope IDs, tampered payload/snapshot, missing or revoked authorization, and no task/audit insertion after failed revalidation. Existing legacy W2-04 tests remain unchanged.

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_incident_scope.py -q
```

Before any real O5 pilot, the owner and independent reviewer must resolve D-018 and Environment A access, collection/run lineage, privacy, retention and logging; approve source-member-to-evidence identity, tenant/incident boundary and alert references; then conduct a restricted source-specific W2-02/W2-03 smoke test. This synthetic validator alone does not satisfy W2-04's real incident acceptance or W2-05's pilot count.
