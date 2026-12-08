"""Actual runtime smoke, blind development packet, and read-only network preflight."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import ssl
import threading
import time

from egis_soc.operational_runtime import (
    ROOT, PRIVATE, RuntimeConfig, ActualGenerator, load_source, retrieve,
    run_pipeline, plain, digest,
)


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def private_folder(path):
    from phase4_development_replay import check_development_custody
    check_development_custody()
    root = (PRIVATE / "development-experiments-v1").resolve()
    path = Path(path).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError("output_must_be_new_private_development_child")
    if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
        raise ValueError("linked_output_forbidden")
    path.mkdir(parents=True, exist_ok=False)
    return path


class MemoryProbe:
    def __init__(self):
        self.stop = threading.Event()
        self.samples = []
        self.pids = set()
        self.errors = 0

    def loop(self):
        import psutil
        while not self.stop.is_set():
            try:
                worker = psutil.Process()
                processes = {p.pid: p for p in [worker, *worker.children(recursive=True)]}
                for p in psutil.process_iter(["name"]):
                    if (p.info["name"] or "").lower().startswith("ollama"):
                        processes[p.pid] = p
                        # Ollama runners need not have an Ollama-prefixed name.
                        try:
                            processes.update({child.pid: child for child in p.children(recursive=True)})
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            self.errors += 1
                total = 0
                for pid, proc in processes.items():
                    try:
                        total += proc.memory_info().rss
                        self.pids.add(pid)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        self.errors += 1
                self.samples.append(total)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                self.errors += 1
            self.stop.wait(.05)

    def __enter__(self):
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()

    @property
    def record(self):
        return {"boundary": "worker_tree_plus_ollama_roots_and_descendants_excludes_api_ui_siblings_os_vm",
            "sample_interval_seconds": .05, "sample_count": len(self.samples),
            "observed_pids": sorted(self.pids), "poll_errors": self.errors,
            "baseline_rss_bytes": self.samples[0] if self.samples else None,
            "peak_combined_rss_bytes": max(self.samples) if self.samples else None,
            "deployed_combined_ram_gate": "NOT_MEASURED"}


def smoke(output, source, config):
    output = private_folder(output)
    snapshot_sources(output)
    write_new(output / "config.json", plain(config.record))
    start = time.perf_counter()
    status = "FAILED"
    with MemoryProbe() as memory:
        generator = ActualGenerator()
        try:
            report = run_pipeline(load_source(source), config, generator=generator)
            write_new(output / "report.json", report)
            status = "COMPLETED_NOT_QUALITY_ACCEPTANCE"
        except Exception as error:
            # Local reason only; no exception content that could contain telemetry.
            write_new(output / "failure.json", {"error_type": type(error).__name__,
                "reason_code": str(error) if str(error).isidentifier() else "SEE_LOCAL_EXCEPTION_TYPE",
                "generation_diagnostics": getattr(generator, "last_diagnostics", None)})
    result = {"status": status, "source": source, "config_sha256": config.sha256,
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - start, "memory": memory.record,
        "mock_fallback": False, "quality_metrics": "NA_NO_HUMAN_REFERENCES"}
    write_new(output / "result.json", result)
    write_new(output / "manifest.json", {"files_sha256": file_pins(output), "source_sha256": source_pins()})
    print(json.dumps(result))
    return 0 if status.startswith("COMPLETED") else 1


def source_pins():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in (
        "src/egis_soc/operational_runtime.py", "api/operational_v1.py", "dashboard/operational_v1.py",
        "configs/operational-runtime-v1.json", "scripts/operational_readiness.py",
        "configs/operational-runtime-v2.json",
        "configs/operational-runtime-v3.json",
        "docs/operational-generation-budget-v2-2026-12-03.md",
        "docs/operational-generation-view-v3-2026-12-03.md",
        "docs/operational-quality-protocol-v1-2026-12-03.md")}


def file_pins(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob("*") if p.is_file()}


def snapshot_sources(folder):
    for name, expected in source_pins().items():
        target = folder / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = (ROOT / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("source_changed_before_snapshot")
        with target.open("xb") as stream:
            stream.write(raw)


def blind_batch(output, config):
    output = private_folder(output)
    snapshot_sources(output)
    # Freeze plan/source/config BEFORE the first new generation call.
    groups = ["S01", "S02", "S03", "S05", "S06", "S07", "S08", "S10", "S11", "S12"]
    write_new(output / "plan-lock.json", {"groups": groups, "max_claims_per_incident": 6,
        "config": plain(config.record), "source_sha256": source_pins(),
        "created_utc": datetime.now(timezone.utc).isoformat(), "no_predictions_before_references": True,
        "population": "FRESH_CLAIMS_EXPOSED_PDS01_ALL_DEVELOPMENT_NOT_GOLD"})
    generator = ActualGenerator()
    packet = []
    attempts = []
    source_only = []
    for group in groups:
        t = time.perf_counter()
        try:
            data = load_source(group)
            events = retrieve(data, config)
            # Source-first inventory must be independently reviewed BEFORE draft claims.
            source_only.append({"group": group, "incident_id": data.incident_id,
                "tenant_id": data.tenant_id, "evidence": plain(events),
                "independent_critical_facts": [], "reviewer": None, "reviewed_utc": None,
                "status": "PENDING_ACTUAL_HUMAN_SOURCE_FIRST_REVIEW"})
            draft = generator.claims(events, config)
            for i, row in enumerate(draft["claims"], 1):
                packet.append({"pair_id": f"OPS-FRESH-{group}-{i:02d}",
                    "incident_id": data.incident_id, "tenant_id": data.tenant_id,
                    **row, "evidence": [plain(e) for e in events if e["evidence_id"] in row["citation_ids"]],
                    "reference_label": None, "reviewer": None, "reviewed_utc": None,
                    "reason": None, "exact_evidence_spans": [], "criticality": None,
                    "atomicity": None, "citation_support": None,
                    "annotation_status": "UNREVIEWED_NOT_GOLD"})
            attempts.append({"group": group, "status": "GENERATED", "claim_count": len(draft["claims"]),
                "seconds": time.perf_counter()-t, "uncertainties": draft["uncertainties"],
                "generation_diagnostics": generator.last_diagnostics})
        except Exception as error:
            attempts.append({"group": group, "status": "FAILED", "claim_count": None,
                "error_type": type(error).__name__, "seconds": time.perf_counter()-t,
                "reason_code": str(error) if str(error).isidentifier() else "SEE_LOCAL_EXCEPTION_TYPE",
                "generation_diagnostics": getattr(generator, "last_diagnostics", None)})
        # Exclusive per-attempt checkpoints preserve failures without retries/exclusion.
        write_new(output / f"attempt-{group}.json", attempts[-1])
        print(json.dumps({"group": group, "status": attempts[-1]["status"],
            "claim_count": attempts[-1]["claim_count"]}), flush=True)
    write_new(output / "01-source-first.json", source_only)
    write_new(output / "02-blind-claims.json", packet)
    write_new(output / "attempts.json", attempts)
    write_new(output / "manifest.json", {"files_sha256": file_pins(output), "pair_count": len(packet),
        "enrolled_incidents": len(groups), "failed_incidents": sum(x["status"] == "FAILED" for x in attempts),
        "human_labels": 0, "model_predictions": 0, "independent_validation": False,
        "lineage": "PDS01_ALL", "source_exposed": True})
    return 0 if all(x["status"] == "GENERATED" for x in attempts) else 1


def preflight(output):
    host, port = "192.168.1.101", 8089
    result = {"host": host, "port": port, "tcp": "NOT_RUN", "tls": "NOT_RUN",
        "authentication": "NOT_RUN_SCOPE_PENDING_TOKEN_PRESENT" if os.environ.get("EGIS_SPLUNK_TOKEN") else "NOT_RUN_NO_SCOPED_TOKEN",
        "search": "NOT_RUN_NO_AUTHORIZED_INCIDENT_SCOPE",
        "credential_env_configured": {name: bool(os.environ.get(name)) for name in
            ("EGIS_SPLUNK_TOKEN", "EGIS_SPLUNK_CA_FILE")},
        "server_mutations": False, "tls_verification_disabled": False}
    try:
        with socket.create_connection((host, port), timeout=5) as sock:
            result["tcp"] = "PASS"
            context = ssl.create_default_context(cafile=os.environ.get("EGIS_SPLUNK_CA_FILE") or None)
            try:
                with context.wrap_socket(sock, server_hostname=host) as secure:
                    result["tls"] = "PASS"
                    result["tls_protocol"] = secure.version()
            except ssl.SSLCertVerificationError:
                result["tls"] = "FAIL_CERTIFICATE_VERIFICATION"
    except (OSError, ValueError) as error:
        result["tcp"] = "FAIL" if result["tcp"] == "NOT_RUN" else result["tcp"]
        result["error_type"] = type(error).__name__
    write_new(output, result)
    print(json.dumps(result))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["smoke", "blind-batch", "preflight"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", default="synthetic")
    parser.add_argument("--config", type=Path, default=ROOT / "configs/operational-runtime-v1.json")
    parser.add_argument("--verifier", choices=["v5-seh", "historical-v3"], default="v5-seh")
    args = parser.parse_args()
    if args.mode == "preflight":
        return preflight(args.output)
    config = RuntimeConfig.load(args.config, verifier=args.verifier)
    return smoke(args.output, args.source, config) if args.mode == "smoke" else blind_batch(args.output, config)


if __name__ == "__main__":
    raise SystemExit(main())
