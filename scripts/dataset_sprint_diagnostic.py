"""Matched development diagnostics on the already exposed PDS weak population."""
import argparse
from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time

from fasttrack_verifier import (
    BASE, CASE_PIN, CASES, D_PIN, admitted_rows, features, models, read, sha,
    verify_archive,
)
from egis_soc.operational_quality import classification
from egis_soc.operational_runtime import load_source, make_request
from egis_soc.pds01.development_candidate_v6 import BoundSemantic, DevelopmentCandidate
from egis_soc.pds01.semantic_verifier_v1 import SemanticVerdict, representation
from operational_readiness import file_pins, private_folder, write_new

HISTORICAL = BASE / "fasttrack-d02-diagnostic-20261206-01"
HISTORICAL_PIN = "98431c10b6d39e13880247ff0e8069ebd0fadfe7151da4fe1bafdea1ba52301a"
HISTORICAL_HYBRID = "modernbert-cls-lr-plus-v6-rules"


def label_free_inputs():
    manifest = CASES / "manifest.json"
    path = CASES / "label-free-inputs.json"
    if sha(manifest) != CASE_PIN or sha(path) != read(manifest)["files_sha256"][path.name]:
        raise ValueError("DIAGNOSTIC_INPUT_DRIFT")
    rows = read(path)
    if (len(rows) != 150 or len({row["pair_id"] for row in rows}) != len(rows)
            or any("label" in row or "reference_proof" in row for row in rows)
            or {row["lineage_component"] for row in rows} != {"PDS01_ALL"}):
        raise ValueError("WRONG_EXPOSED_POPULATION")
    return rows


def requests(rows):
    current_group = None
    for row in rows:
        group = row["source_group"]
        if group != current_group:
            data = load_source(group)
            current_group = group
        events = tuple(data.resolve(eid, incident_id=row["incident_id"], tenant_id=row["tenant_id"])
                       for eid in row["evidence_ids"])
        request = make_request(replace(data, events=events), row["pair_id"], row["claim"], row["evidence_ids"])
        compact = representation(request, "compact")
        if compact.premise != row["premise"]:
            raise ValueError("SOURCE_BINDING_DRIFT")
        yield request, compact


def extract(output):
    import numpy as np
    import psutil

    folder = private_folder(output)
    rows = label_free_inputs()
    verifier = models()
    write_new(folder / "plan.json", {
        "population_manifest_sha256": CASE_PIN, "encoder": verifier.spec.model_id,
        "revision": verifier.spec.revision, "representation": "frozen_compact_v1",
        "producer_sha256": sha(Path(__file__)), "pair_ids": [row["pair_id"] for row in rows],
        "purpose": "EXPOSED_DIAGNOSTIC_ONLY", "labels_read": False,
    })
    vectors, times, traces = [], [], []
    for row, (request, _) in zip(rows, requests(rows), strict=True):
        started = time.perf_counter_ns()
        # Fail closed when an input exceeds the frozen no-truncation budget.
        try:
            vector = features(verifier.backend, [row])[0]
        except ValueError as error:
            if str(error) != "HEAD_INPUT_OVER_BUDGET_NO_TRUNCATION":
                raise
            vector = np.zeros(verifier.backend.model.config.hidden_size, dtype=np.float32)
            available = False
        else:
            available = bool(np.isfinite(vector).all())
            if not available:
                vector = np.zeros_like(vector)
        times.append(time.perf_counter_ns() - started)
        vectors.append(vector)
        rule = verifier.candidate.rules.evaluate(request)
        traces.append({
            "available": available, "rule_applicable": rule.applicable,
            "rule_prediction": rule.prediction, "extraction_status": rule.extraction.status,
            "evidence_count": len(row["evidence_ids"]),
        })
        if len(vectors) % 30 == 0:
            print(f"Matched diagnostic features: {len(vectors)}/{len(rows)}", flush=True)
    with (folder / "vectors.npy").open("xb") as stream:
        np.save(stream, np.stack(vectors), allow_pickle=False)
    write_new(folder / "feature-traces.json", traces)
    write_new(folder / "resources.json", {
        "latency_ns": times, "peak_worker_wset_bytes": psutil.Process().memory_info().peak_wset})
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})


