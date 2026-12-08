"""Opt-in offline V6 development integration; no frozen runtime is replaced.

Uses the frozen V6 source proofs and source-only omission priority. Operational
facts are NOT independently annotated critical facts. All output needs review.
"""
from dataclasses import dataclass, replace
import hashlib
import json
import os
from pathlib import Path
import time

from egis_soc.development_data import _freeze
from egis_soc.operational_runtime import (
    ROOT, RuntimeConfig, ActualGenerator, digest, make_request, parse_claims, retrieve,
)
from egis_soc.pds01.development_candidate_v6 import (
    DevelopmentCandidate, DevelopmentNLI, BoundSemantic, structured_representation,
)
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.pds01.natural_claim_adapter_v1 import FIELDS
from egis_soc.pds01.natural_claim_adapter_v2 import NaturalClaimAdapter
from egis_soc.pds01.omission_repair_v2 import rank_omissions
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, representation

VERSION = "offline-v6-development-1"
FREEZE = ROOT / "experiments/v6-development-freeze-20261205-01.json"
FREEZE_SHA256 = "4415e7fc852dad77466a1f089fa88de8a04e123181f2f0625d885e6eac5282df"


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while block := stream.read(4 * 1024 * 1024):
            h.update(block)
    return h.hexdigest()


def verify_freeze():
    if sha(FREEZE) != FREEZE_SHA256:
        raise ValueError("V6_FREEZE_CHANGED")
    lock = json.loads(FREEZE.read_bytes())
    for name, expected in lock["source_sha256"].items():
        path = ROOT / name
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink() or sha(path) != expected:
            raise ValueError("V6_CANDIDATE_DRIFT")
    if sha(ROOT / "experiments/phase4_v5_candidate_lock_20261203.json") != lock["frozen_v5_lock_sha256"]:
        raise ValueError("V5_LOCK_CHANGED")
    return lock


@dataclass(frozen=True)
class V6Config:
    record: dict

    def __post_init__(self):
        record = json.loads(json.dumps(self.record))
        if (record.get("verifier") not in {"v6-compact", "v6-structured"}
                or record.get("integration_version") != VERSION):
            raise ValueError("OPT_IN_V6_CONFIG_REQUIRED")
        compatible = {**record, "verifier": "v5-seh"}
        RuntimeConfig(compatible)  # Shared bounds, generator and immutable config.
        object.__setattr__(self, "record", _freeze(record))

    @property
    def generation(self):
        return RuntimeConfig({**plain(self.record), "verifier": "v5-seh"}).generation

    @property
    def sha256(self):
        return digest(self.record)

    @classmethod
    def load(cls, path=None):
        return cls(json.loads(Path(path or ROOT / "configs/offline-v6-development-1.json").read_bytes()))


