"""Profile the frozen model and score sealed Path C RQ1 predictions offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
from statistics import median, quantiles
from time import perf_counter, process_time

from course_final_rq1_closeout_v1 import gate, value
from course_integrated_hybrid_diagnostic_v1 import diagnostic_roster
from course_rq1_observation_profile_v1 import KEYS, ORDER_KEY, TOLERANCE
from course_rq1_path_c_v1 import (
    AGGREGATE, AGGREGATE_PIN, COMPARATORS, HISTORICAL, HISTORY_PIN, HYBRID, NLI, RULES, SCOPE,
    Model, checked_manifest, infer, label_refs, request_pin, validate_candidate, verified_roster,
)
from course_semantic_bench_v1 import metrics_for
from course_semantic_dataset_v1 import TRAINING, TRAINING_PIN
from course_semantic_first_v1 import transition
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_evidence_grounding_v2 import REFUTE, SUPPORT
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.operational_runtime import ROOT, digest, make_request
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new


QUALITY_GROUPS = {"frozen-model", "owner-objective", "useful-ml", "descriptive-h1", "controlled-200"}
ORIGINAL = ROOT / "experiments/course-integrated-hybrid-final-results-v1.json"
LIMITATIONS = ROOT / "experiments/course-integrated-hybrid-limitations-v1.json"
PROFILE_SCOPE = "FROZEN_MODEL_OFFLINE_FIXTURES_ONLY"
HISTORICAL_ARM = "historical-grounding-v2-hybrid"
FULL_SYSTEM_GATES = {"actual_offline_smoke", "offline_runtime_within_supervised_worker_limits"}
RETRIEVAL_GATES = {"retrieval_scope_violations", "retrieval_fields_truncated"}


def parity(reference, prediction):
    for field in ("arms", "views_sha256", "technical_failure", "scope_failure", "witnesses", "evidence_ids"):
        if prediction[field] != reference[field]:
            raise ValueError(f"batch_parity_drift:{field}")
    differences = []
    for key, old in reference["score_receipts"].items():
        new = prediction["score_receipts"][key]
        if old is None and new is None:
            continue
        if (old is None or new is None or not old["model_called"] or not new["model_called"]
                or old["input_tokens"] != new["input_tokens"] or old["scores"].keys() != new["scores"].keys()):
            raise ValueError("nonmatched_model_receipt")
        differences.extend(abs(old["scores"][label] - new["scores"][label]) for label in old["scores"])
    maximum = max(differences)
    if maximum > TOLERANCE:
        raise ValueError("batch_score_drift")
    return maximum


def profile(out, path, pin):
    candidate = validate_candidate(path, pin)
    fixtures, _ = diagnostic_roster()["grounding-v2-fixtures"]
    rows = []
    started = perf_counter()
    with MemoryProbe() as memory:
        model = Model()
        load_time = perf_counter() - started
        label_mapping = model.scorer.mapping
        individual = {}
        for key in KEYS:
            single, _ = infer({key: fixtures[key]}, model, candidate["candidate"], batch_size=1)
            individual[key] = single[key]
        for width in (1, 4):
            for iteration in range(1, 7):
                keys = KEYS[:width] if iteration % 2 else KEYS[:width][::-1]
                tick, cpu = perf_counter(), process_time()
                result, compute = infer({key: fixtures[key] for key in keys}, model, candidate["candidate"],
                                        batch_size=6 if width == 4 else 1)
                elapsed, used = perf_counter() - tick, process_time() - cpu
                if (compute["actual_forwards"] != compute["model_inputs"] or
                        any(r["technical_failure"] or r["scope_failure"] for r in result.values())):
                    raise ValueError("profile_technical_failure")
                rows.append({"claims": width, "iteration": iteration, "wall_seconds": elapsed, "cpu_seconds": used,
                             **compute, "max_probability_delta": max(
                                 parity(individual[k], row) for k, row in result.items())})
        ordered = fixtures[ORDER_KEY]
        reverse = make_request(ordered.data, ORDER_KEY, ordered.pair.claim, tuple(reversed(ordered.citation_ids)))
        order, _ = infer({"ordered": ordered, "reversed": reverse}, model, candidate["candidate"])
        outcomes = {key: row["arms"][HYBRID] for key, row in order.items()}
        if ordered.citation_ids == reverse.citation_ids or len(set(outcomes.values())) != 1:
            raise ValueError("authored_evidence_order_parity_failed")
    validate_candidate(path, pin)
    write_new(out / "profile.json", {"scope": PROFILE_SCOPE, "candidate_sha256": pin, "status": "PASS",
                                     "model_label_mapping": label_mapping, "measurements": rows,
                                     "cold_load_seconds": load_time, "model_memory": memory.record,
                                     "authored_order_outcomes": outcomes,
                                     "runner_sha256": sha(Path(__file__))})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


def summarize(predictions, refs):
    metrics = metrics_for(predictions, refs)
    for metric in metrics.values():
        counts = dict(zip(metric["prediction_columns"], map(sum, zip(*metric["confusion_matrix"])), strict=True))
        metric["prediction_counts"] = counts
        metric["insufficient_rate"] = counts[I] / metric["n"]
    error_groups = Counter((refs[key]["label"], row["arms"][HYBRID], row["reason"])
                           for key, row in predictions.items() if row["arms"][HYBRID] != refs[key]["label"])
    directional = [row for row in predictions.values() if row["arms"][HYBRID] in {S, C}]
    expected = {S: SUPPORT, C: REFUTE}
    return {
        "metrics": metrics,
        "transition_to_hybrid": {arm: transition(predictions, refs, arm, HYBRID)
                                 for arm in (*COMPARATORS, HISTORICAL_ARM)},
        "failure_counts": {key: sum(row[key] for row in predictions.values())
                           for key in ("technical_failure", "scope_failure", "eligibility_changed")},
        "abstained_decisive": {arm: sum(row["arms"][arm] == I and refs[key]["label"] in {S, C}
                                       for key, row in predictions.items()) for arm in metrics},
        "review_count": sum(row["review_required"] for row in predictions.values()),
        "grounding_trace": {
            "directional_predictions": len(directional),
            "directional_without_cited_witness": sum(not row["witnesses"] for row in directional),
            "directional_without_complete_or_bound_reason": sum(
                row["reason"] not in {expected[row["arms"][HYBRID]], "BOUND_ATTRIBUTE_SEMANTIC_ALIGNMENT"}
                for row in directional),
            "local_alignment_predictions": sum(
                row["reason"] == "BOUND_ATTRIBUTE_SEMANTIC_ALIGNMENT" for row in directional),
        },
        "model_error_reasons_descriptive_not_tuning_inputs": [
            {"reference": label, "prediction": pred, "reason": reason, "count": n}
            for (label, pred, reason), n in sorted(error_groups.items())],
    }


def quality_value(key, group, populations):
    challenge = populations["challenge"]
    if group == "useful-ml":
        return challenge["transition_to_hybrid"][key.removeprefix("contribution_vs_")]["net_correct"], None
    if group == "descriptive-h1":
        metric = key.removeprefix("hybrid_vs_matched_ml_")
        return value(challenge["metrics"][HYBRID], metric), value(challenge["metrics"][NLI], metric)
    name = next(name for name in populations if key.startswith(f"{name}_"))
    metric = key.removeprefix(f"{name}_")
    row = populations[name]["metrics"][HYBRID]
    if metric == "false_contradiction_non_c":
        return row["false_contradiction"]["value"], None
    if metric.endswith("_correct"):
        return row["per_class"][metric.removesuffix("_correct")]["recall"]["numerator"], None
    return value(row, metric), None


def assemble_matrix(original, populations, engineering):
    result = {}
    for key, row in original.items():
        group, op, target = (row[k] for k in ("group", "operator", "target_historical_v2"))
        if group == "rq2" or key in FULL_SYSTEM_GATES:
            current = {"status": "OUT OF SCOPE", "observed": None, "target": target, "operator": op}
        elif key in RETRIEVAL_GATES:
            current = {"status": "NOT RUN", "observed": None, "target": target, "operator": op,
                       "reason": "Fixed validated cited evidence; no new retrieval/packing run."}
        elif group == "engineering":
            current = gate(engineering[key], target, op)
        else:
            observed, matched_target = quality_value(key, group, populations)
            if group == "descriptive-h1":
                target = matched_target
            if target is None:
                current = {"status": "NOT ESTABLISHED", "observed": observed, "target": None, "operator": op}
            else:
                current = gate(observed, target, op)
            if observed is not None and target is not None:
                current["observed_minus_target"] = observed - target
        result[key] = {"group": group, "historical_v2": row["historical_v2"],
                       "historical_v2_target": row["target_historical_v2"], **current}
    if len(result) != 59 or sum(item["group"] in QUALITY_GROUPS for item in result.values()) != 31:
        raise ValueError("acceptance_matrix_size_drift")
    return result


def test_receipts(path):
    receipts = {}
    for name in ("focused", "security", "full"):
        exit_file, log = path / f"{name}.exit", path / f"{name}.log"
        code = int(exit_file.read_text(encoding="utf-8-sig").strip())
        content = log.read_text(encoding="utf-8-sig")
        match = re.search(r"Ran (\d+) tests?", content)
        if not match or (code == 0 and not re.search(r"^OK\s*$", content, re.MULTILINE)):
            raise ValueError(f"invalid_software_receipt:{name}")
        receipts[name] = {"exit_code": code, "tests": int(match[1]), "log_sha256": sha(log),
                          "exit_sha256": sha(exit_file)}
    return receipts


def checked_profile(path, pin):
    manifest_pin = sha(path / "manifest.json")
    checked_manifest(path, manifest_pin)
    data = read(path / "profile.json")
    expected = {(width, iteration) for width in (1, 4) for iteration in range(1, 7)}
    rows = data["measurements"]
    if (data["candidate_sha256"] != pin or data["status"] != "PASS" or data["scope"] != PROFILE_SCOPE
            or {(r["claims"], r["iteration"]) for r in rows} != expected or len(rows) != 12
            or any(r["max_probability_delta"] > TOLERANCE or r["over_budget"] or
                   r["actual_forwards"] != r["model_inputs"] for r in rows)):
        raise ValueError("profile_receipt_drift")
    data["summary_by_claims"] = {}
    for width in (1, 4):
        selected = [r for r in rows if r["claims"] == width]
        times = [r["wall_seconds"] for r in selected]
        data["summary_by_claims"][width] = {
            "p50_wall_seconds": median(times), "p95_wall_seconds_interpolated": quantiles(
                times, n=20, method="inclusive")[-1],
            "model_inputs_per_second": sum(r["actual_forwards"] for r in selected) / sum(times)}
    data["model_memory"].pop("observed_pids", None)
    return data, manifest_pin


def closeout(out, candidate_path, pin, replay_path, profile_path, validation_path):
    candidate = validate_candidate(candidate_path, pin)
    replay_pin = sha(replay_path / "manifest.json")
    checked_manifest(replay_path, replay_pin)
    if read(replay_path / "run-design.json")["candidate_sha256"] != pin:
        raise ValueError("wrong_replay_candidate")
    runtime = read(replay_path / "runtime.json")
    runtime["memory"].pop("observed_pids", None)
    hardware_profile, profile_pin = checked_profile(profile_path, pin)
    tests = test_receipts(validation_path)
    history = read(pinned(HISTORICAL / "manifest.json", HISTORY_PIN))["files_sha256"]
    roster, hard = verified_roster()
    if digest(sorted(hard)) != candidate["semantic_hard_id_set_sha256"]:
        raise ValueError("semantic_hard_membership_drift")
    populations = {}
    for name, requests, loader in roster:
        member = f"{name}-predictions.json"
        rows = read(replay_path / member)
        previous = read(pinned(HISTORICAL / member, history[member]))
        refs = label_refs(loader)
        lock = candidate["cohorts"][name]
        if (rows.keys() != refs.keys() or rows.keys() != previous.keys() or rows.keys() != requests.keys()
                or request_pin(requests) != lock["requests_sha256"] or digest(refs) != lock["references_sha256"]):
            raise ValueError(f"unmatched_population:{name}")
        for key, row in rows.items():
            if (row["evidence_ids"] != list(requests[key].citation_ids)
                    or row["evidence_ids"] != previous[key]["evidence_ids"]
                    or not set(row["witnesses"]) <= set(row["evidence_ids"])):
                raise ValueError(f"unmatched_evidence:{name}")
            row["arms"][HISTORICAL_ARM] = previous[key]["arms"]["V3"]
        stats = runtime["measurements"][name]
        if stats["actual_forwards"] < 2 * len(rows) - stats["over_budget"]:
            raise ValueError(f"insufficient_actual_forward_receipt:{name}")
        populations[name] = summarize(rows, refs)
        if name == "challenge":
            populations["semantic_hard"] = summarize({key: r for key, r in rows.items() if key in hard},
                                                    {key: ref for key, ref in refs.items() if key in hard})
    aggregate = read(pinned(AGGREGATE, AGGREGATE_PIN))
    original = read(pinned(ORIGINAL, candidate["gate_matrix_source_sha256"]))
    limitations = read(pinned(LIMITATIONS, aggregate["prior_input_pins"][LIMITATIONS.relative_to(ROOT).as_posix()]))
    training = aggregate["training"]
    train_files = read(pinned(TRAINING / "manifest.json", TRAINING_PIN))["files_sha256"]
    if TRAINING_PIN != training["manifest_sha256"]:
        raise ValueError("training_manifest_contract_drift")
    pinned(TRAINING / "training-pairs.jsonl", training["pairs_sha256"])
    if train_files["training-pairs.jsonl"] != training["pairs_sha256"]:
        raise ValueError("training_pairs_pin_drift")
    main = [row for name, row in populations.items() if name != "semantic_hard"]
    # These unchanged dataset gates use the pinned audited roster, not a new acquisition or fit.
    historic_gates = original["acceptance_matrix_59"]
    engineering = {
        "technical_failure": sum(row["failure_counts"]["technical_failure"] for row in main),
        "scope_failure": sum(row["failure_counts"]["scope_failure"] for row in main),
        "dataset_population_fixed": historic_gates["dataset_population_fixed"]["historical_v2"]["observed"],
        "dataset_exact_development_overlap": historic_gates["dataset_exact_development_overlap"]["historical_v2"]["observed"],
        "deployment_lock": candidate["deployment_lock_sha256"],
        "paired_feature_parity": True,
        "actual_fixed_training_rows": training["count"],
        "runtime_profile_measured_batches": len(hardware_profile["measurements"]),
        "reproducibility": 0,
        **{name: test["exit_code"] for name, test in tests.items()},
    }
    matrix = assemble_matrix(historic_gates, populations, engineering)
    engineering_out = {key: item for key, item in matrix.items() if item["group"] == "engineering"}
    quality_counts = Counter(item["status"] for item in matrix.values() if item["group"] in QUALITY_GROUPS)
    quality_met = quality_counts["PASS"] == 31
    grounding_exceptions = sum(
        p["grounding_trace"]["directional_without_cited_witness"]
        + p["grounding_trace"]["directional_without_complete_or_bound_reason"] for p in main
    )
    blocker_codes = {"L05": "MEASURED_RESIDUAL_ABSTENTION", "L21": "MATCHED_LOCAL_ML_MEASURED",
                     "L23": "DEVELOPMENT_SATURATION_REMAINS", "L24": "PATH_C_FREEZE_COMPLETE_NOT_INDEPENDENT",
                     "L25": "EXPOSED_RETROSPECTIVE_MEASURED_NOT_USED_FOR_TUNING",
                     "L28": "NOT_GOLD_UNCHANGED", "L31": "INDEPENDENT_SELECTION_AND_TEST_STILL_BLOCKED",
                     "L32": "NATURAL_CLASS_COVERAGE_UNCHANGED"}
    write_new(out, {
        "schema": "course-rq1-path-c-engineering-results-v1", "scope": SCOPE,
        "candidate": candidate["candidate"], "candidate_sha256": pin, "confirmatory_h1": "NOT ESTABLISHED",
        "model_quality": "MODEL_QUALITY_TARGET_MET" if quality_met else "MODEL_QUALITY_TARGET_NOT_MET",
        "model_level_ready": quality_met and grounding_exceptions == 0 and all(
            item["status"] == "PASS" for key, item in engineering_out.items()
            if key not in FULL_SYSTEM_GATES | RETRIEVAL_GATES),
        "deployment_authorized": False, "gate_a": "FAIL", "historical_entries": 681,
        "semantic_hard_subset": 60, "populations": populations, "runtime": runtime, "profile": hardware_profile,
        "software_tests": tests, "quality_gate_counts": dict(quality_counts),
        "engineering_gate_counts": dict(Counter(item["status"] for item in engineering_out.values())),
        "acceptance_matrix_59": matrix,
        "receipts": {"replay_manifest_sha256": replay_pin, "profile_manifest_sha256": profile_pin,
                     "archived_baseline_manifest_sha256": HISTORY_PIN, "candidate_manifest_sha256": sha(
                         candidate_path.parent / "manifest.json")},
        "engineering_evidence_scope": {
            "paired_feature_parity": "shared in-process model scores; separately measured singleton/batch parity",
            "dataset_population_fixed": "unchanged pin-bound audited inventory, no new acquisition",
            "dataset_exact_development_overlap": "prior exact training/development audit only, not independence",
            "actual_fixed_training_rows": "verified unchanged training manifest and pair file, no fresh fit",
            "reproducibility": "recomputed scores from sealed predictions and original references without replaying inference",
            "retrieval": "fixed cited input scope validated; no fresh retrieval or packing measurement",
        },
        "limitations": {"inherited_sha256": sha(LIMITATIONS), "inherited_count": len(limitations["limitations"]),
                        "priority_updates": blocker_codes},
    })
    print("Sealed closeout", sha(out), "31 quality gates", dict(quality_counts), flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("profile", "closeout"))
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--validation", type=Path)
    args = parser.parse_args()
    if args.stage == "profile":
        profile(private_folder(args.output), args.candidate, args.pin)
    else:
        if None in (args.replay, args.profile, args.validation):
            parser.error("closeout requires --replay, --profile, and --validation")
        closeout(args.output, args.candidate, args.pin, args.replay, args.profile, args.validation)