def proof_required(decision, elapsed_ns):
    # This optional arm is a policy ablation, not a calibrated or production gate.
    unsupported_semantic = (decision.prediction == "supported"
                            and decision.reason == "UNPROVEN_SEMANTIC_HYPOTHESIS_REVIEW_ONLY")
    return {
        "prediction": "insufficient" if unsupported_semantic else decision.prediction,
        "abstained": unsupported_semantic or decision.semantic_abstained,
        "review_required": True, "latency_ns": elapsed_ns,
        "reason": "SEMANTIC_SUPPORT_WITHOUT_TYPED_PROOF" if unsupported_semantic else decision.reason,
    }


def audit(train, diagnostic):
    from sklearn.feature_extraction.text import HashingVectorizer

    def normalize(text):
        return " ".join(text.casefold().split())

    def payload(row):
        return (normalize(row["claim"]), normalize(row["premise"]))

    def train_overlap(field):
        return len({value for row in train for value in field(row)}
                   & {value for row in diagnostic for value in field(row)})

    # Constant, unfitted character n-gram transform; audit only, not classifier input.
    vectorizer = HashingVectorizer(analyzer="char", ngram_range=(3, 4), binary=True,
                                   alternate_sign=False, n_features=2**18)
    train_texts = ["\n".join(payload(row)) for row in train]
    diag_texts = ["\n".join(payload(row)) for row in diagnostic]
    similarities = (vectorizer.transform(diag_texts) @ vectorizer.transform(train_texts).T).toarray()
    result = {
        "exact_pair_id_overlap": train_overlap(lambda row: [row["pair_id"]]),
        "exact_evidence_id_overlap": train_overlap(lambda row: row["evidence_ids"]),
        "exact_normalized_input_overlap": train_overlap(lambda row: [payload(row)]),
        "exact_normalized_claim_overlap": train_overlap(lambda row: [normalize(row["claim"])]),
        "near_duplicate_screen": {
            "metric": "binary_hashed_character_3_4gram_cosine",
            "cutoff": 0.9, "diagnostic_rows_with_train_neighbor": int((similarities.max(axis=1) >= 0.9).sum()),
            "max_similarity": float(similarities.max()), "meaning": "mechanical proxy, not adjudication",
        },
        "lineage": {"train": "DEVELOPMENT_UNRESOLVED_ALL", "diagnostic": "PDS01_ALL",
                    "edge": "shared_PDS_provenance", "independent_diagnostic_components": 0},
        "formal_test_ood": "SEALED_NOT_OPENED_OR_SCORED",
    }
    if result["exact_pair_id_overlap"] or result["exact_evidence_id_overlap"]:
        raise ValueError("TRACKED_TRAIN_DIAGNOSTIC_ID_OVERLAP")
    return result


def verify_private_input(folder, pin):
    if folder.resolve().parent != BASE.resolve() or folder.is_symlink() or folder.is_junction():
        raise ValueError("PRIVATE_DIRECT_CHILD_REQUIRED")
    verify_archive(folder, pin)


