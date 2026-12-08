"""Authenticated, bounded analyst jobs for the separate operational scope."""
import asyncio
from dataclasses import dataclass, field
import json
import os
from threading import Event
from uuid import uuid4

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

from egis_soc.homelab_admission_v1 import ROLE
from egis_soc.homelab_worker_v1 import WorkerFailure, supervised
from egis_soc.operational_runtime import digest
from egis_soc.prospective_lab_v2 import decode, local_path, read, sha256


class ScopeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tenant_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
    incident_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")


class AnalystReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    disposition: Literal["REVIEWED", "FOLLOW_UP_REQUIRED"]
    note: str = Field(min_length=1, max_length=1000)


@dataclass
class Job:
    id: str
    reviewer: str
    status: str = "RUNNING"
    report_sha256: str | None = None
    cancel: Event = field(default_factory=Event)
    task: asyncio.Task | None = None


def commit(path, value, check):
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    pending = path.with_suffix(".pending")
    stream = local_path(pending).open("xb")
    try:
        with stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        # No silent overwrites on Windows or POSIX. Same-filesystem local
        # volume required, as for the rest of the pilot private storage.
        check()
        os.link(pending, local_path(path))
    finally:
        pending.unlink(missing_ok=True)
    return sha256(raw)


def install_routes(app, *, admission, root, approved, lock, authenticate, stopped, runner):
    data = admission.load()
    scope = data.tenant_id, data.incident_id
    quarantine = local_path(admission.quarantine_root)
    if root.is_relative_to(quarantine) or quarantine.is_relative_to(root):
        raise ValueError("separate_quarantine_and_report_storage_required")
    jobs = {}

    def require_active():
        if stopped(root) or stopped(quarantine):
            raise HTTPException(503, "operational_review_stopped")

    def job_for(request, job_id):
        reviewer = authenticate(request)
        require_active()
        job = jobs.get(job_id)
        if job is None or job.reviewer != reviewer:
            raise HTTPException(404, "job_not_found")
        return job

    def status(job):
        return {"job_id": job.id, "status": job.status, "report_sha256": job.report_sha256}

    async def run(job):
        try:
            report = await asyncio.to_thread(supervised, runner,
                (admission, scope[1], scope[0], approved), private_root=root,
                cancelled=lambda: job.cancel.is_set() or stopped(root) or stopped(quarantine))
            if (job.cancel.is_set() or stopped(root) or stopped(quarantine)):
                job.status = "CANCELLED"
                return
            if ((report.get("tenant_id"), report.get("incident_id")) != scope
                    or report.get("admission_sha256") != admission.approval_sha256
                    or report.get("input_scope") != ROLE or report.get("automatic_admission") is not False
                    or report.get("review_status") != "PENDING_ANALYST_REVIEW"
                    or not report.get("evidence") or digest(report["evidence"]) != report.get("evidence_sha256")):
                raise WorkerFailure("operational_report_boundary_failed")
            admitted = {e["evidence_id"]: digest(e) for e in admission.load().events}
            report_ids = {e["evidence_id"] for e in report["evidence"]}
            if (len(report_ids) != len(report["evidence"])
                    or any(admitted.get(e["evidence_id"]) != digest(e) for e in report["evidence"])
                    or any(not set(row["citation_ids"]) <= report_ids for row in report["claims_for_review"])):
                raise WorkerFailure("operational_report_evidence_drift")
            job.report_sha256 = commit(root / f"{job.id}.operational.json", report, require_active)
            job.status = "REPORT_READY"
        except (WorkerFailure, OSError, ValueError, TypeError, KeyError, HTTPException):
            if job.cancel.is_set() or stopped(root) or stopped(quarantine):
                job.status = "CANCELLED"
            else:
                job.status = "TECHNICAL_FAILURE_NO_REPORT"
        finally:
            lock.release()

    @app.get("/operational/scope")
    async def selected_scope(request: Request):
        authenticate(request)
        require_active()
        return {"tenant_id": scope[0], "incident_id": scope[1], "role": ROLE,
                "approval_sha256": admission.approval_sha256, "contacts_splunk": False}

    @app.post("/operational/jobs", status_code=202)
    async def submit(request: Request, payload: ScopeRequest):
        reviewer = authenticate(request)
        require_active()
        if (payload.tenant_id, payload.incident_id) != scope:
            raise HTTPException(403, "incident_not_authorized")
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "pilot_busy")
        if len(jobs) >= 32:
            del jobs[next(iter(jobs))]
        job = Job(uuid4().hex, reviewer)
        jobs[job.id] = job
        job.task = asyncio.create_task(run(job))
        return status(job)

    @app.get("/operational/jobs/{job_id}")
    async def get_job(request: Request, job_id: str):
        return status(job_for(request, job_id))

    @app.post("/operational/jobs/{job_id}/cancel")
    async def cancel(request: Request, job_id: str):
        job = job_for(request, job_id)
        if job.status not in {"RUNNING", "CANCELLING"}:
            raise HTTPException(409, "job_already_terminal")
        job.cancel.set()
        job.status = "CANCELLING"
        return status(job)

    def completed(job):
        if job.report_sha256 is None:
            raise HTTPException(409, "no_complete_report")
        try:
            raw = read(root / f"{job.id}.operational.json", 4_000_000)
            if sha256(raw) != job.report_sha256:
                raise ValueError("operational_report_digest_changed")
            return decode(raw)
        except (OSError, ValueError):
            raise HTTPException(503, "operational_report_unavailable") from None

    @app.get("/operational/jobs/{job_id}/report")
    async def get_report(request: Request, job_id: str):
        job = job_for(request, job_id)
        return {"job_id": job.id, "status": job.status, "report": completed(job)}

    @app.get("/operational/jobs/{job_id}/evidence/{evidence_id}")
    async def get_evidence(request: Request, job_id: str, evidence_id: str):
        report = completed(job_for(request, job_id))
        event = next((e for e in report["evidence"] if e["evidence_id"] == evidence_id), None)
        if event is None:
            raise HTTPException(404, "evidence_not_in_report")
        return event

    @app.post("/operational/jobs/{job_id}/review")
    async def annotate(request: Request, job_id: str, payload: AnalystReview):
        job = job_for(request, job_id)
        completed(job)
        if job.status != "REPORT_READY":
            raise HTTPException(409, "analyst_review_already_recorded")
        try:
            commit(root / f"{job.id}.review.json", {
                "reviewer": job.reviewer, "report_sha256": job.report_sha256,
                "disposition": payload.disposition, "note": payload.note,
                "incident_closed": False}, require_active)
        except OSError:
            raise HTTPException(503, "analyst_review_unavailable") from None
        job.status = payload.disposition
        return status(job)

    async def shutdown_jobs():
        active = [j for j in jobs.values() if j.task and not j.task.done()]
        for job in active:
            job.cancel.set()
        if active:
            await asyncio.gather(*(j.task for j in active))
    return shutdown_jobs
