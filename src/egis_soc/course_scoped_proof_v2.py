"""Opt-in source-bound proof challenger; not a deployment or reference policy."""
from dataclasses import asdict, dataclass, replace
from ipaddress import ip_address
import ntpath
import re
from uuid import UUID

from egis_soc.course_final_rq1_verifier_v1 import (
    Analysis, JOIN, analyze as previous_analysis, clock, decide as previous_decide,
    normalize, temporal,
)
from egis_soc.course_semantic_verifier_v1 import TIME, frame_gate, observed_value, proof_for, same_clock
from egis_soc.pds01.course_natural_v1 import Proof, canonical_key, compare_field
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON

VERSION = "course-scoped-proof-v2"
I = "insufficient"
HOST = r'(?:on (?:host )?@host)'
HOST_LITERAL = r'(?:"[a-z0-9_.-]+"|[a-z0-9_.-]+)'
LOCATOR = (rf'(?:on (?:host )?(?P<host>{HOST_LITERAL}) at (?P<time>{TIME.pattern})'
           rf'|at (?P<time_first>{TIME.pattern}) on (?:host )?(?P<host_last>{HOST_LITERAL}))')
VALUE = r'(?:"[^"\r\n]{1,128}"|[a-z0-9_./:\\{}-]{1,128})'
ROLES = {
    "child process image": ("Image", SYSMON, (1,)),
    "process image": ("Image", SYSMON, (1, 3, 7, 11, 13, 23, 26)),
    "parent program": ("ParentImage", SYSMON, (1,)),
    "parent process image": ("ParentImage", SYSMON, (1,)),
    "loaded module": ("ImageLoaded", SYSMON, (7,)),
    "loaded module path": ("ImageLoaded", SYSMON, (7,)),
    "connection protocol": ("Protocol", SYSMON, (3,)),
    "source address": ("SourceIp", SYSMON, (3,)),
    "destination address": ("DestinationIp", SYSMON, (3,)),
    "source port": ("SourcePort", SYSMON, (3,)),
    "destination port": ("DestinationPort", SYSMON, (3,)),
    "file target": ("TargetFilename", SYSMON, (11, 23, 26)),
    "registry object": ("TargetObject", SYSMON, (12, 13, 14)),
    "target account": ("TargetUserName", SECURITY, (4624, 4625)),
    "logon type": ("LogonType", SECURITY, (4624, 4625)),
    "alert priority": ("Priority", "suricata", ()),
    "signature revision": ("SignatureRevision", "suricata", ()),
}
ROLE = "(?P<role>" + "|".join(ROLES) + ")"
SLOT_PATTERNS = tuple(re.compile(expression, re.I) for expression in (
    rf"(?:the )?{ROLE}(?: recorded)? {LOCATOR} (?:was|is|was listed as) (?P<negated>not )?(?P<value>{VALUE})",
    rf"{LOCATOR},? (?:the )?{ROLE} (?:was|is|was listed as) (?P<negated>not )?(?P<value>{VALUE})",
    rf"(?:the )?(?:sensor|record|telemetry) (?:listed|recorded|reported) (?:the )?{ROLE} as (?P<value>{VALUE}) {LOCATOR}",
    rf"(?:the )?{ROLE} (?:was listed|was recorded|was reported) as (?P<value>{VALUE}) {LOCATOR}",
))
SEMANTIC_SLOT = re.compile(
    rf"(?:the )?(?:sensor|record|telemetry) (?:describes|indicates|identifies) "
    rf"(?:the )?{ROLE} as (?P<value>{VALUE}) {LOCATOR}", re.I,
)
ORDINAL = r'(?:first|second|third|fourth)'
RECORD = r'(?:cited )?(?:event|record|observation)'
ORDINAL_ORDER = re.compile(
    rf'(?:{HOST},? )?(?:the )?(?P<left>{ORDINAL}) {RECORD}(?: {HOST})? '
    rf'(?P<predicate>preceded|followed|predated|coincided with|was simultaneous with|'
    rf'happened before|happened after|came before|came after|was recorded before|was recorded after|'
    rf'was observed before|was observed after|occurred before|occurred after) '
    rf'(?:the )?(?P<right>{ORDINAL}) {RECORD}(?: {HOST})?'
)
TIME_WORDS = re.compile(r'\b(?:first|second|third|fourth|before|after|earlier|later|preceded|followed|simultaneous|coincided|between)\b')
CLOCK_PREDICATES = {
    "preceded": "before", "predated": "before", "happened before": "before", "came before": "before",
    "followed": "after", "happened after": "after", "came after": "after",
    "coincided with": "at the same timestamp as", "was simultaneous with": "at the same timestamp as",
    "was recorded before": "before", "was recorded after": "after",
    "was observed before": "before", "was observed after": "after",
    "occurred before": "before", "occurred after": "after",
}
SAFE_PATHS = {"Image", "ParentImage", "ImageLoaded", "TargetFilename", "TargetObject"}
PORTS = {"SourcePort", "DestinationPort"}
PROTOCOLS = {"tcp", "udp", "icmp", "icmpv6"}
MARKER = re.compile(r'@(?:host|time)\b', re.I)


