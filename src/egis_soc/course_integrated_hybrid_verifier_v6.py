"""Scoped, research-only verifier; never use its verdict to authorize release."""
from dataclasses import dataclass, replace
import re

from egis_soc.course_evidence_grounding_clock_v5 import OPERAND, clock_witness
from egis_soc.course_evidence_grounding_obligations_v4 import (
    UNOBSERVED_QUALIFIER, located_parts, noun_relation, proposition_obligations,
)
from egis_soc.course_evidence_grounding_v2 import (
    AMBIGUOUS, LOCATED, MISSING, PARTIAL, REFUTE, SUPPORT, TECHNICAL, TEMPORAL, UNKNOWN,
    UNOBSERVED, UNRELATED, Obligation, slot_obligations, summarize,
)
from egis_soc.course_evidence_grounding_witness_v3 import analyse as witness_analysis, same_locator
from egis_soc.course_scoped_proof_v2 import MARKER, VALUE, compare_observed
from egis_soc.course_semantic_first_v1 import C, I, S, combined_label, nli_label
from egis_soc.course_semantic_verifier_v1 import observed_value
from egis_soc.development.contract import VerifierInput
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SYSMON

VERSION = "course-integrated-hybrid-verifier-v6"
PARSER_UNRESOLVED = "PARSER_UNRESOLVED"
NATURAL_CLOCK = re.compile(
    OPERAND.replace("?P<", "?P<a_")
    + r" (?P<relation>preceded|followed|was recorded before|was recorded after) "
    + OPERAND.replace("?P<", "?P<b_"), re.I,
)
BOUND_ATTRIBUTE = "BOUND_ATTRIBUTE_PREDICATE_NEEDS_ALIGNMENT"
OBSERVED = re.compile(
    r"(?:an? observation of )?(?P<event>.+) was "
    r"(?:recorded|observed|logged|documented|captured|seen|noted)", re.I,
)
EVENT_TYPES = (
    (1, re.compile(r"(?:a |the )?(?:process|program|application) (?:creation|launch|startup)", re.I), None),
    (3, re.compile(r"(?:a |the )?(?:network )?connection(?: event)?", re.I), None),
    (3, re.compile(r"(?P<value>tcp|udp|icmpv6?) traffic", re.I), "Protocol"),
    (7, re.compile(r"(?:a |the )?(?:module|library) load", re.I), None),
    (11, re.compile(rf"(?:the )?(?:file )?creation of (?P<value>{VALUE})", re.I), "TargetFilename"),
)


@dataclass(frozen=True)
class Witness:
    """Only spans from the request's validated canonical records."""

    evidence_id: str
    source_ref: str
    subject: str
    referent: tuple[str, int, str | None]
    source_spans: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class FactualObligation:
    claim_span: str
    predicate: str
    role_fields: tuple[str, ...]
    polarity: str
    modality: str
    temporal: bool
    state: str
    reason: str
    witnesses: tuple[Witness, ...]

    @property
    def supporting_witnesses(self):
        return self.witnesses if self.state == SUPPORT else ()

    @property
    def refuting_witnesses(self):
        return self.witnesses if self.state == REFUTE else ()


@dataclass(frozen=True)
class Plan:
    obligations: tuple[FactualObligation, ...]
    state: str
    rules_verdict: str
    operational_fact_eligible: bool
    local_input: tuple[str, str] | None
    local_direction: str | None


@dataclass(frozen=True)
class Verdict:
    label: str
    reason: str
    matched_ml: str | None
    local_vote: str | None
    technical_failure: bool
    review_required: bool
    operational_fact_eligible: bool


def record_clock(text, events):
    """Normalize just the predicate; V5 validates both typed record locators."""
    natural = NATURAL_CLOCK.fullmatch(text)
    if not natural:
        return clock_witness(text, events)
    pattern = 'event {} on host {} at {}'
    left, right = [
        pattern.format(natural[prefix + "code"], natural[prefix + "host"], natural[prefix + "time"])
        for prefix in ("a_", "b_")
    ]
    relation = natural["relation"].casefold()
    order = "later" if relation in {"followed", "was recorded after"} else "earlier"
    obligation = clock_witness(f"{left} was logged {order} than {right}", events)
    return replace(obligation, clause=text) if obligation else None


def observed_event(text, events):
    """A V3 locator is a candidate; discharge every observed-event argument."""
    if not (locator := LOCATED.fullmatch(text)) or not (phrase := OBSERVED.fullmatch(locator["body"])):
        return None
    for code, pattern, field in EVENT_TYPES:
        if (match := pattern.fullmatch(phrase["event"])):
            break
    else:
        return None
    fields = ("host", "timestamp_utc", "event_id") + ((field,) if field else ())
    try:
        matches, error = same_locator(
            events, locator["host"] or locator["host2"], locator["time"] or locator["time2"])
    except (ValueError, OverflowError):
        return Obligation(text, AMBIGUOUS, fields, reason="INVALID_EVENT_LOCATOR")
    if error:
        return Obligation(text, error, fields, reason="OBSERVATION_LOCATOR_REJECTED")
    event, = matches
    if (event["provider"], event["event_id"]) != (SYSMON, code):
        return Obligation(text, UNRELATED, fields, reason="OTHER_EVENT_TYPE")
    ids = (event["evidence_id"],)
    if field:
        value = observed_value(event, field)
        if value is None:
            return Obligation(text, MISSING, fields, ids, "OBSERVATION_ARGUMENT_ABSENT")
        if compare_observed(field, value, match["value"].strip('"')) is not True:
            # A different file/flow at that time does not establish that this
            # asserted observation did not occur.
            return Obligation(text, UNRELATED, fields, ids, "OTHER_EVENT_ARGUMENT")
    return Obligation(text, SUPPORT, fields, ids, "LOCATOR_AND_OBSERVATION_ARGUMENTS_BOUND")


