"""Offline JSONL normalization for synthetic Windows Security and Sysmon events.

Callers supply the exact raw snapshot bytes, a preassigned evidence identity,
an opaque raw-store reference, and the expected W1-03 SHA-256. This module
verifies and parses those inputs but never assigns IDs, writes snapshots,
creates incidents, or grants access to restricted source material.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal, Sequence
from urllib.parse import urlsplit

from pydantic import ValidationError

from .schemas import EvidenceEvent, EvidenceProvenance
from .source_registry import SourceRecord
from .public_xml_boundary_preview import XmlBoundaryPreviewError, parse_xml_event


PARSER_REVISION = "synthetic-windows-jsonl-v2"
SPLUNK_PARSER_REVISION = "synthetic-splunk-jsonl-v1"
XML_PARSER_REVISION = "synthetic-windows-xml-v1"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_REQUIRED_FIELDS = frozenset({
    "provider", "channel", "event_id", "time_created", "computer",
    "event_record_id", "event_data",
})
_PROVIDERS = {
    ("Microsoft-Windows-Security-Auditing", "Security"),
    ("Microsoft-Windows-Sysmon", "Microsoft-Windows-Sysmon/Operational"),
}
ReasonCode = Literal[
    "source_restricted", "source_not_acquired", "source_context_mismatch",
    "invalid_provenance", "hash_mismatch", "invalid_utf8", "malformed_json",
    "duplicate_json_key", "nonfinite_json", "invalid_structure",
    "missing_field", "unsupported_field", "invalid_field", "invalid_timestamp",
    "unsupported_source", "schema_rejected", "duplicate_evidence_id",
    "unsupported_splunk_profile", "source_field_mismatch", "timestamp_mismatch",
    "malformed_xml", "unsafe_xml", "unsupported_xml", "duplicate_source_record_id",
]


@dataclass(frozen=True, slots=True)
class RecordContext:
    """Caller-supplied W1-03 identity and snapshot provenance, never generated here."""

    candidate_id: str
    evidence_id: str
    incident_id: str
    tenant_id: str
    raw_message_ref: str
    sha256: str
    acquisition_method: str


@dataclass(frozen=True, slots=True)
class JsonlRecord:
    """One exact raw JSONL snapshot, including its line ending if persisted."""

    raw_bytes: bytes
    context: RecordContext


@dataclass(frozen=True, slots=True)
class XmlRecord:
    """One caller-framed synthetic XML record with exact original bytes."""

    raw_bytes: bytes
    context: RecordContext


@dataclass(frozen=True, slots=True)
class AcceptedRecord:
    input_index: int
    event: EvidenceEvent


@dataclass(frozen=True, slots=True)
class QuarantinedRecord:
    input_index: int
    candidate_id: str
    evidence_id: str
    reason_code: ReasonCode
    field: str | None = None


@dataclass(frozen=True, slots=True)
class IngestionBatch:
    parser_revision: str
    total_input_count: int
    accepted: tuple[AcceptedRecord, ...]
    quarantined: tuple[QuarantinedRecord, ...]

    def __post_init__(self) -> None:
        indices = [item.input_index for item in (*self.accepted, *self.quarantined)]
        if sorted(indices) != list(range(self.total_input_count)):
            raise ValueError("every input must have exactly one accepted or quarantined outcome")


class _RecordError(Exception):
    def __init__(self, reason_code: ReasonCode, field: str | None = None):
        super().__init__(reason_code)
        self.reason_code = reason_code
        self.field = field


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise _RecordError("duplicate_json_key")
        result[key] = value
    return result


def _reject_constant(_value: str) -> object:
    raise _RecordError("nonfinite_json")


def _source_gate(record: SourceRecord) -> ReasonCode | None:
    if record.provisional_role != "a_candidate" or record.environment_candidate != "A":
        return "source_restricted"
    origin = urlsplit(record.source_reference)
    synthetic_origin = (
        record.candidate_id.startswith("SYN-")
        and ((origin.scheme == "homelab" and origin.netloc == "synthetic")
             or (origin.scheme == "https" and (origin.hostname or "").endswith(".invalid")))
    )
    if not synthetic_origin:
        return "source_restricted"
    if record.lifecycle != "acquired_verified" or record.permission_status != "cleared":
        return "source_not_acquired"
    return None


def _parse_timestamp(value: object) -> datetime:
    if type(value) is not str or not value:
        raise _RecordError("invalid_timestamp", "time_created")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise _RecordError("invalid_timestamp", "time_created") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise _RecordError("invalid_timestamp", "time_created")
    return parsed.astimezone(timezone.utc)


def _parse_jsonl(raw_bytes: bytes) -> tuple[dict[str, object], str]:
    if type(raw_bytes) is not bytes:
        raise _RecordError("invalid_structure")
    try:
        raw_message = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _RecordError("invalid_utf8") from exc
    try:
        decoded = json.loads(raw_message, object_pairs_hook=_unique_object,
                             parse_constant=_reject_constant)
    except _RecordError:
        raise
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        raise _RecordError("malformed_json") from exc
    if type(decoded) is not dict:
        raise _RecordError("invalid_structure")
    return decoded, raw_message


def _validate_source_shape(data: dict[str, object]) -> tuple[datetime, dict[str, object]]:
    missing = sorted(_REQUIRED_FIELDS - data.keys())
    if missing:
        raise _RecordError("missing_field", missing[0])
    extra = sorted(data.keys() - _REQUIRED_FIELDS)
    if extra:
        raise _RecordError("unsupported_field", extra[0])
    for field in ("provider", "channel", "computer"):
        if type(data[field]) is not str or not data[field].strip():
            raise _RecordError("invalid_field", field)
    if type(data["event_id"]) is not int or data["event_id"] <= 0:
        raise _RecordError("invalid_field", "event_id")
    record_id = data["event_record_id"]
    if not (
        (type(record_id) is int and record_id > 0)
        or (type(record_id) is str and bool(record_id.strip()))
    ):
        raise _RecordError("invalid_field", "event_record_id")
    if type(data["event_data"]) is not dict:
        raise _RecordError("invalid_field", "event_data")
    if (data["provider"], data["channel"]) not in _PROVIDERS:
        raise _RecordError("unsupported_source", "provider/channel")
    timestamp = _parse_timestamp(data["time_created"])
    normalized = {
        "provider": data["provider"],
        "channel": data["channel"],
        "event_id": data["event_id"],
        "computer": data["computer"],
        "event_record_id": record_id,
        "event_data": data["event_data"],
    }
    normalized.update(_canonical_projection(
        provider=data["provider"], channel=data["channel"],
        event_id=data["event_id"], host=data["computer"],
        event_data=data["event_data"], timestamp=timestamp,
        source_format="windows_jsonl_v2",
    ))
    return timestamp, normalized


def _observed_text(fields: dict[str, object], *names: str) -> str | None:
    values = {fields[name].strip() for name in names
              if type(fields.get(name)) is str and fields[name].strip()}
    return next(iter(values)) if len(values) == 1 else None


def _observed_ip(fields: dict[str, object], *names: str) -> str | None:
    value = _observed_text(fields, *names)
    if value is None:
        return None
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def _observed_port(fields: dict[str, object], name: str) -> int | None:
    value = fields.get(name)
    if type(value) is int:
        port = value
    elif type(value) is str and 1 <= len(value) <= 5 and value.isascii() and value.isdecimal():
        port = int(value)
    else:
        return None
    return port if 0 <= port <= 65535 else None


def _canonical_projection(*, provider: str, channel: str, event_id: int,
                          host: str | None, event_data: dict[str, object],
                          timestamp: datetime, source_format: str) -> dict[str, object]:
    """Copy observable common fields; never infer an attack or its outcome."""

    logon_type = event_data.get("LogonType")
    if type(logon_type) not in (str, int):
        logon_type = None
    return {
        "event_time_utc": timestamp.isoformat(), "event_provider": provider,
        "event_code": event_id, "host": host,
        "user": _observed_text(event_data, "TargetUserName", "User"),
        "source_ip": _observed_ip(event_data, "IpAddress", "SourceIp"),
        "dest_ip": _observed_ip(event_data, "DestinationIp", "DestIp"),
        "source_port": _observed_port(event_data, "SourcePort"),
        "dest_port": _observed_port(event_data, "DestinationPort"),
        "process_name": _observed_text(event_data, "Image", "ProcessName"),
        "command_line": _observed_text(event_data, "CommandLine"),
        "logon_type": logon_type, "outcome": None,
        "source_format": source_format,
    }


def _normalize_one(item: JsonlRecord, source_record: SourceRecord) -> EvidenceEvent:
    context = item.context
    if (
        context.candidate_id != source_record.candidate_id
        or context.acquisition_method != source_record.acquisition_method
    ):
        raise _RecordError("source_context_mismatch")
    if type(item.raw_bytes) is not bytes or not isinstance(context.sha256, str) or not _SHA256.fullmatch(context.sha256):
        raise _RecordError("invalid_provenance", "sha256")
    if hashlib.sha256(item.raw_bytes).hexdigest() != context.sha256:
        raise _RecordError("hash_mismatch", "sha256")
    data, raw_message = _parse_jsonl(item.raw_bytes)
    timestamp, fields = _validate_source_shape(data)
    try:
        provenance = EvidenceProvenance(
            source=data["channel"], timestamp_utc=timestamp, raw_message=raw_message,
            raw_message_ref=context.raw_message_ref, sha256=context.sha256,
            acquisition_method=context.acquisition_method,
        )
        return EvidenceEvent(
            evidence_id=context.evidence_id, incident_id=context.incident_id,
            tenant_id=context.tenant_id, normalized_fields=fields, provenance=provenance,
        )
    except ValidationError as exc:
        raise _RecordError("schema_rejected") from exc


def ingest_jsonl_lines(items: Sequence[JsonlRecord], *, source_record: SourceRecord) -> IngestionBatch:
    """Normalize caller-supplied synthetic JSONL snapshots without file I/O.

    The caller must obtain a trusted source record and preserve raw snapshots
    outside this module. A lifecycle flag alone is not real access authority.
    """

    if not isinstance(source_record, SourceRecord):
        raise TypeError("source_record must be a validated SourceRecord")
    gate = _source_gate(source_record)
    accepted: list[AcceptedRecord] = []
    quarantined: list[QuarantinedRecord] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, JsonlRecord) or not isinstance(item.context, RecordContext):
            raise TypeError("items must contain JsonlRecord values with RecordContext")
        context = item.context
        if gate is not None:
            error = _RecordError(gate)
        elif context.evidence_id in seen_ids:
            error = _RecordError("duplicate_evidence_id", "evidence_id")
        else:
            try:
                event = _normalize_one(item, source_record)
            except _RecordError as exc:
                error = exc
            else:
                accepted.append(AcceptedRecord(index, event))
                seen_ids.add(event.evidence_id)
                continue
        quarantined.append(QuarantinedRecord(
            input_index=index, candidate_id=context.candidate_id,
            evidence_id=context.evidence_id, reason_code=error.reason_code,
            field=error.field,
        ))
    return IngestionBatch(PARSER_REVISION, len(items), tuple(accepted), tuple(quarantined))


def ingest_xml_records(items: Sequence[XmlRecord], *, source_record: SourceRecord) -> IngestionBatch:
    """Normalize caller-framed synthetic XML; never allocate a real identity."""
    if not isinstance(source_record, SourceRecord):
        raise TypeError("source_record must be a validated SourceRecord")
    gate = _source_gate(source_record)
    accepted: list[AcceptedRecord] = []
    quarantined: list[QuarantinedRecord] = []
    seen_ids: set[str] = set()
    seen_source: set[tuple[str, str, str]] = set()
    for index, item in enumerate(items):
        if not isinstance(item, XmlRecord) or not isinstance(item.context, RecordContext):
            raise TypeError("items must contain XmlRecord values with RecordContext")
        context = item.context
        try:
            if gate is not None:
                raise _RecordError(gate)
            if context.evidence_id in seen_ids:
                raise _RecordError("duplicate_evidence_id", "evidence_id")
            if (context.candidate_id != source_record.candidate_id
                    or context.acquisition_method != source_record.acquisition_method):
                raise _RecordError("source_context_mismatch")
            if (type(item.raw_bytes) is not bytes or not isinstance(context.sha256, str)
                    or not _SHA256.fullmatch(context.sha256)):
                raise _RecordError("invalid_provenance")
            if hashlib.sha256(item.raw_bytes).hexdigest() != context.sha256:
                raise _RecordError("hash_mismatch", "sha256")
            # A physical record may end with LF or CRLF; an internal line break
            # has no approved standalone XML boundary and is quarantined.
            body = item.raw_bytes.removesuffix(b"\r\n").removesuffix(b"\n")
            if b"\n" in body or b"\r" in body:
                raise _RecordError("unsupported_xml")
            try:
                parsed = parse_xml_event(item.raw_bytes)
            except XmlBoundaryPreviewError as exc:
                reason = str(exc)
                if reason == "malformed_xml":
                    raise _RecordError("malformed_xml") from exc
                if reason in {"prohibited_xml_declaration", "unsupported_encoding"}:
                    raise _RecordError("unsafe_xml") from exc
                if reason == "invalid_xml_timestamp":
                    raise _RecordError("invalid_timestamp", "TimeCreated") from exc
                raise _RecordError("unsupported_xml") from exc
            source_key = (parsed.computer, parsed.channel, parsed.event_record_id)
            if source_key in seen_source:
                raise _RecordError("duplicate_source_record_id")
            fields = {
                "provider": parsed.provider, "channel": parsed.channel,
                "event_id": parsed.event_id, "computer": parsed.computer,
                "event_record_id": parsed.event_record_id,
                "event_time_original": parsed.timestamp_original,
                "event_time_precision_digits": parsed.timestamp_precision_digits,
                "event_data": parsed.event_data,
            }
            fields.update(_canonical_projection(
                provider=parsed.provider, channel=parsed.channel,
                event_id=parsed.event_id, host=parsed.computer,
                event_data=parsed.event_data, timestamp=parsed.timestamp_utc,
                source_format="windows_xml_v1"))
            decoded = item.raw_bytes.decode("utf-8")
            event = EvidenceEvent(
                evidence_id=context.evidence_id, incident_id=context.incident_id,
                tenant_id=context.tenant_id, normalized_fields=fields,
                provenance=EvidenceProvenance(
                    source=parsed.channel, timestamp_utc=parsed.timestamp_utc,
                    raw_message=decoded, raw_message_ref=context.raw_message_ref,
                    sha256=context.sha256,
                    acquisition_method=context.acquisition_method))
        except _RecordError as exc:
            quarantined.append(QuarantinedRecord(index, context.candidate_id,
                                                 context.evidence_id, exc.reason_code, exc.field))
        except ValidationError:
            quarantined.append(QuarantinedRecord(index, context.candidate_id,
                                                 context.evidence_id, "schema_rejected"))
        else:
            accepted.append(AcceptedRecord(index, event))
            seen_ids.add(context.evidence_id)
            seen_source.add(source_key)
    return IngestionBatch(XML_PARSER_REVISION, len(items), tuple(accepted), tuple(quarantined))


def _normalize_splunk_one(item: JsonlRecord, source_record: SourceRecord) -> EvidenceEvent:
    context = item.context
    if (context.candidate_id != source_record.candidate_id
            or context.acquisition_method != source_record.acquisition_method):
        raise _RecordError("source_context_mismatch")
    if (type(item.raw_bytes) is not bytes or not isinstance(context.sha256, str)
            or not _SHA256.fullmatch(context.sha256)):
        raise _RecordError("invalid_provenance", "sha256")
    if hashlib.sha256(item.raw_bytes).hexdigest() != context.sha256:
        raise _RecordError("hash_mismatch", "sha256")
    outer, raw_message = _parse_jsonl(item.raw_bytes)
    if set(outer) != {"result"} or type(outer["result"]) is not dict:
        raise _RecordError("unsupported_splunk_profile")
    result = outer["result"]
    required = {"_raw", "_time", "host", "source", "sourcetype"}
    if not required <= set(result):
        raise _RecordError("missing_field", next(iter(sorted(required - set(result)))))
    for field in ("_raw", "_time", "host", "source", "sourcetype"):
        if type(result[field]) is not str or not result[field].strip():
            raise _RecordError("invalid_field", field)
    if result["sourcetype"] != "XmlWinEventLog":
        raise _RecordError("unsupported_splunk_profile", "sourcetype")
    try:
        inner, _inner_text = _parse_jsonl(result["_raw"].encode("utf-8"))
    except _RecordError as exc:
        raise _RecordError(exc.reason_code, "_raw") from exc
    timestamp, fields = _validate_source_shape(inner)
    try:
        export_time = _parse_timestamp(result["_time"])
    except _RecordError as exc:
        raise _RecordError("invalid_timestamp", "_time") from exc
    expected_source = "XmlWinEventLog:" + inner["channel"]
    if result["host"] != inner["computer"] or result["source"] != expected_source:
        raise _RecordError("source_field_mismatch")
    if export_time != timestamp:
        raise _RecordError("timestamp_mismatch", "_time")
    if "EventCode" in result:
        code = result["EventCode"]
        if (type(code) is int and code == inner["event_id"]):
            pass
        elif (type(code) is str and code.isdecimal() and int(code) == inner["event_id"]):
            pass
        else:
            raise _RecordError("source_field_mismatch", "EventCode")
    fields["source_format"] = "splunk_export_jsonl_v1"
    fields["splunk_fields"] = {key: value for key, value in result.items()
                               if key not in required and key != "EventCode"}
    try:
        return EvidenceEvent(
            evidence_id=context.evidence_id, incident_id=context.incident_id,
            tenant_id=context.tenant_id, normalized_fields=fields,
            provenance=EvidenceProvenance(
                source=result["source"], timestamp_utc=timestamp,
                raw_message=raw_message, raw_message_ref=context.raw_message_ref,
                sha256=context.sha256, acquisition_method=context.acquisition_method,
            ),
        )
    except ValidationError as exc:
        raise _RecordError("schema_rejected") from exc


def ingest_splunk_jsonl_lines(items: Sequence[JsonlRecord], *,
                              source_record: SourceRecord) -> IngestionBatch:
    """A narrow synthetic Splunk JSONL profile with JSON Windows `_raw`."""

    if not isinstance(source_record, SourceRecord):
        raise TypeError("source_record must be a validated SourceRecord")
    gate = _source_gate(source_record)
    accepted: list[AcceptedRecord] = []
    quarantined: list[QuarantinedRecord] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, JsonlRecord) or not isinstance(item.context, RecordContext):
            raise TypeError("items must contain JsonlRecord values with RecordContext")
        context = item.context
        if gate is not None:
            error = _RecordError(gate)
        elif context.evidence_id in seen_ids:
            error = _RecordError("duplicate_evidence_id", "evidence_id")
        else:
            try:
                event = _normalize_splunk_one(item, source_record)
            except _RecordError as exc:
                error = exc
            else:
                accepted.append(AcceptedRecord(index, event))
                seen_ids.add(event.evidence_id)
                continue
        quarantined.append(QuarantinedRecord(
            input_index=index, candidate_id=context.candidate_id,
            evidence_id=context.evidence_id, reason_code=error.reason_code,
            field=error.field,
        ))
    return IngestionBatch(SPLUNK_PARSER_REVISION, len(items),
                          tuple(accepted), tuple(quarantined))
