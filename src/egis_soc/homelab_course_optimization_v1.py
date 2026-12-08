"""Explicit, review-only operational worker for the course optimization candidate.

Use the existing authenticated app's operational_runner entry point. This is
not the deployment default and does not open a connector or change admission.
"""
from time import perf_counter

from egis_soc.course_optimization_v1 import ObservationGenerator, pack, rank
from egis_soc.course_optimization_verifier_v1 import rank_facts, verify
from egis_soc.homelab_admission_v1 import ROLE, OperationalRetriever
from egis_soc.homelab_runtime_v1 import readiness
from egis_soc.operational_runtime import QUERY, digest, parse_claims
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.pds01.semantic_rules_v6 import SemanticRules
from egis_soc.w8_actual import LocalOnlyNLIBackend

MODE = "course-defensive-optimization-v2-review-only"
REPAIR_BUDGET = 4


def run_optimized(argument, phase):
    import torch

    total_start = perf_counter()
    admission, incident_id, tenant_id, approved = argument
    scope = {"incident_id": incident_id, "tenant_id": tenant_id}
    phase("source")
    data = admission.load()
    if (data.incident_id, data.tenant_id) != (incident_id, tenant_id):
        raise PermissionError("operational_job_scope_mismatch")
    phase("service")
    config, guard = readiness(approved)
    phase("models")
    torch.set_num_threads(config.record["torch_threads"])
    before = perf_counter()
    backend = LocalOnlyNLIBackend()
    rules = SemanticRules()
    timings = {"nli_load": perf_counter() - before}

    phase("retrieval")
    before = perf_counter()
    retriever = OperationalRetriever(data)
    _, _, anchors, _ = rank(retriever, QUERY, **scope)
    context, packing = pack(anchors)
    timings["retrieval"] = perf_counter() - before
    if not context:
        raise ValueError("no_scoped_operational_evidence")
    ids = {event["evidence_id"] for event in context}

    phase("generation")
    before = perf_counter()
    generator = ObservationGenerator(guard)
    draft = parse_claims(generator.claims(context, config), ids)
    timings["generation"] = perf_counter() - before
    if generator.last_diagnostics.get("model_called") is not True:
        raise ValueError("operational_generation_not_executed")

    phase("verification")

    def assess(claim_id, claim):
        citations = claim["citation_ids"]
        if not set(citations) <= ids:
            raise PermissionError("operational_unretrieved_citation")
        row = verify(retriever.request(claim_id, claim["text"], citations), backend, rules)
        prediction, origin = row["arms"]["V3"], row["origin"]
        state = {"supported": "EVIDENCE_PROVEN", "contradicted": "EVIDENCE_REFUTED",
                 "insufficient": "INSUFFICIENT"}[prediction]
        if origin == "semantic_hypothesis":
            state = "SEMANTIC_HYPOTHESIS_NOT_CONFIRMED"
        return {"claim_id": claim_id, **claim, "state": state, "semantic": row["nli_scores"],
                "trace": {"prediction": prediction, "origin": origin, "reason": row["reason"],
                          "review_required": True, "automatic_admissible": False,
                          "evidence_ids": list(row["proof"]["evidence_ids"]),
                          "fact_keys": row["proof"]["fact_keys"]}}

    before = perf_counter()
    claims = [assess(f"OPT-C-{index}", claim) for index, claim in enumerate(draft["claims"], 1)]
    timings["verification"] = perf_counter() - before
    covered = {key for row in claims if row["state"] == "EVIDENCE_PROVEN"
               for key in row["trace"]["fact_keys"]}
    before = perf_counter()
    facts, chosen, _ = rank_facts(context, covered, cap=REPAIR_BUDGET)
    unresolved_before = [fact.record for fact in facts if fact.key not in covered]
    repairs = []
    for i, fact in enumerate(chosen, 1):
        checked = assess(f"OPT-R-{i}", {"text": fact.claim, "citation_ids": [fact.key[0]]})
        used = checked["state"] == "EVIDENCE_PROVEN"
        if used:
            covered.update(checked["trace"]["fact_keys"])
        repairs.append({"iteration": i, "included_in_draft": used, "reverification": checked})
        claims.append(checked)
    timings["repair_and_reverification"] = perf_counter() - before
    phase("finalize")
    return {**scope, "mode": MODE, "config_sha256": config.sha256,
            "input_scope": ROLE, "admission_sha256": data.manifest_sha256,
            "evidence": plain(context), "evidence_sha256": digest(context),
            "admitted_evidence_count": len(data.events), "retrieval_packing": packing,
            "evidence_boundary": "EXACT_APPROVED_SUBSET_NOT_A_COMPLETE_INCIDENT_OR_ATTACK_CONCLUSION",
            "claims_for_review": claims, "repairs": repairs,
            "omissions_before": unresolved_before,
            "omissions_after": [fact.record for fact in facts if fact.key not in covered],
            "uncertainties": draft["uncertainties"], "timings": timings,
            "total_seconds": perf_counter() - total_start,
            "generation": generator.last_diagnostics, "review_status": "PENDING_ANALYST_REVIEW",
            "automatic_admission": False, "calibration": "UNCALIBRATED",
            "confirmed_incident_outcomes": []}
