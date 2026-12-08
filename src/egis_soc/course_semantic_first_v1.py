
"""Opt-in research classification; never widen operational evidence release."""
from dataclasses import dataclass
from itertools import combinations
import math
import ntpath

from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_proof_compatibility_v3 import analyze
from egis_soc.course_semantic_relations_v1 import prove
from egis_soc.course_scoped_proof_v2 import MARKER, graph_for
from egis_soc.course_semantic_verifier_v1 import LABELS, observed_value, same_clock, typed_premise
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON

S, C, I = LABELS
VERSION = "course-semantic-first-v1"


@dataclass(frozen=True)
class SemanticInputs:
    legacy: str
    graph: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class Decision:
    research_verdict: str
    reason: str
    review_disposition: str = "NEEDS_REVIEW"
    operational_fact_eligible: bool = False
    technical_failure: bool = False


def event_subject(event):
    """Describe an event, never infer the cause or introduce unobserved names."""
    if event["provider"] != SYSMON:
        return None
    if event["event_id"] == 1 and (image := observed_value(event, "Image")):
        return f"the start of {ntpath.basename(image)}"
    if event["event_id"] == 11 and (path := observed_value(event, "TargetFilename")):
        return f"the creation of {ntpath.basename(path)}"
    return None


def graph_premise(events, graph):
    """Render only typed source attributes and independently derivable relations."""
    lines = []
    for index, event in enumerate(events, 1):
        fields = event["event_data"]
        image = observed_value(event, "Image")
        prefix = f"Record {index}: "
        if event["provider"] == SYSMON:
            code = event["event_id"]
            if code == 1 and image and (parent := observed_value(event, "ParentImage")):
                lines.append(f"{prefix}{parent} created the child process {image}.")
            if code == 7 and image and (module := observed_value(event, "ImageLoaded")):
                lines.append(f"{prefix}{image} loaded the module {module}.")
            if code == 3 and (flag := str(fields.get("Initiated", "")).casefold()) in {"true", "false"}:
                direction = "did" if flag == "true" else "did not"
                lines.append(f"{prefix}The local process {direction} initiate this connection.")
            if code == 11 and (path := observed_value(event, "TargetFilename")):
                lines.append(f"{prefix}A file creation was recorded for {path}.")
        if event["provider"] == SECURITY and event["event_id"] in {4624, 4625}:
            if target := observed_value(event, "TargetUserName"):
                outcome = "succeeded" if event["event_id"] == 4624 else "failed"
                lines.append(f"{prefix}The sign-in for target account {target} {outcome}.")
            if subject := observed_value(event, "SubjectUserName"):
                lines.append(f"{prefix}The recorded event subject account is {subject}.")

    # Do not compare incompatible clocks, infer simultaneity from a tie, or
    # repeat a basename that could denote two events in the same scope.
    if 2 <= len(events) <= 4 and same_clock(events):
        subjects = [event_subject(event) for event in events]
        unique_sources = len({node.source_ref for node in graph.nodes}) == len(events)
        if unique_sources and all(subjects) and len({s.casefold() for s in subjects}) == len(events):
            try:
                instants = [clock(node.event_timestamp) for node in graph.nodes]
            except (ValueError, OverflowError):
                instants = []
            for (a, first), (b, second) in combinations(enumerate(instants), 2):
                if first != second:
                    earlier, later = (a, b) if first < second else (b, a)
                    lines.append(f"The event timestamp of {subjects[earlier]} is before {subjects[later]}.")
        for (a, left), (b, right) in combinations(enumerate(graph.nodes, 1), 2):
            if (left.provider == right.provider == SYSMON and left.source_ref != right.source_ref
                    and left.process_identity is not None and left.process_identity == right.process_identity):
                lines.append(f"Records {a} and {b} identify the same process instance by its source ProcessGuid.")
    return "\n".join((typed_premise(events, relation=True), *lines))


def prepare(request):
    """Scope is checked before either semantic path sees anything, independent of parsing."""
    events = checked_events(request)
    graph = graph_for(request, events)
    return SemanticInputs(typed_premise(events, relation=True), graph_premise(events, graph),
                          graph.evidence_ids)


def nli_label(scores, *, minimum=.60, margin=.15):
    if (scores is None or set(scores) != set(LABELS)
            or not all(math.isfinite(value) and 0 <= value <= 1 for value in scores.values())):
        return None
    first, second, _ = sorted(scores, key=scores.get, reverse=True)
    return first if scores[first] >= minimum and scores[first] - scores[second] >= margin else I


def combined_label(legacy_scores, graph_scores):
    """Pretrained-only control for directional fallback; no parser features."""
    if nli_label(legacy_scores) is None or nli_label(graph_scores) is None:
        return None
    raw = max(legacy_scores, key=legacy_scores.get)
    graph_support = nli_label(graph_scores, minimum=.80, margin=.20) == S
    return S if raw == I and graph_support else raw


def sound_direction(request, finding=None):
    """The exact rules-only control for the extended hybrid."""
    finding = finding if finding is not None else analyze(request)
    if finding.analysis.proof.label != I:
        return finding.analysis.proof
    return prove(request.pair.claim, checked_events(request))


def adjudicate(request, legacy_scores, graph_scores=None, *, mode="proof_override"):
    """Keep classifier decisions, operational proof and failures orthogonal.

    In paired experiments the legacy score is computed on the identical original
    whole-claim input. Graph consensus is a separate ablation, not proof that a
    missing fact is false and not an operational permission.
    """
    if mode not in {"proof_override", "graph_override", "graph_agreement", "anchored"}:
        raise ValueError("unknown_semantic_first_mode")
    finding = analyze(request)
    proof = finding.analysis.proof
    operational = proof.label == S and finding.analysis.operational_fact_eligible
    if mode == "anchored":
        structured = sound_direction(request, finding)
        semantic = combined_label(legacy_scores, graph_scores)
        if structured:
            # Extended proof changes the research decision only. The evidence IDs
            # bind the trace; the runtime release contract stays unchanged.
            direction = structured.label if proof.label != I else structured.verdict
            return Decision(direction, structured.reason, operational_fact_eligible=operational,
                            technical_failure=semantic is None)
        graph = legacy = semantic
    else:
        legacy = nli_label(legacy_scores)
        graph = nli_label(graph_scores) if mode != "proof_override" else legacy
    technical_failure = legacy is None or graph is None
    if proof.label != I:
        return Decision(proof.label, proof.reason, operational_fact_eligible=operational,
                        technical_failure=technical_failure)
    claim = request.pair.claim
    if MARKER.search(claim) or any(mark in claim for mark in ("\n", "\r", "\x00")):
        return Decision(I, "UNBOUND_INPUT_MARKER_OR_CONTROL", technical_failure=technical_failure)
    if technical_failure:
        return Decision(I, "SEMANTIC_INPUT_OVER_BUDGET_OR_RESULT_INVALID", technical_failure=True)
    if mode == "graph_override":
        legacy = graph
    if legacy != graph:
        return Decision(I, "SEMANTIC_VIEWS_DISAGREE")
    return Decision(legacy, "SEMANTIC_REVIEW_ONLY" if legacy != I else "SEMANTIC_DID_NOT_ESTABLISH_RELATION")
