"""Bounded research-only composition of separately witnessed event operands."""
from dataclasses import dataclass, replace
import re

from egis_soc.course_evidence_grounding_v2 import HOST, NAME, split_claim
from egis_soc.course_evidence_grounding_obligations_v4 import UNOBSERVED_QUALIFIER
from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_integrated_hybrid_verifier_v6 import PARSER_UNRESOLVED
from egis_soc.course_proof_first_development import make_proof
from egis_soc.course_scoped_proof_v2 import MARKER, compare_observed
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.course_semantic_verifier_v1 import TIME, observed_value, same_clock
from egis_soc.course_verifier_recovery_v8 import CHANNELS, MAX_CITATIONS
from egis_soc.operational_runtime import make_request
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON


START = (SYSMON, 1, "Image")
FILE = (SYSMON, 11, "TargetFilename")
SIGN_IN = (SECURITY, 4624, "TargetUserName")
FAMILIES = {"start": START, "startup": START, "launch": START,
            "creation": FILE, "successful logon": SIGN_IN, "successful sign-in": SIGN_IN}
ACTIONS = {"started": START, "launched": START, "was started": START,
           "was launched": START, "was created": FILE, "signed in successfully": SIGN_IN}
HOST_LOCATOR = rf"on (?:host )?(?P<host>{HOST})"
LOCATOR = rf"{HOST_LOCATOR}(?: at (?P<stamp>{TIME.pattern}))?"
NOUN = "|".join(FAMILIES)
ACTION = "|".join(ACTIONS)
OPERAND = rf"(?:the (?:{NOUN}) (?:of|for) {NAME}|(?:the )?(?:event|record) [0-9]{{1,10}}|{NAME} (?:{ACTION}))(?: {LOCATOR})?"
ORDER_WORDS = {"before": "before", "earlier than": "before", "after": "after", "later than": "after",
               "preceded": "before", "followed": "after", "preceded by": "after",
               "followed by": "before", "same recorded timestamp as": "same"}
ORDER_FORM = "|".join(sorted(ORDER_WORDS, key=len, reverse=True))
RELATION = re.compile(
    rf"(?P<left>{OPERAND.replace('?P<', '?P<a_')}) "
    rf"(?:(?:was |occurred |is |has the )?(?P<negative>not )?)"
    rf"(?:(?:within (?P<seconds>[1-9][0-9]{{0,4}}) seconds )?)"
    rf"(?P<relation>{ORDER_FORM}) (?P<right>{OPERAND.replace('?P<', '?P<b_')})",
    re.I,
)
OPERAND_FORM = re.compile(
    rf"(?:the (?P<noun>{NOUN}) (?:of|for) (?P<noun_value>{NAME})|(?:the )?(?:event|record) (?P<code>[0-9]{{1,10}})"
    rf"|(?P<active_value>{NAME}) (?P<action>{ACTION}))(?: {LOCATOR})?", re.I,
)
SHARED_PREFIX = re.compile(rf"{LOCATOR}, (?P<body>.+)", re.I)
SHARED_SUFFIX = re.compile(rf"(?P<body>.+?)(?:,)? with both observations {LOCATOR}", re.I)


@dataclass(frozen=True)
class Operand:
    provider: str | None
    code: int
    field: str | None
    entity: str | None
    host: str | None
    stamp: str | None


@dataclass(frozen=True)
class Relation:
    left: Operand
    right: Operand
    operator: str
    negated: bool
    seconds: int | None


@dataclass(frozen=True)
class TemporalProof:
    reason: str
    label: str = I
    witnesses: tuple[str, ...] = ()
    resolved: int = 0


def operand(text, shared):
    parsed = OPERAND_FORM.fullmatch(text)
    if parsed["code"]:
        provider, code, field = None, int(parsed["code"]), None
    else:
        provider, code, field = (FAMILIES[parsed["noun"].casefold()] if parsed["noun"]
                                 else ACTIONS[parsed["action"].casefold()])
    local = parsed["host"]
    host = (local or shared.get("host") or "").strip('"').casefold()
    conflict = local and shared.get("host") and host != shared["host"].strip('"').casefold()
    stamp = parsed["stamp"] or shared.get("stamp")
    if conflict or (parsed["stamp"] and shared.get("stamp") and clock(parsed["stamp"]) != clock(shared["stamp"])):
        raise ValueError("conflicting_locator")
    entity = parsed["noun_value"] or parsed["active_value"]
    return Operand(provider, code, field, entity.strip('"') if entity else None, host or None, stamp)


def representation(text):
    scoped = SHARED_PREFIX.fullmatch(text) or SHARED_SUFFIX.fullmatch(text)
    match = RELATION.fullmatch(scoped["body"] if scoped else text)
    if not match:
        return None
    shared = scoped.groupdict() if scoped else {}
    # A trailing time stays attached to its operand unless scope is explicit.
    if not scoped and not match["a_host"] and match["b_host"] and not match["b_stamp"]:
        shared["host"] = match["b_host"]
    left, right = (operand(match[part], shared) for part in ("left", "right"))
    return Relation(left, right, ORDER_WORDS[match["relation"].casefold()],
                    bool(match["negative"]), int(match["seconds"]) if match["seconds"] else None)


