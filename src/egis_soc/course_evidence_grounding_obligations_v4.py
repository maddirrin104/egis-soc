"""Development challenger: bind typed propositions before adjudicating them."""
from dataclasses import replace
import re

from egis_soc.course_evidence_grounding_v2 import (
    AMBIGUOUS, LOCATED, MISSING, NAME, REFUTE, SUPPORT, UNKNOWN, UNOBSERVED,
    Obligation, same_identity_matches, split_claim, summarize, temporal_obligation,
)
from egis_soc.course_evidence_grounding_witness_v3 import analyse as witness_analysis
from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_scoped_proof_v2 import MARKER, ROLES, VALUE, compare_observed
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.course_semantic_verifier_v1 import TIME, observed_value
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON

VERSION = "course-evidence-grounding-obligations-v4"
FIELDS = ROLES | {
    "transport": ROLES["connection protocol"],
    "transport protocol": ROLES["connection protocol"],
    "sender address": ROLES["source address"],
    "receiver address": ROLES["destination address"],
    "sender port": ROLES["source port"],
    "receiver port": ROLES["destination port"],
    "parent executable": ROLES["parent program"],
    "child executable": ROLES["child process image"],
    "module image": ROLES["loaded module"],
    "module loader": ("Image", SYSMON, (7,)),
    "launch image": ROLES["child process image"],
    "registry actor": ("Image", SYSMON, (12, 13, 14)),
    "initiating account": ("SubjectUserName", SECURITY, (4624, 4625)),
    "affected account": ROLES["target account"],
}
ROLE = "|".join(re.escape(role) for role in sorted(FIELDS, key=len, reverse=True))
VALUE_SLOT = rf"(?P<negated>not )?(?P<value>{VALUE})"
STATEMENTS = tuple(re.compile(pattern, re.I) for pattern in (
    rf"(?:the )?(?:record|observation|telemetry) (?:identifies|lists|records|reports|names) "
    rf"(?:the )?(?P<role>{ROLE}) as {VALUE_SLOT}",
    rf"(?:the )?(?P<role>{ROLE}) (?:was|is) (?:reported as |recorded as |listed as )?{VALUE_SLOT}",
    rf"{VALUE_SLOT} (?:is|was) (?:the )?(?P<role>{ROLE})",
))
PREFIX = re.compile(rf"(?P<body>.+) (?P<location>(?:on .+ at |at {TIME.pattern} on ).+)", re.I)
UNOBSERVED_QUALIFIER = re.compile(r"\b(?:alleged|possible|suspected|estimated)\b", re.I)
NOUN = rf"(?:the )?(?P<kind>creation|launch|start|startup) of (?P<name>{NAME})"
NOUN_ORDER = re.compile(
    NOUN.replace("kind", "kind_a").replace("name", "name_a")
    + r" (?P<relation>predates|occurred before|occurred after|was observed before|was observed after|"
      r"was recorded at the same time as) "
    + NOUN.replace("kind", "kind_b").replace("name", "name_b"), re.I,
)
TEMPORAL_NORMAL = {"predates": "preceded", "was observed before": "before", "was observed after": "after"}


def located_parts(text):
    match = LOCATED.fullmatch(text)
    if not match and (suffix := PREFIX.fullmatch(text)):
        match = LOCATED.fullmatch(suffix["location"] + " " + suffix["body"])
    if match:
        host = (match["host"] or match["host2"]).strip('"').casefold()
        time = (match["time"] or match["time2"]).upper()
        return host, clock(time), split_claim(match["body"])
    return None


def bind_clause(clause, events, host, instant):
    for pattern in STATEMENTS:
        if match := pattern.fullmatch(clause):
            break
    else:
        return Obligation(clause, UNKNOWN, reason="OPEN_PROPOSITION_NOT_PROVEN")
    spec = FIELDS[match["role"].casefold()]
    field = spec[0]
    matches, error = same_identity_matches(events, host, instant, spec)
    if error:
        return Obligation(clause, error, (field,), reason="PROPOSITION_LOCATOR_REJECTED")
    event, = matches
    ids = (event["evidence_id"],)
    value = observed_value(event, field)
    if value is None:
        return Obligation(clause, MISSING, (field,), ids, "PROPOSITION_FIELD_ABSENT")
    equality = compare_observed(field, value, match["value"].strip('"'))
    state = UNKNOWN if equality is None else SUPPORT if equality != bool(match["negated"]) else REFUTE
    return Obligation(clause, state, (field,), ids, "SOURCE_BOUND_ROLE_PROPOSITION")


def proposition_obligations(text, events):
    try:
        located = located_parts(text)
    except (ValueError, OverflowError):
        return ()
    if not located:
        return ()
    host, instant, parts = located
    obligations = tuple(bind_clause(clause, events, host, instant) for clause in parts)
    return obligations if any(ob.fields for ob in obligations) else ()


def noun_relation(text, events):
    if not (match := NOUN_ORDER.fullmatch(text)):
        return None
    left, right = ("was created" if match[kind].casefold() == "creation" else "started"
                   for kind in ("kind_a", "kind_b"))
    phrase = match["relation"].casefold()
    relation = TEMPORAL_NORMAL.get(phrase, phrase)
    witness = temporal_obligation(f'{match["name_a"]} {left} {relation} {match["name_b"]} {right}', events)
    return replace(witness, clause=text) if witness else None


def analyse(request, *, roles=True, temporal=True):
    """Extend only unresolved research paths; never broaden release eligibility."""
    base = witness_analysis(request)
    if base.state != UNKNOWN or base.local_direction is not None:
        return base
    text = request.pair.claim.strip().removesuffix(".")
    if MARKER.search(text) or any(c in text for c in ("\r", "\n", "\0")) or UNOBSERVED.search(text):
        return base
    if UNOBSERVED_QUALIFIER.search(text):
        return base
    events = checked_events(request)
    relation = noun_relation(text, events) if temporal else None
    obligations = (relation,) if relation else proposition_obligations(text, events) if roles else ()
    if not obligations:
        return base
    state = summarize(obligations)
    # Multiple fully evaluated attributes may refer to independent observations,
    # but a conjunction about one record needs one shared witness.
    if len(obligations) > 1 and state in {SUPPORT, REFUTE} and len(
        {ob.evidence_ids for ob in obligations}
    ) != 1:
        state = AMBIGUOUS
    return replace(base, obligations=obligations, state=state, rules_verdict={SUPPORT: S, REFUTE: C}.get(state, I),
                   local_input=None, local_evidence_id=None)
