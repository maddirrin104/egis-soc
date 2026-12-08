"""Post-owner-review PDS-01 v3 allocation, scoped bundles and acceptance.

This module cannot create a human decision. It consumes a separately hashed,
completed owner response and its custody receipt, then uses the guarded intake
and v3 ledger. All outputs remain private and development-only.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.governance.integrity import canonical_bytes
from egis_soc.pds01.pds01_owner_response import validate_combined_owner_response
from egis_soc.pds01.pds01_review_workflow import (
    BOUNDARY_PACKAGE_SHA256, OWNER_ID, PAIR_PACKAGE_SHA256,
    PRIVATE_ROOT, PROVISIONAL_ROOT, REVIEW_ROOT, ReviewWorkflow, _checked,
    _sha, _write_new,
)
from egis_soc.pds01.pds01_v3_ledger import (
    Pds01V3Ledger, iter_authorized_v3_batches, verify_v3_owner_grant,
)
from egis_soc.sources.public_dev_intake import PublicDevIntake
from egis_soc.sources.public_pilot_intake import _assert_no_links
from egis_soc.schemas import ClaimEvidencePair


LEDGER_ROOT = PRIVATE_ROOT / "v3-reviewed-ledger"
LEDGER_PINS = PRIVATE_ROOT / "v3-reviewed-ledger-pins"
ACCEPTED_ROOT = PRIVATE_ROOT / "reviewed-development-v1"


def _verify_activation_chain(store: PublicDevIntake, receipt: dict[str, object]) -> str:
    """Check the response's activation head and any subsequent v3 reads."""
    status = store.metadata_status()
    pins = sorted(store.local_backup_root.glob("pds01-local-seq*.json"))
    if not pins or store.verify_external_pin(pins[-1]) != status["head_sha256"]:
        raise PermissionError("unverified_current_source_head")
    sequence = receipt["activation_sequence"]
    heads = sorted(store.heads.iterdir())
    if (type(sequence) is not int or sequence < 75 or sequence > len(heads)
            or heads[sequence - 1].read_bytes()
            != (receipt["activation_head_sha256"] + "\n").encode("ascii")):
        raise PermissionError("activation_head_not_in_current_chain")
    for audit in sorted(store.audit.iterdir()):
        if int(audit.name[:6]) > sequence:
            if json.loads(audit.read_bytes())["action"] != "v3_replay_read":
                raise PermissionError("unrelated_source_action_since_owner_review")
    return status["head_sha256"]


def _latest_local_pin(store: PublicDevIntake) -> Path:
    pins = sorted(store.local_backup_root.glob("pds01-local-seq*.json"))
    if not pins:
        raise PermissionError("source_head_pin_missing")
    store.verify_external_pin(pins[-1])
    return pins[-1]


def _read_and_pin(store: PublicDevIntake, key: str, grant: object,
                  workspace: Path) -> bytes:
    raw, head = store.read_authorized_v3_artifact(
        key, external_pin_path=_latest_local_pin(store), grant=grant)
    store.pin_current_head(observed_head_sha256=head)
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
         str(workspace / "scripts/w2_public_dev_owner_pin.ps1")],
        capture_output=True, text=True, check=False)
    if result.returncode or "PDS01_LOCAL_BACKUP=CREATED" not in result.stdout:
        raise RuntimeError("reviewed_replay_local_pin_failed:" + result.stderr.strip()[:200])
    _latest_local_pin(store)
    return raw


def _ledger_head(ledger: Pds01V3Ledger) -> str | None:
    pins = sorted(LEDGER_PINS.glob("*.pin.json"))
    if not pins:
        if ledger.verify_head(None) != 0:
            raise PermissionError("unpreserved_existing_ledger_head")
        return None
    last = pins[-1]
    return ledger.verify_owner_pin(
        pin_path=last, trusted_pin_sha256=_sha(last.read_bytes()))


