# W2-05 synthetic pilot validation and counting — technical report

**Scope:** generated synthetic development fixtures only. The W2-05 task status remains `To Do` for the real pilot dataset. D-017 covers two O5 ZIPs for private research only; D-018 remains proposed. This implementation cannot mark a real pilot qualifying, release Environment A, authenticate a human, read real O5, or execute W7 freeze. [Task board](../context/TASK_BOARD.md), [decision log](../context/DECISION_LOG.md), [approved W1-03 schemas](../../src/egis_soc/schemas.py), [W1-07 framework](../split-freeze-policy.md).

## Gap assessment and reused controls

| Requirement | Existing control | W2-05 addition / remaining limit |
| --- | --- | --- |
| Bundle fields and no gold in inference input | W1-03 `IncidentBundle` schema; W2-04 `ValidatedSyntheticIncident` | Revalidate W1 shape. Missing mandatory metadata fails at schema construction. No W1 contract change. |
| Human-reviewed boundary, alert, UTC chronology | W2-04 checks a structured review assertion, window, ordering and rejects unverifiable nonempty alert IDs | W2-05 reports the assertion separately from independent human approval. Empty alert list is permitted by W1/W2-04 but disclosed. Reviewer identity is not authenticated. |
| Evidence identity, membership, provenance, snapshot, source authorization, tenant/incident scope | W2-03 accepted-index replay and W2-04 scope validator | Re-run the existing validator against the current source/authorization/snapshot. Preserve specific failure codes; a generic replay denial is separately checked against the current authorization gate to distinguish revoked or missing access. No evidence row is copied or re-IDed. |
| Original/run/template/collection lineage and partition/B isolation | W2-09 binding and W1-07 graph, assignment, overlap audit | Check the audited pilot is current, its audit receipt digest agrees with graph/manifest refs, the component is active `train` or `validation`, and no W2-09 block exists. Missing lineage stays in quarantine; cross-partition contamination rejects. Caller-supplied synthetic keys are not human-attested source truth. |
| Duplicate original incident and related bundles | W1-07 components group exact accepted links | Reject **all** submitted bundles with a duplicated original key or incident ID; separate original keys may share one run/template component and remain two technical bundles but one component. Do not group on broad family alone. |
| Dataset counts and reproducible receipt | No W2-05 cohort aggregation existed | Count unique replay-verified evidence references, registered metadata IDs and byte-verified acquired artifacts, unique structural bundles, synthetic technical bundles, original keys and component IDs separately. Emit sorted, ID-free, SHA-256-bound optional exclusive-create manifest. |
| Annotation progress | W2-06 private task/audit store | Optional custodian grant counts only `approved` synthetic fact/pair tasks bound to the same incident snapshot/partition. W2-06 `status()` now verifies exactly one intact approval audit event and the approved row's checksum. W2-05 receives task metadata/status, **not** gold facts or S/C/I labels. Without a grant the verified counts are zero and marked `not_inspected_separate_store`; incomplete tasks do not count. Annotation progress never changes W2-05 bundle qualification. |

## API and acceptance semantics

[pilot_dataset.py](../../src/egis_soc/pilot_dataset.py) exposes `validate_synthetic_pilot(pilot, audit)` and `count_synthetic_pilot_dataset(audit, submissions=..., recorded_at_utc=..., manifest_root=..., annotation=...)`. Inputs are existing W2-09 `SyntheticPilotLineage` and `DevelopmentLineageAudit` objects. It does not accept a raw stream or discover incidents. Each result has the 15 named requirement outcomes, reason codes, evidence ID/raw reference/hash *in memory*, component reference, proposed partition, current synthetic source authorization status and these separate states:

- `structurally_invalid`: W1 bundle schema fails.
- `pending_source_authorization`: trusted authorization head missing.
- `pending_human_review`: review assertion missing or lineage quarantined.
- `rejected`: evidence, scope, authorization, duplicate, audit or partition check fails.
- `synthetic_technical_passed`: all technical gates pass, while independent human approval remains pending.

Every result has `fully_qualifying_real_pilot=false`. The `human_approved_qualifying_pilot_count` and `w2_05_milestone_count` remain **zero** by construction; neither a synthetic review string nor a W2-06 synthetic approval is real pilot authorization. W2-05 milestone counting of real bundles needs separately authenticated human, source and custody controls before a different, approved implementation can increase that number. Structurally valid, synthetic technical and human-approved counts are deliberately distinct.

Reason codes include W2-04's `unknown_evidence_id`, `tenant_scope_mismatch`, `incident_scope_mismatch`, `timeline_not_chronological`, `event_outside_window`, `unverifiable_alert_references` and `source_authorization_missing`; W2-05 adds `invalid_bundle_schema`, `scope_review_required`, `reviewed_incident_changed`, `source_authorization_denied`, `lineage_audit_invalid`, `lineage_not_in_audit`, `lineage_quarantine`, `duplicate_incident_identity`, `duplicate_original_incident`, `cross_partition_contamination`, `lineage_overlap_unresolved`, and `reserved_or_heldout_partition`. When a preceding gate fails, later gate outcomes remain `not_checked`, not falsely passed.

## Count definitions

