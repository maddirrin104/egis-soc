"""Separate, content-addressed W2-01 source-use decisions.

The private directory and trusted head digest must be controlled by a custodian
outside this module. A JSON file, a hash supplied by its own author, and a
reviewer name are not authentication of a human approval.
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
from egis_soc.source_registry import (
    SourceRegistry, _is_link, _nonblank, _reference, _reject_link_ancestors,
    _relative_ref, _utc, file_size_sha256, load_private_manifest, safe_private_file,
)


AUTHORIZATION_VERSION = "w2-01-source-authorization-1"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z][A-Za-z0-9._-]{0,63}\Z")
AuthorizationState = Literal["pending", "approved", "rejected", "revoked"]
AuthorizedUse = Literal["private_diagnostic", "a_development_export"]
RightsScope = Literal["unknown", "private_research_only", "a_development"]
LineageDisposition = Literal["unknown", "reviewed_for_a_pilot", "rejected"]
PrivacyCustodyStatus = Literal["unknown", "approved", "rejected"]


class SourceAuthorizationDecision(BaseModel):
    """One immutable decision revision for one exact registered artifact."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decision_id: str
    version: int
    predecessor_sha256: str | None = None
    state: AuthorizationState
    candidate_id: str
    source_manifest_sha256: str
    artifact_reference: str
    artifact_sha256: str
    authorized_use: AuthorizedUse
    rights_scope: RightsScope = "unknown"
    owner_id: str | None = None
    reviewer_id: str | None = None
    approval_reference: str | None = None
    approval_sha256: str | None = None
    rights_reference: str | None = None
    rights_sha256: str | None = None
    lineage_disposition: LineageDisposition = "unknown"
    lineage_reference: str | None = None
    lineage_sha256: str | None = None
    privacy_custody_reference: str | None = None
    privacy_custody_sha256: str | None = None
    privacy_custody_status: PrivacyCustodyStatus = "unknown"
    revoked_by: str | None = None
    revocation_reference: str | None = None
    revocation_sha256: str | None = None
    decided_at_utc: datetime

    @field_validator("decision_id", "candidate_id")
    @classmethod
    def valid_id(cls, value: str) -> str:
        if not isinstance(value, str) or not _ID.fullmatch(value):
            raise ValueError("authorization IDs must be stable simple identifiers")
        return value

    @field_validator("version")
    @classmethod
    def valid_version(cls, value: int) -> int:
        if type(value) is not int or value < 1:
            raise ValueError("authorization version must be positive")
        return value

    @field_validator("source_manifest_sha256", "artifact_sha256", "predecessor_sha256",
                     "approval_sha256", "rights_sha256", "lineage_sha256",
                     "privacy_custody_sha256", "revocation_sha256")
    @classmethod
    def valid_digest(cls, value: str | None) -> str | None:
        if value is not None and (not isinstance(value, str) or not _SHA256.fullmatch(value)):
            raise ValueError("authorization digests must be lowercase SHA-256")
        return value

    @field_validator("artifact_reference")
    @classmethod
    def valid_artifact(cls, value: str) -> str:
        return _reference(value)

    @field_validator("owner_id", "reviewer_id", "revoked_by")
    @classmethod
    def valid_actor(cls, value: str | None) -> str | None:
        return None if value is None else _nonblank(value)

    @field_validator("approval_reference", "rights_reference", "lineage_reference",
                     "privacy_custody_reference", "revocation_reference")
    @classmethod
    def valid_private_reference(cls, value: str | None) -> str | None:
        return None if value is None else _relative_ref(value)

    @field_validator("decided_at_utc")
    @classmethod
    def valid_time(cls, value: datetime) -> datetime:
        return _utc(value)

    @model_validator(mode="after")
    def valid_decision(self) -> SourceAuthorizationDecision:
        if (self.version == 1) != (self.predecessor_sha256 is None):
            raise ValueError("authorization predecessor/version mismatch")
        if self.state == "approved" and not all((
            self.owner_id, self.reviewer_id, self.approval_reference,
            self.approval_sha256, self.rights_reference, self.rights_sha256,
            self.lineage_reference, self.lineage_sha256,
            self.privacy_custody_reference, self.privacy_custody_sha256,
        )):
            raise ValueError("approved authorization requires complete review evidence")
        if self.state == "approved" and self.rights_scope == "unknown":
            raise ValueError("approved authorization requires an explicit rights scope")
        if (self.state == "approved" and self.authorized_use == "a_development_export"
                and self.lineage_disposition != "reviewed_for_a_pilot"):
            raise ValueError("A development requires a resolved pilot lineage disposition")
        if (self.state == "approved" and self.authorized_use == "a_development_export"
                and self.rights_scope != "a_development"):
            raise ValueError("A development needs an explicit rights scope")
        if self.state == "approved" and self.privacy_custody_status != "approved":
            raise ValueError("approved access needs approved privacy and custody controls")
        if (self.state == "approved" and self.authorized_use == "a_development_export"
                and self.owner_id == self.reviewer_id):
            raise ValueError("A development needs a distinct reviewer")
        if self.state == "revoked" and not all((
            self.revoked_by, self.revocation_reference, self.revocation_sha256,
        )):
            raise ValueError("revocation requires actor and evidence")
        return self

    @property
    def sha256(self) -> str:
        return hashlib.sha256(canonical_bytes(self.model_dump(mode="json"))).hexdigest()

    def serialize(self) -> bytes:
        return canonical_bytes({"schema_version": AUTHORIZATION_VERSION,
                                "payload": self.model_dump(mode="json"), "sha256": self.sha256})

    @classmethod
    def deserialize(cls, content: bytes) -> SourceAuthorizationDecision:
        try:
            envelope = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("authorization record is not valid UTF-8 JSON") from exc
        if (not isinstance(envelope, dict)
                or set(envelope) != {"schema_version", "payload", "sha256"}
                or envelope["schema_version"] != AUTHORIZATION_VERSION):
            raise ValueError("authorization envelope is invalid")
        decision = cls.model_validate(envelope["payload"])
        if envelope["sha256"] != decision.sha256 or content != decision.serialize():
            raise ValueError("authorization record is not canonical or has changed")
        return decision


