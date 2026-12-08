"""Opt-in V6-R1 development verifier; no changes to frozen V5/V6."""

from dataclasses import dataclass, replace
import re

from egis_soc.pds01.development_candidate_v6 import Decision, DevelopmentCandidate
from egis_soc.pds01.development_claim_contract_v1 import decode_token
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.natural_claim_adapter_v1 import FIELDS
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON, equivalent
from egis_soc.temporal_grounding_v3 import PATTERNS, T, guid_identity, utc_nanoseconds

VERSION = "V6-R1-development"
ARMS = {
    "temporal": frozenset({"temporal"}),
    "missing_endpoint": frozenset({"missing_endpoint"}),
    "field": frozenset({"field"}),
    "entity_scope": frozenset({"entity_scope"}),
    "fusion": frozenset({"fusion"}),
    "combined": frozenset({"temporal", "missing_endpoint", "field", "entity_scope", "fusion"}),
}
SYSMON_CHANNEL = SYSMON + "/Operational"
QUOTED = re.compile(r'"(?:\\.|[^"\\])*"|\x60[^\x60\r\n]+\x60')
TOKEN = rf'(?:{QUOTED.pattern}|[^\s,;"=\x60]+)'
STAMP_FIELD = re.compile(
    rf'At (?P<stamp>{T}), event (?P<code>\d+) on host (?P<host>{TOKEN}) '
    rf'records (?P<field>\w+)=(?P<value>{TOKEN})', re.I
)
RECORD = re.compile(r"Record (\S+) from (\S+): (.+)", re.I)
CAUSAL_OR_OUTCOME = re.compile(
    r"\b(?:caused|causes|due to|led to|resulted in|therefore|compromised|compromise|"
    r"exfiltrated|escalated privileges|same (?:logon )?session)\b", re.I
)
UNOBSERVED = {"", "-", "[redacted]", "[missing]", "unknown", "n/a"}
SYSMON_FIELDS_BY_EVENT = {
    "ParentProcessGuid": {1}, "ParentImage": {1}, "ParentProcessId": {1},
    "TargetObject": {12, 13, 14}, "Details": {13}, "TargetFilename": {11, 15, 23, 26, 29},
    "DestinationIp": {3}, "SourceIp": {3}, "DestinationPort": {3},
    "SourcePort": {3}, "Initiated": {3}, "ImageLoaded": {7},
}


@dataclass(frozen=True)
class Proof:
    mechanism: str
    prediction: str
    reason: str
    evidence_ids: tuple[str, ...] = ()


def parse_temporal(claim, rule):
    text = claim if claim.endswith(".") else claim + "."
    for pattern in PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            return match.groupdict()
    extraction = rule["extraction"]
    if extraction["status"] == "VALID_FULL" and len(extraction["atoms"]) == 1:
        order = extraction["atoms"][0]["temporal_order"]
        if order:
            return dict(zip(("left_id", "relation", "right_id"), order, strict=True))
    return None


