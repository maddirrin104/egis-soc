"""Bounded defensive claim proofs and source-only repair planning for D-052."""
from collections import Counter
from dataclasses import asdict, dataclass
import json
import re

from egis_soc.development.fusion import FusionPolicy
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events, digest
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON, SemanticRules, equivalent, time_match

FIELDS = ("Image", "ParentImage", "ImageLoaded", "Protocol", "Initiated", "LogonType",
          "Priority", "SignatureId", "SignatureRevision")
FIELD_NAMES = {field.casefold(): field for field in FIELDS}
ROLES = {
    (SYSMON, 1): ("PROCESS_CREATION", ("Image", "ParentImage")),
    (SYSMON, 3): ("NETWORK_OBSERVATION", ("Initiated", "Protocol", "Image")),
    (SYSMON, 7): ("MODULE_LOAD", ("ImageLoaded", "Image")),
    (SECURITY, 4624): ("AUTHENTICATION_SUCCESS_RECORD", ("LogonType",)),
    (SECURITY, 4625): ("AUTHENTICATION_FAILURE_RECORD", ("LogonType",)),
}
VALUE = r'(?:[A-Za-z0-9_.-]+|"[A-Za-z0-9_. -]+")'
TIME = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:\d\d)"
HOST = r'(?:"[A-Za-z0-9_.-]+"|[A-Za-z0-9_.-]+)'
OBSERVATION = re.compile(
    rf'(?:Event (?P<code>\d+) on host (?P<host>{HOST}) (?:recorded|reported) '
    rf'(?P<field>[A-Za-z]+) (?:as|of) (?P<value>{VALUE})(?: at (?P<time>{TIME}))?'
    rf'|The cited record on (?P<historical_host>{HOST}) at (?P<historical_time>{TIME}) '
    rf'with event code (?P<historical_code>\d+) recorded (?P<historical_field>[A-Za-z]+) '
    rf'as (?P<historical_value>{VALUE}))\.?', re.I,
)
ALERT = re.compile(
    rf'(?:A |The )?Suricata alert (?:was )?(?:recorded|generated|logged) on (?:host )?'
    rf'(?P<host>{HOST}) at (?P<time>{TIME}) with (?:a )?priority (?:of )?(?P<value>[1-9]\d*)'
    rf'(?: (?:and|using) (?:the )?(?P<protocol>TCP|UDP|ICMPv6?) protocol)?\.?', re.I,
)
CONNECTION = re.compile(
    rf'(?:A |The )?(?P<protocol>TCP|UDP) connection was initiated by '
    rf'(?:the process )?(?P<image>{VALUE}) on host (?P<host>{HOST}) at (?P<time>{TIME})\.?', re.I,
)


@dataclass(frozen=True)
class Proof:
    label: str
    reason: str
    evidence_ids: tuple = ()
    fact_keys: tuple = ()


@dataclass(frozen=True)
class Fact:
    key: tuple
    fact_id: str
    incident_id: str
    tenant_id: str
    category: tuple
    role: str
    host: str
    timestamp_utc: str
    source_ref: str
    raw_sha256: str
    claim: str
    criticality: int

    @property
    def record(self):
        return {**asdict(self), "verification": "SOURCE_OBSERVED_PROPOSAL_NOT_REVERIFIED",
                "provenance": "DETERMINISTIC_QA_NOT_GOLD"}


def canonical_key(event, field):
    return event["evidence_id"], field, str(event["event_data"][field]).casefold()


def compare_field(field, actual, asserted):
    if field in {"Priority", "SignatureId", "SignatureRevision", "LogonType"}:
        if not re.fullmatch(r"\d+", str(actual)) or not re.fullmatch(r"\d+", asserted):
            return None
        return int(actual) == int(asserted)
    return equivalent(field, actual, asserted)


def scoped_observation(events, *, host, time, code=None, provider=None, attributes, identity=()):
    locator = []
    for event in events:
        if (host is not None and not equivalent("host", event["host"], host.strip('"'))
                or time is not None and not time_match(event, time)[0]
                or code is not None and event["event_id"] != code
                or provider is not None and event["provider"].casefold() != provider.casefold()):
            continue
        if all(compare_field(field, event["event_data"].get(field), value) is True
               for field, value in identity):
            locator.append(event)
    if len(locator) != 1:
        return Proof("insufficient", "CITED_ENTITY_TIME_OR_RECORD_NOT_UNIQUE")
    event = locator[0]
    matches = [compare_field(field, event["event_data"].get(field), value)
               for field, value in attributes]
    if any(match is None for match in matches):
        return Proof("insufficient", "MISSING_OR_INVALID_DECISIVE_FIELD")
    eid = event["evidence_id"]
    if all(matches):
        keys = tuple(canonical_key(event, field) for field, _ in (*identity, *attributes))
        return Proof("supported", "ALL_SOURCE_BOUND_ATTRIBUTES_PROVEN", (eid,), keys)
    # One contrary value refutes a fully specified single-record conjunction.
    # A mismatching locator, unobserved field or extra witness never does.
    if len(events) == 1:
        return Proof("contradicted", "EXPLICIT_OPPOSING_VALUE_ON_BOUND_RECORD", (eid,))
    return Proof("insufficient", "NO_SINGLE_UNAMBIGUOUS_REFUTATION")


