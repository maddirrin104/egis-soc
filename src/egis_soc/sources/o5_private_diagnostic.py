"""Bounded D-017 private-research O5 format diagnostic, never A ingestion.

Only the two exact owner-authorized O5 ZIPs are admitted. The synthetic W2-02
source gate remains unchanged; this separate path returns sanitized aggregates
and private reason/hash receipts, never EvidenceEvent, accepted IDs or gold.
"""

from __future__ import annotations

import hashlib
import io
import os
import zipfile
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from egis_soc.evidence.canonical_ingestion import _o5_observed_host
from egis_soc.ingestion import _canonical_projection, _parse_jsonl
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.o5_adapter import (
    MAX_ARCHIVE_BYTES, O5AdapterError, StagingBatch, _member_bytes,
    _pcap_records, _syslog_records,
)
from egis_soc.sources.o5_binding import _manifest_head
from egis_soc.source_registry import SourceRegistry, safe_private_file


PINNED_REVISION = "d9d40ef123d2c87d5d3df28c96bcab4f0faccc87"
PINNED_MANIFEST = "991627070cdda7c91a50fec52f60c5b0cbc309092dcfce627068960595840479"
_BASE = f"https://raw.githubusercontent.com/OTRF/Security-Datasets/{PINNED_REVISION}/datasets/compound/Log4Shell/"
_PINNED = {
    "O5-JNDI-SYSMON": (
        "syslog_jsonl", _BASE + "syslog_sysmon_log4shell_cve2021_44228_jndi_reference.zip",
        7031, "c667b9e7e3a7969e3ef612e65a7dd5f122c856aa5e8b89db935b82b18d2f8b69",
        "6d6e2cefdc5896e26921c1ad78c948b7c67677a4",
    ),
    "O5-JNDI-PCAP": (
        "pcap", _BASE + "pcap_log4shell_cve2021_44228_jndi_reference.zip",
        3439, "8ca6128bb0f14c88d9c2bdd6bb29c6ecd8210e5f8c337a4b66d85c5672491c6a",
        "39c2440479cb45aaf1dd8d8308086efee57772e7",
    ),
}
_FIELDS = ("host", "user", "source_ip", "dest_ip", "source_port", "dest_port",
           "process_name", "command_line")


@dataclass(frozen=True, slots=True)
class RecordDiagnostic:
    ordinal: int
    byte_offset: int
    byte_length: int
    raw_sha256: str
    parser_status: str
    timestamp_utc: str | None
    directional_flow_sha256: str | None


@dataclass(frozen=True, slots=True)
class FormatDiagnostic:
    candidate_id: str
    manifest_sha256: str
    archive_sha256: str
    member_kind: Literal["syslog_jsonl", "pcap"]
    member_extension: str
    member_name_sha256: str
    member_sha256: str
    member_bytes: int
    record_count: int
    parsed_count: int
    quarantine_reasons: tuple[tuple[str, int], ...]
    timestamp_count: int
    first_timestamp_utc: str | None
    last_timestamp_utc: str | None
    event_id_counts: tuple[tuple[int, int], ...]
    provider_counts: tuple[tuple[str, int], ...]
    unique_record_ids: int
    canonical_projection_ready: int
    canonical_blocked_reasons: tuple[tuple[str, int], ...]
    field_present_counts: tuple[tuple[str, int], ...]
    packet_field_counts: tuple[tuple[str, int], ...]
    packet_protocol_counts: tuple[tuple[str, int], ...]
    packet_precision_counts: tuple[tuple[str, int], ...]
    locator_set_sha256: str
    records: tuple[RecordDiagnostic, ...]

    def public_summary(self) -> dict[str, object]:
        """Never return raw bytes, member names, endpoints or per-record IDs."""
        return {key: value for key, value in asdict(self).items() if key != "records"}


def _git_blob_id(content: bytes) -> str:
    header = f"blob {len(content)}\0".encode("ascii")
    return hashlib.sha1(header + content).hexdigest()


def _flow_sha256(source_ip: object, source_port: object,
                 destination_ip: object, destination_port: object) -> str | None:
    if any(value is None for value in (source_ip, source_port,
                                       destination_ip, destination_port)):
        return None
    return hashlib.sha256(canonical_bytes([
        source_ip, source_port, destination_ip, destination_port,
    ])).hexdigest()


