"""Resumable source-observation screening for the pinned KYPO Winlog export.

No raw staging, real evidence IDs, incident membership, or model labels.
"""

import argparse
import gzip
import hashlib
import json
import os
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import OrderedDict
from pathlib import Path

from phase5_kypo_qualification import (
    MAX_INSPECTED_BYTES, MAX_RECORD_BYTES, MEMBER, NAMESPACE, ROOT,
    bucket_time, timestamp_ms,
)

SCHEMA = "kypo-winlog-observation-scan-v1"
SECURITY = "Microsoft-Windows-Security-Auditing"
SYSMON = "Microsoft-Windows-Sysmon"
DEFENDER = "Microsoft-Windows-Windows Defender"
EVENT_TYPES = {
    (SECURITY, "Security", "4624"): "LOGON_SUCCESS_RECORDED",
    (SECURITY, "Security", "4625"): "LOGON_FAILURE_RECORDED",
    (SECURITY, "Security", "4740"): "ACCOUNT_LOCKOUT_RECORDED",
    **{(SECURITY, "Security", code): "ACCOUNT_MANAGEMENT_RECORDED"
       for code in ("4720", "4722", "4723", "4724", "4725", "4726", "4738")},
    (SECURITY, "Security", "4688"): "PROCESS_CREATION_RECORDED",
    (SYSMON, "Microsoft-Windows-Sysmon/Operational", "1"): "PROCESS_CREATION_RECORDED",
    (DEFENDER, DEFENDER + "/Operational", "1116"): "DEFENDER_DETECTION_RECORDED",
    ("Microsoft-Windows-Eventlog", "Security", "1102"): "AUDIT_LOG_CLEAR_RECORDED",
}
AUTH_RELATION = "FAILURE_BEFORE_SUCCESS_SAME_DECLARED_SCOPE_AND_ACCOUNT"
MAX_ACTIVE_KEYS = 512
RELATION_MAX_GAP_MS = 600_000
BLOCKERS = [
    "source-attested sender/sensor and logical segment mapping",
    "source-clock/triage semantics and exact membership with exclusions",
    "artifact-scope privacy and permitted local-use disposition",
    "reviewed lineage and manifest-bound owner authorization",
]


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True).encode()).hexdigest()


def increment(mapping, key, amount=1):
    mapping[key] = mapping.get(key, 0) + amount


def read_xml(text):
    if not isinstance(text, str) or "<!" in text or "\0" in text:
        raise ValueError("unsafe or absent XML")
    root = ET.fromstring(text)
    systems = root.findall(NAMESPACE + "System")
    if root.tag != NAMESPACE + "Event" or len(systems) != 1:
        raise ValueError("ambiguous XML event system")
    fields = []
    for name in ("Provider", "Channel", "EventID", "EventRecordID", "Computer", "TimeCreated"):
        elements = systems[0].findall(NAMESPACE + name)
        if len(elements) != 1:
            raise ValueError("ambiguous XML event field")
        fields.append(elements[0])
    provider, channel, code, record, computer, clock = fields
    return (root, provider.get("Name"), channel.text, code.text, record.text,
            computer.text, timestamp_ms(clock.get("SystemTime")))


def nonempty(value):
    return isinstance(value, str) and value.strip() not in ("", "-")


def account_key(root, scope):
    fields = []
    for field in ("TargetUserName", "TargetDomainName"):
        values = [node.text for node in root.findall(f"{NAMESPACE}EventData/{NAMESPACE}Data")
                  if node.get("Name") == field]
        if len(values) != 1 or not nonempty(values[0]):
            return None
        fields.append(values[0])
    return digest([scope, *fields])


