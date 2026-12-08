"""Synthetic W2-04 scope checks for already-triaged candidate references.

This module does not detect incidents, authenticate reviewers, assign final
identities or turn provisional O5 staging records into W1 evidence.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Mapping

from egis_soc.evidence.evidence_store import StoreIntegrityError, SyntheticEvidenceStore
from egis_soc.ingestion import _source_gate
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.o5_binding import BindingIntegrityError, SyntheticO5BindingBridge, _manifest_head
from egis_soc.schemas import EvidenceEvent, IncidentBundle
from egis_soc.source_registry import SourceRecord, SourceRegistry


MAX_INCIDENT_EVIDENCE = 1000
MAX_INCIDENT_SOURCES = 16


class IncidentScopeError(ValueError):
    def __init__(self, reason_code: str, evidence_id: str | None = None):
        super().__init__(reason_code)
        self.reason_code = reason_code
        self.evidence_id = evidence_id


@dataclass(frozen=True, slots=True)
class UnverifiedIncidentCandidate:
    """Caller assertion; even valid field shapes do not prove an incident."""

    incident_id: str
    tenant_id: str
    environment_id: str
    source_dataset: str
    scenario_family: str
    alert_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    start_utc: datetime
    end_utc: datetime


@dataclass(frozen=True, slots=True)
class ScopeReview:
    reviewer_id: str
    reviewed_at_utc: datetime
    reason: str
    evidence_refs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ScopeReviewedCandidate:
    candidate: UnverifiedIncidentCandidate
    review: ScopeReview


@dataclass(frozen=True, slots=True)
class SourceAccess:
    """Synthetic source roots and optional policy-bound authorization head."""

    candidate_id: str
    manifest_sha256: str
    private_root: Path
    raw_root: Path
    trusted_authorization_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class ValidatedSyntheticIncident:
    bundle: IncidentBundle
    timeline: tuple[EvidenceEvent, ...]
    start_utc: datetime
    end_utc: datetime
    source_candidate_ids: tuple[str, ...]
    review: ScopeReview


def _utc_boundary(value: object) -> bool:
    return (isinstance(value, datetime) and value.tzinfo is not None
            and value.utcoffset() == timedelta(0))


def _text(value: object) -> bool:
    return type(value) is str and bool(value.strip())


def review_scope(candidate: UnverifiedIncidentCandidate,
                 review: ScopeReview) -> ScopeReviewedCandidate:
    """Record an externally supplied synthetic scope review assertion.

    No reviewer signature or security-incident truth is inferred from it.
    """

    if not isinstance(candidate, UnverifiedIncidentCandidate) or not isinstance(review, ScopeReview):
        raise TypeError("candidate and review must use the internal W2-04 sidecars")
    if (not _text(review.reviewer_id) or not _text(review.reason)
            or not _utc_boundary(review.reviewed_at_utc)
            or type(review.evidence_refs) is not tuple
            or not review.evidence_refs
            or any(not _text(ref) for ref in review.evidence_refs)):
        raise IncidentScopeError("invalid_scope_review")
    return ScopeReviewedCandidate(candidate, review)


class SyntheticIncidentScopeValidator:
    """Fail-closed scope validator over both separate W2-03 synthetic indexes."""

    def __init__(self, store: SyntheticEvidenceStore):
        if not isinstance(store, SyntheticEvidenceStore):
            raise TypeError("store must be the existing synthetic W2-03 store")
        self.store = store
        self._validated_ids: set[str] = set()

    def _candidate_checks(self, candidate: UnverifiedIncidentCandidate) -> None:
        for value in (candidate.incident_id, candidate.tenant_id, candidate.environment_id,
                      candidate.source_dataset, candidate.scenario_family):
            if not _text(value):
                raise IncidentScopeError("invalid_incident_identity")
        if candidate.environment_id != "A":
            raise IncidentScopeError("environment_restricted")
        if (not _utc_boundary(candidate.start_utc) or not _utc_boundary(candidate.end_utc)
                or candidate.start_utc > candidate.end_utc):
            raise IncidentScopeError("invalid_incident_window")
        if type(candidate.alert_ids) is not tuple:
            raise IncidentScopeError("invalid_alert_references")
        if candidate.alert_ids:
            raise IncidentScopeError("unverifiable_alert_references")
        if (type(candidate.evidence_ids) is not tuple or not candidate.evidence_ids
                or len(candidate.evidence_ids) > MAX_INCIDENT_EVIDENCE):
            raise IncidentScopeError("invalid_evidence_references")
        if any(not _text(evidence_id) for evidence_id in candidate.evidence_ids):
            raise IncidentScopeError("invalid_evidence_id")
        if len(set(candidate.evidence_ids)) != len(candidate.evidence_ids):
            raise IncidentScopeError("duplicate_evidence_reference")
        if candidate.incident_id in self._validated_ids:
            raise IncidentScopeError("duplicate_incident_identity")

    def _is_staging_reference(self, evidence_id: str) -> bool:
        if evidence_id.startswith("zip-sha256:"):
            return True
        table = self.store._db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'o5_stage_bindings'"
        ).fetchone()
        if table is None:
            return False
        return self.store._db.execute(
            "SELECT 1 FROM o5_stage_bindings WHERE binding_key = ? OR locator_ref = ?",
            (evidence_id, evidence_id)).fetchone() is not None

    def validate(self, reviewed: ScopeReviewedCandidate, *,
                 source_access: Mapping[str, SourceAccess]) -> ValidatedSyntheticIncident:
        if not isinstance(reviewed, ScopeReviewedCandidate):
            raise IncidentScopeError("scope_review_required")
        review_scope(reviewed.candidate, reviewed.review)
        candidate = reviewed.candidate
        self._candidate_checks(candidate)
        if not isinstance(source_access, Mapping) or len(source_access) > MAX_INCIDENT_SOURCES:
            raise IncidentScopeError("invalid_source_inventory")

        timeline: list[EvidenceEvent] = []
        used: set[str] = set()
        collection_ids: set[str] = set()
        loaded: dict[str, tuple[SourceRegistry, SourceRecord]] = {}
        for evidence_id in candidate.evidence_ids:
            if self._is_staging_reference(evidence_id):
                raise IncidentScopeError("provisional_o5_staging", evidence_id)
            policy_bound = evidence_id.startswith("SYN-EV1-")
            table = "synthetic_accepted_events" if policy_bound else "evidence"
            if policy_bound and self.store._db.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,),
            ).fetchone() is None:
                raise IncidentScopeError("unknown_evidence_id", evidence_id)
            row = self.store._db.execute(
                f"SELECT * FROM {table} WHERE evidence_id = ?", (evidence_id,),
            ).fetchone()
            if row is None:
                quarantine = None if policy_bound else self.store._db.execute(
                    "SELECT 1 FROM quarantine WHERE evidence_id = ? AND tenant_id = ? "
                    "AND incident_id = ? LIMIT 1",
                    (evidence_id, candidate.tenant_id, candidate.incident_id),
                ).fetchone()
                raise IncidentScopeError(
                    "quarantined_evidence" if quarantine else "unknown_evidence_id", evidence_id)
            if row["tenant_id"] != candidate.tenant_id:
                raise IncidentScopeError("tenant_scope_mismatch", evidence_id)
            if row["incident_id"] != candidate.incident_id:
                raise IncidentScopeError("incident_scope_mismatch", evidence_id)
            if policy_bound:
                try:
                    payload = json.loads(row["payload"])
                    if (hashlib.sha256(row["payload"]).hexdigest() != row["payload_sha256"]
                            or canonical_bytes(payload) != row["payload"]):
                        raise ValueError("accepted index payload checksum differs")
                    source_id = payload["context"]["candidate_id"]
                except (KeyError, TypeError, ValueError):
                    raise IncidentScopeError("accepted_index_invalid", evidence_id) from None
            else:
                source_id = row["candidate_id"]
            if not isinstance(source_id, str) or not source_id.startswith("SYN-"):
                raise IncidentScopeError("source_restricted", evidence_id)
            access = source_access.get(source_id)
            if not isinstance(access, SourceAccess) or access.candidate_id != source_id:
                raise IncidentScopeError("source_access_missing", evidence_id)
            if (not isinstance(access.private_root, Path) or not isinstance(access.raw_root, Path)
                    or not _text(access.manifest_sha256)):
                raise IncidentScopeError("invalid_source_access", evidence_id)
            if source_id not in loaded:
                try:
                    registry = _manifest_head(access.private_root)
                except (OSError, ValueError, BindingIntegrityError) as exc:
                    raise IncidentScopeError("source_manifest_invalid", evidence_id) from exc
                if registry.sha256 != access.manifest_sha256:
                    raise IncidentScopeError("source_manifest_changed", evidence_id)
                try:
                    source_record = registry.get(source_id)
                except KeyError as exc:
                    raise IncidentScopeError("source_unknown", evidence_id) from exc
                if _source_gate(source_record) is not None:
                    raise IncidentScopeError("source_restricted", evidence_id)
                collection_id = source_record.collection_id
                if (source_record.parent_dataset_id != candidate.source_dataset
                        or collection_id is None
                        or source_record.scenario_family != candidate.scenario_family):
                    raise IncidentScopeError("source_lineage_mismatch", evidence_id)
                loaded[source_id] = (registry, source_record)
                collection_ids.add(collection_id)
            registry, _source_record = loaded[source_id]
            if policy_bound:
                if not _text(access.trusted_authorization_sha256):
                    raise IncidentScopeError("source_authorization_missing", evidence_id)
                checked = self.store.synthetic_accepted_index().lookup(
                    evidence_id, tenant_id=candidate.tenant_id,
                    incident_id=candidate.incident_id, registry=registry,
                    source_private_root=access.private_root,
                    source_raw_root=access.raw_root,
                    trusted_authorization_sha256=access.trusted_authorization_sha256,
                    bridge=(SyntheticO5BindingBridge(self.store)
                            if payload.get("source_format") == "o5_syslog_xml" else None),
                )
                if checked.status != "verified" or checked.event is None:
                    raise IncidentScopeError(
                        f"accepted_{checked.reason_code or checked.status}", evidence_id)
                event = checked.event
            else:
                try:
                    event = self.store.verify(
                        evidence_id, tenant_id=candidate.tenant_id,
                        incident_id=candidate.incident_id, source_registry=registry,
                        source_raw_root=access.raw_root, source_private_root=access.private_root)
                except StoreIntegrityError as exc:
                    raise IncidentScopeError(f"store_{exc.reason_code}", evidence_id) from exc
            if event.evidence_id != evidence_id or event.incident_id != candidate.incident_id:
                raise IncidentScopeError("evidence_scope_mismatch", evidence_id)
            if event.tenant_id != candidate.tenant_id:
                raise IncidentScopeError("tenant_scope_mismatch", evidence_id)
            timestamp = event.provenance.timestamp_utc
            if not _utc_boundary(timestamp) or not candidate.start_utc <= timestamp <= candidate.end_utc:
                raise IncidentScopeError("event_outside_window", evidence_id)
            if timeline and timestamp < timeline[-1].provenance.timestamp_utc:
                raise IncidentScopeError("timeline_not_chronological", evidence_id)
            timeline.append(event)
            used.add(source_id)
        if len(collection_ids) != 1:
            raise IncidentScopeError("source_collection_conflict")
        bundle = IncidentBundle(
            incident_id=candidate.incident_id, tenant_id=candidate.tenant_id,
            environment_id=candidate.environment_id,
            source_dataset=candidate.source_dataset,
            scenario_family=candidate.scenario_family,
            alert_ids=candidate.alert_ids, evidence_ids=candidate.evidence_ids)
        for event in timeline:
            bundle.check_scope(event)
        self._validated_ids.add(candidate.incident_id)
        return ValidatedSyntheticIncident(bundle, tuple(timeline), candidate.start_utc,
                                          candidate.end_utc, tuple(sorted(used)), reviewed.review)