def typed_proof(request, rules):
    events = checked_events(request)
    text = request.pair.claim
    if match := OBSERVATION.fullmatch(text):
        prefix = "historical_" if match["historical_code"] else ""
        field = FIELD_NAMES.get(match[prefix + "field"].casefold())
        if field:
            return scoped_observation(events, host=match[prefix + "host"], time=match[prefix + "time"],
                                      code=int(match[prefix + "code"]),
                                      attributes=((field, match[prefix + "value"].strip('"')),))
    if match := ALERT.fullmatch(text):
        attrs = (("Priority", match["value"]),)
        if match["protocol"]:
            attrs += (("Protocol", match["protocol"]),)
        return scoped_observation(events, host=match["host"], time=match["time"],
                                  provider="Suricata", attributes=attrs)
    if match := CONNECTION.fullmatch(text):
        return scoped_observation(events, host=match["host"], time=match["time"],
                                  provider=SYSMON, code=3,
                                  identity=(("Image", match["image"].strip('"')),),
                                  attributes=(("Protocol", match["protocol"]), ("Initiated", "true")))
    decision = rules.evaluate(request)
    if decision.prediction == "insufficient":
        return Proof("insufficient", decision.reason)
    by_id = {event["evidence_id"]: event for event in events}
    keys = []
    for atom, trace in zip(decision.extraction.atoms, decision.trace, strict=True):
        if atom.temporal_order:
            left, _, right = atom.temporal_order
            if by_id[left]["host"].casefold() != by_id[right]["host"].casefold():
                return Proof("insufficient", "CROSS_HOST_CLOCK_ORDER_UNVERIFIED")
        if decision.prediction != "supported":
            continue
        for witness in trace["witnesses"]:
            if witness["prediction"] != "supported" or "evidence_id" not in witness:
                continue
            event = by_id[witness["evidence_id"]]
            keys.extend(canonical_key(event, field) for field, value in (*atom.selectors, *atom.attributes)
                        if field in FIELDS and field in event["event_data"]
                        and compare_field(field, event["event_data"][field], value) is True)
    return Proof(decision.prediction, decision.reason, decision.evidence_ids, tuple(dict.fromkeys(keys)))


def inventory(events):
    """Source-only inventory; no report or reference label enters extraction."""
    facts = []
    for event in events:
        provider, code = event["provider"], event["event_id"]
        role, salient = ROLES.get((provider, code), ("OTHER_SOURCE_OBSERVATION", ()))
        if provider.casefold() == "suricata":
            role, salient = "NETWORK_SENSOR_ALERT", ("Priority", "Protocol")
        for field in FIELDS:
            value = str(event["event_data"].get(field, ""))
            if not re.fullmatch(r"[A-Za-z0-9_. -]{1,84}", value) or value in {"-", "None"}:
                continue
            key = canonical_key(event, field)
            # Only a full source projection is repairable, not an attack conclusion.
            claim = (f'Event {code} on host {json.dumps(event["host"])} recorded {field} as '
                     f'{json.dumps(value)} at {event["timestamp_utc"]}.')
            weight = (5 if salient[0] == field else 3) if field in salient else 1
            facts.append(Fact(key, "NAT-F-" + digest(key)[:24], event["incident_id"], event["tenant_id"],
                              (provider, code), role, event["host"], event["timestamp_utc"],
                              event["source_ref"], event["raw_sha256"], claim, weight))
    return facts


def select_repairs(facts, covered, *, budget=2, role_aware=True):
    if type(budget) is not int or not 0 <= budget <= 2:
        raise ValueError("fixed_two_repair_cap")
    if len({(fact.incident_id, fact.tenant_id) for fact in facts}) > 1:
        raise PermissionError("cross_scope_fact_inventory")
    covered = set(covered)
    remaining = {fact.key: fact for fact in facts if fact.key not in covered}
    represented = Counter(fact.category for fact in facts if fact.key in covered)
    used_records = {key[0] for key in covered}
    selected = []
    while remaining and len(selected) < budget:
        def order(fact):
            return (bool(represented[fact.category]),
                    -fact.criticality if role_aware else 0, fact.key[0] in used_records,
                    fact.timestamp_utc, fact.key[0], FIELDS.index(fact.key[1]))
        best = min(remaining.values(), key=order)
        selected.append(best)
        remaining.pop(best.key)
        represented[best.category] += 1
        used_records.add(best.key[0])
    return selected, tuple(remaining.values())


def fuse(proof, nli_prediction, scores, *, truncated, policy=FusionPolicy()):
    # A complete deterministic proof does not depend on a lossy NLI context.
    # Unbound NLI support/refutation never becomes a factual tier.
    if proof.label != "insufficient":
        top, runner_up, _ = sorted(scores.values(), reverse=True)
        if (not truncated and proof.label != nli_prediction and top >= policy.minimum_top_probability
                and top - runner_up >= policy.minimum_margin):
            return proof.label, f"{proof.reason}:RULE_NLI_DISAGREEMENT_REVIEW"
        return proof.label, proof.reason
    if truncated:
        return "insufficient", "NLI_INPUT_TRUNCATED_WITHOUT_COMPLETE_PROOF"
    return "insufficient", f"{proof.reason}:UNCERTAIN_NLI_{nli_prediction.upper()}"
