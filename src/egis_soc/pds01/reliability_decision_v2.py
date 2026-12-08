"""Versioned decision accounting and opt-in V6-R2 proof precedence.

The frozen Decision.semantic_abstained flag is a legacy fusion flag. The actual
backend's abstention is recorded on SemanticVerdict, not inferred from a label.
"""
from dataclasses import asdict, dataclass, replace

from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.reliability_candidate_v6_r1 import (
    CAUSAL_OR_OUTCOME, QUOTED, field_proof, parse_field, parse_temporal, temporal_proof,
)


VERSION = "V6-R2-development-1"
TRACE_VERSION = "development-decision-trace-2"
LABELS = ("supported", "contradicted", "insufficient")
EVIDENCE_LIMITS = frozenset({
    "MISSING_OR_OUT_OF_SCOPE_TEMPORAL_ENDPOINT", "MISSING_PROCESS_ENTITY_FIELD",
    "REQUESTED_PROCESS_ENTITY_NOT_BOUND", "MISSING_SOURCE_FIELD_NOT_REFUTATION",
    "SOURCE_FIELD_NOT_ATTESTED_FOR_EVENT_TYPE",
})
EXACT_PROOFS = {"EXACT_RECORDED_ENDPOINT_ORDER": "temporal", "EXACT_SAME_RECORD_FIELD": "field"}
BASE_PROOFS = {"COMPLETE_TYPED_SOURCE_PROOF_NOT_CONFIDENCE_VOTE", "TYPED_SOURCE_PROOF"}
SEMANTIC_ONLY = "UNPROVEN_SEMANTIC_HYPOTHESIS_REVIEW_ONLY"


@dataclass(frozen=True)
class DecisionTrace:
    prediction: str
    disposition: str
    origin: str
    reason: str
    evidence_ids: tuple
    historical_abstained: bool | None
    semantic_abstained: bool | None
    review_required: bool = True
    automatic_admissible: bool = False
    proof_attempt: dict | None = None
    baseline_rule: dict | None = None
    version: str = TRACE_VERSION

    @property
    def record(self):
        return asdict(self)


def trace_decision(decision, semantic, *, proof=None):
    """Archive original flags while classifying what the verifier actually did."""
    reason = decision.reason.removeprefix("R1_").removeprefix("R2_")
    origin = "none"
    evidence = ()
    if decision.prediction in {"supported", "contradicted"}:
        disposition = "DECISIVE"
        if reason in EXACT_PROOFS or reason in {"EXACT_RECORDED_FIELD", "HARD_REFUTATION_PRESERVED"}:
            origin, evidence = "deterministic", decision.evidence_ids
        elif reason in BASE_PROOFS:
            origin, evidence = "deterministic", tuple(decision.rule["evidence_ids"])
        else:
            origin = "semantic_hypothesis"
    elif reason in EVIDENCE_LIMITS:
        disposition, origin = "INSUFFICIENT", "evidence_limit"
        evidence = decision.evidence_ids
    elif reason == SEMANTIC_ONLY:
        disposition, origin = "INSUFFICIENT", "semantic_verdict"
    elif reason in {"EVIDENCE_SCOPE_REJECTED", "UNSUPPLIED_CLAIM_REFERENCE"}:
        disposition = "SCOPE_REJECTED"
    else:
        disposition = "ABSTAINED"
    return DecisionTrace(
        decision.prediction, disposition, origin, decision.reason, evidence,
        decision.semantic_abstained, semantic.abstained if semantic else None,
        decision.review_required, decision.automatic_admissible,
        asdict(proof) if proof else None, decision.rule,
    )


def failure_trace(reason, *, semantic=None, scope=False):
    return DecisionTrace(
        "FAILED", "SCOPE_REJECTED" if scope else "FAILED", "none", reason,
        (), None, semantic.abstained if semantic else None,
    )


