"""W2-05 synthetic pilot readiness and counts; never approves a real pilot.

W2-04 owns evidence/scope replay and W2-09 owns lineage and proposed partition
checks. This adapter reports their current results without reading annotation
gold, raw O5 artifacts, or sealed evaluation material.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal, Mapping

from egis_soc.evidence.annotation_store import (
    AnnotationGrant, AnnotationStore, incident_snapshot_sha256,
    source_manifest_set_sha256,
)
from egis_soc.governance.development_lineage import DevelopmentLineageAudit, SyntheticPilotLineage
from egis_soc.evidence.incident_scope import (
    IncidentScopeError, ScopeReviewedCandidate, SyntheticIncidentScopeValidator,
    UnverifiedIncidentCandidate, ValidatedSyntheticIncident,
)
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.o5_binding import _manifest_head
from egis_soc.schemas import IncidentBundle
from egis_soc.sources.source_authorization import verify_source_authorization
from egis_soc.source_registry import SourceRecord


GateState = Literal["passed", "failed", "pending", "not_checked"]
PilotStatus = Literal[
    "structurally_invalid", "pending_human_review", "pending_source_authorization",
    "rejected", "synthetic_technical_passed",
]
GATES = (
    "incident_metadata", "boundary_review_assertion", "timeline",
    "alert_references", "evidence_membership", "stable_evidence_identity",
    "source_provenance", "raw_snapshot_integrity", "incident_tenant_scope",
    "source_authorization", "collection_run_template_lineage",
    "duplicate_original_incident", "partition_and_b_isolation",
    "independent_human_approval", "gold_separation",
)
_SCOPE_GATE = {
    "invalid_incident_identity": "incident_metadata",
    "environment_restricted": "partition_and_b_isolation",
    "invalid_incident_window": "timeline",
    "event_outside_window": "timeline",
    "timeline_not_chronological": "timeline",
    "invalid_alert_references": "alert_references",
    "unverifiable_alert_references": "alert_references",
    "invalid_evidence_references": "evidence_membership",
    "invalid_evidence_id": "stable_evidence_identity",
    "duplicate_evidence_reference": "evidence_membership",
    "unknown_evidence_id": "evidence_membership",
    "quarantined_evidence": "evidence_membership",
    "tenant_scope_mismatch": "incident_tenant_scope",
    "incident_scope_mismatch": "incident_tenant_scope",
    "evidence_scope_mismatch": "incident_tenant_scope",
    "source_lineage_mismatch": "source_provenance",
    "source_collection_conflict": "collection_run_template_lineage",
    "source_authorization_missing": "source_authorization",
    "source_restricted": "source_authorization",
    "source_access_missing": "source_authorization",
    "source_manifest_invalid": "source_provenance",
    "source_manifest_changed": "source_provenance",
    "source_unknown": "source_provenance",
    "reviewed_incident_changed": "source_provenance",
    "accepted_snapshot_corrupt": "raw_snapshot_integrity",
}


@dataclass(frozen=True, slots=True)
class GateOutcome:
    requirement: str
    state: GateState
    reason_code: str | None = None


@dataclass(frozen=True, slots=True)
class EvidenceReference:
    evidence_id: str
    raw_snapshot_ref: str
    raw_sha256: str


@dataclass(frozen=True, slots=True)
class PilotValidation:
    incident_id: str
    status: PilotStatus
    structurally_valid: bool
    synthetic_technical_passed: bool
    fully_qualifying_real_pilot: Literal[False]
    requirements: tuple[GateOutcome, ...]
    reason_codes: tuple[str, ...]
    evidence_references: tuple[EvidenceReference, ...]
    lineage_component_ref: str | None
    proposed_partition: str | None
    source_authorization_status: str

    def gate(self, name: str) -> GateOutcome:
        return next(item for item in self.requirements if item.requirement == name)


@dataclass(frozen=True, slots=True)
class PilotCounts:
    metadata_candidate_count: int
    acquired_artifact_count: int
    canonical_accepted_event_count: int
    candidate_incident_count: int
    structurally_valid_bundle_count: int
    synthetic_technical_passed_bundle_count: int
    human_approved_qualifying_pilot_count: Literal[0]
    distinct_original_incident_count: int
    distinct_lineage_component_count: int
    completed_critical_fact_annotation_count: int
    completed_sci_annotation_count: int
    annotation_count_status: Literal[
        "not_inspected_separate_store", "synthetic_task_approvals_verified"]
    w2_05_milestone_count: Literal[0]
    w2_05_minimum_target: Literal[10]
    w2_05_remaining_to_minimum: Literal[10]
    synthetic_scenario_family_count: int


@dataclass(frozen=True, slots=True)
class PilotDatasetReport:
    validations: tuple[PilotValidation, ...]
    counts: PilotCounts
    manifest: dict[str, object]
    manifest_sha256: str
    manifest_path: Path | None


@dataclass(frozen=True, slots=True)
class AnnotationAuditInput:
    """Restricted W2-06 task-status access; no gold or label read is returned."""

    store: AnnotationStore
    task_grants: Mapping[str, AnnotationGrant]


def _gate_map() -> dict[str, GateOutcome]:
    return {name: GateOutcome(name, "not_checked") for name in GATES}


def _finish(incident_id: str, gates: dict[str, GateOutcome], *, status: PilotStatus,
            structurally_valid: bool, technical: bool = False,
            reasons: tuple[str, ...] = (), refs: tuple[EvidenceReference, ...] = (),
            component: str | None = None, partition: str | None = None,
            authorization: str = "unverified") -> PilotValidation:
    return PilotValidation(
        incident_id, status, structurally_valid, technical, False,
        tuple(gates[name] for name in GATES), tuple(sorted(set(reasons))), refs,
        component, partition, authorization,
    )


def _scope_failure_gate(code: str) -> str:
    if code.startswith("accepted_authorization"):
        return "source_authorization"
    if code.startswith("accepted_source_or_snapshot") or code.startswith("store_snapshot"):
        return "raw_snapshot_integrity"
    if code.startswith("accepted_identity") or code.startswith("accepted_replay"):
        return "stable_evidence_identity"
    if code.startswith("accepted_") or code.startswith("store_"):
        return "source_provenance"
    return _SCOPE_GATE.get(code, "evidence_membership")


def _authorization_status(pilot: SyntheticPilotLineage) -> str:
    if not pilot.source_access or any(not access.trusted_authorization_sha256
           for access in pilot.source_access.values()):
        return "missing"
    try:
        for candidate_id, access in pilot.source_access.items():
            registry = _manifest_head(access.private_root)
            if registry.sha256 != access.manifest_sha256:
                return "rejected_or_revoked"
            verify_source_authorization(
                registry, candidate_id, required_use="a_development_export",
                private_root=access.private_root, raw_root=access.raw_root,
                trusted_head_sha256=access.trusted_authorization_sha256,
            )
    except (PermissionError, ValueError, OSError, KeyError, TypeError):
        return "rejected_or_revoked"
    return "current_synthetic"


def validate_synthetic_pilot(
    pilot: SyntheticPilotLineage, audit: DevelopmentLineageAudit, *,
    duplicate_original: bool = False, duplicate_incident: bool = False,
) -> PilotValidation:
    """Recheck a submitted synthetic bundle and its existing W2-09 audit."""
    if not isinstance(pilot, SyntheticPilotLineage) or not isinstance(audit, DevelopmentLineageAudit):
        raise TypeError("W2-09 synthetic pilot and audit are required")
    gates = _gate_map()
    if (not isinstance(pilot.validated, ValidatedSyntheticIncident)
            or not isinstance(pilot.validated.bundle, IncidentBundle)):
        gates["incident_metadata"] = GateOutcome("incident_metadata", "failed", "invalid_bundle_schema")
        return _finish("<invalid>", gates, status="structurally_invalid",
                       structurally_valid=False, reasons=("invalid_bundle_schema",))
    bundle = pilot.validated.bundle
    incident_id = bundle.incident_id if isinstance(bundle.incident_id, str) else "<invalid>"
    try:
        IncidentBundle.model_validate(bundle.model_dump())
    except (AttributeError, TypeError, ValueError):
        gates["incident_metadata"] = GateOutcome("incident_metadata", "failed", "invalid_bundle_schema")
        return _finish(incident_id, gates, status="structurally_invalid",
                       structurally_valid=False, reasons=("invalid_bundle_schema",))
    gates["incident_metadata"] = GateOutcome("incident_metadata", "passed")
    gates["gold_separation"] = GateOutcome("gold_separation", "passed")
    gates["independent_human_approval"] = GateOutcome(
        "independent_human_approval", "pending", "synthetic_review_is_not_human_approval")
    validated = pilot.validated
    if validated.review is None:
        gates["boundary_review_assertion"] = GateOutcome(
            "boundary_review_assertion", "pending", "scope_review_required")
        return _finish(incident_id, gates, status="pending_human_review",
                       structurally_valid=True, reasons=("scope_review_required",))
    try:
        candidate = UnverifiedIncidentCandidate(
            bundle.incident_id, bundle.tenant_id, bundle.environment_id,
            bundle.source_dataset, bundle.scenario_family, bundle.alert_ids,
            bundle.evidence_ids, validated.start_utc, validated.end_utc,
        )
        rechecked = SyntheticIncidentScopeValidator(audit.store).validate(
            ScopeReviewedCandidate(candidate, validated.review),
            source_access=pilot.source_access,
        )
        if rechecked != validated:
            raise IncidentScopeError("reviewed_incident_changed")
    except IncidentScopeError as exc:
        code = exc.reason_code
        authorization = _authorization_status(pilot)
        gate = ("source_authorization" if authorization == "rejected_or_revoked"
                else _scope_failure_gate(code))
        reason = "source_authorization_denied" if authorization == "rejected_or_revoked" else code
        gates[gate] = GateOutcome(gate, "failed", reason)
        status: PilotStatus = ("pending_source_authorization"
                               if code == "source_authorization_missing" else
                               "pending_human_review" if code in (
                                   "scope_review_required", "invalid_scope_review") else "rejected")
        return _finish(incident_id, gates, status=status, structurally_valid=True,
                       reasons=(reason,), authorization=authorization)
    except (PermissionError, ValueError, TypeError, OSError):
        gates["evidence_membership"] = GateOutcome(
            "evidence_membership", "failed", "scope_replay_invalid")
        return _finish(incident_id, gates, status="rejected", structurally_valid=True,
                       reasons=("scope_replay_invalid",))
    for name in (
        "boundary_review_assertion", "timeline", "alert_references",
        "evidence_membership", "stable_evidence_identity", "source_provenance",
        "raw_snapshot_integrity", "incident_tenant_scope", "source_authorization",
    ):
        gates[name] = GateOutcome(name, "passed")
    gates["boundary_review_assertion"] = GateOutcome(
        "boundary_review_assertion", "passed", "synthetic_assertion_only")
    if not bundle.alert_ids:
        gates["alert_references"] = GateOutcome(
            "alert_references", "passed", "no_alert_reference_supplied")
    refs = tuple(EvidenceReference(
        event.evidence_id, event.provenance.raw_message_ref, event.provenance.sha256,
    ) for event in rechecked.timeline)

    if duplicate_incident or duplicate_original:
        code = "duplicate_incident_identity" if duplicate_incident else "duplicate_original_incident"
        gates["duplicate_original_incident"] = GateOutcome(
            "duplicate_original_incident", "failed", code)
        return _finish(incident_id, gates, status="rejected", structurally_valid=True,
                       reasons=(code,), refs=refs, authorization="current_synthetic")
    gates["duplicate_original_incident"] = GateOutcome("duplicate_original_incident", "passed")
    if pilot not in audit.pilots:
        gates["collection_run_template_lineage"] = GateOutcome(
            "collection_run_template_lineage", "failed", "lineage_not_in_audit")
        return _finish(incident_id, gates, status="rejected", structurally_valid=True,
                       reasons=("lineage_not_in_audit",), refs=refs,
                       authorization="current_synthetic")
    try:
        audit._require_current_graph()
        audit_bytes = audit.audit_path.read_bytes()
        if hashlib.sha256(audit_bytes).hexdigest() != audit.audit_sha256:
            raise ValueError("audit receipt changed")
        receipt = json.loads(audit_bytes)
        if (receipt["lineage_graph_sha256"] != audit.lineage_graph_sha256
                or receipt["blocked_reasons"] != list(audit.blocked_reasons)
                or receipt["proposed_manifest_sha256"] != (
                    audit.proposed_manifest.sha256 if audit.proposed_manifest else None)):
            raise ValueError("lineage audit references changed")
        component = next(item for item in audit.graph.components()
                         if pilot.root.artifact_id in item.artifact_ids)
        partition = audit.split.state_for(component.component_id)
    except (PermissionError, ValueError, OSError, KeyError, StopIteration, TypeError):
        gates["collection_run_template_lineage"] = GateOutcome(
            "collection_run_template_lineage", "failed", "lineage_audit_invalid")
        return _finish(incident_id, gates, status="rejected", structurally_valid=True,
                       reasons=("lineage_audit_invalid",), refs=refs,
                       authorization="current_synthetic")
    if audit.blocked_reasons or audit.proposed_manifest is None:
        code = ("cross_partition_contamination" if any(
            reason in audit.blocked_reasons for reason in (
                "cross_partition_overlap", "previously_separate_lineage_merged",
                "prior_partition_changed")) else "lineage_overlap_unresolved")
        gates["partition_and_b_isolation"] = GateOutcome(
            "partition_and_b_isolation", "failed", code)
        return _finish(incident_id, gates, status="rejected", structurally_valid=True,
                       reasons=(code,), refs=refs, component=component.component_id,
                       partition=partition, authorization="current_synthetic")
    if component.missing_metadata or partition == "quarantine":
        gates["collection_run_template_lineage"] = GateOutcome(
            "collection_run_template_lineage", "pending", "lineage_quarantine")
        return _finish(incident_id, gates, status="pending_human_review",
                       structurally_valid=True, reasons=("lineage_quarantine",), refs=refs,
                       component=component.component_id, partition=partition,
                       authorization="current_synthetic")
    if partition not in ("train", "validation"):
        gates["partition_and_b_isolation"] = GateOutcome(
            "partition_and_b_isolation", "failed", "reserved_or_heldout_partition")
        return _finish(incident_id, gates, status="rejected", structurally_valid=True,
                       reasons=("reserved_or_heldout_partition",), refs=refs,
                       component=component.component_id, partition=partition,
                       authorization="current_synthetic")
    gates["collection_run_template_lineage"] = GateOutcome(
        "collection_run_template_lineage", "passed", "synthetic_keys_only")
    gates["partition_and_b_isolation"] = GateOutcome("partition_and_b_isolation", "passed")
    return _finish(incident_id, gates, status="synthetic_technical_passed",
                   structurally_valid=True, technical=True,
                   reasons=("human_approval_unavailable_for_synthetic",), refs=refs,
                   component=component.component_id, partition=partition,
                   authorization="current_synthetic")


def _synthetic_inventory(audit: DevelopmentLineageAudit) -> tuple[int, int, tuple[str, ...]]:
    """Count only current, byte-verified synthetic manifest entries."""
    records: dict[str, tuple[SourceRecord, Path, Path]] = {}
    manifest_hashes: set[str] = set()
    for pilot in audit.pilots:
        for access in pilot.source_access.values():
            registry = _manifest_head(access.private_root)
            if registry.sha256 != access.manifest_sha256:
                raise ValueError("source manifest changed during cohort counting")
            manifest_hashes.add(registry.sha256)
            for record in registry.records:
                if not record.candidate_id.startswith("SYN-"):
                    raise PermissionError("W2-05 synthetic inventory rejects real sources")
                prior = records.get(record.candidate_id)
                if prior is not None and prior[0] != record:
                    raise ValueError("source candidate has conflicting manifest records")
                records[record.candidate_id] = (record, access.private_root, access.raw_root)
    artifacts: set[tuple[str, str]] = set()
    for record, private_root, raw_root in records.values():
        if record.lifecycle == "acquired_verified":
            registry = _manifest_head(private_root)
            registry.verify_artifact(record.candidate_id, raw_root=raw_root,
                                     private_root=private_root)
            artifacts.add((record.artifact_reference, record.persisted_sha256))
    return len(records), len(artifacts), tuple(sorted(manifest_hashes))


def _annotation_counts(
    annotation: AnnotationAuditInput | None,
    audit: DevelopmentLineageAudit,
    passed: dict[str, tuple[PilotValidation, SyntheticPilotLineage]],
) -> tuple[int, int, Literal[
    "not_inspected_separate_store", "synthetic_task_approvals_verified"]]:
    if annotation is None:
        return 0, 0, "not_inspected_separate_store"
    if (not isinstance(annotation, AnnotationAuditInput)
            or not isinstance(annotation.store, AnnotationStore)
            or annotation.store.evidence_store is not audit.store):
        raise TypeError("W2-06 synthetic annotation store must share evidence custody")
    facts = pairs = 0
    for task_id, grant in sorted(annotation.task_grants.items()):
        if not isinstance(grant, AnnotationGrant) or grant.role != "custodian":
            raise PermissionError("cohort counts require a restricted custodian grant")
        task = annotation.store.read_task(task_id, grant=grant)
        entry = passed.get(task.incident_id)
        if entry is None:
            raise ValueError("annotation task has no technically valid pilot")
        result, pilot = entry
        if (task.tenant_id != pilot.validated.bundle.tenant_id
                or task.incident_evidence_ids != pilot.validated.bundle.evidence_ids
                or task.snapshot_sha256 != incident_snapshot_sha256(pilot.validated)
                or task.source_manifest_sha256 != source_manifest_set_sha256(pilot.source_access)
                or task.source_candidate_ids != pilot.validated.source_candidate_ids
                or task.partition != result.proposed_partition):
            raise ValueError("annotation task differs from the counted pilot snapshot")
        if annotation.store.status(task_id, grant=grant) == "approved":
            if task.kind == "fact":
                facts += 1
            else:
                pairs += 1
    return facts, pairs, "synthetic_task_approvals_verified"


def count_synthetic_pilot_dataset(
    audit: DevelopmentLineageAudit, *,
    submissions: tuple[SyntheticPilotLineage, ...] | None = None,
    recorded_at_utc: datetime, manifest_root: Path | None = None,
    annotation: AnnotationAuditInput | None = None,
) -> PilotDatasetReport:
    """Count W2-05 states; annotation is separate and real approval stays zero."""
    if not isinstance(audit, DevelopmentLineageAudit):
        raise TypeError("W2-09 synthetic audit is required")
    if (recorded_at_utc.tzinfo is None
            or recorded_at_utc.utcoffset() != timedelta(0)):
        raise ValueError("manifest time must be UTC")
    submitted = audit.pilots if submissions is None else submissions
    if type(submitted) is not tuple or any(
        not isinstance(pilot, SyntheticPilotLineage) for pilot in submitted
    ):
        raise TypeError("synthetic pilot submissions must be a tuple")
    originals = Counter(pilot.root.original_key for pilot in submitted
                        if pilot.root.original_key is not None)
    incident_ids = Counter(pilot.validated.bundle.incident_id for pilot in submitted)
    validations = tuple(validate_synthetic_pilot(
        pilot, audit, duplicate_original=originals[pilot.root.original_key] > 1
        if pilot.root.original_key is not None else False,
        duplicate_incident=incident_ids[pilot.validated.bundle.incident_id] > 1,
    ) for pilot in submitted)
    metadata_count, acquired_count, manifest_hashes = _synthetic_inventory(audit)
    structurally_valid = {item.incident_id for item in validations if item.structurally_valid}
    passed = {
        item.incident_id: (item, pilot)
        for item, pilot in zip(validations, submitted)
        if item.synthetic_technical_passed
    }
    verified_events = {
        ref.evidence_id for item in validations
        if item.gate("evidence_membership").state == "passed"
        for ref in item.evidence_references
    }
    fact_count, pair_count, annotation_status = _annotation_counts(annotation, audit, passed)
    counts = PilotCounts(
        metadata_count, acquired_count, len(verified_events), len(submitted),
        len(structurally_valid), len(passed), 0,
        len({pilot.root.original_key for _item, pilot in passed.values()}),
        len({item.lineage_component_ref for item, _pilot in passed.values()}),
        fact_count, pair_count, annotation_status, 0, 10, 10,
        len({pilot.validated.bundle.scenario_family for _item, pilot in passed.values()}),
    )
    summary = {
        "version": "synthetic-w2-05-cohort-v1",
        "recorded_at_utc": recorded_at_utc.isoformat(),
        "source_manifest_sha256s": list(manifest_hashes),
        "lineage_audit_sha256": audit.audit_sha256,
        "lineage_graph_sha256": audit.lineage_graph_sha256,
        "proposed_split_manifest_sha256": (
            audit.proposed_manifest.sha256 if audit.proposed_manifest else None),
        "counts": {name: getattr(counts, name) for name in counts.__dataclass_fields__},
        "status_counts": dict(sorted(Counter(item.status for item in validations).items())),
        "reason_counts": dict(sorted(Counter(
            reason for item in validations for reason in item.reason_codes).items())),
        "real_pilot_approved": False,
        "final_evaluation_frozen": False,
    }
    body = canonical_bytes(summary)
    digest = hashlib.sha256(body).hexdigest()
    path = None
    if manifest_root is not None:
        if manifest_root.is_symlink():
            raise ValueError("manifest root cannot be a symlink")
        manifest_root.mkdir(parents=True, exist_ok=True)
        path = manifest_root / f"w2-05-{recorded_at_utc:%Y%m%dT%H%M%S%fZ}-{digest}.json"
        try:
            with path.open("xb") as output:
                output.write(body)
                output.flush()
                os.fsync(output.fileno())
        except FileExistsError:
            if path.is_symlink() or path.read_bytes() != body:
                raise ValueError("existing cohort manifest differs") from None
    return PilotDatasetReport(validations, counts, summary, digest, path)
