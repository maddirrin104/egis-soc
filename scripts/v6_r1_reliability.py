"""Run V6-R1 only on the already exposed PDS-01 diagnostic population or offline replay."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median, quantiles
import time
from urllib.request import ProxyHandler, build_opener

from dataset_sprint_diagnostic import CASES, CASE_PIN, label_free_inputs, requests
from egis_soc.offline_v6 import V6Config, V6Verifier, run_pipeline
from egis_soc.operational_quality import classification
from egis_soc.operational_runtime import ActualGenerator, load_source
from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256, ACCEPTED_FILE_HASHES
from egis_soc.pds01.development_candidate_v6 import BoundSemantic
from egis_soc.pds01.reliability_candidate_v6_r1 import ARMS, VERSION, ReliabilityCandidate
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, SemanticVerdict
from fasttrack_offline_replay import CONFIG, RejectRedirects, verify_report
from fasttrack_verifier import BASE, read, sha, text_input
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from phase5_delegated_review import PREVIOUS, pinned, require

FIT = PREVIOUS / "expanded-fit"
PIN_FIT = "5f7978e3742706d50b9408fa5a57d9ddcbd7a278f978ea91ce33bc7924ed6d44"
PIN_TRAIN = "bad36ee44544fc1a334765716500fdb2a482bbe6616a76f8fa35c1308b9db706"
FEATURES = BASE / "dataset-sprint-diagnostic-embeddings-20261206-01"
PIN_FEATURES = "d522e02880206f0f69f5b19ac37a0b087212c47e9681d90d7b34df0c9fb18484"
HISTORY = BASE / "dataset-sprint-comparison-20261206-01"
PIN_HISTORY = "38edc6b812c493b9b2762cb8ea8978c327bc087bad1607007005c57b5345f7ba"
PIN_HISTORY_PREDICTIONS = "6fd3c76920826674f462542e41e455564e0a786f68c2c5381930a4d7dd10bda3"
SFT = BASE / "dataset-d-matched-diagnostic-20261204-01"
PIN_SFT = "fef61981d545a54472c0f0e2fb8dc371734ae424d330682f56fe5276b8a085fb"
ARCHIVED = {
    "v6-structured": "historical-v6-structured",
    "D02-120+v6": "cls-120+v6",
    "D02-600+v6": "cls-600+v6",
    "D02-1108+v6": "cls-1108+v6",
    "D02-1108-proof-required": "cls-1108+v6-proof-required",
}


def verified(folder, manifest_sha256, filename):
    manifest = folder / "manifest.json"
    require(sha(manifest) == manifest_sha256, "UNEXPECTED_RUN_MANIFEST")
    path = folder / filename
    require(sha(path) == read(manifest)["files_sha256"][filename], "RUN_PAYLOAD_DRIFT")
    return path


def decision_row(decision, elapsed, archived_encoder):
    return {
        "prediction": decision.prediction, "reason": decision.reason,
        "abstained": decision.semantic_abstained, "review_required": decision.review_required,
        "latency_ns": elapsed + archived_encoder, "measured_head_and_fusion_ns": elapsed,
        "archived_encoder_ns": archived_encoder,
    }


def metrics(references, rows):
    result = classification(references, [item["prediction"] for item in rows])
    # Correlated pairs from a single lineage are not independent samples.
    def remove_pairwise_intervals(record):
        if isinstance(record, dict):
            record.pop("wilson95_pairwise_descriptive", None)
            for nested in record.values():
                remove_pairwise_intervals(nested)

    remove_pairwise_intervals(result)
    result["uncertainty_caveat"] = "Single dependent lineage; no inferential intervals"
    matrix = result["confusion_matrix"]
    result.update(
        contradicted_to_supported=matrix[1][0], insufficient_to_supported=matrix[2][0],
        abstention_n=sum(item["abstained"] for item in rows),
        coverage_nonabstained=1 - sum(item["abstained"] for item in rows) / len(rows),
        review_routed_n=sum(item["review_required"] for item in rows),
        failure_rate=result["failed_predictions"] / len(rows),
    )
    timing = [item["latency_ns"] / 1e6 for item in rows if item.get("latency_ns") is not None]
    result["latency_p50_ms"] = median(timing) if timing else None
    result["latency_p95_ms"] = quantiles(timing, n=100, method="inclusive")[94] if len(timing) > 1 else (
        timing[0] if timing else None)
    measured = [item["measured_head_and_fusion_ns"] / 1e6 for item in rows if "measured_head_and_fusion_ns" in item]
    if measured:
        result["measured_head_and_fusion_p50_ms"] = median(measured)
        result["measured_head_and_fusion_p95_ms"] = (
            quantiles(measured, n=100, method="inclusive")[94] if len(measured) > 1 else measured[0])
    return result


def compare(output):
    folder = private_folder(output)
    # Measure this scoring worker; not comparable to a model/encoder RSS.
    import psutil
    import joblib
    import numpy as np

    planning = verified(FIT, PIN_FIT, "training-plan.json")
    plan = read(planning)
    train_manifest = PREVIOUS / "expanded-train/manifest.json"
    case_rows = label_free_inputs()
    ids = [row["pair_id"] for row in case_rows]
    embed_plan = read(verified(FEATURES, PIN_FEATURES, "plan.json"))
    require(plan["expanded_dataset_manifest_sha256"] == sha(train_manifest) == PIN_TRAIN
            and plan["budget"] == 1134 and plan["validation"] is None
            and embed_plan["pair_ids"] == ids and embed_plan["population_manifest_sha256"] == CASE_PIN
            and embed_plan["labels_read"] is False
            and all(plan[field] == embed_plan[field] for field in ("encoder", "revision", "representation")),
            "D03_DIAGNOSTIC_BINDING_MISMATCH")

    old_payload = verified(HISTORY, PIN_HISTORY, "predictions.json")
    require(sha(old_payload) == PIN_HISTORY_PREDICTIONS, "ARCHIVED_PREDICTION_DRIFT")
    old = read(old_payload)
    sft = read(verified(SFT, PIN_SFT, "predictions.json"))
    old_seal = read(verified(HISTORY, PIN_HISTORY, "prediction-seal.json"))
    sft_seal = read(verified(SFT, PIN_SFT, "prediction-seal.json"))
    require(old_seal["case_manifest_sha256"] == sft_seal["case_manifest_sha256"] == CASE_PIN
            and old_seal["predictions_sha256"] == sha(old_payload)
            and sft_seal["predictions_sha256"] == sha(SFT / "predictions.json")
            and ids == [row["pair_id"] for row in old] == [row["pair_id"] for row in sft],
            "MATCHED_REFERENCE_POPULATION_DRIFT")
    spec = ModelSpec("D03-frozen-cls-lr", plan["revision"], "cached-only", 2048)
    candidate = ReliabilityCandidate(spec)
    write_new(folder / "run-plan.json", {
        "status": "EXPOSED_WEAK_KNOWN_CASE_DIAGNOSTIC_ONLY",
        "protected_test_ood": "NOT_ACCESSED", "fresh_validation": None,
        "selection": "NONE: no promotion from known cases; no thresholds changed",
        "population_manifest_sha256": CASE_PIN, "dataset_manifest_sha256": PIN_TRAIN,
        "fit_manifest_sha256": PIN_FIT, "embedding_manifest_sha256": PIN_FEATURES,
        "archive_comparison_manifest_sha256": PIN_HISTORY, "sft_manifest_sha256": PIN_SFT,
        "producer_sha256": sha(Path(__file__)),
        "r1_source_sha256": sha(Path(__file__).resolve().parents[1] / "src/egis_soc/pds01/reliability_candidate_v6_r1.py"),
        "baseline_sha256": sha(pinned(PREVIOUS, "pre-remediation-baseline-manifest.json")),
        "historical_error_mechanism_sha256": sha(pinned(PREVIOUS, "false-support-mechanisms.json")),
        "remediation_backlog_sha256": sha(pinned(PREVIOUS, "remediation-backlog.json")),
        "representation": plan["representation"], "encoder": plan["encoder"], "revision": plan["revision"],
        "ablations": {name: sorted(features) for name, features in ARMS.items()},
        "latency": "Archived encoder forward + new head/verifier; cached-only worker working set recorded separately",
    })

    head = joblib.load(verified(FIT, PIN_FIT, "modernbert-cls-lr.joblib"))
    tfidf = joblib.load(verified(FIT, PIN_FIT, "tfidf-lr.joblib"))
    vectors = np.load(verified(FEATURES, PIN_FEATURES, "vectors.npy"), allow_pickle=False)
    traces = read(verified(FEATURES, PIN_FEATURES, "feature-traces.json"))
    enc_timing = read(verified(FEATURES, PIN_FEATURES, "resources.json"))
    require(len(vectors) == len(traces) == len(enc_timing["latency_ns"]) == len(ids)
            and vectors.ndim == 2 and vectors.shape[1] == head.n_features_in_,
            "FEATURES_LENGTH_OR_DIMENSION_DRIFT")

    results, prepared = [], []
    for index, (req, compact) in enumerate(requests(case_rows)):
        started = time.perf_counter_ns()
        available = traces[index]["available"]
        probs = (dict(zip(head.classes_, head.predict_proba(vectors[index:index + 1])[0].tolist(), strict=True))
                 if available else {})
        require(not probs or all(np.isfinite(p) for p in probs.values()), "NONFINITE_CLASSIFIER_SCORES")
        prediction = str(max(probs, key=probs.__getitem__)) if probs else "insufficient"
        head_ns = time.perf_counter_ns() - started
        encoder_ns = enc_timing["latency_ns"][index]
        sem = SemanticVerdict(prediction, prediction if probs else None, probs.get(prediction), not probs, True,
                              "FROZEN_CLS_LR_UNCALIBRATED", spec.model_id, spec.revision, head_ns + encoder_ns,
                              {"model_called": bool(probs), "truncated": False}, probs or None)
        bound = BoundSemantic(req, compact, sem)
        started = time.perf_counter_ns()
        baseline = candidate.base.evaluate(req, bound)
        baseline_ns = time.perf_counter_ns() - started
        arms = {name: old[index]["arms"][source] for name, source in ARCHIVED.items()}
        sft_row = sft[index]["arms"]["expanded-D-budget540"]
        arms["sft-540"] = {**sft_row, "abstained": sft_row["semantic"]["abstained"],
                           "latency_ns": sft_row["semantic"]["latency_ns"]}
        started = time.perf_counter_ns()
        lexical = str(tfidf.predict([text_input(case_rows[index])])[0])
        lexical_ns = time.perf_counter_ns() - started
        arms["D03-tfidf-lr"] = {"prediction": lexical, "abstained": False, "review_required": True,
                                 "latency_ns": lexical_ns}
        arms["D03+v6-unchanged"] = decision_row(baseline, head_ns + baseline_ns, encoder_ns)
        prepared.append((req, bound, head_ns, encoder_ns))
        results.append({"pair_id": ids[index], "arms": arms, "d03_semantic": sem.record})

    baseline_path = folder / "pre-remediation-predictions.json"
    write_new(baseline_path, results)
    write_new(folder / "pre-remediation-seal.json", {
        "predictions_sha256": sha(baseline_path), "plan_sha256": sha(folder / "run-plan.json")})
    for result, (req, bound, head_ns, encoder_ns) in zip(results, prepared, strict=True):
        for arm in ARMS:
            started = time.perf_counter_ns()
            decision = candidate.evaluate(req, bound, arm=arm)
            result["arms"]["R1-" + arm] = decision_row(decision, head_ns + time.perf_counter_ns() - started,
                                                        encoder_ns)
    predictions = folder / "predictions.json"
    write_new(predictions, results)
    write_new(folder / "prediction-seal.json", {"predictions_sha256": sha(predictions),
              "population_manifest_sha256": CASE_PIN, "pre_remediation_predictions_sha256": sha(baseline_path)})

    refs = read(verified(CASES, CASE_PIN, "cases-with-weak-references.json"))
    require([r["pair_id"] for r in refs] == ids, "INCOMPATIBLE_REFERENCES")
    strata = {"overall": list(range(len(refs)))}
    for field in ("source_group", "lineage_component", "kind", "format"):
        for value in sorted({row[field] for row in case_rows}):
            strata[f"{field}:{value}"] = [i for i, row in enumerate(case_rows) if row[field] == value]
    report = {
        stratum: {arm: metrics([refs[i]["label"] for i in indices], [results[i]["arms"][arm] for i in indices])
                  for arm in results[0]["arms"]} for stratum, indices in strata.items()
    }
    write_new(folder / "metrics.json", report)
    write_new(folder / "resources.json", {
        "cached_scoring_worker_peak_wset_bytes": psutil.Process().memory_info().peak_wset,
        "archived_encoder_peak_wset_bytes": enc_timing["peak_worker_wset_bytes"],
        "not_end_to_end_model_ram": True,
    })
    changed = []
    for ref, result in zip(refs, results, strict=True):
        before, after = (result["arms"][name] for name in ("D03+v6-unchanged", "R1-combined"))
        if before["prediction"] != after["prediction"] or (
                ref["label"] != "supported" and before["prediction"] == "supported"):
            changed.append({"pair_id": ref["pair_id"], "kind": ref["kind"], "reference": ref["label"],
                            "before": before["prediction"], "after": after["prediction"], "reason": after["reason"]})
    write_new(folder / "false-support-deltas.json", {
        "status": "WEAK_REFERENCES_EXPOSED_ONLY", "case_transitions": changed,
        "counts_by_kind_before": dict(Counter(row["kind"] for row in changed
                                      if row["reference"] != "supported" and row["before"] == "supported")),
        "counts_by_kind_after": dict(Counter(row["kind"] for row in changed
                                     if row["reference"] != "supported" and row["after"] == "supported")),
    })
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})
    return {key: {field: value[field] for field in ("macro_f1", "false_support", "coverage_nonabstained")}
            for key, value in report["overall"].items()}


def replay(output, group):
    folder = private_folder(output)
    config = V6Config.load(CONFIG)
    write_new(folder / "run-plan.json", {"candidate": VERSION, "source_group": group,
              "role": "EXPOSED_OFFLINE_KNOWN_CASE_NOT_GOLD", "frozen_base_config_sha256": config.sha256,
              "engine": "V6 Structured pretrained backend with R1 verifier; not the D03 CLS/LR ablation head",
              "live_siem": False, "protected_data_access": False})
    try:
        with MemoryProbe() as probe:
            data = load_source(group)
            require(data.source_dataset == "PDS-01" and data.manifest_sha256 == ACCEPTANCE_SHA256,
                    "PDS01_ACCEPTANCE_REQUIRED")
            generator = ActualGenerator()
            generator._opener = build_opener(ProxyHandler({}), RejectRedirects())
            started = time.perf_counter()
            verifier = V6Verifier(config)
            model_load_seconds = time.perf_counter() - started
            # Inject into the opt-in local run only, preserving the normal frozen entry point.
            verifier.candidate = ReliabilityCandidate(verifier.spec)
            report = run_pipeline(data, config, generator=generator, verifier=verifier)
            calls = verify_report(report, data)
        require(report["generation_diagnostics"]["model_called"], "GENERATION_NOT_EXECUTED")
        report["effective_development_candidate"] = VERSION
        write_new(folder / "report.json", report)
        summary = {"status": "PIPELINE_REPLAY_PASSED_NOT_MODEL_ACCEPTANCE", "candidate": VERSION,
                   "source_group": group, "accepted_events": len(data.events), "retrieved_events": len(report["evidence"]),
                   "citation_isolation_passed": True, "original_provenance_preserved": True,
                   "actual_semantic_calls": calls, "qwen_model_called": True,
                   "claims_by_prediction": dict(Counter(c["prediction"] for c in report["claims"])),
                   "repair_rechecks": len(report["repair_history"]),
                   "repairs_accepted_with_review": sum(r["included_in_draft"] for r in report["repair_history"]),
                   "omissions_before": len(report["omissions_before"]), "omissions_after": len(report["omissions_after"]),
                   "review_status": report["review_status"], "human_reference_metrics": report["human_reference_metrics"],
                   "model_load_seconds": model_load_seconds, "stage_seconds": report["stage_seconds"],
                   "pipeline_total_seconds": report["total_seconds"], "resource": probe.record}
        write_new(folder / "summary.json", summary)
        return summary
    except Exception as error:
        write_new(folder / "failure.json", {"status": "FAILED", "exception": type(error).__name__,
                  "reason": str(error) if str(error).replace("_", "").isalnum() else None})
        raise
    finally:
        write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["compare", "replay"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", choices=sorted(ACCEPTED_FILE_HASHES))
    args = parser.parse_args()
    if args.action == "replay" and not args.source:
        parser.error("--source is required for replay")
    print(json.dumps(compare(args.output) if args.action == "compare" else replay(args.output, args.source),
                     allow_nan=False))
