"""Pinned development-only fixed facts; never an annotation or gold source."""

from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
from pathlib import Path

from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.public_pilot_intake import _assert_no_links


PACKAGE_VERSION = "pds01-owner-assisted-development-fixed-set-proposal-4"
POPULATION_VERSION = "PDS01_DEV_FIXED_V2_PROPOSED"
MANIFEST_SHA256 = "e683dd8e72de31b24cf02402c2461fc750ebd8567ff91098ab1e6fbf0ff28e1b"
FIXED_SHA256 = "00dc0c139161dd30af2d02a285d9db9569f1b6a0d674f9107ed3e9f87070f8aa"
REPLACEMENTS = {
    "S01": ("PDS01-S01-FACT-02", "PDS01-S01-SF-01", "PDS01-S01-FACT-V2-02"),
    "S02": ("PDS01-S02-FACT-02", "PDS01-S02-SF-02", "PDS01-S02-FACT-V2-02"),
    "S06": ("PDS01-S06-FACT-02", "PDS01-S06-SF-02", "PDS01-S06-FACT-V2-02"),
    "S11": ("PDS01-S11-FACT-01", "PDS01-S11-SF-02", "PDS01-S11-FACT-V2-01"),
    "S03": ("PDS01-S03-FACT-02", "PDS01-S03-SF-01", "PDS01-S03-FACT-V2-02"),
}


def _read(path: Path, expected: str) -> bytes:
    _assert_no_links(path)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("approved_fixed_population_hash_mismatch")
    return raw


