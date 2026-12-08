"""Research-only proof-first recovery; no change to operational eligibility."""
from dataclasses import replace
import re

from egis_soc.course_evidence_grounding_obligations_v4 import (
    STATEMENTS, UNOBSERVED_QUALIFIER, VALUE_SLOT, located_parts,
)
from egis_soc.course_evidence_grounding_v2 import NONATOMIC, PARTIAL, UNKNOWN, UNOBSERVED
from egis_soc.course_integrated_hybrid_verifier_v6 import PARSER_UNRESOLVED
from egis_soc.course_scoped_proof_v2 import MARKER
from egis_soc.course_semantic_first_v1 import C, I, S, nli_label
from egis_soc.course_verifier_recovery_v8 import (
    MAX_CITATIONS, MAX_CLAUSES, MINIMUM, MARGIN, REPORTERS, ROLE_SLOT, RecoveryPlan, bind_atom,
)
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events


SUBJECT = rf"(?:the )?{REPORTERS}"
EXACT = STATEMENTS + tuple(re.compile(pattern, re.I) for pattern in (
    rf"{SUBJECT} (?:shows|documents|records|reports|lists|specifies|notes|displays|gives|captures|logs)"
    rf" {ROLE_SLOT} as {VALUE_SLOT}",
    rf"{ROLE_SLOT} (?:was|is) (?:shown|documented|specified|noted|displayed|given|captured|logged|listed|recorded|reported)"
    rf" as {VALUE_SLOT}(?: (?:in|by) {SUBJECT})?",
    rf"{VALUE_SLOT} (?:is|was) what {SUBJECT} (?:shows|documents|lists|specifies|notes|displays|gives)"
    rf" for {ROLE_SLOT}",
    rf"according to {SUBJECT}, {ROLE_SLOT} (?:was|is) {VALUE_SLOT}",
))
# Candidate predicates, not a license to score arbitrary unparsed text.
# Subjects, complements, and polarity stay explicit and fully accounted for.
OPEN = tuple(re.compile(pattern, re.I) for pattern in (
    rf"{SUBJECT} (?:puts|places|pins) {ROLE_SLOT} at {VALUE_SLOT}",
    rf"{SUBJECT} (?:sets out|writes down|labels|tags) {ROLE_SLOT} as {VALUE_SLOT}",
    rf"{ROLE_SLOT} (?:was|is) (?:set out|written down|labeled|tagged) as {VALUE_SLOT}"
    rf" (?:in|by) {SUBJECT}",
))


def make_proof(request, baseline):
    if (baseline.rules_verdict != I or baseline.local_input is not None
            or baseline.state not in {PARSER_UNRESOLVED, PARTIAL, UNKNOWN}):
        return RecoveryPlan(baseline, "BASELINE")
    text = request.pair.claim.strip().removesuffix(".")
    if (MARKER.search(text) or any(c in text for c in "\r\n\0")
            or UNOBSERVED.search(text) or UNOBSERVED_QUALIFIER.search(text) or NONATOMIC.search(text)):
        return RecoveryPlan(baseline, "UNLICENSED_ASSERTION")
    try:
        located = located_parts(text)
    except (TypeError, ValueError, OverflowError):
        return RecoveryPlan(baseline, "INVALID_LOCATOR")
    if located is None:
        return RecoveryPlan(baseline, "NO_EXPLICIT_SHARED_LOCATOR")
    host, instant, clauses = located
    events = checked_events(request)
    if len(clauses) > MAX_CLAUSES or len(events) > MAX_CITATIONS:
        return RecoveryPlan(baseline, "BINDING_BUDGET_EXCEEDED")
    atoms = []
    for clause in clauses:
        exact = next((match for rule in EXACT if (match := rule.fullmatch(clause))), None)
        match = exact or next((match for rule in OPEN if (match := rule.fullmatch(clause))), None)
        if match is None:
            return RecoveryPlan(baseline, "UNCOVERED_CLAUSE")
        atom, error = bind_atom(clause, match, exact is None, events, host, instant)
        if error:
            return RecoveryPlan(baseline, error)
        if atom.alignment is not None:
            polarity = "not " if atom.negated else ""
            # Use a co-referential symbol only for reporting interpretation.
            # The original asserted value already participates in factual proof.
            start, end = match.span("value")
            masked = f"{clause[:start]}value X{clause[end:]}"
            # Ask whether the clause licenses the canonical reporting reading,
            # not whether a generic report implies the clause's stronger verb.
            premise = masked[0].upper() + masked[1:].rstrip(".") + "."
            hypothesis = f"According to the record, the {match['role'].casefold()} was {polarity}value X."
            atom = replace(atom, alignment=(premise, hypothesis))
        atoms.append(atom)
    if len({a.evidence_id for a in atoms}) != 1 or len({a.field for a in atoms}) != len(atoms):
        return RecoveryPlan(baseline, "NO_SINGLE_RECORD_WITH_DISTINCT_ROLES")
    status = "OPEN_REPORTING_PREDICATE" if any(a.alignment is not None for a in atoms) else "COMPLETE_EXACT_PROOF"
    return RecoveryPlan(baseline, status, tuple(atoms))


def adjudicate(proof, prior, alignment_scores, *, learned):
    """Learned votes establish a reporting reading, never the factual direction."""
    if prior.technical_failure:
        return replace(prior, label=I, review_required=True)
    exact = replace(prior, label=proof.baseline.rules_verdict, reason=proof.baseline.state,
                    review_required=prior.review_required or proof.baseline.rules_verdict != S)
    if not proof.atoms:
        return prior if learned else exact
    if proof.alignment_pairs:
        if not learned:
            return replace(exact, reason="OPEN_REPORTING_PREDICATE")
        if len(alignment_scores) != len(proof.alignment_pairs):
            raise ValueError("incomplete_alignment_receipt")
        votes = tuple(nli_label(scores, minimum=MINIMUM, margin=MARGIN) for scores in alignment_scores)
        if any(vote is None for vote in votes):
            return replace(exact, reason="ALIGNMENT_TECHNICAL_FAILURE", technical_failure=True)
        if any(vote != S for vote in votes):
            return replace(exact, reason="PREDICATE_ALIGNMENT_NOT_ESTABLISHED")
    label = C if any(atom.direction == C for atom in proof.atoms) else S
    reason = "LEARNED_REPORTING_ALIGNMENT" if proof.alignment_pairs else proof.status
    return replace(exact, label=label, reason=reason, review_required=True)
