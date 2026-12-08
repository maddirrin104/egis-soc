"""Inspect the pinned Cyber Czech Winlog export without extracting its members."""

import argparse
import gzip
import hashlib
import json
import tarfile
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = "cz.muni.csirt.WinlogEntry"
MEMBER = f"{ROOT}/data.json.gz"
MAX_RECORD_BYTES = 1_048_576
# Decompressed inspection is a bounded prefix, not the acquisition byte count.
MAX_INSPECTED_BYTES = 300_000_000
NAMESPACE = "{http://schemas.microsoft.com/win/2004/08/events/event}"
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
EXERCISE_WINDOWS = (
    (1552989600000, 1553014800000),  # 2019-03-19 10:00–17:00 UTC
    (1553065200000, 1553092200000),  # 2019-03-20 07:00–14:30 UTC
)
ANCHOR_TYPES = {
    ("Microsoft-Windows-Security-Auditing", "Security", "4625"): "LOGON_FAILURE_RECORDED",
    ("Microsoft-Windows-Security-Auditing", "Security", "4740"): "ACCOUNT_LOCKOUT_RECORDED",
    ("Microsoft-Windows-Windows Defender", "Microsoft-Windows-Windows Defender/Operational", "1116"):
        "DEFENDER_DETECTION_RECORDED",
    ("Microsoft-Windows-Eventlog", "Security", "1102"): "AUDIT_LOG_CLEAR_RECORDED",
}
PUBLIC_CHANNELS = {"Security", "System", "Application", "Microsoft-Windows-Sysmon/Operational",
                   "Microsoft-Windows-Windows Defender/Operational"}


def timestamp_ms(value):
    if not isinstance(value, str):
        raise ValueError("missing timestamp")
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("clock offset missing")
    difference = dt - EPOCH
    return (difference.days * 86400 + difference.seconds) * 1000 + difference.microseconds // 1000


def source_xml_system(xml):
    if not isinstance(xml, str) or "<!" in xml or "\0" in xml:
        raise ValueError("unsafe or missing source XML")
    tree = ET.fromstring(xml)
    system = tree.findall(f"{NAMESPACE}System")
    if tree.tag != f"{NAMESPACE}Event" or len(system) != 1:
        raise ValueError("event system identity missing")
    elements = []
    for name in ("Provider", "Channel", "EventID", "EventRecordID", "Computer", "TimeCreated"):
        found = system[0].findall(NAMESPACE + name)
        if len(found) != 1:
            raise ValueError("ambiguous source field")
        elements.append(found[0])
    provider, channel, code, record, computer, clock = elements
    return (provider.get("Name"), channel.text, code.text, record.text, computer.text,
            timestamp_ms(clock.get("SystemTime")))


def has_scope_field(row, field):
    return isinstance(row.get(field), str) and bool(row[field].strip())


def bucket_time(value):
    for index, (start, end) in enumerate(EXERCISE_WINDOWS, start=1):
        if start <= value < end:
            return f"day_{index}"
    return "outside_published_windows"


