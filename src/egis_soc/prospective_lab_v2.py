"""Verify exact guest exports and produce observation scopes, never admission."""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from egis_soc.sources.public_xml_boundary_preview import parse_xml_event

VERSION = "egis-prospective-lab-v2"
ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "scripts/prospective-lab-v2/scenarios.json"
SECURITY = ("Security", "Microsoft-Windows-Security-Auditing")
SYSMON = ("Microsoft-Windows-Sysmon/Operational", "Microsoft-Windows-Sysmon")
CODES = {"parent": 4688, "child": 4688, "unrelated": 4688, "success": 4624,
         "failure": 4625, "file_create": 11, "file_delete": 26, "registry_set": 13}


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def local_path(path):
    path = Path(path).absolute()
    if str(path).startswith(("//", "\\\\")) or ".." in path.parts:
        raise ValueError("nonlocal_or_ambiguous_path")
    if os.name == "nt":
        from ctypes import windll

        if windll.kernel32.GetDriveTypeW(path.anchor) != 3:  # DRIVE_FIXED
            raise ValueError("fixed_local_volume_required")
    if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
        raise ValueError("linked_path")
    return path


def read(path, limit):
    path = local_path(path)
    if not path.is_file():
        raise ValueError("regular_file_required")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("artifact_size")
    return raw


def decode(raw):
    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("duplicate_json_key")
        return result

    def reject(_):
        raise ValueError("invalid_json_constant")

    result = json.loads(raw, object_pairs_hook=unique, parse_constant=reject)
    if type(result) is not dict:
        raise ValueError("json_object_required")
    return result


def utc(text):
    value = datetime.fromisoformat(text)
    if value.utcoffset() != timedelta(0):
        raise ValueError("explicit_utc_required")
    return value.astimezone(timezone.utc)


def win_pid(value):
    return int(value[2:], 16) if re.fullmatch(r"0x[0-9a-fA-F]{1,12}", value) else None


def verify_fields(role, event, plan, execution):
    fields = event.event_data
    get = lambda key: fields.get(key, "")
    actor, driver = plan["actor_sid"], plan["driver_pid"]
    tag = "EGIS-" + plan["run_id"]
    if role in ("parent", "child", "unrelated"):
        creator, created = win_pid(get("ProcessId")), win_pid(get("NewProcessId"))
        markers = {"parent": "-CHILD", "child": "-CHILD", "unrelated": "-UNRELATED"}
        expected_creator = execution["parent_pid"] if role == "child" else driver
        expected_created = execution.get(role + "_pid")
        ending = '"' if role == "parent" else ""
        return (get("SubjectUserSid") == actor and get("NewProcessName").casefold() == plan["cmd"].casefold()
                and creator == expected_creator and created not in (None, creator)
                and (role == "child" or created == expected_created)
                and re.search(r"\becho\s+" + tag + markers[role] + ending + r"\s*$", get("CommandLine"), re.I))
    if role in ("success", "failure"):
        return (get("SubjectUserSid") == actor and win_pid(get("ProcessId")) == driver
                and get("TargetUserName").casefold() == plan["test_account"].casefold()
                and get("LogonType") == "2" and get("IpAddress") in ("-", "", "127.0.0.1", "::1")
                and (get("TargetUserSid") == plan["test_sid"] if role == "success"
                     else get("SubStatus").casefold() == "0xc000006a"))
    if get("ProcessId") != str(driver) or not get("Image").casefold().endswith("\\powershell.exe"):
        return False
    if role == "registry_set":
        return (get("TargetObject").casefold() == plan["registry_target"].casefold()
                and get("EventType") == "SetValue" and get("Details") == tag)
    return get("TargetFilename").casefold() == plan["file"].casefold()


