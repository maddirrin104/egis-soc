"""Opt-in existing fixture transport with real Qwen and the sealed proof-first verifier."""
from argparse import ArgumentParser
from functools import partial
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import course_opt_operational_v1 as harness
from course_final_rq1_experiment_v1 import CandidateModel, validate_selection
from course_opt_logon_fixture_v1 import LogonFixture
from course_socbed_v1 import read
from egis_soc.course_optimization_v1 import ObservationGenerator, pack, rank
from egis_soc.course_optimization_verifier_v1 import rank_facts
from egis_soc.homelab_admission_v1 import ROLE, OperationalRetriever
from egis_soc.homelab_runtime_v1 import readiness
from egis_soc.operational_runtime import PRIVATE, QUERY, digest, parse_claims
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from operational_readiness import file_pins, private_folder, write_new

MODE = "course-final-rq1-v1-fixture-review-only"


def run_selected(argument, phase, *, policy_path, policy_pin):
    if not policy_path.resolve().is_relative_to((PRIVATE / "development-experiments-v1").resolve()):
        raise PermissionError("candidate_policy_private_path_required")
    start = perf_counter()
    phase("source")
    admission, incident_id, tenant_id, approved = argument
    scope = {"incident_id": incident_id, "tenant_id": tenant_id}
    data = admission.load()
    if (data.incident_id, data.tenant_id) != (incident_id, tenant_id):
        raise PermissionError("proof_first_worker_scope_mismatch")
    phase("service")
    runtime, guard = readiness(approved)
    policy = validate_selection(policy_path, policy_pin)
    phase("models")
    tick = perf_counter()
    model = CandidateModel(policy, Path(policy["training_path"]), policy["training_pin"])
    timings = {"model_load": perf_counter() - tick}
    phase("retrieval")
    tick = perf_counter()
    retriever = OperationalRetriever(data)
    _, _, anchors, _ = rank(retriever, QUERY, **scope)
    evidence, packing = pack(anchors)
    if not evidence:
        raise ValueError("no_approved_fixture_evidence")
    evidence_ids = {event["evidence_id"] for event in evidence}
    timings["retrieval"] = perf_counter() - tick

    phase("generation")
    tick = perf_counter()
    generator = ObservationGenerator(guard)
    draft = parse_claims(generator.claims(evidence, runtime), evidence_ids)
    if not generator.last_diagnostics.get("model_called"):
        raise ValueError("actual_generation_unobserved")
    timings["generation"] = perf_counter() - tick

    def assess(claims):
        requests = {}
        for cid, row in claims.items():
            if not row["citation_ids"] or not set(row["citation_ids"]) <= evidence_ids:
                raise PermissionError("unretrieved_fixture_citation")
            requests[cid] = retriever.request(cid, row["text"], row["citation_ids"])
        rows = []
        for cid, decision in model.infer(requests).items():
            if decision["operational_fact_eligible"]:
                state = "EVIDENCE_PROVEN"
            elif decision["arms"]["V3"] == "contradicted":
                state = "EVIDENCE_REFUTED"
            elif decision["arms"]["V3"] == "supported":
                state = "SEMANTIC_HYPOTHESIS_NOT_CONFIRMED"
            else:
                state = "INSUFFICIENT"
            rows.append({"claim_id": cid, **claims[cid], "state": state, "semantic": decision["semantic"],
                         "trace": {"origin": decision["origin"], "reason": decision["reason"],
                                   "prediction": decision["arms"]["V3"], "review_required": True,
                                   "automatic_admissible": False,
                                   "evidence_ids": list(decision["proof"]["evidence_ids"]),
                                   "fact_keys": decision["proof"]["fact_keys"]}})
        return rows

    phase("verification")
    tick = perf_counter()
    claims = assess({f"PF-C-{i}": row for i, row in enumerate(draft["claims"], 1)})
    covered = {key for row in claims if row["state"] == "EVIDENCE_PROVEN" for key in row["trace"]["fact_keys"]}
    timings["verification"] = perf_counter() - tick
    tick = perf_counter()
    facts, chosen, _ = rank_facts(evidence, covered, cap=4)
    original_omissions = [fact.record for fact in facts if fact.key not in covered]
    repair_rows = assess({f"PF-R-{i}": {"text": fact.claim, "citation_ids": [fact.key[0]]}
                          for i, fact in enumerate(chosen, 1)})
    repairs = []
    for index, row in enumerate(repair_rows, 1):
        used = row["state"] == "EVIDENCE_PROVEN"
        if used:
            covered.update(row["trace"]["fact_keys"])
        repairs.append({"iteration": index, "included_in_draft": used, "reverification": row})
    claims.extend(repair_rows)
    timings["repair_and_reverification"] = perf_counter() - tick
    phase("finalize")
    return {**scope, "mode": MODE, "config_sha256": runtime.sha256, "semantic_policy_sha256": policy_pin,
            "semantic_backend": policy["backend"], "input_scope": ROLE, "admission_sha256": data.manifest_sha256,
            "evidence": plain(evidence), "evidence_sha256": digest(evidence), "retrieval_packing": packing,
            "admitted_evidence_count": len(data.events), "claims_for_review": claims, "repairs": repairs,
            "omissions_before": original_omissions,
            "omissions_after": [fact.record for fact in facts if fact.key not in covered],
            "uncertainties": draft["uncertainties"], "calibration": "DEVELOPMENT_ONLY_NOT_PRODUCTION_CALIBRATED",
            "generation": generator.last_diagnostics, "timings": timings, "total_seconds": perf_counter() - start,
            "actual_semantic_forwards": sum(c["semantic"]["model_called"] for c in claims),
            "review_status": "PENDING_ANALYST_REVIEW", "automatic_admission": False,
            "confirmed_incident_outcomes": []}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = private_folder(args.output)
    runner = partial(run_selected, policy_path=args.selection, policy_pin=args.pin)
    with patch.multiple(harness, MODE=MODE, run_optimized=runner, OperationalPilotTests=LogonFixture):
        harness.smoke(out)
    report = read(out / "analyst-report.json")
    if report["semantic_policy_sha256"] != args.pin or not report["actual_semantic_forwards"]:
        raise ValueError("frozen_candidate_forward_not_observed")
    write_new(out / "proof-first-runtime-receipt.json", {
        "status": "PASS", "selection_sha256": args.pin, "smoke_mode": MODE,
        "actual_semantic_forwards": report["actual_semantic_forwards"], "live": "NOT RUN",
        "files_sha256": file_pins(out),
    })


if __name__ == "__main__":
    main()