def window(stamp):
    instant = clock(stamp)
    if instant is None or TIME.fullmatch(stamp) is None:
        raise ValueError("invalid_event_clock")
    fraction = re.search(r"\.(\d+)", stamp)
    quantum = 10 ** (9 - len(fraction[1])) if fraction else 10**9
    return instant, quantum


def bind(events, item):
    if not item.host or (item.field is None and not item.stamp):
        return ()
    expected_time = window(item.stamp) if item.stamp else None
    matches = []
    for event in events:
        provider = event["provider"].casefold()
        if (event["event_id"] != item.code or event["host"].casefold() != item.host
                or (item.provider and provider != item.provider.casefold())
                or event["channel"].casefold() not in CHANNELS.get(provider, ())
                or event.get("timestamp_kind", "event") != "event"):
            continue
        if item.field and compare_observed(item.field, observed_value(event, item.field), item.entity) is not True:
            continue
        if expected_time:
            start, width = expected_time
            actual, resolution = window(event["timestamp_utc"])
            if not (start <= actual and actual + resolution <= start + width):
                continue
        matches.append(event)
    return tuple(matches)


def clock_proof(relation, events):
    if relation is None:
        return None
    left, right = (bind(events, item) for item in (relation.left, relation.right))
    resolved = sum(len(matches) == 1 for matches in (left, right))
    if resolved != 2:
        return TemporalProof("AMBIGUOUS_OPERAND" if max(len(left), len(right)) > 1 else "MISSING_OPERAND",
                             resolved=resolved)
    a, b = left[0], right[0]
    ids = a["evidence_id"], b["evidence_id"]
    domains = a.get("clock_domain"), b.get("clock_domain")
    if (ids[0] == ids[1] or a["source_ref"] == b["source_ref"]
            or any(sum(e["source_ref"] == witness["source_ref"] for e in events) != 1 for witness in (a, b))
            or not same_clock((a, b)) or domains[0] != domains[1]):
        return TemporalProof("NONCOMPARABLE_CLOCK_OR_IDENTITY", resolved=resolved)
    start_a, width_a = window(a["timestamp_utc"])
    start_b, width_b = window(b["timestamp_utc"])
    if relation.operator == "same":
        if relation.seconds is not None or width_a != width_b:
            return TemporalProof("INCOMPATIBLE_TIMESTAMP_PRECISION", resolved=resolved)
        truth = start_a == start_b
    else:
        if relation.operator == "after":
            start_a, start_b, width_a, width_b = start_b, start_a, width_b, width_a
        low = start_b - (start_a + width_a - 1)
        high = start_b + width_b - 1 - start_a
        bound = relation.seconds * 10**9 if relation.seconds is not None else None
        if high < 0 or (bound is not None and low > bound):
            truth = False
        elif low > 0 and (bound is None or high <= bound):
            truth = True
        else:
            return TemporalProof("INDETERMINATE_CLOCK_PRECISION", resolved=resolved)
    return TemporalProof("COMPLETE_TEMPORAL_PROOF", S if truth != relation.negated else C, ids, resolved)


def prove(request, baseline):
    text = request.pair.claim.strip().removesuffix(".")
    if MARKER.search(text) or UNOBSERVED_QUALIFIER.search(text) or any(ch in text for ch in "\r\n\0"):
        return None
    clauses = split_claim(text)
    try:
        relations = tuple(representation(clause) for clause in clauses)
        if not any(relations):
            return None
        if len(clauses) > 2 or sum(r is not None for r in relations) != 1:
            return TemporalProof("UNLICENSED_TEMPORAL_COMPOSITION")
        index = next(i for i, relation in enumerate(relations) if relation)
        relation = relations[index]
        # Unlocated atomic legacy syntax retains the existing, separately
        # proved route. Do not infer a host for the new proof or intercept it.
        if len(clauses) == 1 and not (relation.left.host or relation.right.host):
            return None
        events = checked_events(request)
        if len(events) > MAX_CITATIONS:
            return TemporalProof("UNLICENSED_TEMPORAL_COMPOSITION")
        temporal = clock_proof(relation, events)
    except (TypeError, ValueError, OverflowError):
        return TemporalProof("INVALID_TEMPORAL_LOCATOR")
    if len(clauses) == 1 or temporal.label == I:
        return temporal
    other = make_request(request.data, request.pair.pair_id, clauses[1 - index], request.citation_ids)
    atomic_baseline = replace(baseline, rules_verdict=I, state=PARSER_UNRESOLVED, local_input=None)
    functional = make_proof(other, atomic_baseline)
    if (not functional.atoms or functional.alignment_pairs
            or any(atom.evidence_id not in temporal.witnesses for atom in functional.atoms)):
        return TemporalProof("UNBOUND_COMPOUND_WITNESS", resolved=temporal.resolved)
    label = C if temporal.label == C or any(atom.direction == C for atom in functional.atoms) else S
    return replace(temporal, reason="COMPLETE_COMPOUND_PROOF", label=label)
