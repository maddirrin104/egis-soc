"""Actual ModernBERT repair-verifier comparison on ten sealed historical S2 forks."""
import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import time

from egis_soc.development_v2 import NLIPair
from egis_soc.integrity import canonical_bytes
from egis_soc.offline_v6 import V6Config, digest, sha
from egis_soc.operational_runtime import load_source
from egis_soc.pds01.d03_review_runtime import BASE_CONFIG, ReviewVerifier
from egis_soc.pds01.development_candidate_v6 import structured_representation
from egis_soc.pds01.development_runtime import AcceptedVerifierInput
from egis_soc.pds01.semantic_verifier_v1 import representation
from final_reliability import verify_plan
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from rq12_development_v1 import BASE, MODE, read
from rq2_ai_assess import check_proposition, fraction
from v6_r1_reliability import verified

BRIDGE = BASE / "eval-population-bridge-20261204-01"
BRIDGE_PIN = "fbeda16010ff0ca25c109cd76d7920fe3ea84f872fc293435919f919d437859f"
RANKED = BASE / "v6-dev-remediation-20261205-01"
RANKED_PIN = "1d9de3d59d4529a6be659c84dd9366ec90489c83afdab2bff68ea1b1546dc2bc"
FACTS = BASE / "ai-RQ2-matched-20261204-01"
FACTS_PIN = "224412f4e6a1b6319601cf75870279d29e9beee1a507121b181a94c56fa5c49a"
MODES = ("d03-r2", "structured-r2")


