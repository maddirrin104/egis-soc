"""Independent-fixture compatibility follow-up over identical sealed Model V2 scores."""
from argparse import ArgumentParser
from pathlib import Path

from course_final_rq1_closeout_v1 import verify_folder
from course_final_rq1_experiment_v1 import BASE, LOCK, LOCK_PIN, SPLIT, SPLIT_PIN, request_for, refs_from, scored
from course_opt_score_v1 import data_for
from course_prehomelab_evaluate_v1 import compare, fixed_roster, validate_selection
from course_semantic_bench_v1 import file_from, immutable_requests
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_final_rq1_verifier_v1 import DecisionPolicy
from egis_soc.course_proof_compatibility_v3 import VERSION, analyze, decide
from operational_readiness import file_pins, private_folder, write_new

SOURCE = Path("src/egis_soc/course_proof_compatibility_v3.py")
TESTS = Path("tests/test_course_proof_compatibility_v3.py")


def make_policy(selection):
    return DecisionPolicy(selection["minimum"], selection["margin"], VERSION)


def freeze(root, out):
    selected = root / "development/selected.json"
    selection_pin = sha(selected)
    config = validate_selection(selected, selection_pin)
    proof_receipt = read(root / "compatibility-repro.json")
    if (proof_receipt["source_frame_regression"]["v2"] != "insufficient"
            or proof_receipt["relative_order_reverse"]["legacy"] != "contradicted"):
        raise ValueError("development_reproduction_unverified")
    dev_pin = sha(root / "development/manifest.json")
    raw = read(file_from(root / "development", dev_pin, "development-raw-scores.json"))[config["backend"]]
    requests, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    if raw.keys() != requests.keys():
        raise ValueError("development_score_scope_mismatch")
    policy = make_policy(config)
    outputs = {key: decide(analyze(req), scored(raw[key], config["temperature"]), policy)
               for key, req in requests.items()}
    dev = compare(outputs, refs_from("development"))
    write_new(out / "development-results.json", dev)
    freeze = {
        "candidate": VERSION, "source_sha256": sha(SOURCE), "test_source_sha256": sha(TESTS),
        "runner_sha256": sha(Path(__file__)), "prior_selection_sha256": selection_pin,
        "reproduction_sha256": sha(root / "compatibility-repro.json"), "deployment_lock_sha256": LOCK_PIN,
        "prior_retrospective_manifest_sha256": sha(root / "retrospective/manifest.json"),
        "frozen_thresholds_inherited": True, "method": "independent authored software reproduction only",
        "role": "research-only second iteration; no release activation and no retrospective tuning",
    }
    write_new(out / "freeze.json", freeze)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("Compatibility candidate frozen", sha(out / "freeze.json"))


def reapply(request, prior, policy):
    finding = analyze(request)
    if list(finding.analysis.cited_evidence_ids) != prior["evidence_ids"]:
        raise ValueError("replay_cited_evidence_scope_mismatch")
    result = decide(finding, prior["semantic"], policy)
    if result["arms"]["V2"] != prior["arms"]["V2"]:
        raise ValueError("replay_changed_matched_ml_baseline")
    if (result["operational_fact_eligible"] != prior["operational_fact_eligible"]
            or (result["operational_fact_eligible"]
                and [list(key) for key in result["proof"]["fact_keys"]] != prior["proof"]["fact_keys"])):
        raise ValueError("compatibility_changed_frozen_operational_allowlist")
    return result


def repair_parity(inputs, directory, policy):
    traces = read(directory / "repair-predictions.json")
    data = {row["stem"]: data_for(snapshot) for row, snapshot, _ in inputs if row["arm"] == "s1"}
    checked = set()
    proofs = read(directory / "exact-forks.json")
    for stem, record in proofs.items():
        for cid in record["plans"]["novel4"]:
            trace = traces[cid]
            req = request_for(data[stem], cid, trace["claim"])
            reapply(req, trace["outcome"], policy)
            checked.add(cid)
    if checked != traces.keys():
        raise ValueError("repair_replay_scope_mismatch")
    return {"forks_verified": len(proofs), "repair_eligibility_equal": len(checked)}


def replay(root, freeze_path, freeze_pin, out):
    pinned(LOCK, LOCK_PIN)
    frozen = read(pinned(freeze_path, freeze_pin))
    if (frozen["candidate"] != VERSION or frozen["source_sha256"] != sha(SOURCE)
            or frozen["test_source_sha256"] != sha(TESTS) or frozen["runner_sha256"] != sha(Path(__file__))
            or frozen["deployment_lock_sha256"] != LOCK_PIN
            or frozen["reproduction_sha256"] != sha(root / "compatibility-repro.json")):
        raise ValueError("compatibility_freeze_mismatch")
    config = validate_selection(root / "development/selected.json", frozen["prior_selection_sha256"])
    old = root / "retrospective"
    pin = verify_folder(old)
    if pin != frozen["prior_retrospective_manifest_sha256"]:
        raise ValueError("compatibility_not_using_exact_sealed_scores")
    stages = read(file_from(old, pin, "retrospective-results.json"))
    policy = make_policy(config)
    roster, hard, newer, older = fixed_roster()
    outputs = {}
    for name, requests, _ in roster:
        prior = read(file_from(old, pin, f"{name}-predictions.json"))
        if requests.keys() != prior.keys():
            raise ValueError("compatibility_retrospective_roster_changed")
        outputs[name] = {key: reapply(req, prior[key], policy) for key, req in requests.items()}
        write_new(out / f"{name}-predictions.json", outputs[name])
    write_new(out / "prediction-seal.json", {"files_sha256": file_pins(out)})
    populations = {name: compare(outputs[name], refs()) for name, _, refs in roster}
    populations["semantic_hard"] = compare({key: row for key, row in outputs["challenge"].items() if key in hard},
                                          {key: row for key, row in refs_from("challenge").items() if key in hard})
    repair = {"latest": repair_parity(newer, old / "rq2-latest", policy),
              "historical": repair_parity(older, old / "rq2-historical", policy)}
    result = {
        "scope": "EXPOSED_POST_FREEZE_ENGINEERING_REPLAY_ONLY",
        "prior_retrospective_sha256": pin, "freeze_sha256": freeze_pin,
        "fresh_model_forwards": 0, "actual_model_scores_reused": sum(
            stage["inference"]["forwards"] for name, stage in stages["populations"].items() if name != "semantic_hard"),
        "population_comparisons": populations, "repair_parity": repair,
        "generator_and_verifier_operational_replay": "NOT RUN for v3; proven eligibility parity on prior v2 inputs",
        "candidate_only_no_deployment": True,
    }
    write_new(out / "summary.json", result)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("Compatibility F1", populations["challenge"]["metrics"]["V3"]["full_class_macro_f1"],
          "semantic-hard", populations["semantic_hard"]["metrics"]["V3"]["full_class_macro_f1"],
          "repair parity", repair)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "replay"))
    parser.add_argument("--sprint", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--freeze", type=Path)
    parser.add_argument("--pin")
    args = parser.parse_args()
    if not args.sprint.resolve().is_relative_to(BASE.resolve()):
        parser.error("private sprint root required")
    if args.action == "replay" and not (args.freeze and args.pin):
        parser.error("replay requires --freeze and --pin")
    out = private_folder(args.output)
    if args.action == "freeze":
        freeze(args.sprint, out)
    else:
        replay(args.sprint, args.freeze, args.pin, out)

