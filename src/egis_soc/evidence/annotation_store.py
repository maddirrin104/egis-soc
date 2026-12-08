"""W2-06 private annotation and audit store for synthetic development pilots.

No model here authenticates a human. The host must protect the private root,
authenticate principals and grants, and keep held-out material sealed.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal, Mapping

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from egis_soc.evidence.evidence_store import SyntheticEvidenceStore
from egis_soc.evidence.incident_scope import (
    ScopeReviewedCandidate, SourceAccess, SyntheticIncidentScopeValidator,
    UnverifiedIncidentCandidate, ValidatedSyntheticIncident,
)
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.schemas import (
    EvaluationClaimEvidencePair, EvaluationGoldRecord, GoldFact, IncidentBundle,
    SupportLabel,
)
from egis_soc.source_registry import (
    _is_link, _reject_link_ancestors, _relative_ref, file_size_sha256,
    load_private_manifest, safe_private_file,
)


AUDIT_VERSION = "w2-06-annotation-audit-1"
GUIDELINE_VERSION = "W1-04-v1.0"
_ID = re.compile(r"[A-Za-z][A-Za-z0-9._-]{0,95}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_REASONS = frozenset({
    "atom_boundary", "evidence_scope_provenance", "entity_time_mismatch",
    "support_versus_inference", "direct_refutation",
    "criticality_observability", "semantic_match", "citation_relevance", "other",
})
Role = Literal["custodian", "annotator", "adjudicator", "reviewer", "evaluator", "development"]
TaskKind = Literal["pair", "fact"]
Partition = Literal["train", "validation"]


def _text(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("nonblank text without surrounding whitespace is required")
    return value


def _id(value: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("invalid stable annotation identifier")
    return value


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("annotation timestamps require an explicit UTC offset")
    return value


def _digest(value: str) -> str:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError("expected lowercase SHA-256")
    return value


def _refs(values: tuple[str, ...]) -> tuple[str, ...]:
    if type(values) is not tuple or len(values) != len(set(values)):
        raise ValueError("evidence references must be a unique tuple")
    return tuple(_id(value) for value in values)


class AuditModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AnnotationGrant(AuditModel):
    """Host-provided, scope-bound assertion; private bytes are checked on use."""

    role: Role
    principal_id: str
    tenant_id: str
    incident_id: str
    partition: Partition
    snapshot_sha256: str
    source_manifest_sha256: str
    grant_reference: str
    grant_sha256: str

    @field_validator("principal_id", "tenant_id", "incident_id")
    @classmethod
    def ids(cls, value: str) -> str:
        return _id(value)

    @field_validator("snapshot_sha256", "source_manifest_sha256", "grant_sha256")
    @classmethod
    def digests(cls, value: str) -> str:
        return _digest(value)

    @field_validator("grant_reference")
    @classmethod
    def reference(cls, value: str) -> str:
        return _relative_ref(value)


class AnnotationTask(AuditModel):
    task_id: str
    kind: TaskKind
    item_id: str
    tenant_id: str
    incident_id: str
    partition: Partition
    source_manifest_sha256: str
    snapshot_id: str
    snapshot_sha256: str
    incident_evidence_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    source_candidate_ids: tuple[str, ...]
    claim: str | None = None
    claim_type: str | None = None
    claim_source: Literal["source_diagnostic"] | None = None
    source_reference: str
    lineage_reference: str
    blinding_reference: str
    blinding_sha256: str
    double_annotation_required: bool
    guideline_version: Literal["W1-04-v1.0"] = GUIDELINE_VERSION
    created_at_utc: datetime

    @field_validator("task_id", "item_id", "tenant_id", "incident_id", "snapshot_id")
    @classmethod
    def ids(cls, value: str) -> str:
        return _id(value)

    @field_validator("source_manifest_sha256", "snapshot_sha256", "blinding_sha256")
    @classmethod
    def digests(cls, value: str) -> str:
        return _digest(value)

    @field_validator("incident_evidence_ids", "evidence_ids")
    @classmethod
    def references(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _refs(values)

    @field_validator("source_candidate_ids")
    @classmethod
    def sources(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if not values:
            raise ValueError("source candidate IDs are required")
        return _refs(values)

    @field_validator("source_reference", "lineage_reference", "claim", "claim_type")
    @classmethod
    def text(cls, value: str | None) -> str | None:
        return None if value is None else _text(value)

    @field_validator("blinding_reference")
    @classmethod
    def private_reference(cls, value: str) -> str:
        return _relative_ref(value)

    @field_validator("created_at_utc")
    @classmethod
    def time(cls, value: datetime) -> datetime:
        return _utc(value)

    @model_validator(mode="after")
    def task_shape(self) -> AnnotationTask:
        if self.kind == "pair" and not (self.claim and self.claim_type and self.claim_source):
            raise ValueError("pair task needs a fixed claim, type and diagnostic origin")
        if self.kind == "fact" and any((self.claim, self.claim_type, self.claim_source)):
            raise ValueError("fact task cannot copy draft or pair claim content")
        return self


class InitialJudgment(AuditModel):
    annotation_id: str
    annotator_id: str
    label: SupportLabel
    evidence_ids: tuple[str, ...]
    rationale: str
    reason_code: str
    annotated_at_utc: datetime
    needs_review: bool = False
    statement: str | None = None
    criticality: Literal["low", "medium", "high"] | None = None
    observability: str | None = None

    @field_validator("annotation_id", "annotator_id")
    @classmethod
    def ids(cls, value: str) -> str:
        return _id(value)

    @field_validator("evidence_ids")
    @classmethod
    def references(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _refs(values)

    @field_validator("rationale", "statement", "observability")
    @classmethod
    def text(cls, value: str | None) -> str | None:
        return None if value is None else _text(value)

    @field_validator("reason_code")
    @classmethod
    def reason(cls, value: str) -> str:
        if value not in _REASONS:
            raise ValueError("unknown annotation reason code")
        return value

    @field_validator("annotated_at_utc")
    @classmethod
    def time(cls, value: datetime) -> datetime:
        return _utc(value)


class Adjudication(AuditModel):
    adjudicator_id: str
    status: Literal["resolved", "unresolved"]
    label: SupportLabel | None
    evidence_ids: tuple[str, ...]
    rationale: str
    reason_code: str
    adjudicated_at_utc: datetime
    statement: str | None = None
    criticality: Literal["low", "medium", "high"] | None = None
    observability: str | None = None

    @field_validator("adjudicator_id")
    @classmethod
    def actor(cls, value: str) -> str:
        return _id(value)

    @field_validator("evidence_ids")
    @classmethod
    def references(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _refs(values)

    @field_validator("rationale", "statement", "observability")
    @classmethod
    def text(cls, value: str | None) -> str | None:
        return None if value is None else _text(value)

    @field_validator("reason_code")
    @classmethod
    def reason(cls, value: str) -> str:
        if value not in _REASONS:
            raise ValueError("unknown adjudication reason code")
        return value

    @field_validator("adjudicated_at_utc")
    @classmethod
    def time(cls, value: datetime) -> datetime:
        return _utc(value)

    @model_validator(mode="after")
    def resolution(self) -> Adjudication:
        if self.status == "resolved" and self.label is None:
            raise ValueError("resolved adjudication needs an S/C/I label")
        if self.status == "unresolved" and self.label is not None:
            raise ValueError("unresolved adjudication cannot set a gold label")
        return self


def incident_snapshot_sha256(validated: ValidatedSyntheticIncident) -> str:
    """Fingerprint the complete W1 bundle and its ordered validated event views."""

    if not isinstance(validated, ValidatedSyntheticIncident):
        raise TypeError("validated incident sidecar required")
    payload = {"bundle": validated.bundle.model_dump(mode="json"),
               "events": [event.model_dump(mode="json") for event in validated.timeline],
               "start_utc": validated.start_utc.isoformat(),
               "end_utc": validated.end_utc.isoformat()}
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()


def source_manifest_set_sha256(source_access: Mapping[str, SourceAccess]) -> str:
    if not source_access:
        raise ValueError("source manifest inventory is required")
    return hashlib.sha256(canonical_bytes({key: value.manifest_sha256
                                           for key, value in sorted(source_access.items())})).hexdigest()


def _source_lineage(source_access: Mapping[str, SourceAccess]) -> tuple[str, set[str]]:
    collections: set[str] = set()
    references: set[str] = set()
    for candidate_id, access in source_access.items():
        registry = load_private_manifest(access.private_root, access.manifest_sha256)
        record = registry.get(candidate_id)
        if not record.collection_id:
            raise ValueError("source collection lineage is unresolved")
        collections.add(record.collection_id)
        references.add(record.source_reference)
    if len(collections) != 1:
        raise ValueError("annotation sources do not share one reviewed collection")
    return next(iter(collections)), references


class AnnotationStore:
    """Private W2 pilot store; inference never receives this database connection."""

    def __init__(self, *, annotation_root: Path, evidence_store: SyntheticEvidenceStore):
        if not isinstance(evidence_store, SyntheticEvidenceStore):
            raise TypeError("a W2-03 synthetic evidence store is required")
        _reject_link_ancestors(annotation_root)
        if annotation_root.exists() and (_is_link(annotation_root) or not annotation_root.is_dir()):
            raise ValueError("annotation root must be a real directory")
        annotation_root.mkdir(parents=True, exist_ok=True)
        self.root = annotation_root.resolve(strict=True)
        for inference_root in (evidence_store.raw_root, evidence_store.private_root):
            resolved = inference_root.resolve(strict=True)
            if self.root == resolved or self.root.is_relative_to(resolved) or resolved.is_relative_to(self.root):
                raise ValueError("annotation and inference evidence roots must be separate")
        self.evidence_store = evidence_store
        database = self.root / "annotation-private.sqlite3"
        if _is_link(database):
            raise ValueError("annotation database must not be a link")
        self._db = sqlite3.connect(database, timeout=5, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, incident_id TEXT NOT NULL,
                partition TEXT NOT NULL, kind TEXT NOT NULL, item_id TEXT NOT NULL,
                snapshot_sha256 TEXT NOT NULL, body BLOB NOT NULL, body_sha256 TEXT NOT NULL,
                UNIQUE(tenant_id, incident_id, kind, item_id)
            );
            CREATE TABLE IF NOT EXISTS initial_judgments (
                annotation_id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(task_id),
                annotator_id TEXT NOT NULL, body BLOB NOT NULL, body_sha256 TEXT NOT NULL,
                UNIQUE(task_id, annotator_id)
            );
            CREATE TABLE IF NOT EXISTS adjudications (
                task_id TEXT NOT NULL REFERENCES tasks(task_id), version INTEGER NOT NULL,
                body BLOB NOT NULL, body_sha256 TEXT NOT NULL,
                PRIMARY KEY(task_id, version)
            );
            CREATE TABLE IF NOT EXISTS audit_events (
                task_id TEXT NOT NULL REFERENCES tasks(task_id), sequence INTEGER NOT NULL,
                event_id TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, body BLOB NOT NULL,
                previous_sha256 TEXT, event_sha256 TEXT NOT NULL,
                PRIMARY KEY(task_id, sequence)
            );
            CREATE TABLE IF NOT EXISTS approved_gold (
                task_id TEXT PRIMARY KEY REFERENCES tasks(task_id), tenant_id TEXT NOT NULL,
                incident_id TEXT NOT NULL, fact_id TEXT NOT NULL, body BLOB NOT NULL,
                body_sha256 TEXT NOT NULL, UNIQUE(tenant_id, incident_id, fact_id)
            );
            CREATE TABLE IF NOT EXISTS approved_pairs (
                task_id TEXT PRIMARY KEY REFERENCES tasks(task_id), tenant_id TEXT NOT NULL,
                incident_id TEXT NOT NULL, pair_id TEXT NOT NULL, body BLOB NOT NULL,
                body_sha256 TEXT NOT NULL, UNIQUE(tenant_id, incident_id, pair_id)
            );
        """)

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> AnnotationStore:
        return self

    def __exit__(self, _type: object, _value: object, _traceback: object) -> None:
        self.close()

    def _check_grant(self, grant: AnnotationGrant, task: AnnotationTask,
                     roles: tuple[Role, ...]) -> None:
        if not isinstance(grant, AnnotationGrant) or grant.role not in roles:
            raise PermissionError("annotation role is not permitted")
        if (grant.tenant_id, grant.incident_id, grant.partition,
                grant.snapshot_sha256, grant.source_manifest_sha256) != (
                    task.tenant_id, task.incident_id, task.partition,
                    task.snapshot_sha256, task.source_manifest_sha256):
            raise PermissionError("annotation grant has a different scope or snapshot")
        try:
            size, digest = file_size_sha256(safe_private_file(self.root, grant.grant_reference))
        except (OSError, ValueError) as exc:
            raise PermissionError("annotation grant evidence is unavailable") from exc
        if not size or digest != grant.grant_sha256:
            raise PermissionError("annotation grant evidence is missing or changed")

    def _verified_incident(self, validated: ValidatedSyntheticIncident,
                           source_access: Mapping[str, SourceAccess]) -> ValidatedSyntheticIncident:
        if not isinstance(validated, ValidatedSyntheticIncident):
            raise TypeError("a W2-04 validated synthetic sidecar is required")
        if set(source_access) != set(validated.source_candidate_ids):
            raise ValueError("source inventory differs from reviewed incident")
        bundle = validated.bundle
        candidate = UnverifiedIncidentCandidate(
            bundle.incident_id, bundle.tenant_id, bundle.environment_id,
            bundle.source_dataset, bundle.scenario_family, bundle.alert_ids,
            bundle.evidence_ids, validated.start_utc, validated.end_utc,
        )
        checked = SyntheticIncidentScopeValidator(self.evidence_store).validate(
            ScopeReviewedCandidate(candidate, validated.review), source_access=source_access,
        )
        if checked.bundle != validated.bundle or incident_snapshot_sha256(checked) != incident_snapshot_sha256(validated):
            raise ValueError("reviewed incident snapshot changed")
        return checked

    def _task(self, task_id: str) -> AnnotationTask:
        row = self._db.execute("SELECT body, body_sha256 FROM tasks WHERE task_id = ?",
                               (_id(task_id),)).fetchone()
        if row is None:
            raise KeyError(task_id)
        if hashlib.sha256(row["body"]).hexdigest() != row["body_sha256"]:
            raise ValueError("annotation task bytes changed")
        task = AnnotationTask.model_validate(json.loads(row["body"]))
        if task.task_id != task_id or canonical_bytes(task.model_dump(mode="json")) != row["body"]:
            raise ValueError("annotation task is not canonical")
        return task

    def _events(self, task_id: str, *, allow_empty: bool = False) -> tuple[tuple[str, dict[str, object]], ...]:
        rows = self._db.execute(
            "SELECT * FROM audit_events WHERE task_id = ? ORDER BY sequence", (task_id,)
        ).fetchall()
        previous = None
        output: list[tuple[str, dict[str, object]]] = []
        for expected_sequence, row in enumerate(rows, 1):
            if (row["sequence"] != expected_sequence or row["previous_sha256"] != previous
                    or row["event_id"] != f"{task_id}:{expected_sequence}"):
                raise ValueError("annotation audit sequence or predecessor changed")
            body = json.loads(row["body"])
            if canonical_bytes(body) != row["body"]:
                raise ValueError("annotation audit body is not canonical")
            digest = hashlib.sha256(canonical_bytes({
                "version": AUDIT_VERSION, "task_id": task_id,
                "sequence": expected_sequence, "kind": row["kind"],
                "body": body, "previous_sha256": previous,
            })).hexdigest()
            if digest != row["event_sha256"]:
                raise ValueError("annotation audit event changed")
            previous = digest
            output.append((row["kind"], body))
        if not output and allow_empty:
            return ()
        if not output or output[0][0] != "created" or sum(
            kind == "created" for kind, _body in output
        ) != 1:
            raise ValueError("annotation audit lacks one creation event")
        return tuple(output)

    def _append(self, task_id: str, kind: str, body: dict[str, object]) -> None:
        events = self._events(task_id, allow_empty=kind == "created")
        sequence = len(events) + 1
        previous_row = self._db.execute(
            "SELECT event_sha256 FROM audit_events WHERE task_id = ? AND sequence = ?",
            (task_id, sequence - 1),
        ).fetchone()
        previous = previous_row[0] if previous_row is not None else None
        digest = hashlib.sha256(canonical_bytes({
            "version": AUDIT_VERSION, "task_id": task_id, "sequence": sequence,
            "kind": kind, "body": body, "previous_sha256": previous,
        })).hexdigest()
        self._db.execute(
            "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?)",
            (task_id, sequence, f"{task_id}:{sequence}", kind, canonical_bytes(body), previous, digest),
        )

    def _judgments(self, task_id: str) -> tuple[InitialJudgment, ...]:
        events = self._events(task_id)
        judgments = tuple(InitialJudgment.model_validate(body) for kind, body in events
                          if kind == "initial")
        rows = self._db.execute(
            "SELECT annotation_id, body, body_sha256 FROM initial_judgments WHERE task_id = ?",
            (task_id,),
        ).fetchall()
        if len(rows) != len(judgments):
            raise ValueError("initial judgment audit and storage counts differ")
        expected = {item.annotation_id: canonical_bytes(item.model_dump(mode="json"))
                    for item in judgments}
        for row in rows:
            if (expected.get(row["annotation_id"]) != row["body"]
                    or hashlib.sha256(row["body"]).hexdigest() != row["body_sha256"]):
                raise ValueError("initial judgment differs from audit history")
        return judgments

    def _adjudications(self, task_id: str) -> tuple[Adjudication, ...]:
        events = self._events(task_id)
        items = tuple(Adjudication.model_validate(body) for kind, body in events
                      if kind == "adjudication")
        rows = self._db.execute(
            "SELECT version, body, body_sha256 FROM adjudications WHERE task_id = ? ORDER BY version",
            (task_id,),
        ).fetchall()
        if len(rows) != len(items):
            raise ValueError("adjudication audit and storage counts differ")
        for version, (row, item) in enumerate(zip(rows, items), 1):
            body = canonical_bytes(item.model_dump(mode="json"))
            if (row["version"] != version or row["body"] != body
                    or hashlib.sha256(body).hexdigest() != row["body_sha256"]):
                raise ValueError("adjudication differs from audit history")
        return items

    def _approved(self, task_id: str) -> bool:
        return any(kind == "approved" for kind, _body in self._events(task_id))

    def create_task(self, task: AnnotationTask, *, validated: ValidatedSyntheticIncident,
                    source_access: Mapping[str, SourceAccess], grant: AnnotationGrant) -> None:
        """Bind an annotation unit to a freshly reverified development snapshot."""

        task = AnnotationTask.model_validate(task.model_dump(mode="python"))
        checked = self._verified_incident(validated, source_access)
        bundle = checked.bundle
        if (task.tenant_id, task.incident_id, task.incident_evidence_ids) != (
            bundle.tenant_id, bundle.incident_id, bundle.evidence_ids
        ) or task.snapshot_sha256 != incident_snapshot_sha256(checked):
            raise ValueError("annotation task is not bound to this incident snapshot")
        if task.snapshot_id != f"SNAP-{task.snapshot_sha256[:24]}":
            raise ValueError("annotation snapshot ID is not bound to its digest")
        if task.source_manifest_sha256 != source_manifest_set_sha256(source_access):
            raise ValueError("annotation task source-manifest binding differs")
        if task.source_candidate_ids != checked.source_candidate_ids:
            raise ValueError("annotation task source identities differ")
        collection_id, source_references = _source_lineage(source_access)
        if task.lineage_reference != collection_id or task.source_reference not in source_references:
            raise ValueError("annotation source or collection reference differs")
        if not set(task.evidence_ids) <= set(bundle.evidence_ids):
            raise ValueError("annotation unit references unknown evidence")
        if task.kind == "fact" and not task.evidence_ids:
            raise ValueError("fact candidate needs a source evidence reference")
        self._check_grant(grant, task, ("custodian",))
        try:
            size, digest = file_size_sha256(safe_private_file(self.root, task.blinding_reference))
        except (OSError, ValueError) as exc:
            raise PermissionError("blinding record is unavailable") from exc
        if not size or digest != task.blinding_sha256:
            raise PermissionError("blinding record is missing or changed")
        body = canonical_bytes(task.model_dump(mode="json"))
        self._db.execute("BEGIN IMMEDIATE")
        try:
            existing = self._db.execute(
                "SELECT snapshot_sha256 FROM tasks WHERE tenant_id = ? AND incident_id = ? LIMIT 1",
                (task.tenant_id, task.incident_id),
            ).fetchone()
            if existing is not None and existing[0] != task.snapshot_sha256:
                raise ValueError("incident annotation snapshot cannot change in this store")
            self._db.execute(
                "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (task.task_id, task.tenant_id, task.incident_id, task.partition,
                 task.kind, task.item_id, task.snapshot_sha256, body,
                 hashlib.sha256(body).hexdigest()),
            )
            self._append(task.task_id, "created", {
                "created_at_utc": task.created_at_utc.isoformat(),
                "custodian_id": grant.principal_id,
                "snapshot_id": task.snapshot_id,
                "snapshot_sha256": task.snapshot_sha256,
                "guideline_version": task.guideline_version,
            })
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise

    def read_task(self, task_id: str, *, grant: AnnotationGrant) -> AnnotationTask:
        """Annotators receive the fixed unit, never peer judgments or gold."""

        task = self._task(task_id)
        self._check_grant(grant, task, ("custodian", "annotator", "adjudicator", "reviewer", "evaluator"))
        self._events(task_id)
        return task

    def assign(self, task_id: str, *, annotator_id: str, assigned_at_utc: datetime,
               grant: AnnotationGrant) -> None:
        task = self._task(task_id)
        self._check_grant(grant, task, ("custodian",))
        _id(annotator_id)
        _utc(assigned_at_utc)
        if assigned_at_utc <= task.created_at_utc:
            raise ValueError("assignment must follow task creation")
        self._db.execute("BEGIN IMMEDIATE")
        try:
            if self._approved(task_id) or any(
                kind == "assigned" and body["annotator_id"] == annotator_id
                for kind, body in self._events(task_id)
            ):
                raise ValueError("annotation is approved or annotator is already assigned")
            self._append(task_id, "assigned", {
                "annotator_id": annotator_id,
                "assigned_at_utc": assigned_at_utc.isoformat(),
                "assigned_by": grant.principal_id,
            })
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise

    def record_initial(self, task_id: str, judgment: InitialJudgment, *,
                       grant: AnnotationGrant) -> None:
        task = self._task(task_id)
        judgment = InitialJudgment.model_validate(judgment.model_dump(mode="python"))
        self._check_grant(grant, task, ("annotator",))
        if grant.principal_id != judgment.annotator_id:
            raise PermissionError("annotator cannot submit another principal's judgment")
        if judgment.annotated_at_utc <= task.created_at_utc:
            raise ValueError("judgment must follow task creation")
        if not set(judgment.evidence_ids) <= set(task.evidence_ids):
            raise ValueError("judgment references evidence outside fixed unit")
        if task.kind == "fact" and not all((judgment.statement, judgment.criticality,
                                             judgment.observability)):
            raise ValueError("fact proposal needs statement, criticality and observability")
        if task.kind == "pair" and any((judgment.statement, judgment.criticality,
                                         judgment.observability)):
            raise ValueError("pair judgment cannot contain a gold fact proposal")
        if judgment.label != "insufficient" and not judgment.evidence_ids:
            raise ValueError("supported or contradicted judgment needs evidence")
        self._db.execute("BEGIN IMMEDIATE")
        try:
            events = self._events(task_id)
            if self._approved(task_id) or any(kind == "adjudication" for kind, _body in events):
                raise ValueError("initial judgments are closed after adjudication or approval")
            assignments = [body for kind, body in events
                           if kind == "assigned" and body["annotator_id"] == judgment.annotator_id]
            if not assignments:
                raise PermissionError("annotator was not assigned to this task")
            if judgment.annotated_at_utc <= datetime.fromisoformat(assignments[0]["assigned_at_utc"]):
                raise ValueError("judgment must follow annotator assignment")
            body = canonical_bytes(judgment.model_dump(mode="json"))
            self._db.execute(
                "INSERT INTO initial_judgments VALUES (?, ?, ?, ?, ?)",
                (judgment.annotation_id, task_id, judgment.annotator_id, body,
                 hashlib.sha256(body).hexdigest()),
            )
            self._append(task_id, "initial", judgment.model_dump(mode="json"))
            current = self._judgments(task_id)
            compared = {(
                item.label, item.evidence_ids, item.statement,
                item.criticality, item.observability,
            ) for item in current}
            if ((len(compared) > 1 or any(item.needs_review for item in current))
                    and not any(kind == "review_required" for kind, _body in self._events(task_id))):
                self._append(task_id, "review_required", {
                    "status": "unresolved",
                    "reason": "judgment_disagreement" if len(compared) > 1 else "needs_review_flag",
                    "annotation_ids": [item.annotation_id for item in current],
                    "detected_at_utc": judgment.annotated_at_utc.isoformat(),
                })
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise

    def adjudicate(self, task_id: str, decision: Adjudication, *,
                   grant: AnnotationGrant) -> None:
        task = self._task(task_id)
        decision = Adjudication.model_validate(decision.model_dump(mode="python"))
        self._check_grant(grant, task, ("adjudicator",))
        if grant.principal_id != decision.adjudicator_id:
            raise PermissionError("adjudicator identity differs from grant")
        judgments = self._judgments(task_id)
        if not judgments or decision.adjudicator_id in {item.annotator_id for item in judgments}:
            raise PermissionError("adjudication needs an independent initial record and actor")
        if decision.adjudicated_at_utc <= max(item.annotated_at_utc for item in judgments):
            raise ValueError("adjudication must follow initial judgments")
        if not set(decision.evidence_ids) <= set(task.evidence_ids):
            raise ValueError("adjudication references evidence outside fixed unit")
        if decision.status == "resolved":
            if task.kind == "fact" and not all((decision.statement, decision.criticality,
                                                 decision.observability)):
                raise ValueError("resolved fact needs statement and eligibility metadata")
            if task.kind == "pair" and any((decision.statement, decision.criticality,
                                             decision.observability)):
                raise ValueError("resolved pair cannot contain a gold fact")
            if decision.label != "insufficient" and not decision.evidence_ids:
                raise ValueError("resolved supported/contradicted judgment needs evidence")
        self._db.execute("BEGIN IMMEDIATE")
        try:
            if self._approved(task_id):
                raise ValueError("approved annotation cannot be readjudicated")
            prior = self._adjudications(task_id)
            if prior and prior[-1].status == "resolved":
                raise ValueError("resolved adjudication is final")
            body = canonical_bytes(decision.model_dump(mode="json"))
            self._db.execute(
                "INSERT INTO adjudications VALUES (?, ?, ?, ?)",
                (task_id, len(prior) + 1, body, hashlib.sha256(body).hexdigest()),
            )
            self._append(task_id, "adjudication", decision.model_dump(mode="json"))
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise

    def status(self, task_id: str, *, grant: AnnotationGrant) -> Literal["pending", "unresolved", "approved"]:
        task = self._task(task_id)
        self._check_grant(grant, task, ("custodian", "annotator", "adjudicator", "reviewer", "evaluator"))
        if self._approved(task_id):
            approvals = [body for kind, body in self._events(task_id) if kind == "approved"]
            if len(approvals) != 1:
                raise ValueError("approved task lacks exactly one intact audit event")
            table = "approved_gold" if task.kind == "fact" else "approved_pairs"
            row = self._db.execute(
                f"SELECT body, body_sha256 FROM {table} WHERE task_id = ?", (task_id,),
            ).fetchone()
            if (row is None or hashlib.sha256(row["body"]).hexdigest() != row["body_sha256"]
                    or row["body_sha256"] != approvals[0]["record_sha256"]):
                raise ValueError("approved annotation record differs from audit")
            return "approved"
        decisions = self._adjudications(task_id)
        if decisions:
            return "unresolved" if decisions[-1].status == "unresolved" else "pending"
        return "unresolved" if any(
            kind == "review_required" for kind, _body in self._events(task_id)
        ) else "pending"

    def approve(self, task_id: str, *, reviewer_id: str, reviewed_at_utc: datetime,
                approval_reference: str, approval_sha256: str,
                validated: ValidatedSyntheticIncident,
                source_access: Mapping[str, SourceAccess], grant: AnnotationGrant) -> None:
        """Promote a reviewed synthetic unit while retaining every initial record."""

        task = self._task(task_id)
        self._check_grant(grant, task, ("reviewer",))
        if _id(reviewer_id) != grant.principal_id:
            raise PermissionError("reviewer identity differs from grant")
        _utc(reviewed_at_utc)
        _relative_ref(approval_reference)
        _digest(approval_sha256)
        checked = self._verified_incident(validated, source_access)
        if (checked.bundle.incident_id, checked.bundle.tenant_id,
                checked.bundle.evidence_ids, incident_snapshot_sha256(checked),
                source_manifest_set_sha256(source_access), checked.source_candidate_ids) != (
                    task.incident_id, task.tenant_id, task.incident_evidence_ids,
                    task.snapshot_sha256, task.source_manifest_sha256,
                    task.source_candidate_ids):
            raise ValueError("approval incident snapshot changed")
        collection_id, source_references = _source_lineage(source_access)
        if task.lineage_reference != collection_id or task.source_reference not in source_references:
            raise ValueError("approval source or collection reference differs")
        try:
            approval_size, approval_digest = file_size_sha256(
                safe_private_file(self.root, approval_reference))
            blind_size, blind_digest = file_size_sha256(
                safe_private_file(self.root, task.blinding_reference))
        except (OSError, ValueError) as exc:
            raise PermissionError("review or blinding evidence is unavailable") from exc
        if (not approval_size or approval_digest != approval_sha256
                or not blind_size or blind_digest != task.blinding_sha256):
            raise PermissionError("review or blinding evidence is missing or changed")
        judgments = self._judgments(task_id)
        if not judgments or (task.double_annotation_required and len(judgments) < 2):
            raise ValueError("required independent initial judgments are absent")
        if reviewer_id in {item.annotator_id for item in judgments}:
            raise PermissionError("reviewer must be distinct from initial annotators")
        if reviewed_at_utc <= max(item.annotated_at_utc for item in judgments):
            raise ValueError("approval must follow initial judgments")
        decisions = self._adjudications(task_id)
        if decisions and decisions[-1].status == "unresolved":
            raise ValueError("unresolved adjudication cannot be approved")
        compared = {(
            item.label, item.evidence_ids, item.statement,
            item.criticality, item.observability,
        ) for item in judgments}
        disputed = len(compared) > 1 or any(item.needs_review for item in judgments)
        if disputed and (not decisions or decisions[-1].status != "resolved"):
            raise ValueError("disagreement or Needs Review requires resolved adjudication")
        final = decisions[-1] if decisions else judgments[0]
        if final.label is None:
            raise ValueError("approved annotation needs one S/C/I label")
        if reviewed_at_utc <= (final.adjudicated_at_utc if isinstance(final, Adjudication)
                               else final.annotated_at_utc):
            raise ValueError("approval must follow the selected judgment")
        if task.kind == "fact":
            if not all((final.statement, final.criticality, final.observability)):
                raise ValueError("approved fact lacks independent eligibility metadata")
            product = GoldFact(
                fact_id=task.item_id, statement=final.statement,
                criticality=final.criticality, support_status=final.label,
                evidence_ids=final.evidence_ids, observability=final.observability,
                annotation_source="human_reviewed",
            )
            table, identity = "approved_gold", "fact_id"
        else:
            product = EvaluationClaimEvidencePair(
                pair_id=task.item_id, incident_id=task.incident_id,
                tenant_id=task.tenant_id, claim=task.claim,
                evidence_ids=task.evidence_ids, claim_type=task.claim_type,
                label=final.label, annotation_source="human_reviewed",
                claim_source=task.claim_source, annotation_record_id=task.task_id,
            )
            table, identity = "approved_pairs", "pair_id"
        body = canonical_bytes(product.model_dump(mode="json"))
        self._db.execute("BEGIN IMMEDIATE")
        try:
            if self._approved(task_id):
                raise ValueError("annotation was already approved")
            self._db.execute(
                f"INSERT INTO {table} (task_id, tenant_id, incident_id, {identity}, body, body_sha256) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (task.task_id, task.tenant_id, task.incident_id, task.item_id,
                 body, hashlib.sha256(body).hexdigest()),
            )
            self._append(task_id, "approved", {
                "reviewer_id": reviewer_id,
                "reviewed_at_utc": reviewed_at_utc.isoformat(),
                "approval_reference": approval_reference,
                "approval_sha256": approval_sha256,
                "selected_label": final.label,
                "record_sha256": hashlib.sha256(body).hexdigest(),
                "adjudication_required": disputed,
                "snapshot_id": task.snapshot_id,
                "snapshot_sha256": task.snapshot_sha256,
                "guideline_version": task.guideline_version,
            })
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise

    def _approved_integrity(self, task: AnnotationTask, record: bytes,
                            validated: ValidatedSyntheticIncident,
                            source_access: Mapping[str, SourceAccess]) -> None:
        checked = self._verified_incident(validated, source_access)
        if (checked.bundle.tenant_id, checked.bundle.incident_id,
                checked.bundle.evidence_ids, incident_snapshot_sha256(checked),
                source_manifest_set_sha256(source_access), checked.source_candidate_ids) != (
                    task.tenant_id, task.incident_id, task.incident_evidence_ids,
                    task.snapshot_sha256, task.source_manifest_sha256,
                    task.source_candidate_ids):
            raise ValueError("approved annotation refers to a changed incident snapshot")
        collection_id, source_references = _source_lineage(source_access)
        if task.lineage_reference != collection_id or task.source_reference not in source_references:
            raise ValueError("approved annotation source or collection reference differs")
        approvals = [body for kind, body in self._events(task.task_id) if kind == "approved"]
        if len(approvals) != 1:
            raise ValueError("approved annotation lacks exactly one approval event")
        approval = approvals[0]
        if (approval["record_sha256"] != hashlib.sha256(record).hexdigest()
                or approval["snapshot_id"] != task.snapshot_id
                or approval["snapshot_sha256"] != task.snapshot_sha256
                or approval["guideline_version"] != task.guideline_version):
            raise ValueError("approved annotation differs from its audit event")
        try:
            size, digest = file_size_sha256(safe_private_file(
                self.root, approval["approval_reference"]))
            blind_size, blind_digest = file_size_sha256(safe_private_file(
                self.root, task.blinding_reference))
        except (OSError, ValueError) as exc:
            raise PermissionError("approved review or blinding evidence is unavailable") from exc
        if (not size or digest != approval["approval_sha256"]
                or not blind_size or blind_digest != task.blinding_sha256):
            raise PermissionError("approved review or blinding evidence changed")
        self._judgments(task.task_id)
        self._adjudications(task.task_id)

    def read_initial_judgments(self, task_id: str, *,
                               grant: AnnotationGrant) -> tuple[InitialJudgment, ...]:
        task = self._task(task_id)
        self._check_grant(grant, task, ("custodian", "adjudicator", "reviewer", "evaluator"))
        return self._judgments(task_id)

    def audit_history(self, task_id: str, *, grant: AnnotationGrant) -> tuple[tuple[str, dict[str, object]], ...]:
        task = self._task(task_id)
        self._check_grant(grant, task, ("custodian", "adjudicator", "reviewer", "evaluator"))
        self._judgments(task_id)
        self._adjudications(task_id)
        return self._events(task_id)

    def read_gold(self, *, tenant_id: str, incident_id: str,
                  validated: ValidatedSyntheticIncident,
                  source_access: Mapping[str, SourceAccess],
                  grant: AnnotationGrant) -> EvaluationGoldRecord:
        """Restricted pilot evaluation read; development and held-out are denied."""

        if not isinstance(grant, AnnotationGrant) or grant.role not in ("custodian", "evaluator"):
            raise PermissionError("evaluation gold is unavailable to inference/development")
        if (tenant_id, incident_id) != (grant.tenant_id, grant.incident_id):
            raise PermissionError("gold read exceeds the granted incident/tenant")
        rows = self._db.execute(
            "SELECT task_id, body, body_sha256 FROM approved_gold WHERE tenant_id = ? "
            "AND incident_id = ? ORDER BY fact_id", (tenant_id, incident_id),
        ).fetchall()
        if not rows:
            raise KeyError((tenant_id, incident_id))
        facts: list[GoldFact] = []
        incident_evidence_ids: tuple[str, ...] | None = None
        for row in rows:
            task = self._task(row["task_id"])
            self._check_grant(grant, task, ("custodian", "evaluator"))
            if not self._approved(task.task_id) or task.kind != "fact":
                raise ValueError("gold row lacks approved annotation audit")
            if incident_evidence_ids is None:
                incident_evidence_ids = task.incident_evidence_ids
            elif incident_evidence_ids != task.incident_evidence_ids:
                raise ValueError("gold facts use different incident snapshots")
            if hashlib.sha256(row["body"]).hexdigest() != row["body_sha256"]:
                raise ValueError("approved gold bytes changed")
            self._approved_integrity(task, row["body"], validated, source_access)
            fact = GoldFact.model_validate(json.loads(row["body"]))
            if (canonical_bytes(fact.model_dump(mode="json")) != row["body"]
                    or fact.fact_id != task.item_id
                    or fact.support_status != next(body["selected_label"] for kind, body
                                                  in self._events(task.task_id) if kind == "approved")):
                raise ValueError("approved gold is not canonical")
            facts.append(fact)
        return EvaluationGoldRecord(
            incident_id=incident_id, tenant_id=tenant_id,
            evidence_ids=incident_evidence_ids, gold_facts=tuple(facts),
        )

    def read_pairs(self, *, tenant_id: str, incident_id: str,
                   validated: ValidatedSyntheticIncident,
                   source_access: Mapping[str, SourceAccess],
                   grant: AnnotationGrant) -> tuple[EvaluationClaimEvidencePair, ...]:
        if not isinstance(grant, AnnotationGrant) or grant.role not in ("custodian", "evaluator"):
            raise PermissionError("evaluation pairs are unavailable to inference/development")
        if (tenant_id, incident_id) != (grant.tenant_id, grant.incident_id):
            raise PermissionError("pair read exceeds the granted incident/tenant")
        rows = self._db.execute(
            "SELECT task_id, body, body_sha256 FROM approved_pairs WHERE tenant_id = ? "
            "AND incident_id = ? ORDER BY pair_id", (tenant_id, incident_id),
        ).fetchall()
        if not rows:
            raise KeyError((tenant_id, incident_id))
        pairs: list[EvaluationClaimEvidencePair] = []
        for row in rows:
            task = self._task(row["task_id"])
            self._check_grant(grant, task, ("custodian", "evaluator"))
            if not self._approved(task.task_id) or task.kind != "pair":
                raise ValueError("pair row lacks approved annotation audit")
            if hashlib.sha256(row["body"]).hexdigest() != row["body_sha256"]:
                raise ValueError("approved pair bytes changed")
            self._approved_integrity(task, row["body"], validated, source_access)
            pair = EvaluationClaimEvidencePair.model_validate(json.loads(row["body"]))
            if (canonical_bytes(pair.model_dump(mode="json")) != row["body"]
                    or pair.annotation_record_id != task.task_id
                    or pair.pair_id != task.item_id or pair.claim != task.claim
                    or pair.label != next(body["selected_label"] for kind, body
                                          in self._events(task.task_id) if kind == "approved")):
                raise ValueError("approved pair is not bound to its audit task")
            pairs.append(pair)
        return tuple(pairs)
