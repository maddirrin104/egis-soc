"""Final-sprint local development receipts; no live SIEM or protected data."""
import argparse
from collections import Counter
import json
from pathlib import Path
import time
from urllib.request import ProxyHandler, build_opener

from dataset_sprint_diagnostic import CASES, CASE_PIN, label_free_inputs, requests
from egis_soc.offline_v6 import V6Config, run_pipeline, sha
from egis_soc.operational_runtime import ActualGenerator, ROOT, load_source
from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256, ACCEPTED_FILE_HASHES
from egis_soc.pds01.d03_review_runtime import BASE_CONFIG, LEXICAL, MODES, ReviewVerifier, pinned_estimator
from egis_soc.pds01.development_candidate_v6 import BoundSemantic, structured_representation
from egis_soc.pds01.reliability_candidate_v6_r1 import ReliabilityCandidate
from egis_soc.pds01.reliability_decision_v2 import (
    DecisionTrace, coverage, failure_trace, trace_decision,
)
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, SemanticVerdict
from fasttrack_offline_replay import RejectRedirects, verify_report
from fasttrack_verifier import BASE, read, text_input
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from v6_r1_reliability import FEATURES, PIN_FEATURES, metrics, verified

PLAN = ROOT / "configs/final-reliability-development-v1.json"
LOCK = ROOT / "experiments/final-reliability-development-lock-v1.json"
HISTORICAL = BASE / "v6-r1-exposed-150-20261206-01"
HISTORICAL_PIN = "d0b09bbea92427f7721cc78594eb179fda4d5226cd1a2ae1bee7bbed2ee733fd"
SOURCES = (
    "configs/final-reliability-development-v1.json",
    "configs/engineering-preview-structured-20261205.json",
    "src/egis_soc/pds01/reliability_decision_v2.py",
    "src/egis_soc/pds01/reliability_candidate_v6_r1.py",
    "src/egis_soc/pds01/d03_review_runtime.py",
    "src/egis_soc/pds01/semantic_verifier_v1.py",
    "src/egis_soc/offline_v6.py",
    "src/egis_soc/operational_runtime.py",
    "scripts/final_reliability.py",
)


def verify_plan():
    pins = read(LOCK)
    if set(pins) != set(SOURCES):
        raise ValueError("SPRINT_LOCK_MEMBERS_DRIFT")
    for name, expected in pins.items():
        path = ROOT / name
        if path.is_symlink() or path.is_junction() or sha(path) != expected:
            raise ValueError("SPRINT_LOCK_DRIFT")
    return read(PLAN)


def references(ids):
    rows = read(verified(CASES, CASE_PIN, "cases-with-weak-references.json"))
    if [r["pair_id"] for r in rows] != ids:
        raise ValueError("REFERENCE_ORDER_DRIFT")
    return rows


def audit(folder):
    archive = verified(HISTORICAL, HISTORICAL_PIN, "predictions.json")
    seal = read(verified(HISTORICAL, HISTORICAL_PIN, "prediction-seal.json"))
    rows, old = label_free_inputs(), read(archive)
    ids = [r["pair_id"] for r in rows]
    if ([r["pair_id"] for r in old] != ids or seal["population_manifest_sha256"] != CASE_PIN
            or seal["predictions_sha256"] != sha(archive)):
        raise ValueError("HISTORICAL_POPULATION_DRIFT")
    spec = ModelSpec("D03-frozen-cls-lr", old[0]["d03_semantic"]["revision"], "cached-only", 2048)
    r1 = ReliabilityCandidate(spec)
    records, deltas = [], []
    for item, (request, compact) in zip(old, requests(rows), strict=True):
        sem = SemanticVerdict(**item["d03_semantic"])
        bound = BoundSemantic(request, compact, sem)
        traces = {}
        for arm, candidate in (("D03+v6-unchanged", r1.base), ("R1-combined", r1)):
            decision = candidate.evaluate(request, bound)
            legacy = item["arms"][arm]
            if ((decision.prediction, decision.reason, decision.semantic_abstained, decision.review_required) !=
                    (legacy["prediction"], legacy["reason"], legacy["abstained"], legacy["review_required"])):
                raise ValueError("RECONSTRUCTED_ARCHIVE_DECISION_DRIFT")
            traces[arm] = trace_decision(decision, sem).record
        records.append({"pair_id": item["pair_id"], "arms": traces})
    write_new(folder / "reconstructed-traces.json", records)
    refs = references(ids)
    for ref, record in zip(refs, records, strict=True):
        trace = record["arms"]["R1-combined"]
        if ref["label"] != "insufficient" and trace["prediction"] == "insufficient":
            deltas.append({"pair_id": ref["pair_id"], "reference": ref["label"], "kind": ref["kind"],
                           "reason": trace["reason"], "disposition": trace["disposition"],
                           "rule_reason": trace["baseline_rule"]["reason"],
                           "weak_reference_unchanged": True})
    result = {}
    for arm in records[0]["arms"]:
        traces = [DecisionTrace(**r["arms"][arm]) for r in records]
        result[arm] = coverage([r["label"] for r in refs], traces)
        result[arm]["reasons_of_reference_i_predictions"] = dict(Counter(
            t.reason for r, t in zip(refs, traces) if r["label"] == t.prediction == "insufficient"))
        result[arm]["correct_i_counted_as_historical_abstention"] = sum(
            r["label"] == t.prediction == "insufficient" and t.historical_abstained
            for r, t in zip(refs, traces))
    write_new(folder / "sc-to-i-review-index.json", deltas)
    write_new(folder / "coverage.json", result)
    return result