def time_bounds(event, source_dataset):
    # Preserve source precision, not zeroes added by normalization.
    original = event.get("timestamp_original")
    if not original:
        if not event.get("source_clock_domain") or "timestamp_resolution_ns" not in event:
            raise ValueError("SOURCE_TIMESTAMP_AND_PRECISION_REQUIRED")
        original = event["timestamp_utc"]
    start = utc_nanoseconds(original)
    projected = utc_nanoseconds(event["timestamp_utc"])
    # PDS verified XML ingestion uses datetime.isoformat (microsecond floor).
    if projected != start and not (source_dataset == "PDS-01" and projected == start // 1000 * 1000):
        raise ValueError("SOURCE_CLOCK_PROJECTION_MISMATCH")
    fraction = re.search(r"\.(\d{1,9})(?:Z|[+-]\d\d:\d\d)$", original)
    text_precision = 10 ** (9 - len(fraction[1])) if fraction else 10**9
    precision_ns = event.get("timestamp_resolution_ns", text_precision)
    if type(precision_ns) is not int or precision_ns < 1:
        raise ValueError("INVALID_CLOCK_RESOLUTION")
    return start, start + max(precision_ns, text_precision)


def clock_domain(event, source_dataset):
    # A UTC offset is not a domain. PDS binds same-host, same-channel records
    # in one exact artifact to recorded Windows system time, not physical order.
    domain = event.get("source_clock_domain")
    if isinstance(domain, str) and domain.strip().casefold() not in UNOBSERVED:
        return ("declared", domain)
    if source_dataset == "PDS-01" and event.get("artifact_sha256") and event.get("timestamp_original"):
        return ("recorded-windows", event["artifact_sha256"], event["host"].casefold(),
                event["provider"], event["channel"])
    return None


def temporal_proof(frame, events, source_dataset):
    try:
        if "left_id" in frame:
            endpoints = [[e for e in events if e["evidence_id"] == frame[f"{side}_id"]]
                         for side in ("left", "right")]
            expected_guid = None
        else:
            host = decode_token(frame["host"]).casefold()
            expected_guid = guid_identity(decode_token(frame["guid"]))
            endpoints = []
            for side in ("left", "right"):
                stamp = utc_nanoseconds(frame[f"{side}_time"])
                code = int(frame[f"{side}_code"])
                endpoints.append([
                    e for e in events if e["provider"] == SYSMON and e["channel"] == SYSMON_CHANNEL
                    and e["event_id"] == code and e["host"].casefold() == host
                    and stamp in {utc_nanoseconds(e["timestamp_utc"]),
                                  time_bounds(e, source_dataset)[0]}
                ])
        if any(len(matches) > 1 for matches in endpoints):
            return Proof("missing_endpoint", "insufficient", "AMBIGUOUS_TEMPORAL_ENDPOINT")
        if any(not matches for matches in endpoints):
            return Proof("missing_endpoint", "insufficient", "MISSING_OR_OUT_OF_SCOPE_TEMPORAL_ENDPOINT")
        left, right = (matches[0] for matches in endpoints)
        ids = (left["evidence_id"], right["evidence_id"])
        if expected_guid is not None:
            keys = [e["event_data"].get("ProcessGuid") for e in (left, right)]
            if any(not key for key in keys):
                return Proof("missing_endpoint", "insufficient", "MISSING_PROCESS_ENTITY_FIELD", ids)
            if any(guid_identity(key) != expected_guid for key in keys):
                return Proof("entity_scope", "insufficient", "REQUESTED_PROCESS_ENTITY_NOT_BOUND", ids)
        domain = clock_domain(left, source_dataset)
        if domain is None or domain != clock_domain(right, source_dataset):
            return Proof("temporal", "insufficient", "CLOCK_DOMAINS_NOT_COMPARABLE", ids)
        start_a, limit_a = time_bounds(left, source_dataset)
        start_b, limit_b = time_bounds(right, source_dataset)
        if ids[0] == ids[1] or (limit_a > start_b and limit_b > start_a):
            return Proof("temporal", "insufficient", "STRICT_ORDER_NOT_RESOLVED_AT_SOURCE_PRECISION", ids)
        observed = "before" if limit_a <= start_b else "after"
        prediction = "supported" if observed == frame["relation"] else "contradicted"
        return Proof("temporal", prediction, "EXACT_RECORDED_ENDPOINT_ORDER", ids)
    except (ValueError, TypeError, KeyError, OverflowError):
        return Proof("temporal", "insufficient", "INVALID_SOURCE_ENTITY_OR_TIME")


def parse_field(claim, rule):
    binding = RECORD.fullmatch(claim)
    body = binding[3] if binding else claim
    match = STAMP_FIELD.fullmatch(body.removesuffix("."))
    if match:
        try:
            selectors = {"host": decode_token(match["host"]), "event_id": match["code"],
                         "timestamp": match["stamp"]}
            if binding:
                selectors.update(evidence_id=binding[1], source_ref=binding[2])
            return selectors, match["field"], decode_token(match["value"])
        except ValueError:
            return None
    extraction = rule["extraction"]
    if extraction["status"] != "VALID_FULL" or len(extraction["atoms"]) != 1:
        return None
    atom = extraction["atoms"][0]
    selectors = dict(atom["selectors"])
    if (atom["action"] == "observation" and len(atom["attributes"]) == 1
            and ({"host", "event_id", "timestamp"} <= selectors.keys()
                 or {"evidence_id", "source_ref"} <= selectors.keys())):
        field, value = atom["attributes"][0]
        return selectors, field, value
    return None


def known_field(event, field):
    code = event["event_id"]
    if event["provider"] == SYSMON and event["channel"] == SYSMON_CHANNEL:
        return field in FIELDS | {"event_id", "Initiated", "Details", "ParentProcessGuid", "ParentProcessId", "ImageLoaded"} and (
            field not in SYSMON_FIELDS_BY_EVENT or code in SYSMON_FIELDS_BY_EVENT[field])
    if event["provider"] == SECURITY and event["channel"] == "Security":
        return code in {4624, 4625} and field in {
            "event_id", "TargetUserName", "TargetDomainName", "IpAddress", "LogonType", "TargetLogonId"}
    return False


def field_proof(frame, events, source_dataset):
    selectors, field, expected = frame

    def matches(event):
        for name, value in selectors.items():
            if name == "timestamp":
                if utc_nanoseconds(event["timestamp_utc"]) != utc_nanoseconds(value):
                    return False
            elif name in {"evidence_id", "source_ref"}:
                # Opaque coordinates are not case-folded or normalized.
                if event.get(name) != value:
                    return False
            elif equivalent(name, event.get(name), value) is not True:
                return False
        return True

    try:
        matched = [e for e in events if matches(e)]
        if len(matched) != 1:
            return Proof("field", "insufficient", "UNIQUE_FIELD_RECORD_NOT_BOUND")
        event = matched[0]
        ids = (event["evidence_id"],)
        if source_dataset not in {"PDS-01", "synthetic"} and field not in event.get("attested_source_fields", ()):
            return Proof("field", "insufficient", "SOURCE_FIELD_MAPPING_UNVERIFIED", ids)
        if not known_field(event, field):
            return Proof("field", "insufficient", "SOURCE_FIELD_NOT_ATTESTED_FOR_EVENT_TYPE", ids)
        actual = event["event_id"] if field == "event_id" else event["event_data"].get(field)
        if actual is None or str(actual).strip().casefold() in UNOBSERVED:
            return Proof("field", "insufficient", "MISSING_SOURCE_FIELD_NOT_REFUTATION", ids)
        if field.endswith("Guid"):
            agreed = guid_identity(actual) == guid_identity(expected)
        else:
            agreed = equivalent(field, actual, expected)
        if agreed is None:
            return Proof("field", "insufficient", "INVALID_TYPED_FIELD_COMPARISON", ids)
        return Proof("field", "supported" if agreed else "contradicted", "EXACT_SAME_RECORD_FIELD", ids)
    except (ValueError, TypeError, KeyError, OverflowError):
        return Proof("field", "insufficient", "INVALID_SOURCE_FIELD_OR_RECORD")


class ReliabilityCandidate:
    version = VERSION

    def __init__(self, spec):
        self.base = DevelopmentCandidate(spec)

    def evaluate(self, request, bound, *, arm="combined"):
        mechanisms = ARMS[arm]
        try:
            events = checked_events(request)
        except (PermissionError, KeyError, ValueError):
            return Decision("insufficient", True, True, "R1_EVIDENCE_SCOPE_REJECTED",
                            {"prediction": "insufficient"}, None, "insufficient", ())
        baseline = self.base.evaluate(request, bound)
        if baseline.rule["reason"] == "UNSUPPLIED_CLAIM_REFERENCE":
            return baseline
        temporal = parse_temporal(request.pair.claim, baseline.rule)
        field = parse_field(request.pair.claim, baseline.rule) if temporal is None else None
        proof = (temporal_proof(temporal, events, request.data.source_dataset) if temporal else
                 field_proof(field, events, request.data.source_dataset) if field else None)
        if proof and proof.mechanism in mechanisms:
            if proof.prediction == "supported" and baseline.semantic_prediction == "contradicted" and not bound.semantic.abstained:
                return replace(baseline, prediction="insufficient", semantic_abstained=True,
                               reason="R1_SOURCE_SEMANTIC_CONFLICT_REVIEW", evidence_ids=proof.evidence_ids)
            return replace(baseline, prediction=proof.prediction, semantic_abstained=proof.prediction == "insufficient",
                           reason="R1_" + proof.reason, evidence_ids=proof.evidence_ids)
        if ("fusion" in mechanisms and baseline.reason == "UNPROVEN_SEMANTIC_HYPOTHESIS_REVIEW_ONLY"
                and baseline.prediction == "supported"
                and CAUSAL_OR_OUTCOME.search(QUOTED.sub("", request.pair.claim))):
            return replace(baseline, prediction="insufficient", semantic_abstained=True,
                           reason="R1_UNBOUND_CAUSAL_OUTCOME_OR_SESSION")
        return baseline