def observe(state, active, raw, offset):
    counters = state["counts"]
    try:
        row = json.loads(raw)
        if not isinstance(row, dict) or type(row.get("timestamp")) is not int:
            raise ValueError("invalid envelope")
        received = row["timestamp"]
        original_received = timestamp_ms(row.get("orig_timestamp"))
    except (ValueError, OverflowError):
        increment(counters, "invalid_envelopes")
        return
    increment(counters, "parsed_envelopes")
    previous = state["previous_receipt_ms"]
    if previous is not None and received < previous:
        increment(counters, "receipt_regressions")
    state["previous_receipt_ms"] = received
    window = bucket_time(received)
    summary = state["receipt_windows"].setdefault(window, {})
    increment(summary, "envelopes")
    summary["min_ms"] = min(received, summary.get("min_ms", received))
    summary["max_ms"] = max(received, summary.get("max_ms", received))
    if received != original_received:
        increment(counters, "receipt_representation_mismatches")
    try:
        root, provider, channel, code, record, computer, source = read_xml(row.get("xml"))
    except (ET.ParseError, ValueError, OverflowError):
        increment(counters, "invalid_xml_system")
        return
    increment(counters, "parsed_xml_system")
    delta = source - received
    counters["source_minus_receipt_min_ms"] = min(delta, counters.get("source_minus_receipt_min_ms", delta))
    counters["source_minus_receipt_max_ms"] = max(delta, counters.get("source_minus_receipt_max_ms", delta))
    if delta != 0:
        increment(counters, "source_receipt_delta_nonzero")
    if delta > 0:
        increment(counters, "source_after_receipt")
    if bucket_time(source) != window:
        increment(counters, "source_receipt_window_disagreement")

    category = EVENT_TYPES.get((provider, channel, code))
    if not category:
        return
    day_counts = state["target_event_counts"].setdefault(window, {})
    increment(day_counts, f"{category}:{code}")
    host = row.get("host")
    beat = row.get("beat")
    identity = [row.get("exercise_segment"), row.get("host_ip"), computer,
                host.get("name") if isinstance(host, dict) else None,
                beat.get("hostname") if isinstance(beat, dict) else None]
    if (window == "outside_published_windows" or bucket_time(source) != window
            or received != original_received or not all(map(nonempty, (*identity, record)))):
        increment(counters, "target_anchors_excluded_by_scope_or_clock")
        return

    scope = digest(identity)
    locator = {
        "line": state["lines"], "decoded_offset": offset, "byte_length": len(raw),
        "raw_line_sha256": hashlib.sha256(raw).hexdigest(), "channel": channel,
        "event_code": code, "receipt_ms": received, "windows_event_ms": source,
        "declared_scope_fingerprint_not_sensor_attestation": scope,
        "source_coordinate_fingerprint": digest([scope, channel, record]),
    }
    candidates = state["observations"].setdefault(window, {})
    candidates.setdefault(category, [locator])
    if category not in ("LOGON_FAILURE_RECORDED", "LOGON_SUCCESS_RECORDED"):
        return
    key = account_key(root, [window, scope])
    if key is None:
        return
    if category == "LOGON_FAILURE_RECORDED":
        if key in active:
            active.pop(key)
        elif len(active) >= MAX_ACTIVE_KEYS:
            active.popitem(last=False)
            increment(counters, "bounded_relation_state_evictions")
        active[key] = locator
        return
    earlier = active.get(key)
    if earlier and 0 < source - earlier["windows_event_ms"] <= RELATION_MAX_GAP_MS:
        increment(day_counts, AUTH_RELATION)
        candidates.setdefault(AUTH_RELATION, [earlier, locator])


def bounded_line(rows):
    raw = rows.readline(MAX_RECORD_BYTES + 1)
    if len(raw) > MAX_RECORD_BYTES or (raw and not raw.endswith(b"\n")):
        raise ValueError("invalid or oversized JSONL frame")
    return raw


def scan_rows(rows, state, save, max_batches, expected_bytes):
    prefix = hashlib.sha256()
    remaining = state["decoded_bytes"]
    while remaining:
        block = rows.read(min(1_048_576, remaining))
        if not block:
            raise ValueError("checkpoint exceeds archive content")
        prefix.update(block)
        remaining -= len(block)
    if prefix.hexdigest() != state["prefix_sha256"]:
        raise ValueError("checkpoint prefix digest mismatch")

    active = OrderedDict(state.pop("active"))
    for _ in range(max_batches):
        start = state["decoded_bytes"]
        while state["decoded_bytes"] - start < MAX_INSPECTED_BYTES:
            position = state["decoded_bytes"]
            raw = bounded_line(rows)
            if not raw:
                if position != expected_bytes:
                    raise ValueError("decoded EOF does not match the acquisition-specific bound")
                state["decoded_member_sha256"] = prefix.hexdigest()
                return True
            if position + len(raw) > expected_bytes:
                raise ValueError("decoded size exceeds acquisition-specific limit")
            state["lines"] += 1
            state["decoded_bytes"] += len(raw)
            prefix.update(raw)
            observe(state, active, raw, position)
        state["prefix_sha256"] = prefix.hexdigest()
        state["active"] = list(active.items())
        save(state)
    return False


