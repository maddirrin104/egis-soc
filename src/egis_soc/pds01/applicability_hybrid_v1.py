"""V4-AAH: additive development candidate, NOT original plan's fine-tuned V4.

Full original text always reaches the unchanged NLI. Finite certified semantic
decomposition is used for deterministic proof only, not to rewrite the claim.
No new model, tuned thresholds, arbitrary-extraction trust or production gate.
"""
from dataclasses import asdict, dataclass
import hashlib
import json

from egis_soc.development.contract import VerifierInput, VerifierOutput
from egis_soc.pds01.hybrid_nca_candidate_v1 import NCARules

VERSION = "V4-AAH-development-1"
STRATEGIES = ("applicability", "confidence", "agreement", "conflict_aware")
CONFIG = {"version": VERSION, "top": .60, "margin": .15,
          "default": "conflict_aware", "calibrated": False,
          "fallback": "only_not_applicable_whole_original_claim",
          "deterministic_contradiction": "mandatory_precedence_review_if_disagreement",
          "missing_fields": "no_fallback_on_applicable_insufficient",
          "truncation": "no_nli_fallback", "ablation_safety_guards": "always_on"}


@dataclass(frozen=True)
class Decision:
    prediction: str
    review_required: bool
    reason: str
    rule_state: str
    semantic_status: str
    semantic_components: tuple
    original_claim_sha256: str
    evidence_ids: tuple

    @property
    def record(self):
        return asdict(self)


class ApplicabilityHybrid:
    def __init__(self):
        self.rules = NCARules()  # Frozen deterministic parser; no LLM extraction.

    def evaluate(self, request, nli, *, strategy="conflict_aware", ablation="full"):
        if (not isinstance(request, VerifierInput) or not isinstance(nli, VerifierOutput)
                or nli.arm != "V2" or nli.request is not request
                or strategy not in STRATEGIES
                or ablation not in {"full", "no_nli", "no_positive_rules", "no_applicability_fusion"}):
            raise ValueError("matched_verified_request_and_declared_policy_required")
        text = request.pair.claim
        extraction = self.rules.extraction(request)
        def result(prediction, review, reason, state):
            return Decision(prediction, review, reason, state, extraction.status,
                            tuple(extraction.record["propositions"]),
                            hashlib.sha256(text.encode()).hexdigest(), request.pair.evidence_ids)
        if (not request.citation_ids or set(request.citation_ids) != set(request.pair.evidence_ids)
                or not all(c.valid for c in request.citation_checks)):
            return result("insufficient", True, "CITATION_SCOPE_GATE", "SCOPE_VIOLATION")
        for eid in request.pair.evidence_ids:
            event = request.data.resolve(eid, incident_id=request.pair.incident_id,
                                         tenant_id=request.pair.tenant_id)
            if not event.get("source_ref") or (request.data.source_dataset == "PDS-01"
                                               and not event.get("raw_sha256")):
                return result("insufficient", True, "PROVENANCE_GATE", "BINDING_FAILED")
        rule = self.rules.evaluate(request)
        state = ("NOT_APPLICABLE" if rule.decision_reason == "RULE_NOT_APPLICABLE" else
                 "APPLICABLE_" + rule.prediction.upper())
        scores = sorted(nli.nli_scores.values(), reverse=True)
        strong = scores[0] >= CONFIG["top"] and scores[0] - scores[1] >= CONFIG["margin"]
        # Direct source refutation is not bypassed by any candidate/ablation.
        if rule.prediction == "contradicted":
            return result("contradicted", rule.review_required or nli.truncated
                          or nli.prediction != "contradicted", "DIRECT_REFUTATION_PRECEDENCE", state)
        if rule.prediction == "insufficient" and state != "NOT_APPLICABLE":
            return result("insufficient", True, "DECISIVE_EVIDENCE_UNRESOLVED", state)
        if ablation == "no_nli":
            return result(rule.prediction, rule.review_required, "RULE_ONLY_ABLATION", state)
        if ablation == "no_applicability_fusion":
            strategy = "agreement"
        if rule.prediction == "supported" and ablation != "no_positive_rules":
            conflict = strong and nli.prediction != "supported"
            if conflict and strategy in {"agreement", "conflict_aware", "confidence"}:
                return result("insufficient", True, "RULE_NLI_CONFLICT", state)
            if strategy in {"agreement", "confidence"} and (not strong or nli.truncated):
                return result("insufficient", True, "NLI_CONFIDENCE_OR_TRUNCATION", state)
            return result("supported", rule.review_required or nli.truncated or conflict,
                          "COMPLETE_DETERMINISTIC_PROOF", state)
        if strategy == "agreement":
            return result("insufficient", True, "AGREEMENT_REQUIRES_APPLICABLE_PROOF", state)
        if nli.truncated or not strong:
            return result("insufficient", True, "NLI_CONFIDENCE_OR_TRUNCATION", state)
        return result(nli.prediction, nli.prediction == "insufficient",
                      "UNREWRITTEN_NLI_FALLBACK_NOT_DETERMINISTIC_PROOF", state)


def configuration_sha256():
    return hashlib.sha256(json.dumps(CONFIG, sort_keys=True).encode()).hexdigest()
