"""Build the blocked-sprint checkpoint without promoting historical results."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re

from course_socbed_v1 import pinned, read, sha
from egis_soc.operational_runtime import ROOT
from operational_readiness import write_new

INVENTORY = "experiments/course-selection-source-inventory-v1.json"
BASELINE = "experiments/course-integrated-hybrid-final-results-v1.json"
LIMITATIONS = "experiments/course-integrated-hybrid-limitations-v1.json"
GATE_GROUPS = {
    "frozen-model": 12, "owner-objective": 7, "useful-ml": 3, "descriptive-h1": 3,
    "rq2": 12, "engineering": 16, "controlled-200": 6,
}
RANGES = {
    "frozen-model": (1, 5, 6, 7, 13, 26, 32),
    "owner-objective": (5, 7, 8, 9, 12, 17),
    "useful-ml": (2, 3, 4, 19, 20, 21, 22, 25, 26, 30),
    "descriptive-h1": (5, 6, 19, 23, 24, 25, 26, 31, 32),
    "rq2": (33, 34, 35, 36, 37, 38),
    "controlled-200": (2, 6, 7, 10, 11, 14, 15, 16, 17, 18, 25),
}
ENGINEERING = {
    "technical_failure": (39, 41), "scope_failure": (27, 33, 41),
    "dataset_population_fixed": (27, 29, 31), "dataset_exact_development_overlap": (23, 29, 30, 31),
    "deployment_lock": (41, 43), "paired_feature_parity": (19, 30),
    "actual_fixed_training_rows": (27, 28), "actual_offline_smoke": (35, 39, 41, 43),
    "retrieval_scope_violations": (33, 41), "retrieval_fields_truncated": (33, 34),
    "offline_runtime_within_supervised_worker_limits": (39, 40, 43),
    "runtime_profile_measured_batches": (40, 43), "focused": (41,),
    "full": (41,), "security": (41,), "reproducibility": (42,),
}
BLOCKED = "Gate A is FAIL; no candidate selected or frozen."
RUN_FILES = ("historical-inventory-recount.json", "historical-v2-recount.json",
             "historical-v6-recount.json", "source-routes.json", "intake-preflight-no-incoming.json",
             "development-model-batch-01/manifest.json",
             "development-model-batch-01.exit", "focused.log", "focused.exit",
             "security.log", "security.exit", "full.log", "full.exit")


def id_set(ids):
    return [f"L{i:02}" for i in ids]


def test_receipt(run, name):
    log = run / f"{name}.log"
    body = log.read_text(encoding="utf-16" if log.read_bytes().startswith(b"\xff\xfe") else "utf-8-sig")
    result = re.findall(r"(?m)^Ran (\d+) tests? in ([\d.]+)s\s*$", body)
    if len(result) != 1:
        raise ValueError(f"missing_test_count:{name}")
    count, seconds = result[0]
    exit_code = int((run / f"{name}.exit").read_text())
    failures = re.search(r"failures=(\d+)", body)
    errors = re.search(r"errors=(\d+)", body)
    skipped = re.search(r"skipped=(\d+)", body)
    return {
        "status": "PASS" if exit_code == 0 and re.search(r"(?m)^OK(?:\s|$)", body) else "FAIL",
        "tests": int(count), "seconds": float(seconds), "exit_code": exit_code,
        "failures": int(failures[1]) if failures else 0, "errors": int(errors[1]) if errors else 0,
        "skipped": int(skipped[1]) if skipped else 0, "log_sha256": sha(log),
    }


def make_state(run):
    baseline = read(pinned(run / "historical-v6-recount.json", sha(ROOT / BASELINE)))
    inventory = read(pinned(run / "historical-inventory-recount.json", sha(ROOT / INVENTORY)))
    historical = read(pinned(run / "historical-v2-recount.json", baseline["historical_v2"]["recomputed_sha256"]))
    routes = read(run / "source-routes.json")
    intake = read(run / "intake-preflight-no-incoming.json")
    limits = read(ROOT / LIMITATIONS)
    rows = limits["limitations"]
    if ([row["id"] for row in rows] != id_set(range(1, 44))
            or Counter(row["integrated_v6_status"] for row in rows) != limits["counts"]):
        raise ValueError("limitation_register_drift")
    matrix = baseline["acceptance_matrix_59"]
    if Counter(row["group"] for row in matrix.values()) != GATE_GROUPS:
        raise ValueError("acceptance_roster_drift")
    if (baseline["gate_a"]["status"] != "FAIL" or baseline["frozen_candidate"] is not None
            or baseline["selected_candidate"] is not None or inventory["fresh_eligible_groups"] != 0
            or routes["admitted_groups"] != 0 or intake["gate_a_credit"] is not False
            or intake["status"] != "HOLD" or intake["components"]):
        raise ValueError("blocked_checkpoint_cannot_represent_candidate")
    archive = historical["acceptance"] | historical["controlled200_additional"]
    gates = {}
    for name, row in matrix.items():
        prior = archive[name]
        if (prior["observed"], prior["operator"], prior["target"], prior["status"]) != (
                row["historical_v2"]["observed"], row["operator"], row["target_historical_v2"],
                row["historical_v2"]["status"]):
            raise ValueError(f"historical_gate_mismatch:{name}")
        group = row["group"]
        dynamic = group == "descriptive-h1"
        gates[name] = {
            "group": group, "operator": row["operator"],
            "target": None if dynamic else row["target_historical_v2"],
            "target_basis": "EXACT_MATCHED_ML_SAME_ROSTER" if dynamic else "UNCHANGED_GATE",
            "observed": None, "numerator": None, "denominator": None, "candidate_id": None,
            "run_id": None, "candidate_evidence": None, "status": "NOT RUN", "reason": BLOCKED,
            "historical_v2": row["historical_v2"] | {"target": prior["target"]},
            "limitations": id_set(ENGINEERING[name] if group == "engineering" else RANGES[group]),
        }
    software = {name: test_receipt(run, name) for name in ("focused", "security", "full")}
    profile_dir = run / "development-model-batch-01"
    profile_name = "development-profile.json"
    profile = read(pinned(profile_dir / profile_name, read(profile_dir / "manifest.json")["files_sha256"][profile_name]))
    if profile["candidate_sha256"] is not None or profile["scope"] != "AUTHORED_TECHNICAL_PROBE_ONLY_NO_CANDIDATE_CREDIT":
        raise ValueError("development_profile_scope_drift")
    model_probe = {key: profile[key] for key in (
        "scope", "cold_load_seconds", "supervised_wall_seconds", "worker_sampled_rss_max_bytes",
        "max_abs_probability_delta", "decision_parity", "parity_pass", "diagnostic_latency",
    )}
    model_probe.update({
        "batches": len(profile["measurements"]),
        "actual_pairs": sum(row["actual_model_pairs"] for row in profile["measurements"]),
        "exit_code": int((run / "development-model-batch-01.exit").read_text()),
        "manifest_sha256": sha(profile_dir / "manifest.json"),
    })
    return {
        "schema": "egis-course-final-blocker-resolution-v1",
        "gate_a": baseline["gate_a"] | {"source_routes_receipt": "source-routes.json", "primary_blocker": "P1"},
        "workstreams": workstreams(),
        "source_routes": routes, "intake_preflight": intake, "training": baseline["training"],
        "selected_candidate": None, "frozen_candidate": None,
        "software_only": software, "development_model_probe": model_probe,
        "historical_v2_counts": baseline["historical_v2"]["counts"],
        "candidate_gate_counts": {"PASS": 0, "FAIL": 0, "NOT RUN": len(gates)},
        "acceptance_gates": gates,
        "limitation_status_counts": limits["counts"],
        "limitations": limitation_records(rows, gates, software, model_probe),
        "disposition": {"model": baseline["model_disposition"], "engineering": baseline["engineering_disposition"],
                        "deployment": baseline["deployment"]},
        "baseline_sha256": {name: sha(ROOT / name) for name in (BASELINE, LIMITATIONS, INVENTORY)},
        "run_evidence_sha256": {name: sha(run / name) for name in RUN_FILES},
    }


def limitation_records(rows, gates, software, probe):
    new_evidence = {
        "L19": "Historical matched features and V6 receipt independently recounted; no new candidate features.",
        "L24": "Added executable exact metadata preflight; no grouped selection executed.",
        "L25": "Historical V2 was recounted byte-exactly; no new candidate was scored.",
        "L27": "Authoritative training and admitted evidence inventory recounted unchanged.",
        "L29": "Exact component review queue implemented and regression-tested; source overlap/semantic clearance absent.",
        "L31": "Phase 5 receipts have no eligible component; no private holdout inspected.",
        "L36": "Recounted historical exact S2 forks only; candidate CFR NOT RUN.",
        "L37": "Recounted historical repair observations only; candidate repairs NOT RUN.",
        "L38": "Historical compatibility reproduced; candidate exact-fork compatibility NOT RUN.",
        "L39": "Real pinned NLI completed a supervised authored worker; actual selected-candidate API/UI NOT RUN.",
        "L40": f"Technical probe measured {probe['batches']} batches; no candidate runtime receipt or SLA.",
        "L41": f"Current offline security tests: {software['security']['status']}; no live or candidate security inference.",
        "L42": "Byte-exact baseline re-audit, matched archive recount and create-only receipts; no frozen candidate.",
        "L43": "No candidate freeze; actual end-to-end smoke and pilot remain NOT RUN.",
    }
    return {
        row["id"]: {
            "name": row["name"], "component": row["affected_components"], "source": row["source"],
            "prior_status": row["integrated_v6_status"], "status": row["integrated_v6_status"],
            "cause_hypothesis": row["root_cause_hypothesis"], "criterion": row["acceptance_criterion"],
            "historical_evidence": row["integrated_v6_evidence"], "residual_risk": row["remaining_risk"],
            "baseline_receipt": LIMITATIONS,
            "current_evidence": new_evidence.get(row["id"], "Historical evidence retained; candidate result unmeasured."),
            "candidate_id": None, "verified_candidate_resolution": False,
            "gate_ids": [name for name, gate in gates.items() if row["id"] in gate["limitations"]],
        } for row in rows
    }


def workstreams():
    specs = (
        ("P0", "P0", (), "VERIFIED", "Archived checkpoint could be stale.",
         "Rebuild inventory/aggregate/V2 receipt", "Exact output pins and 43/59 IDs",
         "historical-v6-recount.json", None, "Rerun the same re-audit after an authorized input change."),
        ("P1", "P0", ("P0",), "BLOCKED_EXTERNAL", "No role-cleared triaged selection population.",
         "Recover existing grants and preflight whole components", "Independent eligible source components with receipts",
         "source-routes.json", "Export, provenance, use rights and custody", "Run Path B intake against pinned metadata."),
        ("P2", "P0", ("P1",), "NOT RUN", "No admitted selection incident evidence.",
         "Separate source-first references and blind model inputs", "Approved S/C/I provenance and pre-score seal",
         None, "No selection-only inputs", "Build proposer queue only after intake and role lock."),
        ("P3", "P1", ("P1", "P2"), "DEVELOPMENT_ONLY", "Coverage and alignment not validated on fresh data.",
         "Keep V6 and exact controls without adding a tuned verifier", "Bounded witness coverage and no new false S/C",
         BASELINE, "No independent development or selection roster", "Evaluate the integrated controls on allowed data."),
        ("P4", "P1", ("P2", "P3"), "NO_FIT", "No lineage-safe calibration or adaptation validation.",
         "Measure pinned backend batch/decision parity independently", "Actual ML parity; no claim of a validated fit",
         "development-model-batch-01/manifest.json", "No disjoint tuning population", "Lock any new fit budget before scoring."),
        ("P5", "P0", ("P2", "P3", "P4"), "NOT RUN", "No eligible grouped scores.",
         "Keep candidate and freeze null", "Prespecified matched utility and immutable freeze",
         None, "Gate A", "Compare eligible candidates on the pre-sealed selection roster."),
        ("P6", "P1", ("P5",), "NOT RUN", "No frozen candidate.",
         "Separate historical replay recount from candidate RQ1", "All nine rosters and Semantic-Hard-60 on the candidate",
         "historical-v2-recount.json", "No freeze", "Replay exact locked inputs after freeze."),
        ("P7", "P1", ("P5",), "NOT RUN", "No frozen candidate.",
         "Recount prior 10+4 exact forks only", "Candidate-specific compatibility, CFR/UCR/CSA and scope",
         "historical-v2-recount.json", "No freeze", "Replay the exact S2 forks after freeze."),
        ("P8", "P1", ("P5",), "PARTIAL", "No frozen candidate and therefore no acceptance runtime.",
         "Run software suites and an actual supervised NLI-only engineering probe", "Separate technical and candidate receipts",
         "development-model-batch-01/manifest.json", "No freeze for Qwen/API/UI, worker acceptance and profiling",
         "Run selected-candidate integration only after freeze."),
        ("P9", "P1", ("P1", "P6", "P7", "P8"), "PARTIAL", "Gate A and candidate-specific evidence absent.",
         "Audit every gate and limitation without inheriting results", "59 unchanged gates and 43 tracked limitations",
         LIMITATIONS, "Actual candidate evidence", "Revalidate affected gates against exact new receipts."),
    )
    return {task: {"priority": priority, "parent_phase": int(task[1:]), "dependencies": deps,
                   "status": status, "root_cause": cause, "action": action,
                   "acceptance_criterion": criterion, "artifact_or_receipt": artifact,
                   "remaining_blocker": blocker, "next_executable_action": next_action,
                   "retry_history": []}
            for task, priority, deps, status, cause, action, criterion, artifact, blocker, next_action in specs}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_new(args.output, make_state(args.run))