def write_json(path, data, *, replace=False):
    # Only a complete JSON document is ever visible to the next invocation.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        with temporary.open("wb") as stream:
            stream.write((json.dumps(data, indent=2, ensure_ascii=True) + "\n").encode())
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def run(archive, sha256, out, expected_bytes, max_batches):
    out.mkdir(exist_ok=True)
    result_file = out / "kypo-observations.json"
    if result_file.exists():
        raise ValueError("immutable final observation receipt already exists")
    checkpoint = out / "kypo-checkpoint.json"
    binding = {
        "schema": SCHEMA, "archive_sha256": sha256,
        "member": MEMBER, "expected_decoded_bytes": expected_bytes,
        "scanner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "clock_parser_sha256": hashlib.sha256(
            Path(__file__).with_name("phase5_kypo_qualification.py").read_bytes()
        ).hexdigest(),
    }
    state = {
        **binding, "prefix_sha256": hashlib.sha256().hexdigest(), "decoded_bytes": 0, "lines": 0,
        "counts": {}, "receipt_windows": {}, "target_event_counts": {}, "previous_receipt_ms": None,
        "active": [], "observations": {},
    }
    if checkpoint.exists():
        state = json.loads(checkpoint.read_bytes())
        if any(state.get(key) != value for key, value in binding.items()):
            raise ValueError("checkpoint binding mismatch")
    resume_offset = state["decoded_bytes"]
    start = time.perf_counter()

    found = set()
    expected = {f"{ROOT}/{name}" for name in ("schema.ddl", "schema.jsch", "dictionary.yml")}
    with archive.open("rb") as source:
        if os.fstat(source.fileno()).st_size > 100_000_000:
            raise ValueError("compressed archive exceeds acquisition budget")
        if hashlib.file_digest(source, "sha256").hexdigest() != sha256:
            raise ValueError("archive SHA-256 mismatch")
        source.seek(0)
        with tarfile.open(fileobj=source, mode="r|gz") as tar:
            for member in tar:
                name = member.name
                if name in found or member.sparse:
                    raise ValueError("duplicate or sparse tar member")
                found.add(name)
                if name == ROOT and member.isdir():
                    continue
                if name in expected and member.isfile() and member.size <= MAX_RECORD_BYTES:
                    continue
                if name != MEMBER or not member.isfile() or member.size > 200_000_000:
                    raise ValueError("unexpected tar member or inner compressed size")
                with tar.extractfile(member) as inner, gzip.GzipFile(fileobj=inner) as rows:
                    complete = scan_rows(rows, state, lambda row: write_json(checkpoint, row, replace=True),
                                         max_batches, expected_bytes)
                if not complete:
                    return {"complete": False, "processed_bytes": state["decoded_bytes"], "lines": state["lines"]}
            if found != expected | {ROOT, MEMBER}:
                raise ValueError("tar member inventory mismatch")

    state.pop("active", None)
    state.pop("previous_receipt_ms")
    state.pop("prefix_sha256")  # Checkpoint digest, not the full decoded member digest.
    state.update({
        "complete": True, "resume_offset_for_final_pass": resume_offset,
        "final_pass_seconds": round(time.perf_counter() - start, 3),
        "source_scope": "One documented exercise; day_1/day_2 are publisher receipt intervals",
        "clock_evidence": "Windows SystemTime and central ingest clock compared at ms resolution",
        "observation_status": "SOURCE_OBSERVATION_CANDIDATE",
        "incident_membership": "UNVERIFIED", "canonical_evidence_ids": 0, "admitted_bundles": 0,
        "relation_limit": "Bounded chronological same-declared-scope/account leads; not a session or a causal join",
        "blockers": BLOCKERS,
    })
    write_json(result_file, state)
    return {"complete": True, "processed_bytes": state["decoded_bytes"], "lines": state["lines"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--expected-decoded-bytes", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-batches", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.max_batches <= 16 or not 1 <= args.expected_decoded_bytes <= 12 * 1024**3:
        parser.error("batch count or archive-specific decoded ceiling outside the supported range")
    try:
        result = run(args.archive, args.archive_sha256.lower(), args.output,
                     args.expected_decoded_bytes, args.max_batches)
    except (OSError, EOFError, tarfile.TarError, ValueError) as error:
        parser.exit(1, f"KYPO observation scan failed: {error}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
