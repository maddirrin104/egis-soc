"""Bounded actual SFT540 arm on the same exposed development population."""
import argparse
from pathlib import Path
import time

from dataset_sprint_diagnostic import CASE_PIN, label_free_inputs, requests
from egis_soc.adapted_hybrid_v2 import load_candidate
from egis_soc.offline_v6 import sha
from egis_soc.pds01.reliability_decision_v2 import DecisionTrace, coverage, failure_trace
from final_reliability import LOCK, references, semantic_trace, verify_plan
from fasttrack_verifier import BASE, read
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from v6_r1_reliability import metrics, verified

TRAINED = BASE / "modernbert-d-budget540-20261204-01"
TRAINED_PIN = "18640f06efcddc02bf9fe920219d4d4bba1906a71d3c99e71e7217148ebf5791"
EXPECTED_CHECKPOINT = "checkpoint-full-epoch-01"
WEIGHTS = "b45422610e0459f3bde0ed464251e5d210a67606fa8ae0470fad18a0b107dcab"


def run(folder):
    import os
    import torch

    if any(os.environ.get(key) != "1" for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")):
        raise ValueError("OFFLINE_MODE_REQUIRED")
    result = read(verified(TRAINED, TRAINED_PIN, "result.json"))
    if result["checkpoint"] != EXPECTED_CHECKPOINT or result["candidate_weights_sha256"] != WEIGHTS:
        raise ValueError("SFT_CHECKPOINT_DRIFT")
    verified(TRAINED, TRAINED_PIN, "frozen-initial-weights-verification.json")
    checkpoint = TRAINED / EXPECTED_CHECKPOINT
    if any(p.is_symlink() or p.is_junction() for p in (checkpoint, *checkpoint.parents)):
        raise PermissionError("LINKED_SFT_ARTIFACT")
    for member in checkpoint.iterdir():
        relative = member.relative_to(TRAINED).as_posix()
        if not member.is_file() or member.is_symlink() or member.is_junction():
            raise PermissionError("LINKED_OR_UNEXPECTED_SFT_ARTIFACT")
        verified(TRAINED, TRAINED_PIN, relative)

    torch.set_num_threads(4)
    start = time.perf_counter()
    _, backend, _ = load_candidate(TRAINED)
    loaded = time.perf_counter() - start
    rows = label_free_inputs()
    ids = [r["pair_id"] for r in rows]
    predictions = []
    for index, (request, rep) in enumerate(requests(rows)):
        start = time.perf_counter_ns()
        try:
            sem = backend.predict(request, rep)
            trace = semantic_trace(sem)
        except (ValueError, RuntimeError, MemoryError):
            sem = None
            trace = failure_trace("SFT_BACKEND_EXCEPTION")
        predictions.append({"pair_id": ids[index], "latency_ns": time.perf_counter_ns() - start,
                            "trace": trace.record, "semantic": sem.record if sem else None})
        if (index + 1) % 25 == 0:
            print(f"SFT actual inference: {index + 1}/{len(ids)}", flush=True)
    path = folder / "predictions.json"
    write_new(path, predictions)
    write_new(folder / "prediction-seal.json", {"predictions": sha(path), "population": CASE_PIN})
    refs = references(ids)
    groups = {"overall": list(range(len(rows)))}
    for field in ("source_group", "lineage_component"):
        groups.update({field + ":" + value: [i for i, row in enumerate(rows) if row[field] == value]
                       for value in sorted({r[field] for r in rows})})
    report = {}
    for name, indices in groups.items():
        labels = [refs[i]["label"] for i in indices]
        traces = [DecisionTrace(**predictions[i]["trace"]) for i in indices]
        scored = metrics(labels, [{"prediction": t.prediction, "abstained": t.historical_abstained is True,
                                  "review_required": t.review_required,
                                  "latency_ns": predictions[i]["latency_ns"]}
                                 for i, t in zip(indices, traces, strict=True)])
        matrix = scored["confusion_matrix"]
        scored.update(accuracy=sum(matrix[i][i] for i in range(3)) / len(labels),
                      supported_to_insufficient=matrix[0][2], contradicted_to_insufficient=matrix[1][2],
                      coverage_v2=coverage(labels, traces))
        scored["coverage_nonabstained"] = scored["coverage_v2"]["historical_non_abstained"]["value"]
        report[name] = scored
    write_new(folder / "metrics.json", report)
    return {"model_load_seconds": loaded, "n": len(rows), "overall": report["overall"]}


def main(output):
    verify_plan()
    folder = private_folder(output)
    write_new(folder / "execution-plan.json", {
        "scope": "EXPOSED_WEAK_MATCHED_DEVELOPMENT_ONLY",
        "population_sha256": CASE_PIN, "companion_lock_sha256": sha(LOCK),
        "head_training_manifest_sha256": TRAINED_PIN, "weights_sha256": WEIGHTS,
        "producer_sha256": sha(Path(__file__)), "representation": "frozen_compact_v1",
        "torch_threads": 4, "automatic_admission": False,
    })
    try:
        with MemoryProbe() as probe:
            outcome = run(folder)
        outcome["resources"] = probe.record
        write_new(folder / "summary.json", outcome)
        print(f"Actual SFT matched rows: {outcome['n']}; F1={outcome['overall']['macro_f1']:.4f}")
    except Exception as error:
        write_new(folder / "failure.json", {"type": type(error).__name__,
                  "reason": str(error) if str(error).isidentifier() else None})
        raise
    finally:
        write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    main(parser.parse_args().output)
