
"""Research-only evidence obligations and source-limited semantic adjudication."""
from dataclasses import dataclass
import ntpath
import re

from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_proof_compatibility_v3 import analyze
from egis_soc.course_scoped_proof_v2 import MARKER, ROLES, VALUE, compare_observed
from egis_soc.course_semantic_first_v1 import S, C, I, nli_label, sound_direction
from egis_soc.course_semantic_verifier_v1 import TIME, observed_value, same_clock, typed_premise
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON

VERSION = "course-evidence-grounding-v2"
UNKNOWN = "SEMANTIC_ALIGNMENT_UNRESOLVED"
MISSING = "MISSING_REQUIRED_EVIDENCE"
AMBIGUOUS = "AMBIGUOUS_REFERENT"
UNRELATED = "UNRELATED_OBSERVATION"
CONFLICT = "CONFLICTING_EVIDENCE"
PARTIAL = "PARTIAL_SUPPORT"
SUPPORT = "COMPLETE_SUPPORT"
REFUTE = "COMPLETE_REFUTATION"
TECHNICAL = "TECHNICAL_FAILURE"

SLOTS = ROLES | {
    "transport protocol": ROLES["connection protocol"],
    "sending address": ROLES["source address"],
    "receiving address": ROLES["destination address"],
    "calling account": ("SubjectUserName", SECURITY, (4624, 4625)),
    "local initiation flag": ("Initiated", SYSMON, (3,)),
}
SLOT_NAMES = "|".join(re.escape(role) for role in sorted(SLOTS, key=len, reverse=True))
HOST = r'(?:"[a-z0-9_.-]+"|[a-z0-9_.-]+)'
LOCATED = re.compile(
    rf"(?:(?:on )?(?:host )?(?P<host>{HOST}),? at (?P<time>{TIME.pattern})"
    rf"|at (?P<time2>{TIME.pattern}) on (?:host )?(?P<host2>{HOST})),? (?P<body>.+)", re.I)
SLOT = re.compile(
    rf"(?:the )?(?P<role>{SLOT_NAMES}) (?:was|is|was set to|was listed as|was recorded as) "
    rf"(?P<negated>not )?(?P<value>{VALUE})", re.I)
CLAUSES = re.compile(r'"[^"\r\n]*"|(?P<separator>\s*(?:;|\band\b)\s*)', re.I)
UNOBSERVED = re.compile(
    r"\b(?:because|therefore|in order to|so that|intended to|caused|breach|compromised|"
    r"exfiltrat\w*|authenticat\w+ with|successfully transferred|attempted|might have|"
    r"could have|would have|probably|likely|may have)\b", re.I)
TEMPORAL = re.compile(
    r"\b(?:before|after|earlier|later|precedes|preceded|follows|followed|between|"
    r"simultaneous|concurrent|at the same (?:recorded )?time)\b", re.I)
NAME = r'(?:"[a-z0-9_.:\\/-]+"|[a-z0-9_.:\\/-]+)'
ACTION = r"(?:started|began|launched|was created|appeared)"
OPERAND = rf"(?P<NAME>{NAME})(?: (?P<VERB>{ACTION}))?"
ORDER = re.compile(
    OPERAND.replace("NAME", "left").replace("VERB", "left_verb")
    + r" (?P<relation>occurred before|occurred after|predated|preceded|followed|"
      r"was recorded before|was recorded after|was recorded at the same time as|"
      r"came before|came after|before|after|earlier than|later than|ahead of) "
    + OPERAND.replace("NAME", "right").replace("VERB", "right_verb"), re.I)
OUTCOME = re.compile(
    r"(?:the )?(?:logon|sign-in|login) for (?P<account>[a-z0-9_.-]+) "
    r"(?P<action>succeeded|failed|was accepted|was rejected|went through)", re.I)
SEMANTIC_EVENT = re.compile(
    r"\b(?:launch\w*|start\w*|began|begin\w*|load\w*|connect\w*|traffic|"
    r"logon|login|logged in|sign[- ]?in|creat\w*|network|module|commenced|got under ?way)\b", re.I)
