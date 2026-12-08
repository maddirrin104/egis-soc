"""Create/check a private, source-first PDS-01 owner decision brief.

Reads pinned development artifacts and pre-annotation source triage sheets.
Writes no source decision, human annotation, REAL identity, or gold fact.
"""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_review_workflow import (
    PROVISIONAL_ROOT, REVIEW_ROOT, SOURCE_PACKAGE_SHA256, ReviewWorkflow,
    _checked, _write_new,
)
from egis_soc.public_pilot_intake import _assert_no_links
from w2_pds01_automated_review import OUTPUT as AUTOMATED_ROOT, validate_output


WORKSPACE = Path(__file__).resolve().parents[1]
OUTPUT = Path("D:/ml-for-cs/egis-w2-backup/pds01/review/final-blockers-v1")
AUTOMATED_MANIFEST_SHA256 = "e2cc4dff8e6c77ef8f69b408630da33ce781c324fd81e64fd89f0e7f093d0f23"
PACKET_MANIFEST_SHA256 = "9a43e77dfe7893f32c640d82005f5218bd163490695d4ab21cd057b120bc48cb"
VERSION = "pds01-final-blocker-brief-1"
LOCATOR = re.compile(r"PDS01-LOC3-[A-Z2-7]+")
DIRECT = "The cited Sysmon event recorded "
SENSITIVE = re.compile(r"(?i)(?:password|--pass\b|\s-p\s+|credential|secret|token)")
FIELD_PRIORITY = {
    1: ("CommandLine", "Image", "ParentImage"),
    3: ("DestinationIp", "DestinationPort", "Image"),
    7: ("ImageLoaded", "Image"),
    11: ("TargetFilename", "Image"),
    13: ("TargetObject", "Details", "Image"),
    23: ("TargetFilename", "Image"),
}


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _jsonl(rows: list[dict]) -> bytes:
    return b"".join(canonical_bytes(row) + b"\n" for row in rows)


def _saved_review() -> tuple[dict, dict[str, list[dict]]]:
    manifest = validate_output(AUTOMATED_ROOT)
    _checked(AUTOMATED_ROOT / "manifest.json", AUTOMATED_MANIFEST_SHA256)
    rows = {
        name: [json.loads(line) for line in _checked(
            AUTOMATED_ROOT / f"{name}.jsonl",
            manifest["output_sha256"][f"{name}.jsonl"]).splitlines()]
        for name in ("sources", "pairs", "facts")
    }
    return manifest, rows


def _field_assertion(statement: str) -> tuple[str, str] | None:
    if not statement.startswith(DIRECT) or not statement.endswith("."):
        return None
    body = statement[len(DIRECT):-1]
    if " as " not in body:
        return None
    field, value = body.split(" as ", 1)
    return (field, value) if field.isidentifier() and value else None


def _anchor_refs(sheet: bytes) -> list[str]:
    text = sheet.decode("utf-8")
    if "## Key source events for owner triage" not in text:
        raise ValueError("source_triage_section_missing")
    section = text.split("## Key source events for owner triage", 1)[1]
    section = section.split("## Overlap, missing evidence and source rights", 1)[0]
    return list(dict.fromkeys(LOCATOR.findall(section)))


def _source_first_candidate(group: str, event: dict,
                            used: set[tuple[str, str]]) -> dict | None:
    fields = event["event_data"]
    for field in FIELD_PRIORITY.get(event["event_id"], ("Image", "TargetFilename")):
        value = fields.get(field)
        if (not isinstance(value, str) or not value or value == "[REDACTED]"
                or len(value) > 200 or (group == "S07" and field == "CommandLine")
                or SENSITIVE.search(value) or (field, value) in used):
            continue
        used.add((field, value))
        return {
            "version": VERSION, "scenario": group, "status": "SOURCE_FIRST_CANDIDATE",
            "gold_status": "NOT_GOLD", "support_status": "DIRECT_FIELD_OBSERVED_DEV_ONLY",
            "criticality": "UNASSESSED", "observability": "direct_field_in_provisional_event",
            "statement": f"{DIRECT}{field} as {value}.", "field": field,
            "evidence_id": event["evidence_id"], "source_ref": event["source_ref"],
            "source_key": event["source_key"], "event_id": event["event_id"],
            "event_time_utc": event["timestamp_utc"], "raw_sha256": event["raw_sha256"],
            "review_instruction": "Inspect exact source event, incident relevance, distinctness, observability and criticality before any human decision.",
        }
    return None


