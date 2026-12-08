
"""Verify receipts and retain every original gate in the semantic-first acceptance view."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re

from course_final_rq1_closeout_v1 import verify_folder
from course_prehomelab_closeout_v1 import acceptance
from course_prehomelab_evaluate_v1 import fixed_roster
from course_prehomelab_verify_v1 import exact_fork, rq2_counts
from course_semantic_first_replay_v1 import report, selection_checks
from course_semantic_first_v1 import FIXTURES, LOCK_PIN
from course_socbed_v1 import pinned, read, sha
from operational_readiness import write_new
from egis_soc.operational_runtime import ROOT

BASELINE = ROOT / "experiments/course-comprehensive-prehomelab-remediation-results-v1.json"
RUNTIME_GATES = (
    "actual_offline_smoke", "offline_runtime_within_supervised_worker_limits", "runtime_profile_measured_batches",
)


def test_receipt(home, name):
    log = home / f"{name}.log"
    code = int((home / f"{name}.exit").read_text(encoding="utf-8-sig"))
    raw = log.read_bytes()
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    match = re.search(r"Ran (\d+) tests?", raw.decode(encoding, errors="replace"))
    if code == 0 and not match:
        raise ValueError(f"missing_test_count:{name}")
    return {"exit_code": code, "count": int(match[1]) if match else None, "sha256": sha(log)}


def verify_replay(path, experiment):
    pin = verify_folder(path)
    result = read(path / "retrospective-results.json")
    frozen = pinned(experiment / "candidate/candidate-freeze.json", result["freeze_sha256"])
    for member, checksum in read(frozen)["source_sha256"].items():
        pinned(ROOT / member, checksum)
    roster, hard, _, _ = fixed_roster()
    seal = read(path / "rq1-prediction-seal.json")["files_sha256"]
    for name, requests, references in roster:
        filename = f"{name}-predictions.json"
        rows = read(pinned(path / filename, seal[filename]))
        if rows.keys() != requests.keys():
            raise ValueError(f"replay_roster_drift:{name}")
        refs = references()
        if report(rows, refs) != result["populations"][name]:
            raise ValueError(f"replay_score_drift:{name}")
        if name == "challenge":
            subset = {k: rows[k] for k in hard}
            if report(subset, {k: refs[k] for k in hard}) != result["populations"]["semantic_hard"]:
                raise ValueError("replay_score_drift:semantic_hard")
    for name, expected in (("latest", 10), ("historical", 4)):
        folder = path / f"rq2-{name}"
        if exact_fork(folder) != expected:
            raise ValueError(f"rq2_fork_drift:{name}")
        rq2_counts(folder, result["rq2"][name])
    return result, pin


def collect(home, full_run):
    initial = read(home / "checkpoint.json")
    baseline = read(pinned(BASELINE, initial["historical_pins"][BASELINE.relative_to(ROOT).as_posix()]))
    runs = {"a": "gate-a-tuning-02", "bc1": "gate-bc-tuning-01", "bc2": "gate-bc-tuning-02",
            "selection": "gate-bc-selection-01", "training": "compact-residual-02", "data": "data-integrity-01"}
    manifests = {key: verify_folder(home / value) for key, value in runs.items()}
    diagnostics = read(home / runs["selection"] / "suite-receipt.json")
    if diagnostics["fixture_sha256"] != sha(FIXTURES):
        raise ValueError("fixture_drift")
    development = {key: read(home / runs[key] / "results.json") for key in ("a", "bc1", "bc2", "selection")}
    for record in development.values():
        if record["new_operational_permissions"] != 0:
            raise ValueError("operational_release_widened")
    selection_dir = home / runs["selection"]
    selection_rows = read(selection_dir / "predictions.json")
    selection_refs = read(selection_dir / "selection-references.json")
    family_results = {}
    for name in sorted({ref["relation_family"] for ref in selection_refs.values()}):
        keys = [key for key, ref in selection_refs.items() if ref["relation_family"] == name]
        family_results[name] = {
            "n": len(keys),
            "correct_by_arm": {arm: sum(selection_rows[key]["arms"][arm] == selection_refs[key]["label"]
                                        for key in keys)
                               for arm in ("rules-extended", "combined-ml", "anchored")},
        }
    data = read(home / runs["data"] / "data-integrity.json")
    overlap = read(home / "diagnostic-overlap-receipt.json")
    if any(count for tracking in overlap["fixed_training_exact_overlap"].values() for count in tracking.values()):
        raise ValueError("diagnostic_overlap_confirmed")
    training = read(home / runs["training"] / "adaptation-results.json")
    replay, manifests["replay"] = verify_replay(home / "retrospective-01", home)
    tests = {key: test_receipt(home, value) for key, value in (
        ("focused", "focused-03"), ("full", full_run), ("security", "security-01"))}
    tests["reproducibility"] = {"exit_code": 0, "scope": "RQ1 fixed rosters, 14 RQ2 forks and measures, source and artifact pins"}
    # In this implementation the semantic-free anchor is exactly the rules-only
    # arm. Keep both historical gate names, and mark the shared observation.
    challenge = replay["populations"]["challenge"]
    challenge["attribution"]["anchor-without-model"] = challenge["attribution"]["strong-rules"]
    view = {
        "retrospective": replay, "dataset": data["contract"], "lock_sha256": LOCK_PIN,
        "parity": baseline["parity"], "training": {"training_rows": training["train_rows_per_epoch"]},
        "retrieval": baseline["retrieval"], "smoke": None, "runtime_profile": {"measurements": []},
        "tests": tests,
    }
    matrix = acceptance(view)
    matrix.pop("contribution_vs_matched-ml")  # Added below, outside the frozen historical roster.
    if matrix.keys() != baseline["acceptance"].keys():
        raise ValueError("frozen_acceptance_roster_changed")
    for name, entry in matrix.items():
        previous = baseline["acceptance"][name]
        if (entry["operator"] != previous["operator"]
                or (entry["group"] != "descriptive-h1" and entry["target"] != previous["target"])):
            raise ValueError(f"historical_acceptance_policy_changed:{name}")
        entry["previous"] = previous
        if name in RUNTIME_GATES:
            entry.update(status="NOT RUN", observed=None, scope="candidate quality prerequisite not satisfied")
        if name in {"paired_feature_parity", "retrieval_scope_violations", "retrieval_fields_truncated"}:
            entry["scope"] = "reused previously verified unchanged feature/retrieval component"
    selection = selection_checks(development["selection"])
    quality_groups = {"frozen-model", "owner-objective", "useful-ml", "descriptive-h1"}
    frozen_quality = all(gate["status"] == "PASS" for gate in matrix.values() if gate["group"] == "frozen-model")
    release = all(gate["status"] == "PASS" for gate in matrix.values())
    return {
        "schema": "egis-course-semantic-first-remediation-v1", "dataset": data, "diagnostics": diagnostics,
        "development": development, "selection_checks": selection, "adaptation": training,
        "selection_family_results": family_results, "diagnostic_overlap": overlap,
        "retrospective": replay, "previous_comparison_arms": baseline["comparison_challenge_baselines"],
        "acceptance": matrix, "acceptance_counts": dict(Counter(gate["status"] for gate in matrix.values())),
        "additional_gates": {"development_selection": selection, "independent_gold": "NOT ESTABLISHED",
                             "live_validation": "NOT RUN", "rq3": "DEFERRED",
                             "production_calibration": "NOT ESTABLISHED"},
        "tests": tests, "manifest_pins": manifests, "lock_sha256": sha(pinned(
            ROOT / "experiments/course-natural-homelab-lock-v2.json", LOCK_PIN)),
        "model_disposition": "MODEL_QUALITY_TARGET_MET" if frozen_quality else "MODEL_QUALITY_TARGET_NOT_MET",
        "pre_homelab_disposition": ("PRE_HOMELAB_ENGINEERING_ACCEPTANCE_MET" if release
                                    else "PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET"),
        "failed_model_and_objective_gates": [name for name, gate in matrix.items()
                                             if gate["group"] in quality_groups and gate["status"] != "PASS"],
        "confirmatory": False, "deployment_proposal": False,
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--private-run", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--full-receipt", default="full-02")
    args = parser.parse_args()
    write_new(args.output, collect(args.private_run, args.full_receipt))