def verify_run(folder, scope_file, expected_receipt_sha256):
    folder = local_path(folder)
    scope = decode(read(scope_file, 16_384))
    plan_bytes = read(folder / "plan.json", 32_768)
    receipt_bytes = read(folder / "receipt.json", 32_768)
    plan, receipt = decode(plan_bytes), decode(receipt_bytes)
    if sha256(receipt_bytes) != expected_receipt_sha256:
        raise ValueError("receipt_transfer_digest_mismatch")
    catalog_bytes = read(CATALOG, 16_384)
    catalog = decode(catalog_bytes)
    scenario = plan["scenario"]
    spec = catalog["scenarios"][scenario]
    run = plan["run_id"]
    host = plan["host_original"]
    if (not re.fullmatch(r"[a-f0-9]{32}", run) or folder.name != f"egis-lab-v2-{run}"
            or receipt["run_id"] != run or plan["version"] != VERSION or receipt["version"] != VERSION
            or receipt["status"] != "COMPLETE_PENDING_INTAKE" or receipt["plan_sha256"] != sha256(plan_bytes)
            or plan["scenario_manifest_sha256"] != sha256(catalog_bytes)
            or plan["template"] != spec["template"] or plan["expected_observations"] != spec["observations"]
            or plan["clock"] != catalog["clock"] or plan["role"] != "UNASSIGNED" or plan["gold"] != "NOT_GOLD"
            or plan["privacy"] != "PENDING_REVIEW" or plan["custody"] != "PRIVATE_CONTROLLED_LAB"
            or (plan["channel"], plan["provider"]) != (SYSMON if scenario == "objects" else SECURITY)
            or scope["authorized_offline_disposable_guest"] is not True
            or any(plan[key] != scope[key] for key in ("environment_id", "authorization_id", "guest_uuid"))
            or host.split(".")[0].casefold() != scope["guest_host"].casefold()
            or host.split(".")[0].casefold() == scope["development_host"].casefold()
            or type(plan["after_record_id"]) is not int or plan["after_record_id"] < 1
            or type(plan["driver_pid"]) is not int or plan["driver_pid"] < 1
            or not re.fullmatch(r"S-\d+(?:-\d+)+", plan["actor_sid"])):
        raise ValueError("run_scope_or_manifest_mismatch")
    started, ended = utc(plan["started_utc"]), utc(receipt["ended_utc"])
    if not timedelta(0) < ended - started <= timedelta(minutes=5):
        raise ValueError("run_window_invalid")
    execution = receipt["execution"]
    if scenario == "process":
        if (any(type(execution[key]) is not int or execution[key] != 0
                for key in ("parent_exit", "unrelated_exit"))
                or any(type(execution[key]) is not int or execution[key] <= 0
                       for key in ("parent_pid", "unrelated_pid"))):
            raise ValueError("unsuccessful_process")
    elif scenario == "auth":
        if (scope["one_failed_logon_authorized"] is not True or scope["test_account"] != plan["test_account"]
                or not re.fullmatch(r"egislab[a-z0-9_-]{1,12}", plan["test_account"], re.I)
                or plan["test_sid"] == plan["actor_sid"] or not re.fullmatch(r"S-\d+(?:-\d+)+", plan["test_sid"])
                or execution["success"] is not True or execution["failure"] is not True
                or execution["win32_error"] != 1326):
            raise ValueError("unsuccessful_test_auth")
    else:
        tag = "EGIS-" + run
        if (execution["created_sha256"] != sha256(tag.encode())
                or execution["modified_sha256"] != sha256((tag + "-APPENDED").encode())
                or execution["deleted"] is not True or execution["registry_roundtrip"] is not True
                or not plan["file"].endswith(f"\\{folder.name}\\probe.txt")
                or plan["registry_target"] != f'HKU\\{plan["actor_sid"]}\\Software\\{tag}\\Probe'):
            raise ValueError("unsuccessful_object_operations")
    expected = ["plan.json", "receipt.json", *(role + ".xml" for role in spec["observations"])]
    if {p.name for p in folder.iterdir()} != set(expected):
        raise ValueError("unexpected_run_membership")
    records = receipt["records"]
    if [r["role"] for r in records] != spec["observations"]:
        raise ValueError("invalid_observation_population")
    observed = []
    ids = set()
    for row in records:
        role = row["role"]
        if row["member"] != role + ".xml":
            raise ValueError("invalid_locator")
        raw = read(folder / row["member"], 65_536)
        raw_digest = sha256(raw)
        event = parse_xml_event(raw)
        event_id = int(event.event_record_id)
        if (row["sha256"] != raw_digest or type(row["event_record_id"]) is not int
                or row["event_record_id"] != event_id or event_id <= plan["after_record_id"]
                or event_id in ids or row["timestamp_original"] != event.timestamp_original
                or event.computer.casefold() != host.casefold()
                or (event.channel, event.provider) != (plan["channel"], plan["provider"])
                or event.event_id != CODES[role] or not started <= event.timestamp_utc < ended
                or not verify_fields(role, event, plan, execution)):
            raise ValueError("observation_scope_hash_or_execution_mismatch")
        ids.add(event_id)
        observed.append({
            "observation_role": role, "event_record_id": event_id, "event_id": event.event_id,
            "provider": event.provider, "channel": event.channel, "host": event.computer,
            "timestamp_original": event.timestamp_original, "timestamp_utc": event.timestamp_utc.isoformat(),
            "timestamp_precision_digits": event.timestamp_precision_digits, "event_data": event.event_data,
            "raw_sha256": raw_digest, "artifact_sha256": raw_digest,
            "raw_message_ref": f"egis-lab-v2://{run}/{row['member']}#0:{len(raw)}",
            "byte_offset": 0, "byte_length": len(raw), "ordinal": 0,
        })
    return {"version": VERSION, "status": "VERIFIED_OBSERVATION_SCOPE_NOT_ADMITTED",
            "run_id": run, "scenario": scenario, "environment_id": plan["environment_id"],
            "guest_uuid": plan["guest_uuid"], "template": plan["template"], "authorization_id": plan["authorization_id"],
            "receipt_sha256": expected_receipt_sha256, "plan_sha256": sha256(plan_bytes),
            "reviewer_type": "DETERMINISTIC_QA", "authority": "OWNER_DELEGATED",
            "reviewed_at_utc": datetime.now(timezone.utc).isoformat(),
            "gold": "NOT_GOLD", "role": "UNASSIGNED", "independence": "NOT_ESTABLISHED",
            "pending": ["source_rights", "privacy_and_custody", "incident_semantics_and_membership",
                        "independence_and_protected_metadata", "source_first_references", "scoring_freeze"],
            "observations": observed}
