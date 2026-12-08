"""Proof-first directional classification over checked, triaged observations."""
from dataclasses import asdict, dataclass
import math
import re

from egis_soc.course_semantic_verifier_v1 import (
    LABELS, TIME, frame_gate, observed_value, proof_for, same_clock, typed_premise, words,
)
from egis_soc.dataset_d import nanoseconds
from egis_soc.pds01.course_natural_v1 import Proof, canonical_key, compare_field
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SYSMON

VERSION = "course-proof-first-v1"
INSUFFICIENT = "insufficient"
VALUE = r'(?:"[^"\r\n]{1,128}"|[A-Za-z0-9_./:\\{}-]{1,128})'
REF = r"(?:the )?(?P<{name}>first|second|third|fourth) (?:cited )?(?:event|record|observation)"
ORDINAL = {"first": 0, "second": 1, "third": 2, "fourth": 3}
LOCATOR = r"(?: on (?:host )?@host)?"
ORDER = re.compile(
    REF.format(name="left") + LOCATOR
    + r" (?:was (?:logged|recorded|observed)|occurred|was) "
    + r"(?P<op>before|after|earlier than|later than|at the same timestamp as|between) "
    + REF.format(name="right") + LOCATOR
    + r"(?: and " + REF.format(name="end") + LOCATOR + r")?"
)
ORDER_ROLE = re.compile(
    r"(?:on (?:host )?@host,? )?(?:the )?(?P<op>earlier|later) "
    r"(?:cited )?(?:event|record|observation)" + LOCATOR + r" (?:is|was) "
    + REF.format(name="left") + LOCATOR
)
SEQUENCE = re.compile(
    r"(?:on (?:host )?@host,? )?(?:the )?(?:cited )?(?:events|records|observations) "
    r"(?:were (?:logged|recorded)|occurred) in (?:the )?order "
    r"(?P<order>(?:first|second|third|fourth)(?:(?:, ?(?:then )?| then )(?:first|second|third|fourth)){1,3})"
    + LOCATOR
)
BINDING = r"(?:(?:on (?:host )?@host (?:at @time)?|at @time (?:on (?:host )?@host)?),? )?"
MID = r"(?:(?: on (?:host )?@host(?: at @time)?| at @time(?: on (?:host )?@host)?))?"
TAIL = MID
PREFIX = BINDING + r"(?:the |a |an )?"
FRAME_PATTERNS = (
    (3, "Protocol", "network", PREFIX + r"(?:(?:telemetry|sysmon|the (?:cited )?record) (?:logged|recorded|observed) )?"
     r"(?:a |the )?(?P<value>tcp|udp|icmpv6?) (?:network )?connection" + TAIL),
    (1, "ParentImage", "parent", PREFIX + r"(?:parent (?:process|program|image|executable))"
     + MID + r" (?:was|is|was named) (?P<value>" + VALUE + ")" + TAIL),
    (1, "Image", "process", PREFIX + r"(?:(?:launched|created|started) (?:program|process|executable)|"
     r"process (?:image|executable))" + MID + r" (?:was|is|was named) (?P<value>" + VALUE + ")" + TAIL),
    (13, "Image", "process", PREFIX + r"(?:cited )?record" + MID
     + r" (?:names|listed|recorded) (?P<value>" + VALUE + r") as the process associated with a registry event" + TAIL),
    (7, "ImageLoaded", "module", PREFIX + r"(?:loaded (?:module|library)|module (?:path|image))"
     + MID + r" (?:was|is|was named) (?P<value>" + VALUE + ")" + TAIL),
    (None, "Priority", "sensor", PREFIX + r"(?:suricata )?alert" + MID
     + r" (?:listed|recorded|reported|had) (?:an? )?(?:alert )?priority (?:of )?(?P<value>\d+)" + TAIL),
    (None, "SignatureRevision", "sensor", PREFIX + r"(?:suricata )?alert" + MID
     + r" (?:listed|recorded|reported|had) (?:a )?signature revision (?:of )?(?P<value>\d+)" + TAIL),
    (3, "SourcePort", "source", PREFIX + r"(?:cited )?(?:network )?connection" + MID
     + r" (?:had|listed|recorded) (?:a )?source port (?:of )?(?P<value>\d+)" + TAIL),
    (3, "DestinationPort", "destination", PREFIX + r"(?:cited )?(?:network )?connection" + MID
     + r" (?:had|listed|recorded) (?:a )?destination port (?:of )?(?P<value>\d+)" + TAIL),
)
FRAMES = tuple((code, field, role, re.compile(expression)) for code, field, role, expression in FRAME_PATTERNS)
GUID = re.compile(r"\{?[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\}?")
JOIN = re.compile(r"(?:the )?process (?:recorded|referenced) (?:by|in) (?:both|all) cited (?:records|events)"
                  + LOCATOR + r" (?:has|had) (?:the )?(?P<role>image|guid) (?P<value>" + VALUE + ")")