NONATOMIC = re.compile(r"\b(?:twice|thrice|again|all|every|both|first|only|last|another|"
                       r"two|three|four|\d+) (?:times|instances|events|attempts|records)\b|\b(?:twice|thrice|again)\b", re.I)
ALIAS_FIELDS = {
    (SYSMON, 1): ("Image",), (SYSMON, 3): ("Image", "SourceIp", "DestinationIp"),
    (SYSMON, 7): ("Image", "ImageLoaded"), (SYSMON, 11): ("TargetFilename",),
    (SECURITY, 4624): ("TargetUserName",), (SECURITY, 4625): ("TargetUserName",),
}


@dataclass(frozen=True)
class Obligation:
    clause: str
    state: str
    fields: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class Grounding:
    obligations: tuple[Obligation, ...]
    state: str
    rules_verdict: str
    legacy_rules: str
    legacy_reason: str
    operational_fact_eligible: bool
    proof: object
    local_input: tuple[str, str] | None
    local_evidence_id: str | None
    local_direction: str | None


def split_claim(text):
    start, parts = 0, []
    for match in CLAUSES.finditer(text):
        if match["separator"] is not None:
            parts.append(text[start:match.start()].strip())
            start = match.end()
    return (*parts, text[start:].strip())


def aliases(value):
    if not value:
        return set()
    base = ntpath.basename(value).casefold()
    return {value.casefold(), base, ntpath.splitext(base)[0]}


def same_identity_matches(events, host, instant, spec):
    field, provider, codes = spec
    applicable = [e for e in events if e["host"].casefold() == host
                  and e["provider"].casefold() == provider.casefold()
                  and (not codes or e["event_id"] in codes)]
    matches = []
    for event in applicable:
        try:
            if clock(event["timestamp_utc"]) == instant:
                matches.append(event)
        except (KeyError, TypeError, ValueError, OverflowError):
            # An undated applicable observation could be the referenced one.
            return (), AMBIGUOUS
    if len(matches) != 1:
        refs = {e["source_ref"] for e in matches}
        values = {observed_value(e, field) for e in matches}
        state = CONFLICT if len(matches) > 1 and len(refs) == 1 and len(values) > 1 else AMBIGUOUS
        return (), state if matches else UNRELATED
    return matches, None


def slot_obligations(text, events):
    locator = LOCATED.fullmatch(text)
    if not locator:
        outcome = OUTCOME.fullmatch(text)
        if not outcome:
            return ()
        matches = [e for e in events if e["provider"] == SECURITY and e["event_id"] in {4624, 4625}
                   and (observed_value(e, "TargetUserName") or "").casefold() == outcome["account"].casefold()]
        if len(matches) != 1:
            return (Obligation(text, AMBIGUOUS if matches else UNRELATED, ("TargetUserName", "event_id"),
                               reason="SOURCE_AUTH_SUBJECT"),)
        event, = matches
        # A failure could describe a different attempt for the same account.
        # Without an event locator, the opposite outcome is not a refutation.
        consistent = (event["event_id"] == 4624) == (
            outcome["action"].casefold() in {"succeeded", "was accepted", "went through"})
        return (Obligation(text, SUPPORT if consistent else UNKNOWN, ("TargetUserName", "event_id"),
                           (event["evidence_id"],), "SOURCE_AUTH_OBSERVATION"),)
    host = (locator["host"] or locator["host2"]).strip('"').casefold()
    try:
        instant = clock((locator["time"] or locator["time2"]).upper())
    except (ValueError, OverflowError):
        return (Obligation(text, UNKNOWN, reason="INVALID_CLOCK_LOCATOR"),)
    result = []
    parts = split_claim(locator["body"])
    for clause in parts:
        match = SLOT.fullmatch(clause)
        if not match:
            result.append(Obligation(clause, UNKNOWN, reason="OPEN_CLAUSE"))
            continue
        spec = SLOTS[match["role"].casefold()]
        field = spec[0]
        matches, error = same_identity_matches(events, host, instant, spec)
        if error:
            result.append(Obligation(clause, error, (field,), reason="EVENT_LOCATOR_DOES_NOT_BIND"))
            continue
        event, = matches
        value = observed_value(event, field)
        asserted = match["value"].strip('"')
        ids = (event["evidence_id"],)
        if not value:
            result.append(Obligation(clause, MISSING, (field,), ids, "REQUIRED_SOURCE_FIELD_ABSENT"))
            continue
        equality = (value.casefold() == asserted.casefold()
                    if field == "Initiated" and {value.casefold(), asserted.casefold()} <= {"true", "false"}
                    else compare_observed(field, value, asserted))
        state = UNKNOWN if equality is None else SUPPORT if equality != bool(match["negated"]) else REFUTE
        result.append(Obligation(clause, state, (field,), ids, "SOURCE_FUNCTIONAL_ATTRIBUTE"))
    return tuple(result) if any(o.fields for o in result) else ()


