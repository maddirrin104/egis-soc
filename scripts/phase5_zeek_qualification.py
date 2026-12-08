"""Qualify IoT-23 Zeek connection logs without exporting event payloads."""

import argparse
import hashlib
import ipaddress
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

FIELDS = (
    "ts uid id.orig_h id.orig_p id.resp_h id.resp_p proto service duration "
    "orig_bytes resp_bytes conn_state local_orig local_resp missed_bytes history "
    "orig_pkts orig_ip_bytes resp_pkts resp_ip_bytes tunnel_parents label det_label"
).split()
TYPES = (
    "time string addr port addr port enum string interval count count string bool "
    "bool count string count count count count set[string] string string"
).split()
DIRECTIVES = {
    "separator": r"\x09",
    "set_separator": ",",
    "empty_field": "(empty)",
    "unset_field": "-",
    "path": "conn",
    "fields": "\t".join(FIELDS),
    "types": "\t".join(TYPES),
}
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
EPOCH_FORMAT = re.compile(r"([0-9]{1,12})(?:\.([0-9]{1,9}))?")
DIGITS = re.compile(r"[0-9]{1,20}")
CALENDAR_FORMAT = re.compile(r"[0-9]{4}(?:-[0-9]{2}){5}")


def epoch_nanoseconds(value):
    match = EPOCH_FORMAT.fullmatch(value)
    if match is None:
        raise ValueError("invalid Zeek epoch")
    seconds, fraction = match.groups()
    return int(seconds) * 10**9 + int((fraction or "").ljust(9, "0"))


def utc_text(value):
    seconds, fraction = divmod(value, 10**9)
    base = EPOCH + timedelta(seconds=seconds)
    return f"{base:%Y-%m-%dT%H:%M:%S}.{fraction:09d}Z"


def typed_record(values):
    if len(values) != len(FIELDS) or any(not value for value in values):
        raise ValueError("wrong record width or empty token")
    timestamp = epoch_nanoseconds(values[0])
    if values[1] in {"-", "(empty)"}:
        raise ValueError("missing connection UID")
    addresses = [ipaddress.ip_address(values[index]) for index in (2, 4)]
    unset = []
    for field, kind, value in zip(FIELDS, TYPES, values, strict=True):
        if value == "-":
            if kind == "port" or field == "proto":
                raise ValueError("missing endpoint port or transport")
            unset.append(field)
        elif kind == "port" and (not DIGITS.fullmatch(value) or int(value) > 65535):
            raise ValueError("invalid port")
        elif kind == "count" and (not DIGITS.fullmatch(value) or int(value) >= 2**64):
            raise ValueError("invalid count")
        elif kind == "bool" and value not in {"T", "F"}:
            raise ValueError("invalid boolean")
        elif kind == "interval":
            epoch_nanoseconds(value)
    return timestamp, values[1], addresses, unset


def qualify(payload, expected_sha256):
    digest = hashlib.sha256(payload).hexdigest()
    if digest != expected_sha256.lower():
        raise ValueError("payload SHA-256 mismatch")
    if not payload.endswith(b"\n"):
        raise ValueError("missing complete final line")
    directives = {}
    events = duplicate_rows = repeated_uids = regressions = 0
    row_digests = set()
    uids = set()
    address_counts = Counter()
    unset_counts = Counter()
    earliest = latest = previous = None
    first_line = last_line = None

    for number, raw in enumerate(payload.splitlines(), start=1):
        if "close" in directives:
            raise ValueError(f"data after closing marker at line {number}")
        try:
            line = raw.decode("ascii")
            if any(ord(char) < 32 and char != "\t" or ord(char) == 127 for char in line):
                raise ValueError("control characters")
            if line.startswith("#"):
                name, value = line[1:].split(maxsplit=1)
                if name in directives or (events and name != "close"):
                    raise ValueError("misplaced or repeated directive")
                if name in {"open", "close"}:
                    if not CALENDAR_FORMAT.fullmatch(value):
                        raise ValueError("unrecognized export marker")
                    datetime.strptime(value, "%Y-%m-%d-%H-%M-%S")
                elif name not in DIRECTIVES or DIRECTIVES[name] != value:
                    raise ValueError("unexpected schema")
                directives[name] = value
                continue
            if not DIRECTIVES.keys() <= directives.keys() or "open" not in directives:
                raise ValueError("incomplete header")
            timestamp, uid, addresses, unset = typed_record(line.split("\t"))
        except (ValueError, UnicodeError):
            # Do not reflect untrusted or potentially identifying field values.
            raise ValueError(f"invalid Zeek header or record at line {number}") from None

        row_digest = hashlib.sha256(raw).digest()
        duplicate_rows += row_digest in row_digests
        repeated_uids += uid in uids
        regressions += previous is not None and timestamp < previous
        row_digests.add(row_digest)
        uids.add(uid)
        address_counts.update("global" if address.is_global else "non_global" for address in addresses)
        unset_counts.update(unset)
        events += 1
        first_line = number if first_line is None else first_line
        last_line = number
        earliest = timestamp if earliest is None else min(earliest, timestamp)
        latest = timestamp if latest is None else max(latest, timestamp)
        previous = timestamp

    if not events or "close" not in directives:
        raise ValueError("missing events or closing marker")
    return {
        "schema": "iot23-zeek-qualification-v1",
        "status": "PARSED_QUARANTINE_ONLY",
        "raw_sha256": digest,
        "raw_bytes": len(payload),
        "header": {
            "path": "conn",
            "field_count": len(FIELDS),
            "fields": FIELDS,
            "types": TYPES,
            "open_export_marker_no_timezone": directives["open"],
            "close_export_marker_no_timezone": directives["close"],
        },
        "parsed_occurrences": events,
        "normalized_events": 0,
        "source_line_range_inclusive": [first_line, last_line],
        "duplicate_row_occurrences": duplicate_rows,
        "repeated_uid_occurrences": repeated_uids,
        "row_order_timestamp_regressions": regressions,
        "encoded_epoch_range_utc_not_clock_attestation": [utc_text(earliest), utc_text(latest)],
        "privacy_field_inventory": {
            "endpoint_occurrences": dict(sorted(address_counts.items())),
            "unset_occurrences_by_field": dict(sorted(unset_counts.items())),
            "notes": "Address values, UIDs and row digests are not exported. This is not a privacy clearance.",
        },
        "admission": "HOLD",
        "model_or_human_label_assigned": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", type=Path, required=True, help="New local-only receipt path")
    args = parser.parse_args()
    try:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", args.sha256):
            raise ValueError("expected SHA-256 must be 64 hexadecimal digits")
        with args.payload.open("rb") as handle:
            data = handle.read(100_000_001)
        if len(data) > 100_000_000:
            raise ValueError("per-artifact size budget exceeded")
        receipt = qualify(data, args.sha256)
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(receipt, handle, indent=2, ensure_ascii=True)
            handle.write("\n")
    except (OSError, OverflowError, ValueError) as error:
        parser.exit(1, f"qualification failed: {error}\n")


if __name__ == "__main__":
    main()
