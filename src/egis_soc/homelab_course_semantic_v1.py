"""Versioned opt-in worker for the frozen course-semantic experiment."""
import hashlib
import json
from pathlib import Path
from time import perf_counter

from egis_soc.course_optimization_v1 import ObservationGenerator, pack, rank
from egis_soc.course_optimization_verifier_v1 import rank_facts
from egis_soc.course_semantic_verifier_v1 import NliScorer, fusion, render
from egis_soc.homelab_admission_v1 import ROLE, OperationalRetriever
from egis_soc.homelab_runtime_v1 import readiness
from egis_soc.operational_runtime import PRIVATE, QUERY, digest, parse_claims
from egis_soc.pds01.d03_review_runtime import ReviewVerifier, checked_bytes
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.pds01.semantic_rules_v6 import SemanticRules
from egis_soc.pds01.semantic_verifier_v1 import representation
from egis_soc.w8_actual import LocalOnlyNLIBackend

MODE = "course-semantic-v1-review-only"
TRAIN = PRIVATE / "development-experiments-v1/course-training-v1-20261206-03"
TRAIN_PIN = "29f0767665d7501e025ac609ea69d8f765d00fa3989e24ec818934e7446ff56a"


def validated_policy(path, pin):
    target = Path(path)
    if not target.is_absolute() or not target.resolve().is_relative_to((PRIVATE / "development-experiments-v1").resolve()):
        raise PermissionError("selected_policy_must_be_private_local")
    policy = json.loads(checked_bytes(target, pin))
    from egis_soc import course_semantic_verifier_v1 as module
    if hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() != policy["candidate_source_sha256"]:
        raise ValueError("selected_verifier_source_changed")
    if ((policy["minimum"], policy["margin"]) not in {(.60, .15), (.80, .20)}
            or policy["backend"] not in {"distil", "modern", "D03", "Expanded"}
            or policy["profile"] not in {"compact", "structured", "observation", "typed", "relation"}
            or (policy["backend"] in {"D03", "Expanded"} and policy["profile"] != "compact")):
        raise ValueError("selected_configuration_not_supported")
    return policy


class ActualSemantic:
    def __init__(self, config, policy):
        self.policy = policy
        self.rules = SemanticRules()
        self.encoder = None
        if policy["backend"] == "distil":
            self.scorer = NliScorer.distil(LocalOnlyNLIBackend())
        else:
            self.encoder = ReviewVerifier(config, "d03-r2", matched=True)
            if policy["backend"] == "modern":
                self.scorer = NliScorer.modern(self.encoder.backend)
            elif policy["backend"] == "Expanded":
                from io import BytesIO
                import joblib

                files = json.loads(checked_bytes(TRAIN / "manifest.json", TRAIN_PIN))["files_sha256"]
                name = "course-cls-lr.joblib"
                self.expanded = joblib.load(BytesIO(checked_bytes(TRAIN / name, files[name])))
                if (tuple(self.expanded.classes_) != tuple(self.encoder.d03.head.classes_)
                        or self.expanded.n_features_in_ != self.encoder.d03.head.n_features_in_):
                    raise ValueError("expanded_runtime_head_contract_drift")

    def decide(self, request):
        options = self.policy
        if options["backend"] in {"distil", "modern"}:
            raw, = self.scorer.scores([(render(request, options["profile"]), request.pair.claim)])
        else:
            vector, ns, diag = self.encoder.d03.encode(request, representation(request, "compact"))
            scores = None
            if vector is not None:
                if options["backend"] == "D03":
                    scores = self.encoder.d03.verdict(vector, ns, diag).scores
                else:
                    scores = dict(zip(self.expanded.classes_, self.expanded.predict_proba(vector)[0].tolist(), strict=True))
            raw = {"scores": scores, "model_called": diag["model_called"], "input_tokens": diag["tokens_before"]}
        return fusion(request, raw, minimum=options["minimum"], margin=options["margin"], rules=self.rules)


def run_selected(argument, phase, *, policy_path, policy_pin):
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
    policy = validated_policy(policy_path, policy_pin)
    phase("models")
    torch.set_num_threads(config.record["torch_threads"])
    before = perf_counter()
    model = ActualSemantic(config, policy)
    timings = {"semantic_load": perf_counter() - before}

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
    actual = 0

    def assess(claim_id, claim):
        nonlocal actual
        citations = claim["citation_ids"]
        if not set(citations) <= ids:
            raise PermissionError("operational_unretrieved_citation")
        row = model.decide(retriever.request(claim_id, claim["text"], citations))
        actual += row["semantic"]["model_called"]
        prediction, origin = row["arms"]["V3"], row["origin"]
        if origin == "semantic_hypothesis":
            state = "SEMANTIC_HYPOTHESIS_NOT_CONFIRMED"
        else:
            state = {"supported": "EVIDENCE_PROVEN", "contradicted": "EVIDENCE_REFUTED",
                     "insufficient": "INSUFFICIENT"}[prediction]
        return {"claim_id": claim_id, **claim, "state": state, "semantic": row["semantic"],
                "trace": {"prediction": prediction, "origin": origin, "reason": row["reason"],
                          "review_required": True, "automatic_admissible": False,
                          "evidence_ids": list(row["proof"]["evidence_ids"]),
                          "fact_keys": row["proof"]["fact_keys"]}}

    before = perf_counter()
    claims = [assess(f"SEM-C-{index}", claim) for index, claim in enumerate(draft["claims"], 1)]
    timings["verification"] = perf_counter() - before
    covered = {key for row in claims if row["state"] == "EVIDENCE_PROVEN"
               for key in row["trace"]["fact_keys"]}
    before = perf_counter()
    facts, chosen, _ = rank_facts(context, covered, cap=4)
    unresolved_before = [fact.record for fact in facts if fact.key not in covered]
    repairs = []
    for i, fact in enumerate(chosen, 1):
        checked = assess(f"SEM-R-{i}", {"text": fact.claim, "citation_ids": [fact.key[0]]})
        used = checked["state"] == "EVIDENCE_PROVEN"
        if used:
            covered.update(checked["trace"]["fact_keys"])
        repairs.append({"iteration": i, "included_in_draft": used, "reverification": checked})
        claims.append(checked)
    timings["repair_and_reverification"] = perf_counter() - before
    phase("finalize")
    return {**scope, "mode": MODE, "config_sha256": config.sha256,
            "semantic_policy_sha256": policy_pin, "semantic_backend": policy["backend"],
            "semantic_representation": policy["profile"], "actual_semantic_forwards": actual,
            "input_scope": ROLE, "admission_sha256": data.manifest_sha256,
            "evidence": plain(context), "evidence_sha256": digest(context),
            "admitted_evidence_count": len(data.events), "retrieval_packing": packing,
            "evidence_boundary": "EXACT_APPROVED_SUBSET_NOT_A_COMPLETE_INCIDENT_OR_ATTACK_CONCLUSION",
            "claims_for_review": claims, "repairs": repairs, "omissions_before": unresolved_before,
            "omissions_after": [fact.record for fact in facts if fact.key not in covered],
            "uncertainties": draft["uncertainties"], "timings": timings,
            "total_seconds": perf_counter() - total_start,
            "generation": generator.last_diagnostics, "review_status": "PENDING_ANALYST_REVIEW",
            "automatic_admission": False, "calibration": "UNCALIBRATED",
            "confirmed_incident_outcomes": []}
