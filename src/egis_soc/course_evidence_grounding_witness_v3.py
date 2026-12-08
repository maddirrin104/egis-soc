
"""Research challenger: anchor natural predicates to an actual observation."""
from dataclasses import replace
import re

from egis_soc.course_evidence_grounding_v2 import (
    AMBIGUOUS, LOCATED, MISSING, NONATOMIC, UNKNOWN, UNRELATED, UNOBSERVED, Obligation,
    adjudicate, assess, split_claim, temporal_obligation,
)
from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_semantic_first_v1 import C, I, S, nli_label
from egis_soc.course_semantic_verifier_v1 import observed_value, typed_premise
from egis_soc.pds01.course_natural_v1 import FIELD_NAMES, OBSERVATION
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SYSMON

VERSION = "course-evidence-grounding-witness-v3"
TYPES = {
    (SYSMON, 1): re.compile(r"\b(?:process|program|app|execution|launch|start|commence)\w*\b", re.I),
    (SYSMON, 3): re.compile(r"\b(?:flow|connection|traffic|segment|transport)\w*\b", re.I),
    (SYSMON, 7): re.compile(r"\b(?:module|library|plug-in|dll|load)\w*\b", re.I),
    (SYSMON, 11): re.compile(r"\b(?:file|document|creation|created)\w*\b", re.I),
}
UNVERIFIED_RELATION = re.compile(
    r"\b(?:then|before|after|instead|without|on behalf of|saved by|uploaded|"
    r"transferred|owned by|source of|completion|as a result|not|never)\b", re.I)
QUERY = re.compile(r'\b(?:recorded|observed|logged|listed|documented|captured|seen|noted)\b', re.I)
TERM = r'(?:the )?(?P<kind>creation|launch|start) of (?P<name>"[a-z0-9_.:\\/-]+"|[a-z0-9_.:\\/-]+)'
EVENT_NOUN_ORDER = re.compile(
    TERM.replace("kind", "kind_a").replace("name", "name_a")
    + r" (?P<relation>preceded|followed|was before|was after) "
    + TERM.replace("kind", "kind_b").replace("name", "name_b"), re.I)


def same_locator(events, host, timestamp, code=None):
    """A missing time on a plausible record prevents a unique match."""
    instant = clock(timestamp.upper())
    matches = []
    for event in events:
        if event["host"].casefold() != host.strip('"').casefold() or (
            code is not None and event["event_id"] != code
        ):
            continue
        try:
            if clock(event["timestamp_utc"]) == instant:
                matches.append(event)
        except (KeyError, ValueError, TypeError, OverflowError):
            return (), AMBIGUOUS
    if len(matches) == 1:
        return tuple(matches), None
    return (), AMBIGUOUS if matches else UNRELATED


def scoped_atomic_probe(text, events):
    """Do not use NLI on a different record just because words match."""
    if len(split_claim(text)) != 1 or UNOBSERVED.search(text) or NONATOMIC.search(text):
        return None, None
    if record := OBSERVATION.fullmatch(text):
        prefix = "historical_" if record["historical_code"] else ""
        date = record[prefix + "time"]
        field = FIELD_NAMES.get(record[prefix + "field"].casefold())
        if not field or not date:
            return None, None
        matches, state = same_locator(events, record[prefix + "host"], date, int(record[prefix + "code"]))
        if state:
            return Obligation(text, state, (field,), reason="IDENTITY_LOCATOR_REJECTED"), None
        event, = matches
        if observed_value(event, field) is None:
            return Obligation(text, MISSING, (field,), (event["evidence_id"],), "CANONICAL_REQUIRED_FIELD_ABSENT"), None
        # The original exact reasoning already judged this syntax. Do not
        # relax an unresolved comparison by adding more global confidence.
        return None, None
    locator = LOCATED.fullmatch(text)
    if not locator:
        return None, None
    body = locator["body"]
    if not QUERY.search(body) or UNVERIFIED_RELATION.search(body):
        return None, None
    host = locator["host"] or locator["host2"]
    timestamp = locator["time"] or locator["time2"]
    matches, state = same_locator(events, host, timestamp)
    if state:
        return Obligation(text, state, reason="IDENTITY_LOCATOR_REJECTED"), None
    event, = matches
    cue = TYPES.get((event["provider"], event["event_id"]))
    if not cue or not cue.search(body):
        return None, None
    return (Obligation(text, UNKNOWN, ("host", "timestamp_utc", "event_id"), (event["evidence_id"],),
                       "SOURCE_EVENT_LOCATOR_NEEDS_RELATION_ALIGNMENT"),
            (typed_premise((event,)), text))


def analyse(request):
    base = assess(request)
    if base.state != UNKNOWN or base.local_direction is not None:
        return base
    text = request.pair.claim.strip().removesuffix(".")
    events = checked_events(request)
    if order := EVENT_NOUN_ORDER.fullmatch(text):
        # Resolve both operands via the existing named-event clock predicate.
        verb = {"creation": "was created", "launch": "started", "start": "started"}
        canonical = (f'{order["name_a"]} {verb[order["kind_a"].casefold()]} '
                     f'{order["relation"].casefold().removeprefix("was ")} '
                     f'{order["name_b"]} {verb[order["kind_b"].casefold()]}')
        witness = temporal_obligation(canonical, events)
        if witness:
            direction = {"COMPLETE_SUPPORT": S, "COMPLETE_REFUTATION": C}.get(witness.state, I)
            return replace(base, obligations=(replace(witness, clause=text),), state=witness.state,
                           rules_verdict=direction)
    try:
        witness, local = scoped_atomic_probe(text, events)
    except (ValueError, OverflowError):
        return base
    if witness:
        return replace(base, obligations=(witness,), state=witness.state,
                       local_input=local, local_evidence_id=witness.evidence_ids[0] if local else None)
    return base


def decide(snapshot, whole, scores):
    verdict, origin = adjudicate(snapshot, whole, scores)
    if (verdict == I and origin == UNKNOWN and snapshot.local_input
            and snapshot.obligations[0].reason == "SOURCE_EVENT_LOCATOR_NEEDS_RELATION_ALIGNMENT"
            and nli_label(scores, minimum=.80, margin=.20) == S):
        return S, "LOCATOR_BOUND_RESEARCH_SEMANTIC_SUPPORT"
    return verdict, origin