def temporal_obligation(text, events):
    match = ORDER.fullmatch(text)
    if not match:
        return None
    bound = []
    for operand in ("left", "right"):
        name = match[operand].strip('"').casefold()
        verb = (match[f"{operand}_verb"] or match["left_verb"] or match["right_verb"] or "").casefold()
        families = {11} if verb in {"was created", "appeared"} else {1} if verb else {1, 11}
        candidates = [e for e in events if e["provider"] == SYSMON and e["event_id"] in families
                      and name in aliases(observed_value(e, "Image" if e["event_id"] == 1 else "TargetFilename"))]
        if len(candidates) != 1:
            return Obligation(text, AMBIGUOUS if candidates else MISSING, ("timestamp_utc",),
                              reason="TEMPORAL_OPERAND_NOT_UNIQUE" if candidates else "TEMPORAL_OPERAND_ABSENT")
        bound.append(candidates[0])
    ids = tuple(e["evidence_id"] for e in bound)
    if len(set(ids)) != 2 or len({e["source_ref"] for e in bound}) != 2 or not same_clock(bound):
        return Obligation(text, AMBIGUOUS, ("timestamp_utc",), ids, "NONCOMPARABLE_EVENT_CLOCK_OR_IDENTITY")
    try:
        first, second = (clock(e["timestamp_utc"]) for e in bound)
    except (KeyError, TypeError, ValueError, OverflowError):
        return Obligation(text, MISSING, ("timestamp_utc",), ids, "EVENT_CLOCK_ABSENT_OR_INVALID")
    relation = match["relation"].casefold()
    if relation == "was recorded at the same time as":
        equal = first == second
    elif first == second:
        return Obligation(text, AMBIGUOUS, ("timestamp_utc",), ids, "CLOCK_PRECISION_TIE")
    elif "after" in relation or relation in {"followed", "later than"}:
        equal = first > second
    else:
        equal = first < second
    return Obligation(text, SUPPORT if equal else REFUTE, ("timestamp_utc",), ids, "BOUND_EVENT_CLOCK_RELATION")


def summarize(obligations):
    states = {o.state for o in obligations}
    if states == {SUPPORT}:
        return SUPPORT
    if REFUTE in states and states <= {REFUTE, SUPPORT}:
        return REFUTE
    for state in (CONFLICT, AMBIGUOUS, MISSING, UNRELATED):
        if state in states:
            return state
    return PARTIAL if states & {SUPPORT, REFUTE} else UNKNOWN


def local_witness(text, events, obligations):
    """Choose a unique applicable source span, not the highest model score.

    This is a research witness candidate, not proof. Ambiguous names and
    unexplained clauses cannot be repaired by high NLI confidence.
    """
    if (TEMPORAL.search(text) or UNOBSERVED.search(text) or NONATOMIC.search(text)
            or not SEMANTIC_EVENT.search(text)
            or len(split_claim(text)) != 1 or any(o.state != UNKNOWN for o in obligations)):
        return None, None
    matches = []
    for event in events:
        fields = ALIAS_FIELDS.get((event["provider"], event["event_id"]), ())
        names = {name for field in fields for name in aliases(observed_value(event, field))}
        if any(re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w.-])", text, re.I) for name in names):
            matches.append(event)
    if len(matches) != 1:
        return None, None
    event, = matches
    return (typed_premise((event,)), text), event["evidence_id"]


