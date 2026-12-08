"""Synthetic O5 staging-to-snapshot bridge; no W1 evidence identity is issued.

The bridge uses the W2-03 store's exclusive exact-byte snapshot writer and a
separate private staging table. Every bind/verify reloads the authoritative
synthetic manifest head and re-parses the registered ZIP. Real O5 is denied.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from egis_soc.evidence.evidence_store import SyntheticEvidenceStore, _source_fingerprint
from egis_soc.ingestion import _source_gate
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.o5_adapter import (
    MAX_ARCHIVE_BYTES, O5AccessDenied, O5AdapterError, StagedRecord,
    StagingBatch, _member_bytes, stage_o5_archive,
)
from egis_soc.source_registry import (
    SourceRegistry, _is_link, _reject_link_ancestors, load_private_manifest,
    safe_private_file,
)


BINDING_REVISION = "synthetic-o5-binding-v1"
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}\Z")
BindingStatus = Literal["bound", "already_bound", "quarantined"]


class BindingIntegrityError(ValueError):
    def __init__(self, reason_code: str):
        super().__init__(reason_code)
        self.reason_code = reason_code


@dataclass(frozen=True, slots=True)
class BindingOutcome:
    status: BindingStatus
    binding_key: str
    reason_code: str | None = None
    parser_reason: str | None = None
    snapshot_ref: str | None = None


@dataclass(frozen=True, slots=True)
class BoundSnapshot:
    binding_key: str  # Internal staging key, never an EvidenceEvent.evidence_id.
    kind: str
    candidate_id: str
    manifest_sha256: str
    source_fingerprint: str
    archive_sha256: str
    archive_length: int
    member_name: str
    member_sha256: str
    member_length: int
    ordinal: int
    member_offset: int
    record_length: int
    record_sha256: str
    locator_ref: str
    snapshot_ref: str
    parser_fingerprint: str
    parser_reason: str | None
    raw_bytes: bytes

    @property
    def accepted_for_staging(self) -> bool:
        return self.parser_reason is None


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _parser_fingerprint(record: StagedRecord) -> str:
    content = asdict(record)
    content.pop("raw_bytes")
    return _sha(canonical_bytes({"revision": BINDING_REVISION, "record": content}))


def _manifest_head(private_root: Path) -> SourceRegistry:
    _reject_link_ancestors(private_root)
    directory = private_root / "source-manifests"
    if not directory.is_dir() or _is_link(directory):
        raise BindingIntegrityError("manifest_missing_or_unsafe")
    entries = list(directory.iterdir())
    if not entries or len(entries) > 256:
        raise BindingIntegrityError("manifest_inventory_invalid")
    digests: set[str] = set()
    for path in entries:
        if path.name.startswith(".pending-"):
            continue  # Never reuse or remove an interrupted writer's staging file.
        if (_is_link(path) or not path.is_file() or path.suffix != ".json"
                or not _DIGEST.fullmatch(path.stem)):
            raise BindingIntegrityError("manifest_inventory_invalid")
        digests.add(path.stem)
    if not digests:
        raise BindingIntegrityError("manifest_inventory_invalid")
    try:
        registries = {digest: load_private_manifest(private_root, digest) for digest in digests}
    except (OSError, ValueError) as exc:
        raise BindingIntegrityError("manifest_corrupt") from exc
    maximum = max(item.revision for item in registries.values())
    heads = [item for item in registries.values() if item.revision == maximum]
    if len(heads) != 1:
        raise BindingIntegrityError("manifest_ambiguous_head")
    head = heads[0]
    lineage: set[str] = set()
    current = head
    while True:
        lineage.add(current.sha256)
        if current.predecessor_sha256 is None:
            break
        current = registries[current.predecessor_sha256]
    if lineage != digests:
        raise BindingIntegrityError("manifest_fork_or_orphan")
    return head


def _authoritative_source(candidate_id: str, *, expected_manifest: str,
                          source_private_root: Path, source_raw_root: Path,
                          ) -> tuple[SourceRegistry, str, bytes]:
    if not isinstance(expected_manifest, str) or not _DIGEST.fullmatch(expected_manifest):
        raise BindingIntegrityError("invalid_manifest_digest")
    registry = _manifest_head(source_private_root)
    if registry.sha256 != expected_manifest:
        raise BindingIntegrityError("manifest_changed")
    try:
        record = registry.get(candidate_id)
    except KeyError as exc:
        raise BindingIntegrityError("source_unknown") from exc
    gate = _source_gate(record)
    if gate is not None:
        raise BindingIntegrityError(gate)
    try:
        registry.verify_artifact(candidate_id, raw_root=source_raw_root,
                                 private_root=source_private_root)
        if record.raw_artifact_ref is None:
            raise ValueError("no registered artifact path")
        path = safe_private_file(source_raw_root, record.raw_artifact_ref)
        if path.stat().st_size > MAX_ARCHIVE_BYTES:
            raise ValueError("archive exceeds synthetic bound")
        archive = path.read_bytes()
    except (OSError, ValueError) as exc:
        raise BindingIntegrityError("source_artifact_invalid") from exc
    if (len(archive), _sha(archive)) != (record.persisted_size, record.persisted_sha256):
        raise BindingIntegrityError("source_artifact_invalid")
    return registry, _source_fingerprint(record), archive


def _reconstructed(batch: StagingBatch, record_index: int, *,
                   source_private_root: Path, source_raw_root: Path,
                   ) -> tuple[StagedRecord, str, int, int]:
    if not isinstance(batch, StagingBatch) or type(record_index) is not int:
        raise BindingIntegrityError("invalid_staging_input")
    registry, source_fingerprint, archive = _authoritative_source(
        batch.candidate_id, expected_manifest=batch.manifest_sha256,
        source_private_root=source_private_root, source_raw_root=source_raw_root)
    if batch.archive_sha256 != _sha(archive):
        raise BindingIntegrityError("archive_binding_mismatch")
    try:
        fresh = stage_o5_archive(
            archive, registry=registry, candidate_id=batch.candidate_id,
            member_name=batch.member_name, kind=batch.kind)
        member = _member_bytes(archive, batch.member_name)
    except O5AccessDenied as exc:
        raise BindingIntegrityError("source_restricted") from exc
    except (O5AdapterError, ValueError) as exc:
        raise BindingIntegrityError(f"archive_{exc}") from exc
    if not 0 <= record_index < len(fresh.records):
        raise BindingIntegrityError("record_not_found")
    if batch.member_sha256 != fresh.member_sha256:
        raise BindingIntegrityError("member_binding_mismatch")
    if not 0 <= record_index < len(batch.records):
        raise BindingIntegrityError("record_not_found")
    claimed = batch.records[record_index]
    record = fresh.records[record_index]
    if (claimed.locator.byte_offset, claimed.locator.byte_length,
            claimed.locator.ordinal) != (
                record.locator.byte_offset, record.locator.byte_length,
                record.locator.ordinal):
        raise BindingIntegrityError("record_range_mismatch")
    if claimed.locator.raw_sha256 != record.locator.raw_sha256:
        raise BindingIntegrityError("record_hash_mismatch")
    if batch != fresh:
        raise BindingIntegrityError("parser_binding_mismatch")
    ref = record.locator
    if (ref.byte_offset + ref.byte_length > len(member)
            or member[ref.byte_offset:ref.byte_offset + ref.byte_length] != record.raw_bytes
            or ref.raw_sha256 != _sha(record.raw_bytes)):
        raise BindingIntegrityError("record_range_mismatch")
    return record, source_fingerprint, len(archive), len(member)


class SyntheticO5BindingBridge:
    """Add an internal staging sidecar to an existing synthetic W2-03 store."""

    def __init__(self, store: SyntheticEvidenceStore):
        if not isinstance(store, SyntheticEvidenceStore):
            raise TypeError("store must be a SyntheticEvidenceStore")
        self.store = store
        self._db = store._db  # Shared private transaction and snapshot writer.
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS o5_stage_bindings (
                binding_key TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                locator_ref TEXT NOT NULL UNIQUE COLLATE NOCASE,
                candidate_id TEXT NOT NULL,
                manifest_sha256 TEXT NOT NULL,
                source_fingerprint TEXT NOT NULL,
                archive_sha256 TEXT NOT NULL,
                archive_length INTEGER NOT NULL,
                member_name TEXT NOT NULL,
                member_sha256 TEXT NOT NULL,
                member_length INTEGER NOT NULL,
                ordinal INTEGER NOT NULL,
                member_offset INTEGER NOT NULL,
                record_length INTEGER NOT NULL,
                record_sha256 TEXT NOT NULL,
                snapshot_ref TEXT NOT NULL UNIQUE COLLATE NOCASE,
                parser_revision TEXT NOT NULL,
                parser_fingerprint TEXT NOT NULL,
                parser_reason TEXT
            );
            CREATE TABLE IF NOT EXISTS o5_stage_attempts (
                attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
                binding_key TEXT NOT NULL,
                candidate_id TEXT NOT NULL,
                locator_ref TEXT NOT NULL,
                reason_code TEXT NOT NULL
            );
        """)

    def _audit(self, binding_key: str, candidate_id: str, locator_ref: str,
               reason: str) -> BindingOutcome:
        self._db.execute(
            "INSERT INTO o5_stage_attempts (binding_key, candidate_id, locator_ref, reason_code) "
            "VALUES (?, ?, ?, ?)",
            (binding_key if isinstance(binding_key, str) and _KEY.fullmatch(binding_key) else "<invalid>",
             candidate_id if isinstance(candidate_id, str) and _KEY.fullmatch(candidate_id) else "<invalid>",
             locator_ref if isinstance(locator_ref, str) and len(locator_ref) < 256 else "<invalid>", reason),
        )
        return BindingOutcome("quarantined", binding_key, reason_code=reason)

    def quarantine_reasons(self) -> tuple[str, ...]:
        return tuple(row[0] for row in self._db.execute(
            "SELECT reason_code FROM o5_stage_attempts ORDER BY attempt_id").fetchall())

    def bind(self, batch: StagingBatch, record_index: int, *, binding_key: str,
             source_private_root: Path, source_raw_root: Path) -> BindingOutcome:
        """Verify source-to-record ancestry before an exact private snapshot write."""

        candidate = batch.candidate_id if isinstance(batch, StagingBatch) else "<invalid>"
        locator_ref = (batch.records[record_index].locator.raw_ref
                       if isinstance(batch, StagingBatch) and type(record_index) is int
                       and 0 <= record_index < len(batch.records) else "<invalid>")
        if not isinstance(binding_key, str) or not _KEY.fullmatch(binding_key):
            return self._audit("<invalid>", candidate, locator_ref, "invalid_binding_key")
        try:
            record, source_fingerprint, archive_length, member_length = _reconstructed(
                batch, record_index, source_private_root=source_private_root,
                source_raw_root=source_raw_root)
        except BindingIntegrityError as exc:
            return self._audit(binding_key, candidate, locator_ref, exc.reason_code)
        ref = record.locator
        snapshot_ref = (f"o5-stage/{ref.archive_sha256}/{ref.member_sha256}/"
                        f"{ref.byte_offset}-{ref.byte_length}-{ref.raw_sha256}.bin")
        fingerprint = _parser_fingerprint(record)
        expected = (
            record.kind, ref.raw_ref, ref.candidate_id, ref.manifest_sha256, source_fingerprint,
            ref.archive_sha256, archive_length, ref.member_name, ref.member_sha256,
            member_length, ref.ordinal, ref.byte_offset, ref.byte_length,
            ref.raw_sha256, snapshot_ref, BINDING_REVISION, fingerprint,
            record.quarantine_reason,
        )
        self._db.execute("BEGIN IMMEDIATE")
        try:
            old = self._db.execute(
                "SELECT * FROM o5_stage_bindings WHERE binding_key = ?", (binding_key,)).fetchone()
            if old is not None:
                actual = tuple(old[name] for name in (
                    "kind", "locator_ref", "candidate_id", "manifest_sha256", "source_fingerprint",
                    "archive_sha256", "archive_length", "member_name", "member_sha256",
                    "member_length", "ordinal", "member_offset", "record_length",
                    "record_sha256", "snapshot_ref", "parser_revision", "parser_fingerprint",
                    "parser_reason"))
                if actual != expected:
                    outcome = self._audit(binding_key, candidate, ref.raw_ref, "binding_key_conflict")
                else:
                    try:
                        self._snapshot_bytes(old, record.raw_bytes)
                    except BindingIntegrityError as exc:
                        outcome = self._audit(binding_key, candidate, ref.raw_ref, exc.reason_code)
                    else:
                        outcome = BindingOutcome(
                            "quarantined" if record.quarantine_reason else "already_bound",
                            binding_key, reason_code=record.quarantine_reason,
                            parser_reason=record.quarantine_reason,
                            snapshot_ref=snapshot_ref)
                self._db.commit()
                return outcome
            duplicate = self._db.execute(
                "SELECT binding_key FROM o5_stage_bindings WHERE locator_ref = ? OR snapshot_ref = ?",
                (ref.raw_ref, snapshot_ref)).fetchone()
            if duplicate is not None:
                outcome = self._audit(binding_key, candidate, ref.raw_ref, "locator_conflict")
                self._db.commit()
                return outcome
            try:
                self.store._persist_bytes(snapshot_ref, record.raw_bytes, ref.raw_sha256)
                snapshot = safe_private_file(self.store.raw_root, snapshot_ref).read_bytes()
                if snapshot != record.raw_bytes:
                    raise BindingIntegrityError("snapshot_conflict")
            except (OSError, ValueError) as exc:
                outcome = self._audit(binding_key, candidate, ref.raw_ref, "snapshot_conflict")
                self._db.commit()
                return outcome
            self._db.execute(
                "INSERT INTO o5_stage_bindings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (binding_key, *expected))
            self._db.commit()
            return BindingOutcome("quarantined" if record.quarantine_reason else "bound",
                                  binding_key, reason_code=record.quarantine_reason,
                                  parser_reason=record.quarantine_reason,
                                  snapshot_ref=snapshot_ref)
        except Exception:
            self._db.rollback()
            raise

    def _snapshot_bytes(self, row, expected: bytes) -> bytes:
        try:
            raw = safe_private_file(self.store.raw_root, row["snapshot_ref"]).read_bytes()
        except (OSError, ValueError) as exc:
            raise BindingIntegrityError("snapshot_missing_or_unsafe") from exc
        if (len(raw) != row["record_length"] or _sha(raw) != row["record_sha256"]
                or raw != expected):
            raise BindingIntegrityError("snapshot_corrupt")
        return raw

    def verify(self, binding_key: str, *, source_private_root: Path,
               source_raw_root: Path) -> BoundSnapshot:
        """Reopen manifest, archive, member, record and snapshot; compare parser result."""

        if not isinstance(binding_key, str) or not _KEY.fullmatch(binding_key):
            raise BindingIntegrityError("invalid_binding_key")
        row = self._db.execute(
            "SELECT * FROM o5_stage_bindings WHERE binding_key = ?", (binding_key,)).fetchone()
        if row is None:
            raise BindingIntegrityError("unknown_binding_key")
        try:
            registry, fingerprint, archive = _authoritative_source(
                row["candidate_id"], expected_manifest=row["manifest_sha256"],
                source_private_root=source_private_root, source_raw_root=source_raw_root)
            if fingerprint != row["source_fingerprint"]:
                raise BindingIntegrityError("source_fingerprint_mismatch")
            if (len(archive), _sha(archive)) != (row["archive_length"], row["archive_sha256"]):
                raise BindingIntegrityError("archive_binding_mismatch")
            try:
                batch = stage_o5_archive(
                    archive, registry=registry, candidate_id=row["candidate_id"],
                    member_name=row["member_name"], kind=row["kind"])
                member = _member_bytes(archive, row["member_name"])
            except (O5AdapterError, O5AccessDenied, ValueError) as exc:
                raise BindingIntegrityError("archive_or_member_invalid") from exc
            if (len(member), batch.member_sha256) != (row["member_length"], row["member_sha256"]):
                raise BindingIntegrityError("member_binding_mismatch")
            ordinal = row["ordinal"]
            if not isinstance(ordinal, int) or not 1 <= ordinal <= len(batch.records):
                raise BindingIntegrityError("record_not_found")
            record = batch.records[ordinal - 1]
            ref = record.locator
            if (ref.raw_ref, ref.ordinal, ref.byte_offset, ref.byte_length, ref.raw_sha256) != (
                    row["locator_ref"], ordinal, row["member_offset"], row["record_length"],
                    row["record_sha256"]):
                raise BindingIntegrityError("record_range_mismatch")
            if (ref.byte_offset < 0 or ref.byte_offset + ref.byte_length > len(member)
                    or member[ref.byte_offset:ref.byte_offset + ref.byte_length] != record.raw_bytes):
                raise BindingIntegrityError("record_range_mismatch")
            if row["parser_revision"] != BINDING_REVISION or row["parser_fingerprint"] != _parser_fingerprint(record):
                raise BindingIntegrityError("parser_binding_mismatch")
            if row["parser_reason"] != record.quarantine_reason:
                raise BindingIntegrityError("parser_binding_mismatch")
            snapshot = self._snapshot_bytes(row, record.raw_bytes)
        except BindingIntegrityError as exc:
            self._audit(binding_key, row["candidate_id"], row["locator_ref"], exc.reason_code)
            raise
        return BoundSnapshot(
            binding_key, row["kind"], row["candidate_id"], row["manifest_sha256"],
            row["source_fingerprint"], row["archive_sha256"], row["archive_length"],
            row["member_name"], row["member_sha256"], row["member_length"],
            row["ordinal"], row["member_offset"], row["record_length"],
            row["record_sha256"], row["locator_ref"], row["snapshot_ref"],
            row["parser_fingerprint"], row["parser_reason"], snapshot)
