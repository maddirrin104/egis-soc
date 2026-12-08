"""W2-09 synthetic pilot lineage audit; never a real split or W7 seal.

Concrete lineage keys and reviews are caller-supplied assertions. This module
binds them to replay-verified synthetic evidence, reuses the W1-07 structural
checks, and saves only a privacy-safe audit summary. It never reads gold.
"""

from __future__ import annotations

import hashlib
import os
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Mapping

from egis_soc.evidence.evidence_store import SyntheticEvidenceStore
from egis_soc.evidence.incident_scope import (
    ScopeReviewedCandidate, SourceAccess, SyntheticIncidentScopeValidator,
    UnverifiedIncidentCandidate, ValidatedSyntheticIncident,
)
from egis_soc.governance.integrity import Manifest, canonical_bytes
from egis_soc.governance.lineage import GroupKey, LineageGraph, LineageRecord, ReviewedLink
from egis_soc.source_registry import load_private_manifest
from egis_soc.governance.split_freeze import (
    PARTITIONS, AssignmentPlan, AssignmentState, AuditPolicy, AuditReport,
    SplitResult, assign_components, audit_leakage, proposed_split_manifest,
)


@dataclass(frozen=True, slots=True)
class SyntheticPilotLineage:
    validated: ValidatedSyntheticIncident
    source_access: Mapping[str, SourceAccess]
    root: LineageRecord
    event_records: tuple[LineageRecord, ...]


@dataclass(frozen=True, slots=True)
class DevelopmentLineageAudit:
    store: SyntheticEvidenceStore
    pilots: tuple[SyntheticPilotLineage, ...]
    graph: LineageGraph
    split: SplitResult
    overlap: AuditReport
    proposed_manifest: Manifest | None
    blocked_reasons: tuple[str, ...]
    lineage_graph_sha256: str
    audit_path: Path
    audit_sha256: str

    def _require_current_graph(self) -> None:
        if self.graph.lineage_graph_sha256 != self.lineage_graph_sha256:
            raise PermissionError("lineage graph changed since its audit")
        try:
            for pilot in self.pilots:
                _pilot_records(pilot, self.store)
        except (PermissionError, ValueError, OSError) as exc:
            raise PermissionError("accepted synthetic evidence no longer verifies") from exc

    @property
    def train_artifact_ids(self) -> tuple[str, ...]:
        """Release only train IDs from an unblocked synthetic proposal."""
        if self.blocked_reasons or self.proposed_manifest is None:
            raise PermissionError("lineage audit blocks development extraction")
        self._require_current_graph()
        return tuple(sorted(
            artifact_id for component in self.graph.components()
            if self.split.state_for(component.component_id) == "train"
            for artifact_id in component.artifact_ids
        ))

    def require_train_mutation(self, parent_id: str) -> None:
        """Gate a future W2-11 mutation request; no mutation is generated."""
        if self.blocked_reasons or self.proposed_manifest is None:
            raise PermissionError("lineage audit blocks mutation requests")
        self._require_current_graph()
        require_train_mutation(self.graph, self.split, parent_id)


def require_train_mutation(graph: LineageGraph, split: SplitResult,
                           parent_id: str) -> None:
    """Reject W2-11 mutation requests outside an assigned train component."""
    if split.partition_for_artifact(graph, parent_id) != "train":
        raise PermissionError("supervision mutations require a train parent")


def _pilot_records(pilot: SyntheticPilotLineage,
                   store: SyntheticEvidenceStore) -> tuple[LineageRecord, ...]:
    validated, root = pilot.validated, pilot.root
    if not isinstance(validated, ValidatedSyntheticIncident):
        raise TypeError("W2-04 validated synthetic incident is required")
    bundle = validated.bundle
    if (root.kind != "incident" or root.environment != "A"
            or (root.incident_id, root.tenant_id, root.source_family) != (
                bundle.incident_id, bundle.tenant_id, bundle.scenario_family)):
        raise ValueError("lineage root differs from the reviewed incident")
    if set(pilot.source_access) != set(validated.source_candidate_ids):
        raise ValueError("source access differs from the reviewed incident")
    candidate = UnverifiedIncidentCandidate(
        bundle.incident_id, bundle.tenant_id, bundle.environment_id,
        bundle.source_dataset, bundle.scenario_family, bundle.alert_ids,
        bundle.evidence_ids, validated.start_utc, validated.end_utc,
    )
    rechecked = SyntheticIncidentScopeValidator(store).validate(
        ScopeReviewedCandidate(candidate, validated.review),
        source_access=pilot.source_access,
    )
    if rechecked != validated:
        raise ValueError("reviewed synthetic incident changed since validation")
    collections = {
        load_private_manifest(access.private_root, access.manifest_sha256)
        .get(candidate_id).collection_id
        for candidate_id, access in pilot.source_access.items()
    }
    if (len(collections) != 1 or root.collection_key is None
            or root.collection_key.value not in collections):
        raise ValueError("lineage collection differs from registered source")
    if len(pilot.event_records) != len(validated.timeline):
        raise ValueError("lineage event inventory differs from the incident")
    for lineage_event, event in zip(pilot.event_records, validated.timeline):
        if not event.evidence_id.startswith("SYN-EV1-"):
            raise ValueError("W2-09 binding requires policy-accepted synthetic evidence")
        row = store._db.execute(
            "SELECT source_event_key FROM synthetic_accepted_events WHERE evidence_id = ?",
            (event.evidence_id,),
        ).fetchone()
        if row is None:
            raise ValueError("accepted source-event identity is missing")
        if (lineage_event.kind != "event" or lineage_event.artifact_id != event.evidence_id
                or lineage_event.parent_ids != (root.artifact_id,)
                or (lineage_event.incident_id, lineage_event.tenant_id,
                    lineage_event.environment) != (bundle.incident_id, bundle.tenant_id, "A")
                or lineage_event.event_hash != event.provenance.sha256
                or lineage_event.source_event_key != GroupKey(
                    "synthetic:source-event", row["source_event_key"])):
            raise ValueError("lineage event differs from accepted evidence provenance")
    return (root, *pilot.event_records)


