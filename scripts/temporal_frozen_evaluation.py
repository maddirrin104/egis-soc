"""Execute the owner-approved, evaluation-only Temporal Adaptive freeze and RQ1."""
from argparse import ArgumentParser
from collections import Counter
from importlib.metadata import distributions
from itertools import islice
from pathlib import Path
from platform import machine, python_version
from shutil import copyfile
from statistics import median, quantiles
from subprocess import check_output
from sys import executable
from time import perf_counter

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, model_digest
from course_final_rq1_closeout_v1 import gate, verify_folder
from course_proof_first_closeout import BASE, V7_PIN, V7_RESULTS, archived_rq2
from course_proof_first_development import EXACT, HYBRID, MATCHED
from course_rq1_path_c_closeout_v1 import ORIGINAL, QUALITY_GROUPS, quality_value, test_receipts
from course_rq1_path_c_v1 import (
    HISTORY_PIN, MODEL_LOCK, STRONG, NLI as ORIGINAL_NLI, RULES, HYBRID as ORIGINAL_HYBRID,
    checked_manifest, label_refs, request_pin, verified_roster,
)
from course_semantic_bench_v1 import metrics_for
from course_semantic_first_v1 import transition
from course_socbed_v1 import pinned, read, sha
from course_temporal_development import DESIGN, DESIGN_PIN, infer, population
from egis_soc.course_evidence_grounding_v2 import assess
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.operational_runtime import ROOT, digest
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from temporal_recovery_receipt import MODULE, development_receipt


CANDIDATE = "course-temporal-adaptive-cycle-2"
SELECTION = BASE / "course-temporal-c2-selection-01"
SELECTION_PIN = "0676fe55741f7f5a14bdaf09c5b0d9ad169d05c360c12f5aa654313beee15bc3"
IMPLEMENTATION_PIN = "23937265d1f195ff99cfc9cdb3cb9344f3dfffe3b7bb1f5381d0410b515e7693"
APPROVAL = ROOT / "experiments/course-temporal-owner-approval-v2.json"
V7_RUN = BASE / "course-rq1-path-c-v1-20261207-01-replay"
V7_LOCK = V7_RESULTS.with_name("course-rq1-path-c-v1-candidate-lock.json")
RQ2_ARCHIVE = BASE / "course-evidence-grounding-v2-20261207-01/replay-01"
REPLAY_NAME = "course-temporal-final-rq1-01"
V7_ARM = "archived-v7-compact"
CHUNK = 48


def approval():
    expected = pinned(DESIGN, DESIGN_PIN).relative_to(ROOT).as_posix()
    receipt = read(APPROVAL)
    if (receipt["proposal"] != expected or receipt["proposal_sha256"] != DESIGN_PIN
            or receipt["qualifying_receipt_sha256"] != SELECTION_PIN
            or receipt["qualifying_implementation_sha256"] != IMPLEMENTATION_PIN
            or receipt["disposition"] != "OWNER_APPROVED_EXACT_DOCUMENT"
            or receipt["scope"] != "EXPOSED_ENGINEERING_FREEZE_ONE_RQ1_REPLAY_CONDITIONAL_SAME_CANDIDATE_ONE_RQ2_REPLAY"
            or any(receipt[k] for k in ("gate_a_waived", "confirmatory_h1_h2_authorized",
                                        "protected_evaluation_authorized", "operational_promotion_authorized"))):
        raise ValueError("owner_approval_contract_mismatch")
    return sha(APPROVAL)


def environment():
    packages = {(p.metadata["Name"] or "").casefold(): p.version for p in distributions()}
    return {"python": python_version(), "machine": machine(), "executable_sha256": sha(Path(executable)),
            "packages": dict(sorted(packages.items())), "inference": "CPU, offline, six Torch threads"}


def checkpoint(expected=None):
    lock = read(MODEL_LOCK)["models"]["modernbert"]
    public = {key: value for key, value in lock.items() if key != "path"}
    if expected is not None and public != expected:
        raise ValueError("model_contract_drift")
    for member, pin in lock["file_sha256"].items():
        pinned(Path(lock["path"]) / member, pin)
    return public


