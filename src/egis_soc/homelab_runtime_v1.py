"""Opt-in worker for previously admitted development incidents; no SIEM writes."""
from __future__ import annotations

from dataclasses import dataclass
import ipaddress
from pathlib import Path
import re
from urllib.request import ProxyHandler, build_opener
from time import perf_counter

import psutil

from egis_soc.homelab_splunk_v1 import NoRedirect
from egis_soc.prospective_lab_v2 import ROOT, decode, local_path, read, sha256

REVIEW_LOCK_SHA256 = "9062047f1f7928fa64498f12edc7d31df72bde6616837d3a84a0ae09e16147c9"


@dataclass(frozen=True)
class OllamaIdentity:
    exe: str
    exe_sha256: str
    account: str

    def __post_init__(self):
        if (not Path(self.exe).is_absolute() or not re.fullmatch(r"[a-f0-9]{64}", self.exe_sha256)
                or not self.account):
            raise ValueError("pilot_ollama_identity_invalid")


def loopback_pid():
    listeners = [conn for conn in psutil.net_connections(kind="tcp")
                 if conn.status == psutil.CONN_LISTEN and conn.laddr.port == 11434]
    if not listeners or any(not ipaddress.ip_address(conn.laddr.ip).is_loopback
                            for conn in listeners):
        raise PermissionError("ollama_not_loopback_only")
    pids = {conn.pid for conn in listeners}
    if len(pids) != 1 or None in pids or not any(conn.laddr.ip == "127.0.0.1" for conn in listeners):
        raise PermissionError("ollama_listener_identity_ambiguous")
    return pids.pop()


class OllamaGuard:
    def __init__(self, approved):
        from egis_soc.offline_v6 import sha

        proc = psutil.Process(loopback_pid())
        exe = local_path(proc.exe())
        if (exe != local_path(approved.exe) or proc.username().casefold() != approved.account.casefold()
                or sha(exe) != approved.exe_sha256):
            raise PermissionError("ollama_service_identity_mismatch")
        self.pid, self.created = proc.pid, proc.create_time()
        self.check()

    def check(self):
        if loopback_pid() != self.pid or psutil.Process(self.pid).create_time() != self.created:
            raise PermissionError("ollama_service_changed")


def review_claims(report):
    """Use proof trace, not predicted label or placement in historical S3."""
    attempts = report["claims"] + [row["reverification"] for row in report["repair_history"]]
    review_rows = []
    ids = {event["evidence_id"] for event in report["evidence"]}
    for row in attempts:
        trace = row["decision_trace"]
        citations = row["citation_ids"]
        if (row["review_required"] is not True or trace["review_required"] is not True
                or trace["automatic_admissible"] is not False or not citations
                or not set(trace["evidence_ids"]) <= set(citations) <= ids):
            raise PermissionError("pilot_claim_scope_failed")
        label, origin, disposition = trace["prediction"], trace["origin"], trace["disposition"]
        if disposition in {"FAILED", "SCOPE_REJECTED"} or label != row["prediction"]:
            raise ValueError("pilot_verifier_failure")
        if label in {"supported", "contradicted"} and origin == "deterministic":
            if not trace["evidence_ids"]:
                raise ValueError("pilot_proof_without_evidence")
            state = "EVIDENCE_PROVEN" if label == "supported" else "EVIDENCE_REFUTED"
        elif origin == "semantic_hypothesis":
            state = "SEMANTIC_HYPOTHESIS_NOT_CONFIRMED"
        elif disposition == "INSUFFICIENT":
            state = "INSUFFICIENT"
        elif disposition == "ABSTAINED":
            state = "UNRESOLVED"
        else:
            raise ValueError("pilot_unknown_decision")
        review_rows.append({"claim_id": row["claim_id"], "text": row["text"], "state": state,
            "citation_ids": citations, "trace": trace})
    return review_rows