def _decision_directory(private_root: Path, candidate_id: str, *, create: bool) -> Path:
    if not isinstance(candidate_id, str) or not _ID.fullmatch(candidate_id):
        raise ValueError("invalid source ID")
    _reject_link_ancestors(private_root)
    if not private_root.is_dir() or _is_link(private_root):
        raise ValueError("authorization requires an existing controlled private root")
    directory = private_root / "authorization-decisions" / candidate_id
    if create:
        for path in (directory.parent, directory):
            if path.exists() and (_is_link(path) or not path.is_dir()):
                raise ValueError("authorization directory is unsafe")
            path.mkdir(exist_ok=True)
    if not directory.is_dir() or _is_link(directory):
        raise ValueError("authorization decision directory is missing or unsafe")
    return directory


def _check_successor(previous: SourceAuthorizationDecision,
                     current: SourceAuthorizationDecision) -> None:
    if current.predecessor_sha256 != previous.sha256 or current.version != previous.version + 1:
        raise ValueError("authorization predecessor/version mismatch")
    fixed = ("decision_id", "candidate_id", "source_manifest_sha256",
             "artifact_reference", "artifact_sha256", "authorized_use")
    if any(getattr(current, name) != getattr(previous, name) for name in fixed):
        raise ValueError("authorization revision changed artifact or use")
    if current.decided_at_utc <= previous.decided_at_utc:
        raise ValueError("authorization decision time did not advance")
    if previous.state in {"rejected", "revoked"} or (
        previous.state == "approved" and current.state != "revoked"
    ):
        raise ValueError("authorization lifecycle transition is invalid")


def load_authorization_head(private_root: Path, candidate_id: str,
                            trusted_head_sha256: str) -> SourceAuthorizationDecision:
    """Require one complete chain and the separately pinned current head."""

    if not isinstance(trusted_head_sha256, str) or not _SHA256.fullmatch(trusted_head_sha256):
        raise ValueError("trusted authorization head must be SHA-256")
    directory = _decision_directory(private_root, candidate_id, create=False)
    files = tuple(directory.iterdir())
    if not files or any(path.suffix != ".json" or not _SHA256.fullmatch(path.stem)
                        or _is_link(path) or not path.is_file() for path in files):
        raise ValueError("authorization directory contains missing or unsafe records")
    decisions: dict[str, SourceAuthorizationDecision] = {}
    for path in files:
        safe = safe_private_file(private_root,
                                 f"authorization-decisions/{candidate_id}/{path.name}")
        decision = SourceAuthorizationDecision.deserialize(safe.read_bytes())
        if decision.sha256 != path.stem or decision.candidate_id != candidate_id:
            raise ValueError("authorization filename or source binding mismatch")
        decisions[decision.sha256] = decision
        if decision.state == "revoked":
            reference = decision.revocation_reference
            expected = decision.revocation_sha256
            if reference is None or expected is None:
                raise ValueError("revocation evidence is missing")
            size, digest = file_size_sha256(safe_private_file(private_root, reference))
            if not size or digest != expected:
                raise ValueError("revocation evidence is absent or changed")
    predecessors = {item.predecessor_sha256 for item in decisions.values()
                    if item.predecessor_sha256 is not None}
    heads = set(decisions) - predecessors
    if heads != {trusted_head_sha256}:
        raise ValueError("authorization head is missing, stale or forked")
    current = decisions[trusted_head_sha256]
    seen: set[str] = set()
    while True:
        if current.sha256 in seen:
            raise ValueError("authorization decision cycle")
        seen.add(current.sha256)
        if current.predecessor_sha256 is None:
            if current.version != 1:
                raise ValueError("authorization chain has an invalid root")
            break
        previous = decisions.get(current.predecessor_sha256)
        if previous is None:
            raise ValueError("authorization predecessor is missing")
        _check_successor(previous, current)
        current = previous
    if len(seen) != len(decisions):
        raise ValueError("authorization chain has an orphan or fork")
    return decisions[trusted_head_sha256]