@dataclass(frozen=True)
class SourceNode:
    evidence_id: str
    source_ref: str
    raw_sha256: str | None
    host: str
    provider: str
    channel: str
    event_code: int
    event_timestamp: str | None
    process_identity: UUID | None
    roles: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class EvidenceGraph:
    incident_id: str
    tenant_id: str
    nodes: tuple[SourceNode, ...]

    @property
    def evidence_ids(self):
        return tuple(node.evidence_id for node in self.nodes)


@dataclass(frozen=True)
class Proposition:
    predicate: str
    owner: str
    attribute: str
    asserted: str
    host: str
    event_timestamp: str
    negated: bool = False


@dataclass(frozen=True)
class Finding:
    analysis: Analysis
    parsing_path: str
    graph: EvidenceGraph
    legacy_direction: str | None
    proposition: Proposition | None = None
    review_direction: str | None = None
    review_witness: Proof | None = None


def process_identity(value):
    if not isinstance(value, str) or not re.fullmatch(
            r'(?:[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}|\{[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\})',
            value, flags=re.I):
        return None
    identity = UUID(value)
    return identity if identity.int else None


def graph_for(request, events):
    ids = tuple(event["evidence_id"] for event in events)
    if len(ids) != len(set(ids)):
        raise PermissionError("DUPLICATE_EVIDENCE_ID")
    fields = sorted({role[0] for role in ROLES.values()})
    nodes = tuple(SourceNode(
        event["evidence_id"], event["source_ref"], event.get("raw_sha256"), event["host"],
        event["provider"], event["channel"], event["event_id"], event.get("timestamp_utc"),
        process_identity(event["event_data"].get("ProcessGuid")),
        tuple((key, value) for key in fields if (value := observed_value(event, key)) is not None),
    ) for event in events)
    return EvidenceGraph(request.pair.incident_id, request.pair.tenant_id, nodes)


def typed_slot(syntax, patterns=SLOT_PATTERNS):
    for pattern in patterns:
        if match := pattern.fullmatch(syntax):
            role = match["role"].casefold()
            field, _, _ = ROLES[role]
            return Proposition("recorded_attribute", role, field, match["value"].strip('"'),
                               (match["host"] or match["host_last"]).strip('"'),
                               match["time"] or match["time_first"], bool(match.groupdict().get("negated")))
    return None


def compare_observed(field, observed, asserted):
    if observed is None:
        return None
    if field in PORTS:
        if not all(re.fullmatch(r'[0-9]{1,5}', value) and int(value) <= 65535
                   for value in (observed, asserted)):
            return None
        return int(observed) == int(asserted)
    if field in SAFE_PATHS:
        actual, wanted = (ntpath.normcase(ntpath.normpath(value)) for value in (observed, asserted))
        if ntpath.basename(wanted) != wanted and ntpath.basename(actual) == actual:
            return None
        return (ntpath.basename(actual) if ntpath.basename(wanted) == wanted else actual) == wanted
    if field == "Protocol" and not {observed.casefold(), asserted.casefold()} <= PROTOCOLS:
        return None
    if field in {"SourceIp", "DestinationIp"}:
        try:
            return ip_address(observed) == ip_address(asserted)
        except ValueError:
            return None
    return compare_field(field, observed, asserted)