def scan(rows):
    counters = Counter()
    bucket_counts = Counter()
    channels = Counter()
    anchor_counts = Counter()
    anchors = {}
    row_hashes = set()
    source_coordinates = set()
    host_segment_pairs = set()
    previous = earliest = latest = None
    input_digest = hashlib.sha256()
    complete = True
    for line_number, raw in enumerate(iter(lambda: rows.readline(MAX_RECORD_BYTES + 1), b""), start=1):
        offset = counters["decompressed_bytes"]
        if offset + len(raw) > MAX_INSPECTED_BYTES:
            complete = False
            break
        if len(raw) > MAX_RECORD_BYTES:
            raise ValueError("decompressed record exceeds the line bound")
        counters["decompressed_bytes"] += len(raw)
        input_digest.update(raw)
        raw_sha = hashlib.sha256(raw).digest()
        counters["framed_records"] += 1
        counters["exact_duplicate_line_occurrences"] += raw_sha in row_hashes
        row_hashes.add(raw_sha)
        try:
            row = json.loads(raw)
            if not isinstance(row, dict) or type(row.get("timestamp")) is not int:
                raise ValueError("invalid event envelope")
            received = row["timestamp"]
            original_received = timestamp_ms(row.get("orig_timestamp"))
        except (ValueError, OverflowError):
            counters["invalid_json_or_receipt_clock"] += 1
            continue
        counters["parsed_envelopes"] += 1
        counters["disagreeing_receipt_clock_representations"] += received != original_received
        counters["receipt_time_order_regressions"] += previous is not None and received < previous
        previous = received
        earliest = received if earliest is None else min(earliest, received)
        latest = received if latest is None else max(latest, received)
        bucket = bucket_time(received)
        bucket_counts[bucket] += 1
        counters["host_ip_field_present"] += has_scope_field(row, "host_ip")
        try:
            provider, channel, code, record, computer, event_time = source_xml_system(row.get("xml"))
        except (ET.ParseError, ValueError, OverflowError):
            counters["unparsed_xml_system"] += 1
            continue
        counters["parsed_xml_system"] += 1
        counters["source_time_not_equal_to_receipt_ms"] += event_time != received
        counters["source_time_after_receipt_ms"] += event_time > received
        channels[channel if channel in PUBLIC_CHANNELS else "other"] += 1
        segment = row.get("exercise_segment")
        host = row["host"].get("name") if isinstance(row.get("host"), dict) else None
        if all(isinstance(value, str) and value.strip()
               for value in (segment, host, computer, channel, record)):
            host_segment_pairs.add((segment, host))
            coordinates = (segment, computer, channel, record)
            counters["repeated_source_coordinate_occurrences"] += coordinates in source_coordinates
            source_coordinates.add(coordinates)
            anchor = ANCHOR_TYPES.get((provider, channel, code))
            if anchor and bucket != "outside_published_windows" and received == original_received:
                anchor_counts[anchor] += 1
                anchors.setdefault(anchor, {
                    "jsonl_line": line_number,
                    "decoded_jsonl_byte_offset": offset,
                    "jsonl_byte_length": len(raw),
                    "source_channel": channel,
                    "source_event_code": code,
                    "receipt_window": bucket,
                })
        else:
            counters["incomplete_scope_coordinates"] += 1
    if not counters["parsed_envelopes"]:
        raise ValueError("no readable event envelopes")
    return {
        "counts": dict(sorted(counters.items())),
        "central_server_receipt_range_utc": [
            (EPOCH + timedelta(milliseconds=ms)).isoformat() for ms in (earliest, latest)
        ],
        "central_receipt_windows": dict(sorted(bucket_counts.items())),
        "distinct_declared_host_segment_pairs_not_tenants": len(host_segment_pairs),
        "xml_channels": dict(sorted(channels.items())),
        "source_fact_anchor_counts_not_incidents": dict(sorted(anchor_counts.items())),
        "review_only_source_fact_locators": anchors,
        "decoded_member_fully_inspected": complete,
        "inspected_prefix_sha256": input_digest.hexdigest(),
    }


def qualify(path, expected_sha256):
    with path.open("rb") as source:
        if path.stat().st_size > 100_000_000:
            raise ValueError("compressed archive exceeds acquisition budget")
        digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != expected_sha256.lower():
            raise ValueError("archive SHA-256 mismatch")
        source.seek(0)
        with tarfile.open(fileobj=source, mode="r:gz") as archive:
            expected_files = {MEMBER, *(f"{ROOT}/{n}" for n in ("dictionary.yml", "schema.ddl", "schema.jsch"))}
            found = set()
            for item in archive:
                if item.name == ROOT and item.isdir() and item.name not in found:
                    found.add(item.name)
                    continue
                if item.name not in expected_files or item.name in found or not item.isfile() or item.sparse:
                    raise ValueError("unexpected or non-regular archive member")
                if item.name == MEMBER:
                    with archive.extractfile(item) as member, gzip.GzipFile(fileobj=member) as rows:
                        result = scan(rows)
                elif item.size > MAX_RECORD_BYTES:
                    raise ValueError("unexpectedly large schema member")
                found.add(item.name)
            if found != expected_files | {ROOT}:
                raise ValueError("archive member inventory mismatch")
    return {
        "schema": "kypo-winlog-qualification-v1",
        "raw_sha256": digest,
        "member": MEMBER,
        **result,
        "normalized_events": 0,
        "admission": "HOLD",
        "scope_status": "source windows only; no triaged or verified incident membership",
        "privacy_status": "field and structure inventory only, not privacy clearance",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = qualify(args.archive, args.sha256)
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(receipt, handle, indent=2, ensure_ascii=True)
            handle.write("\n")
    except (OSError, tarfile.TarError, EOFError, ValueError) as error:
        parser.exit(1, f"KYPO qualification failed: {error}\n")


if __name__ == "__main__":
    main()
