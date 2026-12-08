"""Create/check one private AI_REVIEWED_DEV record from fixed PDS-01 data."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_automated_review import (
    METHOD, VERSION, review_all, PROVISIONAL_ROOT,
)
from egis_soc.public_pilot_intake import _assert_no_links


OUTPUT = Path("D:/ml-for-cs/egis-w2-backup/pds01/review/automated-dev-v1")
FILENAMES = ("sources.jsonl", "pairs.jsonl", "facts.jsonl")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _jsonl(rows: list[dict[str, object]]) -> bytes:
    return b"".join(canonical_bytes(row) + b"\n" for row in rows)


def _write_new(path: Path, raw: bytes) -> None:
    _assert_no_links(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def validate_output(root: Path) -> dict[str, object]:
    _assert_no_links(root)
    manifest_raw = (root / "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    if (canonical_bytes(manifest) != manifest_raw
            or manifest.get("version") != VERSION
            or manifest.get("method") != METHOD
            or manifest.get("annotation_source") != "AI_REVIEWED_DEV"
            or manifest.get("gold_status") != "NOT_GOLD"
            or set(manifest.get("output_sha256", {})) != set(FILENAMES)):
        raise ValueError("automated_review_manifest_invalid")
    rows: dict[str, list[dict[str, object]]] = {}
    for name in FILENAMES:
        raw = (root / name).read_bytes()
        if _sha(raw) != manifest["output_sha256"][name]:
            raise ValueError("automated_review_output_hash_mismatch")
        items = [json.loads(line) for line in raw.splitlines()]
        if _jsonl(items) != raw:
            raise ValueError("automated_review_jsonl_noncanonical")
        rows[name] = items
    sources, pairs, facts = (rows[name] for name in FILENAMES)
    if (len(sources) != 10 or len(pairs) != 50 or len(facts) != 20
            or len({row["scenario"] for row in sources}) != 10
            or len({row["pair_id"] for row in pairs}) != 50
            or len({row["fact_id"] for row in facts}) != 20):
        raise ValueError("automated_review_item_count_or_identity_changed")
    by_group = {row["scenario"]: row for row in sources}
    scopes = {group: json.loads((PROVISIONAL_ROOT / group / "bundle.json").read_bytes())
              for group in by_group}
    permitted = {group: set(bundle["evidence_ids"])
                 for group, bundle in scopes.items()}
    for source in sources:
        if (source["lineage_component"] != "PDS01_ALL_TRAIN_DESIGNATED"
                or source["upstream_original_run_id"] != "UNKNOWN"
                or source["status"] != "AI_REVIEWED_DEV"
                or source["formal_research_incident_accepted"] is not False
                or source["decision"] not in {
                    "NEEDS_REVIEW", "INSUFFICIENT_EVIDENCE", "REJECTED",
                    "ACCEPTED_AI_REVIEWED_DEV"}):
            raise ValueError("automated_source_research_boundary_changed")
        if source["ai_reviewed_development_pilot_accepted"] and (
                source["contributed_payload_rights"] == "UNKNOWN"
                or source["tenant_identity"] == "UNKNOWN"
                or source["decision"] != "ACCEPTED_AI_REVIEWED_DEV"):
            raise ValueError("automated_development_acceptance_gate_bypassed")
    for kind, items in (("pair", pairs), ("fact", facts)):
        for item in items:
            source = by_group.get(item["scenario"])
            if (source is None or item["status"] != "AI_REVIEWED_DEV"
                    or item["gold_status"] != "NOT_GOLD"
                    or len(item["evidence_ids"]) != 1
                    or not item["evidence_ids"][0].startswith("PDS01-DEV-EV1-")
                    or item["evidence_ids"][0] not in permitted[item["scenario"]]
                    or item["incident_id"] != scopes[item["scenario"]]["incident_id"]
                    or item["tenant_id"] != scopes[item["scenario"]]["tenant_id"]):
                raise ValueError("automated_annotation_scope_or_gold_violation")
            if kind == "pair" and item["reviewed_label"] not in {
                    "supported", "contradicted", "insufficient"}:
                raise ValueError("invalid_automated_sci_label")
            if kind == "fact" and item["decision"] not in {
                    "ACCEPTED_DEV_ONLY", "REJECTED_UNSUPPORTED"}:
                raise ValueError("invalid_automated_fact_decision")
            if not 0 <= float(item["confidence"]) <= 1:
                raise ValueError("invalid_automated_review_confidence")
    counts = manifest["counts"]
    if (counts["development_bundles"] != len(sources)
            or counts["pairs_ai_reviewed"] != len(pairs)
            or counts["facts_ai_reviewed"] != len(facts)
            or counts["ai_reviewed_development_pilots_accepted"] != sum(
                item["ai_reviewed_development_pilot_accepted"] for item in sources)
            or counts["formal_research_incidents_accepted"] != 0
            or manifest["pair_label_counts"] != dict(Counter(
                item["reviewed_label"] for item in pairs))):
        raise ValueError("automated_review_totals_changed")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        manifest = validate_output(OUTPUT)
    else:
        if OUTPUT.exists():
            if any(OUTPUT.iterdir()):
                raise FileExistsError("automated_review_output_already_exists; use --check")
        report = review_all(Path(__file__).resolve().parents[1])
        OUTPUT.mkdir(exist_ok=True)
        hashes = {}
        for name, key in (("sources.jsonl", "sources"),
                          ("pairs.jsonl", "pairs"), ("facts.jsonl", "facts")):
            raw = _jsonl(report.pop(key))
            _write_new(OUTPUT / name, raw)
            hashes[name] = _sha(raw)
        report["review_executed_at_utc"] = datetime.now(timezone.utc).isoformat()
        report["output_sha256"] = hashes
        report["automated_review_status"] = (
            "DONE_DEV_ONLY" if report["counts"]["ai_reviewed_development_pilots_accepted"]
            else "REVIEW_COMPLETE_ACCEPTANCE_NEEDS_REVIEW")
        _write_new(OUTPUT / "manifest.json", canonical_bytes(report))
        manifest = validate_output(OUTPUT)
    print(json.dumps({"result": "PASS", "status": manifest["automated_review_status"],
                      "output": str(OUTPUT), "counts": manifest["counts"],
                      "pair_label_counts": manifest["pair_label_counts"],
                      "source_decision_counts": manifest["source_decision_counts"],
                      "fact_decision_counts": manifest["fact_decision_counts"]},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
