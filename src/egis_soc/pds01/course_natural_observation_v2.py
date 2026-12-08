"""Opt-in complete alert-record and citation-set proofs for course development."""
from datetime import datetime, timedelta
import re

from egis_soc.pds01.course_natural_v1 import HOST, TIME, Proof, canonical_key, scoped_observation
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events

SYSLOG = re.compile(
    rf'(?:A |The )?syslog record from Suricata on (?:the )?host (?P<host>{HOST}) '
    rf'was (?:generated|recorded|logged) at (?P<time>{TIME})(?P<utc> UTC)? '
    r'using Protocol (?P<protocol>TCP|UDP|ICMPv6?), SignatureId (?P<signature>\d+),? '
    r'and SignatureRevision (?P<revision>\d+)\.?', re.I,
)
SIGNATURE = re.compile(
    rf'(?:A |The )?Suricata (?:event|alert) with SignatureId (?P<signature>\d+) '
    rf'and (?:Signature)?Revision (?P<revision>\d+) was (?:recorded|logged) on '
    rf'(?:the )?host (?P<host>{HOST}) via syslog at (?P<time>{TIME})(?P<utc> UTC)?'
    r'(?: with (?:a )?Priority (?:of )?(?P<priority>\d+))?\.?', re.I,
)
ALL_PROTOCOL = re.compile(
    r'All (?P<n>two|three|four|[2-4]) (?:cited )?records (?:indicate the use of|used|recorded) '
    r'(?:the )?(?P<protocol>TCP|UDP|ICMPv6?) protocol\.?', re.I,
)


def alert_record(events, match):
    if match["utc"] and datetime.fromisoformat(match["time"]).utcoffset() != timedelta(0):
        return Proof("insufficient", "CONFLICTING_EXPLICIT_CLOCK_QUALIFIERS")
    attrs = [("SignatureId", match["signature"]), ("SignatureRevision", match["revision"])]
    for slot, field in (("priority", "Priority"), ("protocol", "Protocol")):
        if match.groupdict().get(slot):
            attrs.append((field, match[slot]))
    # A claim about this record's channel is a binding condition, not a
    # reason to negate a different channel/provider's observation.
    if any(event["channel"].casefold() != "syslog" for event in events):
        return Proof("insufficient", "CITED_CHANNEL_NOT_BOUND")
    return scoped_observation(events, host=match["host"], time=match["time"],
                              provider="Suricata", attributes=tuple(attrs))


def extend_proof(request, proof):
    if proof.label != "insufficient":
        return proof
    text = request.pair.claim
    if match := SYSLOG.fullmatch(text) or SIGNATURE.fullmatch(text):
        events = checked_events(request)
        try:
            return alert_record(events, match)
        except ValueError:
            return Proof("insufficient", "INVALID_EXPLICIT_RECORD_TIME")
    if match := ALL_PROTOCOL.fullmatch(text):
        events = checked_events(request)
        n = {"two": 2, "three": 3, "four": 4}.get(match["n"].casefold(), match["n"])
        if len(events) != int(n):
            return Proof("insufficient", "CITED_SET_CARDINALITY_NOT_BOUND")
        known = {"tcp", "udp", "icmp", "icmpv6"}
        values = [str(event["event_data"].get("Protocol")).casefold() for event in events]
        wrong = tuple(event["evidence_id"] for event, value in zip(events, values, strict=True)
                      if value in known and value != match["protocol"].casefold())
        if wrong:
            return Proof("contradicted", "EXPLICIT_CITED_SET_COUNTEREXAMPLE", wrong)
        if not all(value in known for value in values):
            return Proof("insufficient", "CITED_PROTOCOL_NOT_OBSERVED")
        return Proof("supported", "ALL_CITED_PROTOCOLS_PROVEN",
                     tuple(event["evidence_id"] for event in events),
                     tuple(canonical_key(event, "Protocol") for event in events))
    return proof
