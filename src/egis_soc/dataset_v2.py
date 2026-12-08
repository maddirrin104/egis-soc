"""Versioned dataset preparation contracts; no source approval or gold promotion."""
from datetime import datetime, timezone
import hashlib
import json
import re
import xml.etree.ElementTree as ET

VERSION = "egis-dataset-v2-preparation-1"
LABELS = ("supported", "contradicted", "insufficient")
PROVIDERS = {
    "Security": "Microsoft-Windows-Security-Auditing",
    "Microsoft-Windows-Sysmon/Operational": "Microsoft-Windows-Sysmon",
    "Microsoft-Windows-PowerShell/Operational": "Microsoft-Windows-PowerShell",
    "Microsoft-Windows-TaskScheduler/Operational": "Microsoft-Windows-TaskScheduler",
}
TARGET_CODES = {
    "Microsoft-Windows-Security-Auditing": {4624,4625,4688,4720,4732,4768,4769,4776},
    "Microsoft-Windows-Sysmon": {1,3,7,10,11,12,13,14,22},
    "Microsoft-Windows-PowerShell": {4103,4104},
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()


def windows_xml(raw, *, source_sha256, source_path, ordinal, collection, lineage):
    """Source-candidate normalization only, never an accepted REAL incident ID.

    Exact record bytes/time text are retained by digest/locator. Metadata hints
    cannot override the actual XML provider/channel. No event-code-only semantics.
    """
    if not isinstance(raw, bytes) or not raw or len(raw) > 1_048_576:
        raise ValueError("invalid_xml_record_size")
    decoded = raw.decode("utf-8-sig")
    if "\x00" in decoded or re.search(r"<!\s*(DOCTYPE|ENTITY)\b", decoded, re.I):
        raise ValueError("untrusted_xml_declaration")
    if (not re.fullmatch(r"[a-f0-9]{64}", source_sha256)
            or type(ordinal) is not int or ordinal < 1 or not source_path or not collection or not lineage):
        raise ValueError("source_locator_required")
    root = ET.fromstring(raw)
    local = lambda tag: tag.rsplit("}", 1)[-1]
    if local(root.tag) != "Event":
        raise ValueError("windows_event_required")
    namespace = root.tag[:-5] if root.tag.endswith("Event") else ""
    def one(parent, name):
        found = [x for x in parent if x.tag == namespace + name]
        if len(found) != 1:
            raise ValueError("missing_or_duplicate_" + name)
        return found[0]
    system = one(root, "System")
    provider = one(system, "Provider").get("Name")
    channel = one(system, "Channel").text
    if PROVIDERS.get(channel) != provider:
        raise ValueError("provider_channel_mismatch_or_unsupported")
    stamp = one(system, "TimeCreated").get("SystemTime", "")
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:\d\d)", stamp):
        raise ValueError("explicit_timezone_required")
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if moment.utcoffset() is None:
        raise ValueError("explicit_timezone_required")
    fraction = re.search(r":\d\d\.(\d{1,9})", stamp)
    fraction = fraction[1] if fraction else ""
    utc = moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    utc += ("." + fraction if fraction else "") + "+00:00"
    code = int(one(system, "EventID").text)
    record_id = one(system, "EventRecordID").text
    host = one(system, "Computer").text
    if not host or not record_id or not record_id.isdecimal() or int(record_id) <= 0:
        raise ValueError("source_event_identity_required")
    fields = {}
    event_data = [x for x in root if x.tag == namespace + "EventData"]
    if len(event_data) != 1 or any(local(x.tag) == "UserData" for x in root):
        raise ValueError("unsupported_event_payload_preserve_quarantine")
    for item in event_data[0]:
        key = item.get("Name")
        if item.tag != namespace + "Data" or not key or key in fields or list(item):
            raise ValueError("ambiguous_event_data")
        fields[key] = item.text or ""
    occurrence = {"collection": collection, "source_sha256": source_sha256,
        "ordinal": ordinal, "record_sha256": sha(raw), "event_record_id": record_id}
    return {"evidence_id": "DEV2-EV-" + sha(json_bytes(occurrence)),
        "source_collection": collection, "lineage_component": lineage,
        "source_path": source_path, "source_sha256": source_sha256, "ordinal": ordinal,
        "raw_sha256": sha(raw), "timestamp_original": stamp,
        "timestamp_utc": utc,
        "timestamp_fraction_digits": len(fraction),
        "provider": provider, "channel": channel, "event_id": code,
        "event_record_id": record_id, "host": host, "event_data": fields,
        "target_telemetry": code in TARGET_CODES.get(provider, set()),
        "incident_id": None, "admission": "SOURCE_PREVIEW_NOT_ADMITTED", "gold_status": "NOT_GOLD"}


def validate_training_populations(train, validation):
    """Fail before model loading on leakage, absent labels or invalid provenance."""
    allowed = {"HUMAN_REVIEWED_DEV_AI_ASSISTED", "HUMAN_REVIEWED", "RULE_DERIVED", "AI_AUTHORED"}
    for rows, split in ((train, "train"), (validation, "validation")):
        if not rows or {r.get("label") for r in rows} != set(LABELS):
            raise ValueError("nonempty_three_class_train_and_validation_required")
        if len({r["pair_id"] for r in rows}) != len(rows):
            raise ValueError("duplicate_pair_id")
        for row in rows:
            if (row.get("partition") != split or row.get("parent_partition") != split
                    or row.get("annotation_source") not in allowed
                    or not row.get("lineage_component") or not row.get("evidence_ids")
                    or not row.get("source_manifest_sha256") or not row.get("premise")
                    or not row.get("claim") or row.get("evaluation_gold") is not False):
                raise ValueError("training_provenance_or_parent_role_invalid")
            if row.get("review_status") != "AUTHORIZED_TRAINING_INPUT":
                raise ValueError("unapproved_training_input")
            if split == "validation" and row["annotation_source"] not in {"HUMAN_REVIEWED", "HUMAN_REVIEWED_DEV_AI_ASSISTED"}:
                raise ValueError("human_development_validation_required")
    if {r["lineage_component"] for r in train} & {r["lineage_component"] for r in validation}:
        raise ValueError("lineage_leakage")
    if {e for r in train for e in r["evidence_ids"]} & {e for r in validation for e in r["evidence_ids"]}:
        raise ValueError("evidence_leakage")
    if {r["pair_id"] for r in train} & {r["pair_id"] for r in validation}:
        raise ValueError("pair_leakage")
    return {"train": len(train), "validation": len(validation), "leakage": False}
