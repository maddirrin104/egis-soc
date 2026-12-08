"""Bounded D-017 O5 relationship review; never grants A access or emits W1 IDs."""

from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

from egis_soc.evidence.canonical_ingestion import _o5_observed_host
from egis_soc.ingestion import _canonical_projection, _parse_jsonl
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.o5_adapter import _BARE_AMP, _Quarantine, _member_bytes, _pcap_records, _syslog_records, _xml_metadata
from egis_soc.sources.o5_binding import _manifest_head
from egis_soc.sources.o5_private_diagnostic import (
    PINNED_REVISION, FormatDiagnostic, RecordDiagnostic, _PINNED, _flow_sha256,
    inspect_d017_o5, summarize_verified_archive,
)
from egis_soc.source_registry import safe_private_file


@dataclass(frozen=True, slots=True)
class PrivateRunReview:
    manifest_sha256: str
    archive_sha256: tuple[tuple[str, str], ...]
    flow_classes: tuple[tuple[str, int], ...]
    quarantine_view_classes: tuple[tuple[str, int], ...]
    quarantine_view_event_ids: tuple[tuple[int, int], ...]
    bare_ampersand_count: int
    view_record_id_overlap: int
    host_timestamp_inversions: int
    pcap_timestamp_inversions: int
    unique_source_locators: int
    private_source_rows: tuple[dict[str, object], ...]
    private_flow_rows: tuple[dict[str, object], ...]
    private_quarantine_rows: tuple[dict[str, object], ...]

    def public_summary(self) -> dict[str, object]:
        """Exclude locators, hashes, endpoint values and candidate event text."""
        return {
            "purpose": "private_research_diagnostic_only",
            "a_development_release": False,
            "manifest_sha256": self.manifest_sha256,
            "archive_sha256": self.archive_sha256,
            "flow_classes": self.flow_classes,
            "quarantine_view_classes": self.quarantine_view_classes,
            "quarantine_view_event_ids": self.quarantine_view_event_ids,
            "bare_ampersand_count": self.bare_ampersand_count,
            "view_record_id_overlap": self.view_record_id_overlap,
            "host_timestamp_inversions": self.host_timestamp_inversions,
            "pcap_timestamp_inversions": self.pcap_timestamp_inversions,
            "unique_source_locators": self.unique_source_locators,
        }


def diagnostic_source_locator(report: FormatDiagnostic, record: RecordDiagnostic) -> str:
    """Stable private locator, explicitly not an accepted W1 evidence ID."""
    if report.candidate_id not in _PINNED or record not in report.records:
        raise ValueError("locator requires a verified D-017 record")
    payload = {
        "version": "o5-d017-source-locator-v1",
        "candidate_id": report.candidate_id,
        "source_uri": _PINNED[report.candidate_id][1],
        "upstream_revision": PINNED_REVISION,
        "archive_sha256": report.archive_sha256,
        "member_sha256": report.member_sha256,
        "ordinal": record.ordinal,
        "byte_offset": record.byte_offset,
        "byte_length": record.byte_length,
        "raw_sha256": record.raw_sha256,
    }
    return "D017-LOC1-" + hashlib.sha256(canonical_bytes(payload)).hexdigest()


def _replay(report: FormatDiagnostic, archive: bytes):
    if hashlib.sha256(archive).hexdigest() != report.archive_sha256:
        raise ValueError("verified archive bytes changed")
    if summarize_verified_archive(
        archive, candidate_id=report.candidate_id,
        manifest_sha256=report.manifest_sha256, kind=report.member_kind,
    ) != report:
        raise ValueError("source record replay differs from verified format receipt")
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        names = source.namelist()
    if len(names) != 1:
        raise ValueError("verified archive member count changed")
    member_name = names[0]
    member = _member_bytes(archive, member_name)
    if (hashlib.sha256(member_name.encode("utf-8")).hexdigest() != report.member_name_sha256
            or hashlib.sha256(member).hexdigest() != report.member_sha256):
        raise ValueError("verified member identity changed")
    args = dict(candidate_id=report.candidate_id, manifest_sha=report.manifest_sha256,
                archive_sha=report.archive_sha256, member_name=member_name,
                member_sha=report.member_sha256)
    records = (_syslog_records(member, **args) if report.member_kind == "syslog_jsonl"
               else _pcap_records(member, **args))
    if len(records) != len(report.records) or any(
        (record.locator.ordinal, record.locator.byte_offset,
         record.locator.byte_length, record.locator.raw_sha256,
         record.quarantine_reason or "parsed", record.timestamp_utc) !=
        (receipt.ordinal, receipt.byte_offset, receipt.byte_length,
         receipt.raw_sha256, receipt.parser_status, receipt.timestamp_utc)
        for record, receipt in zip(records, report.records)
    ):
        raise ValueError("record locator replay differs")
    return records


