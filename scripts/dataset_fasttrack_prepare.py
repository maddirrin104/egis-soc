"""Create metadata-only W2/W6 preparation packets; never admit or freeze data.

The accepted development adapter validates existing bundles and judgments.
Only aggregate counts and development scenario names leave that adapter.
Empty annotation forms are templates, not annotations or independent gold.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from pds01_accepted_inventory import inventory
from egis_soc.w6_environment_b import VERSION, REQUIRED, FINDINGS, audit_environment_b


def encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def preparation(counts: dict) -> dict[str, object]:
    if (counts.get("scope") != "AI_ASSISTED_SOLO_DEVELOPMENT_NOT_GOLD"
            or counts.get("lineage_group") != "PDS01_ALL"
            or counts.get("original_m1_accepted") != 0):
        raise ValueError("unexpected_development_authority")
    groups = sorted(counts["incident_counts"])
    # Deliberately retain one unresolved component; no random claim-level split.
    graph = {
        "status": "CONSERVATIVE_DEVELOPMENT_GROUPING_NOT_INDEPENDENCE_PROOF",
        "nodes": groups + ["PDS01_ALL"],
        "edges": [{"from": group, "to": "PDS01_ALL",
                   "relation": "unresolved_collection_lineage",
                   "evidence_ref": "docs/datasets/w2-final-acceptance-2026-10-28.md"}
                  for group in groups],
        "components": [{"id": "PDS01_ALL", "members": groups,
                        "original_runs": None, "partition": "development_only"}],
        "cross_incident_evidence_id_overlap": "PASS_FROM_ACCEPTED_INVENTORY",
        "raw_hash_overlap": "NOT_RECOMPUTED",
        "near_duplicate_overlap": "UNKNOWN",
        "cross_source_A_B_overlap": "UNKNOWN_NO_CUSTODIAN_DISPOSITION",
        "held_out_eligible": False,
    }
    blank_fact = {key: None for key in (
        "fact_id", "incident_id", "atomic_statement", "supporting_evidence_ids",
        "criticality", "observability", "evidence_availability", "annotator_id",
        "reviewer_id", "annotation_utc", "source_snapshot_sha256",
        "provenance", "independent_initial_judgment", "adjudication_ref")}
    blank_fact.update(status="EMPTY_TEMPLATE_NOT_GOLD", evaluation_gold=False)
    blank_pair = {key: None for key in (
        "pair_id", "incident_id", "draft_sha256", "original_text_span",
        "atomic_claim", "ordered_evidence_ids", "serialized_evidence_sha256",
        "inclusion_probability", "exclusion_reason", "annotator_id",
        "reviewer_id", "label", "rationale", "annotation_utc",
        "independent_initial_judgment", "adjudication_ref")}
    blank_pair.update(status="EMPTY_TEMPLATE_NOT_GOLD", population="frozen_arm_independent_draft",
                      evaluation_gold=False)
    b = {"version": VERSION, **{key: None for key in REQUIRED},
         **{key: {"status": "UNKNOWN", "reason": "custodian_evidence_required",
                   "evidence_ref": None} for key in FINDINGS},
         "reviewer_decision": {"status": "PENDING", "evidence_ref": None,
                               "reason": "independent_review_required"}}
    return {
        "inventory.json": counts,
        "lineage-proposal.json": graph,
        "split-proposal.json": {
            "status": "PROPOSED_NOT_ASSIGNED_NOT_FROZEN",
            "original_target": {"train": 40, "validation": 10, "test_A": 15, "test_B": 15},
            "feasibility_target_total": [50, 60],
            "current": {"development_scenarios": len(groups), "development_components": 1,
                        "eligible_validation": 0, "eligible_test_A": 0, "eligible_test_B": 0},
            "verified_new_independent_run_yield": 0,
            "prospective_yield": None,
            "minimum_scope": "existing_development_feasibility_only",
            "confirmatory_RQs_ready": [],
            "approval_required": "new_allocation_and_method_before_real_assignment",
        },
        "annotation/fact-template.json": blank_fact,
        "annotation/pair-template.json": blank_pair,
        "annotation/development-review-index.json": {
            "status": "EXISTING_REVIEW_REUSE_NOT_NEW_GOLD",
            "source": "docs/datasets/w2-pds01-development-acceptance-2026-11-21.md",
            "accepted_snapshot": "D:/ml-for-cs/egis-w2-backup/pds01/reviewed-development-v1",
            "scenarios": groups, "reviewed_facts": counts["reviewed_development_facts"],
            "reviewed_pairs": counts["reviewed_development_pairs"],
            "new_human_judgments": 0, "independent_gold": 0,
            "warning": "Do not import development labels/facts into blinded gold packets.",
        },
        "environment-b-custodian-template.json": b,
        "environment-b-screen.json": audit_environment_b(b),
        "readiness.json": {
            "original_m1_accepted": 0, "original_m1_shortfall": 10,
            "original_m1_ready_for_human_acceptance": 0,
            "development_accepted": len(groups), "independent_gold": 0,
            "environment_b": "UNKNOWN_NOT_APPROVED_FOR_EVALUATION",
            "W7_preparation": "PERMITTED_METADATA_AND_SYNTHETIC_ONLY",
            "W7_evaluation": "BLOCKED",
            "blockers": ["original_run_provenance", "independent_lineage_review",
                         "rights_and_custody", "unused_A_and_independent_B",
                         "independent_blinded_annotation", "approved_method_lock",
                         "approved_calibration", "seal_and_unseal_authority"],
        },
    }


def write_packet(output: Path, artifacts: dict[str, object]) -> None:
    output.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, value in artifacts.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        content = encode(value)
        with path.open("xb") as stream:
            stream.write(content)
        hashes[name] = hashlib.sha256(content).hexdigest()
    with (output / "manifest.json").open("xb") as stream:
        stream.write(encode({"version": "dataset-preparation-1",
                             "created_utc": datetime.now(timezone.utc).isoformat(),
                             "scope": "METADATA_PREPARATION_NOT_ADMISSION",
                             "files_sha256": hashes}))


def check_packet(output: Path) -> int:
    if output.is_symlink():
        raise ValueError("linked_packet")
    manifest = json.loads((output / "manifest.json").read_bytes())
    if manifest.get("scope") != "METADATA_PREPARATION_NOT_ADMISSION":
        raise ValueError("wrong_packet_scope")
    actual = {path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file()}
    if actual != set(manifest["files_sha256"]) | {"manifest.json"}:
        raise ValueError("unexpected_packet_file_set")
    for name, digest in manifest["files_sha256"].items():
        path = output / name
        if not path.resolve().is_relative_to(output.resolve()) or any(
                parent.is_symlink() for parent in (path, *path.parents)):
            raise ValueError("unsafe_packet_path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("packet_hash_mismatch")
    expected = preparation(json.loads((output / "inventory.json").read_bytes()))
    if set(expected) != set(manifest["files_sha256"]):
        raise ValueError("unexpected_packet_artifacts")
    for name, value in expected.items():
        if json.loads((output / name).read_bytes()) != value:
            raise ValueError("packet_semantic_mismatch")
    return len(expected)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accepted-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        if args.accepted_root is None:
            parser.error("--accepted-root required when creating")
        write_packet(args.output, preparation(inventory(args.accepted_root)))
    print(f"PASS metadata preparation: {check_packet(args.output)} artifacts; NOT_GOLD; no admission")


if __name__ == "__main__":
    main()
