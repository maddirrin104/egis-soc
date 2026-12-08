"""Train on sealed Dataset D; evaluate separately on the exposed weak diagnostic."""

import argparse
from collections import Counter
from dataclasses import replace
from importlib.metadata import version
import json
from pathlib import Path
import time

from dataset_d_complete import ADMISSION, BASE, DATASET, ROOT
from dataset_v2_full_evaluate import score
from egis_soc.dataset_d import LABELS
from egis_soc.offline_v6 import V6Config, V6Verifier, sha
from egis_soc.operational_quality import classification
from egis_soc.operational_runtime import load_source, make_request
from egis_soc.pds01.development_candidate_v6 import BoundSemantic, DevelopmentCandidate
from egis_soc.pds01.semantic_verifier_v1 import SemanticVerdict, representation
from operational_component_validation import verify_files
from operational_readiness import file_pins, private_folder, write_new
from phase4_development_replay import check_development_custody

CASES = BASE / "dataset-v2-new-development-20261204-01"
CASE_PIN = "64d2718953559b7e9d1250c9167092e13d4a5085cc3c63d91157e63e7b8aab2e"
D_PIN = "6878bbbc537f7da02b0fe4d1004497d6b10cc7e2bedce3789206c2432aa0b069"
ADMISSION_PIN = "36d0411ebb1540a6fa9ea811507d2f2ebae9cab02cfd9cc4380976e5ab66d83f"
SEED = 31
HEAD_PER_CLASS = 40


def read(path):
    return json.loads(path.read_bytes())


def verify_archive(folder, pin):
    if sha(folder / "manifest.json") != pin:
        raise ValueError("UNEXPECTED_MANIFEST")
    return verify_files(folder)


def admitted_rows():
    verify_archive(ADMISSION, ADMISSION_PIN)
    verify_archive(DATASET, D_PIN)
    manifest = read(DATASET / "train-manifest.json")
    qa = read(DATASET / "quality-review.json")
    authority = read(ADMISSION / "owner-decision.json")
    if (manifest["partition"] != "train" or manifest["evaluation_gold"] is not False
            or manifest["actual_owner_protocol_decision_sha256"] != sha(ADMISSION / "owner-decision.json")
            or not authority["training"]["fixed_schedule_exploratory_without_validation"]
            or not qa["eligible_for_fixed_schedule_exploratory_training"]
            or qa["errors"] or qa["single_label_templates"]
            or qa["excluded_historical_and_review_evidence_overlap"]):
        raise PermissionError("D_TRAINING_AUTHORITY_OR_QA_FAILED")
    rows = [json.loads(line) for line in (DATASET / "pairs.jsonl").read_bytes().splitlines()]
    if (len(rows) != manifest["pairs"] or len({r["pair_id"] for r in rows}) != len(rows)
            or {r["label"] for r in rows} != set(LABELS)):
        raise ValueError("D_POPULATION_DRIFT")
    for row in rows:
        if (row["partition"] != "train" or row["parent_partition"] != "train"
                or row["evaluation_gold"] is not False or row["annotation_source"] != "RULE_DERIVED"
                or row["lineage_component"] != "DEVELOPMENT_UNRESOLVED_ALL"
                or row["review_status"] != "AUTHORIZED_TRAINING_INPUT"):
            raise ValueError("D_ROLE_OR_PROVENANCE_FAILED")
    return rows


def text_input(row):
    return f"Claim: {row['claim']}\nEvidence:\n{row['premise']}"


def head_rows(rows):
    from egis_soc.dataset_v2 import sha as digest_bytes

    ordered = sorted(rows, key=lambda row: digest_bytes(f"{SEED}:{row['pair_id']}".encode()))
    return [row for label in LABELS
            for row in [r for r in ordered if r["label"] == label][:HEAD_PER_CLASS]]


def features(backend, rows):
    import torch

    encoded = backend.tokenizer(
        [r["premise"] for r in rows], [r["claim"] for r in rows], truncation=False)
    if max(map(len, encoded["input_ids"])) > backend.spec.context_cap:
        raise ValueError("HEAD_INPUT_OVER_BUDGET_NO_TRUNCATION")
    batch = backend.tokenizer.pad(encoded, return_tensors="pt", padding=True)
    with torch.inference_mode():
        return backend.model.base_model(**batch).last_hidden_state[:, 0, :].numpy()


def models():
    return V6Verifier(V6Config.load(ROOT / "configs/engineering-preview-structured-20261205.json"))


