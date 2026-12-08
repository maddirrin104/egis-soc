"""Research-only clock witnesses for independently located source records."""
from dataclasses import replace
import re

from egis_soc.course_evidence_grounding_obligations_v4 import analyse as obligations
from egis_soc.course_evidence_grounding_v2 import (
    AMBIGUOUS, HOST, MISSING, REFUTE, SUPPORT, UNKNOWN, Obligation,
)
from egis_soc.course_evidence_grounding_witness_v3 import same_locator
from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.course_semantic_verifier_v1 import TIME, same_clock
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events

VERSION = "course-evidence-grounding-clock-v5"
OPERAND = rf"(?:the )?(?:event|record) (?P<code>[0-9]{{1,10}}) on (?:host )?(?P<host>{HOST}) at (?P<time>{TIME.pattern})"
RELATIONS = {
    "was logged earlier than": "before",
    "was logged later than": "after",
    "has the same recorded time as": "same",
}
ORDER = re.compile(
    OPERAND.replace("?P<", "?P<a_") + r" (?P<direction>" + "|".join(RELATIONS) + r") "
    + OPERAND.replace("?P<", "?P<b_"), re.I,
)


def clock_witness(text, events):
    if not (match := ORDER.fullmatch(text)):
        return None
    fields = ("event_id", "host", "timestamp_utc")
    bound = []
    for prefix in ("a", "b"):
        try:
            observations, error = same_locator(
                events, match[f"{prefix}_host"], match[f"{prefix}_time"], int(match[f"{prefix}_code"]))
        except (ValueError, OverflowError):
            return Obligation(text, MISSING, fields, reason="INVALID_OPERAND_CLOCK")
        if error:
            return Obligation(text, error, fields, reason="CLOCK_LOCATOR_REJECTED")
        bound.extend(observations)
    a, b = bound
    ids = (a["evidence_id"], b["evidence_id"])
    if len(set(ids)) != 2 or a["source_ref"] == b["source_ref"] or not same_clock(bound):
        return Obligation(text, AMBIGUOUS, fields, ids, "CLOCK_OPERANDS_NOT_COMPARABLE")
    left, right = (clock(event["timestamp_utc"]) for event in bound)
    direction = RELATIONS[match["direction"].casefold()]
    if left == right and direction != "same":
        return Obligation(text, AMBIGUOUS, fields, ids, "CLOCK_PRECISION_TIE")
    truth = {"before": left < right, "after": left > right, "same": left == right}[direction]
    return Obligation(text, SUPPORT if truth else REFUTE, fields, ids, "SOURCE_BOUND_LOCATOR_CLOCK")


def analyse(request):
    base = obligations(request)
    if base.state != UNKNOWN or base.local_direction is not None:
        return base
    witness = clock_witness(request.pair.claim.strip().removesuffix("."), checked_events(request))
    if not witness:
        return base
    return replace(base, obligations=(witness,), state=witness.state,
                   rules_verdict={SUPPORT: S, REFUTE: C}.get(witness.state, I),
                   local_input=None, local_evidence_id=None)
