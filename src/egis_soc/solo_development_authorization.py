"""D-020 opt-in, development-only source authorization.

This is a separate decision namespace from SourceAuthorizationDecision v1. A
trusted head and private evidence custody must be supplied independently; a
content hash or name alone does not authenticate a human or grant OS access.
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

from .integrity import canonical_bytes
from .source_registry import (
    SourceRegistry, _is_link, _nonblank, _reference, _reject_link_ancestors,
    _relative_ref, _utc, file_size_sha256, load_private_manifest, safe_private_file,
)


SOLO_AUTHORIZATION_VERSION = "w2-solo-development-pilot-1"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z][A-Za-z0-9._-]{0,63}\Z")


class SoloDevelopmentDecision(BaseModel):
    """One source-specific, append-only owner decision, never a W7 grant."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decision_id: str
    version: int
    predecessor_sha256: str | None = None
    state: Literal["pending", "approved", "rejected", "revoked"]
    candidate_id: str
    source_manifest_sha256: str
    artifact_reference: str
    artifact_sha256: str
    owner_id: str
    review_mode: Literal["solo_owner"] = "solo_owner"
    purpose: Literal["a_development_pilot"] = "a_development_pilot"
    partition: Literal["train", "validation"]
    rights_scope: Literal["a_development"] = "a_development"
    raw_redistribution: Literal[False] = False
    approval_reference: str
    approval_sha256: str
    rights_reference: str
    rights_sha256: str
    lineage_reference: str
    lineage_sha256: str
    custody_reference: str
    custody_sha256: str
    boundary_reference: str
    boundary_sha256: str
    evidence_id_policy_reference: str
    evidence_id_policy_sha256: str
    limitations: str
    decided_at_utc: datetime
    revoked_by: str | None = None
    revocation_reference: str | None = None
    revocation_sha256: str | None = None

    @field_validator("decision_id", "candidate_id")
    @classmethod
    def valid_id(cls, value: str) -> str:
        if not isinstance(value, str) or not _ID.fullmatch(value):
            raise ValueError("solo decision IDs must be stable simple identifiers")
        return value

    @field_validator("version")
    @classmethod
    def valid_version(cls, value: int) -> int:
        if type(value) is not int or value < 1:
            raise ValueError("solo decision version must be positive")
        return value

    @field_validator("source_manifest_sha256", "artifact_sha256", "predecessor_sha256",
                     "approval_sha256", "rights_sha256", "lineage_sha256",
                     "custody_sha256", "boundary_sha256", "evidence_id_policy_sha256",
                     "revocation_sha256")
    @classmethod
    def valid_digest(cls, value: str | None) -> str | None:
        if value is not None and (not isinstance(value, str) or not _SHA256.fullmatch(value)):
            raise ValueError("solo decision digests must be lowercase SHA-256")
        return value

    @field_validator("artifact_reference")
    @classmethod
    def valid_artifact(cls, value: str) -> str:
        return _reference(value)

    @field_validator("owner_id", "revoked_by", "limitations")
    @classmethod
    def valid_text(cls, value: str | None) -> str | None:
        return None if value is None else _nonblank(value)

    @field_validator("approval_reference", "rights_reference", "lineage_reference",
                     "custody_reference", "boundary_reference", "evidence_id_policy_reference",
                     "revocation_reference")
    @classmethod
    def valid_reference(cls, value: str | None) -> str | None:
        return None if value is None else _relative_ref(value)

    @field_validator("decided_at_utc")
    @classmethod
    def valid_time(cls, value: datetime) -> datetime:
        return _utc(value)

    @model_validator(mode="after")
    def valid_decision(self) -> SoloDevelopmentDecision:
        if (self.version == 1) != (self.predecessor_sha256 is None):
            raise ValueError("solo predecessor/version mismatch")
        if self.state == "revoked" and not all((self.revoked_by,
                self.revocation_reference, self.revocation_sha256)):
            raise ValueError("solo revocation requires actor and evidence")
        return self

    @property
    def sha256(self) -> str:
        return hashlib.sha256(canonical_bytes(self.model_dump(mode="json"))).hexdigest()

    def serialize(self) -> bytes:
        return canonical_bytes({"schema_version": SOLO_AUTHORIZATION_VERSION,
                                "payload": self.model_dump(mode="json"), "sha256": self.sha256})

    @classmethod
    def deserialize(cls, content: bytes) -> SoloDevelopmentDecision:
        try:
            envelope = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("solo decision is not valid UTF-8 JSON") from exc
        if (not isinstance(envelope, dict)
                or set(envelope) != {"schema_version", "payload", "sha256"}
                or envelope["schema_version"] != SOLO_AUTHORIZATION_VERSION):
            raise ValueError("solo decision envelope is invalid")
        decision = cls.model_validate(envelope["payload"])
        if envelope["sha256"] != decision.sha256 or content != decision.serialize():
            raise ValueError("solo decision is noncanonical or changed")
        return decision