def _inversions(records) -> int:
    times = [datetime.fromisoformat(record.timestamp_utc) for record in records
             if record.timestamp_utc is not None]
    return sum(later < earlier for earlier, later in zip(times, times[1:]))


def analyze_verified_o5_pair(
    reports: tuple[FormatDiagnostic, ...], archives: dict[str, bytes],
) -> PrivateRunReview:
    """Investigate only the two exact, already verified D-017 artifacts."""
    by_id = {report.candidate_id: report for report in reports}
    if len(reports) != 2 or set(by_id) != {"O5-JNDI-SYSMON", "O5-JNDI-PCAP"}:
        raise ValueError("the complete O5 diagnostic pair is required")
    if set(archives) != set(by_id) or len({r.manifest_sha256 for r in reports}) != 1:
        raise ValueError("archives and source manifest must match both reports")
    host_report, packet_report = by_id["O5-JNDI-SYSMON"], by_id["O5-JNDI-PCAP"]
    if (host_report.member_kind, packet_report.member_kind) != ("syslog_jsonl", "pcap"):
        raise ValueError("O5 source modalities differ")
    host_records = _replay(host_report, archives[host_report.candidate_id])
    packet_records = _replay(packet_report, archives[packet_report.candidate_id])

    packet_flows = []
    for record in packet_records:
        packet = record.packet
        if packet is None or record.timestamp_utc is None:
            continue
        flow = _flow_sha256(packet.source_ip, packet.source_port,
                            packet.destination_ip, packet.destination_port)
        if flow is not None:
            packet_flows.append((flow, datetime.fromisoformat(record.timestamp_utc),
                                 record.locator.ordinal))

    flow_classes: Counter[str] = Counter()
    private_flows: list[dict[str, object]] = []
    accepted_record_ids = {record.sysmon.event_record_id_text for record in host_records
                           if record.accepted and record.sysmon is not None}
    for record in host_records:
        if not record.accepted or record.sysmon is None or record.sysmon.event_id != 3:
            continue
        outer, _ = _parse_jsonl(record.raw_bytes)
        sysmon = record.sysmon
        fields = dict(sysmon.event_data)
        projection = _canonical_projection(
            provider=sysmon.provider, channel=sysmon.channel,
            event_id=sysmon.event_id, host=_o5_observed_host(outer),
            event_data=fields, timestamp=datetime.fromisoformat(record.timestamp_utc),
            source_format="o5_syslog_xml_v1",
        )
        direction = _flow_sha256(projection.get("source_ip"), projection.get("source_port"),
                                 projection.get("dest_ip"), projection.get("dest_port"))
        reverse = _flow_sha256(projection.get("dest_ip"), projection.get("dest_port"),
                               projection.get("source_ip"), projection.get("source_port"))
        if direction is None or record.timestamp_utc is None:
            raise ValueError("network event lacks exact directional fields or time")
        moment = datetime.fromisoformat(record.timestamp_utc)
        same = [(abs(packet_time - moment) // timedelta(microseconds=1), ordinal)
                for flow, packet_time, ordinal in packet_flows if flow == direction]
        reversed_matches = [(abs(packet_time - moment) // timedelta(microseconds=1), ordinal)
                            for flow, packet_time, ordinal in packet_flows if flow == reverse]
        if any(delta <= 2_000_000 for delta, _ in same):
            category, matches = "same_direction_within_2s", same
        elif any(delta <= 2_000_000 for delta, _ in reversed_matches):
            category, matches = "reverse_direction_within_2s", reversed_matches
        elif same:
            category, matches = "same_direction_outside_2s", same
        elif reversed_matches:
            category, matches = "reverse_direction_outside_2s", reversed_matches
        else:
            category, matches = "no_four_tuple_in_capture", []
        flow_classes[category] += 1
        private_flows.append({
            "host_ordinal": record.locator.ordinal,
            "host_raw_sha256": record.locator.raw_sha256,
            "classification": category,
            "nearest_packet_ordinal": min(matches)[1] if matches else None,
            "nearest_delta_microseconds": min(matches)[0] if matches else None,
        })

    view_classes: Counter[str] = Counter()
    view_ids: Counter[int] = Counter()
    private_quarantine: list[dict[str, object]] = []
    ampersands = overlap = 0
    for record in host_records:
        reason = record.quarantine_reason
        if reason is None:
            continue
        candidate_event_id = None
        bare_count = 0
        status = "not_viewed"
        if reason == "malformed_xml_unescaped_ampersand":
            outer, _ = _parse_jsonl(record.raw_bytes)
            message = outer.get("SyslogMessage")
            if type(message) is not str:
                raise ValueError("XML quarantine lacks a source message")
            bare_count = len(_BARE_AMP.findall(message))
            ampersands += bare_count
            try:
                view = _xml_metadata(_BARE_AMP.sub("&amp;", message))
            except _Quarantine:
                status = "escaped_view_invalid"
            else:
                status = "escaped_view_structurally_valid_only"
                candidate_event_id = view.event_id
                view_ids[view.event_id] += 1
                overlap += view.event_record_id_text in accepted_record_ids
        view_classes[f"{reason}:{status}"] += 1
        private_quarantine.append({
            "ordinal": record.locator.ordinal,
            "byte_offset": record.locator.byte_offset,
            "byte_length": record.locator.byte_length,
            "raw_sha256": record.locator.raw_sha256,
            "reason": reason,
            "temporary_view_status": status,
            "temporary_view_event_id": candidate_event_id,
            "bare_ampersands": bare_count,
        })
    source_rows = tuple({
        "candidate_id": report.candidate_id,
        "diagnostic_locator": diagnostic_source_locator(report, record),
        "member_sha256": report.member_sha256,
        "ordinal": record.ordinal,
        "byte_offset": record.byte_offset,
        "byte_length": record.byte_length,
        "raw_sha256": record.raw_sha256,
        "parser_status": record.parser_status,
        "timestamp_utc": record.timestamp_utc,
    } for report in sorted(reports, key=lambda item: item.candidate_id)
      for record in report.records)
    unique_locators = {row["diagnostic_locator"] for row in source_rows}
    if len(unique_locators) != len(source_rows):
        raise ValueError("diagnostic source locator collision")
    return PrivateRunReview(
        host_report.manifest_sha256,
        tuple(sorted((report.candidate_id, report.archive_sha256) for report in reports)),
        tuple(sorted(flow_classes.items())), tuple(sorted(view_classes.items())),
        tuple(sorted(view_ids.items())), ampersands, overlap,
        _inversions(host_records), _inversions(packet_records),
        len(unique_locators), source_rows,
        tuple(private_flows), tuple(private_quarantine),
    )


def inspect_d017_o5_run(private_root: Path, raw_root: Path) -> PrivateRunReview:
    """Reverify source custody, then analyze in memory without A promotion."""
    reports = inspect_d017_o5(private_root, raw_root)
    registry = _manifest_head(private_root)
    archives = {}
    for report in reports:
        record = registry.get(report.candidate_id)
        if record.raw_artifact_ref is None:
            raise ValueError("registered O5 raw reference is missing")
        archives[report.candidate_id] = safe_private_file(
            raw_root, record.raw_artifact_ref,
        ).read_bytes()
    return analyze_verified_o5_pair(reports, archives)


def save_private_run_review(review: PrivateRunReview, private_root: Path) -> tuple[Path, str]:
    """Write an immutable, source-bound diagnostic receipt under ignored custody."""
    root = private_root / "diagnostics"
    if root.is_symlink():
        raise ValueError("private diagnostic root cannot be a link")
    root.mkdir(parents=True, exist_ok=True)
    body = canonical_bytes({"version": "o5-d017-run-review-v2",
                            "purpose": "private_research_diagnostic_only",
                            "a_development_release": False,
                            "review": asdict(review)})
    digest = hashlib.sha256(body).hexdigest()
    path = root / f"o5-d017-run-review-{digest}.json"
    try:
        with path.open("xb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        if path.is_symlink() or path.read_bytes() != body:
            raise ValueError("existing private run review differs") from None
    return path, digest
