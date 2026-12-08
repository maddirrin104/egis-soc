"""Assemble one create-only protected owner response package for PDS-01 W2.

References the existing source sheets, memberships, byte-manifest candidates,
and selected annotations. It creates no human decision or REAL identity.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from egis_soc.public_dev_intake import PublicDevIntake
from egis_soc.public_pilot_intake import _assert_no_links, _canonical


SOURCE_SHA = "51aeb24b560367cda8ac768e94fa543a686ece717d4b774e663c793604e5c367"
BOUNDARY_SHA = "7e01da6c4eb4db420f285625edd1d0ee462d0e9c737f191e68855c2eeb0f6aa9"
PAIR_SHA = "4abf3aa1a40950eea1f3a73d596e9f4fe3522763b9a4067c275d1f1edcb9d2c9"
ORDER = ("S05", "S08", "S01", "S11", "S12", "S03", "S02", "S07", "S10", "S06")


def _sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _new(path: Path, content: bytes) -> str:
    _assert_no_links(path)
    with path.open("xb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    return _sha(content)


def main() -> int:
    workspace = Path(__file__).resolve().parents[1]
    store = PublicDevIntake(workspace)
    status = store.metadata_status()
    pins = sorted(store.local_backup_root.glob("pds01-local-seq*.json"))
    if not pins or status["sequence"] != 75:
        raise ValueError("current_pds01_head_is_not_reviewed_checkpoint")
    store.verify_external_pin(pins[-1])
    root = store.local_backup_root / "review/source-grounded-v1"
    source_root = root / "owner-batch-seq000075-v1"
    boundary_root = root / "technical-preflight-seq000075-v1"
    pair_root = root / "final-review-seq000075-v1"
    inputs = ((source_root, SOURCE_SHA), (boundary_root, BOUNDARY_SHA),
              (pair_root, PAIR_SHA))
    for folder, expected in inputs:
        if _sha((folder / "manifest.json").read_bytes()) != expected:
            raise ValueError("prior_review_package_changed")
    source_manifest = json.loads((source_root / "manifest.json").read_bytes())
    boundary_manifest = json.loads((boundary_root / "manifest.json").read_bytes())
    pair_manifest = json.loads((pair_root / "manifest.json").read_bytes())
    if any(value["source_audit_head_sha256" if "source_audit_head_sha256" in value
                 else "audit_head_sha256"] != status["head_sha256"]
           for value in (source_manifest, boundary_manifest, pair_manifest)):
        raise ValueError("prior_review_audit_head_changed")
    source_template = json.loads((source_root / "owner-decision-template.json").read_bytes())
    source_by_group = {item["scenario"]: item for item in source_template["sources"]}
    if set(source_by_group) != set(ORDER):
        raise ValueError("source_review_template_incomplete")
    pair_decisions = []
    with (pair_root / "selected-50.tsv").open("r", encoding="utf-8-sig",
                                               newline="") as stream:
        pairs = list(csv.DictReader(stream, delimiter="\t"))
    if len(pairs) != 50 or Counter(item["scenario"] for item in pairs) != Counter({
            key: 5 for key in ORDER}):
        raise ValueError("selected_pair_manifest_changed")
    for pair in pairs:
        pair_decisions.append({
            "pair_id": pair["pair_id"], "scenario": pair["scenario"],
            "fixed_source_ref": pair["source_ref"],
            "ai_proposed_label": pair["ai_proposed_label"],
            "decision": None, "human_label": None,
            "criticality": None, "observability": None,
            "rationale": None, "reviewed_at_utc": None,
        })
    with (pair_root / "critical-facts-20.tsv").open(
            "r", encoding="utf-8-sig", newline="") as stream:
        facts = list(csv.DictReader(stream, delimiter="\t"))
    if len(facts) != 20:
        raise ValueError("critical_fact_candidates_changed")
    fact_decisions = [
        {"fact_id": item["fact_id"], "scenario": item["scenario"],
         "fixed_source_ref": item["fixed_source_ref"],
         "decision": None, "criticality": None,
         "observability": None, "rationale": None,
         "reviewed_at_utc": None}
        for item in facts]
    source_decisions = []
    rights_sections = ["# PDS-01 rights/privacy owner evidence — BLANK TEMPLATE", "",
                       "Complete one protected source-specific review in this file's",
                       "create-only successor. Do not paste raw events or credentials here.", ""]
    for group in ORDER:
        prior = source_by_group[group]
        membership_path = source_root / f"{group}-membership.tsv"
        membership_sha = source_manifest["files_sha256"][membership_path.name]
        counts: Counter[str] = Counter()
        with membership_path.open("r", encoding="utf-8-sig", newline="") as stream:
            for item in csv.DictReader(stream, delimiter="\t"):
                if item["proposed_membership"] == "PROPOSED_INCLUDE":
                    counts[item["source_key"]] += 1
        artifacts = []
        for key in store.manifest:
            if store.groups[key] != group:
                continue
            spec = store.manifest[key]
            artifacts.append({
                "artifact_key": key,
                "artifact_path": spec.path,
                "artifact_sha256": spec.sha256,
                "artifact_size": spec.size,
                "candidate_boundary_manifest_sha256":
                    boundary_manifest["candidate_manifest_sha256"][key],
                "proposed_included_record_count": counts[key],
            })
        source_decisions.append({
            "scenario": group, "decision": None,
            "reviewer_id": None, "reviewed_at_utc": None,
            "rights_evidence_ref": None, "rights_evidence_sha256": None,
            "rights_status": None, "privacy_status": None,
            "notices_status": None, "tenant_id": None,
            "incident_id": None, "triage_anchor_source_ref": None,
            "proposed_start_utc": prior["boundary_start_utc"],
            "proposed_end_utc": prior["boundary_end_utc"],
            "reviewed_start_utc": None, "reviewed_end_utc": None,
            "boundary_action": None, "membership_action": None,
            "membership_manifest_sha256": membership_sha,
            "missing_telemetry_disposition": None,
            "lineage_overlap_disposition": None,
            "original_run_id": "UNKNOWN",
            "lineage_component": "PDS01-ATTACK_RANGE-UNRESOLVED",
            "partition": "train", "rationale": None,
            "artifacts": artifacts,
        })
        rights_sections.extend([
            f"## {group}", "",
            "- Exact contributed payload rights evidence: PENDING / UNKNOWN.",
            "- Applicable per-file/directory NOTICE and attribution: PENDING / UNKNOWN.",
            "- Privacy/PII and local-only retention/redaction: PENDING / UNKNOWN.",
            "- Evidence reference, reviewer Minh An, actual UTC, rationale: PENDING.",
            "- Final rights disposition: PENDING; no A development use yet.", "",
        ])
    response = {
        "version": "pds01-combined-owner-response-1",
        "review_mode": "solo_owner",
        "owner_id": None,
        "completed_at_utc": None,
        "source_audit_sequence": 75,
        "source_audit_head_sha256": status["head_sha256"],
        "source_review_package_sha256": SOURCE_SHA,
        "candidate_boundary_set_sha256": BOUNDARY_SHA,
        "selected_pair_package_sha256": PAIR_SHA,
        "source_decisions": source_decisions,
        "pair_decisions": pair_decisions,
        "critical_fact_decisions": fact_decisions,
        "production_real_ids_allocated": False,
        "accepted_pilots": 0,
    }
    output = root / "completion-review-seq000075-v1"
    _assert_no_links(output)
    output.mkdir()
    hashes = {}
    hashes["owner-response-template.json"] = _new(
        output / "owner-response-template.json", _canonical(response))
    hashes["rights-evidence-template.md"] = _new(
        output / "rights-evidence-template.md",
        "\n".join(rights_sections).encode("utf-8"))
    overview = "\n".join([
        "# PDS-01 W2 — ONE CONSOLIDATED OWNER REVIEW", "",
        f"Source audit sequence 75; head {status['head_sha256']}.",
        "All files remain protected on the owner-approved same-host backup.",
        "Nothing here is D-020 approved, gold or an accepted pilot.", "",
        "1. Review ten source sheets and exhaustive membership TSVs:",
        str(source_root),
        "2. Review the 50 selected atomic pairs and 20 candidate critical facts:",
        str(pair_root),
        "3. Review all twelve exact-byte boundary manifest candidates:",
        str(boundary_root),
        "4. Complete one rights/notice/privacy evidence record and the combined",
        "owner response; use actual reviewer identity, UTC and source rationale.",
        "The response template deliberately leaves human decisions blank.", "",
        "Source-specific D-020 approval, boundary/membership acceptance, pair",
        "labels and fact judgments are separate fields in the same owner session.",
        "A source with UNKNOWN mandatory evidence remains PENDING or REJECTED.",
        "After a valid response, the guarded v3 ledger may replay audited raw",
        "bytes, allocate REAL identities, complete W1 bundles and run acceptance.",
        "No original M1 or confirmatory evaluation requirement changes.", "",
    ]).encode("utf-8")
    hashes["overview.md"] = _new(output / "overview.md", overview)
    manifest = {
        "version": "pds01-w2-completion-review-package-1",
        "status": "PENDING_ACTUAL_OWNER_REVIEW",
        "source_audit_sequence": 75,
        "source_audit_head_sha256": status["head_sha256"],
        "source_review_package_sha256": SOURCE_SHA,
        "candidate_boundary_set_sha256": BOUNDARY_SHA,
        "selected_pair_package_sha256": PAIR_SHA,
        "output_sha256": hashes,
        "d020_approved_sources": 0,
        "owner_approved_pairs": 0,
        "accepted_development_pilots": 0,
    }
    digest = _new(output / "manifest.json", _canonical(manifest))
    store.custody_check(workspace)
    print(json.dumps({"output": str(output), "manifest_sha256": digest,
                      "sources": len(source_decisions),
                      "pairs": len(pair_decisions),
                      "critical_facts": len(fact_decisions),
                      "owner_reviewed": 0}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