class V6Verifier:
    def __init__(self, config):
        if any(os.environ.get(k) != "1" for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")):
            raise PermissionError("OFFLINE_MODE_REQUIRED")
        verify_freeze()
        from phase4_candidate_lock import verify
        lock = json.loads((ROOT / "experiments/phase4_v5_candidate_lock_20261203.json").read_bytes())
        verify(lock, ROOT)
        import torch
        torch.set_num_threads(config.record["torch_threads"])
        model = lock["models"]["modernbert"]
        self.spec = ModelSpec(model["model_id"], model["revision"], model["path"], 2048)
        self.backend = DevelopmentNLI(self.spec)
        self.candidate = DevelopmentCandidate(self.spec)
        self.mode = config.record["verifier"].removeprefix("v6-")

    def evaluate(self, request):
        rep = (structured_representation(request) if self.mode == "structured"
               else representation(request, "compact"))
        semantic = self.backend.predict(request, rep)
        decision = self.candidate.evaluate(request, BoundSemantic(request, rep, semantic))
        return {"prediction": decision.prediction, "rule_only": decision.rule["prediction"],
                "semantic_only": semantic.verdict, "decision": decision.record,
                "semantic": semantic.record, "representation_sha256": digest(rep.premise)}


@dataclass(frozen=True)
class SourceFact:
    field: str
    value: str
    host: str
    event_code: int
    evidence_ids: tuple
    text: str


def source_inventory(events):
    """JSON-escaped source observations; no label, criticality or model input."""
    facts = []
    for event in events:
        for field in sorted(FIELDS):
            value = event["event_data"].get(field)
            if (type(value) not in (str, int) or not 0 < len(str(value)) <= 160
                    or any(c in str(value) for c in ("\n", "\r"))
                    or str(value) in {"-", "[REDACTED]"}):
                continue
            text = (f'Event {event["event_id"]} on host {json.dumps(event["host"])} '
                    f'recorded {field} as {json.dumps(str(value), ensure_ascii=False)}')
            facts.append(SourceFact(field, str(value), event["host"], event["event_id"],
                                    (event["evidence_id"],), text))
    return tuple(facts)


def covered_rows(claims, facts):
    """Only exact, single observation atoms establish operational coverage.

    Unknown prose and compounds remain unresolved; no parent label inheritance.
    Scope and values must be source exact; semantically similar text is not gold.
    """
    rows = []
    for claim in claims:
        extraction = NaturalClaimAdapter().extract(claim["claim_id"], claim["text"])
        if len(extraction.atoms) != 1 or extraction.status != "VALID_FULL":
            continue
        atom = extraction.atoms[0]
        if atom.action != "observation":
            continue
        attributes, selectors = dict(atom.attributes), dict(atom.selectors)
        for fact in facts:
            if (set(fact.evidence_ids) <= set(claim["citation_ids"])
                    and attributes.get(fact.field) == fact.value
                    and selectors.get("host") == fact.host
                    and selectors.get("event_id") == str(fact.event_code)):
                rows.append({"field": fact.field, "value": fact.value, "host": fact.host,
                             "event_code": fact.event_code, "citation_ids": list(fact.evidence_ids)})
    return rows


def run_pipeline(data, config, *, generator=None, verifier=None):
    started = time.perf_counter()
    timings = {}
    def stage(name, action):
        before = time.perf_counter()
        result = action()
        timings[name] = time.perf_counter() - before
        return result

    events = stage("retrieval", lambda: retrieve(data, config))
    generator = ActualGenerator() if generator is None else generator
    draft = stage("generation", lambda: generator.claims(events, config))
    parse_claims(draft, [e["evidence_id"] for e in events])
    verifier = stage("model_load", lambda: V6Verifier(config)) if verifier is None else verifier

    def assess(row, claim_id):
        # Generated citations must be within retrieval, not merely the incident.
        if not set(row["citation_ids"]) <= {e["evidence_id"] for e in events}:
            raise PermissionError("CITATION_OUTSIDE_RETRIEVED_EVIDENCE")
        cited = tuple(data.resolve(eid, incident_id=data.incident_id, tenant_id=data.tenant_id)
                      for eid in row["citation_ids"])
        request = make_request(replace(data, events=cited), claim_id, row["text"], row["citation_ids"])
        result = verifier.evaluate(request)
        if result.get("prediction") not in {"supported", "contradicted", "insufficient"}:
            raise ValueError("INVALID_VERIFIER_VERDICT")
        return {**row, **result, "claim_id": claim_id, "review_required": True,
                "extraction": NaturalClaimAdapter().extract(claim_id, row["text"]).record}

    claims = stage("verification", lambda: [assess(r, f"V6-C-{i}")
                    for i, r in enumerate(draft["claims"], 1)])
    s2 = [r for r in claims if r["prediction"] == "supported"]
    facts = stage("source_inventory", lambda: source_inventory(events))
    selected, ranked = stage("omission_priority", lambda: rank_omissions(
        events, facts, covered_rows(s2, facts), budget=config.record["max_repair_iterations"]))
    final, repairs = list(s2), []
    def repair():
        for i, item in enumerate(selected, 1):
            fact = item.proposition
            row = assess({"text": fact.text, "citation_ids": list(fact.evidence_ids)}, f"V6-R-{i}")
            included = row["prediction"] == "supported"
            repairs.append({"iteration": i, "priority_score": item.score,
                "priority_factors": item.factors, "included_in_draft": included, "reverification": row})
            if included:
                final.append(row)
    stage("repair_and_reverification", repair)
    _, after = rank_omissions(events, facts, covered_rows(final, facts), budget=0)
    return {"version": VERSION, "verifier": config.record["verifier"],
        "config_sha256": config.sha256, "candidate_freeze_sha256": FREEZE_SHA256,
        "incident_id": data.incident_id, "tenant_id": data.tenant_id,
        "source_dataset": data.source_dataset, "lineage_group": data.lineage_group,
        "execution": ("ACTUAL_LOCAL_MODELS" if type(generator) is ActualGenerator
                      and type(verifier) is V6Verifier else "INJECTED_TEST_DOUBLES"),
        "automatic_admission": False, "review_required": True,
        "review_status": "PENDING_ANALYST_REVIEW", "selection_status": "NOT_SELECTED_DEVELOPMENT_ONLY",
        "historical_pipeline": False, "evidence": plain(events), "evidence_sha256": digest(events),
        "draft": draft, "generation_diagnostics": getattr(generator, "last_diagnostics", {"test_double": True}),
        "claims": claims, "s2_claims": s2, "s3_claims": final, "repair_history": repairs,
        "operational_inventory": [plain(f.__dict__) for f in facts],
        "inventory_role": "SOURCE_ONLY_OPERATIONAL_CANDIDATES_NOT_GOLD_CRITICAL_FACTS",
        "omissions_before": [r.record for r in ranked], "omissions_after": [r.record for r in after],
        "human_reference_metrics": {k: None for k in ("CFR", "UCR", "CSA", "accuracy")},
        "stage_seconds": timings, "total_seconds": time.perf_counter() - started}
