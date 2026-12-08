"""Opt-in loopback actual-model host; the historical synthetic app is untouched."""
from pathlib import Path
import hashlib
import json
import threading
import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from egis_soc.operational_runtime import (
    ROOT, PRIVATE, VERSION, RuntimeConfig, load_source, run_pipeline, digest,
)
from egis_soc.w8_auth import ReviewIdentity, ReviewSessions


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = "synthetic"


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str
    reason: str
    disposition: str
    expected_version: int


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str


def build_app(config=None, archive_root=None):
    config = config or RuntimeConfig.load()
    archive_root = Path(archive_root or PRIVATE / "development-experiments-v1/operational-runtime-v1")
    app = FastAPI(title="EGIS-SOC supervised operational runtime v1", docs_url=None,
        redoc_url=None, openapi_url=None)
    lock = threading.Lock()
    identity = ReviewIdentity.from_environment()
    sessions = ReviewSessions(identity) if identity else None

    def run_folder(run_id):
        if len(run_id) != 32 or any(c not in "0123456789abcdef" for c in run_id):
            raise HTTPException(404, "unknown_run")
        folder = archive_root / run_id
        if not (folder / "report.json").is_file() or not (folder / "manifest.json").is_file():
            raise HTTPException(404, "unknown_run")
        try:
            raw = (folder / "report.json").read_bytes()
            expected = json.loads((folder / "manifest.json").read_bytes())["report_sha256"]
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("report_changed")
        except (ValueError, KeyError, OSError):
            raise HTTPException(409, "archived_report_integrity_failed") from None
        return folder

    @app.get("/api/runtime/health")
    def health():
        return {"version": VERSION, "verifier": config.record["verifier"],
            "config_sha256": config.sha256, "model_execution": "ON_REQUEST_NOT_HEALTH_PROBED",
            "mock_fallback": False, "automatic_admission": False,
            "review_mutations": "AUTHENTICATED_LOCAL" if sessions else "DISABLED",
            "source_modes": ["synthetic_actual_model_smoke", "admitted_pds01_development"],
            "live_splunk": "NOT_CONNECTED_INGESTION_GATE_PENDING"}

    @app.post("/api/runtime/runs")
    def run(request: RunRequest):
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "single_flight_runtime_busy")
        try:
            # Reuse the already-tested ancestor ACL verification; never alter ACLs.
            from scripts.phase4_development_replay import check_development_custody
            check_development_custody()
            data = load_source(request.source)
            report = run_pipeline(data, config)
            archive_root.mkdir(parents=True, exist_ok=True)
            run_id = uuid.uuid4().hex
            folder = archive_root / run_id
            folder.mkdir()
            raw = json.dumps(report, indent=2, ensure_ascii=False).encode()
            with (folder / "report.json").open("xb") as stream:
                stream.write(raw)
            with (folder / "manifest.json").open("x", encoding="utf-8") as stream:
                json.dump({"run_id": run_id, "report_sha256": hashlib.sha256(raw).hexdigest(),
                    "config_sha256": config.sha256}, stream)
            return {"run_id": run_id, "report": report}
        except (ValueError, OSError, RuntimeError) as error:
            # Never return a raw model/telemetry/backend exception to the client.
            raise HTTPException(503, "runtime_failed_no_mock_fallback:" + type(error).__name__) from None
        finally:
            lock.release()

    @app.get("/api/runtime/runs/{run_id}")
    def report(run_id: str):
        return json.loads((run_folder(run_id) / "report.json").read_bytes())

    @app.post("/api/runtime/login")
    def login(request: LoginRequest):
        if sessions is None:
            raise HTTPException(403, "review_disabled")
        try:
            return {"token": sessions.login(request.password)}
        except PermissionError:
            raise HTTPException(401, "invalid_credentials") from None

    @app.post("/api/runtime/runs/{run_id}/review")
    def review(run_id: str, request: ReviewRequest):
        if sessions is None:
            raise HTTPException(403, "review_disabled")
        try:
            reviewer = sessions.reviewer(request.token)
        except PermissionError:
            raise HTTPException(401, "review_session_required") from None
        if (request.disposition not in {"needs_changes", "reviewed_with_warnings", "rejected"}
                or not request.reason.strip() or len(request.reason) > 4000
                or request.expected_version < 0):
            raise HTTPException(400, "invalid_analyst_assessment")
        folder = run_folder(run_id)
        with lock:
            version = len(list(folder.glob("review-*.json")))
            if version != request.expected_version:
                raise HTTPException(409, "stale_review_version")
            from datetime import datetime, timezone
            record = {"version": version + 1, "reviewer_id": reviewer,
                "received_utc": datetime.now(timezone.utc).isoformat(),
                "disposition": request.disposition, "reason": request.reason,
                "report_sha256": digest(json.loads((folder / "report.json").read_bytes())),
                "automatic_admission": False}
            with (folder / f"review-{version+1:04d}.json").open("x", encoding="utf-8") as stream:
                json.dump(record, stream, ensure_ascii=False, indent=2)
            return record

    return app


def main():
    import argparse
    import uvicorn
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8771)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/operational-runtime-v1.json")
    parser.add_argument("--verifier", choices=["v5-seh", "historical-v3"], default="v5-seh")
    args = parser.parse_args()
    uvicorn.run(build_app(RuntimeConfig.load(args.config, verifier=args.verifier)), host="127.0.0.1",
        port=args.port, access_log=False)


if __name__ == "__main__":
    main()