def compare(output, training, training_pin, embedding_dir, embedding_pin):
    import joblib
    import numpy as np
    from egis_soc.operational_runtime import ROOT
    from egis_soc.pds01.semantic_verifier_v1 import ModelSpec

    folder = private_folder(output)
    verify_private_input(training, training_pin)
    verify_private_input(embedding_dir, embedding_pin)
    verify_archive(HISTORICAL, HISTORICAL_PIN)
    rows = label_free_inputs()
    train_plan = read(training / "training-plan.json")
    embedding_plan = read(embedding_dir / "plan.json")
    if (train_plan["dataset_manifest_sha256"] != D_PIN
            or train_plan["version"] != "dataset-sprint-d02-fixed-cls-v1"
            or embedding_plan["producer_sha256"] != sha(Path(__file__))
            or embedding_plan["population_manifest_sha256"] != CASE_PIN
            or embedding_plan["pair_ids"] != [row["pair_id"] for row in rows]
            or (embedding_plan["encoder"], embedding_plan["revision"], embedding_plan["representation"])
            != (train_plan["encoder"], train_plan["revision"], train_plan["representation"])):
        raise ValueError("INCOMPATIBLE_FIT_AND_DIAGNOSTIC_EMBEDDINGS")

    vectors = np.load(embedding_dir / "vectors.npy", allow_pickle=False)
    traces = read(embedding_dir / "feature-traces.json")
    feature_latency = read(embedding_dir / "resources.json")["latency_ns"]
    historical = read(HISTORICAL / "predictions.json")
    if [prediction["pair_id"] for prediction in historical] != [row["pair_id"] for row in rows]:
        raise ValueError("HISTORICAL_ORDER_DRIFT")

    write_new(folder / "split-lineage-audit.json", audit(admitted_rows(), rows))
    write_new(folder / "diagnostic-plan.json", {
        "population_manifest_sha256": CASE_PIN, "training_manifest_sha256": training_pin,
        "historical_manifest_sha256": HISTORICAL_PIN, "diagnostic_embeddings_manifest_sha256": embedding_pin,
        "status": "EXPOSED_WEAK_DIAGNOSTICS_ONLY", "candidate_selection": False,
        "proof_required_policy": "Downgrade only unproven semantic S to I/review; keep typed verdicts",
        "same_event_membership": True, "structured_vs_compact_serialization_differs": True,
        "reused_historical_arms": list(historical[0]["arms"]),
    })
    lock = read(ROOT / "experiments/phase4_v5_candidate_lock_20261203.json")["models"]["modernbert"]
    spec = ModelSpec("dataset-sprint-cls-lr-v1", train_plan["revision"], lock["path"], 2048)
    candidate = DevelopmentCandidate(spec)
    heads = {budget: joblib.load(training / f"modernbert-cls-lr-{budget}.joblib")
             for budget in train_plan["budgets"]}
    results = []
    for index, ((request, compact), history) in enumerate(zip(requests(rows), historical, strict=True)):
        arms = {f"historical-{arm}": result for arm, result in history["arms"].items()}
        for budget, head in heads.items():
            started = time.perf_counter_ns()
            probs = (dict(zip(head.classes_, head.predict_proba(vectors[index:index + 1])[0].tolist(), strict=True))
                     if traces[index]["available"] else {})
            pred = str(max(probs, key=probs.__getitem__)) if probs else "insufficient"
            head_ns = time.perf_counter_ns() - started + feature_latency[index]
            verdict = SemanticVerdict(pred, pred if probs else None, probs.get(pred), not probs, True,
                                      "FROZEN_CLS_LR_UNCALIBRATED", spec.model_id, spec.revision, head_ns,
                                      {"model_called": bool(probs), "truncated": False}, probs or None)
            started = time.perf_counter_ns()
            decision = candidate.evaluate(request, BoundSemantic(request, compact, verdict))
            hybrid_ns = time.perf_counter_ns() - started + head_ns
            prefix = f"cls-{budget}"
            arms[prefix] = {"prediction": pred, "abstained": not probs, "review_required": True,
                            "latency_ns": head_ns}
            arms[f"{prefix}+v6"] = {
                "prediction": decision.prediction, "abstained": decision.semantic_abstained,
                "review_required": True, "latency_ns": hybrid_ns, "reason": decision.reason}
            if budget == max(heads):
                started = time.perf_counter_ns()
                gated = proof_required(decision, hybrid_ns)
                gated["latency_ns"] += time.perf_counter_ns() - started
                arms[f"{prefix}+v6-proof-required"] = gated
        results.append({"pair_id": history["pair_id"], "arms": arms})
    predictions = folder / "predictions.json"
    write_new(predictions, results)
    write_new(folder / "prediction-seal.json", {
        "case_manifest_sha256": CASE_PIN, "predictions_sha256": sha(predictions)})
    evaluate(folder, results, traces)