def _build() -> tuple[dict[str, bytes], dict]:
    manifest, reviewed = _saved_review()
    workflow = ReviewWorkflow(WORKSPACE)
    state = workflow.state()
    sources, pairs, facts = (reviewed[name] for name in ("sources", "pairs", "facts"))
    by_group = {source["scenario"]: source for source in sources}
    pairs_by_group: dict[str, list[dict]] = defaultdict(list)
    facts_by_group: dict[str, list[dict]] = defaultdict(list)
    for row in pairs:
        pairs_by_group[row["scenario"]].append(row)
    for row in facts:
        facts_by_group[row["scenario"]].append(row)

    dossiers: list[dict] = []
    pair_queue: list[dict] = []
    fact_queue: list[dict] = []
    new_candidates: list[dict] = []
    anchor_counts: dict[str, int] = {}
    for group, source in by_group.items():
        sheet = _checked(
            REVIEW_ROOT / "owner-batch-seq000075-v1" / f"{group}-review.md",
            source["source_review_sheet_sha256"])
        anchor_refs = _anchor_refs(sheet)
        anchor_counts[group] = len(anchor_refs)
        yaml_match = re.search(r"^Pinned YAML: (https://\S+)$", sheet.decode("utf-8"), re.M)
        author_match = re.search(r"^YAML author: (.+?)\. YAML environment:",
                                 sheet.decode("utf-8"), re.M)
        if not yaml_match or not author_match:
            raise ValueError(f"source_yaml_metadata_missing:{group}")
        wanted = set(anchor_refs)
        wanted.update(p["source_ref"] for p in pairs_by_group[group])
        wanted.update(f["source_ref"] for f in facts_by_group[group])
        events: dict[str, dict] = {}
        count = 0
        with (PROVISIONAL_ROOT / group / "events.jsonl").open("rb") as stream:
            for line in stream:
                event = json.loads(line)
                count += 1
                if event["source_ref"] in wanted:
                    if event["source_ref"] in events:
                        raise ValueError(f"duplicate_requested_locator:{group}")
                    if (event["incident_id"] != f"PDS01-DEV-{group}-v1"
                            or event["tenant_id"] != "UNKNOWN"):
                        raise ValueError(f"requested_event_scope_mismatch:{group}")
                    events[event["source_ref"]] = event
        if count != source["included_evidence_count"]:
            raise ValueError(f"provisional_event_count_mismatch:{group}")
        if not all(p["source_ref"] in events for p in pairs_by_group[group]):
            raise ValueError(f"pair_source_ref_missing:{group}")
        if not all(f["source_ref"] in events for f in facts_by_group[group]):
            raise ValueError(f"fact_source_ref_missing:{group}")

        for pair in pairs_by_group[group]:
            event = events[pair["source_ref"]]
            if (pair["evidence_ids"] != [event["evidence_id"]]
                    or pair["raw_sha256"] != event["raw_sha256"]):
                raise ValueError(f"pair_source_identity_mismatch:{pair['pair_id']}")
            direct = _field_assertion(pair["claim"])
            if pair["reviewed_label"] == "supported":
                if (direct is None or event["event_data"].get(direct[0]) != direct[1]):
                    raise ValueError(f"supported_pair_not_exact_field:{pair['pair_id']}")
                finding = "CITED_FIELD_EQUALITY_CONFIRMED; attack outcome not inferred"
            elif pair["reviewed_label"] == "contradicted":
                ip = ipaddress.ip_address(event["event_data"].get("DestinationIp", ""))
                if (pair["reason_code"] != "NONPUBLIC_DESTINATION_DIRECT_REFUTATION"
                        or not (ip.is_loopback or ip.is_private)):
                    raise ValueError(f"contradiction_not_direct:{pair['pair_id']}")
                finding = "SAME_EVENT_NONPUBLIC_IP_DIRECTLY_REFUTES_EXTERNAL_HOST"
            else:
                expected = {
                    "NETWORK_METADATA_NO_TRANSFER_OUTCOME": 3,
                    "PROCESS_LAUNCH_NO_DELETION_OUTCOME": 1,
                    "FILE_CREATION_NO_ENCRYPTION_OUTCOME": 11,
                }
                if event["event_id"] != expected.get(pair["reason_code"]):
                    raise ValueError(f"insufficient_pair_reason_mismatch:{pair['pair_id']}")
                finding = "CITED_EVENT_DOES_NOT_ESTABLISH_ASSERTED_OUTCOME"
            pair_queue.append({
                "scenario": group, "pair_id": pair["pair_id"],
                "machine_label": pair["reviewed_label"], "human_label": "PENDING",
                "claim": pair["claim"], "evidence_id": event["evidence_id"],
                "source_ref": event["source_ref"], "raw_sha256": event["raw_sha256"],
                "event_time_utc": event["timestamp_utc"],
                "reason_code": pair["reason_code"], "cross_check": finding,
                "review_priority": "HIGH" if pair["reviewed_label"] != "supported" else "NORMAL",
            })

        used: set[tuple[str, str]] = set()
        for fact in facts_by_group[group]:
            event = events[fact["source_ref"]]
            direct = _field_assertion(fact["statement"])
            if (direct is None or event["event_data"].get(direct[0]) != direct[1]
                    or fact["evidence_ids"] != [event["evidence_id"]]
                    or fact["raw_sha256"] != event["raw_sha256"]):
                raise ValueError(f"candidate_fact_not_direct:{fact['fact_id']}")
            repeated = direct in used
            used.add(direct)
            fact_queue.append({
                "scenario": group, "fact_id": fact["fact_id"],
                "status": "AI_REVIEWED_DEV", "gold_status": "NOT_GOLD",
                "statement": fact["statement"], "evidence_id": event["evidence_id"],
                "source_ref": event["source_ref"], "raw_sha256": event["raw_sha256"],
                "machine_criticality": fact["criticality"],
                "duplicate_statement_in_scenario": repeated,
                "human_support_criticality_observability": "PENDING",
            })
        for ref in anchor_refs:
            event = events.get(ref)
            if event is None:  # e.g. S06 side-file duplicates excluded from provisional scope
                continue
            if event["evidence_id"] in {f["evidence_ids"][0] for f in facts_by_group[group]}:
                continue
            candidate = _source_first_candidate(group, event, used)
            if candidate is not None:
                candidate["candidate_id"] = f"PDS01-{group}-SF-{len([c for c in new_candidates if c['scenario'] == group]) + 1:02d}"
                new_candidates.append(candidate)

        dossiers.append({
            "version": VERSION, "scenario": group, "proposal": "PENDING",
            "repository": source["repository"], "revision": source["upstream_revision"],
            "yaml_url": yaml_match.group(1), "yaml_author": author_match.group(1),
            "repository_license_url": "https://github.com/splunk/attack_data/blob/eac2f8f675ec31a6618003399dcc53641524e673/LICENSE",
            "repository_license_metadata": "Apache-2.0",
            "payload_rights": "UNKNOWN", "applicable_per_file_notices": "UNVERIFIED",
            "source_privacy_disposition": "UNVERIFIED",
            "tenant_or_defensible_source_scope": "UNKNOWN",
            "original_run_id": "UNKNOWN", "independent_original_incident": "UNVERIFIED",
            "boundary": source["timeline"],
            "boundary_status": "TECHNICALLY_REPRODUCIBLE_OWNER_UNREVIEWED",
            "source_artifacts": source["source_artifacts"],
            "source_sheet_sha256": source["source_review_sheet_sha256"],
            "membership_manifest_sha256": source["membership_manifest_sha256"],
            "included_events": source["included_evidence_count"],
            "source_records": source["source_record_count"],
            "possible_shared_lineage": source["possible_shared_lineage"],
            "lineage_handling": "PDS01_ALL_TRAIN_DESIGNATED",
            "triage_anchor_count": len(anchor_refs),
            "human_source_decision": "PENDING",
            "decision_needs": ["payload-specific rights and applicable notices",
                               "privacy/local-use disposition", "tenant or defensible source scope",
                               "triage and complete UTC/membership review",
                               "original run/incident lineage if claiming original M1"],
        })

    label_counts = dict(Counter(p["machine_label"] for p in pair_queue))
    if (len(dossiers), len(pair_queue), len(fact_queue)) != (10, 50, 20):
        raise ValueError("fixed_review_denominator_changed")
    if label_counts != {"supported": 46, "contradicted": 1, "insufficient": 3}:
        raise ValueError("fixed_review_label_distribution_changed")
    if sum(d["included_events"] for d in dossiers) != 162320:
        raise ValueError("fixed_event_denominator_changed")
    report = [
        "# PDS-01 final blocker brief — owner review, v1", "",
        "Private, development-only. All source decisions remain PENDING. No owner approval, REAL ID or gold label was generated.", "",
        "## Verified source identity and unresolved gates", "",
        "| Scenario | Source keys | Events | Candidate boundary | Rights / tenant / run | Decision |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for d in dossiers:
        keys = ", ".join(a["source_key"] for a in d["source_artifacts"])
        timeline = d["boundary"]
        report.append(f"| {d['scenario']} | {keys} | {d['included_events']:,} | "
                      f"{timeline['proposed_start_utc']} to {timeline['proposed_end_utc']} | "
                      "UNKNOWN / UNKNOWN / UNKNOWN | PENDING |")
    report.extend([
        "", "Each `sources.jsonl` row pins the upstream YAML link, artifact path and SHA-256, "
        "boundary-manifest SHA-256, source-sheet SHA-256 and full membership-manifest SHA-256. "
        "The repository LICENSE is Apache-2.0 metadata; no payload-specific rights or notice conclusion follows. "
        "The public YAMLs identify `attack_range` and authors, not tenant or original-run identity.", "",
        "S01/S02 share hosts and 22 ProcessGuid values in the pinned source audit, with no exact raw-row overlap. "
        "They may share ancestry; independence is unproved. S06's nine side-file duplicates were excluded. "
        "All ten remain in one conservative train-designated component.", "",
        "## Annotation review queue", "",
        "50/50 fixed pairs have cited in-scope evidence and machine labels: 46 direct-field Supported, "
        "one same-event nonpublic-IP Contradicted, three outcome Insufficient. "
        "All 50 await human judgment. Review the four non-Supported items first: "
        "PDS01-S01-PAIR-05, PDS01-S02-PAIR-05, PDS01-S07-PAIR-05, PDS01-S12-PAIR-05. "
        "Do not infer exfiltration, deletion or encryption from the cited event type.", "",
        "20/20 existing candidate facts have direct field evidence for development, but three scenarios "
        "contain a repeated statement (S01, S02, S06) and S11-FACT-01 is low-criticality. "
        f"A bounded source-first scan of {sum(anchor_counts.values())} pre-annotation triage locators "
        f"found {len(new_candidates)} additional distinct direct-field candidates. "
        "They need independent human incident-role, support, observability and criticality review. "
        "This bounded scan cannot establish that the 5–10 gold-fact aim is met or that no other facts were omitted.", "",
        "## Original M1 assessment", "",
        "Verified independent original incidents: 0; accepted original M1 incidents: 0/10; "
        "development-only provisional scenario windows: 10. Actual number of independent original incidents is UNKNOWN. "
        "At least ten accepted original incidents remain missing against M1. "
        "Distinct YAML names, timestamps and provisional incident IDs cannot establish original-run independence.", "",
        "## Owner actions in priority order", "",
        "1. For each source, attach exact rights/notice and privacy evidence or mark PENDING; verify the pinned artifact hash.",
        "2. Review proposed UTC endpoints and full membership rule against the short triage anchors; record tenant/source scope, triage and S01/S02 lineage uncertainty.",
        "3. Decide each source in the protected workflow; only eligible approved sources may proceed to guarded replay.",
        "4. Inspect the four high-priority pairs, then remaining 46 pairs; review 20 existing and new source-first fact candidates without promoting machine labels to gold.",
        "5. After valid source-specific decisions, run guarded REAL/W1 QA, audit independent original incidents, and reassess M1. Preserve PENDING when evidence is absent.", "",
        "## Artifact index", "",
        "`sources.jsonl` is the ten-source evidence dossier; `pairs_review.jsonl` and `facts_review.jsonl` "
        "are compact human queues; `source_first_candidates.jsonl` lists additional event-grounded candidates. "
        "`validation.json` records checked denominators and limitations; `manifest.json` pins every output. "
        "The original automated and provisional packages remain unchanged.", "",
    ])
    validation = {
        "version": VERSION, "result": "PASS_DEV_ONLY",
        "checks": ["automated_manifest_and_records_hashes", "ten_source_sheets_hashes",
                   "all_50_pair_exact_evidence_bindings", "all_20_fact_exact_field_bindings",
                   "same_event_direct_contradiction", "insufficient_outcome_event_types",
                   "provisional_event_scope_and_counts", "source_first_anchor_binding"],
        "limits": ["no_payload_rights_attestation", "no_owner_source_decision",
                   "no_verified_original_run", "no_human_gold",
                   "bounded_source_first_triage_not_complete_omission_audit"],
        "counts": {"sources": len(dossiers), "events": 162320,
                   "pairs": len(pair_queue), "machine_labels": label_counts,
                   "existing_fact_candidates": len(fact_queue),
                   "new_source_first_candidates": len(new_candidates),
                   "reviewed_triage_locators": sum(anchor_counts.values()),
                   "verified_independent_original_incidents": 0,
                   "accepted_original_incidents": 0,
                   "owner_source_decisions_at_creation": state["counts"]["sources_decided"],
                   "owner_pair_labels_at_creation": state["counts"]["pairs_human_labeled"],
                   "owner_fact_reviews_at_creation": state["counts"]["facts_human_reviewed"]},
    }
    files = {"report.md": "\n".join(report).encode("utf-8"),
             "sources.jsonl": _jsonl(dossiers),
             "pairs_review.jsonl": _jsonl(pair_queue),
             "facts_review.jsonl": _jsonl(fact_queue),
             "source_first_candidates.jsonl": _jsonl(new_candidates),
             "validation.json": canonical_bytes(validation)}
    packet = {"version": VERSION,
              "created_at_utc": datetime.now(timezone.utc).isoformat(),
              "automated_manifest_sha256": AUTOMATED_MANIFEST_SHA256,
              "provisional_manifest_sha256": manifest["input_sha256"]["provisional_dataset_manifest"],
              "source_audit_sequence": manifest["source_audit_sequence"],
              "source_audit_head_sha256": manifest["source_audit_head_sha256"],
              "source_review_package_sha256": SOURCE_PACKAGE_SHA256,
              "output_sha256": {name: _sha(raw) for name, raw in files.items()}}
    return files, packet


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    _assert_no_links(OUTPUT)
    if args.check:
        source_manifest, _ = _saved_review()
        raw = _checked(OUTPUT / "manifest.json", PACKET_MANIFEST_SHA256)
        packet = json.loads(raw)
        if (canonical_bytes(packet) != raw or packet.get("version") != VERSION
                or packet.get("automated_manifest_sha256") != AUTOMATED_MANIFEST_SHA256
                or packet.get("source_audit_head_sha256") != source_manifest["source_audit_head_sha256"]
                or set(packet.get("output_sha256", {})) != {
                    "report.md", "sources.jsonl", "pairs_review.jsonl",
                    "facts_review.jsonl", "source_first_candidates.jsonl", "validation.json"}):
            raise ValueError("blocker_packet_manifest_invalid")
        for name, digest in packet["output_sha256"].items():
            _checked(OUTPUT / name, digest)
        validation = json.loads((OUTPUT / "validation.json").read_bytes())
        if validation.get("result") != "PASS_DEV_ONLY":
            raise ValueError("blocker_packet_validation_invalid")
    else:
        if OUTPUT.exists() and any(OUTPUT.iterdir()):
            raise FileExistsError("blocker_packet_exists; use --check")
        files, packet = _build()
        OUTPUT.mkdir(exist_ok=True)
        for name, raw in files.items():
            _write_new(OUTPUT / name, raw)
        _write_new(OUTPUT / "manifest.json", canonical_bytes(packet))
        validation = json.loads(files["validation.json"])
    print(json.dumps({"result": "PASS_DEV_ONLY", "output": str(OUTPUT),
                      "manifest_sha256": _sha((OUTPUT / "manifest.json").read_bytes()),
                      "counts": validation["counts"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