def slot_proof(proposition, graph, events):
    # Locator and ownership must uniquely identify an actual observation, not
    # merely a role/value somewhere in the cited evidence.
    _, provider, codes = ROLES[proposition.owner]
    try:
        target = clock(proposition.event_timestamp.upper())
    except (ValueError, OverflowError):
        return Proof(I, "RECORD_CLOCK_LOCATOR_UNBOUND")
    matches = []
    for node, event in zip(graph.nodes, events, strict=True):
        if (node.host.casefold() != proposition.host.casefold()
                or node.provider.casefold() != provider.casefold()
                or (codes and node.event_code not in codes)):
            continue
        try:
            if clock(node.event_timestamp) == target:
                matches.append((node, event))
        except (TypeError, ValueError, OverflowError):
            return Proof(I, "RECORD_CLOCK_MISSING_OR_INVALID")
    if len(matches) != 1:
        return Proof(I, "RECORD_OR_OWNER_NOT_UNIQUE" if matches else "RECORD_OR_OWNER_UNBOUND")
    node, event = matches[0]
    field = proposition.attribute
    equality = compare_observed(field, dict(node.roles).get(field), proposition.asserted)
    if equality is None:
        return Proof(I, "MISSING_OR_INVALID_DECISIVE_FIELD", (node.evidence_id,))
    outcome = equality != proposition.negated
    return Proof("supported" if outcome else "contradicted",
                 "SCOPED_ROLE_ATTRIBUTE_PROOF" if outcome else "SCOPED_ROLE_ATTRIBUTE_REFUTATION",
                 (node.evidence_id,), (canonical_key(event, field),) if equality and outcome else ())


def process_join(match, graph, events):
    if (not 2 <= len(events) <= 4 or not same_clock(events)
            or len({node.source_ref for node in graph.nodes}) != len(events)
            or any(node.provider != SYSMON or node.event_code not in {1, 3, 5, 7, 11, 12, 13, 14, 22, 23, 26}
                   for node in graph.nodes)):
        return Proof(I, "PROCESS_JOIN_SCOPE_UNBOUND")
    identities = {node.process_identity for node in graph.nodes}
    if None in identities or len(identities) != 1:
        return Proof(I, "PROCESS_JOIN_REQUIRES_NONZERO_SHARED_IDENTITY")
    asserted = match["value"].strip('"')
    if match["role"] == "guid":
        expected = process_identity(asserted)
        if expected is None:
            return Proof(I, "JOINED_PROCESS_ATTRIBUTE_INVALID")
        field, witnesses = "ProcessGuid", events
        equal = expected in identities
    else:
        field = "Image"
        observations = [(event, value) for event in events if (value := observed_value(event, field)) is not None]
        if not observations:
            return Proof(I, "JOINED_PROCESS_ATTRIBUTE_MISSING")
        paths = {ntpath.normcase(ntpath.normpath(value)) for _, value in observations}
        # A basename observation cannot reconcile two conflicting full paths.
        if len({ntpath.basename(path) for path in paths}) > 1 or sum(ntpath.basename(p) != p for p in paths) > 1:
            return Proof(I, "JOINED_PROCESS_ATTRIBUTE_CONFLICT")
        strongest = max(paths, key=lambda path: ntpath.basename(path) != path)
        equal = compare_observed(field, strongest, asserted)
        witnesses = tuple(event for event, _ in observations)
        if equal is None:
            return Proof(I, "JOINED_PROCESS_ATTRIBUTE_INVALID")
    keys = tuple(canonical_key(event, field) for event in witnesses) if equal else ()
    return Proof("supported" if equal else "contradicted", "SOURCE_PROCESS_GUID_JOIN", graph.evidence_ids, keys)


