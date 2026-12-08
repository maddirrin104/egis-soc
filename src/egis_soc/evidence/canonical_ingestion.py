"""Authorized synthetic W2-02 source-to-canonical handoff.

Only SYN- development fixtures can enter. A positive W2-01 decision is checked
before registered artifact bytes are opened. No permanent evidence ID, real O5
release, incident boundary or PCAP security meaning is created here.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from egis_soc.evidence.evidence_store import SyntheticEvidenceStore, _source_fingerprint
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.ingestion import (
    JsonlRecord, RecordContext, _canonical_projection, _parse_jsonl,
    _source_gate, ingest_jsonl_lines, ingest_splunk_jsonl_lines,
)
from egis_soc.sources.o5_adapter import PacketMetadata, StagedRecord
from egis_soc.sources.o5_binding import BoundSnapshot, SyntheticO5BindingBridge, _parser_fingerprint
from egis_soc.schemas import EvidenceEvent, EvidenceProvenance
from egis_soc.sources.source_authorization import verify_source_authorization
from egis_soc.source_registry import (
    SourceRecord, SourceRegistry, _relative_ref, file_size_sha256,
    safe_private_file,
)


MAX_DIRECT_SOURCE_BYTES = 8 * 1024 * 1024
MAX_RECORD_BYTES = 64 * 1024
O5_CANONICAL_REVISION = "synthetic-o5-syslog-canonical-v1"
_SHA256 = frozenset("0123456789abcdef")
DirectFormat = Literal["windows_jsonl", "splunk_export_jsonl"]


def _digest(value: str) -> bool:
    return isinstance(value, str) and len(value) == 64 and set(value) <= _SHA256


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


@dataclass(frozen=True, slots=True)
class SourceLineLocator:
    """Line position inside one registered, exact-byte source artifact."""

    ordinal: int
    byte_offset: int
    byte_length: int
    raw_sha256: str

    def __post_init__(self) -> None:
        if (type(self.ordinal) is not int or self.ordinal < 1
                or type(self.byte_offset) is not int or self.byte_offset < 0
                or type(self.byte_length) is not int or not 0 < self.byte_length <= MAX_RECORD_BYTES
                or not _digest(self.raw_sha256)):
            raise ValueError("invalid exact source-line locator")

    def snapshot_ref(self, candidate_id: str, artifact_sha256: str) -> str:
        if not _text(candidate_id) or not _digest(artifact_sha256):
            raise ValueError("source identity and artifact hash are required")
        return (f"source-lines/{candidate_id}/{artifact_sha256}/"
                f"{self.ordinal}-{self.byte_offset}-{self.byte_length}-{self.raw_sha256}.jsonl")


@dataclass(frozen=True, slots=True)
class ScopedSourceRecord:
    """Custodian-supplied incident/tenant sidecar; identity is external."""

    candidate_id: str
    source_manifest_sha256: str
    artifact_sha256: str
    raw_sha256: str
    locator_ref: str
    evidence_id: str
    incident_id: str
    tenant_id: str
    collection_id: str
    reviewer_id: str
    review_reference: str
    review_sha256: str
    reviewed_at_utc: datetime

    def __post_init__(self) -> None:
        if not all(_text(value) for value in (
            self.candidate_id, self.locator_ref, self.evidence_id,
            self.incident_id, self.tenant_id, self.collection_id, self.reviewer_id,
        )) or not all(_digest(value) for value in (
            self.source_manifest_sha256, self.artifact_sha256,
            self.raw_sha256, self.review_sha256,
        )):
            raise ValueError("scope sidecar lacks exact source, record or incident binding")
        _relative_ref(self.review_reference)
        if (not isinstance(self.reviewed_at_utc, datetime)
                or self.reviewed_at_utc.tzinfo is None
                or self.reviewed_at_utc.utcoffset() != timedelta(0)):
            raise ValueError("scope review time needs explicit UTC")


@dataclass(frozen=True, slots=True)
class CanonicalHandoff:
    """A validated W1 event plus sidecar; ID remains caller-preassigned."""

    event: EvidenceEvent
    candidate_id: str
    source_manifest_sha256: str
    source_record_sha256: str
    source_artifact_reference: str
    source_artifact_sha256: str
    authorization_sha256: str
    parser_revision: str
    normalization_status: Literal["accepted_handoff"]
    store_state: Literal["windows_store_compatible", "pending_w2_03_binding"]
    locator_ref: str
    member_name: str | None
    member_sha256: str | None
    ordinal: int
    byte_offset: int
    byte_length: int
    raw_sha256: str
    raw_bytes: bytes
    timestamp_original: str
    collection_id: str
    scope_review_reference: str

    def __post_init__(self) -> None:
        if (type(self.event) is not EvidenceEvent or type(self.raw_bytes) is not bytes
                or not all(_digest(value) for value in (
                    self.raw_sha256, self.source_manifest_sha256,
                    self.source_record_sha256, self.source_artifact_sha256,
                    self.authorization_sha256,
                ))
                or hashlib.sha256(self.raw_bytes).hexdigest() != self.raw_sha256
                or self.event.provenance.sha256 != self.raw_sha256
                or self.event.provenance.raw_message_ref != self.locator_ref
                or self.byte_length != len(self.raw_bytes)
                or not _text(self.timestamp_original)
                or not _text(self.candidate_id) or not _text(self.collection_id)
                or not _text(self.parser_revision)
                or type(self.ordinal) is not int or self.ordinal < 1
                or type(self.byte_offset) is not int or self.byte_offset < 0
                or (self.member_name is None) != (self.member_sha256 is None)
                or (self.member_sha256 is not None and not _digest(self.member_sha256))):
            raise ValueError("canonical handoff does not bind exact raw bytes")
        try:
            decoded = self.raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("canonical event raw bytes must be UTF-8") from exc
        if (self.event.provenance.raw_message != decoded
                or self.event.normalized_fields["event_time_utc"] !=
                self.event.provenance.timestamp_utc.isoformat()):
            raise ValueError("canonical handoff decoded message or UTC projection differs")


@dataclass(frozen=True, slots=True)
class CanonicalQuarantine:
    candidate_id: str
    evidence_id: str
    incident_id: str
    tenant_id: str
    locator_ref: str
    raw_sha256: str
    reason_code: str
    parser_revision: str


@dataclass(frozen=True, slots=True)
class PacketHandoff:
    """Verified packet metadata only; no W1 EvidenceEvent is inferred."""

    candidate_id: str
    source_manifest_sha256: str
    source_artifact_sha256: str
    authorization_sha256: str
    incident_id: str
    tenant_id: str
    locator_ref: str
    archive_sha256: str
    member_name: str
    member_sha256: str
    ordinal: int
    byte_offset: int
    byte_length: int
    raw_sha256: str
    timestamp_original: str
    timestamp_utc: str
    packet: PacketMetadata
    status: Literal["staged_metadata_only"] = "staged_metadata_only"


def _authorized_synthetic_source(
    registry: SourceRegistry, candidate_id: str, *, private_root: Path,
    raw_root: Path, trusted_authorization_sha256: str,
) -> tuple[SourceRecord, str]:
    record = registry.get(candidate_id)
    gate = _source_gate(record)
    if gate is not None:
        raise PermissionError(f"synthetic source is not available: {gate}")
    decision = verify_source_authorization(
        registry, candidate_id, required_use="a_development_export",
        private_root=private_root, raw_root=raw_root,
        trusted_head_sha256=trusted_authorization_sha256,
    )
    return record, decision.sha256


def _scope_check(scope: ScopedSourceRecord, context: RecordContext,
                 record: SourceRecord, registry: SourceRegistry, *,
                 locator_ref: str, raw_sha256: str, private_root: Path) -> None:
    if (scope.candidate_id, scope.source_manifest_sha256, scope.artifact_sha256,
            scope.raw_sha256, scope.locator_ref, scope.evidence_id,
            scope.incident_id, scope.tenant_id, scope.collection_id) != (
                record.candidate_id, registry.sha256, record.persisted_sha256,
                raw_sha256, locator_ref, context.evidence_id,
                context.incident_id, context.tenant_id, record.collection_id):
        raise PermissionError("scope sidecar differs from source, record or incident")
    if context.candidate_id != record.candidate_id or context.acquisition_method != record.acquisition_method:
        raise PermissionError("record context differs from registered source")
    if context.sha256 != raw_sha256 or context.raw_message_ref != locator_ref:
        raise PermissionError("record context differs from exact raw locator")
    if record.acquired_at_utc is None or scope.reviewed_at_utc < record.acquired_at_utc:
        raise PermissionError("incident scope review predates source acquisition")
    try:
        path = safe_private_file(private_root, scope.review_reference)
        size, digest = file_size_sha256(path)
    except (OSError, ValueError) as exc:
        raise PermissionError("scope review evidence is missing or unsafe") from exc
    expected = canonical_bytes({
        "candidate_id": scope.candidate_id,
        "source_manifest_sha256": scope.source_manifest_sha256,
        "artifact_sha256": scope.artifact_sha256,
        "raw_sha256": scope.raw_sha256, "locator_ref": scope.locator_ref,
        "evidence_id": scope.evidence_id, "incident_id": scope.incident_id,
        "tenant_id": scope.tenant_id, "collection_id": scope.collection_id,
        "reviewer_id": scope.reviewer_id,
        "reviewed_at_utc": scope.reviewed_at_utc.isoformat(),
    })
    if not size or digest != scope.review_sha256 or path.read_bytes() != expected:
        raise PermissionError("scope review evidence changed or does not bind this record")


def _registered_line(record: SourceRecord, locator: SourceLineLocator,
                     raw_root: Path) -> bytes:
    if record.raw_artifact_ref is None:
        raise ValueError("registered source artifact has no private reference")
    path = safe_private_file(raw_root, record.raw_artifact_ref)
    if path.stat().st_size > MAX_DIRECT_SOURCE_BYTES:
        raise ValueError("direct source exceeds the synthetic read limit")
    source = path.read_bytes()
    if (len(source), hashlib.sha256(source).hexdigest()) != (
            record.persisted_size, record.persisted_sha256):
        raise ValueError("registered source artifact changed")
    offset = 0
    for ordinal, raw in enumerate(source.splitlines(keepends=True), 1):
        if ordinal == locator.ordinal:
            if ((offset, len(raw), hashlib.sha256(raw).hexdigest()) != (
                    locator.byte_offset, locator.byte_length, locator.raw_sha256)):
                raise ValueError("source line offset, length or hash differs")
            return raw
        offset += len(raw)
    raise ValueError("source line ordinal is absent")


def normalize_registered_line(
    *, registry: SourceRegistry, candidate_id: str,
    locator: SourceLineLocator, scope: ScopedSourceRecord,
    context: RecordContext, source_format: DirectFormat,
    source_private_root: Path, source_raw_root: Path,
    trusted_authorization_sha256: str,
) -> CanonicalHandoff | CanonicalQuarantine:
    """Authorize, re-slice a registered synthetic file, then normalize one line."""

    if source_format not in ("windows_jsonl", "splunk_export_jsonl"):
        raise ValueError("unsupported direct source format")
    if not isinstance(context, RecordContext) or not isinstance(scope, ScopedSourceRecord):
        raise TypeError("record context and reviewed scope sidecar are required")
    record, authorization_sha = _authorized_synthetic_source(
        registry, candidate_id, private_root=source_private_root,
        raw_root=source_raw_root,
        trusted_authorization_sha256=trusted_authorization_sha256,
    )
    expected_ref = locator.snapshot_ref(candidate_id, record.persisted_sha256)
    _scope_check(scope, context, record, registry, locator_ref=expected_ref,
                 raw_sha256=locator.raw_sha256, private_root=source_private_root)
    raw = _registered_line(record, locator, source_raw_root)
    parser = ingest_jsonl_lines if source_format == "windows_jsonl" else ingest_splunk_jsonl_lines
    batch = parser((JsonlRecord(raw, context),), source_record=record)
    if batch.quarantined:
        return CanonicalQuarantine(
            candidate_id, context.evidence_id, context.incident_id, context.tenant_id,
            expected_ref, locator.raw_sha256, batch.quarantined[0].reason_code,
            batch.parser_revision,
        )
    event = batch.accepted[0].event
    outer, _decoded = _parse_jsonl(raw)
    original_time = (outer["time_created"] if source_format == "windows_jsonl"
                     else outer["result"]["_time"])
    return CanonicalHandoff(
        event=event, candidate_id=candidate_id,
        source_manifest_sha256=registry.sha256,
        source_record_sha256=_source_fingerprint(record),
        source_artifact_reference=record.artifact_reference,
        source_artifact_sha256=record.persisted_sha256,
        authorization_sha256=authorization_sha,
        parser_revision=batch.parser_revision,
        normalization_status="accepted_handoff",
        store_state=("windows_store_compatible" if source_format == "windows_jsonl"
                     else "pending_w2_03_binding"),
        locator_ref=expected_ref, member_name=None, member_sha256=None,
        ordinal=locator.ordinal, byte_offset=locator.byte_offset,
        byte_length=locator.byte_length, raw_sha256=locator.raw_sha256,
        raw_bytes=raw, timestamp_original=original_time,
        collection_id=record.collection_id, scope_review_reference=scope.review_reference,
    )


def _o5_observed_host(outer: dict[str, object]) -> str | None:
    hosts = {outer[name].strip() for name in ("HostName", "Computer", "ComputerName")
             if type(outer.get(name)) is str and outer[name].strip()}
    return next(iter(hosts)) if len(hosts) == 1 else None


def normalize_bound_o5_record(
    *, registry: SourceRegistry, candidate_id: str,
    staged: StagedRecord, binding_key: str, bridge: SyntheticO5BindingBridge,
    scope: ScopedSourceRecord, context: RecordContext,
    source_private_root: Path, source_raw_root: Path,
    trusted_authorization_sha256: str,
) -> CanonicalHandoff | CanonicalQuarantine | PacketHandoff:
    """Use a verified O5 staging snapshot; PCAP remains metadata-only."""

    if not isinstance(staged, StagedRecord) or not isinstance(context, RecordContext):
        raise TypeError("staged record and context are required")
    record, authorization_sha = _authorized_synthetic_source(
        registry, candidate_id, private_root=source_private_root,
        raw_root=source_raw_root,
        trusted_authorization_sha256=trusted_authorization_sha256,
    )
    bound: BoundSnapshot = bridge.verify(
        binding_key, source_private_root=source_private_root,
        source_raw_root=source_raw_root,
    )
    if (bound.candidate_id != candidate_id or bound.manifest_sha256 != registry.sha256
            or bound.archive_sha256 != record.persisted_sha256
            or bound.raw_bytes != staged.raw_bytes
            or bound.parser_fingerprint != _parser_fingerprint(staged)
            or bound.locator_ref != staged.locator.raw_ref
            or bound.member_name != staged.locator.member_name
            or bound.member_sha256 != staged.locator.member_sha256
            or bound.member_offset != staged.locator.byte_offset
            or bound.record_length != staged.locator.byte_length
            or bound.ordinal != staged.locator.ordinal):
        raise ValueError("O5 staging record differs from verified ZIP/member/range")
    _scope_check(scope, context, record, registry, locator_ref=bound.snapshot_ref,
                 raw_sha256=bound.record_sha256, private_root=source_private_root)
    if bound.parser_reason or staged.quarantine_reason:
        return CanonicalQuarantine(
            candidate_id, context.evidence_id, context.incident_id, context.tenant_id,
            bound.snapshot_ref, bound.record_sha256,
            bound.parser_reason or staged.quarantine_reason or "parser_quarantine",
            O5_CANONICAL_REVISION,
        )
    if bound.kind == "pcap":
        if staged.packet is None or staged.timestamp_original is None or staged.timestamp_utc is None:
            return CanonicalQuarantine(
                candidate_id, context.evidence_id, context.incident_id, context.tenant_id,
                bound.snapshot_ref, bound.record_sha256,
                "missing_packet_metadata", O5_CANONICAL_REVISION,
            )
        return PacketHandoff(
            candidate_id=candidate_id, source_manifest_sha256=registry.sha256,
            source_artifact_sha256=record.persisted_sha256,
            authorization_sha256=authorization_sha,
            incident_id=context.incident_id, tenant_id=context.tenant_id,
            locator_ref=bound.snapshot_ref, archive_sha256=bound.archive_sha256,
            member_name=bound.member_name, member_sha256=bound.member_sha256,
            ordinal=bound.ordinal, byte_offset=bound.member_offset,
            byte_length=bound.record_length, raw_sha256=bound.record_sha256,
            timestamp_original=staged.timestamp_original,
            timestamp_utc=staged.timestamp_utc, packet=staged.packet,
        )
    if bound.kind != "syslog_jsonl" or staged.sysmon is None or staged.timestamp_utc is None:
        return CanonicalQuarantine(
            candidate_id, context.evidence_id, context.incident_id, context.tenant_id,
            bound.snapshot_ref, bound.record_sha256, "unsupported_staged_format",
            O5_CANONICAL_REVISION,
        )
    sysmon = staged.sysmon
    names = [name for name, _value in sysmon.event_data]
    if len(names) != len(set(names)):
        return CanonicalQuarantine(
            candidate_id, context.evidence_id, context.incident_id, context.tenant_id,
            bound.snapshot_ref, bound.record_sha256, "duplicate_sysmon_field",
            O5_CANONICAL_REVISION,
        )
    outer, raw_message = _parse_jsonl(bound.raw_bytes)
    if (outer.get("EventTime") != staged.timestamp_original
            or outer.get("SyslogMessage") != sysmon.xml_original):
        raise ValueError("O5 parsed metadata differs from exact source line")
    event_data: dict[str, object] = dict(sysmon.event_data)
    timestamp = datetime.fromisoformat(staged.timestamp_utc)
    normalized: dict[str, object] = {
        "provider": sysmon.provider, "channel": sysmon.channel,
        "event_id": sysmon.event_id,
        "event_record_id": sysmon.event_record_id_text,
        "event_data": event_data, "syslog_outer_fields": outer,
    }
    normalized.update(_canonical_projection(
        provider=sysmon.provider, channel=sysmon.channel,
        event_id=sysmon.event_id, host=_o5_observed_host(outer),
        event_data=event_data, timestamp=timestamp,
        source_format="o5_syslog_xml_v1",
    ))
    try:
        event = EvidenceEvent(
            evidence_id=context.evidence_id, incident_id=context.incident_id,
            tenant_id=context.tenant_id, normalized_fields=normalized,
            provenance=EvidenceProvenance(
                source=sysmon.channel, timestamp_utc=timestamp,
                raw_message=raw_message, raw_message_ref=bound.snapshot_ref,
                sha256=bound.record_sha256,
                acquisition_method=context.acquisition_method,
            ),
        )
    except ValidationError:
        return CanonicalQuarantine(
            candidate_id, context.evidence_id, context.incident_id, context.tenant_id,
            bound.snapshot_ref, bound.record_sha256, "schema_rejected",
            O5_CANONICAL_REVISION,
        )
    return CanonicalHandoff(
        event=event, candidate_id=candidate_id,
        source_manifest_sha256=registry.sha256,
        source_record_sha256=_source_fingerprint(record),
        source_artifact_reference=record.artifact_reference,
        source_artifact_sha256=record.persisted_sha256,
        authorization_sha256=authorization_sha,
        parser_revision=O5_CANONICAL_REVISION,
        normalization_status="accepted_handoff",
        store_state="pending_w2_03_binding",
        locator_ref=bound.snapshot_ref, member_name=bound.member_name,
        member_sha256=bound.member_sha256, ordinal=bound.ordinal,
        byte_offset=bound.member_offset, byte_length=bound.record_length,
        raw_sha256=bound.record_sha256, raw_bytes=bound.raw_bytes,
        timestamp_original=staged.timestamp_original,
        collection_id=record.collection_id,
        scope_review_reference=scope.review_reference,
    )