def run(out):
    verify_plan()
    sources = read(verified(BRIDGE, BRIDGE_PIN, "RQ2-source-only.json"))["sources"]
    ranked = read(verified(RANKED, RANKED_PIN, "rq2-predictions.json"))
    if len(sources) != len(ranked) or len(sources) != 10:
        raise ValueError("exact_ten_forks_required")
    write_new(out / "rq2-plan.json", {"scope": MODE, "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": sha(__file__), "s2_source_manifest_sha256": BRIDGE_PIN,
        "fixed_ranked_candidates_manifest_sha256": RANKED_PIN, "source_first_reference_manifest_sha256": FACTS_PIN,
        "arms": list(MODES), "max_repairs": 2, "acceptance": "SUPPORTED_DETERMINISTIC_ONLY",
        "qwen_calls_new": 0, "study": "change repair verifier only, not ranking or common S2"})
    executions = []
    started = time.perf_counter()
    with MemoryProbe() as memory:
        model = ReviewVerifier(V6Config.load(BASE_CONFIG), "d03-r2", matched=True)
        model_load_seconds = time.perf_counter() - started
        for source, archive in zip(sources, ranked, strict=True):
            case = source["case"]
            if (case != archive["case"] or len(archive["repairs"]) != 2
                    or source["archive_manifest_sha256"] != archive["historical_manifest_sha256"]):
                raise ValueError("matched_population_drift")
            folder = BASE / source["archive"]
            if sha(folder / "manifest.json") != archive["historical_manifest_sha256"]:
                raise ValueError("historical_archive_drift")
            result = folder / "result.json"
            if sha(result) != read(folder / "manifest.json")["file_sha256"][result.name]:
                raise ValueError("historical_result_drift")
            historical = read(result)
            if (sha256(canonical_bytes(historical["s2_fork"])).hexdigest() != archive["s2_fork_sha256"]
                    or historical["retrieved_evidence_ids"] != source["retrieved_evidence_ids"]):
                raise ValueError("common_s2_drift")
            data = load_source(case)
            scope = {"incident_id": data.incident_id, "tenant_id": data.tenant_id}
            fixed = {e["evidence_id"]: e for e in source["events"]}
            if any(digest(data.resolve(eid, **scope)) != digest(e) for eid, e in fixed.items()):
                raise ValueError("canonical_evidence_drift")
            repairs = []
            for proposed in archive["repairs"]:
                # Exclude historical verdicts and source judgements from model inputs.
                row = {k: proposed[k] for k in (
                    "claim_id", "claim_text", "field", "value", "host", "event_code", "time_utc", "citation_ids")}
                ids = tuple(row["citation_ids"])
                if not ids or not set(ids) <= fixed.keys():
                    raise PermissionError("unbound_repair_candidate")
                pair = NLIPair(row["claim_id"], data.incident_id, data.tenant_id, row["claim_text"], ids)
                request = AcceptedVerifierInput.from_accepted_development(
                    replace(data, events=tuple(fixed[eid] for eid in ids)), pair, citation_ids=ids)
                arms = {}
                for mode in MODES:
                    tick = time.perf_counter_ns()
                    try:
                        if mode == "d03-r2":
                            rep = representation(request, "compact")
                            semantic = model.d03.predict(request, rep)
                        else:
                            rep = structured_representation(request)
                            semantic = model.backend.predict(request, rep)
                        trace = model.fuse(request, rep, semantic, "r2")
                        arms[mode] = {"trace": trace.record, "semantic": semantic.record,
                            "retained": trace.prediction == "supported" and trace.origin == "deterministic"}
                    except (RuntimeError, ValueError, OSError, MemoryError) as exc:
                        arms[mode] = {"failure_type": type(exc).__name__, "retained": False}
                    arms[mode]["elapsed_ns"] = time.perf_counter_ns() - tick
                repairs.append({"claim": row, "arms": arms})
            executions.append({"case": case, "historical_s2_fork_sha256": archive["s2_fork_sha256"],
                               "repairs": repairs})
            print(f"RQ2 actual repair comparison: {len(executions)}/10 shared forks", flush=True)
    write_new(out / "rq2-repair-traces.json", executions)
    write_new(out / "rq2-prediction-seal.json", {"sha256": sha(out / "rq2-repair-traces.json"),
        "plan_sha256": sha(out / "rq2-plan.json"), "reference_payload_opened_during_inference": False})
    facts = read(verified(FACTS, FACTS_PIN, "source-first-facts.json"))["facts"]
    assessed = []
    for source, archive, predicted in zip(sources, ranked, executions, strict=True):
        case = source["case"]
        evidence = {e["evidence_id"]: e for e in source["events"]}
        eligible = [f for f in facts if f["case"] == case and f["criticality"] == "medium"]
        for arm in ("S2", "ranked-historical-S3", *MODES):
            proposed = predicted["repairs"]
            additions = (
                [] if arm == "S2" else
                [p for p in archive["new_s3"] if p["claim_id"] not in
                 {q["claim_id"] for q in archive["kept_s2"]}] if arm == "ranked-historical-S3" else
                [p["claim"] for p in proposed if p["arms"][arm]["retained"]])
            rows = []
            for index, c in enumerate(archive["kept_s2"] + additions):
                label, reason, spans = check_proposition(c, evidence)
                rows.append({"id": c["claim_id"], "label": label, "reason": reason, "evidence_spans": spans,
                    "new": index >= len(archive["kept_s2"]), "valid_citation": bool(c["citation_ids"])
                    and set(c["citation_ids"]) <= evidence.keys()})
            coverage = []
            for f in eligible:
                covered = any(r["label"] == "supported" and c["field"] == f["field"]
                    and c["value"] == str(f["value"]) and f["evidence_id"] in c["citation_ids"]
                    for r, c in zip(rows, archive["kept_s2"] + additions, strict=True))
                coverage.append({"fact_id": f["fact_id"], "covered": covered})
            assessed.append({"case": case, "arm": arm, "claims": rows, "coverage": coverage})
    write_new(out / "rq2-development-assessment.json", assessed)
    metrics = {}
    for arm in ("S2", "ranked-historical-S3", *MODES):
        rows = [r for a in assessed if a["arm"] == arm for r in a["claims"]]
        coverage = [c for a in assessed if a["arm"] == arm for c in a["coverage"]]
        decisions = [r["arms"][arm] for e in executions for r in e["repairs"]] if arm in MODES else []
        labels = Counter(r["label"] for r in rows)
        covered = sum(c["covered"] for c in coverage)
        supported = labels["supported"]
        metrics[arm] = {"CFR_proxy": fraction(covered, len(coverage)),
            "omission_proxy": fraction(len(coverage) - covered, len(coverage)),
            "UCR_proxy": fraction(len(rows) - supported, len(rows)), "CSA_proxy": fraction(supported, len(rows)),
            "citation_validity": fraction(sum(r["valid_citation"] for r in rows), len(rows)),
            "introduced_unsupported": sum(r["new"] and r["label"] != "supported" for r in rows),
            "claims": len(rows), "labels": dict(labels), "new_attempts": len(decisions),
            "new_model_forwards": sum(a.get("semantic", {}).get("token_diagnostics", {}).get("model_called") is True
                                      for a in decisions),
            "technical_failures": sum("failure_type" in a for a in decisions),
            "new_retained": sum(a["retained"] for a in decisions),
            "repair_total_seconds": sum(a["elapsed_ns"] for a in decisions) / 1e9}
    write_new(out / "rq2-metrics.json", {"scope": MODE, "arms": metrics, "formal": None,
        "s0_s1": "NOT_RUN_IN_REPAIR_REPLAY", "model_load_seconds": model_load_seconds,
        "wall_seconds": time.perf_counter() - started, "memory": memory.record})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out), "scope": MODE})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