def train(output):
    import joblib
    import numpy as np
    import psutil
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from threadpoolctl import threadpool_limits

    folder = private_folder(output)
    rows = admitted_rows()
    selected = head_rows(rows)
    if len(selected) != HEAD_PER_CLASS * len(LABELS):
        raise ValueError("INSUFFICIENT_ROWS_FOR_FIXED_HEAD_BUDGET")
    verifier = models()
    plan = {
        "version": "fasttrack-d02-development-1", "dataset_manifest_sha256": D_PIN,
        "admission_manifest_sha256": ADMISSION_PIN, "seed": SEED,
        "tfidf": {"ngram_range": [1, 2], "token_pattern": r"(?u)\b\w+\b"},
        "logistic": {"max_iter": 1000, "C": 1.0, "solver": "lbfgs"},
        "model_id": verifier.spec.model_id, "revision": verifier.spec.revision,
        "representation": "frozen_compact_v1", "head_features": "frozen_final_layer_CLS",
        "head_batch": 4, "head_pair_ids": [r["pair_id"] for r in selected],
        "train_class_counts": dict(Counter(r["label"] for r in rows)),
        "head_class_counts": dict(Counter(r["label"] for r in selected)),
        "validation": None, "selection": "NONE_FIXED_PREDECLARED_FIT",
        "dependencies": {n: version(n) for n in ("scikit-learn", "torch", "transformers", "joblib")},
        "producer_sha256": sha(Path(__file__)),
    }
    write_new(folder / "training-plan.json", plan)
    with threadpool_limits(limits=4, user_api="blas"):
        started = time.perf_counter()
        baseline = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b"),
                                 LogisticRegression(max_iter=1000, random_state=SEED))
        baseline.fit([text_input(r) for r in rows], [r["label"] for r in rows])
        baseline_seconds = time.perf_counter() - started
        with (folder / "tfidf-lr.joblib").open("xb") as stream:
            joblib.dump(baseline, stream)
        started = time.perf_counter()
        vectors = []
        for offset in range(0, len(selected), 4):
            vectors.append(features(verifier.backend, selected[offset:offset + 4]))
            if (offset + 4) % 40 == 0:
                print(f"Frozen embeddings: {offset + 4}/{len(selected)}", flush=True)
        head = LogisticRegression(max_iter=1000, random_state=SEED)
        head.fit(np.concatenate(vectors), [r["label"] for r in selected])
        head_seconds = time.perf_counter() - started
        with (folder / "modernbert-cls-lr.joblib").open("xb") as stream:
            joblib.dump(head, stream)
    summary = {"training_rows": len(rows), "head_rows": len(selected),
               "tfidf_fit_seconds": baseline_seconds, "head_feature_and_fit_seconds": head_seconds,
               "peak_worker_wset_bytes": getattr(psutil.Process().memory_info(), "peak_wset", None),
               "validation_metrics": None, "candidate_promoted": False}
    write_new(folder / "training-result.json", summary)
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})
    return summary