def assess(request):
    events = checked_events(request)
    finding = analyze(request)
    direct = sound_direction(request, finding)
    legacy = getattr(direct, "label", getattr(direct, "verdict", I))
    proof = finding.analysis.proof
    text = request.pair.claim.strip().removesuffix(".")
    local, local_id, local_direction = None, None, None
    if MARKER.search(text) or any(char in text for char in ("\r", "\n", "\0")):
        obligations = (Obligation(text, UNKNOWN, reason="CONTROL_OR_PLACEHOLDER"),)
    elif (temporal := temporal_obligation(text, events)):
        obligations = (temporal,)
    elif (slots := slot_obligations(text, events)):
        obligations = slots
    elif legacy != I:
        obligations = (Obligation(text, SUPPORT if legacy == S else REFUTE,
                                  evidence_ids=direct.evidence_ids, reason=direct.reason),)
    elif finding.review_witness and finding.proposition:
        prop = finding.proposition
        witness = finding.review_witness
        bound = [e for e in events if e["evidence_id"] in witness.evidence_ids]
        obligations = (Obligation(text, UNKNOWN, (prop.attribute,), witness.evidence_ids,
                                  "BOUND_ATTRIBUTE_PREDICATE_NEEDS_ALIGNMENT"),)
        if len(bound) == 1 and (actual := observed_value(bound[0], prop.attribute)):
            local = (typed_premise(tuple(bound)) + f"\nThe {prop.owner} was {actual}.", text)
            local_id = bound[0]["evidence_id"]
            local_direction = witness.label
    elif finding.proposition and proof.reason in {
        "RECORD_OR_OWNER_NOT_UNIQUE", "RECORD_OR_OWNER_UNBOUND", "MISSING_OR_INVALID_DECISIVE_FIELD"
    }:
        state = {"RECORD_OR_OWNER_NOT_UNIQUE": AMBIGUOUS, "RECORD_OR_OWNER_UNBOUND": UNRELATED,
                 "MISSING_OR_INVALID_DECISIVE_FIELD": MISSING}[proof.reason]
        obligations = (Obligation(text, state, (finding.proposition.attribute,), proof.evidence_ids, proof.reason),)
    else:
        parts = split_claim(text)
        obligations = tuple(Obligation(clause, UNKNOWN,
                                      reason="UNPROVEN_OUTCOME_OR_RELATION" if UNOBSERVED.search(clause)
                                      else "OPEN_SEMANTIC_CLAUSE") for clause in parts)
        local, local_id = local_witness(text, events, obligations)
    state = summarize(obligations)
    return Grounding(obligations, state, {SUPPORT: S, REFUTE: C}.get(state, I), legacy,
                     proof.reason, proof.label == S and finding.analysis.operational_fact_eligible,
                     proof, local, local_id, local_direction)


def adjudicate(assessment, matched, local_scores):
    """No confidence override of concrete missingness or scoped source proof."""
    if assessment.rules_verdict != I:
        return assessment.rules_verdict, assessment.state
    if matched is None:
        return I, TECHNICAL
    if assessment.state != UNKNOWN:
        return I, assessment.state
    vote = nli_label(local_scores, minimum=.80, margin=.20)
    if assessment.local_direction is not None and vote == assessment.local_direction:
        return vote, "BOUND_ATTRIBUTE_SEMANTIC_ALIGNMENT"
    if assessment.local_input and assessment.local_direction is None and vote == S and matched == S:
        return S, "SOURCE_SPAN_SEMANTIC_SUPPORT"
    return I, UNKNOWN
