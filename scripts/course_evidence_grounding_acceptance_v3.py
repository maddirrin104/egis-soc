"""Candidate-bound runtime evidence for the unchanged 53 + 6 acceptance matrix."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict
from math import isfinite
from pathlib import Path

from course_evidence_grounding_acceptance_v2 import CONTROLLED_GATES, compute as historical_compute
from course_evidence_grounding_v2 import verify_candidate
from course_final_rq1_closeout_v1 import gate
from course_semantic_first_acceptance_v1 import RUNTIME_GATES
from course_socbed_v1 import pinned, read, sha
from egis_soc.homelab_worker_v1 import Limits
from egis_soc.operational_runtime import ROOT
from operational_readiness import write_new

PASS = "PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE"
QUALITY_GROUPS = {"frozen-model", "owner-objective", "useful-ml", "descriptive-h1"}
WORKER = ROOT / "src/egis_soc/homelab_worker_v1.py"
PROFILE_BATCHES = {(batch, run) for batch in (1, 4) for run in range(1, 7)}


def receipt(folder, manifest_pin, required):
    files = read(pinned(folder / "manifest.json", manifest_pin))["files_sha256"]
    if not set(required) <= files.keys():
        raise ValueError("incomplete_runtime_artifact_manifest")
    for member, checksum in files.items():
        path = folder / member
        if not path.resolve().is_relative_to(folder.resolve()):
            raise ValueError("runtime_artifact_outside_receipt")
        pinned(path, checksum)
    return tuple(read(folder / name) for name in required)


def positive(number):
    return type(number) in {int, float} and isfinite(number) and number > 0


def verify_smoke(folder, manifest_pin, candidate_pin, expected_limits):
    run, report, status, supervision = receipt(folder, manifest_pin, (
        "receipt.json", "analyst-report.json", "job-status.json", "supervision.json"))
    if (run.get("candidate_sha256") != candidate_pin
            or report.get("semantic_policy_sha256") != candidate_pin
            or supervision.get("candidate_sha256") != candidate_pin):
        raise ValueError("smoke_candidate_mismatch")
    if (run.get("status") != PASS or status.get("status") != "REPORT_READY"
            or run.get("live_splunk") != "NOT_RUN" or not run.get("mode")
            or run.get("mode") != report.get("mode")
            or run.get("api_auth_scope_stop") != "PASS" or run.get("streamlit_apptest") != "PASS"
            or run.get("generation", {}).get("model_called") is not True
            or report.get("generation", {}).get("model_called") is not True
            or type(report.get("actual_semantic_forwards")) is not int or report["actual_semantic_forwards"] < 1
            or report.get("automatic_admission") is not False
            or report.get("confirmed_incident_outcomes") != []
            or report.get("review_status") != "PENDING_ANALYST_REVIEW"):
        raise ValueError("actual_review_only_fixture_not_verified")
    if (supervision.get("worker_sha256") != sha(WORKER)
            or supervision.get("limits") != asdict(expected_limits)
            or supervision.get("status") != "SUPERVISED_COMPLETE"
            or supervision.get("violation") is not None):
        raise ValueError("worker_supervision_contract_not_verified")
    for field, limit in (("elapsed_seconds", expected_limits.seconds),
                         ("peak_worker_tree_rss_bytes", expected_limits.rss_bytes),
                         ("output_bytes", expected_limits.output_bytes)):
        actual = supervision.get(field)
        if not positive(actual) or actual > limit:
            raise ValueError(f"worker_limit_not_verified:{field}")
    phases = supervision.get("phase_seconds", {})
    if phases.keys() != expected_limits.phases.keys() or any(
        not positive(duration) or duration > expected_limits.phases[name]
        for name, duration in phases.items()
    ):
        raise ValueError("worker_phase_limits_not_verified")
    return PASS


def verify_profile(folder, manifest_pin, candidate_pin):
    profile, = receipt(folder, manifest_pin, ("runtime-profile.json",))
    if (profile.get("candidate_sha256") != candidate_pin
            or profile.get("scope") != "AUTHORED_LOCAL_NLI_ONLY_NOT_SLA"
            or not positive(profile.get("cold_load_seconds"))
            or not positive(profile.get("memory", {}).get("peak_combined_rss_bytes"))):
        raise ValueError("runtime_profile_candidate_or_measurement_drift")
    seen = set()
    for measurement in profile["measurements"]:
        key = (measurement["batch"], measurement["iteration"])
        if (key in seen or key not in PROFILE_BATCHES
                or any(not positive(measurement.get(field)) for field in ("wall_seconds", "cpu_seconds"))
                or type(measurement.get("actual_model_pairs")) is not int
                or measurement["actual_model_pairs"] != measurement["batch"]):
            raise ValueError("runtime_profile_invalid_batch")
        seen.add(key)
    return len(seen)


def runtime_observations(candidate_pin, *, smoke=None, profile=None, limits=None):
    if (smoke or profile) and not candidate_pin:
        raise ValueError("runtime_evidence_requires_a_selected_candidate")
    smoke_status = verify_smoke(*smoke, candidate_pin, limits or Limits()) if smoke else None
    batch_count = verify_profile(*profile, candidate_pin) if profile else None
    return dict(zip(RUNTIME_GATES, (smoke_status, smoke_status, batch_count), strict=True))


def dispositions(matrix, controlled, matched_net, *, selection_passed):
    quality = (selection_passed and matched_net is not None and matched_net > 0
               and all(g["status"] == "PASS" for g in matrix.values() if g["group"] in QUALITY_GROUPS)
               and all(g["status"] == "PASS" for g in controlled.values()))
    ready = quality and all(g["status"] == "PASS" for g in matrix.values())
    return {"model_disposition": "MODEL_QUALITY_TARGET_MET" if quality else "MODEL_QUALITY_TARGET_NOT_MET",
            "engineering_disposition": ("PRE_HOMELAB_ENGINEERING_ACCEPTANCE_MET" if ready
                                        else "PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET")}


def apply_runtime(matrix, controlled, observations):
    if (len(matrix) != 53 or len(controlled) != 6 or controlled.keys() != CONTROLLED_GATES.keys()
            or observations.keys() != set(RUNTIME_GATES)):
        raise ValueError("acceptance_roster_drift")
    for name, observed in observations.items():
        item = matrix[name]
        item.update(gate(observed, item["target"], item["operator"]))
        if observed is None:
            item["status"] = "NOT RUN"
        item["evidence_scope"] = "pinned candidate-specific offline receipt" if observed is not None else "none"


def recompute_v2(home, *, smoke=None, profile=None):
    """Reproduce V2 historically; do not overwrite its original closeout."""
    result = historical_compute(home, "tuning-03", "selection-01", "replay-01", "full-02")
    candidate = home / "candidate/candidate.json"
    candidate_pin = result["retrospective"]["candidate_sha256"]
    verify_candidate(candidate, candidate_pin)
    matrix, controlled = result["acceptance"], result["controlled200_additional"]
    observations = runtime_observations(candidate_pin, smoke=smoke, profile=profile)
    apply_runtime(matrix, controlled, observations)
    matched = result["retrospective"]["populations"]["challenge"]["attribution"]["matched-ml"]["net_correct"]
    selection = result["selection"]
    result.update(dispositions(matrix, controlled, matched, selection_passed=all(
        selection["guard"][selection["arm"]].values())))
    result["frozen_gate_counts"] = dict(Counter(g["status"] for g in matrix.values()))
    result["matched_net_correct"] = matched
    result["runtime_manifests"] = {name: item[1] for name, item in (("smoke", smoke), ("profile", profile)) if item}
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--private-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--smoke", nargs=2, metavar=("DIRECTORY", "MANIFEST_SHA256"))
    parser.add_argument("--profile", nargs=2, metavar=("DIRECTORY", "MANIFEST_SHA256"))
    args = parser.parse_args()
    smoke = (Path(args.smoke[0]), args.smoke[1]) if args.smoke else None
    profile = (Path(args.profile[0]), args.profile[1]) if args.profile else None
    write_new(args.output, recompute_v2(args.private_run, smoke=smoke, profile=profile))