REVIEW_ONLY_WORDS = re.compile(r"\b(?:not|no|without|never|malicious|attack|successfully|caused|therefore|"
                               r"then|instead|after|before|only|except|and|or|spoofed|different)\b", re.I)


@dataclass(frozen=True)
class ProofOptions:
    temporal: bool = True
    ownership: bool = True
    multi_evidence: bool = True


@dataclass(frozen=True)
class Analysis:
    proof: Proof
    state: str
    cited_evidence_ids: tuple[str, ...]
    support_permission: bool = False
    operational_fact_eligible: bool = False
    relations: tuple[str, ...] = ()
    matched_roles: tuple[str, ...] = ()


def clock(value):
    """Compare UTC instants at source precision; do not substitute another clock."""
    return nanoseconds(value or "")


def relation_premise(request):
    events = checked_events(request)
    lines = [typed_premise(events)]
    for index, event in enumerate(events, 1):
        ownership = {
            "SourcePort": "connection source port", "DestinationPort": "connection destination port",
            "TargetFilename": "file target", "TargetObject": "registry target",
        }
        for field, role in ownership.items():
            value = observed_value(event, field)
            if value is not None:
                lines.append(f"Record {index} has observed {role} {value}.")
    if len(events) >= 2 and same_clock(events):
        try:
            times = [clock(event.get("timestamp_utc")) for event in events]
        except (ValueError, OverflowError):
            times = []
        for left, right in zip(range(len(times)), range(1, len(times))):
            relation = ("before" if times[left] < times[right] else
                        "after" if times[left] > times[right] else "at the same instant as")
            lines.append(f"The event timestamp of record {left + 1} is {relation} record {right + 1}.")
    return "\n".join(lines)


def normalize(text, host):
    pattern = rf'(?<![\w.@-])(?:"{re.escape(host)}"|{re.escape(host)})(?![\w.@-])'
    # Match a single bound host and an explicit normalized clock, not raw aliases.
    text = TIME.sub("@time", text)
    text = re.sub(pattern, "@host", text, flags=re.I)
    return text.strip().removesuffix(".").casefold()


def temporal(syntax, events):
    if len(events) < 2:
        return None
    pair, relative, series = ORDER.fullmatch(syntax), ORDER_ROLE.fullmatch(syntax), SEQUENCE.fullmatch(syntax)
    if not (pair or relative or series):
        return None
    if not same_clock(events):
        return Proof(INSUFFICIENT, "TEMPORAL_CLOCK_SCOPE_UNBOUND"), ()
    try:
        times = tuple(clock(e.get("timestamp_utc")) for e in events)
    except (ValueError, OverflowError):
        return Proof(INSUFFICIENT, "TEMPORAL_CLOCK_MISSING_OR_INVALID"), ()
    if pair:
        indices = tuple(ORDINAL[pair[k]] for k in ("left", "right", "end") if pair[k] is not None)
        op = pair["op"]
        if len(indices) != (3 if op == "between" else 2):
            return Proof(INSUFFICIENT, "TEMPORAL_OPERANDS_UNBOUND"), ()
    elif relative:
        if len(times) != 2:
            return Proof(INSUFFICIENT, "TEMPORAL_RELATIVE_REQUIRES_TWO_RECORDS"), ()
        left = ORDINAL[relative["left"]]
        if left > 1:
            return Proof(INSUFFICIENT, "TEMPORAL_OPERANDS_UNBOUND"), ()
        indices, op = (left, 1 - left), relative["op"]
    else:
        indices = tuple(ORDINAL[value] for value in re.findall(r"[a-z]+", series["order"]) if value != "then")
        op = "sequence"
        if len(indices) != len(times):
            return Proof(INSUFFICIENT, "TEMPORAL_SEQUENCE_INCOMPLETE"), ()
    if len(set(indices)) != len(indices) or any(i >= len(times) for i in indices):
        return Proof(INSUFFICIENT, "TEMPORAL_OPERANDS_UNBOUND"), ()
    selected = [times[i] for i in indices]
    ids = tuple(events[i]["evidence_id"] for i in indices)
    relation = ("event_clock", op, *ids)
    left, right = selected[:2]
    if op in {"before", "earlier than", "earlier"}:
        holds = left < right
    elif op in {"after", "later than", "later"}:
        holds = left > right
    elif op == "between":
        holds = min(right, selected[2]) < left < max(right, selected[2])
    elif op == "sequence":
        holds = all(a < b for a, b in zip(selected, selected[1:]))
    else:
        holds = left == right
    return Proof("supported" if holds else "contradicted",
                 "SCOPED_EVENT_CLOCK_PROOF" if holds else "SCOPED_EVENT_CLOCK_REFUTATION", ids), relation


