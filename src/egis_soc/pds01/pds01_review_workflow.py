"""Local, append-only owner review of fixed PDS-01 development evidence.

Nothing in this module treats an AI proposal or an untouched item as a human
judgment. The source package and provisional dataset are read-only inputs.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from egis_soc.governance.integrity import canonical_bytes
from egis_soc.pds01.pds01_owner_response import validate_combined_owner_response
from egis_soc.pds01.pds01_fixed_population import (
    MANIFEST_SHA256 as FIXED_V2_MANIFEST_SHA256, activate_fixed_population,
)
from egis_soc.sources.public_dev_intake import PublicDevIntake
from egis_soc.sources.public_pilot_intake import _assert_no_links


REVIEW_ROOT = Path("D:/ml-for-cs/egis-w2-backup/pds01/review/source-grounded-v1")
PRIVATE_ROOT = Path("D:/ml-for-cs/egis-w2-backup/pds01")
PROVISIONAL_ROOT = PRIVATE_ROOT / "development-provisional-v1"
WORKFLOW_ROOT = PRIVATE_ROOT / "review/owner-workflow-v1"
SOURCE_PACKAGE_SHA256 = "51aeb24b560367cda8ac768e94fa543a686ece717d4b774e663c793604e5c367"
BOUNDARY_PACKAGE_SHA256 = "7e01da6c4eb4db420f285625edd1d0ee462d0e9c737f191e68855c2eeb0f6aa9"
PAIR_PACKAGE_SHA256 = "4abf3aa1a40950eea1f3a73d596e9f4fe3522763b9a4067c275d1f1edcb9d2c9"
COMPLETION_PACKAGE_SHA256 = "bd0dc0bdc4d8532011885a74b2b0964a19fc1c520909d8ec344d4d5949a0dc7f"
PROVISIONAL_MANIFEST_SHA256 = "e6fc191d4984458fdd936d73b9b44554e9652486cbc4f63a47ecc3eac37e1d65"
SOURCE_FIRST_MANIFEST_SHA256 = "9a43e77dfe7893f32c640d82005f5218bd163490695d4ab21cd057b120bc48cb"
ACTIVE_V2_TEMPLATE_SHA256 = "0d3d85409fc018ea110bbb5f38270ccaeec57cff4eb7f865e7ad9b3e532f7bb7"
ACTIVE_V2_TEMPLATE_MANIFEST_SHA256 = "965c260d364395533d5c3db463f13c659c4018c2c9f3604fd391417e379a407b"
OWNER_ID = "Minh An"
_SHA = re.compile(r"[0-9a-f]{64}\Z")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _checked(path: Path, expected: str) -> bytes:
    _assert_no_links(path)
    raw = path.read_bytes()
    if _sha(raw) != expected:
        raise ValueError(f"review_input_hash_mismatch:{path.name}")
    return raw


def _write_new(path: Path, raw: bytes) -> None:
    _assert_no_links(path)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def verify_review_head_ancestry(store: PublicDevIntake, *, sequence: int,
                                review_head: str) -> str:
    """Verify a pinned old review head within the current audited chain.

    Only the already authorized provisional inventory reads may intervene.
    This is metadata-only: it never opens a source payload.
    """
    status = store.metadata_status()
    pins = sorted(store.local_backup_root.glob("pds01-local-seq*.json"))
    if not pins or store.verify_external_pin(pins[-1]) != status["head_sha256"]:
        raise PermissionError("current_local_head_not_verified")
    heads = sorted(store.heads.iterdir())
    if (sequence < 1 or sequence > len(heads)
            or heads[sequence - 1].read_bytes() != (review_head + "\n").encode("ascii")):
        raise PermissionError("review_head_not_in_current_chain")
    for audit in sorted(store.audit.iterdir()):
        if int(audit.name[:6]) > sequence:
            action = json.loads(audit.read_bytes())["action"]
            if action != "xml_inventory_read":
                raise PermissionError("nonreview_action_since_source_snapshot")
    return status["head_sha256"]


class ReviewWorkflow:
    """One local writer, with immutable input pins and append-only actions."""

    def __init__(self, workspace: Path, *, root: Path = WORKFLOW_ROOT,
                 review_root: Path = REVIEW_ROOT,
                 provisional_root: Path = PROVISIONAL_ROOT,
                 private_root: Path = PRIVATE_ROOT,
                 fixed_population_version: str = "v1"):
        if fixed_population_version not in {"v1", "v2"}:
            raise ValueError("unknown_fixed_population_version")
        self.fixed_population_version = fixed_population_version
        self.workspace = workspace
        self.root = root
        self.review_root = review_root
        self.provisional_root = provisional_root
        self.private_root = private_root
        self.events_root = root / "events"
        self.rights_root = root / "rights"
        self.completed_root = root / "completed"
        for directory in (root, self.events_root, self.rights_root,
                          self.completed_root):
            _assert_no_links(directory)
            directory.mkdir(exist_ok=True)
        self.source_package = json.loads(_checked(
            review_root / "owner-batch-seq000075-v1/manifest.json",
            SOURCE_PACKAGE_SHA256))
        self.boundary_package = json.loads(_checked(
            review_root / "technical-preflight-seq000075-v1/manifest.json",
            BOUNDARY_PACKAGE_SHA256))
        self.pair_package = json.loads(_checked(
            review_root / "final-review-seq000075-v1/manifest.json",
            PAIR_PACKAGE_SHA256))
        completion = json.loads(_checked(
            review_root / "completion-review-seq000075-v1/manifest.json",
            COMPLETION_PACKAGE_SHA256))
        self.template_raw = _checked(
            review_root / "completion-review-seq000075-v1/owner-response-template.json",
            completion["output_sha256"]["owner-response-template.json"])
        self.template = json.loads(self.template_raw)
        if (self.template["source_audit_sequence"] != 75
                or self.template["source_audit_head_sha256"]
                != self.source_package["audit_head_sha256"]
                or len(self.template["source_decisions"]) != 10
                or len(self.template["pair_decisions"]) != 50
                or len(self.template["critical_fact_decisions"]) != 20):
            raise ValueError("review_template_scope_mismatch")
        _checked(provisional_root / "manifest.json", PROVISIONAL_MANIFEST_SHA256)
        final_dir = review_root / "final-review-seq000075-v1"
        self.pair_rows = list(csv.DictReader(io.StringIO(_checked(
            final_dir / "selected-50.tsv",
            self.pair_package["output_sha256"]["selected-50.tsv"]
        ).decode("utf-8-sig")), delimiter="\t"))
        self.fact_rows = list(csv.DictReader(io.StringIO(_checked(
            final_dir / "critical-facts-20.tsv",
            self.pair_package["output_sha256"]["critical-facts-20.tsv"]
        ).decode("utf-8-sig")), delimiter="\t"))
        self.sources = {row["scenario"]: row for row in self.template["source_decisions"]}
        self.pairs = {row["pair_id"]: row for row in self.template["pair_decisions"]}
        self.facts = {row["fact_id"]: row for row in self.template["critical_fact_decisions"]}
        if len(self.sources) != 10 or len(self.pairs) != 50 or len(self.facts) != 20:
            raise ValueError("duplicate_review_item")
        self.source_first_facts: dict[str, dict[str, object]] = {}
        # The final-blocker packet is built after this workflow. A fresh build
        # may initialize the original 10/50/20 workflow before that packet exists.
        source_first_root = private_root / "review/final-blockers-v1"
        if (source_first_root / "manifest.json").exists():
            source_first_manifest = json.loads(_checked(
                source_first_root / "manifest.json", SOURCE_FIRST_MANIFEST_SHA256))
            source_first_raw = _checked(
                source_first_root / "source_first_candidates.jsonl",
                source_first_manifest["output_sha256"]["source_first_candidates.jsonl"])
            source_first_rows = [json.loads(line) for line in source_first_raw.splitlines()]
            self.source_first_facts = {row["candidate_id"]: row for row in source_first_rows}
            if (len(source_first_rows) != 31 or len(self.source_first_facts) != 31
                    or any(row["scenario"] not in self.sources for row in source_first_rows)):
                raise ValueError("source_first_review_scope_mismatch")
        self.excluded_historical_facts: list[dict] = []
        if fixed_population_version == "v2":
            if len(self.source_first_facts) != 31:
                raise ValueError("source_first_population_required")
            self.template, self.template_raw, self.fact_rows, self.excluded_historical_facts = (
                activate_fixed_population(
                    private_root, review_root, self.template, self.fact_rows,
                    self.source_first_facts, self.source_package))
            for row in self.template["pair_decisions"]:
                row["evidence_viewed"] = None
            for row in self.template["critical_fact_decisions"]:
                row["evidence_viewed"] = None
            self.template_raw = canonical_bytes(self.template)
            active_root = private_root / "review/completion-review-v2-d034-seq000011"
            active_manifest = json.loads(_checked(
                active_root / "manifest.json", ACTIVE_V2_TEMPLATE_MANIFEST_SHA256))
            if (active_manifest["approved_population_manifest_sha256"]
                    != FIXED_V2_MANIFEST_SHA256
                    or active_manifest["template_sha256"] != ACTIVE_V2_TEMPLATE_SHA256
                    or _checked(active_root / "owner-response-template.json",
                                ACTIVE_V2_TEMPLATE_SHA256) != self.template_raw):
                raise ValueError("active_v2_template_binding_mismatch")
            self.facts = {row["fact_id"]: row for row in
                          self.template["critical_fact_decisions"]}
            if len(self.facts) != 20:
                raise ValueError("active_fact_population_incomplete")
        self._bootstrap = self._build_bootstrap()
        self.history = self._replay_actions()

    def _build_bootstrap(self) -> dict[str, object]:
        pair_refs = {row["source_ref"] for row in self.pair_rows}
        fact_refs = {row["fixed_source_ref"] for row in self.fact_rows}
        wanted = pair_refs | fact_refs
        evidence: dict[str, dict[str, object]] = {}
        scenarios: list[dict[str, object]] = []
        for group, source in self.sources.items():
            bundle = json.loads((self.provisional_root / group / "bundle.json").read_bytes())
            with (self.provisional_root / group / "events.jsonl").open("rb") as stream:
                for line in stream:
                    event = json.loads(line)
                    if event["source_ref"] in wanted:
                        evidence[event["source_ref"]] = event
            sheet_name = f"{group}-review.md"
            sheet = _checked(self.review_root / "owner-batch-seq000075-v1" /
                             sheet_name, self.source_package["files_sha256"][sheet_name])
            scenarios.append({
                "scenario": group, "source": source, "bundle": {
                    "timeline": bundle["timeline"], "entities": bundle["entities"],
                    "source_artifacts": bundle["source_artifacts"],
                    "missing_telemetry": bundle["missing_telemetry"],
                    "limitations": bundle["limitations"],
                    "evidence_count": len(bundle["evidence_ids"]),
                    "possible_shared_lineage": bundle["possible_shared_lineage"],
                }, "source_sheet": sheet.decode("utf-8"),
            })
        if set(evidence) != wanted:
            raise ValueError("selected_review_evidence_not_in_provisional_bundles")
        if self.fixed_population_version == "v2":
            for fact in self.template["critical_fact_decisions"]:
                event = evidence[fact["fixed_source_ref"]]
                if (event["evidence_id"] != fact["evidence_id"]
                        or event["raw_sha256"] != fact["raw_sha256"]
                        or event["incident_id"] !=
                        f"PDS01-DEV-{fact['scenario']}-v1"):
                    raise ValueError("active_fact_provisional_evidence_mismatch")
        return {
            "owner_id": OWNER_ID, "scenarios": scenarios,
            "fixed_population_version": self.fixed_population_version,
            "fixed_population_manifest_sha256": (
                FIXED_V2_MANIFEST_SHA256 if self.fixed_population_version == "v2"
                else None),
            "excluded_historical_facts": self.excluded_historical_facts,
            "pairs": [{**row, "evidence": evidence[row["source_ref"]]}
                      for row in self.pair_rows],
            "facts": [{**row, "evidence": evidence[row["fixed_source_ref"]]}
                      for row in self.fact_rows],
            "source_audit_snapshot": {
                "sequence": self.template["source_audit_sequence"],
                "head_sha256": self.template["source_audit_head_sha256"]},
        }

    def bootstrap(self) -> dict[str, object]:
        return self._bootstrap | {"state": self.state()}

    def _replay_actions(self) -> list[dict[str, object]]:
        history: list[dict[str, object]] = []
        previous: str | None = None
        for number, path in enumerate(sorted(self.events_root.iterdir()), 1):
            match = re.fullmatch(r"([0-9]{6})-([0-9a-f]{64})\.json", path.name)
            if match is None or not path.is_file() or path.is_symlink() or int(match[1]) != number:
                raise ValueError("unsafe_review_audit_file")
            raw = path.read_bytes()
            event = json.loads(raw)
            if (canonical_bytes(event) != raw or _sha(raw) != match[2]
                    or event.get("sequence") != number
                    or event.get("previous_sha256") != previous
                    or event.get("actor_id") != OWNER_ID
                    or event.get("kind") not in {"identity", "source", "pair", "fact",
                                                   "source_first_fact"}
                    or datetime.fromisoformat(event["recorded_at_utc"]).utcoffset()
                    != datetime.now(timezone.utc).utcoffset()):
                raise ValueError("review_audit_chain_invalid")
            history.append(event)
            previous = match[2]
        return history

    def _append(self, kind: str, item_id: str, action: str,
                values: dict[str, object]) -> dict[str, object]:
        previous = _sha(canonical_bytes(self.history[-1])) if self.history else None
        event = {
            "version": "pds01-owner-review-action-1",
            "sequence": len(self.history) + 1, "previous_sha256": previous,
            "actor_id": OWNER_ID, "recorded_at_utc": _utc_now(),
            "kind": kind, "item_id": item_id, "action": action,
            "values": values,
        }
        raw = canonical_bytes(event)
        digest = _sha(raw)
        _write_new(self.events_root / f"{len(self.history)+1:06d}-{digest}.json", raw)
        self.history.append(event)
        checkpoint = {"version": "pds01-owner-review-checkpoint-1",
                      "sequence": len(self.history), "head_sha256": digest,
                      "counts": self.state()["counts"]}
        temporary = self.root / f"checkpoint.{os.getpid()}.new"
        _write_new(temporary, canonical_bytes(checkpoint))
        os.replace(temporary, self.root / "checkpoint.json")
        return event

    def _latest(self) -> dict[str, dict[str, object]]:
        return {f"{event['kind']}:{event['item_id']}": event
                for event in self.history}

    def state(self) -> dict[str, object]:
        latest = self._latest()
        decisions = {key: {"action": event["action"],
                           "values": event["values"],
                           "recorded_at_utc": event["recorded_at_utc"]}
                     for key, event in latest.items() if not key.startswith("identity:")}
        counts = {
            "sources_decided": sum(f"source:{key}" in decisions for key in self.sources),
            "pairs_acted": sum(f"pair:{key}" in decisions for key in self.pairs),
            "facts_acted": sum(f"fact:{key}" in decisions for key in self.facts),
            "pairs_human_labeled": sum(
                item["action"] in {"ACCEPT", "CORRECT"}
                for key, item in decisions.items() if key.startswith("pair:")),
            "facts_human_reviewed": sum(
                item["action"] in {"ACCEPT", "CORRECT", "REJECT"}
                for key, item in decisions.items() if key.startswith("fact:")),
            "source_first_acted": sum(
                f"source_first_fact:{key}" in decisions for key in self.source_first_facts),
            "source_first_reviewed": sum(
                item["action"] in {"ACCEPT", "CORRECT", "REJECT"}
                for key, item in decisions.items()
                if key.startswith("source_first_fact:")),
        }
        return {"identity_confirmed": "identity:owner" in latest,
                "decisions": decisions, "counts": counts,
                "audit_sequence": len(self.history),
                "fixed_population_version": self.fixed_population_version,
                "fixed_population_manifest_sha256": (
                    FIXED_V2_MANIFEST_SHA256 if self.fixed_population_version == "v2"
                    else None)}

    def confirm_identity(self, name: str, acknowledgement: bool) -> dict[str, object]:
        if name != OWNER_ID or acknowledgement is not True:
            raise ValueError("actual_owner_identity_confirmation_required")
        return self._append("identity", "owner", "CONFIRM", {
            "entered_name": name, "explicit_acknowledgement": True})

    def record(self, kind: str, item_id: str, action: str,
               values: dict[str, object]) -> dict[str, object]:
        if not self.state()["identity_confirmed"]:
            raise PermissionError("owner_identity_not_confirmed")
        if type(values) is not dict or kind not in {
                "source", "pair", "fact", "source_first_fact"}:
            raise ValueError("invalid_review_action")
        catalog: dict[str, object] = {"source": self.sources, "pair": self.pairs,
                                      "fact": self.facts,
                                      "source_first_fact": self.source_first_facts}[kind]
        if item_id not in catalog or action not in {"ACCEPT", "CORRECT", "REJECT", "PENDING"}:
            raise ValueError("unknown_review_item_or_action")
        reason = values.get("rationale")
        if action != "PENDING" and (type(reason) is not str or not reason.strip()):
            raise ValueError("owner_reason_required")
        if kind == "source":
            if action in {"ACCEPT", "CORRECT", "REJECT", "PENDING"} and (
                    type(reason) is not str or not reason.strip()):
                raise ValueError("source_reason_required")
            if action == "ACCEPT":
                required = ("rights_basis", "notice_basis", "privacy_basis",
                            "tenant_id", "incident_id", "triage_anchor_source_ref",
                            "missing_telemetry_disposition", "lineage_overlap_disposition")
                if any(type(values.get(name)) is not str or not values[name].strip()
                       for name in required):
                    raise ValueError("source_specific_review_fields_missing")
                flags = ("boundary_confirmed", "membership_confirmed",
                         "rights_confirmed", "privacy_confirmed", "notices_confirmed")
                if any(values.get(name) is not True for name in flags):
                    raise ValueError("source_specific_review_acknowledgements_missing")
                if values["tenant_id"].strip().upper() == "UNKNOWN":
                    raise ValueError("tenant_id_still_unknown")
                for previous in self._latest().values():
                    if (previous["kind"] == "source" and previous["item_id"] != item_id
                            and previous["action"] == "ACCEPT"
                            and previous["values"].get("incident_id") == values["incident_id"]):
                        raise ValueError("incident_id_already_accepted_for_other_scenario")
                member_name = f"{item_id}-membership.tsv"
                membership = _checked(
                    self.review_root / "owner-batch-seq000075-v1" / member_name,
                    self.source_package["files_sha256"][member_name])
                rows = csv.DictReader(io.StringIO(membership.decode("utf-8-sig")),
                                      delimiter="\t")
                if not any(row["provisional_source_ref"]
                           == values["triage_anchor_source_ref"]
                           and row["proposed_membership"] == "PROPOSED_INCLUDE"
                           for row in rows):
                    raise ValueError("triage_anchor_outside_proposed_membership")
                if item_id in {"S01", "S02"} and values.get("shared_lineage_confirmed") is not True:
                    raise ValueError("s01_s02_shared_lineage_acknowledgement_required")
        elif kind == "source_first_fact":
            if action in {"ACCEPT", "CORRECT", "REJECT"}:
                if values.get("evidence_viewed") is not True:
                    raise ValueError("source_first_evidence_review_required")
                if action in {"ACCEPT", "CORRECT"}:
                    if (values.get("support_status") not in {
                            "supported", "contradicted", "insufficient"}
                            or values.get("criticality") not in {"low", "medium", "high"}
                            or values.get("observability") not in {
                                "observable", "partially observable", "not observable"}):
                        raise ValueError("source_first_fact_judgment_missing")
                    if (action == "CORRECT" and
                            (type(values.get("corrected_statement")) is not str
                             or not values["corrected_statement"].strip())):
                        raise ValueError("source_first_correction_missing")
            candidate = self.source_first_facts[item_id]
            values = {**values, "source_ref": candidate["source_ref"],
                      "evidence_id": candidate["evidence_id"],
                      "raw_sha256": candidate["raw_sha256"],
                      "review_mode": "solo_owner_development_only",
                      "gold_status": "NOT_GOLD"}
        else:
            if (self.fixed_population_version == "v2"
                    and action in {"ACCEPT", "CORRECT", "REJECT"}
                    and values.get("evidence_viewed") is not True):
                raise ValueError("actual_evidence_view_attestation_required")
            if action in {"ACCEPT", "CORRECT"}:
                scenario = catalog[item_id]["scenario"]
                source_action = self._latest().get(f"source:{scenario}")
                if source_action is None or source_action["action"] != "ACCEPT":
                    raise ValueError("source_must_be_approved_before_annotation")
                if (values.get("criticality") not in {"low", "medium", "high"}
                        or type(values.get("observability")) is not str
                        or not values["observability"].strip()
                        or values.get("evidence_viewed") is not True):
                    raise ValueError("annotation_review_fields_missing")
                if (self.fixed_population_version == "v2" and kind == "fact"
                        and values.get("support_status") != "supported"):
                    raise ValueError("active_fact_support_attestation_required")
                if kind == "pair" and values.get("human_label") not in {
                        "supported", "contradicted", "insufficient"}:
                    raise ValueError("human_sci_label_missing")
        return self._append(kind, item_id, action, values)

    def membership_page(self, group: str, *, offset: int = 0,
                        limit: int = 50, state: str = "") -> dict[str, object]:
        if group not in self.sources or not 0 <= offset <= 250000 or not 1 <= limit <= 100:
            raise ValueError("invalid_membership_query")
        name = f"{group}-membership.tsv"
        raw = _checked(self.review_root / "owner-batch-seq000075-v1" / name,
                       self.source_package["files_sha256"][name])
        rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter="\t")
        selected = (row for row in rows if not state or row["proposed_membership"] == state)
        results: list[dict[str, str]] = []
        total = 0
        for row in selected:
            if offset <= total < offset + limit:
                results.append(row)
            total += 1
        return {"total": total, "offset": offset, "rows": results,
                "sha256": self.source_package["files_sha256"][name]}

    def completed_response(self) -> dict[str, object] | None:
        files = sorted(path for path in self.completed_root.glob("owner-response-*.json")
                       if not path.name.endswith(".receipt.json"))
        if not files:
            return None
        last = files[-1]
        response_raw = last.read_bytes()
        receipt = last.with_name(last.name.removesuffix(".json") + ".receipt.json")
        if not receipt.is_file():
            raise ValueError("completed_response_receipt_missing")
        decisions = json.loads(response_raw)["source_decisions"]
        return {"path": str(last), "sha256": _sha(response_raw),
                "receipt_path": str(receipt),
                "receipt_sha256": _sha(receipt.read_bytes()),
                "approved_sources": [row["scenario"] for row in decisions
                                     if row["decision"] == "APPROVE_D020"]}

    def finalize(self, store: PublicDevIntake) -> dict[str, object]:
        state = self.state()
        if not state["identity_confirmed"] or state["counts"]["sources_decided"] != 10:
            raise ValueError("all_ten_source_actions_required")
        if (self.fixed_population_version == "v2"
                and (state["counts"]["pairs_human_labeled"] != 50
                     or state["counts"]["facts_human_reviewed"] != 20)):
            raise ValueError("active_population_owner_review_incomplete")
        if self.completed_response() is not None:
            raise FileExistsError("owner_response_already_completed")
        current_head = verify_review_head_ancestry(
            store, sequence=self.template["source_audit_sequence"],
            review_head=self.template["source_audit_head_sha256"])
        response = copy.deepcopy(self.template)
        response["owner_id"] = OWNER_ID
        response["completed_at_utc"] = _utc_now()
        latest = self._latest()
        for row in response["source_decisions"]:
            event = latest[f"source:{row['scenario']}"]
            action, values = event["action"], event["values"]
            row["reviewer_id"] = OWNER_ID
            row["reviewed_at_utc"] = event["recorded_at_utc"]
            row["rationale"] = values["rationale"]
            if action == "ACCEPT":
                evidence = {"version": "pds01-owner-rights-evidence-1",
                            "scenario": row["scenario"], "owner_id": OWNER_ID,
                            "reviewed_at_utc": event["recorded_at_utc"],
                            "artifacts": row["artifacts"],
                            "rights_basis": values["rights_basis"],
                            "notice_basis": values["notice_basis"],
                            "privacy_basis": values["privacy_basis"],
                            "local_development_only": True,
                            "no_raw_redistribution": True}
                rights_raw = canonical_bytes(evidence)
                rights_name = f"{row['scenario']}-{event['sequence']:06d}-{_sha(rights_raw)}.json"
                rights_path = self.rights_root / rights_name
                if rights_path.exists():
                    if rights_path.read_bytes() != rights_raw:
                        raise ValueError("existing_rights_evidence_changed")
                else:
                    _write_new(rights_path, rights_raw)
                row.update({
                    "decision": "APPROVE_D020", "boundary_action": "ACCEPT_PROPOSAL",
                    "membership_action": "ACCEPT_PROPOSAL",
                    "reviewed_start_utc": row["proposed_start_utc"],
                    "reviewed_end_utc": row["proposed_end_utc"],
                    "tenant_id": values["tenant_id"],
                    "incident_id": values["incident_id"],
                    "triage_anchor_source_ref": values["triage_anchor_source_ref"],
                    "missing_telemetry_disposition": values["missing_telemetry_disposition"],
                    "lineage_overlap_disposition": values["lineage_overlap_disposition"],
                    "rights_evidence_ref": f"review/owner-workflow-v1/rights/{rights_name}",
                    "rights_evidence_sha256": _sha(rights_raw),
                    "rights_status": "A_DEVELOPMENT_LOCAL_VERIFIED",
                    "privacy_status": "REVIEWED_LOCAL_ONLY",
                    "notices_status": "RETAINED",
                })
            else:
                row["decision"] = "REJECT" if action == "REJECT" else "PENDING"
                if action == "CORRECT":
                    row["boundary_action"] = "CORRECT"
                    row["membership_action"] = "CORRECT"
        accepted_incidents = [row["incident_id"] for row in response["source_decisions"]
                              if row["decision"] == "APPROVE_D020"]
        if len(accepted_incidents) != len(set(accepted_incidents)):
            raise ValueError("approved_incident_ids_must_be_unique")
        for kind, key, field in (("pair", "pair_id", "pair_decisions"),
                                 ("fact", "fact_id", "critical_fact_decisions")):
            for row in response[field]:
                event = latest.get(f"{kind}:{row[key]}")
                if event is None:
                    row["decision"] = "PENDING"  # untouched, not human-reviewed
                    continue
                action, values = event["action"], event["values"]
                row["decision"] = action
                row["reviewed_at_utc"] = event["recorded_at_utc"]
                row["rationale"] = values.get("rationale")
                if self.fixed_population_version == "v2":
                    row["evidence_viewed"] = values.get("evidence_viewed")
                if action in {"ACCEPT", "CORRECT"}:
                    row["criticality"] = values["criticality"]
                    row["observability"] = values["observability"]
                    if self.fixed_population_version == "v2" and kind == "fact":
                        row["support_status"] = values["support_status"]
                    if kind == "pair":
                        row["human_label"] = values["human_label"]
        raw = canonical_bytes(response)
        artifacts, groups = store.manifest, store.groups
        membership = {group: _checked(
            self.review_root / "owner-batch-seq000075-v1" / f"{group}-membership.tsv",
            self.source_package["files_sha256"][f"{group}-membership.tsv"])
            for group in self.sources}
        result = validate_combined_owner_response(
            raw, trusted_response_sha256=_sha(raw),
            template_raw=self.template_raw,
            trusted_template_sha256=_sha(self.template_raw),
            current_custody_head_sha256=current_head,
            verified_review_head_sha256=self.template["source_audit_head_sha256"],
            private_root=self.private_root,
            source_artifacts=artifacts,
            candidate_boundary_sha256=self.boundary_package["candidate_manifest_sha256"],
            membership_bytes_by_group=membership)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        output = self.completed_root / f"owner-response-{stamp}-{_sha(raw)}.json"
        receipt = {
            "version": "pds01-owner-response-custody-receipt-1",
            "response_sha256": _sha(raw),
            "review_sequence": self.template["source_audit_sequence"],
            "review_head_sha256": self.template["source_audit_head_sha256"],
            "activation_sequence": len(list(store.heads.iterdir())),
            "activation_head_sha256": current_head,
            "completed_at_utc": response["completed_at_utc"],
        }
        receipt_raw = canonical_bytes(receipt)
        receipt_path = self.completed_root / f"owner-response-{stamp}-{_sha(raw)}.receipt.json"
        _write_new(receipt_path, receipt_raw)
        _write_new(output, raw)
        return {"response_path": str(output), "response_sha256": _sha(raw),
                "receipt_path": str(receipt_path), "receipt_sha256": _sha(receipt_raw),
                "approved_sources": list(result.approved_sources),
                "pending_sources": list(result.pending_sources),
                "rejected_sources": list(result.rejected_sources),
                "human_labeled_pairs": result.approved_pair_count,
                "reviewed_accepted_facts": result.approved_fact_count,
                "custody_head_sha256": current_head}
