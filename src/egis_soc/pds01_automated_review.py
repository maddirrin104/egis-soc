"""Evidence-bound, development-only automated review of fixed PDS-01 data.

No human action, D-020 grant, REAL identity or evaluation gold is created.
The method is deterministic rules over the previously audited exact-byte
provisional replay. Original raw payloads are not opened here.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .integrity import canonical_bytes
from .pds01_provisional import _rows, load_bundle, validate_membership
from .pds01_review_workflow import (
    BOUNDARY_PACKAGE_SHA256, PAIR_PACKAGE_SHA256, PRIVATE_ROOT,
    PROVISIONAL_MANIFEST_SHA256, PROVISIONAL_ROOT, REVIEW_ROOT,
    SOURCE_PACKAGE_SHA256, ReviewWorkflow, _checked,
)
from .public_dev_intake import PublicDevIntake
from .public_pilot_intake import _canonical
from .real_identity_preview import V2_REPOSITORY, V2_REVISION
from .schemas import ClaimEvidencePair


VERSION = "pds01-automated-development-review-1"
METHOD = "pds01-evidence-rules-1"
_DIRECT = "The cited Sysmon event recorded "
_SENSITIVE_FIELDS = ("CommandLine", "ParentCommandLine", "Details", "User")
_CREDENTIAL = re.compile(r"(?i)(?:\s-p\s+|--password\b|password\s*=)")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _direct_observation(claim: str, event: dict[str, Any]
                        ) -> tuple[str, float, str, str, str] | None:
    """Judge exact asserted field equality; never infer an effect from it."""
    if not claim.startswith(_DIRECT) or not claim.endswith("."):
        return None
    body = claim[len(_DIRECT):-1]
    if " as " not in body:
        return None
    field, asserted = body.split(" as ", 1)
    if not field.isidentifier() or not asserted:
        return None
    observed = event["event_data"].get(field)
    if observed is None or observed == "[REDACTED]":
        return ("insufficient", 0.93, "FIELD_MISSING_OR_REDACTED",
                "The fixed cited event does not expose the asserted field value.",
                "The original value is unavailable in the privacy-safe view.")
    if observed == asserted:
        return ("supported", 0.98, "EXACT_EVENT_FIELD_EQUALITY",
                "The cited event's named field exactly matches the atomic claim; no outcome is inferred.",
                "Source truth and downstream effects are not established by a matching log field.")
    return ("contradicted", 0.97, "SAME_EVENT_FIELD_REFUTATION",
            "The cited event has a different value in the same named field.",
            "This judgment is confined to the fixed cited event, not another event.")


def _diagnostic(claim: str, event: dict[str, Any]
                ) -> tuple[str, float, str, str, str]:
    """Judge four effect/host diagnostics from event semantics, not old labels."""
    lower = claim.lower()
    fields = event["event_data"]
    if "data exfiltration succeeded" in lower:
        return ("insufficient", 0.90, "NETWORK_METADATA_NO_TRANSFER_OUTCOME",
                "A Sysmon network event can show a destination, but this cited record does not establish transferred content or successful exfiltration.",
                "Packet/transfer content and outcome telemetry are missing.")
    if "external internet host" in lower:
        value = fields.get("DestinationIp")
        try:
            address = ipaddress.ip_address(value or "")
        except ValueError:
            return ("insufficient", 0.91, "DESTINATION_IP_UNAVAILABLE",
                    "The cited event does not expose a parseable destination IP.",
                    "External-host status cannot be established from this record.")
        if address.is_loopback or address.is_private:
            return ("contradicted", 0.99, "NONPUBLIC_DESTINATION_DIRECT_REFUTATION",
                    "The cited DestinationIp is loopback or private, directly refuting an external Internet host for this event.",
                    "No claim is made about other events or external communications.")
        if address.is_global and event["event_id"] == 3:
            return ("supported", 0.91, "GLOBAL_DESTINATION_NETWORK_EVENT",
                    "The cited Sysmon network event records a globally routable destination IP.",
                    "Reachability or application outcome is not independently verified.")
        return ("insufficient", 0.88, "DESTINATION_CLASS_AMBIGUOUS",
                "The address or event type does not establish an external Internet contact.",
                "The fixed record has limited network context.")
    if "all shadow copies were deleted" in lower:
        return ("insufficient", 0.93, "PROCESS_LAUNCH_NO_DELETION_OUTCOME",
                "A process launch or command line does not prove that every shadow copy was deleted.",
                "Deletion result and full host inventory are not present in this fixed event.")
    if "host files were encrypted" in lower:
        return ("insufficient", 0.93, "FILE_CREATION_NO_ENCRYPTION_OUTCOME",
                "A Sysmon file-creation record does not establish encryption of host files.",
                "File-content and outcome telemetry are missing.")
    return ("insufficient", 0.60, "UNSUPPORTED_DIAGNOSTIC_FORM",
            "This claim needs semantic evidence beyond the fixed cited event.",
            "No matching automated diagnostic rule applies; manual inspection is needed.")


def review_pair(row: dict[str, str], event: dict[str, Any], *,
                bundle: dict[str, Any]) -> dict[str, Any]:
    if (row["source_ref"] != event["source_ref"]
            or row["source_key"] != event["source_key"]
            or row["event_time_utc"] != event["timestamp_utc"]
            or int(row["event_code"]) != event["event_id"]
            or event["incident_id"] != bundle["incident_id"]
            or event["evidence_id"] not in bundle["evidence_ids"]):
        raise ValueError("pair_evidence_entity_time_or_scope_mismatch")
    result = _direct_observation(row["claim"], event)
    if result is None:
        result = _diagnostic(row["claim"], event)
    label, confidence, code, rationale, uncertainty = result
    pair = ClaimEvidencePair(
        pair_id=row["pair_id"], incident_id=bundle["incident_id"],
        tenant_id=bundle["tenant_id"], claim=row["claim"],
        evidence_ids=(event["evidence_id"],), claim_type="source_grounded_diagnostic",
        label=label, annotation_source="AI_REVIEWED_DEV",
        claim_source="pds01_source_candidate")
    return {
        "version": VERSION, "status": "AI_REVIEWED_DEV", "gold_status": "NOT_GOLD",
        "pair_id": row["pair_id"], "scenario": row["scenario"],
        "incident_id": pair.incident_id, "tenant_id": pair.tenant_id,
        "claim": pair.claim, "reviewed_label": label,
        "prior_ai_proposed_label": row["ai_proposed_label"],
        "agrees_with_prior_proposal": label == row["ai_proposed_label"],
        "evidence_ids": list(pair.evidence_ids), "source_ref": row["source_ref"],
        "source_key": event["source_key"], "source_event_id": event["event_id"],
        "source_event_time_utc": event["timestamp_utc"],
        "raw_sha256": event["raw_sha256"],
        "confidence": f"{confidence:.2f}", "reason_code": code,
        "rationale": rationale, "uncertainty": uncertainty,
        "method": METHOD,
    }


def review_fact(row: dict[str, str], event: dict[str, Any], *,
                bundle: dict[str, Any]) -> dict[str, Any]:
    if (row["fixed_source_ref"] != event["source_ref"]
            or row["scenario"] != bundle["scenario"]
            or event["incident_id"] != bundle["incident_id"]
            or event["evidence_id"] not in bundle["evidence_ids"]):
        raise ValueError("fact_evidence_scope_mismatch")
    result = _direct_observation(row["candidate_fact"], event)
    field = row["relevant_evidence_field"]
    observed = event["event_data"].get(field)
    valid = (result is not None and result[0] == "supported"
             and observed == row["observed_value"])
    criticality = "low" if field == "ProcessGuid" else "medium"
    return {
        "version": VERSION, "status": "AI_REVIEWED_DEV", "gold_status": "NOT_GOLD",
        "fact_id": row["fact_id"], "scenario": row["scenario"],
        "incident_id": bundle["incident_id"], "tenant_id": bundle["tenant_id"],
        "statement": row["candidate_fact"],
        "decision": "ACCEPTED_DEV_ONLY" if valid else "REJECTED_UNSUPPORTED",
        "observability": "direct_event_field" if valid else "unverified_field",
        "criticality": criticality if valid else "undetermined",
        "evidence_ids": [event["evidence_id"]], "source_ref": event["source_ref"],
        "raw_sha256": event["raw_sha256"],
        "confidence": "0.96" if valid else "0.92",
        "reason_code": "EXACT_SOURCE_FIELD" if valid else "FACT_SOURCE_MISMATCH",
        "rationale": ("The candidate describes a directly observed field in the fixed cited event; criticality is limited to a diagnostic anchor, not an attack outcome."
                      if valid else "The candidate or field value is not fully supported by the fixed cited event."),
        "uncertainty": "A matching source field does not establish the full incident or downstream effect.",
        "method": METHOD,
    }


def _verify_existing_audit(store: PublicDevIntake) -> tuple[int, str]:
    sequence, head, states = store._replay()
    store._require_local_pin(sequence, head)
    if sequence != 87 or head is None or len(states) != 15 or set(states.values()) != {"acquired"}:
        raise ValueError("unexpected_pds01_source_audit_state")
    heads = sorted(store.heads.iterdir())
    if heads[74].read_bytes() != (
            "b6f823b4f66b1090682785ce27a743fd9275d39f6bd798511669c51de899243d\n"
    ).encode("ascii"):
        raise ValueError("pinned_source_review_head_missing")
    later = [json.loads(path.read_bytes())["action"]
             for path in sorted(store.audit.iterdir())[75:]]
    if later != ["xml_inventory_read"] * 12:
        raise ValueError("source_audit_actions_changed_since_replay")
    pins = sorted(store.local_backup_root.glob("pds01-local-seq000087-*.json"))
    if len(pins) != 1:
        raise ValueError("current_local_pin_missing_or_ambiguous")
    pin = json.loads(pins[0].read_bytes())
    if (pin.get("sequence") != 87 or pin.get("head_sha256") != head
            or pin.get("classification") != "LOCAL_SAME_HOST_DEV_BACKUP"
            or pin.get("raw_payload_backup") is not False):
        raise ValueError("current_local_pin_contents_mismatch")
    return sequence, head


def review_all(workspace: Path) -> dict[str, Any]:
    """Review fixed private inputs; return records without writing anything."""
    workflow = ReviewWorkflow(workspace)
    bootstrap = workflow.bootstrap()
    store = PublicDevIntake(workspace)
    sequence, source_head = _verify_existing_audit(store)
    provisional_manifest = json.loads(_checked(
        PROVISIONAL_ROOT / "manifest.json", PROVISIONAL_MANIFEST_SHA256))
    rule_path = REVIEW_ROOT / "boundary-rules-v1.json"
    rule_bytes = rule_path.read_bytes()
    rules = json.loads(rule_bytes)
    if rules.get("version") != "pds01-owner-boundary-proposals-1":
        raise ValueError("boundary_rule_version_changed")
    scenario_rows: list[dict[str, Any]] = []
    pair_rows: list[dict[str, Any]] = []
    fact_rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_raw: dict[str, str] = {}
    total_source_rows = 0
    for source in bootstrap["scenarios"]:
        group = source["scenario"]
        folder = PROVISIONAL_ROOT / group
        names = ("bundle.json", "events.jsonl", "pairs.jsonl", "facts.jsonl")
        hashes = {name: _file_sha(folder / name) for name in names}
        if _sha(_canonical(hashes)) != provisional_manifest["output_hashes"][group]:
            raise ValueError("provisional_bundle_bytes_changed")
        bundle, events = load_bundle(folder)
        membership_name = f"{group}-membership.tsv"
        member_bytes = _checked(
            REVIEW_ROOT / "owner-batch-seq000075-v1" / membership_name,
            workflow.source_package["files_sha256"][membership_name])
        members = _rows(member_bytes)
        start, end = validate_membership(group, members, rules["sources"][group])
        included = sum(row["proposed_membership"] == "PROPOSED_INCLUDE"
                       for row in members)
        if (included != len(events) or bundle["partition"] != "train_designated_grouped"
                or bundle["lineage_group"] != "PDS01_ALL"
                or bundle["upstream_original_run_id"] != "UNKNOWN"
                or bundle["tenant_id"] != "UNKNOWN"
                or bundle["timeline"]["proposed_start_utc"] != start
                or bundle["timeline"]["proposed_end_utc"] != end):
            raise ValueError("provisional_source_scope_or_membership_changed")
        hosts = set(bundle["entities"]["hosts_observed"])
        event_by_ref: dict[str, dict[str, Any]] = {}
        redacted = 0
        for event in events:
            event_id = event["evidence_id"]
            if event_id in seen_ids or event["host"] not in hosts:
                raise ValueError("cross_incident_or_host_evidence_reuse")
            previous = seen_raw.get(event["raw_sha256"])
            if previous is not None and previous != group:
                raise ValueError("cross_incident_exact_byte_duplicate")
            seen_ids.add(event_id)
            seen_raw[event["raw_sha256"]] = group
            if not start <= event["timestamp_utc"] <= end:
                raise ValueError("event_outside_proposed_timeline")
            if group == "S06" and event["source_key"] != "S06-03":
                raise ValueError("s06_duplicate_side_file_counted")
            if group == "S07" and (any(event["event_data"].get(field)
                    not in (None, "[REDACTED]") for field in _SENSITIVE_FIELDS)
                    or any(_CREDENTIAL.search(value)
                           for value in event["event_data"].values())):
                raise ValueError("s07_privacy_export_failure")
            redacted += sum(value == "[REDACTED]"
                            for value in event["event_data"].values())
            event_by_ref[event["source_ref"]] = event
        if len(event_by_ref) != len(events):
            raise ValueError("duplicate_source_reference")
        artifacts = []
        for artifact in bundle["source_artifacts"]:
            key = artifact["source_key"]
            spec = store.manifest[key]
            boundary_sha = workflow.boundary_package["candidate_manifest_sha256"][key]
            boundary = json.loads(_checked(
                REVIEW_ROOT / "technical-preflight-seq000075-v1" / f"{key}.boundary.json",
                boundary_sha))
            inventory = list(REVIEW_ROOT.glob(f"{key}-*.events.jsonl"))
            if (len(inventory) != 1
                    or _file_sha(inventory[0])
                    != workflow.source_package["source_inventory_sha256"][key]
                    or spec.sha256 != artifact["artifact_sha256"]
                    or spec.path != artifact["repository_path"]
                    or boundary["artifact_sha256"] != spec.sha256
                    or boundary["artifact_path"] != spec.path
                    or boundary["upstream_revision"] != V2_REVISION
                    or len(boundary["records"]) != artifact["record_count"]):
                raise ValueError("source_provenance_or_manifest_mismatch")
            artifacts.append({
                "source_key": key, "repository_path": spec.path,
                "artifact_sha256": spec.sha256, "artifact_size": spec.size,
                "boundary_manifest_sha256": boundary_sha,
                "inventory_sha256": workflow.source_package["source_inventory_sha256"][key],
                "record_count": artifact["record_count"],
            })
        if "Repository LICENSE: Apache-2.0" not in source["source_sheet"]:
            raise ValueError("pinned_repository_license_metadata_missing")
        local_pairs = []
        for row in (item for item in bootstrap["pairs"] if item["scenario"] == group):
            event = event_by_ref[row["source_ref"]]
            reviewed = review_pair(row, event, bundle=bundle)
            local_pairs.append(reviewed)
            pair_rows.append(reviewed)
        local_facts = []
        for row in (item for item in bootstrap["facts"] if item["scenario"] == group):
            event = event_by_ref[row["fixed_source_ref"]]
            reviewed = review_fact(row, event, bundle=bundle)
            local_facts.append(reviewed)
            fact_rows.append(reviewed)
        if len(local_pairs) != 5 or len(local_facts) != 2:
            raise ValueError("incomplete_automated_scenario_review")
        total_source_rows += len(members)
        reason = (
            "Exact-byte replay, proposed UTC/host membership, scoped IDs and source-grounded pairs/facts pass technical checks. "
            "Contributed-payload rights/notices, tenant identity and reviewed incident boundary remain unverified; "
            "production D-020 and formal M1 gates are not satisfied.")
        scenario_rows.append({
            "version": VERSION, "status": "AI_REVIEWED_DEV",
            "scenario": group, "decision": "NEEDS_REVIEW",
            "engineering_valid_provisional_bundle": True,
            "ai_reviewed_development_pilot_accepted": False,
            "formal_research_incident_accepted": False,
            "technical_confidence": "0.98",
            "development_acceptance_confidence": "0.20",
            "repository": V2_REPOSITORY, "upstream_revision": V2_REVISION,
            "repository_license_metadata": "Apache-2.0",
            "contributed_payload_rights": "UNKNOWN",
            "per_file_notices": "UNVERIFIED",
            "tenant_identity": "UNKNOWN",
            "upstream_original_run_id": "UNKNOWN",
            "boundary_review": "AI_PROPOSED_TECHNICALLY_CONSISTENT_NOT_HUMAN_ACCEPTED",
            "source_artifacts": artifacts,
            "membership_manifest_sha256": workflow.source_package["files_sha256"][membership_name],
            "source_review_sheet_sha256": workflow.source_package["files_sha256"][f"{group}-review.md"],
            "membership_counts": dict(Counter(row["proposed_membership"] for row in members)),
            "source_record_count": len(members), "included_evidence_count": len(events),
            "timeline": bundle["timeline"], "hosts_observed": sorted(hosts),
            "redacted_field_count": redacted,
            "privacy_disposition": ("S07 sensitive command/detail/user fields redacted in the private development export; source-level privacy clearance still unknown."
                                    if group == "S07" else
                                    "Private development export checked for field-level redaction; source-level privacy clearance unknown."),
            "lineage_component": "PDS01_ALL_TRAIN_DESIGNATED",
            "possible_shared_lineage": bundle["possible_shared_lineage"],
            "missing_telemetry": bundle["missing_telemetry"],
            "supporting_evidence_ids": [item["evidence_ids"][0] for item in local_pairs],
            "reviewed_pair_count": len(local_pairs),
            "reviewed_fact_count": len(local_facts),
            "reason_code": "RIGHTS_TENANT_BOUNDARY_REVIEW_OPEN",
            "technical_rationale": reason,
            "unresolved_limitations": [
                "Contributed-payload rights and applicable file notices unverified",
                "Tenant/triage and source-specific incident boundary unreviewed",
                "Upstream original run ID unknown",
                "No production D-020 authorization or REAL evidence identities",
                *(["S01/S02 may share original lineage"] if group in {"S01", "S02"} else []),
            ],
            "source_sha256_verification": "PRIOR_AUDITED_EXACT_BYTE_REPLAY; NO_NEW_RAW_READ",
            "method": METHOD,
        })
    if (len(scenario_rows) != 10 or len(pair_rows) != 50 or len(fact_rows) != 20
            or total_source_rows != 231408 or len(seen_ids) != 162320):
        raise ValueError("automated_review_denominator_changed")
    return {
        "version": VERSION, "method": METHOD,
        "method_information": "Deterministic source-locator, field-equality, IP-class and event-semantic rules; no LLM model or human judgment generated these batch labels.",
        "review_actor": "CODEX_AUTOMATED_RULE_REVIEW",
        "annotation_source": "AI_REVIEWED_DEV", "gold_status": "NOT_GOLD",
        "source_audit_sequence": sequence, "source_audit_head_sha256": source_head,
        "input_sha256": {
            "source_review_package": SOURCE_PACKAGE_SHA256,
            "candidate_boundary_package": BOUNDARY_PACKAGE_SHA256,
            "selected_pair_fact_package": PAIR_PACKAGE_SHA256,
            "provisional_dataset_manifest": PROVISIONAL_MANIFEST_SHA256,
            "boundary_rules": _sha(rule_bytes),
        },
        "counts": {
            "development_bundles": len(scenario_rows),
            "source_records_reconstructed": total_source_rows,
            "included_evidence_events": len(seen_ids),
            "sources_ai_reviewed": len(scenario_rows),
            "pairs_ai_reviewed": len(pair_rows),
            "facts_ai_reviewed": len(fact_rows),
            "ai_reviewed_development_pilots_accepted": sum(
                row["ai_reviewed_development_pilot_accepted"] for row in scenario_rows),
            "formal_research_incidents_accepted": 0,
        },
        "pair_label_counts": dict(Counter(row["reviewed_label"] for row in pair_rows)),
        "source_decision_counts": dict(Counter(row["decision"] for row in scenario_rows)),
        "fact_decision_counts": dict(Counter(row["decision"] for row in fact_rows)),
        "sources": scenario_rows, "pairs": pair_rows, "facts": fact_rows,
    }
