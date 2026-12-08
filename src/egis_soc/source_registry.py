"""Offline W2-01 artifact registry. No incident, split, or OOD decision is made here.

The registry records custody assertions and verifies local bytes. Reviewer names,
permission documents, hashes, and lifecycle states require external human review
and filesystem controls; they are not cryptographic authorization.
"""

from __future__ import annotations

import hashlib
import json
import errno
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer, model_validator

from .integrity import canonical_bytes


FORMAT_VERSION = "w2-01-source-manifest-1"
Lifecycle = Literal[
    "candidate", "pending_rights", "approved_for_acquisition",
    "acquired_verified", "quarantined", "rejected",
]
Role = Literal["a_candidate", "b_reserved", "metadata_reserved", "unassigned"]
Permission = Literal["unknown", "cleared", "blocked"]
# Historical manifests retain the two legacy role labels. Neither label is a
# development grant; new acquisition reviews record acquisition_only.
IntendedUse = Literal["acquisition_only", "internal_a_development", "restricted_b_screening"]
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z][A-Za-z0-9._-]{0,63}\Z")
_ENRICHABLE = frozenset({
    "collection_operator", "sensors", "log_sources", "telemetry_format",
    "collection_id", "run_id", "template_id", "parent_dataset_id", "scenario_family",
})
_PROTECTED_METADATA = frozenset({
    "collection_operator", "collection_id", "run_id", "template_id",
    "parent_dataset_id", "scenario_family",
})


def _d026_public_a_candidate(spec: "CandidateSpec") -> bool:
    """Only the exact D-026 pinned public objects may leave Splunk's B default."""
    if (spec.source_kind != "public" or spec.provisional_role != "a_candidate"
            or spec.environment_candidate != "A" or
            spec.upstream_revision != "eac2f8f675ec31a6618003399dcc53641524e673"
            or not spec.candidate_id.startswith("D026-A")):
        return False
    key = spec.candidate_id.removeprefix("D026-")
    from .public_pilot_intake import REVISION, load_approved_manifest
    proposal = (Path(__file__).resolve().parents[2] / "docs" / "datasets" /
                "w2-public-pilot-fast-track-proposal-2026-10-25.md")
    try:
        artifact = load_approved_manifest(proposal).get(key)
    except (OSError, UnicodeError, ValueError):
        return False
    if artifact is None:
        return False
    prefix = f"/splunk/attack_data/{REVISION}/"
    source = urlsplit(spec.source_reference)
    target = urlsplit(spec.artifact_reference or "")
    source_dir = artifact.path.rsplit("/", 1)[0] + "/"
    return (source.scheme == "https" and source.hostname == "raw.githubusercontent.com"
            and source.path.startswith(prefix + source_dir)
            and source.path.endswith((".yml", ".yaml"))
            and target.scheme == "https"
            and target.hostname == "media.githubusercontent.com"
            and target.path == "/media" + prefix + artifact.path)


def _nonblank(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("value must be nonblank without surrounding whitespace")
    return value


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("timestamp must have an explicit UTC offset")
    return value


def _reference(value: str) -> str:
    _nonblank(value)
    parsed = urlsplit(value)
    if parsed.scheme not in {"https", "homelab"} or not parsed.netloc:
        raise ValueError("source references need an absolute https or homelab URI")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("source references must not contain credentials or URL tokens")
    return value


def _relative_ref(value: str) -> str:
    _nonblank(value)
    if "\\" in value or ":" in value or "\x00" in value:
        raise ValueError("private reference must use safe forward-slash components")
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in {".", "..", ""} for part in value.split("/")):
        raise ValueError("private reference must be relative without dot components")
    return value


