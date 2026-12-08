"""Audit candidate-selection eligibility without opening protected or quarantine payloads."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path

from course_evidence_grounding_v2 import LOCK, LOCK_PIN
from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN
from course_final_rq1_train_v1 import training_data
from course_opt_generate_v1 import BASE, DATASET, DATASET_PIN
from course_rq12_v1 import jsonl
from course_semantic_bench_v1 import file_from
from course_socbed_v1 import pinned, read, sha
from operational_readiness import write_new
from egis_soc.operational_runtime import PRIVATE
from egis_soc.pds01.accepted_development import (
    ACCEPTED_FILE_HASHES, V2_REPOSITORY, V2_REVISION, load_accepted_development_bundle,
)

HISTORICAL = BASE / "course-evidence-grounding-v2-20261207-01"
BOTSV3 = BASE / "botsv3-acquisition-20261205-01"
PDS = PRIVATE / "reviewed-development-v1"
ROSTERS = ("challenge", "order_probe", "controlled200", "draft20", "natural36",
           "natural18", "new_natural", "natural_s0", "weak150")


def audit():
    pinned(LOCK, LOCK_PIN)
    expansion = read(pinned(DATASET / "incident-expansion-manifest.json", DATASET_PIN))
    artifacts = expansion["files_sha256"]
    sources = jsonl(pinned(DATASET / "admitted-incidents.jsonl", artifacts["admitted-incidents.jsonl"]))
    lineage = read(pinned(DATASET / "incident-lineage-manifest.json", artifacts["incident-lineage-manifest.json"]))
    admissions = {row["run_id"]: row for row in jsonl(pinned(
        DATASET / "incident-admission-results.jsonl", artifacts["incident-admission-results.jsonl"]))}
    train, training = training_data()
    pds = {scope: load_accepted_development_bundle(PDS, scope) for scope in ACCEPTED_FILE_HASHES}
    owners = defaultdict(set)
    counts = {}
    for row in sources:
        bundle = row["bundle"]
        scope = bundle["incident_id"]
        counts[scope] = len(bundle["evidence_ids"])
        for eid in bundle["evidence_ids"]:
            owners[eid].add(scope)
    for item in pds.values():
        bundle = item.bundle
        counts[bundle.incident_id] = len(bundle.evidence_ids)
        for eid in bundle.evidence_ids:
            owners[eid].add(bundle.incident_id)
    if (len(sources), len(pds), len(counts), sum(counts.values())) != (40, 10, 50, 165306):
        raise ValueError("unexpected_admitted_population")
    if {row["bundle"]["incident_id"] for row in sources} != set(lineage["incident_ids"]):
        raise ValueError("socbed_lineage_roster_drift")

    replay = HISTORICAL / "replay-01"
    historical = read(replay / "manifest.json")
    exposures = defaultdict(set)
    roster_counts = {}
    for role in ROSTERS:
        name = role + "-predictions.json"
        rows = read(pinned(replay / name, historical["files_sha256"][name]))
        roster_counts[role] = len(rows)
        for result in rows.values():
            for eid in result["evidence_ids"]:
                for scope in owners.get(eid, ()):
                    exposures[scope].add(role)
    direct_train = Counter(row["scope_id"] for row in train)
    for row in train:
        for eid in row["evidence_ids"]:
            for scope in owners.get(eid, ()):
                exposures[scope].add("train_evidence")
    development_path = file_from(SPLIT, SPLIT_PIN, "development-inputs.jsonl")
    development = Counter(row["incident_id"] for row in jsonl(development_path))

    groups = []
    for row in sources:
        scope = row["bundle"]["incident_id"]
        run = admissions[row["run_id"]]
        groups.append({
            "source": row["source_id"], "license": "MIT repository notice; limited D-052 projection",
            "acquisition": "Pinned publisher ZIP and canonical source-locator projection (D-052)",
            "source_revision": row["source_revision"], "artifact_sha256": row["source_artifact_sha256"],
            "raw_member_sha256": run["source_member_sha256"], "scope": scope, "run": row["run_id"],
            "template_lineage": row["lineage_component_id"], "snapshot_sha256": row["evidence_snapshot_sha256"],
            "members": counts[scope], "direct_train_pairs": direct_train[scope],
            "prior_development_pairs": development[scope], "direct_exposures": sorted(exposures[scope]),
            "tuning_selection_exposure": "shared lineage already used for development selection and tuning",
            "eligible": False, "restriction": "D-052 diagnostic/development only; excluded raw stays quarantined",
            "reason": "exposed Controlled-200 run and shared SOCBED simulation ancestry",
        })
    if any("controlled200" not in row["direct_exposures"] for row in groups):
        raise ValueError("controlled_exposure_not_proven_for_all_socbed_runs")
    for source, item in pds.items():
        scope = item.bundle.incident_id
        groups.append({
            "source": "PDS-01", "source_scenario": source, "scope": scope, "run": None,
            "source_repository": V2_REPOSITORY, "source_revision": V2_REVISION,
            "license": "Apache-2.0 repository notice and source-specific development terms",
            "acquisition": "Pinned PDS-01 development intake and reviewed membership",
            "template_lineage": item.lineage_group, "snapshot_sha256": ACCEPTED_FILE_HASHES[source][0],
            "snapshot_hash_kind": "sealed incident membership file",
            "members": counts[scope], "direct_train_pairs": direct_train[scope],
            "prior_development_pairs": development[scope], "direct_exposures": sorted(exposures[scope]),
            "tuning_selection_exposure": "conservatively grouped train-designated source; prior diagnostics exposed",
            "eligible": False, "restriction": item.partition,
            "reason": "train-designated PDS01_ALL; cannot establish independent unused lineage",
        })

    # These are source/admission metadata, not raw telemetry or evaluator labels.
    admission_path = BASE / "dataset-d-admission-20261204-02/admission.json"
    restricted = read(admission_path)
    other = [{
        "source": row["candidate_id"], "repository": row["repository"], "revision": row["revision"],
        "license": row["root_license_basis"], "artifact_sha256": row["source_sha256"],
        "snapshot_sha256": row["membership_sha256"], "run": row["original_run_id"],
        "acquisition": "Dataset D, exact source-bound owner-reviewed metadata",
        "direct_train_pairs": direct_train[row["candidate_id"]],
        "recorded_role": row["admission"], "eligible": False,
        "reason": "train-only admission or HOLD; no qualified independent run or selection grant",
    } for row in restricted["rows"]]

    source_screen = BASE / "dataset-sprint-source-screen-20261206-01/candidate-quarantine.json"
    quarantine = read(source_screen)["sources"]
    bots = read(BOTSV3 / "execution-03/route-and-decision.json")
    dev_v2 = BASE / "dataset-v2-new-development-20261204-01/population-plan.json"
    fixtures = {
        name: sha(Path("experiments") / name) for name in (
            "course-evidence-grounding-fixtures-v2.json", "course-evidence-witness-pilot-v3.json",
            "course-semantic-development-diagnostics-v1.json",
        )
    }
    return {
        "schema": "egis-course-selection-source-inventory-v1",
        "status": "BLOCKED_BY_VERIFIABLE_CONSTRAINT",
        "decision": "PATH_B_SELECTION_ONLY_INTAKE_REQUIRED",
        "fresh_eligible_groups": 0,
        "training": training,
        "train_scope_exposure": [
            {"scope": scope, "pairs": size, "eligible": False}
            for scope, size in sorted(direct_train.items())
        ],
        "admitted_bundles": groups,
        "additional_restricted_source_records": other,
        "quarantine_metadata": {
            key: {field: value for field, value in item.items()
                  if field in {"status", "dependency", "license", "license_published_archive", "assigned_role"}}
            for key, item in quarantine.items() if key != "AIT_LDS_V2_0"
        },
        "other_source_dispositions": {
            "D-026": "HOLD; no source-specific activation or reviewed run/membership",
            "PDS-S04/S09": "HOLD; incomplete modality or unresolved temporal scope",
            "OTRF-O5": "HOLD; no local selection release, rights/triage unresolved",
            "BOTSv3": {"eligible": False, "license": "CC0-1.0; approved restricted private custody",
                       "template_lineage": "one conservative whole-archive ancestry",
                       "artifact_sha256": "734b7af174347a1c0bda8bec4ed5d2e073c6075d98ff07cafac55c75b5153df1",
                       "export": bots["native_export"], "disposition": bots["qualification_decision"]},
            "dataset-v2-new-development": {
                "eligible": False, "scope": read(dev_v2)["scope"], "reason": "weak diagnostic references on train ancestry",
            },
            "protected_or_sealed": "Excluded without opening payloads",
        },
        "historical_exposed_prediction_rosters": roster_counts,
        "historical_exposed_diagnostic_sha256": fixtures,
        "overlap": {"evidence_ids_in_multiple_admitted_scopes": sum(len(v) > 1 for v in owners.values()),
                    "socbed_runs_in_controlled200": len(sources),
                    "template_components": sorted({r["template_lineage"] for r in groups}),
                    "semantic_near_duplicate_clearance": "NOT ESTABLISHED; no incoming selection data",
                    "rule": "Shared acquisition, run, template, derivation or event content blocks independence"},
        "artifact_sha256": {"corpus": DATASET_PIN, "development_manifest": SPLIT_PIN,
                            "development_inputs": sha(development_path), "historical_replay": sha(replay / "manifest.json"),
                            "dataset_d_admission": sha(admission_path), "quarantine_screen": sha(source_screen),
                            "dataset_v2_development_plan": sha(dev_v2),
                            "bots_route_decision": sha(BOTSV3 / "execution-03/route-and-decision.json"),
                            "deployment_lock": LOCK_PIN},
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    write_new(parser.parse_args().output, audit())