def simple_trace(label, origin):
    return DecisionTrace(label, "INSUFFICIENT" if label == "insufficient" else "DECISIVE",
                         origin, "REVIEW_ONLY_DIAGNOSTIC_ARM", (), False, False)


def semantic_trace(verdict):
    if verdict.abstained:
        return DecisionTrace("insufficient", "ABSTAINED", "none", verdict.reason, (), True, True)
    return simple_trace(verdict.verdict, "semantic_hypothesis")


def rule_trace(rule):
    return DecisionTrace(rule.prediction, "ABSTAINED" if rule.prediction == "insufficient" else "DECISIVE",
                         "none" if rule.prediction == "insufficient" else "deterministic",
                         rule.reason, rule.evidence_ids, rule.prediction == "insufficient", None,
                         baseline_rule=rule.record)


def compare(folder, plan):
    import numpy as np

    rows = label_free_inputs()
    ids = [r["pair_id"] for r in rows]
    embed_plan = read(verified(FEATURES, PIN_FEATURES, "plan.json"))
    if (embed_plan["pair_ids"] != ids or embed_plan["population_manifest_sha256"] != CASE_PIN
            or embed_plan["labels_read"] is not False or embed_plan["representation"] != "frozen_compact_v1"):
        raise ValueError("CACHED_FEATURE_POPULATION_DRIFT")
    vectors = np.load(verified(FEATURES, PIN_FEATURES, "vectors.npy"), allow_pickle=False)
    cached = read(verified(FEATURES, PIN_FEATURES, "feature-traces.json"))
    if len(vectors) != len(cached) or len(cached) != len(ids):
        raise ValueError("CACHED_FEATURE_COUNT_DRIFT")
    output, parity = [], []
    config = V6Config.load(BASE_CONFIG)
    started = time.perf_counter()
    verifier = ReviewVerifier(config, "d03-r2", matched=True)
    model_load = time.perf_counter() - started
    lexical = pinned_estimator("tfidf-lr.joblib", LEXICAL)

    for index, (request, compact) in enumerate(requests(rows)):
        arms, sems = {}, {}
        row = rows[index]

        def record(name, action, *, backend_ns=0):
            start = time.perf_counter_ns()
            try:
                trace = action()
            except PermissionError:
                trace = failure_trace("INVALID_OR_FOREIGN_EVIDENCE", scope=True)
            except (RuntimeError, ValueError, TypeError, OverflowError):
                trace = failure_trace("INFERENCE_OR_FUSION_ERROR")
            arms[name] = {"trace": trace.record,
                          "latency_ns": time.perf_counter_ns() - start + backend_ns}
            return trace

        record("rules-v6", lambda: rule_trace(verifier.candidate.rules.evaluate(request)))
        record("d03-tfidf-lr", lambda: simple_trace(str(lexical.predict([text_input(row)])[0]), "lexical"))
        for view, backend, rep in (
                ("pretrained-compact", verifier.backend, compact),
                ("structured", verifier.backend, structured_representation(request)),
                ("d03", verifier.d03, compact)):
            start = time.perf_counter_ns()
            try:
                if view == "d03":
                    fresh, latency, diagnostics = backend.encode(request, compact)
                    sem = backend.verdict(fresh, latency, diagnostics)
                else:
                    sem = backend.predict(request, rep)
            except (RuntimeError, ValueError, TypeError, MemoryError):
                for name in (("pretrained-compact-nli", "pretrained-compact-v6") if view == "pretrained-compact" else
                             (view + "-v6", view + "-r1", view + "-r2")):
                    record(name, lambda: failure_trace("BACKEND_EXCEPTION"),
                           backend_ns=time.perf_counter_ns() - start)
                continue

            model_ns = time.perf_counter_ns() - start
            sems[view] = sem.record
            if view == "pretrained-compact":
                record("pretrained-compact-nli", lambda: semantic_trace(sem), backend_ns=model_ns)
                record("pretrained-compact-v6",
                       lambda: verifier.fuse(request, rep, sem, "v6"), backend_ns=model_ns)
                continue
            for fusion in ("v6", "r1", "r2"):
                record(view + "-" + fusion, lambda: verifier.fuse(request, rep, sem, fusion),
                       backend_ns=model_ns)
            if view != "d03":
                continue
            cached_sem = backend.verdict(vectors[index:index + 1] if cached[index]["available"] else None,
                                         0, {"model_called": cached[index]["available"], "truncated": False})
            fields = ("prediction", "disposition", "origin", "reason", "evidence_ids",
                      "review_required", "automatic_admissible")
            same_fusion = all(
                all(arms["d03-" + variant]["trace"][key] == getattr(cached_trace, key) for key in fields)
                for variant in ("v6", "r1", "r2")
                for cached_trace in (verifier.fuse(request, compact, cached_sem, variant),))
            score_error = (max(abs(sem.scores[k] - cached_sem.scores[k]) for k in sem.scores)
                           if sem.scores and cached_sem.scores else None)
            parity.append({"pair_id": ids[index],
                           "same_availability_and_label": (sem.abstained, sem.verdict) ==
                           (cached_sem.abstained, cached_sem.verdict),
                           "same_fusion_and_proof_binding": same_fusion,
                           "scores_max_abs_error": score_error,
                           "embedding_max_abs_error": float(np.max(np.abs(fresh - vectors[index])))
                           if fresh is not None and cached[index]["available"] else None})
        output.append({"pair_id": ids[index], "arms": arms, "semantic": sems})
        if (index + 1) % 10 == 0:
            print(f"matched actual inference: {index + 1}/{len(ids)}", flush=True)
    path = folder / "matched-predictions.json"
    write_new(path, output)
    write_new(folder / "prediction-seal.json", {"predictions_sha256": sha(path), "population_sha256": CASE_PIN})
    refs = references(ids)
    strata = {"overall": list(range(len(rows)))}
    for field in ("source_group", "lineage_component"):
        for value in sorted({r[field] for r in rows}):
            strata[field + ":" + value] = [i for i, row in enumerate(rows) if row[field] == value]
    scored = {}
    for name, indices in strata.items():
        labels = [refs[i]["label"] for i in indices]
        scored[name] = {}
        for arm in output[0]["arms"]:
            trace_rows = [output[i]["arms"][arm] for i in indices]
            traces = [DecisionTrace(**r["trace"]) for r in trace_rows]
            report = metrics(labels, [{"prediction": t.prediction, "latency_ns": row["latency_ns"],
                                       "abstained": t.historical_abstained is True,
                                       "review_required": t.review_required}
                                      for row, t in zip(trace_rows, traces, strict=True)])
            matrix = report["confusion_matrix"]
            report.update(accuracy=sum(matrix[i][i] for i in range(3)) / len(labels),
                          supported_to_insufficient=matrix[0][2], contradicted_to_insufficient=matrix[1][2],
                          coverage_v2=coverage(labels, traces))
            report["coverage_nonabstained"] = report["coverage_v2"]["historical_non_abstained"]["value"]
            scored[name][arm] = report
    write_new(folder / "matched-metrics.json", scored)
    tol = plan["parity_max_absolute_score_error"]
    parity_pass = len(parity) == len(ids) and all(
        r["same_availability_and_label"] and r["same_fusion_and_proof_binding"]
        and (r["scores_max_abs_error"] is None or r["scores_max_abs_error"] <= tol) for r in parity)
    write_new(folder / "runtime-parity.json", {"status": "PASS" if parity_pass else "FAIL",
              "absolute_score_tolerance": tol, "rows": parity})
    return {"parity": "PASS" if parity_pass else "FAIL", "matched_pairs": len(ids), "model_load_seconds": model_load,
            "macro_f1": {a: r["macro_f1"] for a, r in scored["overall"].items()}}


