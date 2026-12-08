"""Replay acquired PDS-01 bytes into private, unreviewed W3 development bundles."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from egis_soc.pds01_provisional import (
    VERSION, _rows, jsonl, link_annotations, load_bundle, replay_artifact,
    validate_membership,
)
from egis_soc.public_dev_intake import PublicDevIntake
from egis_soc.public_pilot_intake import _assert_no_links, _canonical
from egis_soc.real_identity_preview import V2_REPOSITORY, V2_REVISION


BASE = Path("D:/ml-for-cs/egis-w2-backup/pds01/review/source-grounded-v1")
HEAD = "b6f823b4f66b1090682785ce27a743fd9275d39f6bd798511669c51de899243d"
PACKAGES = {
    "owner-batch-seq000075-v1": "51aeb24b560367cda8ac768e94fa543a686ece717d4b774e663c793604e5c367",
    "technical-preflight-seq000075-v1": "7e01da6c4eb4db420f285625edd1d0ee462d0e9c737f191e68855c2eeb0f6aa9",
    "final-review-seq000075-v1": "4abf3aa1a40950eea1f3a73d596e9f4fe3522763b9a4067c275d1f1edcb9d2c9",
}
ORDER = ("S05", "S08", "S01", "S11", "S12", "S03", "S02", "S07", "S10", "S06")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _checked(path: Path, expected: str) -> bytes:
    _assert_no_links(path)
    raw = path.read_bytes()
    if _sha(raw) != expected:
        raise ValueError(f"pinned_input_hash_mismatch:{path.name}")
    return raw


def _write(path: Path, content: bytes) -> str:
    _assert_no_links(path)
    with path.open("xb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    return _sha(content)


def _latest_pin(store: PublicDevIntake) -> Path:
    pins = sorted(store.local_backup_root.glob("pds01-local-seq*.json"))
    if not pins:
        raise ValueError("pds01_local_pin_missing")
    store.verify_external_pin(pins[-1])
    return pins[-1]


def _read_and_pin(store: PublicDevIntake, key: str, workspace: Path) -> bytes:
    raw, head = store.read_provisional_development_artifact(
        key, external_pin_path=_latest_pin(store))
    store.pin_current_head(observed_head_sha256=head)
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
         str(workspace / "scripts/w2_public_dev_owner_pin.ps1")],
        capture_output=True, text=True, check=False)
    if result.returncode or "PDS01_LOCAL_BACKUP=CREATED" not in result.stdout:
        raise RuntimeError("pds01_local_backup_pin_failed:" + result.stderr.strip()[:200])
    _latest_pin(store)
    return raw


def main() -> int:
    workspace = Path(__file__).resolve().parents[1]
    store = PublicDevIntake(workspace)
    status = store.metadata_status()
    if (status["sequence"] < 75 or set(status["states"].values()) != {"acquired"}
            or len(status["states"]) != 15):
        raise ValueError("unexpected_pds01_acquisition_state")
    _latest_pin(store)
    packages = {name: json.loads(_checked(BASE / name / "manifest.json", digest))
                for name, digest in PACKAGES.items()}
    owner, boundaries, final = (packages[name] for name in PACKAGES)
    if (owner["audit_sequence"] != 75 or owner["audit_head_sha256"] != HEAD
            or boundaries["source_audit_head_sha256"] != HEAD
            or final["source_audit_head_sha256"] != HEAD
            or owner["owner_review_status"] != "UNREVIEWED"):
        raise ValueError("pinned_review_status_mismatch")
    rules_raw = (BASE / "boundary-rules-v1.json").read_bytes()
    rules = json.loads(rules_raw)["sources"]
    selected = BASE / "final-review-seq000075-v1"
    pairs = _checked(selected / "selected-50.tsv", final["output_sha256"]["selected-50.tsv"])
    facts = _checked(selected / "critical-facts-20.tsv", final["output_sha256"]["critical-facts-20.tsv"])
    output = store.local_backup_root / "development-provisional-v1"
    _assert_no_links(output)
    output.mkdir(exist_ok=True)
    totals = {"bundles": 0, "evidence_events": 0, "candidate_pairs": 0,
              "candidate_facts": 0, "source_records_replayed": 0}
    output_hashes: dict[str, str] = {}
    for group in ORDER:
        folder = output / group
        member_name = f"{group}-membership.tsv"
        membership_bytes = _checked(
            BASE / "owner-batch-seq000075-v1" / member_name,
            owner["files_sha256"][member_name])
        membership = _rows(membership_bytes)
        start, end = validate_membership(group, membership, rules[group])
        expected_count = sum(row["proposed_membership"] == "PROPOSED_INCLUDE"
                             for row in membership)
        if folder.exists():
            existing, existing_events = load_bundle(folder)
            if (len(existing_events) != expected_count or existing["scenario"] != group
                    or set(path.name for path in folder.iterdir()) != {
                        "bundle.json", "events.jsonl", "pairs.jsonl", "facts.jsonl"}):
                raise ValueError("incomplete_existing_provisional_bundle")
            if "repository" not in existing:
                existing["repository"] = V2_REPOSITORY
                existing["upstream_revision"] = V2_REVISION
                existing["source_review_audit_sequence"] = 75
                existing["source_review_audit_head_sha256"] = HEAD
                for artifact in existing["source_artifacts"]:
                    key = artifact["source_key"]
                    artifact["boundary_manifest_ref"] = (
                        f"technical-preflight-seq000075-v1/{key}.boundary.json")
                temporary = folder / "bundle.json.provisional-new"
                _write(temporary, _canonical(existing))
                os.replace(temporary, folder / "bundle.json")
                existing, existing_events = load_bundle(folder)
            digests = {name: _sha((folder / name).read_bytes()) for name in (
                "bundle.json", "events.jsonl", "pairs.jsonl", "facts.jsonl")}
            output_hashes[group] = _sha(_canonical(digests))
            totals["bundles"] += 1
            totals["evidence_events"] += expected_count
            totals["candidate_pairs"] += existing["candidate_pair_count"]
            totals["candidate_facts"] += existing["candidate_fact_count"]
            totals["source_records_replayed"] += len(membership)
            print(json.dumps({"scenario": group, "events": expected_count,
                              "reused_verified_bundle": True}, sort_keys=True), flush=True)
            continue
        events: list[dict[str, object]] = []
        refs: dict[str, str] = {}
        source_meta: list[dict[str, object]] = []
        for key in store.manifest:
            if store.groups[key] != group:
                continue
            spec = store.manifest[key]
            if key not in boundaries["candidate_manifest_sha256"]:
                raise ValueError("missing_pinned_boundary_manifest")
            boundary_sha = boundaries["candidate_manifest_sha256"][key]
            boundary = _checked(BASE / "technical-preflight-seq000075-v1" /
                                f"{key}.boundary.json", boundary_sha)
            raw = _read_and_pin(store, key, workspace)
            checked, indexes = replay_artifact(
                raw, boundary, membership, group=group, key=key,
                path=spec.path, source_sha256=spec.sha256,
                boundary_sha256=boundary_sha)
            if set(refs).intersection(indexes) or set(refs.values()).intersection(indexes.values()):
                raise ValueError("cross_artifact_evidence_collision")
            events.extend(checked)
            refs.update(indexes)
            source_meta.append({"source_key": key, "repository_path": spec.path,
                                "artifact_sha256": spec.sha256,
                                "boundary_manifest_ref":
                                f"technical-preflight-seq000075-v1/{key}.boundary.json",
                                "boundary_manifest_sha256": boundary_sha,
                                "record_count": sum(row["source_key"] == key for row in membership)})
        if len(events) != expected_count or len(refs) != expected_count:
            raise ValueError("incomplete_replayed_incident")
        events.sort(key=lambda e: (e["timestamp_utc"], e["source_key"], e["ordinal"]))
        linked_pairs, linked_facts = link_annotations(group, pairs, facts, refs)
        incident_id = f"PDS01-DEV-{group}-v1"
        bundle = {
            "version": VERSION, "status": "UNREVIEWED_DEVELOPMENT",
            "incident_id": incident_id, "tenant_id": "UNKNOWN",
            "source_dataset": "PDS-01", "scenario": group,
            "repository": V2_REPOSITORY, "upstream_revision": V2_REVISION,
            "source_review_audit_sequence": 75,
            "source_review_audit_head_sha256": HEAD,
            "environment_id": "PDS01_PRIVATE_DEVELOPMENT",
            "partition": "train_designated_grouped", "lineage_group": "PDS01_ALL",
            "upstream_original_run_id": "UNKNOWN",
            "possible_shared_lineage": ["S01", "S02"] if group in {"S01", "S02"} else [],
            "timeline": {"proposed_start_utc": start, "proposed_end_utc": end,
                         "first_event_utc": events[0]["timestamp_utc"],
                         "last_event_utc": events[-1]["timestamp_utc"]},
            "entities": {"hosts_observed": sorted({e["host"] for e in events}),
                         "tenant_status": "UNVERIFIED"},
            "evidence_ids": [event["evidence_id"] for event in events],
            "source_artifacts": source_meta,
            "membership_manifest": {"relative_path": f"owner-batch-seq000075-v1/{member_name}",
                                    "sha256": owner["files_sha256"][member_name]},
            "boundary_status": "AI_PROPOSED_NOT_OWNER_REVIEWED",
            "annotation_status": "AI_PROPOSED_UNREVIEWED_NOT_GOLD",
            "missing_telemetry": ["independent_alert", "security_or_edr_confirmation",
                                  "packet_trace", "verified_outcome", "complete_attack_history"],
            "limitations": ["scenario and incident membership unreviewed",
                            "source rights/privacy and tenant scope unreviewed",
                            "upstream original run unknown",
                            "S07 credential-like strings redacted in development export" if group == "S07" else
                            "no claim of complete incident or observed outcome"],
            "candidate_pair_count": len(linked_pairs),
            "candidate_fact_count": len(linked_facts),
        }
        folder.mkdir()
        digests = {
            "bundle.json": _write(folder / "bundle.json", _canonical(bundle)),
            "events.jsonl": _write(folder / "events.jsonl", jsonl(events)),
            "pairs.jsonl": _write(folder / "pairs.jsonl", jsonl(linked_pairs)),
            "facts.jsonl": _write(folder / "facts.jsonl", jsonl(linked_facts)),
        }
        loaded, observed_events = load_bundle(folder)
        if loaded != bundle or len(observed_events) != expected_count:
            raise ValueError("written_bundle_does_not_reload")
        output_hashes[group] = _sha(_canonical(digests))
        totals["bundles"] += 1
        totals["evidence_events"] += expected_count
        totals["candidate_pairs"] += len(linked_pairs)
        totals["candidate_facts"] += len(linked_facts)
        totals["source_records_replayed"] += len(membership)
        print(json.dumps({"scenario": group, "events": expected_count,
                          "source_records": len(membership)}, sort_keys=True), flush=True)
    if totals != {"bundles": 10, "evidence_events": 162320,
                  "candidate_pairs": 50, "candidate_facts": 20,
                  "source_records_replayed": 231408}:
        raise ValueError("unexpected_provisional_dataset_counts")
    report = {"version": VERSION, "status": "UNREVIEWED_DEVELOPMENT",
              "source_audit_sequence_at_review": 75,
              "source_audit_head_at_review": HEAD, "packages_sha256": PACKAGES,
              "output_hashes": output_hashes, "counts": totals,
              "production_real_id_count": 0, "human_reviewed_label_count": 0,
              "accepted_pilot_count": 0}
    _write(output / "manifest.json", _canonical(report))
    print(json.dumps(totals, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
