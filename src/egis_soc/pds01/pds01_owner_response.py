"""Validate one actual PDS-01 owner response; derive no approval from templates.

The owner response SHA-256 must be supplied independently. Accepted source
grants remain development-only and still require audited byte replay and
ledger allocation before an incident bundle can exist.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Mapping

from egis_soc.governance.integrity import canonical_bytes
from egis_soc.pds01.pds01_v3_ledger import verify_v3_owner_grant
from egis_soc.sources.public_pilot_intake import Artifact


_PDS01_MANIFEST = "882ee7a221303ba36d9414932ebdba017a46686194a3411953679542023d4786"


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_owner_response_key")
        result[key] = value
    return result


def _decode(raw: bytes) -> dict[str, object]:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                           parse_constant=lambda _: (_ for _ in ()).throw(
                               ValueError("nonfinite_owner_response_number")))
        if type(value) is not dict:
            raise ValueError("invalid_owner_response_object")
        return value
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid_owner_response_json") from exc


def _utc(value: object) -> datetime:
    if type(value) is not str:
        raise ValueError("owner_review_utc_missing")
    result = datetime.fromisoformat(value)
    if result.tzinfo is None or result.utcoffset() != timedelta(0):
        raise ValueError("owner_review_utc_missing")
    return result


def _nonblank(value: object) -> bool:
    return type(value) is str and bool(value.strip())


@dataclass(frozen=True, slots=True)
class OwnerResponseResult:
    approved_sources: tuple[str, ...]
    pending_sources: tuple[str, ...]
    rejected_sources: tuple[str, ...]
    approved_pair_count: int
    approved_fact_count: int
    derived_grants: Mapping[str, bytes]
    response_sha256: str


def validate_combined_owner_response(
    response_raw: bytes, *, trusted_response_sha256: str,
    template_raw: bytes, trusted_template_sha256: str,
    current_custody_head_sha256: str,
    verified_review_head_sha256: str | None = None,
    private_root: Path,
    source_artifacts: Mapping[str, Artifact],
    candidate_boundary_sha256: Mapping[str, str],
    membership_bytes_by_group: Mapping[str, bytes],
) -> OwnerResponseResult:
    """Validate immutable links and actual human judgments in one batch.

    A corrected membership/window requires a new owner-pinned exact manifest;
    this validator leaves that source pending until the corrected bytes exist.
    """
    if (_sha(response_raw) != trusted_response_sha256
            or _sha(template_raw) != trusted_template_sha256):
        raise PermissionError("owner_response_or_template_head_untrusted")
    template = _decode(template_raw)
    response = _decode(response_raw)
    version = template.get("version")
    if version not in {"pds01-combined-owner-response-1",
                       "pds01-combined-owner-response-2"}:
        raise PermissionError("unapproved_owner_response_version")
    versioned_facts = version == "pds01-combined-owner-response-2"
    fixed_top = {"version", "review_mode", "source_audit_sequence",
                 "source_audit_head_sha256", "source_review_package_sha256",
                 "candidate_boundary_set_sha256", "selected_pair_package_sha256"}
    if versioned_facts:
        from egis_soc.pds01.pds01_fixed_population import (
            FIXED_SHA256, MANIFEST_SHA256,
        )
        fixed_top.update({"fixed_population_manifest_sha256",
                          "fixed_population_sha256"})
        if (template.get("fixed_population_manifest_sha256") != MANIFEST_SHA256
                or template.get("fixed_population_sha256") != FIXED_SHA256):
            raise PermissionError("unapproved_fixed_population")
    review_head = (current_custody_head_sha256 if verified_review_head_sha256 is None
                   else verified_review_head_sha256)
    if (set(response) != set(template)
            or any(response[name] != template[name] for name in fixed_top)
            or response["version"] != version
            or response["review_mode"] != "solo_owner"
            or response["source_audit_head_sha256"] != review_head
            or response["owner_id"] != "Minh An"
            or response["production_real_ids_allocated"] is not False
            or response["accepted_pilots"] != 0):
        raise PermissionError("owner_response_scope_or_identity_invalid")
    completed = _utc(response["completed_at_utc"])
    original_sources = {item["scenario"]: item for item in template["source_decisions"]}
    decided_sources = {item["scenario"]: item for item in response["source_decisions"]}
    if (len(original_sources) != 10 or set(decided_sources) != set(original_sources)
            or len(response["source_decisions"]) != 10):
        raise PermissionError("owner_source_decisions_incomplete")
    immutable_source_fields = {"scenario", "proposed_start_utc", "proposed_end_utc",
                               "membership_manifest_sha256", "original_run_id",
                               "lineage_component", "partition", "artifacts"}
    approved: list[str] = []
    pending: list[str] = []
    rejected: list[str] = []
    grants: dict[str, bytes] = {}
    for group, original in original_sources.items():
        decision = decided_sources[group]
        if (set(decision) != set(original)
                or any(decision[name] != original[name]
                       for name in immutable_source_fields)):
            raise PermissionError("owner_source_snapshot_changed")
        state = decision["decision"]
        if state not in {"APPROVE_D020", "PENDING", "REJECT"}:
            raise PermissionError("unrecorded_source_decision")
        if (decision["reviewer_id"] != "Minh An"
                or _utc(decision["reviewed_at_utc"]) > completed
                or not _nonblank(decision["rationale"])):
            raise PermissionError("source_review_actor_time_or_reason_missing")
        if state == "PENDING":
            pending.append(group)
            continue
        if state == "REJECT":
            rejected.append(group)
            continue
        if (decision["boundary_action"] != "ACCEPT_PROPOSAL"
                or decision["membership_action"] != "ACCEPT_PROPOSAL"):
            pending.append(group)
            continue
        if (decision["reviewed_start_utc"] != original["proposed_start_utc"]
                or decision["reviewed_end_utc"] != original["proposed_end_utc"]
                or _utc(decision["reviewed_start_utc"])
                > _utc(decision["reviewed_end_utc"])
                or not all(_nonblank(decision[name]) for name in (
                    "tenant_id", "incident_id", "triage_anchor_source_ref",
                    "missing_telemetry_disposition", "lineage_overlap_disposition",
                    "rights_evidence_ref", "rights_evidence_sha256"))
                or not decision["triage_anchor_source_ref"].startswith("PDS01-LOC3-")
                or decision["rights_status"] != "A_DEVELOPMENT_LOCAL_VERIFIED"
                or decision["privacy_status"] != "REVIEWED_LOCAL_ONLY"
                or decision["notices_status"] != "RETAINED"):
            raise PermissionError("approved_source_factual_review_incomplete")
        membership = membership_bytes_by_group.get(group)
        if (type(membership) is not bytes
                or _sha(membership) != decision["membership_manifest_sha256"]):
            raise PermissionError("owner_membership_hash_mismatch")
        reader = csv.DictReader(io.StringIO(membership.decode("utf-8-sig")),
                                delimiter="\t")
        rows = list(reader)
        if not rows:
            raise PermissionError("empty_owner_membership")
        included_refs = {row["provisional_source_ref"] for row in rows
                         if row["proposed_membership"] == "PROPOSED_INCLUDE"}
        if decision["triage_anchor_source_ref"] not in included_refs:
            raise PermissionError("triage_anchor_outside_owner_scope")
        for artifact in decision["artifacts"]:
            key = artifact["artifact_key"]
            if (key not in source_artifacts or
                    artifact["artifact_path"] != source_artifacts[key].path
                    or artifact["artifact_sha256"] != source_artifacts[key].sha256
                    or artifact["artifact_size"] != source_artifacts[key].size
                    or artifact["candidate_boundary_manifest_sha256"]
                    != candidate_boundary_sha256[key]):
                raise PermissionError("source_artifact_or_boundary_hash_changed")
            count = sum(row["source_key"] == key
                        and row["proposed_membership"] == "PROPOSED_INCLUDE"
                        for row in rows)
            if count != artifact["proposed_included_record_count"]:
                raise PermissionError("owner_membership_count_changed")
            if count == 0:
                continue  # e.g. S06 side-file duplicate extracts
            grant_data = {
                "version": "pds01-d020-source-grant-1",
                "decision": "APPROVE_D020", "owner_id": "Minh An",
                "reviewed_at_utc": decision["reviewed_at_utc"],
                "candidate_id": group, "artifact_key": key,
                "artifact_path": artifact["artifact_path"],
                "artifact_sha256": artifact["artifact_sha256"],
                "pds01_manifest_sha256": _PDS01_MANIFEST,
                "source_review_package_sha256":
                    response["source_review_package_sha256"],
                "owner_response_sha256": trusted_response_sha256,
                "boundary_manifest_sha256":
                    artifact["candidate_boundary_manifest_sha256"],
                "membership_manifest_sha256":
                    decision["membership_manifest_sha256"],
                "membership_action": "ACCEPT_PROPOSAL",
                "reviewed_member_count": count,
                "custody_head_sha256": current_custody_head_sha256,
                "tenant_id": decision["tenant_id"],
                "incident_id": decision["incident_id"],
                "triage_anchor_ref": decision["triage_anchor_source_ref"],
                "start_utc": decision["reviewed_start_utc"],
                "end_utc": decision["reviewed_end_utc"],
                "original_run_id": "UNKNOWN",
                "lineage_component": "PDS01-ATTACK_RANGE-UNRESOLVED",
                "partition": "train",
                "rights_evidence_ref": decision["rights_evidence_ref"],
                "rights_evidence_sha256": decision["rights_evidence_sha256"],
                "rights_status": decision["rights_status"],
                "privacy_status": decision["privacy_status"],
                "notices_status": decision["notices_status"],
                "rationale": decision["rationale"],
            }
            grant_raw = canonical_bytes(grant_data)
            verify_v3_owner_grant(
                grant_raw, trusted_sha256=_sha(grant_raw),
                private_root=private_root,
                expected_candidate_id=group,
                expected_artifact_key=key,
                expected_artifact_path=artifact["artifact_path"],
                expected_artifact_sha256=artifact["artifact_sha256"],
                expected_boundary_manifest_sha256=
                    artifact["candidate_boundary_manifest_sha256"],
                expected_membership_manifest_sha256=
                    decision["membership_manifest_sha256"],
                expected_reviewed_member_count=count,
                expected_source_review_package_sha256=
                    response["source_review_package_sha256"],
                expected_owner_response_sha256=trusted_response_sha256,
                verified_custody_head_sha256=current_custody_head_sha256)
            grants[key] = grant_raw
        approved.append(group)
    original_pairs = {item["pair_id"]: item for item in template["pair_decisions"]}
    decided_pairs = {item["pair_id"]: item for item in response["pair_decisions"]}
    if len(original_pairs) != 50 or set(decided_pairs) != set(original_pairs):
        raise PermissionError("owner_pair_set_changed")
    approved_pairs = 0
    for pair_id, original in original_pairs.items():
        item = decided_pairs[pair_id]
        if (set(item) != set(original)
                or any(item[name] != original[name] for name in (
                    "pair_id", "scenario", "fixed_source_ref", "ai_proposed_label"))):
            raise PermissionError("owner_pair_evidence_changed")
        if item["decision"] in {"ACCEPT", "CORRECT"}:
            if (item["scenario"] not in approved
                    or (versioned_facts and item["evidence_viewed"] is not True)
                    or item["human_label"] not in {
                        "supported", "contradicted", "insufficient"}
                    or item["criticality"] not in {"low", "medium", "high"}
                    or not _nonblank(item["observability"])
                    or not _nonblank(item["rationale"])
                    or _utc(item["reviewed_at_utc"]) > completed):
                raise PermissionError("human_pair_judgment_incomplete")
            approved_pairs += 1
        elif item["decision"] not in {"PENDING", "REJECT"}:
            raise PermissionError("owner_pair_decision_missing")
    original_facts = {item["fact_id"]: item
                      for item in template["critical_fact_decisions"]}
    decided_facts = {item["fact_id"]: item
                     for item in response["critical_fact_decisions"]}
    if len(original_facts) != 20 or set(decided_facts) != set(original_facts):
        raise PermissionError("critical_fact_set_changed")
    approved_facts = 0
    for fact_id, original in original_facts.items():
        item = decided_facts[fact_id]
        immutable = ("fact_id", "scenario", "fixed_source_ref")
        if versioned_facts:
            immutable += ("candidate_fact", "evidence_id", "raw_sha256",
                          "origin_source_first_id")
        if (set(item) != set(original)
                or any(item[name] != original[name] for name in immutable)):
            raise PermissionError("critical_fact_evidence_changed")
        if item["decision"] in {"ACCEPT", "CORRECT"}:
            if (item["scenario"] not in approved
                    or (versioned_facts and (
                        item["evidence_viewed"] is not True
                        or item["support_status"] != "supported"))
                    or item["criticality"] not in {"low", "medium", "high"}
                    or not _nonblank(item["observability"])
                    or not _nonblank(item["rationale"])
                    or _utc(item["reviewed_at_utc"]) > completed):
                raise PermissionError("human_critical_fact_review_incomplete")
            approved_facts += 1
        elif item["decision"] not in {"PENDING", "REJECT"}:
            raise PermissionError("critical_fact_decision_missing")
        elif (versioned_facts and item["decision"] == "REJECT"
              and item["evidence_viewed"] is not True):
            raise PermissionError("rejected_fact_evidence_not_viewed")
    if versioned_facts and (approved_pairs != 50 or
                            sum(item["decision"] in {"ACCEPT", "CORRECT", "REJECT"}
                                for item in decided_facts.values()) != 20):
        raise PermissionError("active_population_owner_review_incomplete")
    return OwnerResponseResult(tuple(approved), tuple(pending), tuple(rejected),
                               approved_pairs, approved_facts, grants,
                               trusted_response_sha256)
