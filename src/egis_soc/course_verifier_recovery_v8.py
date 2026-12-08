"""Development-only compositional recovery of cited functional observations."""
from dataclasses import dataclass, replace
import re

from egis_soc.course_evidence_grounding_obligations_v4 import (
    FIELDS, ROLE, STATEMENTS, UNOBSERVED_QUALIFIER, VALUE_SLOT, located_parts,
)
from egis_soc.course_evidence_grounding_v2 import (
    NONATOMIC, PARTIAL, UNKNOWN, UNOBSERVED, same_identity_matches,
)
from egis_soc.course_integrated_hybrid_verifier_v6 import PARSER_UNRESOLVED, Plan, adjudicate, plan
from egis_soc.course_integrated_hybrid_verifier_v7 import bind_observation, compact_attribute_input
from egis_soc.course_scoped_proof_v2 import MARKER, compare_observed
from egis_soc.course_semantic_first_v1 import C, I, S, nli_label
from egis_soc.course_semantic_verifier_v1 import observed_value
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events


VERSION = "course-verifier-recovery-v8-dev"
MINIMUM, MARGIN = .80, .20  # Unchanged local semantic policy.
MAX_CLAUSES = 4
MAX_CITATIONS = 8
ROLE_SLOT = rf"(?:the )?(?P<role>{ROLE})"
REPORTERS = r"(?:record|observation|telemetry|entry|trace)"
ACTIVE = r"(?:shows?|documents?|specifies?|notes?|displays?|gives?|sets? out|writes? down|labels?)"
PASSIVE = r"(?:shown|documented|specified|noted|displayed|given|set out|written down|labeled)"
PROPOSALS = tuple(re.compile(expr, re.I) for expr in (
    rf"(?:the )?{REPORTERS} {ACTIVE} {ROLE_SLOT} as {VALUE_SLOT}",
    rf"{ROLE_SLOT} (?:was|is) {PASSIVE} as {VALUE_SLOT}(?: (?:in|by) (?:the )?{REPORTERS})?",
    rf"{VALUE_SLOT} (?:is|was) what (?:the )?{REPORTERS} {ACTIVE} for {ROLE_SLOT}",
))
CHANNELS = {"microsoft-windows-sysmon": {"operational", "microsoft-windows-sysmon/operational"},
            "microsoft-windows-security-auditing": {"security"}, "suricata": {"alerts"}}


@dataclass(frozen=True)
class BoundAtom:
    field: str
    evidence_id: str
    observed: str
    asserted: str
    negated: bool
    direction: str
    alignment: tuple[str, str] | None
    factual_pair: tuple[str, str]


@dataclass(frozen=True)
class RecoveryPlan:
    baseline: Plan
    status: str
    atoms: tuple[BoundAtom, ...] = ()

    @property
    def alignment_pairs(self):
        return tuple(atom.alignment for atom in self.atoms if atom.alignment is not None)


def interpret(clause):
    for pattern in STATEMENTS:
        if match := pattern.fullmatch(clause):
            return match, False
    for pattern in PROPOSALS:
        if match := pattern.fullmatch(clause):
            return match, True
    return None, False


def bind_atom(clause, match, alignment, events, host, instant):
    role = match["role"].casefold()
    spec = FIELDS[role]
    field = spec[0]
    matches, error = same_identity_matches(events, host, instant, spec)
    if error:
        return None, error
    event, = matches
    if event["channel"].casefold() not in CHANNELS.get(event["provider"].casefold(), ()):
        return None, "UNVERIFIED_SOURCE_CHANNEL"
    if sum(row["source_ref"] == event["source_ref"] for row in events) != 1:
        return None, "AMBIGUOUS_SOURCE_RECORD"
    observed = observed_value(event, field)
    negated, asserted = bool(match["negated"]), match["value"].strip('"')
    equal = compare_observed(field, observed, asserted)
    if equal is None:
        return None, "MISSING_OR_INVALID_FUNCTIONAL_VALUE"
    direction = S if equal != negated else C
    # The canonical assertion has the *asserted* value and polarity. NLI on
    # this pair checks wording, not whether that value is observed. The
    # distinct factual input has the actual source value and goes to both arms.
    polarity = "not " if negated else ""
    normalized = f"The record lists the {role} as {polarity}{asserted}."
    factual = f"The record lists the {role} as {observed}."
    text = clause[0].upper() + clause[1:].rstrip(".") + "."
    return BoundAtom(field, event["evidence_id"], observed, asserted, negated, direction,
                     (normalized, text) if alignment else None, (factual, text)), None


def make_plan(request):
    baseline = bind_observation(request, plan(request))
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
        match, needs_alignment = interpret(clause)
        if match is None:
            return RecoveryPlan(baseline, "UNCOVERED_CLAUSE")
        atom, error = bind_atom(clause, match, needs_alignment, events, host, instant)
        if error:
            return RecoveryPlan(baseline, error)
        atoms.append(atom)
    if len({a.evidence_id for a in atoms}) != 1 or len({a.field for a in atoms}) != len(atoms):
        return RecoveryPlan(baseline, "NO_SINGLE_RECORD_WITH_DISTINCT_ROLES")
    # Do not invent another deterministic arm for previously exact syntax.
    if not any(a.alignment is not None for a in atoms):
        return RecoveryPlan(baseline, "NO_OPEN_OBSERVATION_PREDICATE")
    return RecoveryPlan(baseline, "BOUND_AWAITING_ALIGNMENT", tuple(atoms))


def decide(recovery, whole_scores, graph_scores, baseline_local_scores, alignment_scores):
    result = adjudicate(recovery.baseline, whole_scores, graph_scores, baseline_local_scores)
    if not recovery.atoms or result.technical_failure:
        return result
    pairs = recovery.alignment_pairs
    if len(alignment_scores) != len(pairs):
        raise ValueError("incomplete_alignment_receipt")
    votes = tuple(nli_label(scores, minimum=MINIMUM, margin=MARGIN) for scores in alignment_scores)
    if any(vote is None for vote in votes):
        return replace(result, reason="ALIGNMENT_TECHNICAL_FAILURE", technical_failure=True)
    if any(vote != S for vote in votes):
        return replace(result, reason="PREDICATE_ALIGNMENT_NOT_ESTABLISHED")
    direction = C if any(atom.direction == C for atom in recovery.atoms) else S
    return replace(result, label=direction, reason="COMPLETE_SOURCE_BOUND_SEMANTIC_COMPOSITION",
                   review_required=True)


def baseline_view(recovery):
    return compact_attribute_input(recovery.baseline)
