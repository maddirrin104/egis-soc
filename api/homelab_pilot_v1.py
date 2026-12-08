"""Local authenticated PDS development review. Disabled by default."""
from __future__ import annotations

import argparse
import asyncio
from contextlib import asynccontextmanager, suppress
from hashlib import sha256
import ipaddress
import json
import os
from pathlib import Path
import re
from threading import Event, Lock
from time import monotonic
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from api.offline_v6 import LoginRequest
from egis_soc.homelab_runtime_v1 import OllamaIdentity, readiness, run_incident, run_operational
from egis_soc.homelab_worker_v1 import WorkerFailure, supervised
from egis_soc.pds01.accepted_development import ACCEPTED_FILE_HASHES
from egis_soc.prospective_lab_v2 import ROOT, local_path
from egis_soc.w8_auth import ReviewIdentity, ReviewSessions


class IncidentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: str = Field(pattern=r"^PDS01-DEV-S\d{2}-v1$")
    tenant_id: str = Field(pattern=r"^PDS01-AR-[a-f0-9]{12}$")


class LogoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


def stopped(root):
    try:
        # lstat counts broken links as stopped. No error can enable service.
        (root / "STOP").lstat()
    except FileNotFoundError:
        return not root.is_dir()
    except OSError:
        return True
    return True


def pilot_root(path):
    root = local_path(path)
    if (not root.is_dir() or root.parent == root or root.is_relative_to(ROOT)
            or not Path(path).is_absolute()):
        raise ValueError("existing_private_root_outside_worktree_required")
    return root


def probe(approved, phase):
    phase("service")
    config, _ = readiness(approved)
    phase("models")
    from egis_soc.pds01.d03_review_runtime import ReviewVerifier

    ReviewVerifier(config, "d03-r2")
    return {"status": "LOCAL_MODEL_LOAD_AND_DIGEST_VERIFIED", "mode": "d03-r2",
            "actual_incident_run": False, "live_siem": False}


