"""Synthetic-only O5 ZIP staging adapter; never emits W1 evidence identities.

This in-memory parser retains exact member record bytes and offsets. Its source
gate deliberately denies the acquired real O5 records until a separate,
owner-approved development-access path exists. It performs no filesystem I/O.
"""

from __future__ import annotations

import hashlib
import html
import io
import ipaddress
import json
import math
import re
import stat
import struct
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal
from xml.etree import ElementTree as ET

from egis_soc.ingestion import _source_gate
from egis_soc.source_registry import SourceRegistry


AdapterKind = Literal["syslog_jsonl", "pcap"]
MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_MEMBERS = 4
MAX_MEMBER_BYTES = 8 * 1024 * 1024
MAX_RECORD_BYTES = 64 * 1024
MAX_RECORDS = 10000
MAX_XML_CHARS = 64 * 1024
MAX_XML_NODES = 512
MAX_XML_DEPTH = 20
MAX_PACKET_BYTES = 262144
MAX_ORIGINAL_PACKET_BYTES = 4 * 1024 * 1024
_BARE_AMP = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;|#[0-9]+;|#x[0-9A-Fa-f]+;)")
_SYSMON_FIELDS = {
    1: frozenset({"Image", "ProcessGuid"}),
    3: frozenset({"SourceIp", "SourcePort", "DestinationIp", "DestinationPort"}),
    5: frozenset({"Image", "ProcessGuid"}),
    11: frozenset({"TargetFilename"}),
    23: frozenset({"TargetFilename"}),
}


class O5AdapterError(ValueError):
    """Archive-level failure; no partial batch may be consumed."""


class O5AccessDenied(O5AdapterError):
    """Synthetic source gate denied access before archive parsing."""