def readiness(approved):
    from egis_soc.operational_runtime import ActualGenerator
    from egis_soc.offline_v6 import V6Config, sha, verify_freeze
    from egis_soc.pds01.d03_review_runtime import BASE_CONFIG

    verify_freeze()
    raw = read(ROOT / "experiments/final-reliability-development-lock-v1.json", 32_768)
    if sha256(raw) != REVIEW_LOCK_SHA256:
        raise ValueError("pilot_candidate_lock_drift")
    if any(sha(local_path(ROOT / name)) != digest for name, digest in decode(raw).items()):
        raise ValueError("pilot_candidate_source_drift")
    config = V6Config.load(BASE_CONFIG)
    guard = OllamaGuard(approved)
    generator = ActualGenerator()
    generator._opener = build_opener(ProxyHandler({}), NoRedirect())
    generator._check_digest(config.generation)
    guard.check()
    return config, guard


def stage_models(config, guard, phase):
    from egis_soc.operational_runtime import ActualGenerator
    from egis_soc.pds01.d03_review_runtime import ReviewVerifier

    class GuardedGenerator(ActualGenerator):
        def _request(self, *args, **kwargs):
            guard.check()
            value = super()._request(*args, **kwargs)
            guard.check()
            return value

        def claims(self, events, config):
            phase("generation")
            result = super().claims(events, config)
            phase("finalize")
            return result

    class TimedVerifier(ReviewVerifier):
        def evaluate(self, request):
            phase("verification")
            result = super().evaluate(request)
            phase("finalize")
            return result

    phase("models")
    verifier = TimedVerifier(config, "d03-r2")
    generator = GuardedGenerator()
    generator._opener = build_opener(ProxyHandler({}), NoRedirect())
    return generator, verifier


def run_incident(argument, phase):
    from egis_soc.offline_v6 import run_pipeline, digest, plain
    from egis_soc.operational_runtime import load_source
    from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256

    group, incident_id, tenant_id, approved = argument
    phase("service")
    config, guard = readiness(approved)

    phase("source")
    data = load_source(group)
    if (data.source_dataset != "PDS-01" or data.manifest_sha256 != ACCEPTANCE_SHA256
            or (data.incident_id, data.tenant_id) != (incident_id, tenant_id)
            or not data.events):
        raise PermissionError("pilot_canonical_admission_required")
    generator, verifier = stage_models(config, guard, phase)
    phase("retrieval")
    report = run_pipeline(data, config, generator=generator, verifier=verifier)
    phase("finalize")
    if ((report["incident_id"], report["tenant_id"]) != (incident_id, tenant_id)
            or report["automatic_admission"] is not False or report["review_required"] is not True
            or report["review_status"] != "PENDING_ANALYST_REVIEW"
            or report["generation_diagnostics"]["model_called"] is not True
            or not report["evidence"]
            or len({e["evidence_id"] for e in report["evidence"]}) != len(report["evidence"])):
        raise ValueError("pilot_report_not_complete")
    for event in report["evidence"]:
        original = data.resolve(event["evidence_id"], incident_id=incident_id, tenant_id=tenant_id)
        if plain(original) != event:
            raise ValueError("pilot_lost_provenance")
    rows = review_claims(report)
    return {"incident_id": incident_id, "tenant_id": tenant_id, "mode": "d03-r2",
        "input_scope": "PINNED_ADMITTED_PDS01_DEVELOPMENT_ONLY", "acceptance_sha256": ACCEPTANCE_SHA256,
        "evidence": report["evidence"], "evidence_sha256": digest(report["evidence"]),
        "claims_for_review": rows, "timings": report["stage_seconds"],
        "review_status": "PENDING_ANALYST_REVIEW", "automatic_admission": False,
        "calibration": "UNCALIBRATED", "selected_final_model": None}