def summarize_verified_archive(
    archive: bytes, *, candidate_id: str, manifest_sha256: str,
    kind: Literal["syslog_jsonl", "pcap"],
) -> FormatDiagnostic:
    """Pure bounded parser summary; caller must verify source rights/bytes first."""
    if type(archive) is not bytes or len(archive) > MAX_ARCHIVE_BYTES:
        raise O5AdapterError("archive_size_limit")
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as zip_file:
            names = zip_file.namelist()
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        raise O5AdapterError("corrupt_zip") from exc
    if len(names) != 1:
        raise O5AdapterError("member_count_limit")
    member_name = names[0]
    extension = Path(member_name).suffix.lower()
    allowed_extensions = {"syslog_jsonl": (".json", ".jsonl"),
                          "pcap": (".pcap",)}
    if kind not in allowed_extensions or extension not in allowed_extensions[kind]:
        raise O5AdapterError("unsupported_member_extension")
    member = _member_bytes(archive, member_name)
    archive_sha = hashlib.sha256(archive).hexdigest()
    member_sha = hashlib.sha256(member).hexdigest()
    arguments = dict(candidate_id=candidate_id, manifest_sha=manifest_sha256,
                     archive_sha=archive_sha, member_name=member_name,
                     member_sha=member_sha)
    if kind == "syslog_jsonl":
        records = _syslog_records(member, **arguments)
    elif kind == "pcap":
        records = _pcap_records(member, **arguments)
    else:
        raise ValueError("unsupported diagnostic kind")
    batch = StagingBatch(kind, candidate_id, manifest_sha256, archive_sha,
                         member_name, member_sha, records)
    quarantine = Counter(record.quarantine_reason for record in batch.records
                         if record.quarantine_reason is not None)
    event_ids = Counter()
    providers = Counter()
    record_ids: set[str] = set()
    present = Counter()
    packet_fields = Counter()
    packet_protocols = Counter()
    packet_precision = Counter()
    flow_hashes: dict[int, str] = {}
    canonical_blocked = Counter()
    projection_ready = 0
    for record in batch.records:
        if kind == "pcap" and record.accepted and record.packet is not None:
            packet = record.packet
            packet_precision[packet.timestamp_precision] += 1
            packet_protocols[str(packet.ip_protocol) if packet.ip_protocol is not None
                             else "non_ipv4"] += 1
            for field in ("source_ip", "destination_ip", "source_port",
                          "destination_port", "ip_protocol"):
                if getattr(packet, field) is not None:
                    packet_fields[field] += 1
            if packet.truncated:
                packet_fields["truncated"] += 1
            flow = _flow_sha256(packet.source_ip, packet.source_port,
                                packet.destination_ip, packet.destination_port)
            if flow is not None:
                flow_hashes[record.locator.ordinal] = flow
        if kind != "syslog_jsonl" or not record.accepted:
            continue
        if record.sysmon is None or record.timestamp_utc is None:
            raise ValueError("accepted Syslog row lacks canonical source metadata")
        sysmon = record.sysmon
        event_ids[sysmon.event_id] += 1
        providers[sysmon.provider] += 1
        record_ids.add(sysmon.event_record_id_text)
        names = [name for name, _value in sysmon.event_data]
        if len(names) != len(set(names)):
            canonical_blocked["duplicate_sysmon_field"] += 1
            continue
        try:
            outer, _raw_message = _parse_jsonl(record.raw_bytes)
            projection = _canonical_projection(
                provider=sysmon.provider, channel=sysmon.channel,
                event_id=sysmon.event_id, host=_o5_observed_host(outer),
                event_data=dict(sysmon.event_data),
                timestamp=datetime.fromisoformat(record.timestamp_utc),
                source_format="o5_syslog_xml_v1",
            )
            canonical_bytes(projection)
        except (TypeError, ValueError):
            canonical_blocked["canonical_projection_error"] += 1
            continue
        projection_ready += 1
        if sysmon.event_id == 3:
            flow = _flow_sha256(
                projection.get("source_ip"), projection.get("source_port"),
                projection.get("dest_ip"), projection.get("dest_port"),
            )
            if flow is not None:
                flow_hashes[record.locator.ordinal] = flow
        for field in _FIELDS:
            if projection.get(field) is not None:
                present[field] += 1
    times = sorted(record.timestamp_utc for record in batch.records
                   if record.timestamp_utc is not None)
    private_records = tuple(RecordDiagnostic(
        record.locator.ordinal, record.locator.byte_offset,
        record.locator.byte_length, record.locator.raw_sha256,
        record.quarantine_reason or "parsed", record.timestamp_utc,
        flow_hashes.get(record.locator.ordinal),
    ) for record in batch.records)
    locator_digest = hashlib.sha256(canonical_bytes(
        [asdict(record.locator) for record in batch.records])).hexdigest()
    return FormatDiagnostic(
        candidate_id, manifest_sha256, archive_sha, kind, extension,
        hashlib.sha256(member_name.encode("utf-8")).hexdigest(), member_sha,
        len(member), len(batch.records),
        sum(record.accepted for record in batch.records),
        tuple(sorted(quarantine.items())), len(times),
        times[0] if times else None, times[-1] if times else None,
        tuple(sorted(event_ids.items())), tuple(sorted(providers.items())),
        len(record_ids), projection_ready,
        tuple(sorted(canonical_blocked.items())),
        tuple((field, present[field]) for field in _FIELDS),
        tuple(sorted(packet_fields.items())), tuple(sorted(packet_protocols.items())),
        tuple(sorted(packet_precision.items())),
        locator_digest, private_records,
    )


