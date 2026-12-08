"""W2-04 read-only resolution of previously accepted D-021 evidence.

This module validates a supplied, already-triaged incident against an owner-
reviewed scope sidecar. It cannot allocate evidence, infer an incident from a
catalog/filename, access gold or held-out data, or approve a real pilot.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from egis_soc.evidence.incident_scope import IncidentScopeError, MAX_INCIDENT_EVIDENCE, _utc_boundary
from egis_soc.evidence.real_evidence_ledger import (
    OUTER_JSONL_PARSER_REVISION, RealEvidenceLedger, ScopeReview,
    _load_scope_review,
)
from egis_soc.schemas import EvidenceEvent, IncidentBundle
from egis_soc.solo_development_authorization import verify_solo_development_authorization
from egis_soc.source_registry import SourceRegistry


@dataclass(frozen=True, slots=True)
class RealEvidenceReference:
    event: EvidenceEvent
    member_name: str
    member_sha256: str
    ordinal: int
    byte_offset: int
    byte_length: int
    raw_sha256: str


@dataclass(frozen=True, slots=True)
class ValidatedRealIncident:
    """Technical scope result, never a human-approved W2 pilot marker."""

    bundle: IncidentBundle
    timeline: tuple[EvidenceEvent, ...]
    review: ScopeReview
    source_candidate_id: str
    audit_head_sha256: str


class RealIncidentScopeResolver:
    def __init__(self, ledger: RealEvidenceLedger):
        if type(ledger) is not RealEvidenceLedger:
            raise TypeError("real resolver needs the separate D-021 ledger")
        self.ledger = ledger

    def validate(
        self, *, registry: SourceRegistry, candidate_id: str,
        source_private_root: Path, raw_root: Path,
        trusted_solo_head_sha256: str, partition: str,
        scope_review_reference: str, trusted_scope_sha256: str,
        trusted_audit_head_sha256: str,
        references: tuple[RealEvidenceReference, ...],
        actor_id: str, at_utc: datetime,
    ) -> ValidatedRealIncident:
        if (partition not in ("train", "validation")
                or type(references) is not tuple or not references
                or len(references) > MAX_INCIDENT_EVIDENCE
                or any(type(item) is not RealEvidenceReference for item in references)):
            raise IncidentScopeError("invalid_real_incident_references")
        if type(trusted_audit_head_sha256) is not str:
            raise IncidentScopeError("trusted_real_audit_head_required")
        try:
            decision = verify_solo_development_authorization(
                registry, candidate_id, private_root=source_private_root,
                raw_root=raw_root, trusted_head_sha256=trusted_solo_head_sha256,
                partition=partition,
            )
            review = _load_scope_review(
                source_private_root, scope_review_reference, trusted_scope_sha256,
                registry=registry, candidate_id=candidate_id,
                decision_head=decision.sha256, partition=partition,
                owner_id=decision.owner_id,
                boundary_reference=decision.boundary_reference,
                boundary_sha256=decision.boundary_sha256,
            )
        except (ValueError, PermissionError, KeyError, OSError) as exc:
            raise IncidentScopeError("real_scope_or_source_unverified") from exc
        source = registry.get(candidate_id)
        if (not source.parent_dataset_id or not source.collection_id
                or not source.scenario_family or not source.run_id
                or actor_id != decision.owner_id):
            raise IncidentScopeError("real_source_lineage_or_actor_unverified")
        timeline: list[EvidenceEvent] = []
        ids: list[str] = []
        for item in references:
            event = item.event
            if (type(event) is not EvidenceEvent
                    or event.evidence_id in ids
                    or event.incident_id != review.incident_id
                    or event.tenant_id != review.tenant_id
                    or event.provenance.source != candidate_id):
                raise IncidentScopeError("real_evidence_scope_mismatch")
            timestamp = event.provenance.timestamp_utc
            if (not _utc_boundary(timestamp)
                    or not review.start_utc <= timestamp <= review.end_utc
                    or (timeline and timestamp < timeline[-1].provenance.timestamp_utc)):
                raise IncidentScopeError("real_timeline_or_window_invalid")
            try:
                checked = self.ledger.allocate_zip_jsonl(
                    registry=registry, candidate_id=candidate_id,
                    source_private_root=source_private_root, raw_root=raw_root,
                    trusted_solo_head_sha256=trusted_solo_head_sha256,
                    partition=partition,
                    scope_review_reference=scope_review_reference,
                    trusted_scope_sha256=trusted_scope_sha256,
                    trusted_audit_head_sha256=trusted_audit_head_sha256,
                    member_name=item.member_name,
                    member_sha256=item.member_sha256,
                    ordinal=item.ordinal, byte_offset=item.byte_offset,
                    byte_length=item.byte_length, raw_sha256=item.raw_sha256,
                    event=event, parser_revision=OUTER_JSONL_PARSER_REVISION,
                    actor_id=actor_id, at_utc=at_utc, permit_new=False,
                )
            except (ValueError, PermissionError, OSError) as exc:
                raise IncidentScopeError("real_evidence_unverified", event.evidence_id) from exc
            if (checked.evidence_id != event.evidence_id or not checked.active
                    or checked.audit_head_sha256 != trusted_audit_head_sha256):
                raise IncidentScopeError("real_binding_inconsistent", event.evidence_id)
            ids.append(event.evidence_id)
            timeline.append(event)
        bundle = IncidentBundle(
            incident_id=review.incident_id, tenant_id=review.tenant_id,
            environment_id="A", source_dataset=source.parent_dataset_id,
            scenario_family=source.scenario_family, alert_ids=review.alert_ids,
            evidence_ids=tuple(ids),
        )
        if bundle.evidence_ids != review.evidence_ids:
            raise IncidentScopeError("reviewed_evidence_membership_mismatch")
        for event in timeline:
            bundle.check_scope(event)
        try:
            self.ledger.verify_head(trusted_audit_head_sha256)
        except (ValueError, OSError) as exc:
            raise IncidentScopeError("real_audit_head_changed") from exc
        return ValidatedRealIncident(bundle, tuple(timeline), review,
                                     candidate_id, trusted_audit_head_sha256)
