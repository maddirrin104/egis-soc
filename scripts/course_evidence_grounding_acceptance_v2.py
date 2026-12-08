
"""Close out grounding without treating previous-candidate evidence as a current pass."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from course_evidence_grounding_v2 import FIXTURE, LOCK, LOCK_PIN, stage_metrics, verify_candidate
from course_final_rq1_closeout_v1 import gate, verify_folder
from course_prehomelab_closeout_v1 import acceptance
from course_prehomelab_evaluate_v1 import fixed_roster
from course_prehomelab_verify_v1 import exact_fork, rq2_counts
from course_semantic_first_acceptance_v1 import RUNTIME_GATES, test_receipt
from course_socbed_v1 import pinned, read, sha
from operational_readiness import write_new
from egis_soc.operational_runtime import ROOT

PRIOR = ROOT / "experiments/course-semantic-first-remediation-results-v1.json"
PRIOR_PIN = "8dba2d016893b5a7b7eb9ef93d44df225b5cbab9d80c8d3b597ff45477affdd2"
CONTROLLED_GATES = {
    "controlled200_full_class_macro_f1": (">=", .95),
    "controlled200_supported_recall": (">=", .95),
    "controlled200_contradicted_recall": (">=", .95),
    "controlled200_insufficient_recall": (">=", .95),
    "controlled200_fsr": ("<", .05),
    "controlled200_false_contradiction_non_c": ("<", .05),
}


def receipts(path, name):
    folder = path / name
    return (read(folder / "results.json"), verify_folder(folder)) if folder.is_dir() and (
        folder / "manifest.json").is_file() else (None, None)


def verify_retrospective(home, replay):
    result, pin = receipts(home, replay)
    if result is None:
        return None, None
    reply = home / replay
    verify_candidate(home / "candidate/candidate.json", result["candidate_sha256"])
    roster, hard, _, _ = fixed_roster()
    seal = read(reply / "pre-scoring-seal.json")["files_sha256"]
    for name, requests, refs in roster:
        filename = f"{name}-predictions.json"
        predictions = read(pinned(reply / filename, seal[filename]))
        if predictions.keys() != requests.keys() or stage_metrics(predictions, refs()) != result["populations"][name]:
            raise ValueError(f"retrospective_receipt_drift:{name}")
        if name == "challenge":
            references = refs()
            if (stage_metrics({key: predictions[key] for key in hard}, {key: references[key] for key in hard})
                    != result["populations"]["semantic_hard"]):
                raise ValueError("semantic_hard_receipt_drift")
    for name, n in (("latest", 10), ("historical", 4)):
        folder = reply / f"rq2-{name}"
        if exact_fork(folder) != n:
            raise ValueError(f"rq2_exact_fork_count_drift:{name}")
        rq2_counts(folder, result["rq2"][name])
    return result, pin


def compute(home, tuning, selection, replay, full):
    old = read(pinned(PRIOR, PRIOR_PIN))
    integrity = read(home / "diagnostic-integrity-v2.json")
    if integrity["fixture_sha256"] != sha(FIXTURE):
        raise ValueError("diagnostic_fixture_drift")
    test_runs = {key: test_receipt(home, name) for key, name in (
        ("focused", "focused-02"), ("full", full), ("security", "security-01"))
        if (home / f"{name}.exit").is_file()}
    tuned, tuned_pin = receipts(home, tuning)
    selected, selected_pin = receipts(home, selection)
    ret, ret_pin = verify_retrospective(home, replay)
    statuses = old["acceptance"]
    if ret:
        test_runs["reproducibility"] = {"exit_code": 0, "scope": "frozen RQ1, score recomputation, RQ2 exact forks"}
        challenge = ret["populations"]["challenge"]
        challenge["attribution"]["anchor-without-model"] = challenge["attribution"]["strong-rules"]
        actual = acceptance({
            "retrospective": ret, "dataset": old["dataset"]["contract"], "lock_sha256": LOCK_PIN,
            "parity": {"fresh_feature_parity": old["acceptance"]["paired_feature_parity"]["observed"]},
            "training": {"training_rows": integrity["training"]["count"]},
            "retrieval": {"scope_violations": old["acceptance"]["retrieval_scope_violations"]["observed"],
                          "fields_truncated": old["acceptance"]["retrieval_fields_truncated"]["observed"]},
            "smoke": None, "runtime_profile": {"measurements": []}, "tests": test_runs,
        })
        actual.pop("contribution_vs_matched-ml")
        if actual.keys() != statuses.keys():
            raise ValueError("original_53_gate_roster_drift")
        for name in statuses:
            if (actual[name]["operator"] != statuses[name]["operator"]
                    or (statuses[name]["group"] != "descriptive-h1" and actual[name]["target"] != statuses[name]["target"])):
                raise ValueError(f"frozen_policy_drift:{name}")
            if name in RUNTIME_GATES:
                actual[name].update(status="NOT RUN", observed=None)
            if name in {"paired_feature_parity", "actual_fixed_training_rows",
                        "retrieval_scope_violations", "retrieval_fields_truncated"}:
                actual[name]["evidence_scope"] = "unchanged pipeline component / fixed training contract; no fresh fit"
    else:
        actual = {name: {"group": item["group"], "operator": item["operator"],
                         "target": item["target"], "observed": None, "status": "NOT RUN"}
                  for name, item in statuses.items()}
        for name in ("focused", "full", "security"):
            if name in test_runs:
                actual[name].update(gate(test_runs[name]["exit_code"], 0, "="))
        for name in ("dataset_population_fixed", "dataset_exact_development_overlap", "deployment_lock"):
            actual[name].update({k: statuses[name][k] for k in ("observed", "status")})
    for name, item in actual.items():
        item["previous"] = {k: statuses[name][k] for k in ("observed", "status", "target")}
    co = ret["populations"]["controlled200"]["metrics"]["V3"] if ret else None
    from course_final_rq1_closeout_v1 import value
    new_gates = {}
    for name, (op, target) in CONTROLLED_GATES.items():
        metric = name.removeprefix("controlled200_")
        val = ((co["false_contradiction"]["value"] if metric == "false_contradiction_non_c" else value(co, metric))
               if co else None)
        previous = old["retrospective"]["populations"]["controlled200"]["metrics"]["V3"]
        baseline = previous["false_contradiction"]["value"] if metric == "false_contradiction_non_c" else value(previous, metric)
        new_gates[name] = gate(val, target, op) | {"previous_observed": baseline}
        if co is None:
            new_gates[name]["status"] = "NOT RUN"
    quality = ret is not None and all(
        item["status"] == "PASS" for item in actual.values() if item["group"] in {"frozen-model", "owner-objective"}
    ) and all(item["status"] == "PASS" for item in new_gates.values())
    readiness = quality and all(item["status"] == "PASS" for item in actual.values())
    return {
        "schema": "course-evidence-grounding-remediation-results-v2",
        "baseline_sha256": PRIOR_PIN, "deployment_lock_sha256": sha(pinned(LOCK, LOCK_PIN)),
        "dataset": old["dataset"]["contract"], "diagnostics": integrity,
        "tuning": tuned, "selection": selected, "retrospective": ret, "tests": test_runs,
        "manifests": {"tuning": tuned_pin, "selection": selected_pin, "retrospective": ret_pin},
        "acceptance": actual, "controlled200_additional": new_gates,
        "frozen_gate_counts": dict(Counter(item["status"] for item in actual.values())),
        "controlled_gate_counts": dict(Counter(item["status"] for item in new_gates.values())),
        "model_disposition": "MODEL_QUALITY_TARGET_MET" if quality else "MODEL_QUALITY_TARGET_NOT_MET",
        "engineering_disposition": ("PRE_HOMELAB_ENGINEERING_ACCEPTANCE_MET" if readiness
                                    else "PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET"),
        "actual_new_training": False, "calibration_changed": False, "blind_independent_test": False,
        "live": "NOT RUN", "environment_b": "NOT ACCESSED", "rq3": "DEFERRED",
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--private-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tuning", default="tuning-02")
    parser.add_argument("--selection", default="selection-01")
    parser.add_argument("--replay", default="replay-01")
    parser.add_argument("--full-test", default="full-01")
    args = parser.parse_args()
    write_new(args.output, compute(args.private_run, args.tuning, args.selection, args.replay, args.full_test))