def operational_report(data, config, generator, verifier, phase):
    """Use frozen inference components with a distinct operational input gate."""
    from egis_soc.homelab_admission_v1 import ROLE, OperationalRetriever
    from egis_soc.offline_v6 import covered_rows, plain, source_inventory
    from egis_soc.operational_runtime import QUERY, digest, parse_claims
    from egis_soc.pds01.omission_repair_v2 import rank_omissions

    started = perf_counter()
    timings = {}

    def timed(name, call):
        before = perf_counter()
        result = call()
        timings[name] = perf_counter() - before
        return result

    phase("retrieval")
    retriever = OperationalRetriever(data)
    scope = {"incident_id": data.incident_id, "tenant_id": data.tenant_id}
    hits = timed("retrieval", lambda: retriever.search(QUERY, **scope, limit=config.record["retrieval_limit"]))
    if not hits:
        raise ValueError("no_scoped_operational_evidence")
    fixed = tuple(hit.evidence_id for hit in hits)
    events = tuple(data.resolve(eid, **scope) for eid in fixed)
    draft = timed("generation", lambda: generator.claims(events, config))
    parse_claims(draft, fixed)
    generation = getattr(generator, "last_diagnostics", {})

    def assess(claim_id, row):
        ids = row["citation_ids"]
        if not set(ids) <= set(fixed):
            raise PermissionError("operational_unretrieved_citation")
        result = verifier.evaluate(retriever.request(claim_id, row["text"], ids))
        return {**row, **result, "claim_id": claim_id, "review_required": True}

    claims = timed("verification", lambda: [assess(f"OPS-C-{i}", row)
                    for i, row in enumerate(draft["claims"], 1)])
    # Semantic S may be displayed as a hypothesis but cannot fulfil a
    # deterministic coverage obligation or become a confirmed outcome.
    def proven(row):
        return row["prediction"] == "supported" and row["decision_trace"]["origin"] == "deterministic"

    facts = source_inventory(events)
    kept = [row for row in claims if proven(row)]
    chosen, missing = rank_omissions(events, facts, covered_rows(kept, facts),
        budget=config.record["max_repair_iterations"])

    def repair():
        rows = []
        for index, selection in enumerate(chosen, 1):
            fact = selection.proposition
            result = assess(f"OPS-R-{index}", {"text": fact.text, "citation_ids": list(fact.evidence_ids)})
            rows.append({"iteration": index, "included_in_draft": proven(result),
                         "reverification": result, "priority_factors": selection.factors})
            if proven(result):
                kept.append(result)
        return rows

    repairs = timed("repair_and_reverification", repair)
    phase("finalize")
    _, outstanding = rank_omissions(events, facts, covered_rows(kept, facts), budget=0)
    report = {"evidence": plain(events), "claims": claims, "repair_history": repairs}
    claims_for_review = review_claims(report)
    for row, source in zip(claims_for_review, claims + [r["reverification"] for r in repairs], strict=True):
        row["semantic"] = source["semantic"]
    return {**scope, "mode": "d03-r2", "config_sha256": config.sha256, "input_scope": ROLE,
            "admission_sha256": data.manifest_sha256, "evidence": report["evidence"],
            "evidence_sha256": digest(report["evidence"]), "admitted_evidence_count": len(data.events),
            "evidence_boundary": "EXACT_APPROVED_SUBSET_NOT_A_COMPLETE_INCIDENT_OR_ATTACK_CONCLUSION",
            "claims_for_review": claims_for_review, "repairs": plain(repairs),
            "omissions_before": [row.record for row in missing],
            "omissions_after": [row.record for row in outstanding], "uncertainties": draft["uncertainties"],
            "timings": timings, "total_seconds": perf_counter() - started, "generation": generation,
            "review_status": "PENDING_ANALYST_REVIEW", "automatic_admission": False,
            "calibration": "UNCALIBRATED", "confirmed_incident_outcomes": []}


def run_operational(argument, phase):
    admission, incident_id, tenant_id, approved = argument
    phase("source")
    data = admission.load()
    if (data.incident_id, data.tenant_id) != (incident_id, tenant_id):
        raise PermissionError("operational_job_scope_mismatch")
    phase("service")
    config, guard = readiness(approved)
    generator, verifier = stage_models(config, guard, phase)
    result = operational_report(data, config, generator, verifier, phase)
    if result["generation"].get("model_called") is not True:
        raise ValueError("operational_generation_not_executed")
    return result