def correlate_directional_flows(reports: tuple[FormatDiagnostic, ...]) -> dict[str, int]:
    """Count exact four-tuples within two seconds; no causality is inferred."""
    by_id = {report.candidate_id: report for report in reports}
    if set(by_id) != set(_PINNED):
        raise ValueError("both D-017 source reports are required")
    host = [record for record in by_id["O5-JNDI-SYSMON"].records
            if record.directional_flow_sha256 and record.timestamp_utc]
    packets = [record for record in by_id["O5-JNDI-PCAP"].records
               if record.directional_flow_sha256 and record.timestamp_utc]
    tolerance = timedelta(seconds=2)
    matched = sum(any(
        packet.directional_flow_sha256 == event.directional_flow_sha256
        and abs(datetime.fromisoformat(packet.timestamp_utc)
                - datetime.fromisoformat(event.timestamp_utc)) <= tolerance
        for packet in packets
    ) for event in host)
    return {"host_network_events_with_four_tuple": len(host),
            "directional_matches_within_2s": matched}


def inspect_d017_o5(private_root: Path, raw_root: Path) -> tuple[FormatDiagnostic, ...]:
    """Verify the exact D-017 artifacts; no A authorization or W1 event is made."""
    registry: SourceRegistry = _manifest_head(private_root)
    if registry.sha256 != PINNED_MANIFEST or len(registry.records) != 2:
        raise PermissionError("D-017 manifest identity changed; review before diagnostic")
    reports = []
    for candidate_id, (kind, url, expected_size, expected_sha, expected_blob) in _PINNED.items():
        record = registry.get(candidate_id)
        review = record.rights_review
        if (record.upstream_revision != PINNED_REVISION
                or record.artifact_reference != url
                or record.lifecycle != "acquired_verified"
                or record.permission_status != "cleared"
                or record.license_status != "conflicting"
                or record.provisional_role != "a_candidate"
                or record.environment_candidate != "A"
                or review is None or not review.evidence_ref
                or "private" not in review.permission_scope.lower()
                or "research" not in review.permission_scope.lower()
                or (record.persisted_size, record.persisted_sha256) !=
                   (expected_size, expected_sha)):
            raise PermissionError("source differs from the narrow D-017 private-use record")
        registry.verify_artifact(candidate_id, raw_root=raw_root,
                                 private_root=private_root)
        if record.raw_artifact_ref is None:
            raise ValueError("registered raw artifact reference is absent")
        path = safe_private_file(raw_root, record.raw_artifact_ref)
        if path.stat().st_size > MAX_ARCHIVE_BYTES:
            raise O5AdapterError("archive_size_limit")
        archive = path.read_bytes()
        if (len(archive), hashlib.sha256(archive).hexdigest(), _git_blob_id(archive)) != (
                expected_size, expected_sha, expected_blob):
            raise ValueError("pinned ZIP byte identity changed")
        reports.append(summarize_verified_archive(
            archive, candidate_id=candidate_id, manifest_sha256=registry.sha256,
            kind=kind,
        ))
    return tuple(reports)


def save_private_diagnostic(reports: tuple[FormatDiagnostic, ...],
                            private_root: Path) -> tuple[Path, str]:
    """Keep per-record reason/hash provenance under a private, no-overwrite root."""
    if len(reports) != 2 or {item.candidate_id for item in reports} != set(_PINNED):
        raise ValueError("the complete D-017 diagnostic pair is required")
    root = private_root / "diagnostics"
    if root.is_symlink():
        raise ValueError("private diagnostic root cannot be a link")
    root.mkdir(parents=True, exist_ok=True)
    body = canonical_bytes({
        "version": "o5-d017-private-format-v4",
        "purpose": "private_research_diagnostic_only",
        "a_development_release": False,
        "reports": [asdict(item) for item in sorted(reports,
                                                   key=lambda item: item.candidate_id)],
    })
    digest = hashlib.sha256(body).hexdigest()
    path = root / f"o5-d017-format-{digest}.json"
    try:
        with path.open("xb") as output:
            output.write(body)
            output.flush()
            os.fsync(output.fileno())
    except FileExistsError:
        if path.is_symlink() or path.read_bytes() != body:
            raise ValueError("existing private diagnostic differs") from None
    return path, digest
