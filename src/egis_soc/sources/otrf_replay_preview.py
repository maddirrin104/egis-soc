"""In-memory OTRF ZIP and JSONL replay toward D-021, with no real activation.

The caller supplies bytes; this module never opens a source, allocates durable
IDs, persists evidence, or authorizes Environment A. An unknown member format
cannot be promoted through the JSONL path. Only synthetic scope bindings are
exposed until real custody, authorization, review, and audit gates exist.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import stat
import unicodedata
import zipfile
from dataclasses import dataclass

from egis_soc.sources.real_identity_preview import (
    POLICY_VERSION, _path, preview_scoped_id, preview_source_id,
)


MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_MEMBERS = 2048
MAX_TOTAL_MEMBER_BYTES = 128 * 1024 * 1024
MAX_RECORD_BYTES = 64 * 1024


class ReplayError(ValueError):
    """Unsafe archive or failed exact-byte integrity/replay check."""


@dataclass(frozen=True, slots=True)
class VerifiedZipMember:
    artifact_path: str
    upstream_revision: str
    artifact_sha256: str
    member_name: str
    member_sha256: str
    archive_bytes: bytes
    member_bytes: bytes


@dataclass(frozen=True, slots=True)
class OccurrenceLocator:
    candidate_id: str
    artifact_path: str
    upstream_revision: str
    artifact_sha256: str
    member_name: str
    member_sha256: str
    ordinal: int
    byte_offset: int
    byte_length: int
    raw_sha256: str

    def source_payload(self) -> dict[str, object]:
        return {
            "policy_version": POLICY_VERSION,
            "candidate_id": self.candidate_id,
            "repository": "github.com/otrf/security-datasets",
            "artifact_path": self.artifact_path,
            "upstream_revision": self.upstream_revision,
            "artifact_sha256": self.artifact_sha256,
            "member_name": self.member_name,
            "member_sha256": self.member_sha256,
            "record_kind": "jsonl_line",
            "ordinal": self.ordinal,
            "byte_offset": self.byte_offset,
            "byte_length": self.byte_length,
            "raw_sha256": self.raw_sha256,
        }


@dataclass(frozen=True, slots=True)
class PreparedOccurrence:
    locator: OccurrenceLocator
    raw_bytes: bytes
    source_id_preview: str


@dataclass(frozen=True, slots=True)
class QuarantinedOccurrence:
    locator: OccurrenceLocator
    reason_code: str


def _sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def validate_zip_member(
    archive_bytes: bytes, *, artifact_path: str, upstream_revision: str,
    expected_artifact_sha256: str, member_name: str,
    expected_member_sha256: str,
) -> VerifiedZipMember:
    """Verify full ZIP structure and CRCs, returning one exact decompressed member.

    This is a byte primitive, not source-use authorization or a format claim.
    Every member name is checked; no member is extracted to the filesystem.
    """

    if type(archive_bytes) is not bytes or not archive_bytes or len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise ReplayError("archive_size_or_type")
    if _sha(archive_bytes) != expected_artifact_sha256:
        raise ReplayError("artifact_sha256_mismatch")
    if (type(upstream_revision) is not str
            or not re.fullmatch(r"[0-9a-f]{40}", upstream_revision)
            or type(expected_member_sha256) is not str
            or not re.fullmatch(r"[0-9a-f]{64}", expected_member_sha256)):
        raise ReplayError("invalid_pinned_revision_or_member_digest")
    try:
        if _path(artifact_path) != artifact_path or _path(member_name) != member_name:
            raise ReplayError("noncanonical_artifact_or_member_path")
    except ValueError as exc:
        raise ReplayError("unsafe_artifact_or_member_path") from exc
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            infos = archive.infolist()
            if not infos or len(infos) > MAX_MEMBERS:
                raise ReplayError("member_count_limit")
            names: set[str] = set()
            total_size = 0
            selected: bytes | None = None
            for info in infos:
                name = info.filename
                try:
                    normalized = _path(name[:-1] if info.is_dir() else name)
                except ValueError as exc:
                    raise ReplayError("unsafe_member_name") from exc
                if normalized != (name[:-1] if info.is_dir() else name):
                    raise ReplayError("noncanonical_member_name")
                key = unicodedata.normalize("NFC", normalized).casefold()
                if key in names:
                    raise ReplayError("duplicate_or_casefold_member")
                names.add(key)
                if any(ord(char) > 127 for char in name) and not (info.flag_bits & 0x800):
                    raise ReplayError("unsupported_member_filename_encoding")
                mode = stat.S_IFMT(info.external_attr >> 16)
                if (info.flag_bits & 1 or info.compress_type not in
                        (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                        or mode not in (0, stat.S_IFREG, stat.S_IFDIR)
                        or (info.is_dir() and (info.file_size or info.compress_size))
                        or (info.is_dir() and mode == stat.S_IFREG)
                        or (not info.is_dir() and mode == stat.S_IFDIR)):
                    raise ReplayError("unsafe_member_type_or_compression")
                total_size += info.file_size
                if total_size > MAX_TOTAL_MEMBER_BYTES:
                    raise ReplayError("decompressed_size_limit")
            for info in infos:
                if info.is_dir():
                    continue
                parts: list[bytes] = []
                actual = 0
                with archive.open(info) as stream:
                    while chunk := stream.read(65536):
                        actual += len(chunk)
                        if actual > info.file_size or actual > MAX_TOTAL_MEMBER_BYTES:
                            raise ReplayError("member_size_mismatch")
                        if info.filename == member_name:
                            parts.append(chunk)
                if actual != info.file_size:
                    raise ReplayError("member_size_mismatch")
                if info.filename == member_name:
                    selected = b"".join(parts)
            if selected is None:
                raise ReplayError("member_not_found")
            if _sha(selected) != expected_member_sha256:
                raise ReplayError("member_sha256_mismatch")
            return VerifiedZipMember(artifact_path, upstream_revision,
                                     expected_artifact_sha256, member_name,
                                     expected_member_sha256, archive_bytes, selected)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, OSError, RuntimeError) as exc:
        raise ReplayError("corrupt_zip_or_crc") from exc


def _json_object_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    normalized: set[str] = set()
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        nfc_key = unicodedata.normalize("NFC", key)
        if nfc_key in normalized:
            raise ValueError("ambiguous_nfc_json_key")
        normalized.add(nfc_key)
        result[key] = value
    return result


def _reject_nonfinite(_value: str) -> object:
    raise ValueError("nonfinite_json")


def replay_jsonl_occurrence(
    member: VerifiedZipMember, *, candidate_id: str, ordinal: int,
    byte_offset: int, byte_length: int, expected_raw_sha256: str,
) -> PreparedOccurrence | QuarantinedOccurrence:
    """Reframe the full member and replay one exact physical JSONL occurrence.

    JSON syntax is checked solely to decide staging versus quarantine. No W1
    event, parser-derived fact, or scoped identity is created here.
    """

    if type(member) is not VerifiedZipMember or type(candidate_id) is not str:
        raise ReplayError("invalid_member_or_candidate")
    replayed_member = validate_zip_member(
        member.archive_bytes, artifact_path=member.artifact_path,
        upstream_revision=member.upstream_revision,
        expected_artifact_sha256=member.artifact_sha256,
        member_name=member.member_name,
        expected_member_sha256=member.member_sha256,
    )
    if replayed_member.member_bytes != member.member_bytes:
        raise ReplayError("member_replay_mismatch")
    if (type(ordinal) is not int or ordinal < 1 or type(byte_offset) is not int
            or byte_offset < 0 or type(byte_length) is not int or byte_length < 1):
        raise ReplayError("invalid_locator")
    data = member.member_bytes
    offset = 0
    number = 0
    raw: bytes | None = None
    while offset < len(data):
        end_lf = data.find(b"\n", offset)
        end = len(data) if end_lf < 0 else end_lf + 1
        number += 1
        if number == ordinal:
            if offset != byte_offset or end - offset != byte_length:
                raise ReplayError("locator_boundary_mismatch")
            raw = data[offset:end]
        offset = end
    if raw is None:
        raise ReplayError("locator_ordinal_missing")
    if _sha(raw) != expected_raw_sha256:
        raise ReplayError("record_sha256_mismatch")
    locator = OccurrenceLocator(candidate_id, member.artifact_path,
                                member.upstream_revision, member.artifact_sha256,
                                member.member_name, member.member_sha256, ordinal,
                                byte_offset, byte_length, expected_raw_sha256)
    try:
        source_id = preview_source_id(locator.source_payload())
    except ValueError as exc:
        raise ReplayError("identity_preimage_invalid") from exc
    if len(raw) > MAX_RECORD_BYTES:
        return QuarantinedOccurrence(locator, "record_byte_cap")
    if not raw.strip():
        return QuarantinedOccurrence(locator, "blank_jsonl_line")
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        return QuarantinedOccurrence(locator, "invalid_utf8")
    try:
        parsed = json.loads(decoded, object_pairs_hook=_json_object_pairs,
                            parse_constant=_reject_nonfinite)
    except (json.JSONDecodeError, ValueError) as exc:
        reason = (str(exc) if str(exc) in
                  {"duplicate_json_key", "ambiguous_nfc_json_key"} else "invalid_json")
        return QuarantinedOccurrence(locator, reason)
    if type(parsed) is not dict:
        return QuarantinedOccurrence(locator, "json_not_object")
    return PreparedOccurrence(locator, raw, source_id)


class SyntheticScopeBindings:
    """In-memory cross-scope negative-test seam; refuses all non-synthetic scope."""

    def __init__(self) -> None:
        self._by_source: dict[str, tuple[str, str, str, PreparedOccurrence]] = {}
        self._by_evidence: dict[str, tuple[str, str, PreparedOccurrence]] = {}
        self._by_locator: dict[tuple[str, str, str, int, int], str] = {}

    @staticmethod
    def _verify_record(record: PreparedOccurrence) -> None:
        if (_sha(record.raw_bytes) != record.locator.raw_sha256
                or len(record.raw_bytes) != record.locator.byte_length
                or preview_source_id(record.locator.source_payload()) != record.source_id_preview):
            raise ReplayError("prepared_record_changed")

    def bind(self, record: PreparedOccurrence, *, tenant_id: str, incident_id: str) -> str:
        if (type(record) is not PreparedOccurrence
                or not record.locator.candidate_id.startswith("SYN-")
                or type(tenant_id) is not str or type(incident_id) is not str
                or not tenant_id.startswith("SYN-")
                or not incident_id.startswith("SYN-")):
            raise PermissionError("synthetic-only scope preview")
        self._verify_record(record)
        locator_key = (record.locator.candidate_id, record.locator.artifact_sha256,
                       record.locator.member_name, record.locator.ordinal,
                       record.locator.byte_offset)
        previous_source = self._by_locator.get(locator_key)
        if previous_source is not None and previous_source != record.source_id_preview:
            raise ReplayError("duplicate_locator_with_changed_source")
        old = self._by_source.get(record.source_id_preview)
        if old is not None:
            if old[:2] != (tenant_id, incident_id) or old[3] != record:
                raise PermissionError("source occurrence already bound to another scope")
            return old[2]
        evidence_id = preview_scoped_id({
            "policy_version": POLICY_VERSION,
            "source_event_key": record.source_id_preview,
            "tenant_id": tenant_id,
            "incident_id": incident_id,
        })
        if evidence_id in self._by_evidence:
            raise ReplayError("scoped_digest_collision")
        self._by_source[record.source_id_preview] = (
            tenant_id, incident_id, evidence_id, record)
        self._by_evidence[evidence_id] = (tenant_id, incident_id, record)
        self._by_locator[locator_key] = record.source_id_preview
        return evidence_id

    def get(self, evidence_id: str, *, tenant_id: str,
            incident_id: str) -> PreparedOccurrence:
        stored = self._by_evidence.get(evidence_id)
        if stored is None or stored[:2] != (tenant_id, incident_id):
            raise PermissionError("unknown or cross-scope evidence preview")
        self._verify_record(stored[2])
        return stored[2]