def _directory(private_root: Path, candidate_id: str, *, create: bool) -> Path:
    if not isinstance(candidate_id, str) or not _ID.fullmatch(candidate_id):
        raise ValueError("invalid candidate ID")
    _reject_link_ancestors(private_root)
    if not private_root.is_dir() or _is_link(private_root):
        raise ValueError("controlled private root is missing or unsafe")
    directory = private_root / "solo-development-decisions" / candidate_id
    if create:
        for path in (directory.parent, directory):
            if path.exists() and (_is_link(path) or not path.is_dir()):
                raise ValueError("solo decision directory is unsafe")
            path.mkdir(exist_ok=True)
    if not directory.is_dir() or _is_link(directory):
        raise ValueError("solo decision directory is missing or unsafe")
    return directory


def _check_successor(previous: SoloDevelopmentDecision,
                     current: SoloDevelopmentDecision) -> None:
    if current.predecessor_sha256 != previous.sha256 or current.version != previous.version + 1:
        raise ValueError("solo predecessor/version mismatch")
    fixed = ("decision_id", "candidate_id", "source_manifest_sha256",
             "artifact_reference", "artifact_sha256", "owner_id", "purpose", "partition")
    if any(getattr(current, name) != getattr(previous, name) for name in fixed):
        raise ValueError("solo revision changed immutable scope")
    if current.decided_at_utc <= previous.decided_at_utc:
        raise ValueError("solo decision time did not advance")
    if previous.state in {"rejected", "revoked"} or (
            previous.state == "approved" and current.state != "revoked"):
        raise ValueError("solo lifecycle transition is invalid")


def load_solo_development_head(private_root: Path, candidate_id: str,
                               trusted_head_sha256: str) -> SoloDevelopmentDecision:
    if not isinstance(trusted_head_sha256, str) or not _SHA256.fullmatch(trusted_head_sha256):
        raise ValueError("trusted solo head must be SHA-256")
    directory = _directory(private_root, candidate_id, create=False)
    files = tuple(directory.iterdir())
    if not files or any(path.suffix != ".json" or not _SHA256.fullmatch(path.stem)
                        or _is_link(path) or not path.is_file() for path in files):
        raise ValueError("solo decision directory contains missing or unsafe records")
    decisions: dict[str, SoloDevelopmentDecision] = {}
    for path in files:
        safe = safe_private_file(private_root,
                                 f"solo-development-decisions/{candidate_id}/{path.name}")
        decision = SoloDevelopmentDecision.deserialize(safe.read_bytes())
        if decision.sha256 != path.stem or decision.candidate_id != candidate_id:
            raise ValueError("solo filename or candidate binding mismatch")
        decisions[decision.sha256] = decision
        for reference, digest in (
            (decision.approval_reference, decision.approval_sha256),
            (decision.rights_reference, decision.rights_sha256),
            (decision.lineage_reference, decision.lineage_sha256),
            (decision.custody_reference, decision.custody_sha256),
            (decision.boundary_reference, decision.boundary_sha256),
            (decision.evidence_id_policy_reference, decision.evidence_id_policy_sha256),
        ):
            _verify_reference(private_root, reference, digest)
        if decision.state == "revoked":
            _verify_reference(private_root, decision.revocation_reference,
                              decision.revocation_sha256)
    predecessors = {item.predecessor_sha256 for item in decisions.values()
                    if item.predecessor_sha256 is not None}
    if set(decisions) - predecessors != {trusted_head_sha256}:
        raise ValueError("solo head is stale, missing or forked")
    current = decisions[trusted_head_sha256]
    seen: set[str] = set()
    while True:
        if current.sha256 in seen:
            raise ValueError("solo decision cycle")
        seen.add(current.sha256)
        if current.predecessor_sha256 is None:
            if current.version != 1:
                raise ValueError("solo chain root is invalid")
            break
        previous = decisions.get(current.predecessor_sha256)
        if previous is None:
            raise ValueError("solo predecessor is missing")
        _check_successor(previous, current)
        current = previous
    if len(seen) != len(decisions):
        raise ValueError("solo chain has an orphan or fork")
    return decisions[trusted_head_sha256]


