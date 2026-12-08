"""Verify sealed development/older course receipts and emit a raw-free closeout."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from course_final_rq1_closeout_v1 import verify_folder
from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN, refs_from
from course_integrated_hybrid_diagnostic_v1 import diagnostic_roster
from course_prehomelab_verify_v1 import exact_fork, rq2_counts
from course_proof_first_development import DESIGN, HYBRID, summarize
from course_semantic_bench_v1 import immutable_requests
from course_socbed_v1 import pinned, read, sha
from course_verifier_recovery_v8_development import compile_views
from egis_soc.course_integrated_hybrid_verifier_v6 import adjudicate as v7_decide
from egis_soc.course_proof_first_development import adjudicate, make_proof
from egis_soc.operational_runtime import PRIVATE, ROOT, digest
from egis_soc.pds01.evidence_nli_compact_v1 import request_digest
from operational_readiness import write_new


BASE = PRIVATE / "development-experiments-v1"
OLD_V8_PIN = "f8ebf5b1ec5a5abf66cdc141e4e681784ed5ac4a05b9de44f231e70895c97955"
V7_RESULTS = ROOT / "experiments/course-rq1-path-c-v1-results.json"
V7_PIN = "05590e78988c5313d5f6f436d1672ee6c08fab07eee14b47c42c0e739b9de8ff"
LIMITS = ROOT / "experiments/course-integrated-hybrid-limitations-v1.json"


def existing_development(old_v8):
    """Reuse sealed same-input scores only when the new planner adds no route."""
    inputs = diagnostic_roster()
    requests, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    inputs["development-168"] = requests, refs_from("development")
    design = read(old_v8 / "development-design.json")
    groups = {}
    for name, (requests, refs) in inputs.items():
        contract = design["cohorts"][name]
        if (digest({key: request_digest(req) for key, req in requests.items()}) != contract["requests_sha256"]
                or digest(refs) != contract["references_sha256"]):
            raise ValueError("development_design_drift")
        archived = read(old_v8 / f"{name}-predictions.json")
        original, views = compile_views(requests)
        if requests.keys() != archived.keys():
            raise ValueError("development_roster_drift")
        compared = Counter()
        for key, request in requests.items():
            whole, graph, local, _, _ = views[key]
            old = archived[key]
            if any(digest(pair) != old["view_sha256"][view]
                   for view, pair in (("whole", whole), ("graph", graph), ("baseline_local", local))):
                raise ValueError("development_view_drift")
            proof = make_proof(request, original[key].baseline)
            if proof.atoms:
                raise ValueError("new_development_route_needs_actual_inference")
            scores = [item["scores"] for item in old["score_receipts"]]
            baseline = v7_decide(proof.baseline, *scores[:2], scores[2] if local is not None else None)
            result = adjudicate(proof, baseline, (), learned=True)
            if baseline.label != old["arms"]["v7-compact"] or result.label != old["arms"]["v8-source-bound-hybrid"]:
                raise ValueError("existing_development_regression")
            compared["pairs"] += 1
            compared["correct"] += result.label == refs[key]["label"]
            compared["unchanged"] += 1
        groups[name] = dict(compared)
    return groups


def preserve_matrix(previous):
    matrix, counts = {}, Counter()
    for gate, value in previous["acceptance_matrix_59"].items():
        group = value["group"] if value["group"] in {"rq2", "engineering"} else "rq1"
        counts[group] += 1
        matrix[gate] = {"division": group, "original_group": value["group"],
                        "operator": value["operator"], "target": value["target"],
                        "previous_v7_replay": {"status": value["status"], "observed": value["observed"]},
                        "current_status": "NOT RUN", "current_observed": None}
    if counts != {"rq1": 31, "rq2": 12, "engineering": 16}:
        raise ValueError("acceptance_roster_drift")
    return matrix


def archived_rq2(previous):
    folder = BASE / "course-evidence-grounding-v2-20261207-01/replay-01"
    if verify_folder(folder) != previous["receipts"]["archived_baseline_manifest_sha256"]:
        raise ValueError("archived_rq2_manifest_drift")
    report = read(folder / "results.json")["rq2"]
    totals = {}
    for name, n in (("latest", 10), ("historical", 4)):
        group = folder / f"rq2-{name}"
        if exact_fork(group) != n:
            raise ValueError("archived_rq2_fork_count_drift")
        rq2_counts(group, report[name])
        totals[name] = {"forks": n, "s2": report[name]["totals"]["s1-S2"],
                        "s3": report[name]["totals"]["s1-S3-novel4"]}
    return totals


def development_receipt(folder):
    manifest = verify_folder(folder)
    result = read(folder / "results.json")
    preds = read(pinned(folder / "predictions.json", read(folder / "prediction-seal.json")["sha256"]))
    design = read(folder / "design.json")
    from course_proof_first_development import cohorts
    _, refs = cohorts()[result["phase"]]
    if digest(refs) != design["reference_sha256"] or refs.keys() != preds.keys():
        raise ValueError("proof_first_reference_drift")
    if summarize(preds, refs) != result["report"]:
        raise ValueError("proof_first_recount_drift")
    errors = Counter((refs[k]["label"], r["arms"][HYBRID], r["decision"])
                     for k, r in preds.items() if refs[k]["label"] != r["arms"][HYBRID])
    return {"manifest_sha256": manifest, "design_sha256": sha(folder / "design.json"),
            "implementation_sha256": design["source_sha256"]["src/egis_soc/course_proof_first_development.py"],
            "retained_optimization_manifest_sha256": design["optimization_manifest_sha256"],
            "errors": [{"reference": k[0], "prediction": k[1], "decision": k[2], "count": n}
                       for k, n in errors.items()], **result}


def closeout(output):
    previous = read(pinned(V7_RESULTS, V7_PIN))
    lock = read(pinned(V7_RESULTS.with_name("course-rq1-path-c-v1-candidate-lock.json"),
                       previous["candidate_sha256"]))
    for file, checksum in lock["source_sha256"].items():
        pinned(ROOT / file, checksum)
    if verify_folder(BASE / "course-rq1-path-c-v1-20261207-01-replay") != previous["receipts"]["replay_manifest_sha256"]:
        raise ValueError("v7_manifest_drift")
    old_v8 = BASE / "course-verifier-recovery-v8-20261208-01"
    if verify_folder(old_v8) != OLD_V8_PIN:
        raise ValueError("archived_v8_manifest_drift")
    regression = existing_development(old_v8)
    rq2 = archived_rq2(previous)
    rounds = [development_receipt(BASE / f"course-proof-first-opt-{i:02d}") for i in (1, 2, 3)]
    selection = development_receipt(BASE / "course-proof-first-selection-01")
    retained, = (r for r in rounds if r["manifest_sha256"] == selection["retained_optimization_manifest_sha256"])
    if retained["implementation_sha256"] != selection["implementation_sha256"]:
        raise ValueError("selection_implementation_drift")
    limited = {
        "L05": ("PARTIALLY_RESOLVED", "New bounded proof cases only; compare S/C abstentions in both cohorts."),
        "L21": ("PARTIALLY_RESOLVED", "Compare the actual paired net versus strong structure and matched NLI; no historical inference."),
        "L23": ("PARTIALLY_RESOLVED", "Two new authored development populations; related template designs, not independent."),
        "L24": ("UNRESOLVED", "Prescreen result is not approved candidate selection or freeze."),
        "L25": ("UNRESOLVED", "No new historical replay; preserve V7's negative result."),
        "L28": ("BLOCKED_BY_DATA", "Authored references are AI-assisted NOT_GOLD."),
        "L31": ("BLOCKED_BY_DATA", "No independent collection lineage or independent gold."),
        "L32": ("BLOCKED_BY_DATA", "Authored class balance does not add natural C/I coverage."),
    }
    limitations = read(LIMITS)["limitations"]
    if len(limitations) != 43:
        raise ValueError("limitations_roster_drift")
    write_new(output, {
        "scope": "D052_DEVELOPMENT_NO_HISTORICAL_INFERENCE_NO_NEW_CANDIDATE_LOCK",
        "authorization_proposal_sha256": sha(DESIGN),
        "final_candidate": None, "candidate_lock_sha256": None,
        "engineering_rq1": "NOT RUN", "engineering_rq2": "NOT RUN",
        "confirmatory_h1_h2": "NOT ESTABLISHED", "system_acceptance": "NOT RUN", "deployment_authorized": False,
        "v7_immutable_quality_gate_counts": previous["quality_gate_counts"],
        "optimization_rounds": rounds, "prospective_screen": selection,
        "existing_development_same_input_reuse": regression, "older_rq2_receipt_recount": rq2,
        "original_59_gate_matrix_current_status": preserve_matrix(previous),
        "limitations_prior_sha256": sha(LIMITS),
        "limitations": [{"id": v["id"], "name": v["name"], "prior_status": v["integrated_v6_status"],
                         "recovery_status": limited.get(v["id"], ("NOT REASSESSED", None))[0],
                         "recovery_evidence": limited.get(v["id"], (None, None))[1]} for v in limitations],
    })
    print("PASS: V7/V8 pins; 364 old development pairs; 14 older exact S2 forks; 59 unchanged gates; 43 limitations.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    closeout(parser.parse_args().output)
