"""Measure pinned NLI batch parity under the existing offline worker.

This authored-input probe uses no references or candidate and is not a runtime
acceptance receipt. It does not run generation, retrieval, or the API/UI.
"""
from argparse import ArgumentParser
from dataclasses import asdict
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

import psutil

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, model_digest
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_semantic_first_v1 import nli_label
from egis_soc.homelab_worker_v1 import Limits, supervised
from egis_soc.operational_runtime import ROOT, digest
from operational_readiness import file_pins, private_folder, write_new

PAIRS = (
    ("Record 4 reports a failed sign-in from the console.", "Record 4 describes a failed sign-in."),
    ("At 08:10 UTC an inventory agent wrote its status; at 08:12 UTC it stopped.",
     "The status write happened after the agent stopped."),
    ("The system recorded one DNS lookup; the response and subsequent connection are not in this capture.",
     "The device successfully connected to the address returned by DNS."),
    ("The local telemetry source observed a health-check process start. It identified the parent as scheduler.exe.",
     "The health-check process started with scheduler.exe as its parent."),
)
DIAGNOSTIC_TOLERANCE = 1e-5


def worker(_, phase):
    phase("models")
    before = perf_counter()
    model = Model()
    load = perf_counter() - before
    phase("verification")
    measurements = []
    single_scores = []
    batch_scores = []
    for batch in (1, 4):
        for iteration in range(1, 7):
            inputs = (PAIRS[(iteration - 1) % len(PAIRS)],) if batch == 1 else PAIRS
            wall, cpu = perf_counter(), process_time()
            scores = list(model.scorer.scores(inputs, batch_size=batch))
            wall, cpu = perf_counter() - wall, process_time() - cpu
            if len(scores) != batch or not all(row["model_called"] for row in scores):
                raise ValueError("actual_batch_incomplete")
            (single_scores if batch == 1 else batch_scores).append(scores)
            measurements.append({
                "batch": batch, "iteration": iteration, "actual_model_pairs": len(scores),
                "wall_seconds": wall, "cpu_seconds": cpu,
                "input_tokens": [row["input_tokens"] for row in scores],
                "sampled_worker_rss_bytes": psutil.Process().memory_info().rss,
            })

    deltas = []
    equal_decisions = True
    for i, (single,) in enumerate(single_scores):
        for rows in batch_scores:
            batched = rows[i % len(PAIRS)]
            if single["input_tokens"] != batched["input_tokens"]:
                raise ValueError("batch_changed_token_count")
            deltas.extend(abs(value - batched["scores"][label])
                          for label, value in single["scores"].items())
            equal_decisions &= (nli_label(single["scores"], minimum=.80, margin=.20)
                                == nli_label(batched["scores"], minimum=.80, margin=.20))
    phase("finalize")
    return {"cold_load_seconds": load, "measurements": measurements,
            "max_abs_probability_delta": max(deltas), "diagnostic_tolerance": DIAGNOSTIC_TOLERANCE,
            "decision_parity": equal_decisions,
            "parity_pass": max(deltas) <= DIAGNOSTIC_TOLERANCE and equal_decisions}


def run(out):
    pinned(LOCK, LOCK_PIN)
    lock = ROOT / "experiments/phase4_v5_candidate_lock_20261203.json"
    modern = read(lock)["models"]["modernbert"]
    for name, pin in modern["file_sha256"].items():
        pinned(Path(modern["path"]) / name, pin)
    limits = Limits()
    started = perf_counter()
    result = supervised(worker, None, private_root=out, cancelled=lambda: False, limits=limits)
    elapsed = perf_counter() - started
    rows = result["measurements"]
    latency = {}
    for batch in (1, 4):
        times = [row["wall_seconds"] for row in rows if row["batch"] == batch]
        latency[str(batch)] = {"n": len(times), "median_seconds": median(times), "max_seconds": max(times)}
    write_new(out / "development-profile.json", result | {
        "scope": "AUTHORED_TECHNICAL_PROBE_ONLY_NO_CANDIDATE_CREDIT",
        "inputs_sha256": digest(PAIRS), "candidate_sha256": None,
        "model_lock_sha256": model_digest(), "deployment_lock_sha256": LOCK_PIN,
        "worker_sha256": sha(ROOT / "src/egis_soc/homelab_worker_v1.py"),
        "probe_source_sha256": sha(Path(__file__)),
        "supervised_wall_seconds": elapsed, "limits": asdict(limits), "diagnostic_latency": latency,
        "worker_sampled_rss_max_bytes": max(row["sampled_worker_rss_bytes"] for row in rows),
        "excluded": ["Ollama", "API", "UI", "total_system_memory", "candidate_acceptance"],
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    if not result["parity_pass"]:
        raise ValueError("batch_parity_probe_failed")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