def replay(folder, plan, mode, only_groups):
    config = V6Config.load(BASE_CONFIG)
    generator = ActualGenerator()
    generator._opener = build_opener(ProxyHandler({}), RejectRedirects())
    summaries = []
    with MemoryProbe() as cold_probe:
        started = time.perf_counter()
        verifier = ReviewVerifier(config, mode)
        model_load = time.perf_counter() - started
    for group in only_groups or plan["known_case_replay_groups"]:
        data = load_source(group)
        if data.source_dataset != "PDS-01" or data.manifest_sha256 != ACCEPTANCE_SHA256:
            raise PermissionError("PDS01_ACCEPTANCE_REQUIRED")
        with MemoryProbe() as probe:
            report = run_pipeline(data, config, generator=generator, verifier=verifier)
        # The frozen function only recognizes its exact V6Verifier type. Here
        # both concrete backends were constructed locally by this entry point.
        if type(verifier) is not ReviewVerifier or not report["generation_diagnostics"]["model_called"]:
            raise ValueError("ACTUAL_LOCAL_INFERENCE_REQUIRED")
        calls = verify_report({**report, "execution": "ACTUAL_LOCAL_MODELS"}, data)
        attempts = report["claims"] + [r["reverification"] for r in report["repair_history"]]
        if any(set(r["decision_trace"]["evidence_ids"]) - set(r["citation_ids"]) for r in attempts):
            raise PermissionError("PROOF_EVIDENCE_OUTSIDE_CITATION")
        review_proofs = [r for r in report["s3_claims"] if r["decision_trace"]["origin"] == "deterministic"]
        hypotheses = [r for r in report["s3_claims"] if r["decision_trace"]["origin"] == "semantic_hypothesis"]
        report.update(execution="ACTUAL_LOCAL_REVIEW_MODELS", effective_mode=mode,
                      sprint_lock_sha256=sha(LOCK), evidence_proven_pending_review=review_proofs,
                      hypotheses_not_confirmed=hypotheses)
        write_new(folder / (group + "-report.json"), report)
        summary = {"source_group": group, "accepted_events": len(data.events),
                   "retrieved_events": len(report["evidence"]), "actual_qwen_calls": 1,
                   "actual_encoder_calls": calls,
                   "actual_classifier_calls": sum(r["semantic"]["token_diagnostics"].get(
                       "classifier_called", False) for r in attempts),
                   "draft_predictions": dict(Counter(r["prediction"] for r in report["claims"])),
                   "draft_deterministic_proofs_or_refutations": sum(
                       r["decision_trace"]["origin"] == "deterministic" for r in report["claims"]),
                   "hypotheses_not_confirmed": len(hypotheses), "repairs": len(report["repair_history"]),
                   "repairs_kept_pending_review": sum(r["included_in_draft"] for r in report["repair_history"]),
                   "technical_failures": 0, "evidence_scope_and_original_provenance": "PASS",
                   "human_reference_metrics": report["human_reference_metrics"],
                   "review_status": report["review_status"], "stages_seconds": report["stage_seconds"],
                   "pipeline_seconds": report["total_seconds"], "resources": probe.record}
        write_new(folder / (group + "-summary.json"), summary)
        summaries.append(summary)
        print(f"offline replay {group}: {len(attempts)} verifications", flush=True)
    return {"mode": mode, "model_load_seconds": model_load, "cold_load_resources": cold_probe.record,
            "incidents": summaries, "qualification": "KNOWN_CASE_ENGINEERING_ONLY_NOT_MODEL_ACCEPTANCE"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "compare", "replay"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=MODES)
    parser.add_argument("--source", choices=sorted(ACCEPTED_FILE_HASHES), action="append")
    args = parser.parse_args()
    if args.action == "replay" and not args.mode:
        parser.error("replay requires --mode")
    plan = verify_plan()
    folder = private_folder(args.output)
    write_new(folder / "execution-plan.json", {
        "action": args.action, "mode": args.mode, "sources": args.source,
        "config_sha256": sha(PLAN), "source_lock_sha256": sha(LOCK),
        "selection": "NONE", "protected_data": "NOT_ACCESSED", "live_siem": False,
    })
    try:
        if args.action == "audit":
            result = audit(folder)
        elif args.action == "compare":
            with MemoryProbe() as probe:
                result = compare(folder, plan)
            result["resources"] = probe.record
        else:
            result = replay(folder, plan, args.mode, args.source)
        write_new(folder / "summary.json", result)
        print(json.dumps(result, allow_nan=False))
    except Exception as error:
        write_new(folder / "failure.json", {"type": type(error).__name__,
                  "reason": str(error) if str(error).isidentifier() else None})
        raise
    finally:
        write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})


if __name__ == "__main__":
    main()