def save_solo_development_decision(decision: SoloDevelopmentDecision,
                                   private_root: Path) -> Path:
    decision = SoloDevelopmentDecision.model_validate(decision.model_dump(mode="python"))
    directory = _directory(private_root, decision.candidate_id, create=True)
    target = directory / f"{decision.sha256}.json"
    content = decision.serialize()
    if target.exists():
        if target.read_bytes() != content:
            raise ValueError("solo decision digest collision")
        load_solo_development_head(private_root, decision.candidate_id, decision.sha256)
        return target
    if tuple(directory.iterdir()):
        previous = load_solo_development_head(private_root, decision.candidate_id,
                                               decision.predecessor_sha256 or "")
        _check_successor(previous, decision)
    elif decision.version != 1 or decision.predecessor_sha256 is not None:
        raise ValueError("first solo decision must be version one")
    descriptor, name = tempfile.mkstemp(prefix=".pending-", suffix=".tmp", dir=directory)
    staged = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if staged.read_bytes() != content:
            raise ValueError("staged solo decision changed")
        os.link(staged, target)
    finally:
        staged.unlink(missing_ok=True)
    return target


def _verify_reference(private_root: Path, reference: str | None,
                      expected_sha256: str | None) -> None:
    if reference is None or expected_sha256 is None:
        raise PermissionError("solo decision evidence is incomplete")
    size, digest = file_size_sha256(safe_private_file(private_root, reference))
    if not size or digest != expected_sha256:
        raise PermissionError("solo decision evidence is absent or changed")


def verify_solo_development_authorization(
    registry: SourceRegistry, candidate_id: str, *, private_root: Path,
    raw_root: Path, trusted_head_sha256: str, partition: Literal["train", "validation"],
    _d026_exact_bytes_replayed: bool = False,
) -> SoloDevelopmentDecision:
    """Verify exact A source, current head, and private evidence on every use."""

    if candidate_id.startswith("D026-") and not _d026_exact_bytes_replayed:
        raise PermissionError("D-026 requires the access-logged public exporter")

    record = registry.get(candidate_id)
    if record.provisional_role != "a_candidate" or record.environment_candidate != "A":
        raise PermissionError("solo development cannot use O1, B, test or OOD sources")
    if record.lifecycle != "acquired_verified" or record.permission_status != "cleared":
        raise PermissionError("source is not acquired and rights-reviewed")
    manifest_dir = private_root / "source-manifests"
    if not manifest_dir.is_dir() or _is_link(manifest_dir):
        raise ValueError("source manifest directory is missing or unsafe")
    files = tuple(manifest_dir.iterdir())
    if not files or any(path.suffix != ".json" or not _SHA256.fullmatch(path.stem)
                        or _is_link(path) or not path.is_file() for path in files):
        raise ValueError("source manifest directory contains unsafe records")
    manifests = {path.stem: load_private_manifest(private_root, path.stem)
                 for path in files}
    predecessors = {item.predecessor_sha256 for item in manifests.values()
                    if item.predecessor_sha256 is not None}
    if set(manifests) - predecessors != {registry.sha256} or manifests[registry.sha256] != registry:
        raise ValueError("source manifest is not the unique current head")
    decision = load_solo_development_head(private_root, candidate_id, trusted_head_sha256)
    if decision.state != "approved" or decision.partition != partition:
        raise PermissionError("solo development use is not approved for this partition")
    if (decision.source_manifest_sha256 != registry.sha256
            or decision.artifact_reference != record.artifact_reference
            or decision.artifact_sha256 != record.persisted_sha256
            or decision.decided_at_utc < record.acquired_at_utc):
        raise PermissionError("solo decision does not bind current acquired source")
    if candidate_id.startswith("D026-"):
        from .public_pilot_activation import verify_d026_activation_review
        verify_d026_activation_review(decision, record, private_root)
    if _d026_exact_bytes_replayed:
        if not candidate_id.startswith("D026-"):
            raise PermissionError("public_replay_flag_for_non_public_source")
        # The D-026 exporter must run the access-logged exact-byte intake replay.
        registry.verify_rights_evidence(candidate_id, private_root=private_root)
        registry.verify_metadata_authorizations(candidate_id, private_root=private_root)
    else:
        registry.verify_artifact(candidate_id, raw_root=raw_root, private_root=private_root)
    for reference, digest in (
        (decision.approval_reference, decision.approval_sha256),
        (decision.rights_reference, decision.rights_sha256),
        (decision.lineage_reference, decision.lineage_sha256),
        (decision.custody_reference, decision.custody_sha256),
        (decision.boundary_reference, decision.boundary_sha256),
        (decision.evidence_id_policy_reference, decision.evidence_id_policy_sha256),
    ):
        _verify_reference(private_root, reference, digest)
    return decision