def analyze(request):
    events = checked_events(request)
    graph = graph_for(request, events)
    ids = graph.evidence_ids
    claim = request.pair.claim
    if MARKER.search(claim) or any(excluded in claim for excluded in ("\r", "\n", "\x00")):
        return Finding(Analysis(Proof(I, "UNBOUND_INPUT_MARKER_OR_CONTROL"), "unsupported_inference", ids),
                       "rejected_syntax", graph, None)

    # Legacy direction is a diagnostic against an executable historical control,
    # never itself a production proof or a semantic permission.
    try:
        historical = proof_for(request).label
        legacy = frame_gate(claim, events) if historical == I else historical
    except (ValueError, TypeError, OverflowError):
        legacy = None
    clean = re.sub(r'"[^"]*"|[ \t]+', lambda match: match[0] if match[0].startswith('"') else ' ', claim)
    syntax = normalize(clean, graph.nodes[0].host)
    if order := ORDINAL_ORDER.fullmatch(syntax):
        relation = CLOCK_PREDICATES[order["predicate"]]
        syntax = f"the {order['left']} record occurred {relation} the {order['right']} record"
    if result := temporal(syntax, events):
        proof, relations = result
        used = [node for node in graph.nodes if node.evidence_id in proof.evidence_ids]
        if len(used) != len({node.source_ref for node in used}):
            proof, relations = Proof(I, "TEMPORAL_EVENT_IDENTITY_NOT_UNIQUE"), ()
        return Finding(Analysis(proof, "temporal", ids, relations=relations), "event_clock", graph, legacy)
    if match := JOIN.fullmatch(syntax):
        proof = process_join(match, graph, events)
        return Finding(Analysis(proof, "process_identity_join", ids, matched_roles=("process",)),
                       "process_identity_join", graph, legacy)
    surface = clean.strip().removesuffix(".")
    if proposition := typed_slot(surface):
        proof = slot_proof(proposition, graph, events)
        role = (proposition.owner, proposition.attribute)
        prior = previous_analysis(request) if proof.label == "supported" else None
        eligible = bool(prior and prior.operational_fact_eligible and prior.proof.evidence_ids == proof.evidence_ids
                        and prior.proof.fact_keys == proof.fact_keys)
        analysis = Analysis(proof, "record_proof", ids, operational_fact_eligible=eligible, matched_roles=role)
        return Finding(analysis, "typed_role_slot", graph, legacy, proposition)
    prior = previous_analysis(request)
    if len(events) > 1 and TIME_WORDS.search(syntax):
        if prior.proof.label == I:
            return Finding(Analysis(Proof(I, "TEMPORAL_RELATION_OR_OPERANDS_UNRESOLVED"), "unresolved_binding", ids),
                           "temporal_unresolved", graph, legacy)
        used = [node for node in graph.nodes if node.evidence_id in prior.proof.evidence_ids]
        if len(used) != len({node.source_ref for node in used}):
            return Finding(Analysis(Proof(I, "TEMPORAL_EVENT_IDENTITY_NOT_UNIQUE"), "unresolved_binding", ids),
                           "temporal_unresolved", graph, legacy)
    if prior.proof.label == I and (proposition := typed_slot(surface, (SEMANTIC_SLOT,))):
        # The slot supplies direction and witness; the model can adjudicate
        # wording alignment only. It cannot repair an unbound or missing slot.
        witness = slot_proof(proposition, graph, events)
        review_direction = witness.label if witness.label != I else None
        proof = Proof(I, "SEMANTIC_PREDICATE_ALIGNMENT_REQUIRED") if review_direction else witness
        analysis = Analysis(proof, "semantic_alignment_required", ids,
                            matched_roles=(proposition.owner, proposition.attribute))
        return Finding(analysis, "semantic_role_slot", graph, legacy, proposition, review_direction, witness)
    if prior.support_permission:
        prior = replace(prior, support_permission=False, state="semantic_alignment_required",
                        proof=Proof(I, "LEGACY_DIRECTION_WITHOUT_WHOLE_CLAIM_BINDING"))
    return Finding(prior, "previous_proof" if prior.proof.label != I else "unresolved", graph, legacy)


def decide(finding, semantic, policy):
    result = previous_decide(finding.analysis, semantic, policy)
    result["arms"]["strong-rules"] = result["arms"]["proof-first-rules"]
    result["arms"]["legacy-source-gate"] = finding.legacy_direction or I
    result["arms"]["anchor-without-model"] = finding.review_direction or result["arms"]["strong-rules"]
    result["parsing_path"] = finding.parsing_path
    result["proposition"] = asdict(finding.proposition) if finding.proposition else None
    result["semantic_eligible"] = finding.review_direction is not None
    result["semantic_witness"] = asdict(finding.review_witness) if finding.review_witness else None
    if finding.review_direction is not None:
        if result["arms"]["V2"] == finding.review_direction:
            result["arms"]["V3"] = finding.review_direction
            result["origin"] = "semantic_hypothesis"
            result["reason"] = "SOURCE_BOUND_PREDICATE_ALIGNMENT_REVIEW_ONLY"
        else:
            result["reason"] = "SEMANTIC_DIRECTION_OR_CONFIDENCE_UNRESOLVED"
    result["verifier_version"] = VERSION
    return result

