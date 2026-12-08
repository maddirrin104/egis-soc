"""Loopback-only V6 development API; no live ingestion or model promotion."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import threading
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from egis_soc.offline_v6 import V6Config, VERSION, FREEZE_SHA256, run_pipeline, sha
from egis_soc.operational_runtime import PRIVATE, load_source
from egis_soc.w8_auth import ReviewIdentity, ReviewSessions


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(default="synthetic", max_length=16)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=512)


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=512)
    expected_version: int = Field(ge=0, strict=True)
    report_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    disposition: str
    reason: str = Field(min_length=1, max_length=4000)


class LogoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=512)


def write_new(path, record):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def unlinked(path):
    if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
        raise ValueError("LINKED_ARCHIVE_FORBIDDEN")


def build_app(config=None, archive_root=None):
    config = config or V6Config.load()
    archive_root = Path(archive_root or PRIVATE / "development-experiments-v1/offline-v6-runs-1").absolute()
    unlinked(archive_root)
    app = FastAPI(title="EGIS-SOC V6 offline development", docs_url=None, redoc_url=None, openapi_url=None)
    lock = threading.Lock()
    identity = ReviewIdentity.from_environment()
    sessions = ReviewSessions(identity) if identity else None

    @app.middleware("http")
    async def local_boundary(request: Request, call_next):
        host = request.headers.get("host", "")
        if host.split(":")[0] not in {"127.0.0.1", "localhost"}:
            return JSONResponse({"detail": "loopback_host_required"}, status_code=403)
        origin = request.headers.get("origin")
        if origin is not None and origin != "http://" + host:
            return JSONResponse({"detail": "same_origin_required"}, status_code=403)
        if request.method == "POST":
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "json_required"}, status_code=415)
            payload = bytearray()
            async for chunk in request.stream():
                if len(payload) + len(chunk) > 32768:
                    return JSONResponse({"detail": "request_too_large"}, status_code=413)
                payload.extend(chunk)
            request._body = bytes(payload)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def folder_for(run_id):
        if len(run_id) != 32 or any(c not in "0123456789abcdef" for c in run_id):
            raise HTTPException(404, "unknown_run")
        folder = archive_root / run_id
        try:
            unlinked(folder)
            unlinked(folder / "manifest.json")
            unlinked(folder / "report.json")
            manifest = json.loads((folder / "manifest.json").read_bytes())
            if sha(folder / "report.json") != manifest["report_sha256"]:
                raise ValueError("report_drift")
        except FileNotFoundError:
            raise HTTPException(404, "unknown_run") from None
        except (ValueError, KeyError, OSError):
            raise HTTPException(409, "archive_integrity_failed") from None
        return folder, manifest

    @app.get("/api/runtime/health")
    def health():
        return {"version": VERSION, "verifier": config.record["verifier"],
            "config_sha256": config.sha256, "candidate_freeze_sha256": FREEZE_SHA256,
            "model_execution": "ON_REQUEST_NOT_HEALTH_PROBED", "mock_fallback": False,
            "automatic_admission": False, "selection_status": "NOT_SELECTED_DEVELOPMENT_ONLY",
            "review_mutations": "AUTHENTICATED_LOCAL" if sessions else "DISABLED",
            "live_splunk": "NOT_CONNECTED", "review_is_research_gold": False}

    @app.post("/api/runtime/runs")
    def run(request: RunRequest):
        # Source allowlist is checked before loading any model or creating output.
        if request.source not in {"synthetic", "S01", "S02", "S03", "S05", "S06", "S07", "S08", "S10", "S11", "S12"}:
            raise HTTPException(400, "source_not_allowlisted")
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "runtime_busy")
        try:
            from scripts.phase4_development_replay import check_development_custody
            check_development_custody()
            data = load_source(request.source)
            report = run_pipeline(data, config)
            unlinked(archive_root)
            archive_root.mkdir(parents=True, exist_ok=True)
            run_id = uuid.uuid4().hex
            folder = archive_root / run_id
            folder.mkdir()
            write_new(folder / "report.json", report)
            manifest = {"run_id": run_id, "report_sha256": sha(folder / "report.json"),
                        "config_sha256": config.sha256, "candidate_freeze_sha256": FREEZE_SHA256}
            write_new(folder / "manifest.json", manifest)
            return {"run_id": run_id, "manifest": manifest, "report": report}
        except (ValueError, RuntimeError, OSError, KeyError):
            raise HTTPException(503, "runtime_failed_no_mock_fallback") from None
        finally:
            lock.release()

    @app.get("/api/runtime/runs/{run_id}")
    def report(run_id: str):
        folder, manifest = folder_for(run_id)
        with lock:
            reviews = list(folder.glob("review-*.json"))
            return {"run_id": run_id, "manifest": manifest,
                "report": json.loads((folder / "report.json").read_bytes()), "review_version": len(reviews)}

    @app.post("/api/runtime/login")
    def login(request: LoginRequest):
        if sessions is None:
            raise HTTPException(403, "review_disabled")
        try:
            return {"token": sessions.login(request.password)}
        except PermissionError:
            raise HTTPException(401, "invalid_credentials") from None

    @app.post("/api/runtime/logout")
    def logout(request: LogoutRequest):
        if sessions is None:
            raise HTTPException(403, "review_disabled")
        sessions.logout(request.token)
        return {"logged_out": True}

    @app.post("/api/runtime/runs/{run_id}/review")
    def review(run_id: str, request: Assessment):
        if sessions is None:
            raise HTTPException(403, "review_disabled")
        try:
            reviewer = sessions.reviewer(request.token)
        except PermissionError:
            raise HTTPException(401, "review_session_required") from None
        if (request.disposition not in {"needs_changes", "reviewed_with_warnings", "rejected"}
                or not request.reason.strip()):
            raise HTTPException(400, "invalid_assessment")
        with lock:
            folder, manifest = folder_for(run_id)
            version = len(list(folder.glob("review-*.json")))
            if request.report_sha256 != manifest["report_sha256"] or version != request.expected_version:
                raise HTTPException(409, "stale_report_or_review")
            record = {"version": version + 1, "reviewer_id": reviewer,
                "received_utc": datetime.now(timezone.utc).isoformat(),
                "report_sha256": manifest["report_sha256"], "reason": request.reason,
                "disposition": request.disposition, "automatic_admission": False,
                "research_gold": False}
            write_new(folder / f"review-{version + 1:04d}.json", record)
            return record

    return app


def main():
    import uvicorn
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8772)
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    uvicorn.run(build_app(V6Config.load(args.config)), host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