def diagnostic(output, training, training_pin):
    import joblib
    import psutil

    folder = private_folder(output)
    if training.resolve().parent != BASE.resolve() or training.is_symlink() or training.is_junction():
        raise PermissionError("TRAINED_ARTIFACT_MUST_BE_IN_PRIVATE_ROOT")
    verify_archive(training, training_pin)
    plan = read(training / "training-plan.json")
    if plan["version"] != "fasttrack-d02-development-1" or plan["dataset_manifest_sha256"] != D_PIN:
        raise ValueError("WRONG_TRAINED_CANDIDATE")
    # Hash label-free inputs now; the reference file is verified/read only after sealing.
    case_manifest = read(CASES / "manifest.json")
    if (sha(CASES / "manifest.json") != CASE_PIN
            or sha(CASES / "label-free-inputs.json") != case_manifest["files_sha256"]["label-free-inputs.json"]):
        raise ValueError("DIAGNOSTIC_INPUT_DRIFT")
    inputs = read(CASES / "label-free-inputs.json")
    train_rows = admitted_rows()
    if ({r["pair_id"] for r in inputs} & {r["pair_id"] for r in train_rows}
            or {eid for r in inputs for eid in r["evidence_ids"]}
            & {eid for r in train_rows for eid in r["evidence_ids"]}):
        raise ValueError("DIAGNOSTIC_OVERLAP")
    verifier = models()
    if (plan["model_id"], plan["revision"]) != (verifier.spec.model_id, verifier.spec.revision):
        raise ValueError("FROZEN_ENCODER_DRIFT")
    baseline = joblib.load(training / "tfidf-lr.joblib")
    head_path = training / "modernbert-cls-lr.joblib"
    head = joblib.load(head_path)
    head_spec = replace(verifier.spec, model_id="fasttrack-d02-modernbert-cls-lr-1")
    hybrid = DevelopmentCandidate(head_spec)
    write_new(folder / "diagnostic-plan.json", {
        "population_manifest_sha256": CASE_PIN, "training_manifest_sha256": training_pin,
        "status": "EXPOSED_WEAK_DIAGNOSTIC_ONLY_NOT_VALIDATION_OR_SELECTION",
        "shared_training_ancestry": True, "exact_pair_id_overlap": 0, "exact_evidence_id_overlap": 0,
        "review_required_in_all_arms": True,
        "input_equivalence": "Same event membership; pretrained/V6 Structured use structured serialization; learned arms use compact."})
    results = []
    for group in sorted({r["source_group"] for r in inputs}):
        data = load_source(group)
        for row in (r for r in inputs if r["source_group"] == group):
            cited = tuple(data.resolve(eid, incident_id=row["incident_id"], tenant_id=row["tenant_id"])
                          for eid in row["evidence_ids"])
            request = make_request(replace(data, events=cited), row["pair_id"], row["claim"], row["evidence_ids"])
            compact = representation(request, "compact")
            if compact.premise != row["premise"]:
                raise ValueError("DIAGNOSTIC_SOURCE_BINDING_DRIFT")
            start = time.perf_counter_ns()
            rule = verifier.candidate.rules.evaluate(request)
            rule_ns = time.perf_counter_ns() - start
            start = time.perf_counter_ns()
            v6 = verifier.evaluate(request)
            v6_ns = time.perf_counter_ns() - start
            start = time.perf_counter_ns()
            tfidf = str(baseline.predict([text_input(row)])[0])
            tfidf_ns = time.perf_counter_ns() - start
            start = time.perf_counter_ns()
            try:
                prob = dict(zip(head.classes_, head.predict_proba(features(verifier.backend, [row]))[0].tolist()))
            except ValueError as error:
                if str(error) != "HEAD_INPUT_OVER_BUDGET_NO_TRUNCATION":
                    raise
                prob = {}
            predicted = str(max(prob, key=prob.__getitem__)) if prob else "insufficient"
            head_ns = time.perf_counter_ns() - start
            semantic = SemanticVerdict(predicted, predicted if prob else None, prob.get(predicted),
                                       not prob, True, "FROZEN_CLS_LR_UNCALIBRATED",
                                       head_spec.model_id, head_spec.revision, head_ns,
                                       {"model_called": bool(prob), "truncated": False}, prob or None)
            start = time.perf_counter_ns()
            merged = hybrid.evaluate(request, BoundSemantic(request, compact, semantic))
            hybrid_ns = head_ns + time.perf_counter_ns() - start
            decisions = (
                ("rules-v6", rule.prediction, rule_ns, not rule.applicable),
                ("pretrained-structured-nli", v6["semantic_only"], v6["semantic"]["latency_ns"], v6["semantic"]["abstained"]),
                ("v6-structured", v6["prediction"], v6_ns, v6["decision"]["semantic_abstained"]),
                ("tfidf-lr", tfidf, tfidf_ns, False),
                ("modernbert-cls-lr", predicted, head_ns, not prob),
                ("modernbert-cls-lr-plus-v6-rules", merged.prediction, hybrid_ns, merged.semantic_abstained),
            )
            results.append({"pair_id": row["pair_id"], "arms": {
                arm: {"prediction": pred, "review_required": True, "latency_ns": ns, "abstained": abstained}
                for arm, pred, ns, abstained in decisions}})
        print(f"Diagnostic source groups: {group}; {len(results)}/{len(inputs)} pairs", flush=True)
    positions = {r["pair_id"]: i for i, r in enumerate(inputs)}
    results.sort(key=lambda r: positions[r["pair_id"]])
    write_new(folder / "predictions.json", results)
    write_new(folder / "prediction-seal.json", {
        "case_manifest_sha256": CASE_PIN, "predictions_sha256": sha(folder / "predictions.json")})
    score(CASES, folder, folder / "metrics.json")
    refs = read(CASES / "cases-with-weak-references.json")
    overall = {}
    for arm in results[0]["arms"]:
        predictions = [r["arms"][arm]["prediction"] for r in results]
        overall[arm] = classification([r["label"] for r in refs], predictions)
    write_new(folder / "metrics-overall.json", overall)
    summary = {
        "pairs": len(results), "source_groups": len({r["source_group"] for r in inputs}),
        "independent_validation_components": 0, "reference_type": "RULE_DERIVED_WEAK_LABEL",
        "peak_worker_wset_bytes": getattr(psutil.Process().memory_info(), "peak_wset", None),
        "arms": {arm: {"review_required": len(results),
                       "abstained": sum(r["arms"][arm]["abstained"] for r in results),
                       "mean_latency_ms": sum(r["arms"][arm]["latency_ns"] for r in results) / len(results) / 1e6}
                 for arm in results[0]["arms"]}, "candidate_promoted": False,
    }
    write_new(folder / "summary.json", summary)
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["train", "diagnostic"])
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--training", type=Path)
    parser.add_argument("--training-manifest-sha256")
    args = parser.parse_args()
    check_development_custody()
    if args.action == "train":
        result = train(args.output)
    else:
        if not args.training or not args.training_manifest_sha256:
            parser.error("diagnostic requires --training and --training-manifest-sha256")
        result = diagnostic(args.output, args.training, args.training_manifest_sha256)
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