def witnessed(obligation, events, *, unobserved=False):
    support = []
    temporal = "CLOCK" in obligation.reason or "TEMPORAL" in obligation.reason
    for eid in obligation.evidence_ids:
        event = events[eid]
        time = event.get("timestamp_utc")
        spans = [
            (field, value) for field in obligation.fields
            if (value := str(event[field]) if field in {"host", "event_id", "timestamp_utc"}
                and event.get(field) is not None else observed_value(event, field)) is not None
        ]
        support.append(Witness(eid, event["source_ref"], event["host"],
                               (event["provider"], event["event_id"], time), tuple(spans)))
    if temporal:
        predicate = "recorded_time_relation"
    elif obligation.fields:
        predicate = "source_attribute_or_event"
    else:
        predicate = "source_proposition"
    return FactualObligation(
        obligation.clause, predicate, obligation.fields,
        "negative" if re.search(r"\b(?:not|never|without)\b", obligation.clause, re.I) else "affirmative",
        "qualified_or_inferred" if unobserved else "asserted", temporal,
        obligation.state, obligation.reason, tuple(support),
    )


def plan(request: VerifierInput, *, roles=True, temporal=True, local=True) -> Plan:
    events = checked_events(request)
    text = request.pair.claim.strip().removesuffix(".")
    base = witness_analysis(request)
    obligations = base.obligations
    dangerous_surface = (MARKER.search(text) or any(char in text for char in ("\r", "\n", "\0"))
                         or UNOBSERVED.search(text) or UNOBSERVED_QUALIFIER.search(text))
    if not dangerous_surface:
        if temporal and base.state == UNKNOWN:
            try:
                relation = record_clock(text, events) or noun_relation(text, events)
            except (TypeError, ValueError, OverflowError):
                relation = Obligation(text, AMBIGUOUS, reason="NONCOMPARABLE_SOURCE_CLOCK")
            if relation:
                obligations = (relation,)

        if roles and obligations is base.obligations and base.state in {UNKNOWN, PARTIAL}:
            try:
                extra = proposition_obligations(text, events)
                slots = slot_obligations(text, events) if extra and located_parts(text) else ()
            except (TypeError, ValueError, OverflowError):
                extra, slots = (), ()
            if extra:
                # Preserve a specifically bound V2 atom, and fill only its open syntax.
                obligations = (tuple(right if left.state == UNKNOWN and not left.fields else left
                                     for left, right in zip(slots, extra, strict=True)) if slots else extra)
        if obligations is base.obligations and base.state == UNKNOWN and base.local_direction is None:
            if observation := observed_event(text, events):
                obligations = (observation,)

    state = summarize(obligations)
    if len(obligations) > 1 and state in {SUPPORT, REFUTE}:
        # A sentence asserting several properties of one record must use the
        # same record for all properties, not one convenient match per clause.
        common = set.intersection(*(set(atom.evidence_ids) for atom in obligations))
        if len(common) != 1:
            state = AMBIGUOUS

    if dangerous_surface or (not temporal and TEMPORAL.search(text)):
        obligations = (Obligation(text, UNKNOWN, reason="UNASSESSED_SURFACE"),)
        state = PARSER_UNRESOLVED

    # A V3 locator match narrows where to look, not what claim it proves.
    # Only a completely bound functional attribute can use a semantic speech-
    # act alignment: its identity, ownership, value and direction came from source.
    local_eligible = (
        local and state == UNKNOWN and obligations is base.obligations and len(obligations) == 1
        and obligations[0].reason == BOUND_ATTRIBUTE and base.local_direction in {S, C}
        and len(obligations[0].evidence_ids) == 1 and base.local_input is not None
    )
    if state == UNKNOWN and not any(atom.evidence_ids or atom.fields for atom in obligations):
        state = PARSER_UNRESOLVED
    by_id = {event["evidence_id"]: event for event in events}
    return Plan(
        tuple(witnessed(atom, by_id, unobserved=bool(dangerous_surface)) for atom in obligations), state,
        {SUPPORT: S, REFUTE: C}.get(state, I), base.operational_fact_eligible,
        base.local_input if local_eligible else None, base.local_direction if local_eligible else None,
    )


def adjudicate(analysis: Plan, legacy_scores, graph_scores, local_scores=None) -> Verdict:
    """Whole-claim scores are visible to the exact control, not standalone proof."""
    whole = combined_label(legacy_scores, graph_scores)
    local = nli_label(local_scores, minimum=.80, margin=.20) if analysis.local_input else None
    technical = whole is None or (analysis.local_input is not None and local is None)
    matched = local if whole == I and local in {S, C} else whole
    if analysis.rules_verdict != I:
        label, reason = analysis.rules_verdict, analysis.state
    elif technical:
        label, reason = I, TECHNICAL
    elif analysis.local_direction is not None and local == analysis.local_direction:
        label, reason = local, "BOUND_ATTRIBUTE_SEMANTIC_ALIGNMENT"
    else:
        label, reason = I, analysis.state
    return Verdict(label, reason, matched, local, technical,
                   technical or label != S or not analysis.operational_fact_eligible,
                   analysis.operational_fact_eligible)
