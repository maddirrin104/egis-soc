# D-043 PDS-01 exploratory development dataset card

**Use:** owner-accepted, private, train-designated development scenarios under D-035 and approved D-043 Option B. `AI_ASSISTED_SOLO_DEVELOPMENT / NOT_GOLD`; original M1 accepted **0/10**. The [guarded acceptance](w2-pds01-development-acceptance-2026-11-21.md) and [source review](w2-pds01-batch-source-assessment-2026-11-20.md) establish the use boundary. The on-disk accepted loader's hash checks and `scripts/pds01_accepted_inventory.py` returned the counts below on 2026-12-03, exit 0. No raw data or private annotation is copied here.

## Inventory and scenario windows

| Scenario | Public catalog description; only observed window admitted | Scoped evidence IDs | Pairs | Facts |
|---|---|---:|---:|---:|
| S01 | Agent Tesla FTP-labeled process/network window; transfer unproved | 5,728 | 5 | 2 |
| S02 | Agent Tesla SMTP-labeled later process/network window; exfiltration unproved | 9,501 | 5 | 2 |
| S03 | Brute Ratel ISO/DLL-labeled extraction/process/network window; causality unproved | 6,949 | 5 | 2 |
| S05 | DCRat-labeled compile/process/URL window; infection unproved | 1,560 | 5 | 2 |
| S06 | FIN7 JS-labeled three-file window with nine exact side-file duplicates excluded; one scenario | 74,669 | 5 | 2 |
| S07 | Olympic Destroyer-labeled command-execution window; destructive effect unproved | 12,695 | 5 | 2 |
| S08 | RedLine-labeled service/registry window; effective security-product state unproved | 2,693 | 5 | 2 |
| S10 | WinPEAS-labeled enumeration window; escalation unproved | 44,638 | 5 | 2 |
| S11 | Winter Vivern-labeled PowerShell/task-command window; task success unproved | 3,703 | 5 | 2 |
| S12 | REvil-labeled file-creation window; DLL load/encryption unproved | 184 | 5 | 2 |
| **Total** | Ten development scenario windows; one conservative `PDS01_ALL` dependency component | **162,320** | **50** | **20** |

The 50 owner-reviewed development pair labels are **46 supported, 1 contradicted, 3 insufficient**. Nineteen of the 20 reviewed facts meet the recorded high/medium, supported, observable eligibility filter; one corrected low-criticality fact remains in the reviewed count but not the CFR eligibility count. This is a descriptive inventory, not independent gold. The large S06/S10 event pools and severe pair-label imbalance limit interpretation. S01/S02 share possible ancestry; the whole cohort remains one component. Ten scenario windows do not establish ten independent original runs.

## Data dictionary and provenance

| Record | Key fields used here | Meaning and boundary |
|---|---|---|
| Incident bundle | `incident_id`, `tenant_id`, `environment_id`, `source_dataset`, `scenario_family`, `evidence_ids` | Exact accepted scenario membership; logical collection scope is not proof of a real tenant or original run. |
| Scoped evidence event | `evidence_id`, source locator/hash, UTC timestamp, host/event code, normalized observed fields | Stable identity inside accepted incident/tenant; original bytes and full source location remain in private custody. Retrieval cannot cross incident/tenant boundaries. |
| Reviewed pair | `pair_id`, original `claim`, `evidence_ids`, `label`, `claim_source`, `annotation_source`, `reviewed_at_utc`, `evaluation_gold` | Five original prose pairs per scenario. Three labels are preserved; `evaluation_gold=false`. Citation membership and factual support are distinct. |
| Reviewed fact | `fact_id`, `statement`, `evidence_ids`, `support_status`, `criticality`, `observability`, `annotation_source`, `evaluation_gold` | Two source-first development facts per scenario. A generated omission candidate is not a replacement fact reference. |
| Development run | case, stage/config, S2 fork hash, generated/repaired/final claims, citations, manifest hashes | Actual local-model archives outside Git; aggregate counts in [saved RQ2 summary](../../experiments/accelerated_research_20261202/rq2-summary.json). |

Source revision `eac2f8f675ec31a6618003399dcc53641524e673` and the source-specific owner rights/privacy/boundary decisions are bound in the private acceptance record. The accepted loader verifies its pinned acceptance report and each scenario file hash before use. The [metadata preparation manifest](../../experiments/dataset_fasttrack_20261202/manifest.json) is a separate inventory, not a signed split or admission. The [D-041 engineering manifest](../../configs/engineering-release-2026-12-02.json) pins the model/configuration used in the current exploratory study. The [RQ1 aggregate](../../experiments/accelerated_research_20261202/rq1-summary.json) and [RQ2 aggregate](../../experiments/accelerated_research_20261202/rq2-summary.json) link to private run-manifest hashes. Saved source data, labels, outputs and old archives remain immutable.

## Permitted use and limitations

Use locally for source-grounded development, descriptive RQ1/RQ2 analysis and owner review under the approved scope. Keep raw telemetry, private annotations, per-claim text/evidence views, model prompts and actual-model archives in owner-restricted custody outside Git; do not send them to external LLMs or publish them. Publish only redacted, rights-cleared aggregates. S07 has enhanced command/credential privacy handling. No independent test, OOD, generalization, original M1 or confirmatory inference can be inferred from this cohort. A fresh split of these already exposed scenarios would not create unused held-out data.

Reproduce the inventory from the repository root with `PYTHONPATH=src;scripts` and `python -B scripts/pds01_accepted_inventory.py --root D:/ml-for-cs/egis-w2-backup/pds01/reviewed-development-v1`. The private root, accepted file hashes, source revision and development lineage must be available; the public repository alone cannot reconstruct private telemetry.
