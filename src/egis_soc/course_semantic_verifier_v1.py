"""Source-bound semantic premises and review-only NLI fusion for scoped evidence."""
from dataclasses import asdict
import re
from time import perf_counter

from egis_soc.course_optimization_v1 import instant, json_text, observation
from egis_soc.development_v2 import LABEL_MAP, MAX_TOKENS, NLI_LABELS
from egis_soc.pds01.course_natural_observation_v2 import extend_proof
from egis_soc.pds01.course_natural_v1 import typed_proof
from egis_soc.pds01.development_candidate_v6 import structured_representation
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON, SemanticRules
from egis_soc.pds01.semantic_verifier_v1 import representation

VERSION = "course-bound-semantic-v1"
LABELS = ("supported", "contradicted", "insufficient")
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:\d\d)")
WORD = re.compile(r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*")
SCALAR = re.compile(r"[A-Za-z0-9_.:@ /\\-]{1,128}")
FIELDS = {
    "Image": "process image",
    "ParentImage": "parent process image",
    "ImageLoaded": "loaded module path",
    "Protocol": "connection protocol",
    "Initiated": "local initiation flag",
    "SourceIp": "recorded source address",
    "DestinationIp": "recorded destination address",
    "SourcePort": "recorded source port",
    "DestinationPort": "recorded destination port",
    "LogonType": "logon type",
    "TargetUserName": "target account",
    "Priority": "alert priority",
    "SignatureId": "alert signature ID",
    "SignatureRevision": "alert signature revision",
}
FAMILIES = {
    (SYSMON, 1): "process creation",
    (SYSMON, 3): "a network connection",
    (SYSMON, 7): "a module load",
    (SYSMON, 11): "file creation",
    (SYSMON, 13): "a registry event",
    (SYSMON, 23): "file deletion",
    (SYSMON, 26): "file deletion",
    (SECURITY, 4624): "a successful logon",
    (SECURITY, 4625): "a failed logon",
}
COMMON = set("a an the at in on from by for as was is were of using had with listed named "
             "record recorded cited event alert from logged telemetry observed observation "
             "sensor host channel process program named names associated sysmon suricata microsoft-windows-sysmon".split())
FRAME_FIELDS = {
    "connection": ("Protocol", {"network", "connection", "protocol"}, {"tcp", "udp", "icmp", "icmpv6"}),
    "parent": ("ParentImage", {"parent", "image", "creation", "program", "executable"}, set()),
    "process": ("Image", {"created", "creation", "started", "start", "launched", "image", "executable", "startup"}, set()),
    "registry": ("Image", {"registry", "image", "executable"}, set()),
    "module": ("ImageLoaded", {"module", "loaded", "load", "image", "library"}, set()),
    "priority": ("Priority", {"priority"}, set()),
    "revision": ("SignatureRevision", {"signature", "revision"}, set()),
}


def observed_value(event, field):
    raw = event["event_data"].get(field)
    if raw is None or raw in ("", "-", "[REDACTED]"):
        return None
    value = str(raw)
    return value if SCALAR.fullmatch(value) else None


def typed_premise(events, relation=False):
    lines = []
    for index, e in enumerate(events, 1):
        provider, code = e["provider"], e["event_id"]
        family = "a Suricata alert" if provider.casefold() == "suricata" else FAMILIES.get((provider, code))
        if family:
            line = f"On host {e['host']} at {e['timestamp_utc']}, {provider} recorded {family}."
        else:
            line = f"On host {e['host']} at {e['timestamp_utc']}, {provider} recorded telemetry."
        clauses = []
        for field, role in FIELDS.items():
            value = observed_value(e, field)
            if value is not None:
                clauses.append(f"The {role} was {value}.")
        lines.append(f"Record {index}. {line} Event code {code}. " + " ".join(clauses))
    if relation and len(events) == 2 and same_clock(events):
        first, second = (instant(e)[0] for e in events)
        if first != second:
            prior, later = ("first", "second") if first < second else ("second", "first")
            lines.append(f"The {prior} cited event was recorded before the {later} cited event on the same host.")
    return "\n".join(lines)


def render(request, profile):
    events = checked_events(request)
    if profile == "compact":
        return representation(request, "compact").premise
    if profile == "structured":
        return structured_representation(request).premise
    if profile == "observation":
        return "\n".join(json_text(observation(event, f"E{i}")) for i, event in enumerate(events, 1))
    if profile in {"typed", "relation"}:
        return typed_premise(events, relation=profile == "relation")
    raise ValueError("unsupported_semantic_representation")


def same_clock(events):
    hosts = {e["host"].casefold() for e in events}
    providers = {(e["provider"].casefold(), e["channel"].casefold()) for e in events}
    return len(hosts) == len(providers) == 1


def words(text):
    return {piece.casefold() for piece in WORD.findall(text)}


def relation_gate(text, events):
    if len(events) != 2 or not same_clock(events):
        return None
    host = events[0]["host"].casefold()
    if not re.search(rf"(?<![\w.-]){re.escape(host)}(?![\w.-])", text):
        return None
    body = words(text) - {host}
    vocabulary = {"first", "second", "before", "after", "two", "earlier", "later", "one",
                  "records", "same", "earliest", "of", "observation"}
    if not body <= COMMON | vocabulary or not {"first", "second"} & body:
        return None
    first, second = (instant(e)[0] for e in events)
    if first == second:
        return None
    comparison = re.search(r"\b(first|second)\b.*?\b(before|after)\b.*?\b(first|second)\b", text)
    if comparison and comparison[1] != comparison[3]:
        first_before = ((comparison[1] == "first") == (comparison[2] == "before"))
    else:
        placement = re.search(r"\b(earlier|later)\b.*?\b(first|second)\b", text)
        if not placement or {"before", "after"} & body:
            return None
        first_before = ((placement[1] == "earlier") == (placement[2] == "first"))
    return "supported" if first_before == (first < second) else "contradicted"


def frame_gate(claim, events):
    """Bound the whole statement; unsupported roles, modifiers and joins abstain."""
    text = claim.casefold()
    if len(events) != 1:
        return relation_gate(text, events)
    event, = events
    host = event["host"].casefold()
    host_pattern = rf"(?<![\w.-]){re.escape(host)}(?![\w.-])"
    locators = TIME.findall(claim)
    if (locators != [event["timestamp_utc"]] or not re.search(host_pattern, text)
            or " and " in text or " or " in text):
        return None
    remaining = words(re.sub(host_pattern, "", text.replace(event["timestamp_utc"].casefold(), "")))
    provider, code = event["provider"], event["event_id"]
    if provider.casefold() == "suricata":
        kind = "priority" if "priority" in remaining else "revision" if "revision" in remaining else None
    elif provider == SYSMON:
        kind = {1: "parent" if "parent" in remaining else "process", 3: "connection",
                7: "module", 13: "registry"}.get(code)
    else:
        kind = None
    if kind is None:
        return None
    field, vocabulary, domain = FRAME_FIELDS[kind]
    if not remaining & vocabulary:
        return None
    actual = observed_value(event, field)
    if actual is None:
        return None
    values = remaining - (COMMON | vocabulary | {"utc"})
    if values == words(actual):
        return "supported"
    # Refutation needs a unique, explicit categorical/numeric mismatch under
    # the same record locator. Wrong entity names are not treated as refutation.
    if len(values) == 1 and (values <= domain or (
            field in {"Priority", "SignatureRevision"} and all(v.isdecimal() for v in values))):
        return "contradicted"
    return None


def proof_for(request, rules=None):
    return extend_proof(request, typed_proof(request, rules or SemanticRules()))


def fusion(request, semantic, *, minimum=.60, margin=.15, rules=None, proof=None):
    events = checked_events(request)
    proof = proof if proof is not None else proof_for(request, rules)
    probs = semantic["scores"]
    ranked = [] if probs is None else sorted(probs, key=probs.get, reverse=True)
    semantic_label = "insufficient"
    if ranked and probs[ranked[0]] >= minimum and probs[ranked[0]] - probs[ranked[1]] >= margin:
        semantic_label = ranked[0]
    permission = frame_gate(request.pair.claim, events) if proof.label == "insufficient" else None
    verdict, origin, reason = proof.label, "deterministic", proof.reason
    if verdict == "insufficient":
        origin = "unresolved"
        if permission == semantic_label and permission is not None:
            verdict, origin, reason = semantic_label, "semantic_hypothesis", "SOURCE_BOUND_SEMANTIC_REVIEW_ONLY"
    return {"arms": {"V0": proof.label, "V2": semantic_label, "V3": verdict,
                     "without_frame": proof.label},
            "origin": origin, "reason": reason, "bound_semantic_direction": permission,
            "proof": asdict(proof), "semantic": semantic, "automatically_confirmed": False,
            "analyst_review_required": True,
            "operational_fact_eligible": verdict == "supported" and origin == "deterministic"}


class NliScorer:
    """Batch actual local forwards without silently truncating either sequence."""

    def __init__(self, backend, cap, mapping):
        self.backend = backend
        self.cap = cap
        if set(mapping) != {0, 1, 2} or set(mapping.values()) != set(LABELS):
            raise ValueError("semantic_checkpoint_label_mapping_invalid")
        self.mapping = mapping

    @classmethod
    def distil(cls, backend):
        return cls(backend, MAX_TOKENS, dict(enumerate(LABEL_MAP[label] for label in NLI_LABELS)))

    @classmethod
    def modern(cls, backend):
        return cls(backend, backend.spec.context_cap, backend.mapping)

    def scores(self, pairs, *, batch_size=8):
        import torch

        for offset in range(0, len(pairs), batch_size):
            group = pairs[offset:offset + batch_size]
            first, second = zip(*group, strict=True)
            encoded = self.backend.tokenizer(list(first), list(second), truncation=False)
            lengths = [len(ids) for ids in encoded["input_ids"]]
            indices = [i for i, count in enumerate(lengths) if count <= self.cap]
            scores = {}
            before = perf_counter()
            if indices:
                features = self.backend.tokenizer.pad(
                    {name: [value[i] for i in indices] for name, value in encoded.items()},
                    padding=True, return_tensors="pt")
                with torch.inference_mode():
                    probabilities = self.backend.model(**features).logits.softmax(-1)
                if not bool(torch.isfinite(probabilities).all()):
                    raise ValueError("nonfinite_semantic_scores")
                scores = {i: dict(zip((self.mapping[k] for k in range(3)), values, strict=True))
                          for i, values in zip(indices, probabilities.tolist(), strict=True)}
            elapsed = (perf_counter() - before) / max(1, len(indices))
            for i, count in enumerate(lengths):
                yield {"scores": scores.get(i), "input_tokens": count, "context_cap": self.cap,
                       "model_called": i in scores, "over_budget_abstained": i not in scores,
                       "forward_seconds_batched_share": elapsed if i in scores else 0}