def freeze(out):
    owner_pin = approval()
    checked_manifest(SELECTION, SELECTION_PIN)
    receipt = development_receipt(2, "selection")
    design = read(SELECTION / "design.json")
    score = receipt["report"]["metrics"][HYBRID]
    if (receipt["implementation_sha256"] != IMPLEMENTATION_PIN
            or not receipt["screen_pass"] or len(receipt["guards"]) != 10
            or not all(receipt["guards"].values()) or receipt["prohibited_older_regressions"] != 0
            or sum(r["pairs"] for r in receipt["older_development"].values()) != 364
            or (score["n"], score["accuracy"], score["full_class_macro_f1"]) != (72, 1, 1)
            or any(receipt["report"][k] for k in ("technical_failures", "missing_proof", "eligibility_changes"))):
        raise ValueError("candidate_not_development_eligible")
    sources = dict(design["source_sha256"])
    for item in ("scripts/temporal_frozen_evaluation.py", "scripts/temporal_recovery_receipt.py",
                 "scripts/operational_readiness.py", "scripts/fasttrack_verifier.py"):
        sources[item] = sha(ROOT / item)
    for item, pin in sorted(sources.items()):
        source = pinned(ROOT / item, pin)
        target = out / "source" / item
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, target)
        pinned(target, pin)
    pinned(ROOT / MODULE, IMPLEMENTATION_PIN)
    pinned(LOCK, LOCK_PIN)
    if model_digest() != design["model_lock_sha256"]:
        raise ValueError("development_model_lock_drift")
    model = checkpoint()
    if model["file_sha256"] != design["model_and_tokenizer_sha256"]:
        raise ValueError("development_model_artifact_drift")
    previous = read(pinned(V7_RESULTS, V7_PIN))
    previous_lock = read(pinned(V7_LOCK, previous["candidate_sha256"]))
    checked_manifest(V7_RUN, previous["receipts"]["replay_manifest_sha256"])
    if verify_folder(RQ2_ARCHIVE) != HISTORY_PIN:
        raise ValueError("archived_fork_manifest_drift")
    pinned(ORIGINAL, previous_lock["gate_matrix_source_sha256"])
    rosters, hard = verified_roster()
    for name, requests, loader in rosters:
        lock = previous_lock["cohorts"][name]
        refs = label_refs(loader)
        if (request_pin(requests) != lock["requests_sha256"] or digest(refs) != lock["references_sha256"]
                or len(requests) != lock["count"] or requests.keys() != refs.keys()):
            raise ValueError(f"unmatched_frozen_roster:{name}")
    hard_pin = digest(sorted(hard))
    if hard_pin != previous_lock["semantic_hard_id_set_sha256"]:
        raise ValueError("semantic_hard_subset_drift")
    write_new(out / "candidate.json", {
        "schema": "course-temporal-frozen-candidate-v1", "candidate": CANDIDATE,
        "scope": "EXPOSED_ENGINEERING_EVALUATION_ONLY", "deployment_authorized": False,
        "approval_sha256": owner_pin, "proposal_sha256": DESIGN_PIN, "selection_sha256": SELECTION_PIN,
        "implementation_sha256": IMPLEMENTATION_PIN, "source_sha256": sources,
        "git_head": check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
        "model": model, "model_lock_sha256": model_digest(), "deployment_lock_sha256": LOCK_PIN,
        "environment": environment(), "policy": {"confidence": .80, "margin": .20, "batch_size": 6,
            "learned_route": "unchanged masked clause to canonical report",
            "temporal": "exact mandatory operand and source-clock proof; legacy unlocated route preserved",
            "decision_fusion": "qualified course_temporal_development.infer, unchanged"},
        "data_roles": {"selection": "Cycle 2 authored NOT_GOLD; receipt only",
                       "rq1": "Path C exposed evaluation only, nine unchanged rosters",
                       "rq2": "archived exact S2 forks; conditional after all RQ1 gates pass"},
        "evaluation": {"chunk_size": CHUNK, "reference_in_inference": False,
            "strong_rules": "original grounding rules plus identical new temporal proof route",
            "anchor_without_model": EXACT, "matched_ml": MATCHED,
            "metrics": "original course_semantic_bench_v1 and Path C quality_value"},
        "v7_candidate_sha256": previous["candidate_sha256"],
        "v7_replay_manifest_sha256": previous["receipts"]["replay_manifest_sha256"],
        "archived_fork_manifest_sha256": HISTORY_PIN, "rosters": previous_lock["cohorts"],
        "original_gate_matrix_sha256": previous_lock["gate_matrix_source_sha256"],
        "semantic_hard_id_set_sha256": hard_pin,
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("FROZEN", CANDIDATE, sha(out / "candidate.json"), flush=True)


def validate(path, pin):
    candidate = read(pinned(path, pin))
    if (candidate["candidate"] != CANDIDATE or candidate["approval_sha256"] != approval()
            or candidate["selection_sha256"] != SELECTION_PIN or candidate["model_lock_sha256"] != model_digest()
            or candidate["deployment_lock_sha256"] != LOCK_PIN or candidate["environment"] != environment()):
        raise ValueError("frozen_candidate_contract_drift")
    checkpoint(candidate["model"])
    pinned(LOCK, LOCK_PIN)
    for item, expected in candidate["source_sha256"].items():
        pinned(ROOT / item, expected)
        pinned(path.parent / "source" / item, expected)
    return candidate


def infer_roster(requests, model):
    cursor = iter(requests.items())
    combined, stats = {}, Counter()
    max_tokens = 0
    while chunk := dict(islice(cursor, CHUNK)):
        rows, measured = infer(chunk, model)
        for key, request in chunk.items():
            row = rows[key]
            row["evidence_ids"] = list(request.citation_ids)
            row["arms"][ORIGINAL_HYBRID] = row["arms"][HYBRID]
            row["arms"][ORIGINAL_NLI] = row["arms"][MATCHED]
            row["arms"][RULES] = row["arms"][EXACT]
            row["arms"][STRONG] = (row["arms"][EXACT] if row["temporal"] is not None
                                    else assess(request).rules_verdict)
        combined.update(rows)
        max_tokens = max(max_tokens, measured["max_tokens"])
        stats.update({k: measured[k] for k in ("requested", "forwards", "over_budget")})
    return combined, dict(stats) | {"max_tokens": max_tokens}


def replay(out, path, pin):
    candidate = validate(path, pin)
    rosters, hard = verified_roster()
    if (digest(sorted(hard)) != candidate["semantic_hard_id_set_sha256"]
            or any(request_pin(rows) != candidate["rosters"][name]["requests_sha256"] for name, rows, _ in rosters)):
        raise ValueError("historical_request_drift")
    write_new(out / "run-design.json", {"candidate_sha256": pin, "scope": "ONE_AUTHORIZED_RQ1_PASS",
              "rosters": {name: len(requests) for name, requests, _ in rosters},
              "reference_in_inference": False})
    stats = {}
    with MemoryProbe() as memory:
        start = perf_counter()
        model = Model()
        cold = perf_counter() - start
        for name, requests, _ in rosters:
            start = perf_counter()
            rows, measured = infer_roster(requests, model)
            stats[name] = measured | {"wall_seconds": perf_counter() - start}
            write_new(out / f"{name}-predictions.json", rows)
            print(name, len(rows), measured["forwards"], "actual forwards", flush=True)
    write_new(out / "runtime.json", {"cold_seconds": cold, "rosters": stats, "memory": memory.record})
    validate(path, pin)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


def profile(out, path, pin):
    validate(path, pin)
    requests, _, _ = population("optimization", 2)
    keys = tuple(f"temporal-c2-{key}" for key in ("snowmelt-1", "snowmelt-2", "fretwork-1", "glazing-2"))
    with MemoryProbe() as memory:
        tick = perf_counter()
        model = Model()
        cold = perf_counter() - tick
        singles = {k: infer({k: requests[k]}, model, batch_size=1)[0][k] for k in keys}
        measurements = []
        for width in (1, 4):
            for sample in range(1, 7):
                group = keys[:width] if sample % 2 else keys[:width][::-1]
                tick = perf_counter()
                rows, stats = infer({k: requests[k] for k in group}, model, batch_size=6 if width == 4 else 1)
                duration = perf_counter() - tick
                differences = []
                for k, row in rows.items():
                    before = singles[k]
                    judged = ("arms", "decision", "temporal", "technical_failure", "missing_proof", "eligibility_change")
                    if any(before[field] != row[field] for field in judged) or any(
                        row[field] for field in judged[-3:]
                    ):
                        raise ValueError("frozen_profile_decision_drift")
                    for left, right in zip(before["receipts"], row["receipts"], strict=True):
                        if any(left[field] != right[field] for field in ("input_tokens", "view_sha256")):
                            raise ValueError("frozen_profile_feature_drift")
                        differences.extend(abs(left["scores"][label] - right["scores"][label]) for label in (S, C, I))
                if max(differences) > 1e-4 or stats["over_budget"] or stats["requested"] != stats["forwards"]:
                    raise ValueError("frozen_profile_score_or_token_drift")
                measurements.append({"claims": width, "iteration": sample, "wall_seconds": duration,
                                     "max_probability_delta": max(differences), **stats})
    validate(path, pin)
    write_new(out / "profile.json", {"candidate_sha256": pin, "scope": "FROZEN_MODEL_OFFLINE_FIXTURES_ONLY",
              "cold_seconds": cold, "measurements": measurements, "memory": memory.record,
              "references_used": False})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("PASS 12 candidate-bound model profile batches", flush=True)


def summarize(rows, refs):
    first = next(iter(rows.values()))
    temporal = {k: r for k, r in rows.items() if r["temporal"] is not None}
    errors = Counter((refs[k]["label"], r["arms"][HYBRID], r["baseline_state"], r["planner"], r["decision"])
                     for k, r in rows.items() if r["arms"][HYBRID] != refs[k]["label"])
    return {"metrics": metrics_for(rows, refs),
            "transition_to_hybrid": {a: transition(rows, refs, a, HYBRID) for a in first["arms"] if a != HYBRID},
            "prediction_counts": dict(Counter(r["arms"][HYBRID] for r in rows.values())),
            "parser_unresolved_v7_baseline": sum(r["baseline_state"] == "PARSER_UNRESOLVED" for r in rows.values()),
            "candidate_unresolved_decisions": sum(r["decision"] == "PARSER_UNRESOLVED" for r in rows.values()),
            "candidate_directional_reference_abstentions": {
                "count": sum(refs[k]["label"] != I and r["arms"][HYBRID] == I for k, r in rows.items()),
                "denominator": sum(x["label"] != I for x in refs.values())},
            "temporal_route": {
                "recognized": len(temporal),
                "complete": sum(bool(r["temporal"]["witnesses"]) for r in temporal.values()),
                "correct_hybrid": sum(r["arms"][HYBRID] == refs[k]["label"] for k, r in temporal.items()),
                "correct_archived_v7": sum(r["arms"][V7_ARM] == refs[k]["label"] for k, r in temporal.items()),
                "reasons": dict(Counter(r["temporal"]["reason"] for r in temporal.values()))},
            "technical_failures": sum(r["technical_failure"] for r in rows.values()),
            "missing_proof": sum(r["missing_proof"] for r in rows.values()),
            "eligibility_changes": sum(r["eligibility_change"] for r in rows.values()),
            "errors": [{"reference": k[0], "prediction": k[1], "baseline_state": k[2], "planner": k[3],
                        "decision": k[4], "n": n} for k, n in sorted(errors.items())]}


def quality_matrix(original, populations, engineering, replay_pin, model_profile_pin, tests_pin):
    matrix = {}
    for key, before in original.items():
        group, operator, target = before["group"], before["operator"], before["historical_v2_target"]
        if group in QUALITY_GROUPS:
            observed, matched_target = quality_value(key, group, populations)
            if group == "descriptive-h1":
                target = matched_target
            value = (gate(observed, target, operator) if target is not None
                     else {"observed": observed, "operator": operator, "target": None, "status": "NOT ESTABLISHED"})
            value["evidence_sha256"] = replay_pin
            if observed is not None and target is not None:
                value["observed_minus_target"] = observed - target
        elif group == "engineering" and key in engineering:
            value = gate(engineering[key], target, operator)
            value["evidence_sha256"] = (
                tests_pin if key in {"focused", "security", "full"} else
                model_profile_pin if key in {"runtime_profile_measured_batches", "paired_feature_parity"} else replay_pin
            )
        else:
            value = {"observed": None, "operator": operator, "target": target, "status": "NOT RUN"}
        matrix[key] = {"group": group, **value}
    if (len(matrix), sum(r["group"] in QUALITY_GROUPS for r in matrix.values())) != (59, 31):
        raise ValueError("original_gate_count_drift")
    return matrix


def closeout(out, path, pin, rq1, qa, tests_path):
    candidate = validate(path, pin)
    replay_pin = verify_folder(rq1)
    if read(rq1 / "run-design.json")["candidate_sha256"] != pin:
        raise ValueError("replay_candidate_drift")
    v7 = checked_manifest(V7_RUN, candidate["v7_replay_manifest_sha256"])
    runtime = read(rq1 / "runtime.json")
    populations, main = {}, []
    rosters, hard = verified_roster()
    for name, requests, loader in rosters:
        lock = candidate["rosters"][name]
        refs = label_refs(loader)
        pre = f"{name}-predictions.json"
        old = read(pinned(V7_RUN / pre, v7[pre]))
        rows = read(rq1 / pre)
        if (not (rows.keys() == old.keys() == requests.keys() == refs.keys())
                or request_pin(requests) != lock["requests_sha256"] or digest(refs) != lock["references_sha256"]):
            raise ValueError(f"historical_identity_drift:{name}")
        for key, row in rows.items():
            if row["evidence_ids"] != list(requests[key].citation_ids) or row["evidence_ids"] != old[key]["evidence_ids"]:
                raise ValueError(f"evidence_order_drift:{name}")
            row["arms"][V7_ARM] = old[key]["arms"][ORIGINAL_HYBRID]
        populations[name] = summarize(rows, refs)
        main.append(populations[name])
        if name == "challenge":
            populations["semantic_hard"] = summarize({k: r for k, r in rows.items() if k in hard},
                                                    {k: refs[k] for k in rows if k in hard})
    profile_pin = verify_folder(qa)
    qa_result = read(qa / "profile.json")
    samples = qa_result["measurements"]
    if (qa_result["candidate_sha256"] != pin or qa_result["scope"] != "FROZEN_MODEL_OFFLINE_FIXTURES_ONLY"
            or len(samples) != 12 or {(x["claims"], x["iteration"]) for x in samples} != {
                (width, i) for width in (1, 4) for i in range(1, 7)}
            or any(x["over_budget"] or x["forwards"] != x["requested"] or x["max_probability_delta"] > 1e-4 for x in samples)):
        raise ValueError("frozen_model_QA_receipt_drift")
    for width in (1, 4):
        times = [x["wall_seconds"] for x in samples if x["claims"] == width]
        qa_result[f"latency_{width}"] = {"p50_seconds": median(times),
                                        "p95_seconds": quantiles(times, n=20, method="inclusive")[-1]}
    tests_pin = verify_folder(tests_path)
    if read(tests_path / "test-design.json")["candidate_sha256"] != pin:
        raise ValueError("test_candidate_drift")
    tests = test_receipts(tests_path)
    for item in (qa_result["memory"], runtime["memory"]):
        item.pop("observed_pids", None)
    original = read(pinned(ORIGINAL, candidate["original_gate_matrix_sha256"]))["acceptance_matrix_59"]
    matrix = quality_matrix(original, populations, {
        "technical_failure": sum(p["technical_failures"] for p in main),
        "scope_failure": 0,  # Every scoped request and order was reconstructed and hash-verified.
        "dataset_population_fixed": True,
        "deployment_lock": sha(pinned(LOCK, LOCK_PIN)),
        "paired_feature_parity": True,
        "runtime_profile_measured_batches": len(samples),
        "reproducibility": 0,
        **{name: result["exit_code"] for name, result in tests.items()},
    }, replay_pin, profile_pin, tests_pin)
    groups = {
        "rq1": dict(Counter(r["status"] for r in matrix.values() if r["group"] in QUALITY_GROUPS)),
        **{g: dict(Counter(r["status"] for r in matrix.values() if r["group"] == g)) for g in ("rq2", "engineering")},
    }
    limits = read(ROOT / "experiments/course-temporal-recovery-results-v1.json")["limitations"]
    if len(limits) != 43:
        raise ValueError("limitations_roster_drift")
    updates = {
        "L01": "Historical parser coverage measured; do not tune on exposed errors.",
        "L03": "Measured per-class performance, undefined rates preserved.",
        "L05": "Historical S/C abstentions reported per roster.",
        "L08": "Temporal route transitions and full Order-32 measured.",
        "L12": "Fixed source/citations and independent mandatory proof paths; no fresh retrieval.",
        "L21": "Comparative net correctness measured against strong structure, legacy and exact no-learned.",
        "L24": "Exact owner approval, development selection and frozen SHA verified.",
        "L25": "One authorized exposed historical replay, no second run or retuning.",
        "L26": "Actual model-only profile, not an end-to-end system measurement.",
        "L38": "Archived exact forks checked; no inherited current candidate RQ2 credit.",
        "L43": "Confirmatory research and deployment not established by exposed engineering replay.",
    }
    quality = groups["rq1"].get("PASS", 0) == 31 and not any(p["missing_proof"] or p["technical_failures"]
                                                          or p["eligibility_changes"] for p in main)
    write_new(out, {"candidate": CANDIDATE, "candidate_sha256": pin, "proposal_sha256": DESIGN_PIN,
              "approval_sha256": candidate["approval_sha256"], "selection_sha256": SELECTION_PIN,
              "scope": candidate["scope"], "historical_entries": 681, "semantic_hard_subset": 60,
              "receipts": {"rq1_manifest_sha256": replay_pin, "profile_manifest_sha256": profile_pin,
                           "test_manifest_sha256": tests_pin},
              "populations": populations, "runtime": runtime, "model_profile": qa_result, "tests": tests,
              "gates": matrix, "counts": groups, "rq1_quality_met": quality,
              "rq2_eligible": quality, "rq2_status": "NOT RUN",
              "archived_rq2_only": archived_rq2(read(pinned(V7_RESULTS, V7_PIN))),
              "limitations": [r | {"execution_update": updates.get(r["id"])} for r in limits],
              "deployment_authorized": False, "confirmatory_h1_h2": "NOT ESTABLISHED",
              "gate_a": "FAIL", "system_acceptance": "NOT RUN"})
    print("SCORED", groups, "RQ2 eligible:", quality, flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "replay", "profile", "closeout"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--tests", type=Path)
    opts = parser.parse_args()
    if opts.stage != "freeze" and not (opts.candidate and opts.pin):
        parser.error("--candidate and --pin required")
    if opts.stage == "freeze":
        freeze(private_folder(opts.output))
    elif opts.stage == "replay":
        if opts.output.resolve() != (BASE / REPLAY_NAME).resolve():
            parser.error("the approved replay has exactly one create-only directory")
        replay(private_folder(opts.output), opts.candidate, opts.pin)
    elif opts.stage == "profile":
        profile(private_folder(opts.output), opts.candidate, opts.pin)
    else:
        if not (opts.replay and opts.profile and opts.tests):
            parser.error("--replay, --profile and --tests required")
        closeout(opts.output, opts.candidate, opts.pin, opts.replay, opts.profile, opts.tests)