def build_app(*, enabled=False, archive_root=None, identity=None, approved=None, groups=(),
              runner=run_incident, admission=None, operational_runner=run_operational):
    shutdown_operational = None

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            if shutdown_operational is not None:
                await shutdown_operational()

    app = FastAPI(title="EGIS-SOC homelab pilot v1", docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=lifespan)
    if enabled and (not identity or not approved or (not groups and admission is None)
                    or not set(groups) <= ACCEPTED_FILE_HASHES.keys()):
        raise ValueError("pilot_explicit_identity_and_groups_required")
    root = pilot_root(archive_root) if enabled else None
    sessions = ReviewSessions(identity) if enabled else None
    lock = Lock()
    auth_lock = Lock()
    next_login = 0.0

    @app.middleware("http")
    async def boundary(request, call_next):
        host = request.headers.get("host", "")
        peer = request.client.host if request.client else ""
        try:
            allowed_peer = ipaddress.ip_address(peer).is_loopback
        except ValueError:
            allowed_peer = False
        if (not allowed_peer or not re.fullmatch(r"(?:127\.0\.0\.1|localhost)(?::\d{1,5})?", host)
                or request.headers.get("origin") not in (None, "http://" + host)):
            return JSONResponse({"detail": "loopback_required"}, status_code=403)
        if request.method == "POST":
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "json_required"}, status_code=415)
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 4096:
                    return JSONResponse({"detail": "request_too_large"}, status_code=413)
            request._body = bytes(body)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, error):
        return JSONResponse({"detail": "invalid_request"}, status_code=422)

    def require_enabled():
        if sessions is None:
            raise HTTPException(503, "pilot_disabled")
        if stopped(root):
            raise HTTPException(503, "pilot_stopped")

    def authenticate(request):
        require_enabled()
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme != "Bearer":
            raise HTTPException(401, "analyst_authentication_required")
        try:
            return sessions.reviewer(token)
        except PermissionError:
            raise HTTPException(401, "analyst_authentication_required") from None

    @app.get("/health")
    def health():
        return {"enabled": sessions is not None and not stopped(root), "live_siem": False,
                "readiness": "SEPARATE_LOCAL_PROBE_REQUIRED", "mode": "d03-r2-review-only",
                "operational_routes_registered": enabled and admission is not None}

    @app.post("/login")
    def login(payload: LoginRequest):
        nonlocal next_login
        require_enabled()
        with auth_lock:
            now = monotonic()
            if now < next_login:
                raise HTTPException(429, "try_later")
            next_login = now + 2
            try:
                return {"token": sessions.login(payload.password)}
            except PermissionError:
                raise HTTPException(401, "analyst_authentication_required") from None

    @app.post("/logout")
    def logout(request: Request, payload: LogoutRequest):
        authenticate(request)
        try:
            sessions.logout(request.headers["authorization"].partition(" ")[2])
        except PermissionError:
            raise HTTPException(401, "analyst_authentication_required") from None
        return {"logged_out": True}

    @app.post("/incidents/review")
    async def review(request: Request, payload: IncidentRequest):
        reviewer = authenticate(request)
        group = payload.incident_id.split("-")[2]
        from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256

        if group not in groups or payload.tenant_id != "PDS01-AR-eac2f8f675ec":
            raise HTTPException(403, "incident_not_authorized")
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "pilot_busy")
        cancel = Event()
        task = asyncio.create_task(asyncio.to_thread(
            supervised, runner, (group, payload.incident_id, payload.tenant_id, approved),
            private_root=root, cancelled=lambda: cancel.is_set() or stopped(root)))
        try:
            while not task.done():
                if await request.is_disconnected():
                    cancel.set()
                await asyncio.wait({task}, timeout=0.1)
            report = task.result()
            require_enabled()
            if cancel.is_set():
                raise WorkerFailure("worker_cancelled")
            if ((report.get("incident_id"), report.get("tenant_id"), report.get("acceptance_sha256"),
                    report.get("review_status")) != (
                    payload.incident_id, payload.tenant_id, ACCEPTANCE_SHA256,
                    "PENDING_ANALYST_REVIEW") or report.get("automatic_admission") is not False):
                raise WorkerFailure("worker_report_boundary_failed")
            run_id = uuid4().hex
            raw = json.dumps({"run_id": run_id, "reviewer_id": reviewer, "report": report},
                             ensure_ascii=False, allow_nan=False).encode("utf-8")
            path = root / f"{run_id}.json"
            pending = path.with_suffix(".pending")
            try:
                with local_path(pending).open("xb") as stream:
                    stream.write(raw)
                require_enabled()
                os.replace(pending, path)
            finally:
                pending.unlink(missing_ok=True)
            return {"run_id": run_id, "archive_sha256": sha256(raw).hexdigest(), "report": report}
        except (WorkerFailure, OSError, ValueError):
            # A failed receipt contains no claims, scope, username or backend
            # exception. It is never eligible as a report.
            with suppress(OSError, ValueError):
                failure = local_path(root / (uuid4().hex + ".failure"))
                with failure.open("x", encoding="ascii") as stream:
                    stream.write("TECHNICAL_FAILURE_NO_REPORT\n")
            raise HTTPException(503, "review_failed_no_report") from None
        finally:
            cancel.set()
            try:
                with suppress(WorkerFailure, OSError):
                    await asyncio.shield(task)
            finally:
                lock.release()

    if enabled and admission is not None:
        from api.homelab_operational_v1 import install_routes

        shutdown_operational = install_routes(app, admission=admission, root=root, approved=approved,
            lock=lock, authenticate=authenticate, stopped=stopped, runner=operational_runner)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8773)
    parser.add_argument("--readiness", action="store_true")
    args = parser.parse_args()
    enabled = os.environ.get("EGIS_PILOT_ENABLED") == "1"
    try:
        options = {}
        if enabled or args.readiness:
            root = pilot_root(os.environ["EGIS_PILOT_PRIVATE_ROOT"])
            approved = OllamaIdentity(os.environ["EGIS_PILOT_OLLAMA_EXE"],
                                      os.environ["EGIS_PILOT_OLLAMA_SHA256"],
                                      os.environ["EGIS_PILOT_OLLAMA_ACCOUNT"])
            if args.readiness:
                print(json.dumps(supervised(probe, approved, private_root=root,
                                            cancelled=lambda: stopped(root))))
                return
            options = dict(archive_root=root, approved=approved,
                           groups=tuple(filter(None, os.environ.get("EGIS_PILOT_GROUPS", "").split(","))),
                           identity=ReviewIdentity.from_environment())
            if os.environ.get("EGIS_PILOT_OPERATIONAL_ENABLED") == "1":
                from egis_soc.homelab_admission_v1 import Admission
                options["admission"] = Admission(
                    os.environ["EGIS_PILOT_ADMISSION_FILE"], os.environ["EGIS_PILOT_ADMISSION_SHA256"],
                    os.environ["EGIS_PILOT_SPLUNK_POLICY"], os.environ["EGIS_PILOT_QUARANTINE_ROOT"])
        import uvicorn

        uvicorn.run(build_app(enabled=enabled, **options), host="127.0.0.1", port=args.port,
                    access_log=False, proxy_headers=False, workers=1, timeout_graceful_shutdown=5)
    except (ValueError, TypeError, KeyError, AttributeError, WorkerFailure, OSError):
        parser.exit(1, "pilot startup or local readiness failed; no source contacted or report produced\n")


if __name__ == "__main__":
    main()
