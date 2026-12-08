"""Windows process high-water probe for the permitted synthetic W8 demo.

Each repetition starts a fresh Python process. The worker reads Windows'
peak_wset after creating the W8 archive and before the integrity replay.
This is the worker process high-water working set, not a process-tree peak,
system RAM peak, Ollama memory, or model inference measurement.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import psutil

from egis_soc.integrity import canonical_bytes


ROOT = Path(__file__).resolve().parents[1]
VERSION = "w8-synthetic-worker-peak-1"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_new(path: Path, body: dict) -> None:
    with path.open("xb") as stream:
        stream.write(canonical_bytes(body))
        stream.flush()
        os.fsync(stream.fileno())


def _worker(output: Path, index: int) -> int:
    from scripts.w8_offline_demo import check, create

    if os.name != "nt":
        raise RuntimeError("windows_peak_wset_required")
    process = psutil.Process()
    before = process.memory_info()
    if not hasattr(before, "peak_wset"):
        raise RuntimeError("windows_peak_wset_unavailable")
    archive = output / f"run-{index:02d}"
    started = time.perf_counter_ns()
    create(archive)
    wall_ns = time.perf_counter_ns() - started
    after = process.memory_info()
    check(archive)
    receipt = {
        "version": VERSION, "run": index, "status": "PASS",
        "workload": "W8_TWO_CASE_SYNTHETIC_ARCHIVE_CREATE",
        "model_inference": "NOT_RUN", "live_splunk": "NOT_RUN",
        "peak_measurement": "WINDOWS_PROCESS_PEAK_WORKING_SET_FROM_START_THROUGH_CREATE",
        "peak_worker_working_set_bytes": after.peak_wset,
        "working_set_before_create_bytes": before.wset,
        "working_set_after_create_bytes": after.wset,
        "create_wall_ns": wall_ns,
        "archive_manifest_sha256": _sha(archive / "manifest.json"),
    }
    _write_new(output / f"run-{index:02d}-memory.json", receipt)
    return 0


def _percentile(values: list[int], fraction: float) -> int:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * fraction + 0.999999))]


def create(output: Path, runs: int) -> dict:
    if os.name != "nt" or runs < 1 or runs > 20:
        raise ValueError("windows_and_1_to_20_runs_required")
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise ValueError("new_output_under_existing_parent_required")
    output.mkdir(exist_ok=False)
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join((str(ROOT), str(ROOT / "src"),
                                                   str(ROOT / "scripts")))
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    receipts = []
    for index in range(1, runs + 1):
        with (output / f"run-{index:02d}.log").open("xb") as log:
            child = subprocess.run(
                [sys.executable, "-B", "-m", "scripts.w8_peak_probe",
                 "--worker", "--output", str(output), "--index", str(index)],
                cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT,
                check=False,
            )
        if child.returncode != 0:
            raise RuntimeError(f"synthetic_worker_failed_run_{index:02d}; preserve output")
        receipts.append(json.loads((output / f"run-{index:02d}-memory.json").read_bytes()))
    latencies = [item["create_wall_ns"] for item in receipts]
    peaks = [item["peak_worker_working_set_bytes"] for item in receipts]
    summary = {
        "version": VERSION, "status": "SYNTHETIC_DEVELOPMENT_ONLY",
        "source_sha256": _sha(Path(__file__)),
        "python": platform.python_version(), "psutil": psutil.__version__,
        "os": platform.platform(), "runs": runs,
        "measure_scope": "fresh_python_worker_only; excludes_external_services_and_gpu",
        "model_inference": "NOT_RUN", "live_splunk": "NOT_RUN",
        "receipts": [{"run": item["run"],
                      "sha256": _sha(output / f"run-{item['run']:02d}-memory.json")}
                     for item in receipts],
        "create_wall_ns_p50": _percentile(latencies, .5),
        "create_wall_ns_p95": _percentile(latencies, .95),
        "max_worker_peak_working_set_bytes": max(peaks),
        "sample_size_warning": "descriptive_only_not_production_p95",
    }
    _write_new(output / "summary.json", summary)
    return summary


def check(output: Path) -> dict:
    from scripts.w8_offline_demo import check as check_w8

    if output.is_symlink() or not output.is_dir():
        raise ValueError("profile_output_missing")
    raw = (output / "summary.json").read_bytes()
    summary = json.loads(raw)
    runs = summary.get("runs")
    if (raw != canonical_bytes(summary) or type(runs) is not int
            or not 1 <= runs <= 20 or summary.get("source_sha256") != _sha(Path(__file__))
            or summary.get("version") != VERSION
            or summary.get("status") != "SYNTHETIC_DEVELOPMENT_ONLY"
            or summary.get("model_inference") != "NOT_RUN"
            or summary.get("live_splunk") != "NOT_RUN"
            or len(summary.get("receipts", [])) != runs
            or any(path.is_symlink() for path in output.iterdir())
            or {path.name for path in output.iterdir()} != {"summary.json"} | {
                name for index in range(1, runs + 1)
                for name in (f"run-{index:02d}", f"run-{index:02d}.log",
                             f"run-{index:02d}-memory.json")
            }):
        raise ValueError("profile_summary_drift")
    receipts = []
    for index in range(1, runs + 1):
        archive = output / f"run-{index:02d}"
        receipt_path = output / f"run-{index:02d}-memory.json"
        receipt_raw = receipt_path.read_bytes()
        receipt = json.loads(receipt_raw)
        if (receipt_raw != canonical_bytes(receipt) or receipt["run"] != index
                or receipt["version"] != VERSION or receipt["status"] != "PASS"
                or receipt["model_inference"] != "NOT_RUN"
                or receipt["live_splunk"] != "NOT_RUN"
                or receipt["peak_measurement"] !=
                   "WINDOWS_PROCESS_PEAK_WORKING_SET_FROM_START_THROUGH_CREATE"
                or type(receipt["peak_worker_working_set_bytes"]) is not int
                or receipt["peak_worker_working_set_bytes"] <= 0
                or receipt["archive_manifest_sha256"] != _sha(archive / "manifest.json")
                or summary["receipts"][index - 1] != {
                    "run": index, "sha256": _sha(receipt_path)}):
            raise ValueError("profile_receipt_drift")
        check_w8(archive)
        receipts.append(receipt)
    latencies = [item["create_wall_ns"] for item in receipts]
    peaks = [item["peak_worker_working_set_bytes"] for item in receipts]
    if (summary["create_wall_ns_p50"] != _percentile(latencies, .5)
            or summary["create_wall_ns_p95"] != _percentile(latencies, .95)
            or summary["max_worker_peak_working_set_bytes"] != max(peaks)):
        raise ValueError("profile_aggregate_drift")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--index", type=int, default=0, help=argparse.SUPPRESS)
    args = parser.parse_args()
    output = args.output.resolve()
    if args.worker:
        return _worker(output, args.index)
    result = check(output) if args.check else create(output, args.runs)
    print(json.dumps({"status": result["status"], "runs": result["runs"],
                      "wall_p50_ns": result["create_wall_ns_p50"],
                      "wall_p95_ns": result["create_wall_ns_p95"],
                      "max_worker_peak_working_set_bytes":
                          result["max_worker_peak_working_set_bytes"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