def _pin_ledger(ledger: Pds01V3Ledger, head: str | None) -> None:
    ledger.pin_current_head(head_sha256=head, pin_root=LEDGER_PINS)


def _jsonl(rows: list[dict[str, object]]) -> bytes:
    return b"".join(canonical_bytes(row) + b"\n" for row in rows)


def _pilot_admitted(pair_count: int, fact_count: int) -> bool:
    """The approved D-028 development gate, identical for v1 and v2."""
    return pair_count == 5 and fact_count == 2


def run_reviewed_acceptance(workspace: Path, *, response_path: Path,
                            response_sha256: str, receipt_path: Path,
                            receipt_sha256: str) -> dict[str, object]:
    """Allocate only sources already approved by an actual owner response."""
    workflow = ReviewWorkflow(workspace)
    if (response_path.parent.resolve() != workflow.completed_root.resolve()
            or receipt_path.parent.resolve() != workflow.completed_root.resolve()
            or not response_path.name.startswith("owner-response-")
            or receipt_path.name != response_path.name.removesuffix(".json") + ".receipt.json"):
        raise PermissionError("response_not_from_protected_review_workflow")
    response_raw = _checked(response_path, response_sha256)
    response_version = json.loads(response_raw).get("version")
    if response_version == "pds01-combined-owner-response-2":
        workflow = ReviewWorkflow(workspace, fixed_population_version="v2")
    elif response_version != "pds01-combined-owner-response-1":
        raise PermissionError("unapproved_owner_response_version")
    receipt_raw = _checked(receipt_path, receipt_sha256)
    receipt = json.loads(receipt_raw)
    if (set(receipt) != {"version", "response_sha256", "review_sequence",
                         "review_head_sha256", "activation_sequence",
                         "activation_head_sha256", "completed_at_utc"}
            or receipt["version"] != "pds01-owner-response-custody-receipt-1"
            or receipt["response_sha256"] != response_sha256
            or receipt["review_sequence"] != workflow.template["source_audit_sequence"]
            or receipt["review_head_sha256"]
            != workflow.template["source_audit_head_sha256"]):
        raise PermissionError("response_custody_receipt_invalid")
    response = json.loads(response_raw)
    if response["completed_at_utc"] != receipt["completed_at_utc"]:
        raise PermissionError("response_completion_time_changed")
    store = PublicDevIntake(workspace)
    _verify_activation_chain(store, receipt)
    membership = {group: _checked(
        REVIEW_ROOT / "owner-batch-seq000075-v1" / f"{group}-membership.tsv",
        workflow.source_package["files_sha256"][f"{group}-membership.tsv"])
        for group in workflow.sources}
    result = validate_combined_owner_response(
        response_raw, trusted_response_sha256=response_sha256,
        template_raw=workflow.template_raw,
        trusted_template_sha256=_sha(workflow.template_raw),
        current_custody_head_sha256=receipt["activation_head_sha256"],
        verified_review_head_sha256=receipt["review_head_sha256"],
        private_root=PRIVATE_ROOT,
        source_artifacts=store.manifest,
        candidate_boundary_sha256=workflow.boundary_package["candidate_manifest_sha256"],
        membership_bytes_by_group=membership)
    report = {
        "version": "pds01-reviewed-development-acceptance-1",
        "owner_response_sha256": response_sha256,
        "source_review_head_sha256": receipt["review_head_sha256"],
        "activation_head_sha256": receipt["activation_head_sha256"],
        "approved_source_count": len(result.approved_sources),
        "valid_w1_bundle_count": 0,
        "accepted_dev_pilot_count": 0,
        "original_m1_accepted_count": 0,
        "human_labeled_pair_count": result.approved_pair_count,
        "human_reviewed_accepted_fact_count": result.approved_fact_count,
        "scenario_results": [],
    }
    if workflow.fixed_population_version == "v2":
        report["fixed_population_version"] = "v2"
        report["fixed_population_manifest_sha256"] = workflow.template[
            "fixed_population_manifest_sha256"]
        report["supported_observable_critical_fact_count"] = 0
    if not result.approved_sources:
        return report
    for directory in (LEDGER_ROOT, LEDGER_ROOT / "events", LEDGER_PINS,
                      ACCEPTED_ROOT):
        _assert_no_links(directory)
        directory.mkdir(exist_ok=True)
    store.custody_check(workspace)
    ledger = Pds01V3Ledger(LEDGER_ROOT)
    head = _ledger_head(ledger)
    source_rows = {row["scenario"]: row for row in response["source_decisions"]}
    pair_rows = {row["pair_id"]: row for row in workflow.pair_rows}
    fact_rows = {row["fact_id"]: row for row in workflow.fact_rows}
    pair_decisions = {row["pair_id"]: row for row in response["pair_decisions"]}
    fact_decisions = {row["fact_id"]: row for row in response["critical_fact_decisions"]}
    for group in result.approved_sources:
        output = ACCEPTED_ROOT / group
        if output.exists():
            raise FileExistsError("reviewed_scenario_output_already_exists")
        source = source_rows[group]
        real_ids_by_ref: dict[str, str] = {}
        provisional_by_locator: dict[tuple[str, int], str] = {}
        for line in (PROVISIONAL_ROOT / group / "events.jsonl").open("rb"):
            event = json.loads(line)
            provisional_by_locator[(event["source_key"], event["ordinal"])] = event["source_ref"]
        bundles = []
        for artifact in source["artifacts"]:
            key = artifact["artifact_key"]
            if key not in result.derived_grants:
                continue  # verified duplicate-only S06 side file
            grant_raw = result.derived_grants[key]
            grant = verify_v3_owner_grant(
                grant_raw, trusted_sha256=_sha(grant_raw), private_root=PRIVATE_ROOT,
                expected_candidate_id=group, expected_artifact_key=key,
                expected_artifact_path=artifact["artifact_path"],
                expected_artifact_sha256=artifact["artifact_sha256"],
                expected_boundary_manifest_sha256=artifact["candidate_boundary_manifest_sha256"],
                expected_membership_manifest_sha256=source["membership_manifest_sha256"],
                expected_reviewed_member_count=artifact["proposed_included_record_count"],
                expected_source_review_package_sha256=response["source_review_package_sha256"],
                expected_owner_response_sha256=response_sha256,
                verified_custody_head_sha256=receipt["activation_head_sha256"])
            boundary = _checked(
                REVIEW_ROOT / "technical-preflight-seq000075-v1" / f"{key}.boundary.json",
                artifact["candidate_boundary_manifest_sha256"])
            raw = _read_and_pin(store, key, grant, workspace)
            expected_ids: list[str] = []
            for batch in iter_authorized_v3_batches(
                    raw, boundary, membership[group], grant=grant, batch_size=5000):
                for item in batch:
                    ref = provisional_by_locator.get((key, item.source_payload["ordinal"]))
                    if ref is None or ref in real_ids_by_ref:
                        raise PermissionError("reviewed_event_not_in_provisional_membership")
                    real_ids_by_ref[ref] = item.evidence_id
                    expected_ids.append(item.evidence_id)
                previous_head = head
                head, _ = ledger.allocate_batch(
                    batch, grant=grant, trusted_head_sha256=head,
                    boundary_manifest_sha256=grant.boundary_manifest_sha256,
                    membership_manifest_sha256=grant.membership_manifest_sha256,
                    actor_id=OWNER_ID, at_utc=datetime.now(timezone.utc))
                if head != previous_head:
                    _pin_ledger(ledger, head)
            if len(expected_ids) != grant.reviewed_member_count or head is None:
                raise PermissionError("reviewed_identity_count_mismatch")
            bundle = ledger.build_bundle(
                trusted_head_sha256=head, grant=grant,
                expected_evidence_ids=tuple(expected_ids))
            bundles.append(bundle)
        if len(bundles) != 1:
            raise PermissionError("unexpected_multi_artifact_incident_scope")
        bundle = bundles[0]
        if len(real_ids_by_ref) != len(bundle.evidence_ids):
            raise PermissionError("reviewed_evidence_reference_incomplete")
        linked_pairs: list[dict[str, object]] = []
        for pair_id, decision in pair_decisions.items():
            if decision["scenario"] != group or decision["decision"] not in {"ACCEPT", "CORRECT"}:
                continue
            proposal = pair_rows[pair_id]
            real_id = real_ids_by_ref[decision["fixed_source_ref"]]
            pair = ClaimEvidencePair(
                pair_id=pair_id, incident_id=bundle.incident_id,
                tenant_id=bundle.tenant_id, claim=proposal["claim"],
                evidence_ids=(real_id,), claim_type="source_grounded_diagnostic",
                label=decision["human_label"],
                annotation_source="human_reviewed_development_only",
                claim_source="pds01_source_candidate")
            bundle.check_scope(pair)
            linked_pairs.append(pair.model_dump(mode="json") | {
                "reviewed_at_utc": decision["reviewed_at_utc"],
                "review_rationale": decision["rationale"],
                "evaluation_gold": False})
        linked_facts: list[dict[str, object]] = []
        for fact_id, decision in fact_decisions.items():
            if decision["scenario"] != group or decision["decision"] not in {"ACCEPT", "CORRECT"}:
                continue
            real_id = real_ids_by_ref[decision["fixed_source_ref"]]
            if real_id not in bundle.evidence_ids:
                raise PermissionError("critical_fact_outside_incident")
            reviewed_fact = {
                "fact_id": fact_id, "incident_id": bundle.incident_id,
                "tenant_id": bundle.tenant_id,
                "statement": fact_rows[fact_id]["candidate_fact"],
                "evidence_ids": [real_id],
                "criticality": decision["criticality"],
                "observability": decision["observability"],
                "reviewed_at_utc": decision["reviewed_at_utc"],
                "review_rationale": decision["rationale"],
                "annotation_source": "human_reviewed_development_only",
                "evaluation_gold": False,
            }
            if workflow.fixed_population_version == "v2":
                reviewed_fact["support_status"] = decision["support_status"]
                reviewed_fact["origin_source_first_id"] = decision[
                    "origin_source_first_id"]
            linked_facts.append(reviewed_fact)
        eligible_count = sum(
            fact["criticality"] in {"high", "medium"}
            and fact["observability"] == "observable"
            and fact_decisions[fact["fact_id"]].get("support_status") == "supported"
            for fact in linked_facts)
        if workflow.fixed_population_version == "v2":
            report["supported_observable_critical_fact_count"] += eligible_count
        output.mkdir()
        _write_new(output / "incident-bundle.json",
                   canonical_bytes(bundle.model_dump(mode="json")))
        _write_new(output / "reviewed-pairs.jsonl", _jsonl(linked_pairs))
        _write_new(output / "reviewed-facts.jsonl", _jsonl(linked_facts))
        accepted = _pilot_admitted(len(linked_pairs), len(linked_facts))
        scenario_result = {
            "scenario": group, "incident_id": bundle.incident_id,
            "evidence_count": len(bundle.evidence_ids),
            "human_labeled_pairs": len(linked_pairs),
            "reviewed_accepted_facts": len(linked_facts),
            "accepted_dev_pilot": accepted,
            "ledger_head_sha256": head,
        }
        if workflow.fixed_population_version == "v2":
            scenario_result["supported_observable_critical_facts"] = eligible_count
        report["scenario_results"].append(scenario_result)
        report["valid_w1_bundle_count"] += 1
        report["accepted_dev_pilot_count"] += int(accepted)
    return report
