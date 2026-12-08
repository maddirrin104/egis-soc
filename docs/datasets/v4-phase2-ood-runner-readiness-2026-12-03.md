# Environment B — Phase 2 readiness supplement

**No AIT payload acquired/read; no admission or qualified B.** This extends the [existing metadata dossier](v4-ait-environment-b-qualification-2026-12-03.md) without repeating its completed audit. Exact source/script/owner decision is in the [consolidated action packet](../proposals/d048-phase2-owner-actions-2026-12-03.md).

## Qualification evidence still required

| Dossier surface | Required new artifact / owner-custodian responsibility |
|---|---|
| Original operator/run | Verify named simulation operator and dataset.yml/config/capture linkage, actual run IDs, timestamps/timezones and clock completeness. AIT attribution and catalog dates alone are not a per-run receipt. |
| Collection pipeline/modalities | Inspect bounded ZIP central directory first; then authorized selected config/sensor/host/auth/audit/application/DNS/Suricata members. Verify versions/settings and no-PCAP limitations; execute no bundled code. |
| Incident boundaries | Host/tenant/source membership, UTC intervals, triage anchors and completeness signed off source-first; do not split one simulation's attack steps into independent runs. |
| Lineage graph | PDS upstream run remains unknown; conserve PDS01_ALL. AIT/Kyoushi → russellmitchell simulation → raw members → canonical events → incident/claim descendants is a **proposed** lineage, with unknown shared template/ancestor links reviewed explicitly. Review AIT-ADS/NDS and other descendants, not only exact filenames. |
| Meaningful shift | Confirm actual Linux/application/network schemas and instrumentation versus PDS Sysmon/Attack Range; renaming entities alone is not Environment B. |
| Privacy/rights | Actual member notices/license/PII/secrets/retention and attribution review under private custody; simulated-data description is not clearance. |
| Exact overlap | Custodian computes raw-member hashes, exact canonical event hashes and claim/evidence duplicates versus permitted A fingerprints; retain scoped provenance and disposition. |
| Near overlap | Frozen matching procedure for normalized message/template/event sequences and run/config ancestry; source reviewer adjudicates candidate matches. No thresholds selected using final B accuracy; no B text sent to development. |
| Annotation feasibility | Assess real event linkage and source completeness. Independent source-first S/C/I and critical facts; uncertainty/disagreement/adjudication and reviewer exposure tracked. Native attack-step labels are not claim-support gold. |
| Role/access separation | Name source reviewer, B custodian, annotators and adjudicator. Same local owner/account cannot by declaration establish independent gold or sealed separation. |

States are distinct: **planned reservation → approved private acquisition/quarantine → authorized bounded inspection → source admission → independent qualification → annotation/split/method readiness → approved execution**. Nothing in the new runner advances these states automatically.

## End-to-end runner — implemented, real execution gated

[v4_ood_execute.py](../../scripts/v4_ood_execute.py) now implements more than aggregate comparison:

1. Read a hash-pinned authority packet and gate-record references, not payloads.
2. Require exact approved gate name/route, actual attributed UTC, matching method/population digests. Require reviewed canonical-adapter and code-closure hashes including existing release/NCA sources; reject drift.
3. Before inference validate canonical source IDs, raw digests, event order, incident/tenant membership, unique pair/event IDs, evidence/citation membership and absence of label-bearing input keys. Real source collection/partition is preserved; real telemetry is never assigned a synthetic data profile. The legacy internal output contract's historical synthetic status tag is not exported as data provenance.
4. Run pinned local NLI and matched V2, original V3, V4-AAH and V4-Compact on the same original claim/cited events. No new normalization of raw AIT is supplied or approved by this adapter. The no-model/truncation policies must be accepted in the method lock.
5. Store A/B per-claim predictions and hash-seal both before opening reference files. Reference IDs must match the entire prediction denominator; no skipped failures. Method/reference provenance is gate-bound.
6. Only then score per-class/confusion/Macro-F1/false support/review/applicability/latency for each environment. Incompatible A/B construction or declared lineage overlap is rejected before inference. No post-B tuning or automatic interpretation of a difference as generalization.

It is an **implementation readiness artifact, not an approved/protected final evaluation service**. It does not authenticate people, approvals, legal rights or actual independence. It relies on real independently retained records and custodian permissions. On Windows it checks a pre-existing protected owner/custodian-only execution-parent ACL and no-reparse/create-only destination, but same-account ACL is not independent sealed custody. No gate bundle, canonical AIT adapter approval, real population or independent reference file currently exists. No actual A/B inference has run.

### Gate contract

Confirmatory gates (each a separately named hash-bound record):

`source_admission`, `rights_privacy`, `run_lineage_independence`, `exact_near_duplicate_audit`, `incident_tenant_boundaries`, `annotation_adjudication`, `unused_A_test`, `B_reservation`, `split_lock`, `method_adapter_lock`, `calibration_lock`, `custodian_execution_release`.

Exploratory execution additionally requires `exploratory_amendment` and `owner_source_reference_review`; unused-A and independent-adjudication requirements cannot silently be claimed fulfilled. The remaining source/scope/method/calibration/custodian gates persist. This is only a proposed software route pending the exact approved amendment and admitted population.

Authority packet fields: `route`, `gates` (map gate name → absolute `path`/`sha256`), `method_path`, `method_sha256`, `population_path`, `population_sha256`, `execution_root`. Each gate record must include its exact `gate`, `route`, actual `status`, `approver`, `actual_utc`, `method_sha256`, `population_sha256`. Merely constructing such a JSON is not human approval.

Method file: `source_sha256` map covering the reviewed closure. Population file: `environments` containing A and B; each has `collection`, disjoint `components`, equal approved `construction_sha256`, absolute hash-pinned `inputs_path`/`inputs_sha256` and `references_path`/`references_sha256`.

Canonical input file: `collection`, `events`, `claims`. Each claim has `pair_id`, `incident_id`, `tenant_id`, `component`, original `claim`, ordered `evidence_ids`; **no label**. Events preserve IDs/scope, `source_ref`, `raw_sha256`, original normalized timestamps/context and unchanged `event_data`. Reference file is separate: `provenance` and exact `labels` map. Required provenance: `INDEPENDENT_HUMAN` for official RQ3 or `OWNER_REVIEWED_EXPLORATORY` for an actually approved exploratory route. Readiness tests use clearly synthetic fixtures, not manufactured real approvals.

Future custodian command (files do not exist today; NOT RUN):

```text
.venv/Scripts/python.exe -B scripts/v4_ood_execute.py --authority <actual-private-authority.json> --authority-sha256 <independently-retained-sha256>
```

The check form leaves population/evidence/references unopened. After actual approval/custody, add `--execute --output <new-child-of-approved-execution-root>`. This agent cannot issue its own gate records to make that executable. The older [count comparator](../../scripts/v4_ood_compare.py) stays unchanged; the new runner uses its own per-claim scoring path and does not masquerade as a protected custodian.

## Independent A test / bounded fallback

Find unused original A runs/templates with known collection lineage, not a renamed PDS development window. Review and freeze tenant/incident boundaries and independent fact/claim annotation before evaluation. Keep all descendants in their parent component; method, failure/abstention policy, evidence access, thresholds/calibration and label construction must be matched across A/B. No such qualified A test currently exists.

If that cannot be met, the existing E-OOD-01 proposal is the bounded alternative: explicitly owner-reviewed source-separated observations, no independent-gold/confirmatory/production claim; incompatible populations mean no A-to-B drop. The source and method gates are not waived, and this supplement does not approve that proposal.