def joined_process(syntax, events):
    match = JOIN.fullmatch(syntax)
    if not match:
        return None
    if not 2 <= len(events) <= 4 or not same_clock(events):
        return Proof(INSUFFICIENT, "PROCESS_JOIN_SCOPE_UNBOUND")
    guids = [str(e["event_data"].get("ProcessGuid", "")).casefold() for e in events]
    if (any(e["provider"] != SYSMON or e["event_id"] not in {1, 3, 5, 7, 11, 12, 13, 14, 22, 23, 26}
            for e in events) or not all(GUID.fullmatch(g) for g in guids)
            or len({g.strip("{}") for g in guids}) != 1):
        return Proof(INSUFFICIENT, "PROCESS_JOIN_REQUIRES_SHARED_SOURCE_GUID")
    field = {"image": "Image", "guid": "ProcessGuid"}[match["role"]]
    witnesses = [(event, observed_value(event, field)) for event in events]
    if field == "ProcessGuid":
        witnesses = list(zip(events, guids, strict=True))
    observed = [(event, value) for event, value in witnesses if value is not None]
    if not observed:
        return Proof(INSUFFICIENT, "JOINED_PROCESS_ATTRIBUTE_MISSING")
    asserted = match["value"].strip('"')
    comparator = compare_field if field == "Image" else lambda _, a, b: a.strip("{}") == b.casefold().strip("{}")
    first = observed[0][1]
    if any(comparator(field, value, first) is not True for _, value in observed):
        return Proof(INSUFFICIENT, "JOINED_PROCESS_ATTRIBUTE_CONFLICT")
    outcome = comparator(field, first, asserted)
    if outcome is None or (field == "ProcessGuid" and not GUID.fullmatch(asserted.casefold())):
        return Proof(INSUFFICIENT, "JOINED_PROCESS_ATTRIBUTE_INVALID")
    keys = tuple(canonical_key(event, field) for event, _ in observed) if outcome else ()
    return Proof("supported" if outcome else "contradicted", "SOURCE_PROCESS_GUID_JOIN",
                 tuple(e["evidence_id"] for e in events), keys)


def frame_proof(syntax, claim, events, *, ownership):
    if len(events) != 1 or syntax.count("@host") != 1 or syntax.count("@time") != 1:
        return None, ()
    event, = events
    try:
        if clock(TIME.search(claim)[0]) != clock(event.get("timestamp_utc")):
            return Proof(INSUFFICIENT, "RECORD_CLOCK_LOCATOR_UNBOUND"), ()
    except (ValueError, OverflowError):
        return Proof(INSUFFICIENT, "RECORD_CLOCK_LOCATOR_UNBOUND"), ()
    for code, field, role, pattern in FRAMES:
        match = pattern.fullmatch(syntax)
        if not match or (not ownership and role in {"parent", "process", "module", "source", "destination"}):
            continue
        if code is None:
            bound = event["provider"].casefold() == "suricata"
        else:
            bound = event["provider"] == SYSMON and event["event_id"] == code
        if not bound:
            return Proof(INSUFFICIENT, "EVENT_TYPE_OR_OWNER_UNBOUND"), (role, field)
        value = observed_value(event, field)
        asserted = match["value"].strip('"')
        equal = None if value is None else compare_field(field, value, asserted)
        if field in {"SourcePort", "DestinationPort"} and value is not None:
            equal = int(value) == int(asserted) if value.isdecimal() and 0 <= int(value) <= 65535 else None
        if equal is None:
            return Proof(INSUFFICIENT, "MISSING_OR_INVALID_DECISIVE_FIELD"), (role, field)
        keys = (canonical_key(event, field),) if equal else ()
        return Proof("supported" if equal else "contradicted", "ROLE_BOUND_SINGLE_RECORD",
                     (event["evidence_id"],), keys), (role, field)
    return None, ()


