"""Development-only population/review gates and matched label-free inference.

No acquisition, automatic source qualification, reference fabrication or held-out
access. Structural review validation cannot prove a person's identity: genuine
human review and source custody remain external obligations.
"""
from datetime import datetime
import json

from egis_soc.offline_v6 import digest, sha, verify_freeze, FREEZE_SHA256, ROOT
from egis_soc.operational_quality import LABELS, classification
from egis_soc.pds01.development_candidate_v6 import (
    DevelopmentCandidate, DevelopmentNLI, BoundSemantic, structured_representation,
)
from egis_soc.pds01.semantic_hybrid_v5 import SemanticHybrid, BoundSemantic as V5Bound
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, representation

SOURCE_FIELDS = (
    "original_run_sensor_mapping", "triaged_incident_tenant_utc_membership",
    "scenario_context_evidence", "clock_alignment_evidence", "privacy_rights_disposition",
    "whole_component_role_and_ancestry", "duplicate_and_D_overlap_disposition",
    "source_use_authority",
)
ARMS = ("nli-compact", "rule-v6", "v5-seh", "adapter-compact", "rules-compact",
        "v6-compact", "v6-structured")


def aware(value):
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.utcoffset() is not None:
            return stamp
    except (TypeError, ValueError):
        pass
    raise ValueError("EXPLICIT_REVIEW_TIME_REQUIRED")


def source_blockers(metadata):
    missing = [name for name in SOURCE_FIELDS if not metadata.get(name)]
    if metadata.get("status") != "HUMAN_QUALIFIED_DEVELOPMENT":
        missing.append("genuine_source_qualification")
    if not metadata.get("reviewer") or not metadata.get("reviewed_utc"):
        missing.append("source_reviewer_and_time")
    if metadata.get("role") != "fresh_development_not_test_not_OOD":
        missing.append("explicit_development_only_role")
    if metadata.get("reserved") is not False:
        missing.append("not_reserved")
    return missing


