"""Strict legacy compatibility rules; no change to the frozen scoped-proof-v2 candidate."""
from dataclasses import replace
import re

from egis_soc.course_final_rq1_verifier_v1 import Analysis, normalize, temporal
from egis_soc.course_scoped_proof_v2 import (
    Finding, HOST, I, LOCATOR, ROLE, VALUE, Proposition, analyze as scoped, decide as scoped_decide,
    slot_proof, typed_slot,
)
from egis_soc.pds01.course_natural_v1 import Proof
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events

VERSION = "course-proof-compatibility-v3"
BARE_ATTRIBUTE = re.compile(
    rf"(?:the )?(?:sensor|record|telemetry) (?:recorded|reported|listed) "
    rf"(?:the )?{ROLE} (?P<value>{VALUE}) {LOCATOR}", re.I,
)
CONNECTION = re.compile(
    rf"(?:the |a )?(?P<value>tcp|udp|icmpv6?) (?:network )?connection "
    rf"(?:was recorded|was observed|was logged) {LOCATOR}", re.I,
)
RELATIVE = re.compile(
    rf"(?:{HOST},? )?(?:the )?(?P<order>earlier|later) of (?:the )?two "
    rf"(?:cited )?(?:records|events|observations) (?:is|was) "
    rf"(?:the )?(?P<operand>first|second)(?: (?:one|record|event|observation))?(?: {HOST})?"
)


def compatible_slot(surface):
    if slot := typed_slot(surface, (BARE_ATTRIBUTE,)):
        return slot
    if match := CONNECTION.fullmatch(surface):
        return Proposition("recorded_attribute", "connection protocol", "Protocol", match["value"],
                           (match["host"] or match["host_last"]).strip('"'), match["time"] or match["time_first"])
    return None


def analyze(request):
    before = scoped(request)
    original = before.analysis
    if original.proof.label != I or original.state == "unsupported_inference" or before.review_direction:
        return before
    surface = request.pair.claim.strip().removesuffix(".")
    events = checked_events(request)
    graph = before.graph
    if proposition := compatible_slot(surface):
        proof = slot_proof(proposition, graph, events)
        analysis = Analysis(proof, "record_proof", graph.evidence_ids,
                            matched_roles=(proposition.owner, proposition.attribute))
        return Finding(analysis, "compatible_full_attribute", graph, before.legacy_direction, proposition)
    if match := RELATIVE.fullmatch(normalize(surface, graph.nodes[0].host)):
        ref = f"the {match['order']} cited record was the {match['operand']} cited record"
        if result := temporal(ref, events):
            proof, relations = result
            used = [node for node in graph.nodes if node.evidence_id in proof.evidence_ids]
            if len(used) != len({node.source_ref for node in used}):
                proof, relations = Proof(I, "TEMPORAL_EVENT_IDENTITY_NOT_UNIQUE"), ()
            analysis = Analysis(proof, "temporal", graph.evidence_ids, relations=relations)
            return replace(before, analysis=analysis, parsing_path="compatible_relative_clock")
    return before


def decide(finding, semantic, policy):
    decision = scoped_decide(finding, semantic, policy)
    decision["verifier_version"] = VERSION
    return decision