def analyze(request, *, options=ProofOptions()):
    events = checked_events(request)
    ids = tuple(e["evidence_id"] for e in events)
    if len(ids) != len(set(ids)):
        raise PermissionError("DUPLICATE_EVIDENCE_ID")
    claim = request.pair.claim
    host = events[0]["host"]
    # A literal marker must not masquerade as a host or time bound by the parser.
    if re.search(r"(?i)@(?:host|time)\b", claim):
        return Analysis(Proof(INSUFFICIENT, "UNBOUND_INPUT_MARKER"), "unsupported_inference", ids)
    syntax = normalize(claim, host)
    if options.temporal and (timed := temporal(syntax, events)):
        proof, relations = timed
        return Analysis(proof, "temporal", ids, relations=relations)
    if options.multi_evidence and (joined := joined_process(syntax, events)):
        return Analysis(joined, "process_identity_join", ids, matched_roles=("process",))
    proof, roles = frame_proof(syntax, claim, events, ownership=options.ownership)
    if proof is not None:
        # New classification proofs enter the report only through the old operational allowlist.
        previous = proof_for(request) if proof.label == "supported" else None
        if previous and previous.label == "supported":
            return Analysis(previous, "operational_proof", ids, operational_fact_eligible=True,
                            matched_roles=roles)
        return Analysis(proof, "record_proof" if proof.label != INSUFFICIENT else "unresolved_binding",
                        ids, matched_roles=roles)
    previous = proof_for(request)
    if previous.label != INSUFFICIENT:
        if ((not options.temporal and re.search(r"\b(before|after|earlier|later|timestamp)\b", syntax)
             and len(events) > 1)
                or (not options.multi_evidence and len(events) > 1)
                or (not options.ownership and re.search(r"\b(parent|child|module|imageloaded|parentimage"
                                                       r"|source|destination)\b", syntax))):
            return Analysis(Proof(INSUFFICIENT, "REASONING_ABLATION"), "unresolved", ids)
        if len(events) > 1 and re.search(r"\b(before|after|earlier|later|timestamp)\b", syntax):
            if not same_clock(events):
                return Analysis(Proof(INSUFFICIENT, "TEMPORAL_CLOCK_SCOPE_UNBOUND"), "unresolved", ids)
            try:
                for e in events:
                    clock(e.get("timestamp_utc"))
            except (ValueError, OverflowError):
                return Analysis(Proof(INSUFFICIENT, "TEMPORAL_CLOCK_MISSING_OR_INVALID"), "unresolved", ids)
        return Analysis(previous, "operational_proof", ids, operational_fact_eligible=previous.label == "supported")
    # Old frame is only an anchor/permission, not a whole-statement proof. No
    # fallback can claim direct refutation or become an operational fact.
    permitted = (len(events) == 1 and options.ownership
                 and bool(re.fullmatch(r'[A-Za-z0-9 @.:"_,/\\-]+', syntax))
                 and bool(words(syntax) & {"record", "recorded", "observed", "logged", "listed", "names"})
                 and not REVIEW_ONLY_WORDS.search(syntax) and frame_gate(claim, events) == "supported")
    state = "semantic_unresolved" if permitted else "unresolved"
    return Analysis(previous, state, ids, support_permission=permitted)


@dataclass(frozen=True)
class DecisionPolicy:
    minimum: float
    margin: float
    revision: str

    def __post_init__(self):
        if not 0 <= self.minimum <= 1 or not 0 <= self.margin <= 1 or not self.revision:
            raise ValueError("invalid_proof_first_policy")


def decide(analysis, semantic, policy):
    scores = semantic["scores"]
    if scores is not None and (set(scores) != set(LABELS)
                               or any(not math.isfinite(v) or not 0 <= v <= 1 for v in scores.values())
                               or not math.isclose(sum(scores.values()), 1.0, abs_tol=1e-5)
                               or semantic.get("model_called") is not True):
        raise ValueError("invalid_proof_first_semantic_scores")
    ranked = sorted(scores, key=scores.get, reverse=True) if scores else []
    confidence = scores[ranked[0]] if ranked else None
    margin = confidence - scores[ranked[1]] if ranked else None
    ml = ranked[0] if ranked and confidence >= policy.minimum and margin >= policy.margin else INSUFFICIENT
    proof = analysis.proof
    if proof.label != INSUFFICIENT:
        verdict, origin, reason = proof.label, "deterministic", proof.reason
    elif analysis.support_permission and ml == "supported":
        verdict, origin, reason = ml, "semantic_hypothesis", "SOURCE_ANCHORED_ANALYST_REVIEW_ONLY"
    else:
        verdict, origin = INSUFFICIENT, "unresolved"
        reason = "SEMANTIC_CONFIDENCE_OR_DIRECTION_REJECTED" if analysis.support_permission else proof.reason
    return {
        "arms": {"V2": ml, "V3": verdict, "proof-first-rules": proof.label},
        "origin": origin, "reason": reason, "proof": asdict(proof), "semantic": semantic,
        "semantic_state": analysis.state, "semantic_eligible": analysis.support_permission,
        "evidence_ids": analysis.cited_evidence_ids, "matched_roles": analysis.matched_roles,
        "temporal_relationships": analysis.relations, "confidence": confidence, "margin": margin,
        "disagreement": ("MODEL_ARGMAX_DIFFERS_FROM_COMPLETE_PROOF"
                         if ranked and origin == "deterministic" and ranked[0] != proof.label else None),
        "operational_fact_eligible": analysis.operational_fact_eligible and verdict == "supported",
        "analyst_review_required": True, "automatically_confirmed": False,
        "technical_failure": None, "scope_failure": None, "policy_revision": policy.revision,
        "verifier_version": VERSION,
    }