def r2_decision(base, request, bound):
    """Resolve whole-claim proof precedence, using R1 predicates unchanged."""
    events = checked_events(request)
    baseline = base.evaluate(request, bound)
    if baseline.rule["reason"] in {"UNSUPPLIED_CLAIM_REFERENCE", "SECURITY_GATE"}:
        raise PermissionError("CLAIM_REFERENCE_OUTSIDE_FIXED_EVIDENCE")

    claim = request.pair.claim
    temporal = parse_temporal(claim, baseline.rule)
    field = parse_field(claim, baseline.rule) if temporal is None else None
    proof = (temporal_proof(temporal, events, request.data.source_dataset) if temporal else
             field_proof(field, events, request.data.source_dataset) if field else None)

    def override(prediction, reason, evidence=()):
        return trace_decision(replace(
            baseline, prediction=prediction, reason="R2_" + reason,
            semantic_abstained=prediction == "insufficient", evidence_ids=tuple(evidence),
        ), bound.semantic, proof=proof)

    if proof:
        rule = baseline.rule
        hard = rule["prediction"]
        # Legacy explicit-record temporal rules used projected timestamps
        # without interval/clock checks. Do not promote that unvalidated rule.
        legacy_clock_unresolved = temporal and proof.prediction == "insufficient"
        if hard in {"supported", "contradicted"} and not legacy_clock_unresolved:
            if proof.prediction in {"supported", "contradicted"} and proof.prediction != hard:
                return override("insufficient", "DETERMINISTIC_CONFLICT_REVIEW")
            if hard == "contradicted" and proof.prediction == "insufficient":
                return override("contradicted", "HARD_REFUTATION_PRESERVED", rule["evidence_ids"])
        sem = bound.semantic
        if (proof.prediction == "supported" and sem.verdict == "contradicted"
                and sem.token_diagnostics.get("model_called") is True and not sem.abstained
                and not sem.token_diagnostics.get("truncated")):
            return override("insufficient", "SOURCE_SEMANTIC_CONFLICT_REVIEW")
        return override(proof.prediction, proof.reason, proof.evidence_ids)
    if (baseline.reason == SEMANTIC_ONLY and baseline.prediction == "supported"
            and CAUSAL_OR_OUTCOME.search(QUOTED.sub("", claim))):
        return override("insufficient", "UNBOUND_CAUSAL_OUTCOME_OR_SESSION")
    return trace_decision(baseline, bound.semantic)


def coverage(references, traces):
    """Denominators are explicit and include all original inputs where applicable."""
    if len(references) != len(traces):
        raise ValueError("TRACE_POPULATION_MISMATCH")

    def ratio(count, total):
        return {"numerator": count, "denominator": total, "value": count / total if total else None}

    n = len(traces)
    def flag(field, value):
        items = [getattr(t, field) for t in traces]
        missing = items.count(None)
        return {"numerator": items.count(value), "denominator": n,
                "observed": n - missing, "value": items.count(value) / n if n and not missing else None}

    def disposition(name):
        return ratio(sum(t.disposition == name for t in traces), n)

    return {
        "historical_non_abstained": flag("historical_abstained", False),
        "semantic_backend_abstention": flag("semantic_abstained", True),
        "final_decision_availability": ratio(sum(t.prediction in LABELS for t in traces), n),
        "decisive_sc_coverage": disposition("DECISIVE"),
        "insufficient_verdict": ratio(sum(t.prediction == "insufficient" for t in traces), n),
        "resolved_insufficient": disposition("INSUFFICIENT"),
        "correct_insufficient": ratio(sum(r == t.prediction == "insufficient"
                                        for r, t in zip(references, traces)), references.count("insufficient")),
        "sc_to_i": ratio(sum(r != "insufficient" and t.prediction == "insufficient"
                            for r, t in zip(references, traces)), n - references.count("insufficient")),
        "final_verifier_abstention": disposition("ABSTAINED"),
        "technical_failure": disposition("FAILED"),
        "scope_rejection": disposition("SCOPE_REJECTED"),
        "analyst_review_required": ratio(sum(t.review_required for t in traces), n),
        "automatic_admission": ratio(sum(t.automatic_admissible for t in traces), n),
        "deterministic_proof_or_refutation": ratio(sum(t.origin == "deterministic" for t in traces), n),
    }
