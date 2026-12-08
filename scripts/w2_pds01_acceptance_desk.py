"""Build or verify a private, create-only PDS-01 machine review packet.

The packet summarizes already pinned development evidence. It never records an
owner action, accepts a source, allocates a REAL ID, or creates gold labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_automated_review import review_all
from egis_soc.pds01_review_workflow import ReviewWorkflow, _checked, _write_new
from egis_soc.public_pilot_intake import _assert_no_links
from w2_pds01_automated_review import OUTPUT as AUTOMATED_ROOT, validate_output


WORKSPACE = Path(__file__).resolve().parents[1]
OUTPUT = Path("D:/ml-for-cs/egis-w2-backup/pds01/review/acceptance-desk-v1")
AUTOMATED_MANIFEST_SHA256 = "e2cc4dff8e6c77ef8f69b408630da33ce781c324fd81e64fd89f0e7f093d0f23"
PACKET_MANIFEST_SHA256 = "54f8013fb3a1b488baff1623a889a278baadde7e8bbc306daf731c7c547e5cb3"
VERSION = "pds01-acceptance-desk-1"


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _jsonl(rows: list[dict[str, object]]) -> bytes:
    return b"".join(canonical_bytes(row) + b"\n" for row in rows)


def _inputs() -> tuple[dict, dict[str, list[dict]]]:
    manifest = validate_output(AUTOMATED_ROOT)
    _checked(AUTOMATED_ROOT / "manifest.json", AUTOMATED_MANIFEST_SHA256)
    rows = {
        name: [json.loads(line) for line in
               (AUTOMATED_ROOT / f"{name}.jsonl").read_bytes().splitlines()]
        for name in ("sources", "pairs", "facts")
    }
    # Re-run the evidence-bound rules and compare every record. This is a
    # deterministic replay check, not a second human annotation.
    recomputed = review_all(WORKSPACE)
    for name in rows:
        if rows[name] != recomputed[name]:
            raise ValueError(f"automated_{name}_replay_disagrees")
    return manifest, rows


def _packet() -> tuple[dict[str, bytes], dict]:
    manifest, rows = _inputs()
    sources, pairs, facts = (rows[name] for name in ("sources", "pairs", "facts"))
    workflow = ReviewWorkflow(WORKSPACE)
    state = workflow.state()
    if workflow.completed_response() is not None:
        raise ValueError("completed_owner_response_exists; desk_snapshot_needs_new_version")
    expected_empty = {
        "sources_decided": 0, "pairs_acted": 0, "pairs_human_labeled": 0,
        "facts_acted": 0, "facts_human_reviewed": 0,
        "source_first_acted": 0, "source_first_reviewed": 0,
    }
    if any(state["counts"].get(key) != value for key, value in expected_empty.items()):
        raise ValueError("owner_decisions_exist; desk_snapshot_needs_new_version")
    if len(list(workflow.rights_root.iterdir())) != 0:
        raise ValueError("owner_rights_evidence_exists; desk_snapshot_needs_new_version")

    disagreement = [
        {"pair_id": p["pair_id"], "prior": p["prior_ai_proposed_label"],
         "replayed": p["reviewed_label"]}
        for p in pairs if not p["agrees_with_prior_proposal"]
    ]
    grouped: dict[tuple[str, str], list[str]] = defaultdict(list)
    for fact in facts:
        grouped[(fact["scenario"], fact["statement"])].append(fact["fact_id"])
    duplicates = [
        {"scenario": group, "fact_ids": ids,
         "finding": "repeated_statement_distinct_citations_not_extra_gold_fact"}
        for (group, _statement), ids in grouped.items() if len(ids) > 1
    ]
    checks: list[dict[str, object]] = [
        {"kind": "DUPLICATE_FACT_STATEMENT", **item} for item in duplicates
    ]
    checks.extend({
        "kind": "LOW_CRITICALITY_FACT", "scenario": f["scenario"],
        "fact_id": f["fact_id"],
        "finding": "direct field support does not meet high_or_medium gold criticality",
    } for f in facts if f["criticality"] == "low")
    checks.extend({
        "kind": "OUTCOME_CLAIM_UNPROVEN", "scenario": p["scenario"],
        "pair_id": p["pair_id"], "reviewed_label": p["reviewed_label"],
        "finding": p["reason_code"],
    } for p in pairs if p["reason_code"] in {
        "NETWORK_METADATA_NO_TRANSFER_OUTCOME",
        "PROCESS_LAUNCH_NO_DELETION_OUTCOME",
        "FILE_CREATION_NO_ENCRYPTION_OUTCOME",
    })
    unresolved = [{
        "scenario": s["scenario"], "proposal": "PENDING",
        "source_keys": [a["source_key"] for a in s["source_artifacts"]],
        "unverified": s["unresolved_limitations"],
        "boundary": s["boundary_review"],
        "owner_accepted": False,
    } for s in sources]
    counts = {
        "sources": len(sources), "source_records": sum(s["source_record_count"] for s in sources),
        "events": sum(s["included_evidence_count"] for s in sources),
        "pairs": len(pairs), "facts": len(facts),
        "pair_labels": dict(Counter(p["reviewed_label"] for p in pairs)),
        "fact_decisions": dict(Counter(f["decision"] for f in facts)),
        "machine_disagreements": len(disagreement),
        "procedural_flags": len(checks),
        "owner_source_decisions": 0, "owner_pair_labels": 0,
        "owner_fact_reviews": 0, "gold_facts": 0,
        "accepted_development_pilots": 0, "original_m1_incidents": 0,
    }
    if counts["events"] != 162320 or counts["pairs"] != 50 or counts["facts"] != 20:
        raise ValueError("desk_denominator_changed")
    table = [
        "| Scenario | Source keys | Events | Boundary | Proposal | Readiness |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for s in sources:
        keys = ", ".join(a["source_key"] for a in s["source_artifacts"])
        table.append(f"| {s['scenario']} | {keys} | {s['included_evidence_count']:,} "
                     "| technically consistent; owner review open | PENDING "
                     "| train-designated provisional only |")
    report = "\n".join([
        "# PDS-01 acceptance desk — machine review v1", "",
        "Private development snapshot. Source rights, tenant, boundaries and original runs remain unresolved. "
        "The automated labels are `AI_REVIEWED_DEV`, never human-reviewed gold.", "",
        "## Verified counts", "",
        f"10 scenario windows; {counts['source_records']:,} source records; {counts['events']:,} included events; "
        f"50 pairs ({counts['pair_labels'].get('supported', 0)} supported, "
        f"{counts['pair_labels'].get('contradicted', 0)} contradicted, "
        f"{counts['pair_labels'].get('insufficient', 0)} insufficient); "
        "20 direct-field fact candidates. Owner decisions 0/10; human labels 0/50; "
        "reviewed facts 0/20; gold facts 0; accepted development pilots 0/10; original M1 0/10.", "",
        "## Scenario proposals", "", *table, "",
        "All ten proposals are PENDING. The repository Apache-2.0 license is verified metadata, "
        "but contributed-payload rights and per-file notices are not resolved. "
        "S01/S02 may share origin; S06 duplicate side-file rows are excluded; S07 sensitive fields are redacted. "
        "All ten remain one conservative train-designated lineage component.", "",
        "## Procedural cross-check", "",
        f"Deterministic replay agreed on all 10/50/20 records; prior and replayed pair-label disagreements: {len(disagreement)}. "
        f"Procedural flags: {len(checks)} ({len(duplicates)} repeated fact statements, "
        f"{sum(f['criticality'] == 'low' for f in facts)} low-criticality fact, "
        "3 outcome claims correctly kept insufficient). These are review priorities, not adjudicated errors. "
        "The single contradicted pair is a direct nonpublic-IP refutation, not missing evidence.", "",
        "All 20 candidate facts have direct cited-field support for development. "
        "None is eligible for gold without independent source-first human annotation and incident acceptance; "
        "the current two candidates per scenario do not satisfy the W2 aim of 5–10 justified facts per incident. "
        "A full source-first omission scan has not been completed; no additional fact is claimed here.", "",
        "## Decision path", "",
        "For each source, inspect contributed-payload rights/notices, privacy, tenant or defensible source scope, "
        "triage, complete membership, UTC boundary and lineage. Record PENDING where mandatory evidence is unavailable. "
        "Then personally review cited pair evidence and source-first fact candidates. Only a completed, hash-pinned "
        "owner response may trigger the guarded real replay and acceptance runner. W3 private train-only development "
        "can continue under D-031; accepted pilot metrics and original M1 remain unavailable.", "",
        "## Artifact index", "",
        "The full 50-pair and 20-fact tables with claim, evidence ID, rationale, confidence and uncertainty are "
        "the pinned `../automated-dev-v1/pairs.jsonl` and `../automated-dev-v1/facts.jsonl`. "
        "This packet adds `cross_checks.jsonl`, `disagreements.jsonl`, `unresolved.jsonl`, `validation.json` "
        "and a SHA-256 manifest. No source payload or owner audit entry was changed.", "",
    ]).encode("utf-8")
    validation = {
        "version": VERSION, "result": "PASS_DEV_ONLY",
        "checks": ["fixed_automated_manifest_hash", "automated_output_hashes_and_scope",
                   "deterministic_10_50_20_replay", "source_and_evidence_isolation",
                   "owner_state_empty", "gold_separation", "lineage_group_preserved"],
        "limits": ["not_an_independent_human_review", "source_rights_unknown",
                   "original_run_unknown", "source_first_omission_scan_not_run"],
        "counts": counts,
    }
    files = {
        "report.md": report,
        "cross_checks.jsonl": _jsonl(checks),
        "disagreements.jsonl": _jsonl(disagreement),
        "unresolved.jsonl": _jsonl(unresolved),
        "validation.json": canonical_bytes(validation),
    }
    packet_manifest = {
        "version": VERSION, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "input_automated_manifest_sha256": AUTOMATED_MANIFEST_SHA256,
        "input_provisional_manifest_sha256": manifest["input_sha256"]["provisional_dataset_manifest"],
        "source_audit_sequence": manifest["source_audit_sequence"],
        "source_audit_head_sha256": manifest["source_audit_head_sha256"],
        "owner_audit_sequence": state["audit_sequence"],
        "counts": counts,
        "output_sha256": {name: _sha(raw) for name, raw in files.items()},
        "linked_automated_sha256": manifest["output_sha256"],
    }
    return files, packet_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    _assert_no_links(OUTPUT)
    if args.check:
        input_manifest, rows = _inputs()
        manifest_raw = _checked(OUTPUT / "manifest.json", PACKET_MANIFEST_SHA256)
        actual = json.loads(manifest_raw)
        if (canonical_bytes(actual) != manifest_raw
                or actual.get("version") != VERSION
                or actual.get("input_automated_manifest_sha256") != AUTOMATED_MANIFEST_SHA256
                or actual.get("input_provisional_manifest_sha256")
                != input_manifest["input_sha256"]["provisional_dataset_manifest"]
                or actual.get("source_audit_sequence") != input_manifest["source_audit_sequence"]
                or actual.get("source_audit_head_sha256") != input_manifest["source_audit_head_sha256"]
                or set(actual.get("output_sha256", {})) != {
                    "report.md", "cross_checks.jsonl", "disagreements.jsonl",
                    "unresolved.jsonl", "validation.json",
                }):
            raise ValueError("desk_manifest_invalid")
        counts = actual["counts"]
        if (counts["sources"] != len(rows["sources"])
                or counts["events"] != sum(s["included_evidence_count"] for s in rows["sources"])
                or counts["pairs"] != len(rows["pairs"])
                or counts["facts"] != len(rows["facts"])
                or counts["pair_labels"] != dict(Counter(p["reviewed_label"] for p in rows["pairs"]))):
            raise ValueError("desk_counts_invalid")
        for name, digest in actual["output_sha256"].items():
            _checked(OUTPUT / name, digest)
        validation = json.loads((OUTPUT / "validation.json").read_bytes())
        if validation.get("counts") != counts or validation.get("result") != "PASS_DEV_ONLY":
            raise ValueError("desk_validation_invalid")
        expected = actual
    else:
        files, expected = _packet()
        if OUTPUT.exists() and any(OUTPUT.iterdir()):
            raise FileExistsError("desk_packet_exists; use --check")
        OUTPUT.mkdir(exist_ok=True)
        for name, raw in files.items():
            _write_new(OUTPUT / name, raw)
        _write_new(OUTPUT / "manifest.json", canonical_bytes(expected))
    print(json.dumps({"result": "PASS_DEV_ONLY", "output": str(OUTPUT),
                      "manifest_sha256": _sha((OUTPUT / "manifest.json").read_bytes()),
                      "counts": expected["counts"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
