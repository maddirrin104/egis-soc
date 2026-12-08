# EGIS-SOC academic feasibility final acceptance — 2026-11-27

**Final project status:** `ACADEMIC_FEASIBILITY_COMPLETE` under owner-approved [D-038 scope amendment v1](d038-academic-feasibility-scope-amendment-v1-2026-11-27.md). **Original research status:** `ORIGINAL_CONFIRMATORY_RESEARCH_INCOMPLETE`. This record accepts the internal engineering feasibility project, not the original confirmatory RQ1–RQ3 study, an operational SOC deployment or public release.

## Approval and accepted criteria

The project owner explicitly selected Academic Feasibility Completion on 2026-11-27, agreed to the deliverables and deferred-research list, and authorized a versioned amendment when consistent with the previously proposed D-038 text. [Decision D-038](context/DECISION_LOG.md) records the approval; [protocol Section 13](research-protocol.md) incorporates the revised acceptance scope. No separate exact-hash approval is required by the project contract. The structured-field v2 implementation is selected for the development demo under D-035; D-032 confirmatory method lock remains PROPOSED.

| Revised criterion | Verified acceptance evidence | Status |
| --- | --- | --- |
| Working scoped prototype and local demo | Offline synthetic positive/negative integration, local review path, sealed 74-file Internal RC | ACCEPTED — INTERNAL |
| Accepted development dataset and provenance | Ten PDS-01 bundles, 162,320 evidence IDs, 50 reviewed development pairs, 20 reviewed facts; one `PDS01_ALL` lineage | ACCEPTED — DEVELOPMENT / NOT_GOLD |
| Retrieval and V0–V3 diagnostics | Fixed 50-pair PDS-01 archive and figures; negative V3 baseline retained | ACCEPTED — DEVELOPMENT DIAGNOSTIC |
| Structured local generation, citation grounding and S0–S3 | Ten create/check PASS PDS-01 structured v2 runs; 30 generated, 29 S2 kept, one abstained, 20 reverified S3 repairs, 49 final field claims | ACCEPTED — EXECUTION FEASIBILITY; ACCURACY UNADJUDICATED |
| Matched candidate diagnostic and negative cases | 18 authored synthetic train cases; candidate V3 Macro-F1 0.944, Supported recall 5/6, false support 0/12; one multi-evidence miss and one S08 low-confidence abstention disclosed | ACCEPTED — SYNTHETIC TRAIN ONLY |
| Tables, figures, resource measurements, error analysis and limitations | [Academic report](w8-academic-feasibility-report-2026-11-27.md) | ACCEPTED — INTERNAL |
| Demo and reproducibility | [Demo instructions](w8-pds01-development-demo-2026-11-27.md), [checklist](w8-academic-reproducibility-checklist-2026-11-27.md), current W8 offline v17 and engineering package v6 | ACCEPTED — SAVED ARCHIVES |
| Internal academic delivery | Create-only `D:/ml-for-cs/egis-w8-academic-feasibility-v3` allowlisted document/source/synthetic bundle with hash manifest; prior v1/v2 preserved | ACCEPTED — INTERNAL, NOT STANDALONE |

## Validation and measurement limits

The final executable source and README passed full offline regression **584/584, exit 0**. W8 offline v17 and engineering package v6, current and historical experiment archives, PDS-01 custody, sealed Internal RC, context consistency and Git diff checks passed at closeout. The final v3 academic bundle is verified by its own manifest; the final handoff records its exact hash. A new full regression was run because README and the W8 package source pin were updated after D-038 approval.

The PDS-01 baseline V0/V1/V2/V3 Macro-F1 values are 0.038/0.319/0.281/0.038 on 50 development pairs; V1 is in-sample. The **different** 18-case authored synthetic train comparison has baseline V2/V3 Macro-F1 0.538/0.167 and candidate V2/V3 0.560/0.944. These populations and generation contracts cannot be combined into a direct effectiveness comparison. The baseline actual-model path retained zero final claims; structured v2 retained 49 source-field claims across ten development incidents. No independent semantic judgments exist for those 49 claims, so their factual accuracy and CFR/UCR/CSA are **NA**. Point RSS excludes Ollama and is not peak memory.

## Deferred original research and known limits

Original M1 acceptance, additional original-run acquisition, independent human gold, independent Environment B, confirmatory calibration/method lock, frozen final evaluation, RQ1–RQ3 tests, public release and live production integration are **DEFERRED / INCOMPLETE**. D-032, D-037 and D-039 are not approved. D-036's procedure is approved, but live intake still requires elevated owner PowerShell and owner-held custody inputs; it is outside this revised academic acceptance. PDS-01 remains AI-assisted solo development, NOT_GOLD and one lineage component. Negative results remain in the report. The internal package has no private telemetry, private annotations, actual-model output, model weights or credentials, and it is not a standalone runnable checkout.
