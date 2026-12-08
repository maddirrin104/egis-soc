"""Measure V7 development inference parity and runtime without any integration."""
from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter, process_time
from types import SimpleNamespace

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, model_digest
from course_integrated_hybrid_diagnostic_v1 import diagnostic_roster
from course_rq1_observation_development_v1 import V7, evaluate
from course_socbed_v1 import pinned, sha
from egis_soc.course_integrated_hybrid_verifier_v7 import VERSION
from egis_soc.operational_runtime import ROOT, make_request
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new


KEYS = ("egv2-pumice-claim-1", "egv2-ruby-claim-1", "egv2-onyx-claim-1", "egv2-topaz-claim-4")
ORDER_KEY = "egv2-halite-claim-1"
TOLERANCE = 1e-4
REPEATS = 6


def parity(previous, current):
    for name in ("arms", "views_sha256", "technical_failure", "witnesses"):
        if previous[name] != current[name]:
            raise ValueError(f"runtime_batch_parity_failed:{name}")
    differences = []
    for name, old in previous["score_receipts"].items():
        new = current["score_receipts"][name]
        if old is None and new is None:
            continue
        if (not old or not new or not old["model_called"] or not new["model_called"]
                or old["input_tokens"] != new["input_tokens"] or old["scores"].keys() != new["scores"].keys()):
            raise ValueError("runtime_score_receipt_mismatch")
        differences.extend(abs(old["scores"][key] - new["scores"][key]) for key in old["scores"])
    distance = max(differences)
    if distance > TOLERANCE:
        raise ValueError("runtime_probability_parity_failed")
    return distance


def run(out):
    pinned(LOCK, LOCK_PIN)
    requests, _ = diagnostic_roster()["grounding-v2-fixtures"]
    write_new(out / "profile-design.json", {
        "version": VERSION, "scope": "EXPOSED_AUTHORED_FIXTURE_NLI_ONLY_NO_SELECTION",
        "request_ids": KEYS, "order_probe_id": ORDER_KEY,
        "repetitions": REPEATS, "maximum_probability_difference": TOLERANCE,
        "model_lock_sha256": model_digest(), "deployment_lock_sha256": LOCK_PIN,
        "source_sha256": {name: sha(ROOT / name) for name in (
            "src/egis_soc/course_integrated_hybrid_verifier_v7.py",
            "scripts/course_rq1_observation_development_v1.py",
            "scripts/course_rq1_observation_profile_v1.py",
        )},
    })
    measurements, individual = [], {}
    with MemoryProbe() as memory:
        start = perf_counter()
        model = Model()
        load_time = perf_counter() - start

        def single_scores(pairs, *, batch_size):
            return model.scorer.scores(pairs, batch_size=1)

        single = SimpleNamespace(scorer=SimpleNamespace(scores=single_scores))
        for key in KEYS:
            rows, _ = evaluate({key: requests[key]}, single)
            individual[key] = rows[key]
        for width, adapter in ((1, single), (4, model)):
            for iteration in range(REPEATS):
                keys = KEYS[:width]
                workload = {key: requests[key] for key in (keys if iteration % 2 == 0 else reversed(keys))}
                wall, cpu = perf_counter(), process_time()
                rows, compute = evaluate(workload, adapter)
                wall, cpu = perf_counter() - wall, process_time() - cpu
                if compute["requested"] != compute["actual_inputs"] or any(
                    row["technical_failure"] for row in rows.values()
                ):
                    raise ValueError("runtime_inference_incomplete")
                measurements.append({"claims": width, "iteration": iteration + 1, "wall_seconds": wall,
                                     "cpu_seconds": cpu, "actual_model_inputs": compute["actual_inputs"],
                                     "max_probability_difference": max(
                                         parity(individual[key], row) for key, row in rows.items()
                                     )})
        original = requests[ORDER_KEY]
        reversed_request = make_request(original.data, ORDER_KEY, original.pair.claim,
                                        tuple(reversed(original.citation_ids)))
        if original.citation_ids == reversed_request.citation_ids:
            raise ValueError("runtime_evidence_order_probe_unchanged")
        order_rows, _ = evaluate({"original": original, "reversed": reversed_request}, model)
        order_labels = {key: row["arms"][V7] for key, row in order_rows.items()}
        if len(set(order_labels.values())) != 1 or any(row["technical_failure"] for row in order_rows.values()):
            raise ValueError("runtime_evidence_order_probe_failed")
    write_new(out / "profile.json", {
        "status": "PASS_REPEAT_AND_BATCH_PARITY", "measurements": measurements,
        "cold_load_seconds": load_time, "memory": memory.record, "evidence_order_labels": order_labels,
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