class _Quarantine(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class RawLocator:
    candidate_id: str
    manifest_sha256: str
    archive_sha256: str
    member_name: str
    member_sha256: str
    ordinal: int  # JSONL line number or PCAP packet index; both one-based.
    byte_offset: int  # Offset inside the uncompressed ZIP member.
    byte_length: int
    raw_sha256: str
    raw_ref: str  # Provisional internal locator, never a W1 evidence ID.


@dataclass(frozen=True, slots=True)
class SysmonMetadata:
    event_id: int
    event_id_text: str
    provider: str
    channel: str
    event_record_id_text: str
    xml_original: str
    xml_parse_view: str
    escaped_outer_xml: bool
    event_data: tuple[tuple[str, str | None], ...]


@dataclass(frozen=True, slots=True)
class PacketMetadata:
    packet_index: int
    timestamp_seconds: int
    timestamp_fraction: int
    timestamp_precision: Literal["microsecond", "nanosecond"]
    captured_length: int
    original_length: int
    link_type: int
    ip_protocol: int | None
    source_ip: str | None
    destination_ip: str | None
    source_port: int | None
    destination_port: int | None
    truncated: bool


@dataclass(frozen=True, slots=True)
class StagedRecord:
    kind: AdapterKind
    locator: RawLocator
    raw_bytes: bytes
    timestamp_original: str | None
    timestamp_utc: str | None
    outer_field_types: tuple[tuple[str, str], ...] | None = None
    sysmon: SysmonMetadata | None = None
    packet: PacketMetadata | None = None
    quarantine_reason: str | None = None

    @property
    def accepted(self) -> bool:
        return self.quarantine_reason is None


@dataclass(frozen=True, slots=True)
class StagingBatch:
    kind: AdapterKind
    candidate_id: str
    manifest_sha256: str
    archive_sha256: str
    member_name: str
    member_sha256: str
    records: tuple[StagedRecord, ...]

    def __post_init__(self) -> None:
        refs: set[str] = set()
        offsets: set[tuple[int, int]] = set()
        for ordinal, record in enumerate(self.records, 1):
            ref = record.locator
            if ref.raw_ref in refs or (ref.byte_offset, ref.byte_length) in offsets:
                raise ValueError("duplicate record reference")
            if (ref.candidate_id, ref.manifest_sha256, ref.archive_sha256,
                    ref.member_name, ref.member_sha256) != (
                        self.candidate_id, self.manifest_sha256, self.archive_sha256,
                        self.member_name, self.member_sha256):
                raise ValueError("source provenance mismatch")
            if (record.kind != self.kind or ref.raw_sha256 != _sha(record.raw_bytes)
                    or ref.byte_length != len(record.raw_bytes) or ref.ordinal != ordinal
                    or ref.byte_offset < 0 or ref.raw_ref !=
                    f"zip-sha256:{ref.archive_sha256}:{ref.member_sha256}:{ref.byte_offset}:{ref.byte_length}"):
                raise ValueError("record provenance mismatch")
            refs.add(ref.raw_ref)
            offsets.add((ref.byte_offset, ref.byte_length))


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _source_binding(registry: SourceRegistry, candidate_id: str, archive_bytes: bytes) -> str:
    if not isinstance(registry, SourceRegistry):
        raise TypeError("registry must be a SourceRegistry")
    try:
        source = registry.get(candidate_id)
    except (KeyError, ValueError) as exc:
        raise O5AccessDenied("source_restricted") from exc
    gate = _source_gate(source)
    if gate is not None:
        raise O5AccessDenied(gate)
    if type(archive_bytes) is not bytes or len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise O5AdapterError("archive_size_limit")
    if (source.persisted_size != len(archive_bytes)
            or source.persisted_sha256 != _sha(archive_bytes)):
        raise O5AdapterError("source_artifact_mismatch")
    return _sha(archive_bytes)


def _member_bytes(archive_bytes: bytes, expected_member: str) -> bytes:
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise O5AdapterError("archive_size_limit")
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            members = archive.infolist()
            if not members or len(members) > MAX_MEMBERS:
                raise O5AdapterError("member_count_limit")
            names: set[str] = set()
            for info in members:
                name = info.filename
                parts = name.split("/")
                mode = info.external_attr >> 16
                if (not name or name.startswith(("/", "\\")) or "\\" in name or ":" in name
                        or "\x00" in name or any(part in ("", ".", "..") for part in parts)
                        or info.is_dir() or stat.S_IFMT(mode) not in (0, stat.S_IFREG)):
                    raise O5AdapterError("unsafe_member")
                if name.casefold() in names:
                    raise O5AdapterError("duplicate_member")
                names.add(name.casefold())
                if (info.flag_bits & 1 or info.compress_type not in
                        (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                    raise O5AdapterError("unsupported_compression")
                if info.file_size > MAX_MEMBER_BYTES or info.compress_size > MAX_ARCHIVE_BYTES:
                    raise O5AdapterError("member_size_limit")
            if len(members) != 1 or members[0].filename != expected_member:
                raise O5AdapterError("member_mismatch")
            info = members[0]
            with archive.open(info) as stream:
                chunks = []
                total = 0
                while chunk := stream.read(65536):
                    total += len(chunk)
                    if total > MAX_MEMBER_BYTES:
                        raise O5AdapterError("member_size_limit")
                    chunks.append(chunk)
            result = b"".join(chunks)
            if len(result) != info.file_size:
                raise O5AdapterError("member_size_mismatch")
            return result
    except (zipfile.BadZipFile, EOFError, OSError, RuntimeError) as exc:
        raise O5AdapterError("corrupt_zip") from exc


def _locator(candidate_id: str, manifest_sha: str, archive_sha: str,
             member_name: str, member_sha: str, ordinal: int, offset: int,
             raw: bytes) -> RawLocator:
    return RawLocator(candidate_id, manifest_sha, archive_sha, member_name,
                      member_sha, ordinal, offset, len(raw), _sha(raw),
                      f"zip-sha256:{archive_sha}:{member_sha}:{offset}:{len(raw)}")


def _object_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    output: dict[str, object] = {}
    for key, value in pairs:
        if key in output:
            raise _Quarantine("duplicate_json_key")
        output[key] = value
    return output


def _bad_constant(_value: str) -> object:
    raise _Quarantine("nonfinite_json")


def _finite(value: object) -> bool:
    if type(value) is float:
        return math.isfinite(value)
    if type(value) is dict:
        return all(_finite(item) for item in value.values())
    if type(value) is list:
        return all(_finite(item) for item in value)
    return True


def _timestamp(value: object) -> str:
    if type(value) is not str or not value:
        raise _Quarantine("invalid_timestamp")
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("missing UTC offset")
    except ValueError as exc:
        raise _Quarantine("invalid_timestamp") from exc
    return parsed.astimezone(timezone.utc).isoformat()


def _xml_metadata(message: str) -> SysmonMetadata:
    if len(message) > MAX_XML_CHARS:
        raise _Quarantine("xml_size_limit")
    escaped = message.lstrip().startswith("&lt;Event")
    parse_view = html.unescape(message) if escaped else message
    if len(parse_view) > MAX_XML_CHARS:
        raise _Quarantine("xml_size_limit")
    if "<!" in parse_view.upper() or "<?" in parse_view:
        raise _Quarantine("unsafe_xml_declaration")
    if not parse_view.lstrip().startswith("<Event"):
        raise _Quarantine("non_sysmon_message")
    try:
        root = ET.fromstring(parse_view)
    except ET.ParseError as exc:
        if not parse_view.rstrip().endswith("</Event>"):
            reason = "incomplete_xml"
        elif _BARE_AMP.search(parse_view):
            reason = "malformed_xml_unescaped_ampersand"
        else:
            reason = "malformed_xml"
        raise _Quarantine(reason) from exc
    if root.tag != "Event":
        raise _Quarantine("non_sysmon_message")
    nodes = [(root, 1)]
    count = 0
    while nodes:
        node, depth = nodes.pop()
        count += 1
        if depth > MAX_XML_DEPTH or count > MAX_XML_NODES:
            raise _Quarantine("xml_complexity_limit")
        nodes.extend((child, depth + 1) for child in node)
    system = root.find("System")
    if system is None:
        raise _Quarantine("missing_sysmon_system")
    provider = system.find("Provider")
    name = provider.get("Name") if provider is not None else None
    if name != "Linux-Sysmon":
        raise _Quarantine("non_sysmon_message")
    event_id_text = system.findtext("EventID")
    if (not isinstance(event_id_text, str) or len(event_id_text) > 3
            or not re.fullmatch(r"[0-9]+", event_id_text)):
        raise _Quarantine("invalid_sysmon_event_id")
    event_id = int(event_id_text)
    if event_id not in _SYSMON_FIELDS:
        raise _Quarantine("unsupported_sysmon_event_id")
    channel = system.findtext("Channel")
    record_id = system.findtext("EventRecordID")
    if channel != "Linux-Sysmon/Operational" or not record_id or not re.fullmatch(r"[0-9]+", record_id):
        raise _Quarantine("invalid_sysmon_system")
    event_data_node = root.find("EventData")
    if event_data_node is None:
        raise _Quarantine("missing_sysmon_fields")
    fields: list[tuple[str, str | None]] = []
    for child in event_data_node:
        name_attr = child.get("Name")
        if child.tag != "Data" or not name_attr or len(child):
            raise _Quarantine("invalid_sysmon_fields")
        fields.append((name_attr, child.text))
    present = {name for name, value in fields if value is not None and value != ""}
    if not _SYSMON_FIELDS[event_id].issubset(present):
        raise _Quarantine("missing_sysmon_fields")
    return SysmonMetadata(event_id, event_id_text, name, channel, record_id,
                          message, parse_view, escaped, tuple(fields))


def _syslog_records(blob: bytes, *, candidate_id: str, manifest_sha: str,
                    archive_sha: str, member_name: str, member_sha: str) -> tuple[StagedRecord, ...]:
    records: list[StagedRecord] = []
    offset = 0
    while offset < len(blob):
        if len(records) >= MAX_RECORDS:
            raise O5AdapterError("record_count_limit")
        newline = blob.find(b"\n", offset)
        end = len(blob) if newline < 0 else newline + 1
        raw = blob[offset:end]
        if len(raw) > MAX_RECORD_BYTES:
            raise O5AdapterError("record_size_limit")
        locator = _locator(candidate_id, manifest_sha, archive_sha, member_name,
                           member_sha, len(records) + 1, offset, raw)
        original = None
        normalized = None
        field_types = None
        sysmon = None
        reason = None
        try:
            try:
                decoded = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise _Quarantine("invalid_utf8") from exc
            try:
                row = json.loads(decoded, object_pairs_hook=_object_pairs,
                                 parse_constant=_bad_constant)
            except _Quarantine:
                raise
            except (ValueError, TypeError, RecursionError) as exc:
                raise _Quarantine("malformed_json") from exc
            if type(row) is not dict:
                raise _Quarantine("invalid_json_structure")
            try:
                finite = _finite(row)
            except RecursionError as exc:
                raise _Quarantine("invalid_json_structure") from exc
            if not finite:
                raise _Quarantine("nonfinite_json")
            field_types = tuple((key, type(value).__name__) for key, value in row.items())
            if row.get("Type") != "Syslog" or row.get("SourceSystem") != "Linux":
                raise _Quarantine("unsupported_outer_source")
            original = row.get("EventTime") if type(row.get("EventTime")) is str else None
            normalized = _timestamp(row.get("EventTime"))
            message = row.get("SyslogMessage")
            if type(message) is not str:
                raise _Quarantine("missing_or_invalid_syslog_message")
            sysmon = _xml_metadata(message)
        except _Quarantine as exc:
            reason = exc.reason
        records.append(StagedRecord("syslog_jsonl", locator, raw, original,
                                    normalized, outer_field_types=field_types,
                                    sysmon=sysmon, quarantine_reason=reason))
        offset = end
    return tuple(records)


def _packet_endpoints(packet: bytes, link_type: int) -> tuple[int | None, str | None,
                                                               str | None, int | None, int | None, bool]:
    if link_type != 1:
        return None, None, None, None, None, False
    if len(packet) < 14:
        raise _Quarantine("truncated_link_header")
    ethertype = int.from_bytes(packet[12:14], "big")
    start = 14
    if ethertype == 0x8100:
        if len(packet) < 18:
            raise _Quarantine("truncated_link_header")
        ethertype = int.from_bytes(packet[16:18], "big")
        start = 18
    if ethertype != 0x0800:
        return None, None, None, None, None, False
    if len(packet) < start + 20:
        raise _Quarantine("truncated_ip_header")
    first = packet[start]
    ihl = (first & 15) * 4
    if first >> 4 != 4 or ihl < 20 or len(packet) < start + ihl:
        raise _Quarantine("malformed_ip_header")
    total_length = int.from_bytes(packet[start + 2:start + 4], "big")
    if total_length < ihl:
        raise _Quarantine("malformed_ip_header")
    protocol = packet[start + 9]
    source = str(ipaddress.IPv4Address(packet[start + 12:start + 16]))
    destination = str(ipaddress.IPv4Address(packet[start + 16:start + 20]))
    ip_truncated = len(packet) < start + total_length
    fragment_offset = int.from_bytes(packet[start + 6:start + 8], "big") & 0x1fff
    transport = start + ihl
    if protocol not in (6, 17) or fragment_offset:
        return protocol, source, destination, None, None, ip_truncated
    if total_length < ihl + (20 if protocol == 6 else 8):
        raise _Quarantine("malformed_transport_header")
    if len(packet) < transport + 4:
        raise _Quarantine("truncated_transport_header")
    return (protocol, source, destination,
            int.from_bytes(packet[transport:transport + 2], "big"),
            int.from_bytes(packet[transport + 2:transport + 4], "big"), ip_truncated)


def _pcap_records(blob: bytes, *, candidate_id: str, manifest_sha: str,
                  archive_sha: str, member_name: str, member_sha: str) -> tuple[StagedRecord, ...]:
    if len(blob) < 24:
        raise O5AdapterError("truncated_pcap_header")
    magic = blob[:4]
    formats = {
        b"\xd4\xc3\xb2\xa1": ("<", "microsecond", 1000000),
        b"\xa1\xb2\xc3\xd4": (">", "microsecond", 1000000),
        b"\x4d\x3c\xb2\xa1": ("<", "nanosecond", 1000000000),
        b"\xa1\xb2\x3c\x4d": (">", "nanosecond", 1000000000),
    }
    if magic not in formats:
        raise O5AdapterError("unsupported_pcap_magic")
    endian, precision, divisor = formats[magic]
    major, minor, zone, _sigfigs, snaplen, link_type = struct.unpack_from(endian + "HHiIII", blob, 4)
    if (major, minor) != (2, 4) or not 0 < snaplen <= MAX_PACKET_BYTES:
        raise O5AdapterError("unsafe_pcap_header")
    if zone != 0:
        raise O5AdapterError("unsupported_pcap_timezone")
    offset = 24
    records: list[StagedRecord] = []
    while offset < len(blob):
        if len(records) >= MAX_RECORDS:
            raise O5AdapterError("packet_count_limit")
        ordinal = len(records) + 1
        remaining = len(blob) - offset
        if remaining < 16:
            raw = blob[offset:]
            locator = _locator(candidate_id, manifest_sha, archive_sha, member_name,
                               member_sha, ordinal, offset, raw)
            records.append(StagedRecord("pcap", locator, raw, None, None,
                                        quarantine_reason="truncated_packet_record"))
            break
        sec, fraction, captured, original = struct.unpack_from(endian + "IIII", blob, offset)
        if captured > snaplen or captured > MAX_PACKET_BYTES or original > MAX_ORIGINAL_PACKET_BYTES or original < captured:
            raise O5AdapterError("unsafe_packet_length")
        if remaining < 16 + captured:
            raw = blob[offset:]
            locator = _locator(candidate_id, manifest_sha, archive_sha, member_name,
                               member_sha, ordinal, offset, raw)
            records.append(StagedRecord("pcap", locator, raw, None, None,
                                        quarantine_reason="truncated_packet_record"))
            break
        raw = blob[offset:offset + 16 + captured]
        locator = _locator(candidate_id, manifest_sha, archive_sha, member_name,
                           member_sha, ordinal, offset, raw)
        original_time = f"{sec}.{fraction:0{6 if precision == 'microsecond' else 9}d} ({precision})"
        normalized = None
        reason = None
        packet_meta = None
        if fraction >= divisor:
            reason = "invalid_packet_timestamp"
        else:
            try:
                second = datetime.fromtimestamp(sec, tz=timezone.utc)
                normalized = (second.strftime("%Y-%m-%dT%H:%M:%S") + "."
                              + f"{fraction:0{6 if precision == 'microsecond' else 9}d}+00:00")
                protocol, src, dst, src_port, dst_port, ip_truncated = _packet_endpoints(raw[16:], link_type)
                packet_meta = PacketMetadata(ordinal, sec, fraction, precision, captured,
                                             original, link_type, protocol, src, dst,
                                             src_port, dst_port, original > captured or ip_truncated)
            except (OverflowError, OSError, ValueError):
                reason = "invalid_packet_timestamp"
            except _Quarantine as exc:
                reason = exc.reason
        records.append(StagedRecord("pcap", locator, raw, original_time,
                                    normalized, packet=packet_meta, quarantine_reason=reason))
        offset += len(raw)
    return tuple(records)


def stage_o5_archive(archive_bytes: bytes, *, registry: SourceRegistry,
                     candidate_id: str, member_name: str, kind: AdapterKind) -> StagingBatch:
    """Stage a synthetic fixture ZIP under an acquired synthetic A source record.

    No W1 event, permanent ID, incident, split or development privilege is made.
    Archive-level errors fail closed; record-level errors retain exact bytes and
    a reason-coded provisional locator for restricted review.
    """

    archive_sha = _source_binding(registry, candidate_id, archive_bytes)
    if kind not in ("syslog_jsonl", "pcap"):
        raise ValueError("unsupported adapter kind")
    if not isinstance(member_name, str) or not member_name:
        raise ValueError("expected member name is required")
    blob = _member_bytes(archive_bytes, member_name)
    member_sha = _sha(blob)
    arguments = dict(candidate_id=candidate_id, manifest_sha=registry.sha256,
                     archive_sha=archive_sha, member_name=member_name,
                     member_sha=member_sha)
    if kind == "syslog_jsonl":
        records = _syslog_records(blob, **arguments)
    else:
        records = _pcap_records(blob, **arguments)
    return StagingBatch(kind, candidate_id, registry.sha256, archive_sha,
                        member_name, member_sha, records)
