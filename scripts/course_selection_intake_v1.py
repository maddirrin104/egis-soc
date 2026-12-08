"""Preflight Path B from pinned metadata, without opening evidence or references."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import fields
from hashlib import sha256
import json
from pathlib import Path
import re

from egis_soc.governance.lineage import GroupKey, LineageGraph, LineageRecord, ReviewedLink

SCHEMA = "egis-course-selection-metadata-v1"
KEYS = {
    "original_key", "collection_key", "parent_collection_key", "parent_dataset_key",
    "run_key", "concrete_template_key", "source_event_key",
}
EXACT_HASHES = {"canonical_content_sha256", "normalized_text_sha256"}
TEXT_FIELDS = {"evidence_text", "claim_text", "prompt_text"}
RECORD_FIELDS = {field.name for field in fields(LineageRecord)} - TEXT_FIELDS
NEXT_CHECKS = (
    "source_admission_custody_membership_tenant_clock",
    "catalog_coverage_and_reserved_custodian_clearance",
    "lexical_and_semantic_near_duplicate_review",
    "role_lock_reviewed_reference_provenance_and_class_coverage",
    "approved_grouped_protocol_and_prescore_seal",
)


def unique_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate_metadata_key")
    return obj


def read_pinned_metadata(path, expected):
    blob = path.read_bytes()
    if sha256(blob).hexdigest() != expected:
        raise ValueError("metadata_pin_mismatch")
    return json.loads(blob, object_pairs_hook=unique_object)


def parse_manifest(manifest):
    if (set(manifest) != {"schema", "records", "links"} or manifest["schema"] != SCHEMA
            or not isinstance(manifest["records"], list) or not isinstance(manifest["links"], list)):
        raise ValueError("unexpected_metadata_manifest")
    records = {}
    fingerprints = {}
    for item in manifest["records"]:
        if set(item) != {"record", "fingerprints"} or not item["record"].keys() <= RECORD_FIELDS:
            raise ValueError("nonmetadata_field")
        data = dict(item["record"])
        for field in KEYS & data.keys():
            if data[field] is not None:
                data[field] = GroupKey(**data[field])
        record = LineageRecord(**data)
        if record.artifact_id in records:
            raise ValueError("duplicate_artifact_id")
        exact = item["fingerprints"]
        if not exact.keys() <= EXACT_HASHES or not all(
            isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
            for value in exact.values()
        ):
            raise ValueError("invalid_exact_fingerprints")
        records[record.artifact_id] = record
        fingerprints[record.artifact_id] = exact
    return records, fingerprints, tuple(ReviewedLink(**item) for item in manifest["links"])


def exact_signals(record, fingerprints):
    yield from fingerprints.items()
    if record.kind == "incident":
        yield "incident_id", (record.tenant_id, record.incident_id)
    if record.parent_dataset_key:
        yield "parent_dataset", record.parent_dataset_key
    if record.event_hash:
        yield "raw_hash", record.event_hash


def audit(incoming, catalog):
    """Group all ancestors and matches before reporting whether review can start."""
    candidates, new_hashes, new_links = parse_manifest(incoming)
    exposed, old_hashes, old_links = parse_manifest(catalog)
    # Record IDs are globally unique in LineageGraph. A repeated ID across
    # catalogs is itself an exact overlap, not something to silently overwrite.
    repeated_ids = candidates.keys() & exposed.keys()
    if repeated_ids:
        return {"status": "HOLD", "reason": "exact_catalog_id_overlap",
                "overlapping_ids": len(repeated_ids), "components": [],
                "gate_a_credit": False, "pending_checks": NEXT_CHECKS}

    graph = LineageGraph(list((candidates | exposed).values()), new_links + old_links)
    nodes = graph.components()
    base_group = {artifact: i for i, component in enumerate(nodes) for artifact in component.artifact_ids}
    # LineageGraph already links parent/run/collection/source identities. Also
    # propagate exact hash overlaps and shared parent datasets transitively.
    neighbors = defaultdict(set)
    seen = {}
    hashes = new_hashes | old_hashes
    for artifact, record in graph.records.items():
        current = base_group[artifact]
        for signal in exact_signals(record, hashes[artifact]):
            other = seen.setdefault(signal, current)
            if current != other:
                neighbors[current].add(other)
                neighbors[other].add(current)

    results = []
    visited = set()
    for start in sorted({base_group[artifact] for artifact in candidates}):
        if start in visited:
            continue
        pending = [start]
        group = set()
        while pending:
            index = pending.pop()
            if index not in group:
                group.add(index)
                pending.extend(neighbors[index] - group)
        visited.update(group)
        components = [nodes[index] for index in group]
        artifacts = {artifact for component in components for artifact in component.artifact_ids}
        members = artifacts & candidates.keys()
        overlap = artifacts & exposed.keys()
        reasons = []
        if overlap:
            reasons.append("connected_to_exposure_catalog")
        if not exposed:
            reasons.append("missing_exposure_catalog")
        if any(component.missing_metadata for component in components):
            reasons.append("unresolved_lineage_or_rights")
        if any(component.exposed_to_development or component.has_train_only_derivative
               or "B" in component.environments for component in components):
            reasons.append("restricted_or_previously_exposed_ancestry")
        if any(not EXACT_HASHES <= hashes[member].keys() for member in members
               if candidates[member].kind in {"event", "claim", "pair"}):
            reasons.append("incomplete_exact_fingerprints")
        if not any(candidates[member].kind == "event" for member in members):
            reasons.append("no_candidate_event_metadata")
        ordered_ids = sorted(members)
        results.append({
            "component_sha256": sha256(json.dumps(ordered_ids, separators=(",", ":")).encode()).hexdigest(),
            "incoming_artifacts": len(members),
            "matched_catalog_artifacts": len(overlap),
            "status": "HOLD" if reasons else "REVIEW_PENDING",
            "reasons": reasons,
        })
    return {
        "status": "REVIEW_PENDING" if any(row["status"] == "REVIEW_PENDING" for row in results) else "HOLD",
        "components": results,
        "gate_a_credit": False,
        "pending_checks": NEXT_CHECKS,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--incoming", type=Path, required=True)
    parser.add_argument("--incoming-sha256", required=True)
    parser.add_argument("--exposure-catalog", type=Path, required=True)
    parser.add_argument("--catalog-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(
        read_pinned_metadata(args.incoming, args.incoming_sha256),
        read_pinned_metadata(args.exposure_catalog, args.catalog_sha256),
    )
    result["input_sha256"] = {"incoming": args.incoming_sha256, "catalog": args.catalog_sha256}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