def _is_link(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def _reject_link_ancestors(path: Path) -> None:
    if any(_is_link(ancestor) for ancestor in (path, *path.parents)):
        raise ValueError("storage root must not traverse a link or junction")


def safe_private_file(root: Path, reference: str) -> Path:
    """Resolve a regular file below a trusted root; reject traversal and links."""

    _relative_ref(reference)
    _reject_link_ancestors(root)
    if not root.is_dir() or _is_link(root):
        raise ValueError("private root must be an existing real directory")
    current = root
    for part in reference.split("/"):
        current = current / part
        if _is_link(current):
            raise ValueError("private reference must not traverse a link or junction")
    resolved_root = root.resolve(strict=True)
    resolved = current.resolve(strict=True)
    if not resolved.is_relative_to(resolved_root) or not resolved.is_file():
        raise ValueError("private reference must resolve to a regular file inside its root")
    return resolved


def file_size_sha256(path: Path) -> tuple[int, str]:
    """Hash exact persisted bytes and fail if file metadata changes during reading."""

    before = path.stat()
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or size != after.st_size:
        raise ValueError("artifact changed while it was being hashed")
    return size, digest.hexdigest()


class RegistryModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CandidateSpec(RegistryModel):
    candidate_id: str
    source_kind: Literal["public", "homelab"]
    source_reference: str
    artifact_reference: str | None = None
    upstream_revision: str
    license_status: Literal["unknown", "identified", "conflicting"] = "unknown"
    license_name: str | None = None
    license_evidence_refs: tuple[str, ...] = ()
    collection_operator: str | None = None
    sensors: tuple[str, ...] | None = None
    log_sources: tuple[str, ...] | None = None
    telemetry_format: str | None = None
    collection_id: str | None = None
    run_id: str | None = None
    template_id: str | None = None
    parent_dataset_id: str | None = None
    scenario_family: str | None = None
    environment_candidate: Literal["A", "B", "unknown"]
    provisional_role: Role

    @field_validator("candidate_id")
    @classmethod
    def valid_id(cls, value: str) -> str:
        if not _ID.fullmatch(value):
            raise ValueError("candidate ID must be a stable simple identifier")
        return value

    @field_validator("source_reference", "artifact_reference")
    @classmethod
    def valid_reference(cls, value: str | None) -> str | None:
        return None if value is None else _reference(value)

    @field_validator("license_evidence_refs")
    @classmethod
    def valid_license_refs(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("license evidence references must be unique")
        return tuple(_reference(value) for value in values)

    @field_validator(
        "upstream_revision", "license_name", "collection_operator", "telemetry_format",
        "collection_id", "run_id", "template_id", "parent_dataset_id", "scenario_family",
    )
    @classmethod
    def valid_text(cls, value: str | None) -> str | None:
        return None if value is None else _nonblank(value)

    @field_validator("sensors", "log_sources")
    @classmethod
    def valid_list(cls, values: tuple[str, ...] | None) -> tuple[str, ...] | None:
        if values is None:
            return None
        if not values or len(values) != len(set(values)):
            raise ValueError("known sensor/log-source lists must be nonempty and unique")
        return tuple(_nonblank(value) for value in values)

    @model_validator(mode="after")
    def role_and_license(self) -> CandidateSpec:
        expected_environment = {"a_candidate": "A", "b_reserved": "B",
                                "metadata_reserved": "unknown", "unassigned": "unknown"}
        if self.environment_candidate != expected_environment[self.provisional_role]:
            raise ValueError("candidate environment must match the provisional role")
        if self.candidate_id == "O1" and self.provisional_role != "metadata_reserved":
            raise ValueError("O1 must remain metadata-only and reserved")
        if self.candidate_id in {"O2", "O5", "H1"} and self.provisional_role != "a_candidate":
            raise ValueError("O2, O5, and H1 are proposed A candidates")
        if self.candidate_id in {"B1", "B2", "B3"} and self.provisional_role != "b_reserved":
            raise ValueError("B1-B3 must remain B-reserved")
        if self.candidate_id == "H1" and self.source_kind != "homelab":
            raise ValueError("H1 is a proposed homelab capture")
        if self.candidate_id in {"O1", "O2", "O5", "B1", "B2", "B3"} and self.source_kind != "public":
            raise ValueError("this catalog candidate must retain its public source kind")
        references = " ".join(filter(None, (self.source_reference, self.artifact_reference))).casefold()
        if (self.candidate_id.startswith("D026-") and
                not _d026_public_a_candidate(self)):
            raise ValueError("D-026 candidates require an exact approved public artifact")
        if ("splunk/attack_data" in references and self.provisional_role != "b_reserved"
                and not _d026_public_a_candidate(self)):
            raise ValueError("Splunk Attack Data is reserved for B screening")
        if "goldensamladfsmailaccess" in references and self.provisional_role != "metadata_reserved":
            raise ValueError("Golden SAML remains metadata-only and reserved")
        if self.license_status == "identified" and (not self.license_name or not self.license_evidence_refs):
            raise ValueError("identified license needs its name and evidence")
        if self.license_status == "conflicting" and len(self.license_evidence_refs) < 2:
            raise ValueError("conflicting license needs both evidence references")
        if self.license_status == "unknown" and self.license_name is not None:
            raise ValueError("unknown license cannot have an asserted name")
        return self


class RightsReview(RegistryModel):
    reviewer: str
    reviewed_at_utc: datetime
    intended_use: IntendedUse
    permission_scope: str
    evidence_ref: str
    evidence_sha256: str

    @field_validator("reviewer", "permission_scope")
    @classmethod
    def valid_text(cls, value: str) -> str:
        return _nonblank(value)

    @field_validator("reviewed_at_utc")
    @classmethod
    def valid_time(cls, value: datetime) -> datetime:
        return _utc(value)

    @field_validator("evidence_ref")
    @classmethod
    def valid_private_ref(cls, value: str) -> str:
        return _relative_ref(value)

    @field_validator("evidence_sha256")
    @classmethod
    def valid_hash(cls, value: str) -> str:
        if not _SHA256.fullmatch(value):
            raise ValueError("evidence hash must be lowercase SHA-256")
        return value


class MetadataAuthorization(RegistryModel):
    authorizer: str
    authorized_at_utc: datetime
    evidence_ref: str
    evidence_sha256: str
    fields: tuple[str, ...]

    @field_validator("authorizer")
    @classmethod
    def valid_authorizer(cls, value: str) -> str:
        return _nonblank(value)

    @field_validator("authorized_at_utc")
    @classmethod
    def valid_time(cls, value: datetime) -> datetime:
        return _utc(value)

    @field_validator("evidence_ref")
    @classmethod
    def valid_ref(cls, value: str) -> str:
        return _relative_ref(value)

    @field_validator("evidence_sha256")
    @classmethod
    def valid_hash(cls, value: str) -> str:
        if not _SHA256.fullmatch(value):
            raise ValueError("authorization hash must be lowercase SHA-256")
        return value

    @field_validator("fields")
    @classmethod
    def valid_fields(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value or tuple(sorted(set(value))) != value or not set(value) <= _PROTECTED_METADATA:
            raise ValueError("authorization fields must name sorted protected metadata")
        return value


def _enrichment_changes(before: CandidateSpec, after: CandidateSpec) -> set[str]:
    changes = {name for name in CandidateSpec.model_fields if getattr(before, name) != getattr(after, name)}
    if not changes or not changes <= _ENRICHABLE:
        raise ValueError("enrichment may only add verified source metadata")
    if any(getattr(before, name) is not None for name in changes):
        raise ValueError("known source metadata is immutable; conflicting updates require separate review")
    return changes


class MetadataRevision(RegistryModel):
    record_version: int = Field(ge=2, strict=True)
    before: CandidateSpec
    after: CandidateSpec
    reviewer: str
    reviewed_at_utc: datetime
    reason: str
    evidence_refs: tuple[str, ...]
    authorization: MetadataAuthorization | None = None

    @field_validator("reviewer", "reason")
    @classmethod
    def valid_text(cls, value: str) -> str:
        return _nonblank(value)

    @field_validator("reviewed_at_utc")
    @classmethod
    def valid_time(cls, value: datetime) -> datetime:
        return _utc(value)

    @field_validator("evidence_refs")
    @classmethod
    def valid_evidence(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if not values or len(values) != len(set(values)):
            raise ValueError("enrichment requires distinct evidence references")
        return tuple(_reference(value) for value in values)

    @model_validator(mode="after")
    def valid_change(self) -> MetadataRevision:
        changes = _enrichment_changes(self.before, self.after)
        protected = tuple(sorted(changes & _PROTECTED_METADATA))
        if protected:
            if self.authorization is None or self.authorization.fields != protected:
                raise ValueError("protected metadata requires scoped private authorization")
            if self.authorization.authorized_at_utc > self.reviewed_at_utc:
                raise ValueError("authorization must precede metadata review")
        elif self.authorization is not None:
            raise ValueError("authorization must identify a protected metadata change")
        return self


class AuditEntry(RegistryModel):
    version: int = Field(ge=1, strict=True)
    action: str
    resulting_state: Lifecycle
    actor: str
    at_utc: datetime
    reason: str | None = None

    @field_validator("action", "actor", "reason")
    @classmethod
    def valid_text(cls, value: str | None) -> str | None:
        return None if value is None else _nonblank(value)

    @field_validator("at_utc")
    @classmethod
    def valid_time(cls, value: datetime) -> datetime:
        return _utc(value)


class SourceRecord(CandidateSpec):
    lifecycle: Lifecycle
    permission_status: Permission = "unknown"
    rights_review: RightsReview | None = None
    acquisition_custodian: str | None = None
    acquisition_method: str | None = None
    acquired_at_utc: datetime | None = None
    raw_artifact_ref: str | None = None
    persisted_size: int | None = Field(default=None, ge=0, strict=True)
    persisted_sha256: str | None = None
    record_version: int = Field(ge=1, strict=True)
    audit_history: tuple[AuditEntry, ...]
    metadata_history: tuple[MetadataRevision, ...] = ()

    @model_serializer(mode="wrap")
    def serialize_record(self, handler):
        data = handler(self)
        if not self.metadata_history:
            data.pop("metadata_history", None)
        return data

    @field_validator("acquisition_custodian", "acquisition_method")
    @classmethod
    def valid_text(cls, value: str | None) -> str | None:
        return None if value is None else _nonblank(value)

    @field_validator("acquired_at_utc")
    @classmethod
    def valid_time(cls, value: datetime | None) -> datetime | None:
        return None if value is None else _utc(value)

    @field_validator("raw_artifact_ref")
    @classmethod
    def valid_raw_ref(cls, value: str | None) -> str | None:
        return None if value is None else _relative_ref(value)

    @field_validator("persisted_sha256")
    @classmethod
    def valid_hash(cls, value: str | None) -> str | None:
        if value is not None and not _SHA256.fullmatch(value):
            raise ValueError("artifact hash must be lowercase SHA-256")
        return value

    @model_validator(mode="after")
    def consistent_state(self) -> SourceRecord:
        if not self.audit_history or len(self.audit_history) != self.record_version or any(
            event.version != index for index, event in enumerate(self.audit_history, 1)
        ):
            raise ValueError("audit history must contain every record version")
        if self.audit_history[-1].resulting_state != self.lifecycle:
            raise ValueError("latest audit state must match lifecycle")
        action_states = {
            "register": "candidate", "begin_rights_review": "pending_rights",
            "approve_acquisition": "approved_for_acquisition",
            "register_artifact": "acquired_verified", "quarantine": "quarantined",
            "reject": "rejected",
        }
        if any(
            (event.action == "enrich_metadata" and event.resulting_state not in {"candidate", "pending_rights"})
            or (event.action != "enrich_metadata" and action_states.get(event.action) != event.resulting_state)
            for event in self.audit_history
        ):
            raise ValueError("audit action and lifecycle state disagree")
        allowed = {
            "candidate": {"candidate", "pending_rights", "quarantined", "rejected"},
            "pending_rights": {"pending_rights", "approved_for_acquisition", "quarantined", "rejected"},
            "approved_for_acquisition": {"acquired_verified", "quarantined", "rejected"},
            "acquired_verified": {"quarantined", "rejected"},
            "quarantined": set(),
            "rejected": set(),
        }
        if self.audit_history[0].action != "register" or self.audit_history[0].resulting_state != "candidate":
            raise ValueError("audit history must begin with candidate registration")
        if any(
            current.resulting_state not in allowed[previous.resulting_state]
            for previous, current in zip(self.audit_history, self.audit_history[1:])
        ):
            raise ValueError("audit history contains an invalid lifecycle transition")
        if any(
            current.at_utc < previous.at_utc
            for previous, current in zip(self.audit_history, self.audit_history[1:])
        ):
            raise ValueError("audit timestamps must not move backwards")
        changes = [event for event in self.audit_history if event.action == "enrich_metadata"]
        if len(changes) != len(self.metadata_history):
            raise ValueError("metadata revisions must match enrichment audit entries")
        for index, (event, revision) in enumerate(zip(changes, self.metadata_history)):
            if (revision.record_version != event.version or revision.reviewer != event.actor
                    or revision.reviewed_at_utc != event.at_utc or revision.reason != event.reason):
                raise ValueError("metadata revision and audit entry disagree")
            if index and revision.before != self.metadata_history[index - 1].after:
                raise ValueError("metadata revision history is discontinuous")
        if self.metadata_history and self.metadata_history[-1].after != self.candidate_spec():
            raise ValueError("current candidate metadata does not match its revision history")
        acquisition = (
            self.acquisition_custodian, self.acquisition_method, self.acquired_at_utc,
            self.raw_artifact_ref, self.persisted_size, self.persisted_sha256,
        )
        if any(value is not None for value in acquisition) and not all(value is not None for value in acquisition):
            raise ValueError("acquisition fields must be all present or all absent")
        if self.lifecycle == "acquired_verified" and not all(value is not None for value in acquisition):
            raise ValueError("acquired record needs a verified local artifact")
        if self.lifecycle == "acquired_verified" and self.artifact_reference is None:
            raise ValueError("acquired record needs an exact upstream or capture artifact reference")
        if self.acquired_at_utc is not None and self.rights_review is not None:
            if self.acquired_at_utc < self.rights_review.reviewed_at_utc:
                raise ValueError("artifact acquisition must follow the recorded rights review")
        if self.lifecycle not in {"acquired_verified", "quarantined", "rejected"} and any(
            value is not None for value in acquisition
        ):
            raise ValueError("unacquired lifecycle cannot claim artifact bytes")
        if self.lifecycle in {"approved_for_acquisition", "acquired_verified"}:
            if self.permission_status != "cleared" or self.rights_review is None:
                raise ValueError("approval needs an evidence-backed rights review")
            approval_events = [event for event in self.audit_history if event.action == "approve_acquisition"]
            if len(approval_events) != 1 or self.rights_review.reviewed_at_utc > approval_events[0].at_utc:
                raise ValueError("rights review date must precede its registration")
            legacy_use = "internal_a_development" if self.provisional_role == "a_candidate" else "restricted_b_screening"
            if (self.provisional_role not in {"a_candidate", "b_reserved"}
                    or self.rights_review.intended_use not in {"acquisition_only", legacy_use}):
                raise ValueError("rights review acquisition use must match the reserved role")
        if self.lifecycle in {"candidate", "pending_rights"} and (
            self.permission_status != "unknown" or self.rights_review is not None
        ):
            raise ValueError("unreviewed candidate cannot claim rights clearance")
        if self.lifecycle == "rejected" and self.permission_status != "blocked":
            raise ValueError("rejected record must have blocked permission")
        if self.provisional_role == "metadata_reserved" and (
            self.rights_review is not None or any(value is not None for value in acquisition)
        ):
            raise ValueError("metadata-reserved content cannot be acquired")
        return self

    def candidate_spec(self) -> CandidateSpec:
        return CandidateSpec.model_validate({name: getattr(self, name) for name in CandidateSpec.model_fields})


@dataclass(frozen=True, slots=True)
class SourceRegistry:
    records: tuple[SourceRecord, ...] = ()
    revision: int = 0
    predecessor_sha256: str | None = None

    def __post_init__(self) -> None:
        ids = tuple(record.candidate_id for record in self.records)
        if ids != tuple(sorted(set(ids))) or type(self.revision) is not int or self.revision < 0:
            raise ValueError("registry records must be sorted and uniquely identified")
        if self.revision == 0 and (self.records or self.predecessor_sha256 is not None):
            raise ValueError("empty registry cannot claim a predecessor")
        if (self.revision <= 1 and self.predecessor_sha256 is not None) or (
            self.revision > 1 and self.predecessor_sha256 is None
        ):
            raise ValueError("noninitial registry revisions need a predecessor hash")
        if self.predecessor_sha256 is not None and (
            not isinstance(self.predecessor_sha256, str)
            or not _SHA256.fullmatch(self.predecessor_sha256)
        ):
            raise ValueError("invalid predecessor hash")

    @property
    def sha256(self) -> str:
        return hashlib.sha256(canonical_bytes(self._payload())).hexdigest()

    def _payload(self) -> dict[str, object]:
        records = []
        for record in self.records:
            item = record.model_dump(mode="json")
            records.append(item)
        return {
            "schema_version": FORMAT_VERSION,
            "revision": self.revision,
            "predecessor_sha256": self.predecessor_sha256,
            "records": records,
        }

    def serialize(self) -> bytes:
        return canonical_bytes({"payload": self._payload(), "sha256": self.sha256})

    @classmethod
    def deserialize(cls, content: bytes) -> SourceRegistry:
        try:
            envelope = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("source manifest is not valid UTF-8 JSON") from exc
        if not isinstance(envelope, dict) or set(envelope) != {"payload", "sha256"}:
            raise ValueError("source manifest envelope is invalid")
        payload = envelope["payload"]
        if not isinstance(payload, dict) or set(payload) != {
            "schema_version", "revision", "predecessor_sha256", "records"
        } or payload["schema_version"] != FORMAT_VERSION:
            raise ValueError("source manifest payload is invalid")
        if not isinstance(envelope["sha256"], str) or not _SHA256.fullmatch(envelope["sha256"]):
            raise ValueError("source manifest digest is invalid")
        if hashlib.sha256(canonical_bytes(payload)).hexdigest() != envelope["sha256"]:
            raise ValueError("source manifest SHA-256 mismatch")
        if type(payload["revision"]) is not int or not isinstance(payload["records"], list):
            raise ValueError("source manifest revision or records are invalid")
        registry = cls(
            records=tuple(SourceRecord.model_validate(item) for item in payload["records"]),
            revision=payload["revision"],
            predecessor_sha256=payload["predecessor_sha256"],
        )
        if registry.serialize() != content:
            raise ValueError("source manifest is not canonical or was modified")
        return registry

    def get(self, candidate_id: str) -> SourceRecord:
        for record in self.records:
            if record.candidate_id == candidate_id:
                return record
        raise KeyError(candidate_id)

    def _updated(self, record: SourceRecord) -> SourceRegistry:
        items = {item.candidate_id: item for item in self.records}
        items[record.candidate_id] = record
        return SourceRegistry(
            tuple(items[key] for key in sorted(items)), self.revision + 1,
            self.sha256 if self.revision else None,
        )

    def register(self, spec: CandidateSpec, *, actor: str, at_utc: datetime) -> SourceRegistry:
        _nonblank(actor)
        _utc(at_utc)
        try:
            previous = self.get(spec.candidate_id)
        except KeyError:
            previous = None
        if previous is not None:
            if previous.candidate_spec() == spec:
                return self
            raise ValueError("conflicting registration for existing candidate ID")
        record = SourceRecord(
            **spec.model_dump(), lifecycle="candidate", record_version=1,
            audit_history=(AuditEntry(version=1, action="register", resulting_state="candidate",
                                      actor=actor, at_utc=at_utc),),
        )
        return self._updated(record)

    def _transition(
        self, candidate_id: str, *, lifecycle: Lifecycle, action: str,
        actor: str, at_utc: datetime, reason: str | None = None,
        changes: dict[str, object] | None = None,
    ) -> SourceRegistry:
        old = self.get(candidate_id)
        _nonblank(actor)
        _utc(at_utc)
        if reason is not None:
            _nonblank(reason)
        data = old.model_dump(mode="json")
        data.update(changes or {})
        data.update(lifecycle=lifecycle, record_version=old.record_version + 1)
        data["audit_history"] = [
            *(entry.model_dump(mode="json") for entry in old.audit_history),
            AuditEntry(version=old.record_version + 1, action=action, resulting_state=lifecycle,
                       actor=actor, at_utc=at_utc, reason=reason).model_dump(mode="json"),
        ]
        return self._updated(SourceRecord.model_validate(data))

    def begin_rights_review(self, candidate_id: str, *, actor: str, at_utc: datetime) -> SourceRegistry:
        if self.get(candidate_id).lifecycle != "candidate":
            raise ValueError("rights review can begin only for a candidate")
        return self._transition(candidate_id, lifecycle="pending_rights", action="begin_rights_review",
                                actor=actor, at_utc=at_utc)

    def enrich_metadata(
        self, candidate_id: str, *, updates: dict[str, object], reviewer: str,
        reviewed_at_utc: datetime, reason: str, evidence_refs: tuple[str, ...],
        private_root: Path, authorization_ref: str | None = None,
        authorizer: str | None = None, authorized_at_utc: datetime | None = None,
    ) -> SourceRegistry:
        """Append verified, fill-only metadata before rights approval or acquisition."""

        old = self.get(candidate_id)
        if old.lifecycle not in {"candidate", "pending_rights"}:
            raise ValueError("metadata enrichment is limited to pre-approval records")
        if not isinstance(updates, dict) or not updates or not set(updates) <= _ENRICHABLE:
            raise ValueError("updates must name only enrichable source metadata")
        before = old.candidate_spec()
        candidate_data = before.model_dump(mode="python")
        candidate_data.update(updates)
        after = CandidateSpec.model_validate(candidate_data)
        if before == after:
            if any(getattr(before, name) is None for name in updates):
                raise ValueError("unknown metadata requires a newly verified value")
            return self  # Exact repeat does not create a false audit event.
        changes = _enrichment_changes(before, after)
        protected = tuple(sorted(changes & _PROTECTED_METADATA))
        if any(value is not None for value in (authorization_ref, authorizer, authorized_at_utc)) and not all(
            value is not None for value in (authorization_ref, authorizer, authorized_at_utc)
        ):
            raise ValueError("authorization reference, authorizer and UTC time must be supplied together")
        authorization = None
        if protected:
            if authorization_ref is None or authorizer is None or authorized_at_utc is None:
                raise ValueError("protected metadata requires scoped private authorization")
            size, digest = file_size_sha256(safe_private_file(private_root, authorization_ref))
            if size == 0:
                raise ValueError("metadata authorization file must not be empty")
            authorization = MetadataAuthorization(
                authorizer=authorizer, authorized_at_utc=authorized_at_utc,
                evidence_ref=authorization_ref, evidence_sha256=digest, fields=protected,
            )
        elif authorization_ref is not None:
            raise ValueError("authorization may accompany only protected metadata")
        revision = MetadataRevision(
            record_version=old.record_version + 1, before=before, after=after,
            reviewer=reviewer, reviewed_at_utc=reviewed_at_utc, reason=reason,
            evidence_refs=evidence_refs, authorization=authorization,
        )
        return self._transition(
            candidate_id, lifecycle=old.lifecycle, action="enrich_metadata",
            actor=reviewer, at_utc=reviewed_at_utc, reason=reason,
            changes={**{name: getattr(after, name) for name in changes},
                     "metadata_history": [*(entry.model_dump(mode="json") for entry in old.metadata_history),
                                          revision.model_dump(mode="json")]},
        )

    def verify_metadata_authorizations(self, candidate_id: str, *, private_root: Path) -> None:
        for revision in self.get(candidate_id).metadata_history:
            authorization = revision.authorization
            if authorization is None:
                continue
            size, digest = file_size_sha256(safe_private_file(private_root, authorization.evidence_ref))
            if size == 0 or digest != authorization.evidence_sha256:
                raise ValueError("metadata authorization SHA-256 mismatch")

    def approve_acquisition(
        self, candidate_id: str, *, private_root: Path, evidence_ref: str,
        reviewer: str, permission_scope: str, reviewed_at_utc: datetime,
        recorded_at_utc: datetime,
    ) -> SourceRegistry:
        old = self.get(candidate_id)
        if old.lifecycle != "pending_rights" or old.provisional_role not in {"a_candidate", "b_reserved"}:
            raise ValueError("only reviewed A candidates or B-reserved sources can be approved")
        self.verify_metadata_authorizations(candidate_id, private_root=private_root)
        if not old.license_evidence_refs:
            raise ValueError("approval needs recorded license evidence as well as artifact permission")
        evidence_size, evidence_hash = file_size_sha256(safe_private_file(private_root, evidence_ref))
        if evidence_size == 0:
            raise ValueError("rights evidence file must not be empty")
        review = RightsReview(
            reviewer=reviewer, reviewed_at_utc=reviewed_at_utc,
            intended_use="acquisition_only",
            permission_scope=permission_scope, evidence_ref=evidence_ref,
            evidence_sha256=evidence_hash,
        )
        return self._transition(
            candidate_id, lifecycle="approved_for_acquisition", action="approve_acquisition",
            actor=reviewer, at_utc=recorded_at_utc,
            changes={"permission_status": "cleared", "rights_review": review.model_dump(mode="json")},
        )

    def register_artifact(
        self, candidate_id: str, *, raw_root: Path, private_root: Path, raw_ref: str,
        custodian: str, method: str, acquired_at_utc: datetime,
        recorded_at_utc: datetime,
    ) -> SourceRegistry:
        old = self.get(candidate_id)
        if old.lifecycle != "approved_for_acquisition" or old.rights_review is None:
            raise ValueError("artifact registration requires prior rights approval")
        self.verify_rights_evidence(candidate_id, private_root=private_root)
        self.verify_metadata_authorizations(candidate_id, private_root=private_root)
        size, digest = file_size_sha256(safe_private_file(raw_root, raw_ref))
        return self._transition(
            candidate_id, lifecycle="acquired_verified", action="register_artifact",
            actor=custodian, at_utc=recorded_at_utc,
            changes={"acquisition_custodian": custodian, "acquisition_method": method,
                     "acquired_at_utc": acquired_at_utc, "raw_artifact_ref": raw_ref,
                     "persisted_size": size, "persisted_sha256": digest},
        )

    def verify_rights_evidence(self, candidate_id: str, *, private_root: Path) -> None:
        review = self.get(candidate_id).rights_review
        if review is None:
            raise ValueError("no approved rights evidence is recorded")
        size, digest = file_size_sha256(safe_private_file(private_root, review.evidence_ref))
        if size == 0 or digest != review.evidence_sha256:
            raise ValueError("rights evidence SHA-256 mismatch")

    def verify_artifact(self, candidate_id: str, *, raw_root: Path, private_root: Path) -> None:
        record = self.get(candidate_id)
        if record.lifecycle != "acquired_verified" or record.raw_artifact_ref is None:
            raise ValueError("candidate has no acquired verified artifact")
        self.verify_rights_evidence(candidate_id, private_root=private_root)
        self.verify_metadata_authorizations(candidate_id, private_root=private_root)
        size, digest = file_size_sha256(safe_private_file(raw_root, record.raw_artifact_ref))
        if (size, digest) != (record.persisted_size, record.persisted_sha256):
            raise ValueError("persisted artifact size or SHA-256 mismatch")

    def quarantine(self, candidate_id: str, *, actor: str, at_utc: datetime, reason: str) -> SourceRegistry:
        if self.get(candidate_id).lifecycle in {"quarantined", "rejected"}:
            raise ValueError("quarantined or rejected record needs separate owner disposition")
        return self._transition(candidate_id, lifecycle="quarantined", action="quarantine",
                                actor=actor, at_utc=at_utc, reason=reason)

    def reject(self, candidate_id: str, *, actor: str, at_utc: datetime, reason: str) -> SourceRegistry:
        if self.get(candidate_id).lifecycle == "rejected":
            raise ValueError("rejected record is terminal")
        return self._transition(candidate_id, lifecycle="rejected", action="reject",
                                actor=actor, at_utc=at_utc, reason=reason,
                                changes={"permission_status": "blocked"})

    def export_a_development_solo(
        self, *, candidate_id: str, private_root: Path, raw_root: Path,
        trusted_solo_head_sha256: str, partition: Literal["train", "validation"],
        trusted_public_intake_head_sha256: str | None = None,
    ) -> bytes:
        """Explicit D-020 opt-in; emit metadata only after a separate solo decision."""

        from .solo_development_authorization import verify_solo_development_authorization

        if candidate_id.startswith("D026-"):
            if trusted_public_intake_head_sha256 is None:
                raise PermissionError("D-026 A use needs a separately held intake head")
            from .public_pilot_intake import PublicPilotIntake

            artifact_key = candidate_id.removeprefix("D026-")
            store = PublicPilotIntake(raw_root.parent.parent)
            record = self.get(candidate_id)
            if (raw_root.resolve() != store.raw.resolve()
                    or record.raw_artifact_ref != f"{artifact_key}.log"
                    or record.persisted_sha256 != store.manifest[artifact_key].sha256
                    or record.persisted_size != store.manifest[artifact_key].size):
                raise PermissionError("D-026 raw source does not match exact intake")
            decision = verify_solo_development_authorization(
                self, candidate_id, private_root=private_root, raw_root=raw_root,
                trusted_head_sha256=trusted_solo_head_sha256, partition=partition,
                _d026_exact_bytes_replayed=True,
            )
            replay = store.verify_one(
                artifact_key, trusted_head_sha256=trusted_public_intake_head_sha256)
            store.pin_current_head(observed_head_sha256=replay["audit_head_sha256"])
            return canonical_bytes({
                "manifest_sha256": self.sha256,
                "purpose": "a_development_pilot", "partition": partition,
                "review_mode": "solo_owner",
                "public_intake_head_sha256": replay["audit_head_sha256"],
                "a_artifacts": [{
                    "candidate_id": candidate_id,
                    "artifact_reference": record.artifact_reference,
                    "artifact_sha256": record.persisted_sha256,
                    "solo_decision_id": decision.decision_id,
                    "solo_decision_sha256": decision.sha256,
                }],
            })

        decision = verify_solo_development_authorization(
            self, candidate_id, private_root=private_root, raw_root=raw_root,
            trusted_head_sha256=trusted_solo_head_sha256, partition=partition,
        )
        record = self.get(candidate_id)
        return canonical_bytes({
            "manifest_sha256": self.sha256,
            "purpose": "a_development_pilot",
            "partition": partition,
            "review_mode": "solo_owner",
            "a_artifacts": [{
                "candidate_id": candidate_id,
                "artifact_reference": record.artifact_reference,
                "artifact_sha256": record.persisted_sha256,
                "solo_decision_id": decision.decision_id,
                "solo_decision_sha256": decision.sha256,
            }],
        })

    def export_a_development(
        self, *, candidate_id: str | None = None, private_root: Path | None = None,
        raw_root: Path | None = None, trusted_authorization_sha256: str | None = None,
    ) -> bytes:
        """Expose no raw paths; flag unresolved A lineage and exclude B/O1 entirely.

        The no-argument form remains a denied preparatory inventory. A specific
        export requires a custodian-pinned authorization head in controlled
        private storage, exact source/rights/artifact bytes, and a reviewed A
        disposition. This emits metadata only, not raw bytes or an OS grant.
        """

        if candidate_id is not None:
            if private_root is None or raw_root is None or trusted_authorization_sha256 is None:
                raise PermissionError("A export needs controlled roots and a trusted decision head")
            from .source_authorization import verify_source_authorization

            decision = verify_source_authorization(
                self, candidate_id, required_use="a_development_export",
                private_root=private_root, raw_root=raw_root,
                trusted_head_sha256=trusted_authorization_sha256,
            )
            record = self.get(candidate_id)
            return canonical_bytes({
                "manifest_sha256": self.sha256,
                "a_artifacts": [{
                    "candidate_id": candidate_id,
                    "artifact_reference": record.artifact_reference,
                    "artifact_sha256": record.persisted_sha256,
                    "authorization_decision_id": decision.decision_id,
                    "authorization_sha256": decision.sha256,
                }],
                "pending_a_lineage_review": [],
            })

        pending = []
        for item in self.records:
            if item.provisional_role != "a_candidate" or item.lifecycle != "acquired_verified":
                continue
            unknown = [
                name for name in ("collection_operator", "collection_id", "run_id", "template_id")
                if getattr(item, name) is None
            ]
            pending.append({"candidate_id": item.candidate_id, "manual_lineage_review_required": True,
                            "unknown_lineage_fields": unknown})
        return canonical_bytes({"manifest_sha256": self.sha256, "a_artifacts": [],
                                "pending_a_lineage_review": pending})


def save_private_manifest(registry: SourceRegistry, private_root: Path) -> Path:
    """Stage, sync and publish a complete manifest without replacing an existing one."""

    _reject_link_ancestors(private_root)
    if private_root.exists() and (_is_link(private_root) or not private_root.is_dir()):
        raise ValueError("private root must not be a link or regular file")
    private_root.mkdir(parents=True, exist_ok=True)
    manifest_dir = private_root / "source-manifests"
    if manifest_dir.exists() and (_is_link(manifest_dir) or not manifest_dir.is_dir()):
        raise ValueError("manifest directory must not be a link or regular file")
    manifest_dir.mkdir(exist_ok=True)
    if registry.revision > 1:
        previous = load_private_manifest(private_root, registry.predecessor_sha256 or "")
        _check_successor(previous, registry)
    path = manifest_dir / f"{registry.sha256}.json"
    content = registry.serialize()
    if _is_link(path):
        raise ValueError("existing manifest path is a link or junction")
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError("existing manifest path contains different or unsafe bytes")
        return path
    staged: Path | None = None
    try:
        descriptor, name = tempfile.mkstemp(prefix=".pending-", suffix=".tmp", dir=manifest_dir)
        staged = Path(name)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if staged.read_bytes() != content or SourceRegistry.deserialize(staged.read_bytes()) != registry:
            raise ValueError("staged manifest failed byte or digest verification")
        try:
            # A same-filesystem hard link creates the final name only if absent.
            os.link(staged, path)
        except FileExistsError:
            if _is_link(path) or path.read_bytes() != content:
                raise ValueError("existing manifest path contains different or unsafe bytes") from None
        if os.name != "nt":
            try:
                descriptor = os.open(manifest_dir, os.O_RDONLY)
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
            except OSError as exc:
                if exc.errno not in {errno.EINVAL, errno.ENOTSUP, errno.EBADF}:
                    raise
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
    return path


def load_private_manifest(private_root: Path, digest: str) -> SourceRegistry:
    if not _SHA256.fullmatch(digest):
        raise ValueError("manifest ID must be lowercase SHA-256")
    path = safe_private_file(private_root, f"source-manifests/{digest}.json")
    registry = SourceRegistry.deserialize(path.read_bytes())
    if registry.sha256 != digest:
        raise ValueError("manifest filename and content digest disagree")
    current = registry
    visited = {digest}
    while current.predecessor_sha256 is not None:
        previous_digest = current.predecessor_sha256
        if previous_digest in visited:
            raise ValueError("source manifest predecessor cycle")
        visited.add(previous_digest)
        previous_path = safe_private_file(private_root, f"source-manifests/{previous_digest}.json")
        previous = SourceRegistry.deserialize(previous_path.read_bytes())
        if previous.sha256 != previous_digest:
            raise ValueError("source manifest predecessor filename mismatch")
        _check_successor(previous, current)
        current = previous
    return registry


def _check_successor(previous: SourceRegistry, current: SourceRegistry) -> None:
    """Require one append-only record change for each manifest revision."""

    if current.revision != previous.revision + 1 or current.predecessor_sha256 != previous.sha256:
        raise ValueError("source manifest predecessor or revision mismatch")
    before = {item.candidate_id: item for item in previous.records}
    after = {item.candidate_id: item for item in current.records}
    if not before.keys() <= after.keys():
        raise ValueError("source manifest removed a candidate")
    changed = [candidate_id for candidate_id in after if before.get(candidate_id) != after[candidate_id]]
    if len(changed) != 1:
        raise ValueError("source manifest revision must change exactly one candidate")
    new = after[changed[0]]
    old = before.get(changed[0])
    if old is None:
        if new.record_version != 1 or new.lifecycle != "candidate":
            raise ValueError("new candidate must begin at registration version one")
    else:
        if new.record_version != old.record_version + 1 or new.audit_history[:-1] != old.audit_history:
            raise ValueError("source manifest changed audit history")
        event = new.audit_history[-1]
        if event.action == "enrich_metadata":
            if (new.lifecycle != old.lifecycle or len(new.metadata_history) != len(old.metadata_history) + 1
                    or new.metadata_history[:-1] != old.metadata_history
                    or new.metadata_history[-1].before != old.candidate_spec()
                    or new.metadata_history[-1].after != new.candidate_spec()):
                raise ValueError("source manifest changed metadata without an audited successor")
            preserved = (
                "permission_status", "rights_review", "acquisition_custodian", "acquisition_method",
                "acquired_at_utc", "raw_artifact_ref", "persisted_size", "persisted_sha256",
            )
            if any(getattr(new, field) != getattr(old, field) for field in preserved):
                raise ValueError("metadata enrichment changed rights or acquired artifact state")
        elif new.candidate_spec() != old.candidate_spec() or new.metadata_history != old.metadata_history:
            raise ValueError("source manifest changed candidate metadata without enrichment")
    if old is not None and old.rights_review is not None and new.rights_review != old.rights_review:
        raise ValueError("source manifest changed historical rights evidence")
    immutable_acquisition = (
        "acquisition_custodian", "acquisition_method", "acquired_at_utc",
        "raw_artifact_ref", "persisted_size", "persisted_sha256",
    )
    if old is not None and old.persisted_sha256 is not None and any(
        getattr(new, field) != getattr(old, field) for field in immutable_acquisition
    ):
        raise ValueError("source manifest changed historical acquired artifact identity")
