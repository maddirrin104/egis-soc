"""Restricted D-020 development judgments; never an evaluation-gold API.

The caller must pin each returned audit head outside this directory and protect
the private files with OS ACLs. This module verifies byte integrity and scope;
it cannot authenticate that a named human actually performed the review.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from egis_soc.governance.integrity import canonical_bytes
from egis_soc.solo_development_authorization import verify_solo_development_authorization
from egis_soc.source_registry import (
    SourceRegistry, _is_link, _nonblank, _reject_link_ancestors, _relative_ref,
    _utc, file_size_sha256, safe_private_file,
)


REVIEW_VERSION = "w2-solo-development-review-1"
SNAPSHOT_VERSION = "w2-solo-development-snapshot-1"
OWNER_ACTION_VERSION = "w2-solo-owner-action-1"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z][A-Za-z0-9._-]{0,63}\Z")


class DevelopmentEvidenceSnapshot(BaseModel):
    """Scope manifest only; real source-event replay remains a separate gate."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["w2-solo-development-snapshot-1"] = SNAPSHOT_VERSION
    candidate_id: str
    tenant_id: str
    incident_id: str
    environment_id: Literal["A"] = "A"
    partition: Literal["train", "validation"]
    source_manifest_sha256: str
    evidence_ids: tuple[str, ...]

    @model_validator(mode="after")
    def valid_scope(self) -> DevelopmentEvidenceSnapshot:
        if any(not _ID.fullmatch(value) for value in (
                self.candidate_id, self.tenant_id, self.incident_id, *self.evidence_ids)):
            raise ValueError("snapshot contains invalid scope or evidence ID")
        if not self.evidence_ids or len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("snapshot needs unique evidence IDs")
        if not _SHA256.fullmatch(self.source_manifest_sha256):
            raise ValueError("snapshot source head is invalid")
        return self

    def serialize(self) -> bytes:
        return canonical_bytes(self.model_dump(mode="json"))