| Field | Exact synthetic interpretation |
| --- | --- |
| `metadata_candidate_count` | Distinct `SYN-*` source records in current manifests referenced by audited pilots; this is not the public OTRF catalog count. |
| `acquired_artifact_count` | Distinct upstream artifact URL/hash pairs in `acquired_verified` source records after current byte/right-evidence verification. |
| `canonical_accepted_event_count` | Distinct accepted evidence IDs referenced by submitted bundles that pass current W2-04 replay; not the whole store's row count. |
| `candidate_incident_count` | Number of submitted candidates, including invalid or repeated submissions. |
| `structurally_valid_bundle_count` | Distinct W1-valid incident IDs, independent of later evidence/lineage failure. |
| `synthetic_technical_passed_bundle_count` | Distinct submitted bundles passing all technical gates; not a real milestone. |
| `human_approved_qualifying_pilot_count`, `w2_05_milestone_count` | Always `0` for this synthetic-only API. |
| `distinct_original_incident_count` | Distinct *synthetic asserted* original keys among technical passes; duplicate originals are rejected from this numerator. |
| `distinct_lineage_component_count` | Distinct W2-09 component IDs among technical passes. Several bundles may belong to one component. |
| `completed_critical_fact_annotation_count`, `completed_sci_annotation_count` | Number of distinct approved synthetic W2-06 fact/pair tasks checked with a custodian grant and exact pilot snapshot. Missing access reports `0` with `not_inspected_separate_store`; this is not an assertion that no private tasks exist. |
| `w2_05_minimum_target`, `w2_05_remaining_to_minimum`, `synthetic_scenario_family_count` | The unchanged W2-05 target is 10, so the real shortfall remains 10. Family variety is reported only for technical synthetic passes; it cannot establish availability of more than one real family. |

## Privacy-safe manifest example

The emitted fixture receipt is checked by [test_pilot_dataset.py](../../tests/test_pilot_dataset.py): reruns at the same UTC time produce the same bytes/path and one file. It contains counts, state/reason aggregates and SHA-256 refs, without incident/evidence IDs, source text, claims or labels. The following is an **excerpt actually emitted** from the one-valid-fixture case; the full canonical JSON SHA-256 was `c0e3d7e497061b0337db77238740f216567e1251da61007ff15841210ddfef21`. These hashes identify temporary synthetic fixture state, not O5 data:

```json
{
  "version": "synthetic-w2-05-cohort-v1",
  "recorded_at_utc": "2026-10-23T00:00:00+00:00",
  "lineage_audit_sha256": "74a8f6384801ba4806c4604afb14dd7a56a8a16b0c0490665a14776ee3311e18",
  "counts": {
    "metadata_candidate_count": 1,
    "acquired_artifact_count": 1,
    "canonical_accepted_event_count": 1,
    "candidate_incident_count": 1,
    "structurally_valid_bundle_count": 1,
    "synthetic_technical_passed_bundle_count": 1,
    "human_approved_qualifying_pilot_count": 0,
    "distinct_original_incident_count": 1,
    "distinct_lineage_component_count": 1,
    "completed_critical_fact_annotation_count": 0,
    "completed_sci_annotation_count": 0,
    "annotation_count_status": "not_inspected_separate_store",
    "w2_05_milestone_count": 0,
    "w2_05_minimum_target": 10,
    "w2_05_remaining_to_minimum": 10,
    "synthetic_scenario_family_count": 1
  },
  "status_counts": {"synthetic_technical_passed": 1},
  "reason_counts": {"human_approval_unavailable_for_synthetic": 1},
  "real_pilot_approved": false,
  "final_evaluation_frozen": false
}
```

The full saved JSON also includes `source_manifest_sha256s`, `lineage_graph_sha256`, `proposed_split_manifest_sha256`, and `reason_counts`. Its SHA-256 in the filename binds the exact canonical bytes. No manifest is written if artifact verification or annotation binding fails. No source, evidence or gold content is embedded.

## Validation and outstanding real gates

Focused [W2-05 tests](../../tests/test_pilot_dataset.py) exercise the policy-bound evidence path through W2-04 and W2-09, repeated runs, two distinct originals sharing one run/component, duplicate original and repeated submission, missing metadata, unknown/cross-scope evidence, changed snapshot/provenance, bad time/review/alert, B environment, quarantine/cross-partition, missing/revoked source authorization, audit/artifact tampering, pending annotation and approved synthetic fact/pair counts. Existing W2-03/W2-04/W2-09 and W2-06 suites remain the lower-level gates. Test results are recorded in the handoff after execution.

**Real W2-05 remains unaccepted:** no approved D-018 A-use, real evidence ID policy or custody, authenticated reviewer and incident boundary, verified original collection/run/template, source-specific rights, B independence disposition, 10 qualifying real bundles or W2-07/08 independent real annotation. O5's two ZIPs and format rows must not be counted as incidents. The §13 operational W1-07 decisions remain pending. [O5 diagnostic](w2-01-o5-private-format-smoke-2026-10-22.md), [identity proposal](w2-03-identity-policy-proposal.md), [split policy](../split-freeze-policy.md), [OTRF cohort review](w2-otrf-pilot-cohort-plan-2026-10-22.md).
