"""Recount sealed temporal development receipts without new model execution."""
from argparse import ArgumentParser
import importlib.util
from pathlib import Path
import sys

from course_final_rq1_closeout_v1 import verify_folder
from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN, refs_from
from course_integrated_hybrid_diagnostic_v1 import diagnostic_roster
from course_proof_first_closeout import BASE, OLD_V8_PIN, V7_PIN, V7_RESULTS, archived_rq2, preserve_matrix
from course_semantic_bench_v1 import immutable_requests
from course_socbed_v1 import pinned, read, sha
from course_temporal_development import DESIGN, DESIGN_PIN, existing_regressions, population, score
from course_verifier_recovery_v8_development import compile_views
from egis_soc.operational_runtime import ROOT, digest
from egis_soc.pds01.evidence_nli_compact_v1 import request_digest
from operational_readiness import write_new


MODULE = "src/egis_soc/course_temporal_composition.py"
ARCHIVE = BASE / "course-temporal-c1-source/course_temporal_composition.py"
PRIOR = ROOT / "experiments/course-proof-first-recovery-results-v1.json"
PRIOR_PIN = "9e255393d6f8ebd7ffd4533ca396f24ad17a5352aca6241c64893cd4a6f70170"


def development_receipt(cycle, phase):
    suffix = "opt" if phase == "optimization" else phase
    path = BASE / f"course-temporal-c{cycle}-{suffix}-01"
    manifest = verify_folder(path)
    result = read(path / "results.json")
    design = read(path / "design.json")
    requested, refs, source = population(phase, cycle)
    predictions = read(pinned(path / "predictions.json", read(path / "prediction-seal.json")["sha256"]))
    if (result["phase"] != phase or result["cycle"] != cycle or requested.keys() != predictions.keys()
            or design["proposal_sha256"] != DESIGN_PIN or design["fixture_sha256"] != sha(source)
            or design["reference_sha256"] != digest(refs)
            or design["request_sha256"] != digest({k: request_digest(r) for k, r in requested.items()})):
        raise ValueError("sealed_population_drift")
    report, guards = score(predictions, refs, result["compute"])
    guards["cohort_wall_budget"] = result["wall_seconds"] <= 480
    if report != result["report"] or guards != result["guards"]:
        raise ValueError("sealed_score_drift")
    return {"manifest_sha256": manifest, "design_sha256": sha(path / "design.json"),
            "implementation_sha256": design["source_sha256"][MODULE],
            "optimization_pin": design["optimization_manifest_sha256"], **result}


def cycle_one_regressions(pin):
    pinned(ARCHIVE, pin)
    spec = importlib.util.spec_from_file_location("archived_temporal_c1", ARCHIVE)
    archived = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = archived
    spec.loader.exec_module(archived)
    old_v8 = BASE / "course-verifier-recovery-v8-20261208-01"
    if verify_folder(old_v8) != OLD_V8_PIN:
        raise ValueError("v8_manifest_drift")
    groups = diagnostic_roster()
    requests, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    groups["development-168"] = requests, refs_from("development")
    audit = {}
    for name, (requests, refs) in groups.items():
        previous = read(old_v8 / f"{name}-predictions.json")
        original, _ = compile_views(requests)
        regressions = 0
        for key, request in requests.items():
            proof = archived.prove(request, original[key].baseline)
            before = previous[key]["arms"]["v8-source-bound-hybrid"]
            regressions += proof is not None and proof.label != before and before == refs[key]["label"]
        audit[name] = {"pairs": len(requests), "correct_to_wrong": regressions}
    return audit


def closeout(path):
    pinned(DESIGN, DESIGN_PIN)
    pinned(PRIOR, PRIOR_PIN)
    previous = read(pinned(V7_RESULTS, V7_PIN))
    candidate = read(pinned(V7_RESULTS.with_name("course-rq1-path-c-v1-candidate-lock.json"),
                            previous["candidate_sha256"]))
    for item, checksum in candidate["source_sha256"].items():
        pinned(ROOT / item, checksum)
    v7_manifest = verify_folder(BASE / "course-rq1-path-c-v1-20261207-01-replay")
    if v7_manifest != previous["receipts"]["replay_manifest_sha256"]:
        raise ValueError("v7_manifest_drift")
    receipts = {}
    for cycle in (1, 2):
        opt, screen = (development_receipt(cycle, phase) for phase in ("optimization", "selection"))
        if opt["manifest_sha256"] != screen["optimization_pin"] or opt["implementation_sha256"] != screen["implementation_sha256"]:
            raise ValueError("optimization_selection_source_drift")
        receipts[str(cycle)] = {"optimization": opt, "selection": screen}
    first = cycle_one_regressions(receipts["1"]["selection"]["implementation_sha256"])
    second = existing_regressions()
    forbidden = sum(item["correct_to_wrong"] for item in second.values())
    prior = read(PRIOR)
    # Preserve original matrix rows, including unchanged threshold operators.
    matrix = preserve_matrix(previous)
    latest = receipts["2"]["selection"]
    selected = latest["screen_pass"] and forbidden == 0
    updates = {
        "L01": "Bounded new temporal forms audited; historical coverage not measured.",
        "L05": "See both fresh temporal and non-temporal S/C abstention counts; no historical claim.",
        "L08": "Explicit operand events, locus, clocks, precision, and polarity proved only within the supported grammar.",
        "L12": "Scoped multi-record witnesses and exact compound obligations; no unsupported join.",
        "L21": "See the paired exact-structure ablation; temporal decisions themselves are deterministic.",
        "L24": "Development screen plus unchanged legacy route is a prerequisite, not a frozen candidate.",
        "L25": "Historical V7 failure not reopened; legacy development audit is not historical replay.",
        "L38": "Archived RQ2 exact forks checked with no replay on this implementation.",
    }
    limits = [row | {"temporal_update": updates.get(row["id"])} for row in prior["limitations"]]
    if len(limits) != 43:
        raise ValueError("limitations_population_drift")
    write_new(path, {"scope": "D052_DEVELOPMENT_ONLY_NO_CANDIDATE_LOCK", "proposal_sha256": DESIGN_PIN,
              "development_eligible": selected, "candidate_sha256": None,
              "rq1": "NOT RUN", "rq2": "NOT RUN", "confirmatory_h1_h2": "NOT ESTABLISHED",
              "v7_gate_counts_retained": previous["quality_gate_counts"],
              "cycles": receipts, "cycle_one_exposed_development_audit": first,
              "cycle_two_exposed_development_audit": second,
              "verified_older_rq2": archived_rq2(previous), "original_59_gate_matrix": matrix,
              "limitations": limits})
    print("Recount PASS; development eligibility:", selected, "; RQ1/RQ2 NOT RUN")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    closeout(parser.parse_args().output)
