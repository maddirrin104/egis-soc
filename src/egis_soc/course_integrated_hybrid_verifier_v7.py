"""Development-only exact witnesses for atomic observations in cited logs."""
from dataclasses import replace
import ntpath
import re

from egis_soc.course_evidence_grounding_v2 import AMBIGUOUS, SUPPORT
from egis_soc.course_integrated_hybrid_verifier_v6 import (
    PARSER_UNRESOLVED, Witness, plan,
)
from egis_soc.course_scoped_proof_v2 import compare_observed
from egis_soc.course_semantic_first_v1 import S
from egis_soc.course_semantic_verifier_v1 import observed_value
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SYSMON

VERSION = "course-integrated-hybrid-verifier-v7-development"
OBSERVED = "TYPED_ATOMIC_OBSERVATION_WITNESSED"
EXE = r'(?:"[^"\r\n]+\.exe"|[a-z0-9_.:\\/-]+\.exe)'
DLL = r'(?:"[^"\r\n]+\.dll"|[a-z0-9_.:\\/-]+\.dll)'
PATTERNS = (
    (1, ("Image",), (
        rf"(?P<Image>{EXE}) (?:got under way|started|was launched|is the program that was launched)",
        rf"the logs show the launch of (?P<Image>{EXE})",
        rf"an execution of (?P<Image>{EXE}) began",
    )),
    (3, ("DestinationIp",), (
        r"(?:a |the )?connection to (?P<DestinationIp>[0-9a-f:.]+) was (?:observed|recorded|logged)",
    )),
    (7, ("Image", "ImageLoaded"), (
        rf"(?:the )?process (?P<Image>{EXE}) loaded (?P<ImageLoaded>{DLL})",
        rf"(?:the )?process (?P<Image>{EXE}) brought (?P<ImageLoaded>{DLL}) into memory",
    )),
)
PROPOSITIONS = tuple((code, fields, tuple(re.compile(pattern, re.I) for pattern in patterns))
                     for code, fields, patterns in PATTERNS)
CHANNELS = {"operational", "microsoft-windows-sysmon/operational"}


def bind_observation(request, baseline):
    """Extend only open syntax; never refute an existential claim from absence."""
    if (baseline.state != PARSER_UNRESOLVED or len(baseline.obligations) != 1
            or baseline.obligations[0].reason != "OPEN_SEMANTIC_CLAUSE"):
        return baseline
    atom, = baseline.obligations
    if atom.claim_span != request.pair.claim.strip().removesuffix("."):
        return baseline
    events = checked_events(request)
    for code, fields, patterns in PROPOSITIONS:
        for pattern in patterns:
            if match := pattern.fullmatch(atom.claim_span):
                values = tuple((field, match[field].strip('"')) for field in fields)
                return bind_fields(baseline, atom, events, code, values)
    return baseline


def bind_fields(baseline, atom, events, code, values):
    matches = []
    for event in events:
        if (event["provider"].casefold() != SYSMON.casefold() or event["event_id"] != code
                or event["channel"].casefold() not in CHANNELS):
            continue
        observed = tuple((field, observed_value(event, field)) for field, _ in values)
        if all(compare_observed(field, actual, asserted) is True
               for (field, actual), (_, asserted) in zip(observed, values, strict=True)):
            matches.append((event, observed))
    if not matches:
        return baseline
    if len(matches) != 1:
        return replace(baseline, state=AMBIGUOUS)
    (event, observed), = matches
    if sum(other["source_ref"] == event["source_ref"] for other in events) != 1:
        return replace(baseline, state=AMBIGUOUS)
    witness = Witness(
        event["evidence_id"], event["source_ref"], event["host"],
        (event["provider"], event["event_id"], event.get("timestamp_utc")), observed,
    )
    proof = replace(atom, predicate="typed_atomic_observation", role_fields=tuple(f for f, _ in values),
                    state=SUPPORT, reason=OBSERVED, witnesses=(witness,))
    return replace(baseline, obligations=(proof,), state=SUPPORT, rules_verdict=S)


def observation_plan(request):
    return bind_observation(request, plan(request))


def compact_attribute_input(analysis):
    """Keep the V6 bound witness, but omit competing context from local NLI."""
    if analysis.local_input is None:
        return None
    premise, hypothesis = analysis.local_input
    witness, = analysis.obligations[0].witnesses
    _, _, event_time = witness.referent
    source_statement = premise.rsplit("\n", 1)[-1]
    return f"On host {witness.subject} at {event_time}, the record specifies: {source_statement}", hypothesis
