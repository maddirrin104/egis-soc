"""Private, synthetic W2-03 raw snapshots and caller-supplied evidence bindings.

This module does not generate evidence IDs or certify source truth. It uses the
approved W1-03 raw-byte SHA-256 meaning and invokes the W2-02 parser for every
accepted event. Filesystem ACLs and a trusted W2-01 registry remain external.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from egis_soc.ingestion import (
    PARSER_REVISION,
    JsonlRecord,
    RecordContext,
    _source_gate,
    ingest_jsonl_lines,
)
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.schemas import EvidenceEvent
from egis_soc.source_registry import (
    SourceRecord,
    SourceRegistry,
    _is_link,
    _reject_link_ancestors,
    _relative_ref,
    file_size_sha256,
    safe_private_file,
)


STORE_REVISION = "synthetic-evidence-store-v1"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
OutcomeStatus = Literal["accepted", "already_registered", "quarantined"]


@dataclass(frozen=True, slots=True)
class StoreOutcome:
    status: OutcomeStatus
    evidence_id: str
    event: EvidenceEvent | None = None
    reason_code: str | None = None
    snapshot_sha256: str | None = None
    byte_length: int | None = None
    duplicate_snapshot_review_required: bool = False


@dataclass(frozen=True, slots=True)
class QuarantineAudit:
    evidence_id: str
    candidate_id: str
    raw_message_ref: str
    reason_code: str
    claimed_sha256: str | None
    observed_sha256: str | None


class StoreIntegrityError(ValueError):
    """A persisted binding or byte snapshot failed a specific integrity check."""

    def __init__(self, reason_code: str):
        super().__init__(reason_code)
        self.reason_code = reason_code


def _nonblank(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _audit_text(value: object) -> str:
    if isinstance(value, str):
        return value
    return "<missing>" if value is None else "<invalid-type>"


def _ensure_root(root: Path) -> Path:
    _reject_link_ancestors(root)
    if root.exists() and (not root.is_dir() or _is_link(root)):
        raise ValueError("storage root must be a real directory")
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve(strict=True)


def _snapshot_path(root: Path, reference: str) -> Path:
    _relative_ref(reference)
    current = root
    parts = reference.split("/")
    for part in parts[:-1]:
        current = current / part
        if _is_link(current) or (current.exists() and not current.is_dir()):
            raise ValueError("raw reference traverses an unsafe directory")
        current.mkdir(exist_ok=True)
    target = current / parts[-1]
    if _is_link(target) or not target.resolve(strict=False).is_relative_to(root):
        raise ValueError("raw reference leaves its root or names a link")
    return target


def _source_fingerprint(source_record: SourceRecord) -> str:
    return hashlib.sha256(canonical_bytes(source_record.model_dump(mode="json"))).hexdigest()


def _event_fingerprint(event: EvidenceEvent) -> str:
    return hashlib.sha256(canonical_bytes(event.model_dump(mode="json"))).hexdigest()


class SyntheticEvidenceStore:
    """One private synthetic store; IDs are reserved, never generated.

    The database enforces one binding per supplied evidence ID within this
    store. That conservative collision guard is not an approved global ID
    namespace or generation algorithm.
    """

    def __init__(self, *, raw_root: Path, private_root: Path):
        self.raw_root = _ensure_root(raw_root)
        self.private_root = _ensure_root(private_root)
        if self.raw_root == self.private_root:
            raise ValueError("raw and private index roots must differ")
        database_path = self.private_root / "evidence-index.sqlite3"
        if _is_link(database_path):
            raise ValueError("private evidence index must not be a link")
        self._db = sqlite3.connect(database_path, timeout=5, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS evidence (
                evidence_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                incident_id TEXT NOT NULL,
                candidate_id TEXT NOT NULL,
                source_fingerprint TEXT NOT NULL,
                raw_ref TEXT NOT NULL UNIQUE COLLATE NOCASE,
                snapshot_sha256 TEXT NOT NULL,
                byte_length INTEGER NOT NULL,
                acquisition_method TEXT NOT NULL,
                parser_revision TEXT NOT NULL,
                event_fingerprint TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS quarantine (
                attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
                evidence_id TEXT NOT NULL,
                candidate_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                incident_id TEXT NOT NULL,
                raw_ref TEXT NOT NULL,
                reason_code TEXT NOT NULL,
                claimed_sha256 TEXT,
                observed_sha256 TEXT
            );
        """)

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> SyntheticEvidenceStore:
        return self

    def synthetic_accepted_index(self):
        """Open the separate policy-bound W2-03 synthetic accepted-event table."""

        from .accepted_evidence import SyntheticAcceptedEvidenceIndex

        return SyntheticAcceptedEvidenceIndex(self)

    def __exit__(self, _exc_type: object, _exc: object, _traceback: object) -> None:
        self.close()

    def _quarantine(
        self, context: RecordContext, reason: str, *, observed_sha256: str | None = None,
    ) -> StoreOutcome:
        self._db.execute(
            "INSERT INTO quarantine (evidence_id, candidate_id, tenant_id, incident_id, raw_ref, "
            "reason_code, claimed_sha256, observed_sha256) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (_audit_text(context.evidence_id), _audit_text(context.candidate_id),
             _audit_text(context.tenant_id), _audit_text(context.incident_id),
             _audit_text(context.raw_message_ref), reason,
             context.sha256 if isinstance(context.sha256, str) else None, observed_sha256),
        )
        return StoreOutcome("quarantined", _audit_text(context.evidence_id), reason_code=reason,
                            snapshot_sha256=observed_sha256)

    def quarantine_history(self, *, tenant_id: str, incident_id: str) -> tuple[QuarantineAudit, ...]:
        rows = self._db.execute(
            "SELECT evidence_id, candidate_id, raw_ref, reason_code, claimed_sha256, observed_sha256 "
            "FROM quarantine WHERE tenant_id = ? AND incident_id = ? ORDER BY attempt_id",
            (tenant_id, incident_id),
        ).fetchall()
        return tuple(QuarantineAudit(*row) for row in rows)

    def _persist_bytes(self, reference: str, raw_bytes: bytes, digest: str) -> int:
        target = _snapshot_path(self.raw_root, reference)
        if not target.exists():
            try:
                with target.open("xb") as stream:
                    stream.write(raw_bytes)
                    stream.flush()
                    os.fsync(stream.fileno())
            except FileExistsError:
                pass  # Another writer may have created it; verify exact bytes below.
        path = safe_private_file(self.raw_root, reference)
        size, observed = file_size_sha256(path)
        if size != len(raw_bytes) or observed != digest:
            raise StoreIntegrityError("snapshot_conflict")
        return size

    def _verified_event(self, row: sqlite3.Row, source_record: SourceRecord) -> EvidenceEvent:
        if row["source_fingerprint"] != _source_fingerprint(source_record):
            raise StoreIntegrityError("source_binding_mismatch")
        if row["parser_revision"] != PARSER_REVISION:
            raise StoreIntegrityError("parser_revision_mismatch")
        try:
            path = safe_private_file(self.raw_root, row["raw_ref"])
            size, digest = file_size_sha256(path)
            raw_bytes = path.read_bytes()
        except (OSError, ValueError) as exc:
            raise StoreIntegrityError("snapshot_missing_or_unsafe") from exc
        if (size, digest, len(raw_bytes)) != (
            row["byte_length"], row["snapshot_sha256"], row["byte_length"]
        ):
            raise StoreIntegrityError("snapshot_corrupt")
        if hashlib.sha256(raw_bytes).hexdigest() != row["snapshot_sha256"]:
            raise StoreIntegrityError("snapshot_corrupt")
        context = RecordContext(
            candidate_id=row["candidate_id"], evidence_id=row["evidence_id"],
            incident_id=row["incident_id"], tenant_id=row["tenant_id"],
            raw_message_ref=row["raw_ref"], sha256=row["snapshot_sha256"],
            acquisition_method=row["acquisition_method"],
        )
        result = ingest_jsonl_lines((JsonlRecord(raw_bytes, context),), source_record=source_record)
        if result.quarantined:
            raise StoreIntegrityError("stored_record_no_longer_valid")
        event = result.accepted[0].event
        if _event_fingerprint(event) != row["event_fingerprint"]:
            raise StoreIntegrityError("normalized_event_mismatch")
        return event

    def verify(
        self, evidence_id: str, *, tenant_id: str, incident_id: str,
        source_registry: SourceRegistry, source_raw_root: Path,
        source_private_root: Path,
    ) -> EvidenceEvent:
        """Fail closed on scope, source, raw-byte or normalized-event mismatch."""

        row = self._db.execute("SELECT * FROM evidence WHERE evidence_id = ?", (evidence_id,)).fetchone()
        if row is None:
            raise StoreIntegrityError("unknown_evidence_id")
        if (row["tenant_id"], row["incident_id"]) != (tenant_id, incident_id):
            raise StoreIntegrityError("scope_mismatch")
        try:
            source_record = source_registry.get(row["candidate_id"])
        except KeyError as exc:
            raise StoreIntegrityError("source_binding_missing") from exc
        if _source_gate(source_record) is not None:
            raise StoreIntegrityError("source_restricted")
        try:
            source_registry.verify_artifact(
                row["candidate_id"], raw_root=source_raw_root,
                private_root=source_private_root,
            )
        except (OSError, ValueError) as exc:
            raise StoreIntegrityError("source_artifact_invalid") from exc
        return self._verified_event(row, source_record)

    def register(
        self, raw_bytes: bytes, context: RecordContext, *,
        source_registry: SourceRegistry, source_raw_root: Path,
        source_private_root: Path,
    ) -> StoreOutcome:
        """Persist or verify one synthetic snapshot, then use W2-02 normalization."""

        if not isinstance(context, RecordContext) or not isinstance(source_registry, SourceRegistry):
            raise TypeError("context and source_registry must be validated workflow inputs")
        try:
            source_record = source_registry.get(context.candidate_id)
        except KeyError:
            return self._quarantine(context, "source_unknown")
        gate = _source_gate(source_record)
        if gate is not None:
            return self._quarantine(context, gate)
        try:
            source_registry.verify_artifact(
                context.candidate_id, raw_root=source_raw_root,
                private_root=source_private_root,
            )
        except (OSError, ValueError):
            return self._quarantine(context, "source_artifact_invalid")
        if type(raw_bytes) is not bytes:
            return self._quarantine(context, "invalid_raw_bytes")
        if not all(_nonblank(value) for value in (
            context.evidence_id, context.incident_id, context.tenant_id,
            context.candidate_id, context.acquisition_method,
        )):
            return self._quarantine(context, "invalid_identity")
        if context.acquisition_method != source_record.acquisition_method:
            return self._quarantine(context, "source_context_mismatch")
        try:
            _relative_ref(context.raw_message_ref)
        except ValueError:
            return self._quarantine(context, "unsafe_raw_reference")
        observed_sha = hashlib.sha256(raw_bytes).hexdigest()
        if not isinstance(context.sha256, str) or not _SHA256.fullmatch(context.sha256):
            return self._quarantine(context, "invalid_claimed_hash", observed_sha256=observed_sha)
        if observed_sha != context.sha256:
            return self._quarantine(context, "hash_mismatch", observed_sha256=observed_sha)

        self._db.execute("BEGIN IMMEDIATE")
        try:
            existing = self._db.execute(
                "SELECT * FROM evidence WHERE evidence_id = ?", (context.evidence_id,)
            ).fetchone()
            if existing is not None:
                expected = (
                    context.tenant_id, context.incident_id, context.candidate_id,
                    _source_fingerprint(source_record), context.raw_message_ref,
                    context.sha256, len(raw_bytes), context.acquisition_method,
                )
                actual = tuple(existing[key] for key in (
                    "tenant_id", "incident_id", "candidate_id", "source_fingerprint",
                    "raw_ref", "snapshot_sha256", "byte_length", "acquisition_method",
                ))
                if actual != expected:
                    outcome = self._quarantine(context, "identity_conflict", observed_sha256=observed_sha)
                else:
                    try:
                        event = self._verified_event(existing, source_record)
                    except StoreIntegrityError as exc:
                        outcome = self._quarantine(context, exc.reason_code, observed_sha256=observed_sha)
                    else:
                        outcome = StoreOutcome("already_registered", context.evidence_id, event=event,
                                               snapshot_sha256=observed_sha, byte_length=len(raw_bytes))
                self._db.commit()
                return outcome
            ref_owner = self._db.execute(
                "SELECT evidence_id FROM evidence WHERE raw_ref = ?", (context.raw_message_ref,)
            ).fetchone()
            if ref_owner is not None:
                outcome = self._quarantine(context, "raw_reference_conflict", observed_sha256=observed_sha)
                self._db.commit()
                return outcome
            try:
                length = self._persist_bytes(context.raw_message_ref, raw_bytes, observed_sha)
                persisted = safe_private_file(self.raw_root, context.raw_message_ref).read_bytes()
            except (OSError, ValueError, StoreIntegrityError):
                outcome = self._quarantine(context, "snapshot_conflict", observed_sha256=observed_sha)
                self._db.commit()
                return outcome
            parsed = ingest_jsonl_lines(
                (JsonlRecord(persisted, context),), source_record=source_record,
            )
            if parsed.quarantined:
                outcome = self._quarantine(
                    context, parsed.quarantined[0].reason_code, observed_sha256=observed_sha,
                )
                self._db.commit()
                return outcome
            event = parsed.accepted[0].event
            duplicate = self._db.execute(
                "SELECT 1 FROM evidence WHERE snapshot_sha256 = ? LIMIT 1",
                (observed_sha,),
            ).fetchone() is not None
            self._db.execute(
                "INSERT INTO evidence (evidence_id, tenant_id, incident_id, candidate_id, "
                "source_fingerprint, raw_ref, snapshot_sha256, byte_length, acquisition_method, "
                "parser_revision, event_fingerprint) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (context.evidence_id, context.tenant_id, context.incident_id,
                 context.candidate_id, _source_fingerprint(source_record),
                 context.raw_message_ref, observed_sha, length,
                 context.acquisition_method, PARSER_REVISION, _event_fingerprint(event)),
            )
            self._db.commit()
            return StoreOutcome("accepted", context.evidence_id, event=event,
                                snapshot_sha256=observed_sha, byte_length=length,
                                duplicate_snapshot_review_required=duplicate)
        except Exception:
            self._db.rollback()
            raise