def evaluate(folder, results, traces):
    from statistics import median, quantiles

    verify_archive(CASES, CASE_PIN)
    refs = read(CASES / "cases-with-weak-references.json")
    if [row["pair_id"] for row in refs] != [row["pair_id"] for row in results]:
        raise ValueError("REFERENCES_DO_NOT_MATCH_SEALED_POPULATION")
    all_indices = range(len(refs))
    strata = {"overall": list(all_indices)}
    for field in ("source_group", "kind", "format"):
        for category in sorted({row[field] for row in refs}):
            strata[f"{field}:{category}"] = [i for i in all_indices if refs[i][field] == category]
    strata["multi_evidence"] = [i for i in all_indices if traces[i]["evidence_count"] > 1]
    strata["missing_endpoint_I"] = [
        i for i in all_indices if refs[i]["label"] == "insufficient"
        and refs[i]["kind"] == "temporal_order_or_missing_endpoint"]
    all_metrics = {}
    for stratum, indices in strata.items():
        metrics = {}
        labels = [refs[i]["label"] for i in indices]
        for arm in results[0]["arms"]:
            decisions = [results[i]["arms"][arm] for i in indices]
            metric = classification(labels, [item["prediction"] for item in decisions])
            metric["abstention_n"] = sum(item["abstained"] for item in decisions)
            metric["coverage_nonabstained"] = 1 - metric["abstention_n"] / len(indices)
            metric["review_routed_n"] = sum(item["review_required"] for item in decisions)
            latencies = [item["latency_ns"] / 1e6 for item in decisions]
            metric["median_latency_ms"] = median(latencies)
            metric["p95_latency_ms"] = quantiles(latencies, n=100, method="inclusive")[94]
            metrics[arm] = metric
        all_metrics[stratum] = metrics
    write_new(folder / "metrics.json", all_metrics)

    old_key = f"historical-{HISTORICAL_HYBRID}"
    failures = []
    for index, row in enumerate(refs):
        old_result = results[index]["arms"][old_key]
        if row["label"] != "supported" and old_result["prediction"] == "supported":
            failures.append({
                "pair_id": row["pair_id"], "reference": row["label"],
                "kind": row["kind"], "format": row["format"], "source_group": row["source_group"],
                "source_observation_proof_fields": sorted(row["reference_proof"]),
                "rule": traces[index],
                "new_full_hybrid": results[index]["arms"]["cls-1108+v6"]["prediction"],
                "proof_required_hybrid": results[index]["arms"]["cls-1108+v6-proof-required"]["prediction"],
            })
    write_new(folder / "false-support.json", {
        "status": "EXPOSED_MECHANISM_DIAGNOSTIC_WEAK_REFERENCES_NOT_HUMAN_ADJUDICATION",
        "historical_errors": failures, "counts": dict(Counter(row["reference"] for row in failures)),
        "causality_limits": ["No natural causal-outcome cohort", "No token truncation in compact head",
                             "Rule applicability is observed; label noise and feature shortcuts are hypotheses"],
    })
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})


if __name__ == "__main__":
    from phase4_development_replay import check_development_custody

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["extract", "compare"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--training", type=Path)
    parser.add_argument("--training-pin")
    parser.add_argument("--embeddings", type=Path)
    parser.add_argument("--embeddings-pin")
    args = parser.parse_args()
    check_development_custody()
    if args.action == "extract":
        extract(args.output)
    else:
        if not all((args.training, args.training_pin, args.embeddings, args.embeddings_pin)):
            parser.error("compare requires private training and embeddings folders and manifest pins")
        compare(args.output, args.training, args.training_pin, args.embeddings, args.embeddings_pin)
