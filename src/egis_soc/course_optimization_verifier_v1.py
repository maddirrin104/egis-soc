"""Matched NLI, source-bound decisions and bounded source-only repair proposals."""
from collections import Counter
from dataclasses import asdict
import re
from time import perf_counter

from egis_soc.course_optimization_v1 import instant, json_text, observation
from egis_soc.development.fusion import FusionPolicy
from egis_soc.development_v2 import LABEL_MAP, NLI_LABELS, _probabilities
from egis_soc.pds01.course_natural_observation_v2 import extend_proof
from egis_soc.pds01.course_natural_v1 import HOST, TIME, inventory, typed_proof
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON, SemanticRules, time_match

POLICY = FusionPolicy()
FRAMES = {
    (SYSMON, 1): r"(?:process creation|process startup)",
    (SYSMON, 3): r"(?:network connection|network connection event)",
    (SYSMON, 7): r"(?:module load|image load|module loading event)",
    (SYSMON, 11): r"(?:file creation|file creation event)",
    (SYSMON, 13): r"(?:registry value set|registry value update)",
    (SYSMON, 23): r"(?:file deletion|file deletion event)",
    (SYSMON, 26): r"(?:file deletion|file deletion event)",
    (SECURITY, 4624): r"(?:successful logon|successful authentication)",
    (SECURITY, 4625): r"(?:failed logon|failed authentication)",
}
ALERT_FRAME = r"(?:suricata alert|network sensor alert)"
FRAME = re.compile(
    rf"(?:An? |The )?(?P<frame>[A-Za-z ]+?) was (?:recorded|observed|logged) "
    rf'on (?:host )?(?P<host>{HOST}) at (?P<time>{TIME})\.?', re.I,
)
SALIENT = {"Image": 8, "ParentImage": 7, "ImageLoaded": 9, "LogonType": 8,
           "Priority": 6, "SignatureId": 5, "Protocol": 4, "Initiated": 3, "SignatureRevision": 1}


def evidence_gate(text, events):
    """Permit semantic decisions only for a complete, positive observation frame."""
    match = FRAME.fullmatch(text)
    if match is None:
        return "UNSUPPORTED_OR_AMBIGUOUS_PREDICATE"
    if len(events) != 1:
        return "ENTITY_NOT_UNIQUELY_BOUND"
    event, = events
    if event["host"].casefold() != match["host"].strip('"').casefold():
        return "ENTITY_MISMATCH"
    try:
        if not time_match(event, match["time"])[0]:
            return "TEMPORAL_MISMATCH"
    except ValueError:
        return "TEMPORAL_MISMATCH"
    provider, code = event["provider"], event["event_id"]
    pattern = ALERT_FRAME if provider.casefold() == "suricata" else FRAMES.get((provider, code))
    if pattern is None:
        return "UNKNOWN_SCHEMA"
    if re.fullmatch(pattern, match["frame"], re.I) is None:
        return "PARTIAL_OR_DIFFERENT_EVENT_SEMANTICS"
    return "COMPLETE_FOR_CLAIM"


def verify(request, backend, rules=None):
    """Use one exact ordered NLI forward for both V2 and V3; no semantic refutation."""
    events = checked_events(request)
    text = request.pair.claim
    now = perf_counter()
    # The fact projection is the same for both arms, and all cited members enter it.
    premise = "\n".join(json_text(observation(event, f"E{i}")) for i, event in enumerate(events, 1))
    logits, truncated = backend.score(premise, text)
    semantic = LABEL_MAP[NLI_LABELS[max(range(3), key=logits.__getitem__)]]
    scores = _probabilities(logits)
    top, runner_up, _ = sorted(scores.values(), reverse=True)
    gated = (not truncated and top >= POLICY.minimum_top_probability
             and top - runner_up >= POLICY.minimum_margin)
    proof = extend_proof(request, typed_proof(request, rules or SemanticRules()))
    label, reason = proof.label, proof.reason
    origin = "deterministic" if label != "insufficient" else "unresolved"
    sufficiency = "DETERMINISTIC_PROOF_OR_REFUTATION"
    if label == "insufficient":
        sufficiency = evidence_gate(text, events)
        if sufficiency == "COMPLETE_FOR_CLAIM" and semantic == "supported" and gated:
            label, reason, origin = "supported", "BOUND_NLI_SUPPORT_REVIEW_REQUIRED", "semantic_hypothesis"
    v2 = semantic if gated else "insufficient"
    return {"arms": {"V0": proof.label, "V2": v2, "V2-argmax": semantic, "V3": label},
            "reason": reason, "origin": origin, "sufficiency": sufficiency, "proof": asdict(proof),
            "nli_scores": scores, "truncated": truncated, "latency_s": perf_counter() - now,
            "ordered_evidence_ids": [event["evidence_id"] for event in events],
            "analyst_review_required": True, "automatically_confirmed": False}


def rank_facts(events, covered, *, cap):
    if type(cap) is not int or not 0 <= cap <= 6:
        raise ValueError("course_proposal_cap_outside_predeclared_range")
    if len({(e["tenant_id"], e["incident_id"]) for e in events}) > 1:
        raise PermissionError("cross_scope_fact_inventory")
    by_id = {event["evidence_id"]: event for event in events}
    facts = inventory(events)
    covered = set(covered)
    seen_observations = {(fact.host, fact.category, *fact.key[1:])
                         for fact in facts if fact.key in covered}
    role_count = Counter((fact.category, fact.key[1]) for fact in facts if fact.key in covered)
    used_records = {key[0] for key in covered}
    selected = []
    remaining = {fact.key: fact for fact in facts if fact.key not in covered}
    while remaining and len(selected) < cap:
        eligible = [fact for fact in remaining.values()
                    if (fact.host, fact.category, *fact.key[1:]) not in seen_observations]
        if not eligible:
            break
        best = min(eligible, key=lambda fact: (
            bool(role_count[(fact.category, fact.key[1])]), -SALIENT[fact.key[1]],
            instant(by_id[fact.key[0]]), fact.key[0] in used_records, fact.key,
        ))
        selected.append(best)
        del remaining[best.key]
        role_count[(best.category, best.key[1])] += 1
        used_records.add(best.key[0])
        seen_observations.add((best.host, best.category, *best.key[1:]))
    return facts, selected, list(remaining.values())