def save_authorization_decision(decision: SourceAuthorizationDecision,
                                private_root: Path) -> Path:
    """Publish a decision without replacing old revisions; caller controls ACLs."""

    decision = SourceAuthorizationDecision.model_validate(decision.model_dump(mode="python"))
    directory = _decision_directory(private_root, decision.candidate_id, create=True)
    existing = tuple(directory.glob("*.json"))
    if existing:
        previous = load_authorization_head(private_root, decision.candidate_id,
                                           decision.predecessor_sha256 or "")
        _check_successor(previous, decision)
    elif decision.version != 1 or decision.predecessor_sha256 is not None:
        raise ValueError("first authorization decision must be version one")
    target = directory / f"{decision.sha256}.json"
    content = decision.serialize()
    if target.exists():
        if target.read_bytes() != content:
            raise ValueError("authorization digest collision")
        return target
    descriptor, name = tempfile.mkstemp(prefix=".pending-", suffix=".tmp", dir=directory)
    staged = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if staged.read_bytes() != content:
            raise ValueError("staged authorization bytes changed")
        os.link(staged, target)
    finally:
        staged.unlink(missing_ok=True)
    return target


def verify_source_authorization(
    registry: SourceRegistry, candidate_id: str, *, required_use: AuthorizedUse,
    private_root: Path, raw_root: Path, trusted_head_sha256: str,
) -> SourceAuthorizationDecision:
    """Validate a separately trusted decision and every bound source/evidence byte."""

    record = registry.get(candidate_id)
    if record.provisional_role != "a_candidate" or record.environment_candidate != "A":
        raise PermissionError("source is reserved outside Environment A")
    if record.lifecycle != "acquired_verified" or record.permission_status != "cleared":
        raise PermissionError("source is not acquired and rights-reviewed")
    manifest_dir = private_root / "source-manifests"
    if not manifest_dir.is_dir() or _is_link(manifest_dir):
        raise ValueError("controlled source manifest directory is missing or unsafe")
    manifest_files = tuple(manifest_dir.iterdir())
    if not manifest_files or any(path.suffix != ".json" or not _SHA256.fullmatch(path.stem)
                                 or _is_link(path) or not path.is_file() for path in manifest_files):
        raise ValueError("source manifest directory contains missing or unsafe records")
    manifests = {path.stem: load_private_manifest(private_root, path.stem)
                 for path in manifest_files}
    predecessors = {item.predecessor_sha256 for item in manifests.values()
                    if item.predecessor_sha256 is not None}
    if set(manifests) - predecessors != {registry.sha256} or manifests[registry.sha256] != registry:
        raise ValueError("source manifest is not the unique current controlled head")
    decision = load_authorization_head(private_root, candidate_id, trusted_head_sha256)
    if decision.state != "approved" or decision.authorized_use != required_use:
        raise PermissionError("source use is not currently approved")
    if (decision.source_manifest_sha256 != registry.sha256
            or decision.artifact_reference != record.artifact_reference
            or decision.artifact_sha256 != record.persisted_sha256):
        raise PermissionError("decision is not bound to the current source artifact")
    if decision.decided_at_utc < record.acquired_at_utc:
        raise PermissionError("authorization predates artifact acquisition")
    if required_use == "a_development_export" and decision.lineage_disposition != "reviewed_for_a_pilot":
        raise PermissionError("source lineage is unresolved")
    registry.verify_artifact(candidate_id, raw_root=raw_root, private_root=private_root)
    references = (
        (decision.approval_reference, decision.approval_sha256),
        (decision.rights_reference, decision.rights_sha256),
        (decision.lineage_reference, decision.lineage_sha256),
        (decision.privacy_custody_reference, decision.privacy_custody_sha256),
    )
    for reference, expected_digest in references:
        if reference is None or expected_digest is None:
            raise PermissionError("authorization evidence is incomplete")
        size, digest = file_size_sha256(safe_private_file(private_root, reference))
        if not size or digest != expected_digest:
            raise PermissionError("authorization evidence is absent or changed")
    return decision