def audit_synthetic_development_lineage(
    *, store: SyntheticEvidenceStore,
    pilots: tuple[SyntheticPilotLineage, ...],
    descendants: tuple[LineageRecord, ...],
    reviewed_links: tuple[ReviewedLink, ...],
    plan: AssignmentPlan, audit_policy: AuditPolicy,
    recorded_at_utc: datetime, audit_root: Path,
    prior_states: Mapping[str, AssignmentState] | None = None,
) -> DevelopmentLineageAudit:
    """Write a dated, ID-free audit; withhold the manifest on contamination."""
    if (recorded_at_utc.tzinfo is None
            or recorded_at_utc.utcoffset() != timedelta(0)):
        raise ValueError("audit time must be UTC")
    if (not plan.policy_version.startswith("synthetic-")
            or not audit_policy.revision.startswith("synthetic-")
            or audit_policy.review_status != "proposed"):
        raise PermissionError("only unapproved synthetic development plans are accepted")
    if not pilots or not isinstance(store, SyntheticEvidenceStore):
        raise ValueError("synthetic store and at least one pilot are required")
    records = tuple(record for pilot in pilots for record in _pilot_records(pilot, store)) + tuple(descendants)
    if any(record.kind in ("incident", "event", "snapshot") for record in descendants):
        raise ValueError("incident and evidence records must be bound to W2-04 pilots")
    for record in records:
        if (not record.artifact_id.startswith("SYN-") or record.kind == "gold_fact"
                or any(key is not None and not key.namespace.startswith("synthetic:")
                       for key in (
                           record.original_key, record.run_key, record.concrete_template_key,
                           record.collection_key, record.parent_collection_key,
                           record.parent_dataset_key, record.source_event_key,
                       ))):
            raise PermissionError("non-synthetic or evaluation-gold lineage is forbidden")
    if any(not link.evidence_ref.startswith("synthetic:") for link in reviewed_links):
        raise PermissionError("reviewed links must use synthetic evidence references")
    graph = LineageGraph(records, reviewed_links, review_registry_version="synthetic-w2-09-v1")
    split = assign_components(graph, plan)
    overlap = audit_leakage(graph, split, audit_policy=audit_policy)
    blocked: set[str] = set()
    if overlap.active_blocked:
        blocked.add("cross_partition_overlap")
    if overlap.independence_blocked:
        blocked.add("within_partition_duplicate")
    previous = dict(prior_states or {})
    if set(previous) - set(graph.records):
        raise ValueError("prior partition inventory contains unknown artifacts")
    if any(state not in (*PARTITIONS, "reserved", "quarantine") for state in previous.values()):
        raise ValueError("prior partition inventory contains an invalid state")
    for component in graph.components():
        old = {previous[artifact_id] for artifact_id in component.artifact_ids
               if artifact_id in previous and previous[artifact_id] in PARTITIONS}
        if len(old) > 1:
            blocked.add("previously_separate_lineage_merged")
        if old and split.state_for(component.component_id) not in old:
            blocked.add("prior_partition_changed")
    reasons = tuple(sorted(blocked))
    manifest = None if reasons else proposed_split_manifest(graph, split, plan, overlap)
    states = Counter(dict(split.assignments).values())
    summary = {
        "version": "synthetic-w2-09-audit-v1",
        "recorded_at_utc": recorded_at_utc.isoformat(),
        "lineage_graph_sha256": graph.lineage_graph_sha256,
        "assignment_plan_sha256": plan.sha256,
        "overlap_audit_sha256": overlap.sha256,
        "proposed_manifest_sha256": manifest.sha256 if manifest else None,
        "state_counts": {state: states.get(state, 0) for state in (
            "train", "validation", "heldout_a", "heldout_b", "reserved", "quarantine")},
        "finding_count": len(overlap.findings) + len(overlap.intra_partition_findings),
        "blocked_reasons": list(reasons),
        "final_evaluation_frozen": False,
    }
    body = canonical_bytes(summary)
    digest = hashlib.sha256(body).hexdigest()
    if audit_root.is_symlink():
        raise ValueError("audit root cannot be a symlink")
    audit_root.mkdir(parents=True, exist_ok=True)
    path = audit_root / f"w2-09-{recorded_at_utc:%Y%m%dT%H%M%S%fZ}-{digest}.json"
    try:
        with path.open("xb") as output:
            output.write(body)
            output.flush()
            os.fsync(output.fileno())
    except FileExistsError:
        if path.is_symlink():
            raise ValueError("audit record cannot be a symlink") from None
        if path.read_bytes() != body:
            raise ValueError("existing audit record differs") from None
    return DevelopmentLineageAudit(
        store, tuple(pilots), graph, split, overlap, manifest, reasons,
        graph.lineage_graph_sha256, path, digest)
