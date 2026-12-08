"""Disposable worker with hard parent-side limits and no partial result."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import multiprocessing
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import psutil

from egis_soc.prospective_lab_v2 import decode, read


@dataclass(frozen=True)
class Limits:
    seconds: float = 300
    rss_bytes: int = 8 * 1024**3
    output_bytes: int = 4_000_000
    phases: dict = field(default_factory=lambda: {
        "startup": 35, "service": 25, "source": 35, "models": 75,
        "retrieval": 15, "generation": 210, "verification": 30, "finalize": 30,
    })


class WorkerFailure(RuntimeError):
    """Only fixed error codes cross the worker boundary."""


def _atomic(path, raw):
    temp = path.with_suffix(".writing")
    with temp.open("xb") as stream:
        stream.write(raw)
    os.replace(temp, path)


def _entry(root, target, argument, output_bytes):
    root = Path(root)
    step = 0

    def phase(name):
        nonlocal step
        step += 1
        _atomic(root / f"phase-{step:04d}", name.encode("ascii"))

    try:
        result = target(argument, phase)
        raw = json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if len(raw) > output_bytes:
            _atomic(root / "failure", b"worker_output_limit")
        else:
            _atomic(root / "complete", raw)
    except MemoryError:
        _atomic(root / "failure", b"worker_memory_pressure")
    except Exception:
        _atomic(root / "failure", b"worker_execution_failed")


def _terminate(process, children):
    if process.is_alive():
        process.kill()
    process.join(3)
    for child in children:
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(children, timeout=2)
    if process.is_alive() or alive:
        raise WorkerFailure("worker_cleanup_failed")


def supervised(target, argument, *, private_root, cancelled, limits=None):
    limits = limits or Limits()
    started = monotonic()
    if cancelled():
        raise WorkerFailure("worker_cancelled")
    with TemporaryDirectory(prefix=".worker-", dir=private_root) as folder:
        root = Path(folder)
        process = multiprocessing.get_context("spawn").Process(
            target=_entry, args=(folder, target, argument, limits.output_bytes), daemon=True)
        process.start()
        children = set()
        current_phase, phase_started, phase_marker = "startup", started, None
        try:
            worker = psutil.Process(process.pid)
            while True:
                now = monotonic()
                if cancelled():
                    raise WorkerFailure("worker_cancelled")
                if now - started >= limits.seconds:
                    raise WorkerFailure("worker_deadline")
                if now - phase_started >= limits.phases[current_phase]:
                    raise WorkerFailure("worker_stage_deadline")
                if not process.is_alive():
                    break
                newest = max(root.glob("phase-[0-9][0-9][0-9][0-9]"), default=None)
                if newest is not None and newest != phase_marker:
                    phase = read(newest, 64).decode("ascii")
                    if phase not in limits.phases:
                        raise WorkerFailure("worker_invalid_stage")
                    current_phase, phase_started, phase_marker = phase, now, newest
                try:
                    children.update(worker.children(recursive=True))
                    rss = worker.memory_info().rss
                    for child in children:
                        try:
                            rss += child.memory_info().rss
                        except psutil.NoSuchProcess:
                            continue
                    if rss > limits.rss_bytes:
                        raise WorkerFailure("worker_memory_limit")
                except psutil.NoSuchProcess:
                    pass
                process.join(0.05)
            if process.exitcode != 0:
                raise WorkerFailure("worker_crashed")
            if (root / "failure").is_file():
                reason = read(root / "failure", 64)
                if reason in {b"worker_memory_pressure", b"worker_output_limit"}:
                    raise WorkerFailure(reason.decode("ascii"))
                raise WorkerFailure("worker_execution_failed")
            if not (root / "complete").is_file():
                raise WorkerFailure("worker_no_complete_result")
            return decode(read(root / "complete", limits.output_bytes))
        except (OSError, ValueError, psutil.Error):
            raise WorkerFailure("worker_boundary_failed") from None
        finally:
            try:
                _terminate(process, children)
            except (OSError, psutil.Error):
                raise WorkerFailure("worker_cleanup_failed") from None
            finally:
                if not process.is_alive():
                    process.close()