def no_labels(value):
    if isinstance(value, dict):
        for key, child in value.items():
            low = key.casefold()
            if (low in {"label", "reference", "prediction", "expected", "rationale", "criticality"}
                    or "gold" in low or low.startswith("human_")):
                raise ValueError("LABEL_BEARING_POPULATION")
            no_labels(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            no_labels(child)


def validate_population(cohort, metadata, exposure):
    blockers = source_blockers(metadata)
    if blockers:
        raise ValueError("SOURCE_HOLD:" + ",".join(blockers))
    aware(metadata["reviewed_utc"])
    no_labels(cohort)
    if cohort.get("collection") != metadata.get("collection") or not metadata.get("allowed_event_sha256"):
        raise ValueError("EXACT_QUALIFIED_COLLECTION_AND_SOURCE_ROSTER_REQUIRED")
    if (cohort.get("role") != "fresh_development_not_test_not_OOD"
            or cohort.get("draft_origin") != "ARM_INDEPENDENT_NATURAL_GENERATION"
            or not cohort.get("generation_manifest_sha256")
            or not cohort.get("claims") or len(cohort["claims"]) > 100):
        raise ValueError("BOUNDED_NATURAL_UNUSED_POPULATION_REQUIRED")
    if exposure.get("status") != "COMPLETE_REVIEWED_EXPOSURE_LEDGER":
        raise ValueError("COMPLETE_EXPOSURE_LEDGER_REQUIRED")
    indexed = {e["evidence_id"]: e for e in cohort["events"]}
    if len(indexed) != len(cohort["events"]):
        raise ValueError("DUPLICATE_EVIDENCE")
    used_ids = set()
    seen = set()
    for row in cohort["claims"]:
        pid, ids = row["pair_id"], row["evidence_ids"]
        if (pid in seen or not ids or len(ids) != len(set(ids)) or not row["claim"].strip()
                or row["claim"] != row["claim"].strip()):
            raise ValueError("INVALID_CLAIM_POPULATION")
        seen.add(pid)
        if row["component"] in exposure["components"] or pid in exposure["pair_ids"]:
            raise ValueError("EXPOSED_COMPONENT_OR_PAIR")
        if row["component"] not in metadata["development_components"]:
            raise ValueError("UNQUALIFIED_COMPONENT")
        for eid in ids:
            event = indexed[eid]
            if ((event["incident_id"], event["tenant_id"]) != (row["incident_id"], row["tenant_id"])
                    or event["raw_sha256"] in exposure["raw_sha256"] or eid in exposure["evidence_ids"]):
                raise ValueError("FOREIGN_OR_EXPOSED_EVIDENCE")
            if digest(event) not in metadata["allowed_event_sha256"]:
                raise ValueError("EVENT_NOT_IN_QUALIFIED_SOURCE_ROSTER")
            used_ids.add(eid)
    if used_ids != set(indexed):
        raise ValueError("UNUSED_EVIDENCE_OUTSIDE_LOCKED_POPULATION")
    return {"population_sha256": digest(cohort), "source_metadata_sha256": digest(metadata),
            "exposure_ledger_sha256": digest(exposure), "candidate_freeze_sha256": FREEZE_SHA256,
            "claims": len(seen), "incidents": len({(r["incident_id"], r["tenant_id"]) for r in cohort["claims"]}),
            "components": sorted({r["component"] for r in cohort["claims"]}),
            "arms": list(ARMS), "role": "DEVELOPMENT_NOT_CONFIRMATORY_NOT_OOD"}


def annotation_packet(cohort, population_lock, ai_suggestions=None):
    if population_lock["population_sha256"] != digest(cohort):
        raise ValueError("POPULATION_CHANGED")
    return {"population_sha256": digest(cohort), "review_mode": "AI_ASSISTED_NONBLIND_DEVELOPMENT_NOT_GOLD",
        "ai_suggestions": ai_suggestions or [], "ai_is_human": False,
        "source_first": [{"incident_id": incident, "tenant_id": tenant, "independent_critical_facts": None,
            "no_critical_facts_reason": None, "reviewer": None, "reviewed_utc": None}
            for incident, tenant in sorted({(r["incident_id"], r["tenant_id"]) for r in cohort["claims"]})],
        "claims": [{"pair_id": r["pair_id"], "input_sha256": digest(r), "reference_label": None,
            "atomicity": None, "reason": None, "evidence_spans": None,
            "reviewer": None, "reviewed_utc": None, "review_source": None} for r in cohort["claims"]]}


def checked_spans(spans, events, allowed):
    if not isinstance(spans, list) or not spans:
        raise ValueError("EXACT_EVIDENCE_SPANS_REQUIRED")
    for span in spans:
        eid = span["evidence_id"]
        if eid not in allowed:
            raise ValueError("FOREIGN_REVIEW_EVIDENCE")
        value = events[eid]
        pointer = span["json_pointer"]
        if not pointer.startswith("/"):
            raise ValueError("JSON_POINTER_REQUIRED")
        for part in pointer[1:].split("/"):
            value = value[part.replace("~1", "/").replace("~0", "~")]
        quote = span["exact_quote"]
        if not isinstance(quote, str) or not quote or quote not in str(value):
            raise ValueError("REVIEW_QUOTE_MISMATCH")


def validate_human_review(cohort, review):
    if review.get("population_sha256") != digest(cohort):
        raise ValueError("REVIEW_POPULATION_BINDING")
    if [r.get("pair_id") for r in review["claims"]] != [r["pair_id"] for r in cohort["claims"]]:
        raise ValueError("COMPLETE_ORIGINAL_DENOMINATOR_REQUIRED")
    events = {e["evidence_id"]: e for e in cohort["events"]}
    incidents = {(r["incident_id"], r["tenant_id"]) for r in cohort["claims"]}
    if {(r["incident_id"], r["tenant_id"]) for r in review["source_first"]} != incidents or len(review["source_first"]) != len(incidents):
        raise ValueError("COMPLETE_SOURCE_FIRST_REVIEW_REQUIRED")
    source_times = {}
    for source in review["source_first"]:
        if not source.get("reviewer") or type(source.get("independent_critical_facts")) is not list:
            raise ValueError("GENUINE_SOURCE_FIRST_REVIEW_REQUIRED")
        if not source["independent_critical_facts"] and not source.get("no_critical_facts_reason"):
            raise ValueError("SOURCE_FACTS_OR_EXPLICIT_NONE_REASON_REQUIRED")
        scope = (source["incident_id"], source["tenant_id"])
        source_times[scope] = aware(source["reviewed_utc"])
        allowed = {eid for eid, event in events.items() if (event["incident_id"], event["tenant_id"]) == scope}
        for fact in source["independent_critical_facts"]:
            if not fact.get("statement") or fact.get("origin") != "HUMAN_SOURCE_FIRST_NOT_GENERATOR":
                raise ValueError("INDEPENDENT_FACT_REQUIRED")
            checked_spans(fact["evidence_spans"], events, allowed)
    for row, original in zip(review["claims"], cohort["claims"]):
        if (row.get("input_sha256") != digest(original) or row.get("reference_label") not in LABELS
                or row.get("review_source") != "HUMAN_DIRECT"
                or row.get("atomicity") != "atomic" or not row.get("reason") or not row.get("reviewer")):
            raise ValueError("GENUINE_ATOMIC_HUMAN_REVIEW_REQUIRED")
        if aware(row["reviewed_utc"]) < source_times[(original["incident_id"], original["tenant_id"])]:
            raise ValueError("SOURCE_REVIEW_MUST_PRECEDE_CLAIM_REVIEW")
        checked_spans(row["evidence_spans"], events, set(original["evidence_ids"]))
    return [row["reference_label"] for row in review["claims"]]


def matched_predictions(requests, backend, *, on_prediction=None):
    """No reference parameter. Compact semantic service is shared by compact arms."""
    result = []
    old, candidate = SemanticHybrid(backend.spec), DevelopmentCandidate(backend.spec)
    for request in requests:
        rep = representation(request, "compact")
        sem = backend.predict(request, rep)
        bound = BoundSemantic(request, rep, sem)
        arms = {"nli-compact": sem.verdict,
                "rule-v6": candidate.rules.evaluate(request).prediction,
                "v5-seh": old.evaluate(request, V5Bound(request, rep, sem)).semantic_prediction}
        for name, ablation in (("adapter-compact", "adapter"), ("rules-compact", "rules"), ("v6-compact", "full")):
            arms[name] = candidate.evaluate(request, bound, arm=ablation).prediction
        structured = structured_representation(request)
        sem2 = backend.predict(request, structured)
        arms["v6-structured"] = candidate.evaluate(request, BoundSemantic(request, structured, sem2)).prediction
        result.append({"pair_id": request.pair.pair_id, "arms": arms,
                       "semantic": {"compact": sem.record, "structured": sem2.record}})
        if on_prediction is not None:
            on_prediction(result[-1])
    return result


def predict(cohort, metadata, exposure, population_lock, review, destination):
    """Fail every gate before model load. Exclusive output, references not in model plane."""
    from pathlib import Path
    lock = validate_population(cohort, metadata, exposure)
    if lock != population_lock:
        raise ValueError("PREINFERENCE_POPULATION_LOCK_CHANGED")
    validate_human_review(cohort, review)
    verify_freeze()
    from phase4_candidate_lock import verify
    from phase4_ood_adapter import canonical_requests
    from operational_readiness import private_folder, write_new
    model_lock = json.loads((ROOT / "experiments/phase4_v5_candidate_lock_20261203.json").read_bytes())
    verify(model_lock)
    # Existing canonical constructor validates scope/provenance and rejects labels.
    requests = canonical_requests(cohort, lock["population_sha256"])
    folder = private_folder(Path(destination))
    write_new(folder / "population-lock.json", lock)
    m = model_lock["models"]["modernbert"]
    import os
    if any(os.environ.get(k) != "1" for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")):
        raise PermissionError("OFFLINE_MODE_REQUIRED")
    import torch
    torch.set_num_threads(8)
    try:
        with (folder / "partial-label-free.jsonl").open("x", encoding="utf-8") as progress:
            def checkpoint(row):
                progress.write(json.dumps(row, allow_nan=False) + "\n")
                progress.flush()
            backend = DevelopmentNLI(ModelSpec(m["model_id"], m["revision"], m["path"], 2048))
            rows = matched_predictions(requests, backend, on_prediction=checkpoint)
    except Exception as error:
        write_new(folder / "failure.json", {"status": "FAILED_NO_COMPLETED_SCORE",
            "exception_type": type(error).__name__, "locked_claim_denominator": lock["claims"],
            "partial_predictions_are_not_complete_results": True})
        raise
    write_new(folder / "predictions-label-free.json", rows)
    seal = {"population_sha256": lock["population_sha256"], "predictions_sha256": sha(folder / "predictions-label-free.json")}
    write_new(folder / "prediction-seal.json", seal)
    # Scoring begins only after durable label-free seal. All failed cases retain denominator.
    refs = validate_human_review(cohort, review)
    scores = {arm: classification(refs, [r["arms"][arm] for r in rows]) for arm in ARMS}
    write_new(folder / "human-development-scores.json", {"role": "NOT_CONFIRMATORY_NOT_OOD",
        "scores": scores, "selected_candidate": None, "acceptance": "NOT_GRANTED"})
    return scores
