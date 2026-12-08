"""Create/check a content-addressed W2 development-only PDS-01 checkpoint."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_automated_review import _verify_existing_audit
from egis_soc.pds01_review_workflow import (
    BOUNDARY_PACKAGE_SHA256, PAIR_PACKAGE_SHA256, PROVISIONAL_MANIFEST_SHA256,
    PROVISIONAL_ROOT, SOURCE_PACKAGE_SHA256, _checked, _write_new,
)
from egis_soc.public_dev_intake import PublicDevIntake
from egis_soc.public_pilot_intake import _assert_no_links, _canonical
from w2_pds01_automated_review import OUTPUT as AUTOMATED_ROOT, validate_output


WORKSPACE = Path(__file__).resolve().parents[1]
OUTPUT = Path("D:/ml-for-cs/egis-w2-backup/pds01/development-checkpoint-v1")
AUTOMATED_MANIFEST_SHA256 = "e2cc4dff8e6c77ef8f69b408630da33ce781c324fd81e64fd89f0e7f093d0f23"
VERSION = "w2-pds01-development-checkpoint-1"
CHECKPOINT_MANIFEST_SHA256 = "0bb8d141d899a1f7618eebb6c9942838c321dcb511962e4f436c4fc8ee30f2e5"
GROUPS = ("S01", "S02", "S03", "S05", "S06", "S07", "S08", "S10", "S11", "S12")
FILES = ("bundle.json", "events.jsonl", "pairs.jsonl", "facts.jsonl")
CODE_PATHS = (
    "src/egis_soc/pds01_provisional.py",
    "src/egis_soc/pds01_automated_review.py",
    "src/egis_soc/development_data.py",
    "src/egis_soc/development_retrieval.py",
)


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _collect() -> dict:
    source_audit_sequence, source_audit_head = _verify_existing_audit(PublicDevIntake(WORKSPACE))
    provisional = json.loads(_checked(PROVISIONAL_ROOT / "manifest.json",
                                      PROVISIONAL_MANIFEST_SHA256))
    automated = validate_output(AUTOMATED_ROOT)
    _checked(AUTOMATED_ROOT / "manifest.json", AUTOMATED_MANIFEST_SHA256)
    if (provisional.get("status") != "UNREVIEWED_DEVELOPMENT"
            or provisional.get("accepted_pilot_count") != 0
            or provisional.get("human_reviewed_label_count") != 0
            or provisional.get("production_real_id_count") != 0
            or set(provisional.get("output_hashes", {})) != set(GROUPS)
            or automated["counts"]["ai_reviewed_development_pilots_accepted"] != 0
            or automated["counts"]["formal_research_incidents_accepted"] != 0
            or automated["pair_label_counts"] != {
                "supported": 46, "contradicted": 1, "insufficient": 3}
            or automated["fact_decision_counts"] != {"ACCEPTED_DEV_ONLY": 20}
            or automated["source_audit_sequence"] != source_audit_sequence
            or automated["source_audit_head_sha256"] != source_audit_head):
        raise ValueError("development_checkpoint_input_state_changed")
    groups = []
    for group in GROUPS:
        folder = PROVISIONAL_ROOT / group
        _assert_no_links(folder)
        hashes = {}
        for name in FILES:
            path = folder / name
            _assert_no_links(path)
            hashes[name] = _sha(path)
        if hashlib.sha256(_canonical(hashes)).hexdigest() != provisional["output_hashes"][group]:
            raise ValueError(f"provisional_group_hash_changed:{group}")
        bundle = json.loads((folder / "bundle.json").read_bytes())
        if (bundle.get("scenario") != group
                or bundle.get("partition") != "train_designated_grouped"
                or bundle.get("lineage_group") != "PDS01_ALL"
                or bundle.get("tenant_id") != "UNKNOWN"
                or bundle.get("upstream_original_run_id") != "UNKNOWN"
                or bundle.get("annotation_status") != "AI_PROPOSED_UNREVIEWED_NOT_GOLD"
                or bundle.get("boundary_status") != "AI_PROPOSED_NOT_OWNER_REVIEWED"):
            raise ValueError(f"development_checkpoint_group_scope_changed:{group}")
        groups.append({
            "scenario": group, "path": str(folder), "incident_id": bundle["incident_id"],
            "tenant_id": "UNKNOWN", "lineage_group": "PDS01_ALL",
            "partition": "train_designated_grouped",
            "upstream_original_run_id": "UNKNOWN",
            "event_count": len(bundle["evidence_ids"]),
            "source_artifact_sha256": {a["source_key"]: a["artifact_sha256"]
                                       for a in bundle["source_artifacts"]},
            "file_sha256": hashes,
            "output_group_sha256": provisional["output_hashes"][group],
        })
    if sum(group["event_count"] for group in groups) != 162320:
        raise ValueError("development_checkpoint_event_count_changed")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=WORKSPACE,
                          capture_output=True, text=True, check=True).stdout.strip()
    return {
        "version": VERSION, "classification": "PRIVATE_TRAIN_DESIGNATED_PROVISIONAL_NOT_GOLD",
        "authority": ["D-030", "D-031"], "git_head_at_checkpoint": head,
        "source_audit_sequence": source_audit_sequence,
        "source_audit_head_sha256": source_audit_head,
        "source_review_manifest_sha256": SOURCE_PACKAGE_SHA256,
        "candidate_boundary_manifest_sha256": BOUNDARY_PACKAGE_SHA256,
        "selected_pair_fact_manifest_sha256": PAIR_PACKAGE_SHA256,
        "provisional_root": str(PROVISIONAL_ROOT),
        "provisional_manifest_sha256": PROVISIONAL_MANIFEST_SHA256,
        "automated_review_root": str(AUTOMATED_ROOT),
        "automated_review_manifest_sha256": AUTOMATED_MANIFEST_SHA256,
        "counts": {"scenario_bundles": 10, "evidence_events": 162320,
                   "machine_reviewed_pairs": 50, "candidate_facts": 20,
                   "human_reviewed_labels": 0, "gold_facts": 0,
                   "accepted_development_pilots": 0, "accepted_original_m1_incidents": 0},
        "machine_pair_label_counts": automated["pair_label_counts"],
        "groups": groups,
        "code_sha256": {name: _sha(WORKSPACE / name) for name in CODE_PATHS},
        "allowed_use": ["W3 local engineering", "synthetic known-answer tests",
                        "private train-designated weak-label diagnostics"],
        "forbidden_use": ["human-reviewed gold", "validation/test/OOD labels",
                          "confirmatory RQ1/RQ2/RQ3 metrics", "production REAL IDs",
                          "source-specific acceptance", "original M1 completion"],
        "limitations": ["contributed-payload rights/notices/privacy unverified",
                        "tenant and original run unknown", "boundary owner-unreviewed",
                        "S01/S02 possible shared ancestry", "all groups one train lineage"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = _collect()
    raw = canonical_bytes(expected)
    _assert_no_links(OUTPUT)
    path = OUTPUT / "manifest.json"
    if args.check:
        if _checked(path, CHECKPOINT_MANIFEST_SHA256) != raw:
            raise ValueError("development_checkpoint_drift")
    else:
        if OUTPUT.exists() and any(OUTPUT.iterdir()):
            raise FileExistsError("development_checkpoint_exists; use --check")
        OUTPUT.mkdir(exist_ok=True)
        _write_new(path, raw)
    print(json.dumps({"result": "PASS_DEV_ONLY", "manifest_path": str(path),
                      "manifest_sha256": hashlib.sha256(raw).hexdigest(),
                      "counts": expected["counts"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
