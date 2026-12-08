"""Opt-in engineering policy: complete source facts outrank uncertain NLI.

No research configuration is changed. Citations alone never anchor refutation.
"""
from dataclasses import dataclass, replace
import hashlib

from egis_soc.development.contract import RuleTrace, run_v2
from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.pds01.structured_candidate import FieldProposition, CandidateFieldRules

VERSION = "remediation-candidate-2"


@dataclass(frozen=True, slots=True)
class SourceBoundProposition(FieldProposition):
    """An explicit assertion about one evidence ID AND its immutable locator."""
    source_ref: str = ""

    def __post_init__(self):
        super(SourceBoundProposition, self).__post_init__()
        if (len(self.evidence_ids) != 1 or not self.source_ref
                or self.source_ref != self.source_ref.strip()
                or any(c in self.source_ref for c in "\r\n")):
            raise ValueError("unique_source_bound_identity_required")

    @property
    def text(self):
        return (f"Record {self.evidence_ids[0]} from {self.source_ref}: "
                + super(SourceBoundProposition, self).text)


class RemediatedFieldRules(CandidateFieldRules):
    def evaluate(self, request):
        result = super().evaluate(request)
        proposition = self.propositions.get(request.pair.pair_id)
        if result.decision_reason == "RULE_NOT_APPLICABLE":
            return result
        if isinstance(proposition, SourceBoundProposition):
            event = request.data.resolve(proposition.evidence_ids[0],
                incident_id=request.pair.incident_id, tenant_id=request.pair.tenant_id)
            # The adapter has already validated unique ID and incident/tenant scope.
            if event.get("source_ref") != proposition.source_ref:
                return replace(result, prediction="insufficient", review_required=True,
                    decision_reason="SOURCE_IDENTITY_NOT_VERIFIED",
                    rule_trace=(result.rule_trace[0], RuleTrace(
                        VERSION + ":identity", "insufficient", proposition.evidence_ids,
                        "SOURCE_LOCATOR_MISMATCH")))
            return result
        if result.prediction == "contradicted":
            return replace(result, prediction="insufficient", review_required=True,
                decision_reason="UNANCHORED_EVENT_IDENTITY",
                rule_trace=tuple(replace(t, outcome="insufficient",
                    reason="UNANCHORED_ATTRIBUTE_MISMATCH")
                    if t.outcome == "contradiction" else t for t in result.rule_trace))
        return result


class RemediatedVerifier(SyntheticV3Verifier):
    """Exact whole-proposition proof can stand without an NLI confidence veto.

Unstructured NLI-only fallback remains fail-closed: no independent sufficiency
certificate exists for arbitrary prose. NOT_APPLICABLE is not a contradiction.
"""
    def compare(self, request):
        v0 = self.rules.evaluate(request)
        v2 = run_v2(request, self.nli)
        scores = sorted(v2.nli_scores.values(), reverse=True)
        strong = (scores[0] >= self.policy.minimum_top_probability
                  and scores[0] - scores[1] >= self.policy.minimum_margin)
        valid = bool(request.citation_checks) and all(c.valid for c in request.citation_checks)
        if valid and v0.prediction in {"supported", "contradicted"}:
            prediction = v0.prediction
            disagreement = strong and v2.prediction != prediction
            review = disagreement or v2.truncated
            reason = ("RULE_NLI_DISAGREEMENT" if disagreement else
                      "VERIFIED_FULL_SOURCE_SUPPORT" if prediction == "supported"
                      else "VERIFIED_SOURCE_BOUND_REFUTATION")
        else:
            prediction, review = "insufficient", True
            reason = ("NLI_FALLBACK_SUFFICIENCY_UNVERIFIED"
                      if v0.decision_reason == "RULE_NOT_APPLICABLE"
                      else v0.decision_reason)
        policy_hash = hashlib.sha256((VERSION + self.policy.sha256).encode()).hexdigest()
        v3 = replace(v2, arm="V3", prediction=prediction, review_required=review,
                     decision_reason=reason, rule_trace=v0.rule_trace,
                     policy_version=VERSION, policy_sha256=policy_hash)
        return v2, v3