def activate_fixed_population(
    private_root: Path, review_root: Path, original_template: dict,
    original_fact_rows: list[dict], source_first: dict[str, dict],
    source_package: dict,
) -> tuple[dict, bytes, list[dict], list[dict]]:
    """Build a deterministic v2 template after checking every approved binding."""
    package = private_root / "review/owner-assisted-development-v4-fixed-set-proposal"
    manifest = json.loads(_read(package / "manifest.json", MANIFEST_SHA256))
    if (manifest.get("version") != PACKAGE_VERSION
            or manifest.get("status") != "PROPOSED_NOT_APPROVED"
            or manifest.get("output_sha256", {}).get("fixed-set-v2-proposed.jsonl")
            != FIXED_SHA256):
        raise ValueError("unapproved_fixed_population")
    for name, digest in manifest["output_sha256"].items():
        _read(package / name, digest)
    fixed = [json.loads(line) for line in _read(
        package / "fixed-set-v2-proposed.jsonl", FIXED_SHA256).splitlines()]
    mapping = [json.loads(line) for line in _read(
        package / "replacement-map.jsonl",
        manifest["output_sha256"]["replacement-map.jsonl"]).splitlines()]
    excluded = [json.loads(line) for line in _read(
        package / "excluded-original-facts.jsonl",
        manifest["output_sha256"]["excluded-original-facts.jsonl"]).splitlines()]
    proposals = [json.loads(line) for line in _read(
        package / "consolidated-proposals.jsonl",
        manifest["output_sha256"]["consolidated-proposals.jsonl"]).splitlines()]
    proposed_sf = {row["item_id"]: row for row in proposals
                   if row["item_type"] == "source_first"}
    original = {row["fact_id"]: row for row in original_fact_rows}
    original_decisions = {row["fact_id"]: row for row in
                          original_template["critical_fact_decisions"]}
    if (len(fixed) != 20 or len({r["item_id"] for r in fixed}) != 20
            or len(original) != 20 or len(original_decisions) != 20
            or len(mapping) != len(excluded) != 5
            or len(proposals) != 101):
        raise ValueError("fixed_population_count_mismatch")
    if {row["original_fact_id"] for row in excluded} != {
            entry[0] for entry in REPLACEMENTS.values()}:
        raise ValueError("historical_exclusion_mismatch")
    by_new = {row["replacement_fact_id"]: row for row in mapping}
    if {entry[2] for entry in REPLACEMENTS.values()} != set(by_new):
        raise ValueError("replacement_mapping_mismatch")
    result_rows: list[dict] = []
    decisions: list[dict] = []
    for row in fixed:
        fact_id, scenario = row["item_id"], row["scenario"]
        if (row["item_type"] != "fixed_fact"
                or row["population_version"] != POPULATION_VERSION
                or row["owner_decision"] != "UNREVIEWED"
                or row["gold_status"] != "NOT_GOLD"
                or row["proposed_workflow_action"] != "ACCEPT"
                or row["observability"] != "observable"
                or row["criticality"] not in {"medium", "high"}):
            raise ValueError("fixed_population_proposal_invalid")
        if fact_id in original:
            source = original[fact_id]
            if (fact_id in {entry[0] for entry in REPLACEMENTS.values()}
                    or scenario != source["scenario"]
                    or row["source_ref"] != source["fixed_source_ref"]
                    or row["proposition"] != source["candidate_fact"]):
                raise ValueError("retained_fact_changed")
            fact_row = copy.deepcopy(source)
            origin = None
            decision = copy.deepcopy(original_decisions[fact_id])
        else:
            link = by_new.get(fact_id)
            expected = REPLACEMENTS.get(scenario)
            if (link is None or expected is None
                    or (link["old_fact_id"], link["origin_source_first_id"], fact_id)
                    != expected):
                raise ValueError("cross_scenario_replacement")
            origin = expected[1]
            candidate = source_first.get(origin)
            proposal = proposed_sf.get(origin)
            if (candidate is None or proposal is None
                    or candidate["scenario"] != scenario
                    or row["proposition"] != candidate["statement"]
                    or row["source_ref"] != candidate["source_ref"]
                    or row["evidence_id"] != candidate["evidence_id"]
                    or row["raw_sha256"] != candidate["raw_sha256"]
                    or row["event_time_utc"] != candidate["event_time_utc"]
                    or str(row["event_id"]) != str(candidate["event_id"])
                    or row["proposition"] != proposal["proposition"]
                    or link["new_source_ref"] != row["source_ref"]
                    or link["new_evidence_id"] != row["evidence_id"]
                    or link["new_raw_sha256"] != row["raw_sha256"]):
                raise ValueError("replacement_evidence_binding_mismatch")
            if origin == "PDS01-S11-SF-02":
                corrected = proposal.get("corrected_proposition", "")
                if not all(value in corrected for value in (
                        str(row["event_id"]), row["event_time_utc"],
                        row["evidence_id"], row["exact_permitted_evidence_value"])):
                    raise ValueError("source_first_correction_conflict")
            member_name = f"{scenario}-membership.tsv"
            digest = source_package["files_sha256"][member_name]
            if link["membership_manifest_sha256"] != digest:
                raise ValueError("replacement_membership_hash_mismatch")
            members = csv.DictReader(io.StringIO(_read(
                review_root / "owner-batch-seq000075-v1" / member_name,
                digest).decode("utf-8-sig")), delimiter="\t")
            if sum(member["provisional_source_ref"] == row["source_ref"]
                   and member["proposed_membership"] == "PROPOSED_INCLUDE"
                   for member in members) != 1:
                raise ValueError("replacement_outside_approved_membership")
            fact_row = {
                "fact_id": fact_id, "scenario": scenario,
                "candidate_fact": row["proposition"],
                "fixed_source_ref": row["source_ref"],
                "relevant_evidence_field": row["evidence_field"],
                "observed_value": row["exact_permitted_evidence_value"],
                "gold_status": "NOT_GOLD", "criticality": "PENDING_OWNER_REVIEW",
                "observability": "PENDING_OWNER_REVIEW",
                "human_status": "PENDING_OWNER_REVIEW",
                "owner_decision": "UNREVIEWED", "owner_rationale": "",
                "origin_source_first_id": origin,
            }
            decision = copy.deepcopy(original_decisions[expected[0]])
            decision["fact_id"] = fact_id
            decision["fixed_source_ref"] = row["source_ref"]
        decision.update({
            "candidate_fact": row["proposition"],
            "evidence_id": row["evidence_id"],
            "raw_sha256": row["raw_sha256"],
            "origin_source_first_id": origin,
            "support_status": None,
        })
        result_rows.append(fact_row)
        decisions.append(decision)
    if (len({(r["scenario"], r["candidate_fact"]) for r in result_rows}) != 20
            or {r["fact_id"] for r in result_rows} != {r["fact_id"] for r in decisions}
            or {r["scenario"] for r in result_rows}
            != {r["scenario"] for r in original_fact_rows}
            or any(sum(r["scenario"] == scenario for r in result_rows) != 2
                   for scenario in {r["scenario"] for r in result_rows})):
        raise ValueError("fixed_population_duplicate_or_scope_mismatch")
    template = copy.deepcopy(original_template)
    template["version"] = "pds01-combined-owner-response-2"
    template["fixed_population_manifest_sha256"] = MANIFEST_SHA256
    template["fixed_population_sha256"] = FIXED_SHA256
    template["critical_fact_decisions"] = decisions
    return template, canonical_bytes(template), result_rows, excluded
