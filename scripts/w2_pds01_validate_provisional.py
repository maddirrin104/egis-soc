"""Validate private PDS-01 development output without opening raw telemetry."""

from __future__ import annotations

import hashlib
import json
import base64
import re
from pathlib import Path

from egis_soc.pds01_provisional import VERSION, jsonl, load_bundle
from egis_soc.integrity import canonical_bytes
from egis_soc.public_dev_intake import PublicDevIntake
from egis_soc.public_pilot_intake import _canonical


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source_ref(event: dict[str, object]) -> str:
    original = event["timestamp_original"]
    fraction = re.search(r"\.(\d+)(?:Z|[+-]\d{2}:\d{2})$", original)
    locator = {
        "artifact_key": event["source_key"],
        "repository_path": event["repository_path"],
        "artifact_sha256": event["artifact_sha256"],
        "ordinal": event["ordinal"], "byte_offset": event["byte_offset"],
        "byte_length": event["byte_length"], "raw_sha256": event["raw_sha256"],
        "event_record_id": event["event_record_id"],
        "event_time_utc": event["timestamp_utc"],
        "event_code": event["event_id"], "channel": event["channel"],
        "timestamp_original": original,
        "timestamp_precision_digits": len(fraction[1]) if fraction else 0,
    }
    return "PDS01-LOC3-" + base64.b32encode(
        hashlib.sha256(canonical_bytes(locator)).digest()
    ).decode("ascii").rstrip("=")


def main() -> int:
    workspace = Path(__file__).resolve().parents[1]
    store = PublicDevIntake(workspace)
    status = store.metadata_status()
    pins = sorted(store.local_backup_root.glob("pds01-local-seq*.json"))
    if not pins or store.verify_external_pin(pins[-1]) != status["head_sha256"]:
        raise ValueError("unverified_current_pds01_head")
    root = store.local_backup_root / "development-provisional-v1"
    manifest = json.loads((root / "manifest.json").read_bytes())
    if (manifest.get("version") != VERSION
            or manifest.get("status") != "UNREVIEWED_DEVELOPMENT"
            or manifest.get("production_real_id_count") != 0
            or manifest.get("human_reviewed_label_count") != 0
            or manifest.get("accepted_pilot_count") != 0
            or set(manifest["output_hashes"]) != {
                "S05", "S08", "S01", "S11", "S12", "S03", "S02", "S07", "S10", "S06"}):
        raise ValueError("invalid_provisional_manifest")
    review_root = store.local_backup_root / "review/source-grounded-v1"
    for package_name, expected in manifest["packages_sha256"].items():
        package_dir = review_root / package_name
        package_file = package_dir / "manifest.json"
        if _sha(package_file) != expected:
            raise ValueError("source_review_package_hash_mismatch")
        package = json.loads(package_file.read_bytes())
        for name, digest in package.get("files_sha256", {}).items():
            if _sha(package_dir / name) != digest:
                raise ValueError("source_review_file_hash_mismatch")
        for key, digest in package.get("candidate_manifest_sha256", {}).items():
            if _sha(package_dir / f"{key}.boundary.json") != digest:
                raise ValueError("boundary_candidate_hash_mismatch")
        for name, digest in package.get("output_sha256", {}).items():
            if _sha(package_dir / name) != digest:
                raise ValueError("annotation_review_file_hash_mismatch")
        for key, digest in package.get("source_inventory_sha256", {}).items():
            matches = list(review_root.glob(f"{key}-*.events.jsonl"))
            if len(matches) != 1 or _sha(matches[0]) != digest:
                raise ValueError("source_inventory_hash_mismatch")
    totals = {"bundles": 0, "evidence_events": 0, "candidate_pairs": 0,
              "candidate_facts": 0, "source_records_replayed": 0}
    global_ids: set[str] = set()
    global_refs: set[str] = set()
    global_raw: dict[str, str] = {}
    for group in manifest["output_hashes"]:
        folder = root / group
        files = {name: _sha(folder / name) for name in (
            "bundle.json", "events.jsonl", "pairs.jsonl", "facts.jsonl")}
        if hashlib.sha256(_canonical(files)).hexdigest() != manifest["output_hashes"][group]:
            raise ValueError("provisional_output_hash_mismatch")
        bundle, events = load_bundle(folder)
        if (bundle["scenario"] != group or bundle["partition"] != "train_designated_grouped"
                or bundle["lineage_group"] != "PDS01_ALL"
                or bundle["upstream_original_run_id"] != "UNKNOWN"
                or bundle["tenant_id"] != "UNKNOWN"
                or (folder / "events.jsonl").read_bytes() != jsonl(events)):
            raise ValueError("provisional_scope_or_regeneration_mismatch")
        if [event["timestamp_utc"] for event in events] != sorted(
                event["timestamp_utc"] for event in events):
            raise ValueError("provisional_timeline_not_sorted")
        if (events[0]["timestamp_utc"] != bundle["timeline"]["first_event_utc"]
                or events[-1]["timestamp_utc"] != bundle["timeline"]["last_event_utc"]
                or not bundle["timeline"]["proposed_start_utc"] <= events[0]["timestamp_utc"]
                <= events[-1]["timestamp_utc"] <= bundle["timeline"]["proposed_end_utc"]):
            raise ValueError("provisional_timeline_mismatch")
        for event in events:
            if event["evidence_id"] in global_ids or event["source_ref"] in global_refs:
                raise ValueError("cross_incident_source_or_evidence_reuse")
            other_group = global_raw.get(event["raw_sha256"])
            if other_group is not None and other_group != group:
                raise ValueError("cross_incident_exact_raw_duplicate")
            global_raw[event["raw_sha256"]] = group
            if event["source_ref"] != _source_ref(event):
                raise ValueError("source_ref_does_not_resolve_to_replayed_locator")
            global_ids.add(event["evidence_id"])
            global_refs.add(event["source_ref"])
            if (group == "S06" and event["source_key"] != "S06-03"
                    or group == "S07" and any(
                        event["event_data"].get(field) not in (None, "[REDACTED]")
                        for field in ("CommandLine", "ParentCommandLine", "Details", "User"))):
                raise ValueError("duplicate_or_privacy_export_failure")
            if group == "S07" and any(re.search(
                    r"(?i)(?:\s-p\s+|--password\b|password\s*=)", value)
                    for value in event["event_data"].values()):
                raise ValueError("credential_marker_in_development_export")
        if group in {"S01", "S02"} and bundle["possible_shared_lineage"] != ["S01", "S02"]:
            raise ValueError("shared_lineage_warning_missing")
        pairs = [json.loads(line) for line in (folder / "pairs.jsonl").read_bytes().splitlines()]
        facts = [json.loads(line) for line in (folder / "facts.jsonl").read_bytes().splitlines()]
        if (len(pairs) != 5 or len(facts) != 2
                or any(item["annotation_source"] != "AI_PROPOSED" for item in pairs + facts)):
            raise ValueError("annotation_count_or_status_mismatch")
        totals["bundles"] += 1
        totals["evidence_events"] += len(events)
        totals["candidate_pairs"] += len(pairs)
        totals["candidate_facts"] += len(facts)
        totals["source_records_replayed"] += sum(
            artifact["record_count"] for artifact in bundle["source_artifacts"])
    if totals != manifest["counts"]:
        raise ValueError("provisional_total_mismatch")
    print(json.dumps({"result": "PASS", "audit_sequence": status["sequence"],
                      "audit_head_sha256": status["head_sha256"],
                      "counts": totals}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