class DevelopmentReviewUnit(BaseModel):
    """A fixed development-only item; a unit is never confirmatory gold."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str
    kind: Literal["pair", "critical_fact"]
    item_id: str
    candidate_id: str
    tenant_id: str
    incident_id: str
    environment_id: Literal["A"] = "A"
    partition: Literal["train", "validation"]
    solo_decision_sha256: str
    snapshot_reference: str
    snapshot_sha256: str
    evidence_ids: tuple[str, ...]
    statement: str
    source_origin: Literal["source_diagnostic", "source_timeline", "ai_proposal"]
    created_at_utc: datetime

    @field_validator("task_id", "item_id", "candidate_id", "tenant_id", "incident_id")
    @classmethod
    def valid_id(cls, value: str) -> str:
        if not isinstance(value, str) or not _ID.fullmatch(value):
            raise ValueError("development review IDs must be stable simple identifiers")
        return value

    @field_validator("solo_decision_sha256", "snapshot_sha256")
    @classmethod
    def valid_digest(cls, value: str) -> str:
        if not isinstance(value, str) or not _SHA256.fullmatch(value):
            raise ValueError("development digest must be lowercase SHA-256")
        return value

    @field_validator("snapshot_reference")
    @classmethod
    def valid_reference(cls, value: str) -> str:
        return _relative_ref(value)

    @field_validator("statement")
    @classmethod
    def valid_statement(cls, value: str) -> str:
        return _nonblank(value)

    @field_validator("created_at_utc")
    @classmethod
    def valid_time(cls, value: datetime) -> datetime:
        return _utc(value)

    @model_validator(mode="after")
    def valid_evidence(self) -> DevelopmentReviewUnit:
        if not self.evidence_ids or len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("development unit needs distinct fixed evidence IDs")
        if any(not _ID.fullmatch(item) for item in self.evidence_ids):
            raise ValueError("development evidence ID is invalid")
        if self.kind == "critical_fact" and self.source_origin == "ai_proposal":
            raise ValueError("critical fact candidates must originate in source evidence")
        return self


class DevelopmentReviewEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sequence: int
    predecessor_sha256: str | None
    task: DevelopmentReviewUnit
    status: Literal["AI_PROPOSED", "PENDING_OWNER_REVIEW", "OWNER_HUMAN_REVIEWED"]
    actor_id: str | None = None
    review_mode: Literal["solo_owner"] = "solo_owner"
    label: Literal["supported", "contradicted", "insufficient"] | None = None
    observability: Literal["observable", "partial", "unobservable"] | None = None
    criticality: Literal["high", "medium", "low"] | None = None
    uncertainty: str | None = None
    reason_code: str | None = None
    rationale: str | None = None
    evidence_ids: tuple[str, ...] = ()
    approval_reference: str | None = None
    approval_sha256: str | None = None
    at_utc: datetime

    @field_validator("predecessor_sha256", "approval_sha256")
    @classmethod
    def valid_digest(cls, value: str | None) -> str | None:
        if value is not None and not _SHA256.fullmatch(value):
            raise ValueError("audit digest must be lowercase SHA-256")
        return value

    @field_validator("actor_id", "reason_code", "rationale", "uncertainty")
    @classmethod
    def valid_text(cls, value: str | None) -> str | None:
        return None if value is None else _nonblank(value)

    @field_validator("approval_reference")
    @classmethod
    def valid_reference(cls, value: str | None) -> str | None:
        return None if value is None else _relative_ref(value)

    @field_validator("at_utc")
    @classmethod
    def valid_time(cls, value: datetime) -> datetime:
        return _utc(value)

    @model_validator(mode="after")
    def valid_event(self) -> DevelopmentReviewEvent:
        if self.sequence < 1 or (self.sequence == 1) != (self.predecessor_sha256 is None):
            raise ValueError("development audit sequence is invalid")
        if self.status == "OWNER_HUMAN_REVIEWED":
            if not all((self.actor_id, self.label, self.reason_code, self.rationale,
                        self.approval_reference, self.approval_sha256)):
                raise ValueError("owner review needs a complete human audit event")
            if not self.evidence_ids or not set(self.evidence_ids) <= set(self.task.evidence_ids):
                raise ValueError("review evidence must be inside the fixed snapshot")
            if self.task.kind == "critical_fact" and not all((self.observability, self.criticality)):
                raise ValueError("critical fact review needs observability and criticality")
        elif any((self.label, self.approval_reference, self.approval_sha256)):
            raise ValueError("pending proposals cannot carry an approved label")
        return self

    @property
    def sha256(self) -> str:
        return hashlib.sha256(canonical_bytes(self.model_dump(mode="json"))).hexdigest()

    def serialize(self) -> bytes:
        return canonical_bytes({"schema_version": REVIEW_VERSION,
                                "payload": self.model_dump(mode="json"), "sha256": self.sha256})

    @classmethod
    def deserialize(cls, content: bytes) -> DevelopmentReviewEvent:
        try:
            envelope = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("development audit is invalid JSON") from exc
        if (not isinstance(envelope, dict) or set(envelope) != {"schema_version", "payload", "sha256"}
                or envelope["schema_version"] != REVIEW_VERSION):
            raise ValueError("development audit envelope is invalid")
        event = cls.model_validate(envelope["payload"])
        if envelope["sha256"] != event.sha256 or content != event.serialize():
            raise ValueError("development audit bytes changed")
        return event


def owner_action_content(event: DevelopmentReviewEvent) -> bytes:
    """Bind a private action record to one exact judgment and predecessor."""

    if event.status != "OWNER_HUMAN_REVIEWED":
        raise ValueError("owner action requires a reviewed event")
    return canonical_bytes({
        "schema_version": OWNER_ACTION_VERSION,
        "event": event.model_dump(mode="json", exclude={"approval_reference", "approval_sha256"}),
    })


class DevelopmentReviewStore:
    """Append-only development audit, isolated from AnnotationStore tables."""

    def __init__(self, root: Path, *, source_private_root: Path):
        _reject_link_ancestors(root)
        if not root.is_dir() or _is_link(root) or root.resolve() == source_private_root.resolve():
            raise ValueError("development review needs a separate existing private root")
        self.root = root
        self.source_private_root = source_private_root

    def _directory(self, task_id: str, *, create: bool) -> Path:
        if not isinstance(task_id, str) or not _ID.fullmatch(task_id):
            raise ValueError("invalid development task ID")
        directory = self.root / task_id
        if create:
            if directory.exists() and (_is_link(directory) or not directory.is_dir()):
                raise ValueError("unsafe development task directory")
            directory.mkdir(exist_ok=True)
        if not directory.is_dir() or _is_link(directory):
            raise ValueError("development task directory is missing or unsafe")
        return directory

    def _verify_scope(self, task: DevelopmentReviewUnit, *, registry: SourceRegistry,
                      raw_root: Path, trusted_solo_head_sha256: str) -> None:
        decision = verify_solo_development_authorization(
            registry, task.candidate_id, private_root=self.source_private_root,
            raw_root=raw_root, trusted_head_sha256=trusted_solo_head_sha256,
            partition=task.partition,
        )
        if task.solo_decision_sha256 != decision.sha256:
            raise PermissionError("development task has a stale solo decision")
        if task.created_at_utc < decision.decided_at_utc:
            raise PermissionError("development task predates its source approval")
        snapshot_path = safe_private_file(self.source_private_root, task.snapshot_reference)
        size, digest = file_size_sha256(snapshot_path)
        if not size or digest != task.snapshot_sha256:
            raise PermissionError("fixed development snapshot is absent or changed")
        try:
            snapshot = DevelopmentEvidenceSnapshot.model_validate_json(snapshot_path.read_bytes())
        except ValueError as exc:
            raise PermissionError("development snapshot is invalid") from exc
        if snapshot_path.read_bytes() != snapshot.serialize():
            raise PermissionError("development snapshot is noncanonical")
        if (snapshot.candidate_id != task.candidate_id or snapshot.tenant_id != task.tenant_id
                or snapshot.incident_id != task.incident_id or snapshot.partition != task.partition
                or snapshot.source_manifest_sha256 != registry.sha256
                or snapshot.evidence_ids != task.evidence_ids):
            raise PermissionError("development snapshot scope does not match task")

    def history(self, task_id: str, *, trusted_audit_head_sha256: str) -> tuple[DevelopmentReviewEvent, ...]:
        if not _SHA256.fullmatch(trusted_audit_head_sha256):
            raise ValueError("trusted development audit head must be SHA-256")
        directory = self._directory(task_id, create=False)
        paths = tuple(directory.iterdir())
        if not paths or any(_is_link(path) or not path.is_file() or
                            not re.fullmatch(r"[0-9]{6}-[0-9a-f]{64}\.json", path.name)
                            for path in paths):
            raise ValueError("development audit directory contains unsafe records")
        events = []
        for path in sorted(paths):
            event = DevelopmentReviewEvent.deserialize(path.read_bytes())
            if path.name != f"{event.sequence:06d}-{event.sha256}.json":
                raise ValueError("development audit filename mismatch")
            if event.task.task_id != task_id or event.sequence != len(events) + 1:
                raise ValueError("development audit sequence or task mismatch")
            if event.predecessor_sha256 != (events[-1].sha256 if events else None):
                raise ValueError("development audit predecessor mismatch")
            if events and (event.task != events[0].task or event.at_utc <= events[-1].at_utc):
                raise ValueError("development audit changed snapshot or reversed time")
            if event.status == "OWNER_HUMAN_REVIEWED":
                content = safe_private_file(
                    self.source_private_root, event.approval_reference or "").read_bytes()
                if (not content or hashlib.sha256(content).hexdigest() != event.approval_sha256
                        or content != owner_action_content(event)):
                    raise PermissionError("development owner action record changed")
            events.append(event)
        if events[-1].sha256 != trusted_audit_head_sha256:
            raise ValueError("development audit head is stale or changed")
        return tuple(events)

    def _save(self, event: DevelopmentReviewEvent) -> str:
        directory = self._directory(event.task.task_id, create=True)
        target = directory / f"{event.sequence:06d}-{event.sha256}.json"
        content = event.serialize()
        descriptor, name = tempfile.mkstemp(prefix=".pending-", suffix=".tmp", dir=directory)
        staged = Path(name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if staged.read_bytes() != content:
                raise ValueError("staged development audit changed")
            os.link(staged, target)
        finally:
            staged.unlink(missing_ok=True)
        return event.sha256

    def create(self, task: DevelopmentReviewUnit, *, registry: SourceRegistry,
               raw_root: Path, trusted_solo_head_sha256: str) -> str:
        self._verify_scope(task, registry=registry, raw_root=raw_root,
                           trusted_solo_head_sha256=trusted_solo_head_sha256)
        if (self.root / task.task_id).exists():
            raise ValueError("development task already exists")
        status = "AI_PROPOSED" if task.source_origin == "ai_proposal" else "PENDING_OWNER_REVIEW"
        return self._save(DevelopmentReviewEvent(
            sequence=1, predecessor_sha256=None, task=task, status=status,
            at_utc=task.created_at_utc,
        ))

    def owner_review(self, task_id: str, *, trusted_audit_head_sha256: str,
                     registry: SourceRegistry, raw_root: Path, trusted_solo_head_sha256: str,
                     actor_id: str, at_utc: datetime,
                     label: Literal["supported", "contradicted", "insufficient"],
                     evidence_ids: tuple[str, ...], reason_code: str, rationale: str,
                     approval_reference: str, approval_sha256: str,
                     observability: Literal["observable", "partial", "unobservable"] | None = None,
                     criticality: Literal["high", "medium", "low"] | None = None,
                     uncertainty: str | None = None) -> str:
        history = self.history(task_id, trusted_audit_head_sha256=trusted_audit_head_sha256)
        previous = history[-1]
        task = previous.task
        self._verify_scope(task, registry=registry, raw_root=raw_root,
                           trusted_solo_head_sha256=trusted_solo_head_sha256)
        decision = verify_solo_development_authorization(
            registry, task.candidate_id, private_root=self.source_private_root,
            raw_root=raw_root, trusted_head_sha256=trusted_solo_head_sha256,
            partition=task.partition,
        )
        if actor_id != decision.owner_id:
            raise PermissionError("only the recorded owner may review this development item")
        event = DevelopmentReviewEvent(
            sequence=previous.sequence + 1, predecessor_sha256=previous.sha256,
            task=task, status="OWNER_HUMAN_REVIEWED", actor_id=actor_id,
            label=label, observability=observability, criticality=criticality,
            uncertainty=uncertainty, reason_code=reason_code, rationale=rationale,
            evidence_ids=evidence_ids, approval_reference=approval_reference,
            approval_sha256=approval_sha256, at_utc=at_utc,
        )
        if event.at_utc <= previous.at_utc:
            raise ValueError("owner review time must advance")
        content = safe_private_file(self.source_private_root, approval_reference).read_bytes()
        if (not content or hashlib.sha256(content).hexdigest() != approval_sha256
                or content != owner_action_content(event)):
            raise PermissionError("owner action record is absent, changed or unbound")
        return self._save(event)

    def read_development_review(self, task_id: str, *, trusted_audit_head_sha256: str,
                                registry: SourceRegistry, raw_root: Path,
                                trusted_solo_head_sha256: str) -> DevelopmentReviewEvent:
        history = self.history(task_id, trusted_audit_head_sha256=trusted_audit_head_sha256)
        event = history[-1]
        self._verify_scope(event.task, registry=registry, raw_root=raw_root,
                           trusted_solo_head_sha256=trusted_solo_head_sha256)
        if event.status != "OWNER_HUMAN_REVIEWED":
            raise PermissionError("development item has no owner-reviewed judgment")
        for item in history[1:]:
            if item.approval_reference is None or item.approval_sha256 is None:
                raise ValueError("development review lacks an action record")
            size, digest = file_size_sha256(safe_private_file(
                self.source_private_root, item.approval_reference))
            if not size or digest != item.approval_sha256:
                raise PermissionError("development owner action record changed")
        return event
