"""D-021 durable ZIP/JSONL identity ledger for separately authorized A sources.

The ledger is an append-only index, not an Environment A grant. Every operation
rechecks D-020's exact source decision, a separately pinned scope review, the
registered artifact bytes, and the caller's independently preserved audit head.
The event files contain digests and locators, never raw event text or gold.
Only the reviewed ZIP/JSONL framing is supported here; other D-021 profiles
remain blocked until a corresponding replay adapter is implemented and tested.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.otrf_replay_preview import (
    PreparedOccurrence, QuarantinedOccurrence, replay_jsonl_occurrence,
    validate_zip_member,
)
from egis_soc.sources.real_identity_preview import POLICY_VERSION, preview_scoped_id, preview_source_id
from egis_soc.schemas import EvidenceEvent
from egis_soc.solo_development_authorization import verify_solo_development_authorization
from egis_soc.source_registry import (
    SourceRegistry, _is_link, _reject_link_ancestors, file_size_sha256,
    safe_private_file,
)


_SHA = re.compile(r"[0-9a-f]{64}\Z")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9._-]{0,63}\Z")
_EVENT_NAME = re.compile(r"([0-9]{6})-([0-9a-f]{64})\.json\Z")
OUTER_JSONL_PARSER_REVISION = "d021-jsonl-outer-v1"
_SCOPE_FIELDS = frozenset({
    "version", "candidate_id", "tenant_id", "incident_id", "partition",
    "source_manifest_sha256", "solo_decision_sha256", "artifact_sha256",
    "boundary_reference", "boundary_sha256", "reviewer_id", "reviewed_at_utc",
    "alert_ids", "evidence_ids", "run_id", "start_utc", "end_utc",
})
_TRANSITION_REVIEW_FIELDS = frozenset({
    "version", "action", "actor_id", "at_utc", "reason_code",
    "source_id", "previous_evidence_id", "evidence_id",
    "previous_scope_review_sha256", "scope_review_sha256",
    "authorization_head_sha256", "expected_audit_head_sha256",
})
_AUDIT_FIELDS = frozenset({
    "version", "sequence", "predecessor_sha256", "action", "actor_id",
    "at_utc", "source_payload", "source_id", "evidence_id", "tenant_id",
    "incident_id", "source_manifest_sha256", "authorization_head_sha256",
    "scope_review_sha256", "parser_revision", "event_sha256",
    "raw_message_ref",
})
_TRANSITION_FIELDS = frozenset({
    "version", "sequence", "predecessor_sha256", "action", "actor_id",
    "at_utc", "source_payload", "source_id", "previous_evidence_id",
    "evidence_id", "tenant_id", "incident_id", "source_manifest_sha256",
    "authorization_head_sha256", "previous_scope_review_sha256",
    "scope_review_sha256", "parser_revision", "event_sha256",
    "raw_message_ref", "review_reference", "review_sha256", "reason_code",
})
_QUARANTINE_FIELDS = frozenset({
    "version", "sequence", "predecessor_sha256", "action", "actor_id",
    "at_utc", "source_payload", "source_id", "attempted_evidence_id",
    "prior_evidence_id", "tenant_id", "incident_id",
    "authorization_head_sha256", "scope_review_sha256", "reason_code",
})


class LedgerError(ValueError):
    """Ledger integrity or replay failed closed."""


class QuarantinedAllocation(LedgerError):
    """A verified conflicting request was audit-logged without a binding."""

    def __init__(self, reason_code: str, audit_head_sha256: str):
        super().__init__(reason_code)
        self.reason_code = reason_code
        self.audit_head_sha256 = audit_head_sha256


def _sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _json_unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise LedgerError("duplicate_json_key")
        result[key] = value
    return result


def _read_canonical(content: bytes) -> dict[str, object]:
    try:
        value = json.loads(content.decode("utf-8"), object_pairs_hook=_json_unique)
        if type(value) is not dict or canonical_bytes(value) != content:
            raise LedgerError("noncanonical_json")
        return value
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
        if isinstance(exc, LedgerError):
            raise
        raise LedgerError("invalid_canonical_json") from exc


def _text(value: object) -> str:
    if type(value) is not str or not value or value != value.strip():
        raise LedgerError("invalid_review_text")
    return value


@dataclass(frozen=True, slots=True)
class ScopeReview:
    candidate_id: str
    tenant_id: str
    incident_id: str
    partition: Literal["train", "validation"]
    source_manifest_sha256: str
    solo_decision_sha256: str
    artifact_sha256: str
    boundary_reference: str
    boundary_sha256: str
    reviewer_id: str
    reviewed_at_utc: str
    alert_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    run_id: str
    start_utc: datetime
    end_utc: datetime


def _load_scope_review(
    private_root: Path, reference: str, expected_sha256: str, *,
    registry: SourceRegistry, candidate_id: str, decision_head: str,
    partition: Literal["train", "validation"], owner_id: str,
    boundary_reference: str, boundary_sha256: str,
) -> ScopeReview:
    if not _SHA.fullmatch(expected_sha256):
        raise PermissionError("scope review needs an independently pinned head")
    content = safe_private_file(private_root, reference).read_bytes()
    if _sha(content) != expected_sha256:
        raise PermissionError("scope review differs from trusted head")
    data = _read_canonical(content)
    if set(data) != _SCOPE_FIELDS or data.get("version") != "d021-scope-review-2":
        raise PermissionError("scope review schema differs")
    for key in ("candidate_id", "tenant_id", "incident_id", "reviewer_id",
                "run_id", "boundary_reference", "reviewed_at_utc"):
        _text(data[key])
    if (not _NAME.fullmatch(data["tenant_id"])
            or not _NAME.fullmatch(data["incident_id"])
            or data["candidate_id"] != candidate_id
            or data["partition"] != partition
            or data["source_manifest_sha256"] != registry.sha256
            or data["solo_decision_sha256"] != decision_head
            or data["artifact_sha256"] != registry.get(candidate_id).persisted_sha256
            or data["boundary_reference"] != boundary_reference
            or data["boundary_sha256"] != boundary_sha256
            or data["reviewer_id"] != owner_id
            or data["run_id"] != registry.get(candidate_id).run_id):
        raise PermissionError("scope review is not bound to current source and owner")
    try:
        reviewed_at = datetime.fromisoformat(data["reviewed_at_utc"])
    except ValueError as exc:
        raise PermissionError("scope review timestamp invalid") from exc
    if reviewed_at.tzinfo is None or reviewed_at.utcoffset() != timedelta(0):
        raise PermissionError("scope review timestamp must be UTC")
    try:
        start = datetime.fromisoformat(data["start_utc"])
        end = datetime.fromisoformat(data["end_utc"])
    except (TypeError, ValueError) as exc:
        raise PermissionError("reviewed incident window invalid") from exc
    if (start.tzinfo is None or end.tzinfo is None
            or start.utcoffset() != timedelta(0)
            or end.utcoffset() != timedelta(0) or start > end):
        raise PermissionError("reviewed incident window must be ordered UTC")
    alerts = data["alert_ids"]
    if (type(alerts) is not list or not alerts
            or any(type(item) is not str or not _NAME.fullmatch(item) for item in alerts)
            or len(set(alerts)) != len(alerts)):
        raise PermissionError("scope review needs unique alert references")
    evidence_ids = data["evidence_ids"]
    if (type(evidence_ids) is not list or not evidence_ids
            or any(type(item) is not str or not re.fullmatch(
                r"REAL-EV1-[A-Z2-7]{52}", item) for item in evidence_ids)
            or len(set(evidence_ids)) != len(evidence_ids)):
        raise PermissionError("scope review needs unique real evidence IDs")
    size, digest = file_size_sha256(safe_private_file(private_root, boundary_reference))
    if not size or digest != boundary_sha256:
        raise PermissionError("reviewed boundary evidence changed")
    return ScopeReview(candidate_id, data["tenant_id"], data["incident_id"],
                       partition, registry.sha256, decision_head,
                       data["artifact_sha256"], boundary_reference,
                       boundary_sha256, owner_id, data["reviewed_at_utc"],
                       tuple(alerts), tuple(evidence_ids), data["run_id"], start, end)


@dataclass(frozen=True, slots=True)
class Allocation:
    source_id: str
    evidence_id: str
    audit_head_sha256: str
    newly_allocated: bool
    active: bool = True


def _load_transition_review(
    private_root: Path, reference: str, expected_sha256: str, *,
    action: Literal["correct", "revoke"], actor_id: str, at_utc: datetime,
    source_id: str, previous_evidence_id: str, evidence_id: str | None,
    previous_scope_sha256: str, scope_sha256: str,
    authorization_head_sha256: str, expected_audit_head_sha256: str,
) -> str:
    if not _SHA.fullmatch(expected_sha256):
        raise PermissionError("transition review needs an independently pinned digest")
    content = safe_private_file(private_root, reference).read_bytes()
    if _sha(content) != expected_sha256:
        raise PermissionError("transition review differs from trusted digest")
    review = _read_canonical(content)
    if (set(review) != _TRANSITION_REVIEW_FIELDS
            or review["version"] != "d021-transition-review-1"
            or review["action"] != action
            or review["actor_id"] != actor_id
            or review["at_utc"] != at_utc.astimezone(timezone.utc).isoformat()
            or review["source_id"] != source_id
            or review["previous_evidence_id"] != previous_evidence_id
            or review["evidence_id"] != evidence_id
            or review["previous_scope_review_sha256"] != previous_scope_sha256
            or review["scope_review_sha256"] != scope_sha256
            or review["authorization_head_sha256"] != authorization_head_sha256
            or review["expected_audit_head_sha256"] != expected_audit_head_sha256
            or not _NAME.fullmatch(_text(review["reason_code"]))):
        raise PermissionError("transition review does not bind the exact action")
    return review["reason_code"]


class RealEvidenceLedger:
    """Replayable append-only identity index; external head custody is required."""

    def __init__(self, ledger_root: Path):
        _reject_link_ancestors(ledger_root)
        self.root = ledger_root
        self.events = ledger_root / "events"
        if (not ledger_root.is_dir() or not self.events.is_dir()
                or _is_link(ledger_root) or _is_link(self.events)):
            raise LedgerError("ledger directories must preexist under owner custody")

    def _chain(self, trusted_head_sha256: str | None, *, writing: bool = False
               ) -> tuple[list[dict[str, object]], str | None]:
        if trusted_head_sha256 is not None and not _SHA.fullmatch(trusted_head_sha256):
            raise LedgerError("invalid_trusted_head")
        paths = tuple(self.events.iterdir())
        if (not writing and (self.root / ".writer.lock").exists()) or any(
                _is_link(path) or not path.is_file() or not _EVENT_NAME.fullmatch(path.name)
                for path in paths):
            raise LedgerError("orphan_lock_or_unsafe_audit_file")
        if any(path.name.startswith(".pending-") for path in self.root.iterdir()):
            raise LedgerError("orphan_pending_audit_file")
        events: list[dict[str, object]] = []
        predecessor: str | None = None
        originals: dict[str, dict[str, object]] = {}
        active: dict[str, dict[str, object] | None] = {}
        seen_evidence: set[str] = set()
        seen_locators: dict[tuple[object, ...], str] = {}
        for sequence, path in enumerate(sorted(paths), 1):
            match = _EVENT_NAME.fullmatch(path.name)
            assert match is not None
            content = path.read_bytes()
            digest = _sha(content)
            event = _read_canonical(content)
            action = event.get("action")
            expected_fields = (_AUDIT_FIELDS if action == "allocate" else
                               _TRANSITION_FIELDS if action in ("correct", "revoke") else
                               _QUARANTINE_FIELDS if action == "quarantine" else frozenset())
            expected_version = ("d021-real-ledger-1" if action == "allocate" else
                                "d021-real-transition-1" if action in ("correct", "revoke") else
                                "d021-real-quarantine-1")
            if (int(match.group(1)) != sequence or match.group(2) != digest
                    or set(event) != expected_fields
                    or event["version"] != expected_version
                    or type(event["sequence"]) is not int
                    or event["sequence"] != sequence
                    or event["predecessor_sha256"] != predecessor):
                raise LedgerError("audit_sequence_or_digest_mismatch")
            try:
                action_time = datetime.fromisoformat(event["at_utc"])
            except (TypeError, ValueError) as exc:
                raise LedgerError("audit_action_time_invalid") from exc
            if (action_time.tzinfo is None or action_time.utcoffset() != timedelta(0)
                    or not _text(event["actor_id"])):
                raise LedgerError("audit_actor_or_time_invalid")
            payload = event["source_payload"]
            if (type(payload) is not dict
                    or preview_source_id(payload) != event["source_id"]
                    or any(not _SHA.fullmatch(event[key]) for key in (
                        ("source_manifest_sha256", "authorization_head_sha256",
                         "scope_review_sha256", "event_sha256") if action != "quarantine"
                        else ("authorization_head_sha256", "scope_review_sha256")))):
                raise LedgerError("audit_identity_or_provenance_mismatch")
            source_id = event["source_id"]
            locator = (payload["candidate_id"], payload["artifact_sha256"],
                       payload["member_name"], payload["ordinal"],
                       payload["byte_offset"])
            if action == "quarantine":
                expected_prior = active.get(source_id)
                if (event["reason_code"] not in {
                        "duplicate_locator_with_changed_source", "source_already_bound",
                        "scoped_digest_collision"}
                        or event["prior_evidence_id"] != (
                            expected_prior["evidence_id"] if expected_prior else None)
                        or event["attempted_evidence_id"] != preview_scoped_id({
                            "policy_version": POLICY_VERSION,
                            "source_event_key": source_id,
                            "tenant_id": event["tenant_id"],
                            "incident_id": event["incident_id"],
                        })
                        or (event["reason_code"] == "source_already_bound"
                            and source_id not in originals)
                        or (event["reason_code"] == "duplicate_locator_with_changed_source"
                            and (locator not in seen_locators
                                 or seen_locators[locator] == source_id))
                        or (event["reason_code"] == "scoped_digest_collision"
                            and event["attempted_evidence_id"] not in seen_evidence)):
                    raise LedgerError("invalid_quarantine_event")
            elif action == "allocate":
                evidence_id = event["evidence_id"]
                if (event["raw_message_ref"] != "real-occurrence:" + source_id
                        or evidence_id != preview_scoped_id({
                            "policy_version": POLICY_VERSION,
                            "source_event_key": source_id,
                            "tenant_id": event["tenant_id"],
                            "incident_id": event["incident_id"],
                        }) or source_id in originals or evidence_id in seen_evidence
                        or locator in seen_locators):
                    raise LedgerError("audit_duplicate_or_collision")
                originals[source_id] = event
                active[source_id] = event
                seen_evidence.add(evidence_id)
                seen_locators[locator] = source_id
            else:
                current = active.get(source_id)
                original = originals.get(source_id)
                if (current is None or original is None
                        or payload != original["source_payload"]
                        or event["previous_evidence_id"] != current["evidence_id"]
                        or event["previous_scope_review_sha256"] != current["scope_review_sha256"]
                        or event["raw_message_ref"] != "real-occurrence:" + source_id
                        or event["source_manifest_sha256"] != current["source_manifest_sha256"]
                        or event["authorization_head_sha256"] != current["authorization_head_sha256"]
                        or event["parser_revision"] != current["parser_revision"]
                        or not _text(event["review_reference"])
                        or not _SHA.fullmatch(event["review_sha256"])
                        or not _text(event["reason_code"])):
                    raise LedgerError("invalid_transition_predecessor")
                if action == "correct":
                    evidence_id = event["evidence_id"]
                    if (evidence_id in seen_evidence
                            or evidence_id != preview_scoped_id({
                                "policy_version": POLICY_VERSION,
                                "source_event_key": source_id,
                                "tenant_id": event["tenant_id"],
                                "incident_id": event["incident_id"],
                            }) or event["scope_review_sha256"] == current["scope_review_sha256"]):
                        raise LedgerError("invalid_corrected_binding")
                    seen_evidence.add(evidence_id)
                    active[source_id] = event
                else:
                    if (event["evidence_id"] is not None
                            or event["scope_review_sha256"] != current["scope_review_sha256"]
                            or event["event_sha256"] != current["event_sha256"]
                            or (event["tenant_id"], event["incident_id"]) !=
                            (current["tenant_id"], current["incident_id"])):
                        raise LedgerError("invalid_revocation")
                    active[source_id] = None
            events.append(event)
            predecessor = digest
        if predecessor != trusted_head_sha256:
            raise LedgerError("stale_or_unanchored_audit_head")
        return events, predecessor

    @staticmethod
    def _active_event(events: list[dict[str, object]], source_id: str
                      ) -> dict[str, object] | None:
        active: dict[str, object] | None = None
        for item in events:
            if item["source_id"] != source_id:
                continue
            if item["action"] in ("allocate", "correct"):
                active = item
            elif item["action"] == "revoke":
                active = None
        return active

    def verify_head(self, trusted_head_sha256: str | None) -> int:
        """Verify the complete private chain against an independently held head."""
        return len(self._chain(trusted_head_sha256)[0])

    @staticmethod
    def _verify_transition_reviews(events: list[dict[str, object]],
                                   source_private_root: Path) -> None:
        for item in events:
            if item["action"] not in ("correct", "revoke"):
                continue
            _load_transition_review(
                source_private_root, item["review_reference"],
                item["review_sha256"], action=item["action"],
                actor_id=item["actor_id"],
                at_utc=datetime.fromisoformat(item["at_utc"]),
                source_id=item["source_id"],
                previous_evidence_id=item["previous_evidence_id"],
                evidence_id=item["evidence_id"],
                previous_scope_sha256=item["previous_scope_review_sha256"],
                scope_sha256=item["scope_review_sha256"],
                authorization_head_sha256=item["authorization_head_sha256"],
                expected_audit_head_sha256=item["predecessor_sha256"],
            )

    def _append(self, event: dict[str, object]) -> str:
        content = canonical_bytes(event)
        digest = _sha(content)
        target = self.events / f"{event['sequence']:06d}-{digest}.json"
        staged: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.root, prefix=".pending-",
                                             delete=False) as stream:
                staged = Path(stream.name)
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if staged.read_bytes() != content or target.exists():
                raise LedgerError("staged_audit_changed_or_target_exists")
            os.link(staged, target)
        finally:
            if staged is not None:
                staged.unlink(missing_ok=True)
        return digest

    @staticmethod
    def _matches_binding(
        stored: dict[str, object] | None, *, source_id: str, evidence_id: str,
        payload: dict[str, object], event_sha: str, manifest_sha: str,
        decision_sha: str, scope_sha: str, parser_revision: str,
    ) -> bool:
        return bool(stored is not None
                    and stored["source_id"] == source_id
                    and stored["evidence_id"] == evidence_id
                    and stored["source_payload"] == payload
                    and stored["event_sha256"] == event_sha
                    and stored["source_manifest_sha256"] == manifest_sha
                    and stored["authorization_head_sha256"] == decision_sha
                    and stored["scope_review_sha256"] == scope_sha
                    and stored["parser_revision"] == parser_revision)

    def _quarantine_conflict(
        self, events: list[dict[str, object]], head: str | None, *,
        reason_code: str, actor_id: str, at_utc: datetime,
        payload: dict[str, object], source_id: str, evidence_id: str,
        prior_evidence_id: str | None, tenant_id: str, incident_id: str,
        authorization_head_sha256: str, scope_review_sha256: str,
    ) -> QuarantinedAllocation:
        if events and events[-1]["action"] == "quarantine" and all(
                events[-1][field] == value for field, value in (
                    ("reason_code", reason_code), ("source_payload", payload),
                    ("attempted_evidence_id", evidence_id),
                    ("prior_evidence_id", prior_evidence_id),
                    ("scope_review_sha256", scope_review_sha256))):
            assert head is not None
            return QuarantinedAllocation(reason_code, head)
        audit = {
            "version": "d021-real-quarantine-1", "sequence": len(events) + 1,
            "predecessor_sha256": head, "action": "quarantine",
            "actor_id": actor_id, "at_utc": at_utc.astimezone(timezone.utc).isoformat(),
            "source_payload": payload, "source_id": source_id,
            "attempted_evidence_id": evidence_id,
            "prior_evidence_id": prior_evidence_id,
            "tenant_id": tenant_id, "incident_id": incident_id,
            "authorization_head_sha256": authorization_head_sha256,
            "scope_review_sha256": scope_review_sha256,
            "reason_code": reason_code,
        }
        return QuarantinedAllocation(reason_code, self._append(audit))

    def allocate_zip_jsonl(
        self, *, registry: SourceRegistry, candidate_id: str,
        source_private_root: Path, raw_root: Path,
        trusted_solo_head_sha256: str, partition: Literal["train", "validation"],
        scope_review_reference: str, trusted_scope_sha256: str,
        trusted_audit_head_sha256: str | None, member_name: str,
        member_sha256: str, ordinal: int, byte_offset: int, byte_length: int,
        raw_sha256: str, event: EvidenceEvent, parser_revision: str,
        actor_id: str, at_utc: datetime, permit_new: bool = True,
        transition_action: Literal["correct", "revoke"] | None = None,
        transition_review_reference: str | None = None,
        trusted_transition_sha256: str | None = None,
        previous_evidence_id: str | None = None,
    ) -> Allocation:
        """Allocate after source, scope, byte replay, W1 and head checks.

        The caller must preserve the returned head independently before its
        next operation. An interrupted publication leaves an orphan and fails
        closed; it cannot silently roll back or reuse an identity.
        """
        if partition not in ("train", "validation") or type(event) is not EvidenceEvent:
            raise PermissionError("only schema-valid A development events are accepted")
        decision = verify_solo_development_authorization(
            registry, candidate_id, private_root=source_private_root,
            raw_root=raw_root, trusted_head_sha256=trusted_solo_head_sha256,
            partition=partition,
        )
        review = _load_scope_review(
            source_private_root, scope_review_reference, trusted_scope_sha256,
            registry=registry, candidate_id=candidate_id,
            decision_head=decision.sha256, partition=partition,
            owner_id=decision.owner_id, boundary_reference=decision.boundary_reference,
            boundary_sha256=decision.boundary_sha256,
        )
        record = registry.get(candidate_id)
        if (record.raw_artifact_ref is None or record.persisted_sha256 is None
                or not re.fullmatch(r"[0-9a-f]{40}", record.upstream_revision)):
            raise PermissionError("registered source lacks pinned OTRF artifact")
        expected_url = ("https://raw.githubusercontent.com/OTRF/Security-Datasets/"
                        + record.upstream_revision + "/")
        if not record.artifact_reference.startswith(expected_url):
            raise PermissionError("source artifact is not an exact pinned OTRF URL")
        artifact_path = record.artifact_reference[len(expected_url):]
        archive_bytes = safe_private_file(raw_root, record.raw_artifact_ref).read_bytes()
        member = validate_zip_member(
            archive_bytes, artifact_path=artifact_path,
            upstream_revision=record.upstream_revision,
            expected_artifact_sha256=record.persisted_sha256,
            member_name=member_name, expected_member_sha256=member_sha256,
        )
        occurrence = replay_jsonl_occurrence(
            member, candidate_id=candidate_id, ordinal=ordinal,
            byte_offset=byte_offset, byte_length=byte_length,
            expected_raw_sha256=raw_sha256,
        )
        if type(occurrence) is QuarantinedOccurrence:
            raise LedgerError("quarantined_source_occurrence:" + occurrence.reason_code)
        assert isinstance(occurrence, PreparedOccurrence)
        source_id = preview_source_id(occurrence.locator.source_payload())
        evidence_id = preview_scoped_id({
            "policy_version": POLICY_VERSION, "source_event_key": source_id,
            "tenant_id": review.tenant_id, "incident_id": review.incident_id,
        })
        if evidence_id not in review.evidence_ids:
            raise PermissionError("source occurrence is outside reviewed evidence membership")
        raw_ref = "real-occurrence:" + source_id
        # This deliberately narrow parser profile copies the exact outer
        # JSON object. It cannot certify source-specific timestamp semantics,
        # embedded XML meaning, or a security conclusion from the record.
        outer_view = json.loads(occurrence.raw_bytes)
        if (event.evidence_id != evidence_id or event.tenant_id != review.tenant_id
                or event.incident_id != review.incident_id
                or not review.start_utc <= event.provenance.timestamp_utc <= review.end_utc
                or event.provenance.source != candidate_id
                or event.provenance.sha256 != raw_sha256
                or event.provenance.raw_message_ref != raw_ref
                or event.provenance.raw_message != occurrence.raw_bytes.decode("utf-8")
                or event.provenance.acquisition_method != record.acquisition_method
                or event.model_dump(mode="json")["normalized_fields"] != outer_view):
            raise PermissionError("W1 event does not match replayed source and reviewed scope")
        if (parser_revision != OUTER_JSONL_PARSER_REVISION
                or _text(actor_id) != decision.owner_id
                or type(at_utc) is not datetime
                or at_utc.tzinfo is None or at_utc.utcoffset() is None
                or at_utc < decision.decided_at_utc
                or at_utc < datetime.fromisoformat(review.reviewed_at_utc)):
            raise LedgerError("invalid_parser_actor_or_time")
        event_sha = _sha(canonical_bytes(event.model_dump(mode="json")))
        payload = occurrence.locator.source_payload()
        if (transition_action not in (None, "correct", "revoke")
                or (transition_action is not None and not permit_new)):
            raise PermissionError("unsupported or read-only transition request")
        if transition_action is None and not permit_new:
            events, head = self._chain(trusted_audit_head_sha256)
            self._verify_transition_reviews(events, source_private_root)
            current = self._active_event(events, source_id)
            if not self._matches_binding(
                    current, source_id=source_id, evidence_id=evidence_id,
                    payload=payload, event_sha=event_sha,
                    manifest_sha=registry.sha256, decision_sha=decision.sha256,
                    scope_sha=trusted_scope_sha256, parser_revision=parser_revision):
                raise PermissionError("unknown, revoked or cross-scope evidence")
            # Recheck the externally pinned snapshot after verification; no
            # write lock or allocation is created on this resolver path.
            self._chain(trusted_audit_head_sha256)
            if verify_solo_development_authorization(
                    registry, candidate_id, private_root=source_private_root,
                    raw_root=raw_root, trusted_head_sha256=trusted_solo_head_sha256,
                    partition=partition).sha256 != decision.sha256:
                raise PermissionError("source authorization changed during resolution")
            assert head is not None
            return Allocation(source_id, evidence_id, head, False)
        lock = self.root / ".writer.lock"
        try:
            descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError as exc:
            raise LedgerError("concurrent_or_orphan_writer_lock") from exc
        try:
            os.close(descriptor)
            events, head = self._chain(trusted_audit_head_sha256, writing=True)
            self._verify_transition_reviews(events, source_private_root)
            if verify_solo_development_authorization(
                    registry, candidate_id, private_root=source_private_root,
                    raw_root=raw_root, trusted_head_sha256=trusted_solo_head_sha256,
                    partition=partition).sha256 != decision.sha256:
                raise PermissionError("source authorization changed before publication")
            locator = (candidate_id, record.persisted_sha256, member_name,
                       ordinal, byte_offset)
            current = self._active_event(events, source_id)
            if transition_action is not None:
                if (transition_review_reference is None or trusted_transition_sha256 is None
                        or previous_evidence_id is None or head is None):
                    raise PermissionError("transition needs exact prior binding and review")
                if (events and events[-1]["action"] == transition_action
                        and events[-1].get("review_sha256") == trusted_transition_sha256
                        and events[-1]["source_id"] == source_id
                        and events[-1]["previous_evidence_id"] == previous_evidence_id
                        and events[-1]["evidence_id"] == (
                            evidence_id if transition_action == "correct" else None)
                        and events[-1]["source_payload"] == payload
                        and events[-1]["event_sha256"] == event_sha
                        and events[-1]["scope_review_sha256"] == trusted_scope_sha256
                        and events[-1]["review_reference"] == transition_review_reference):
                    _load_transition_review(
                        source_private_root, transition_review_reference,
                        trusted_transition_sha256, action=transition_action,
                        actor_id=actor_id, at_utc=at_utc, source_id=source_id,
                        previous_evidence_id=previous_evidence_id,
                        evidence_id=evidence_id if transition_action == "correct" else None,
                        previous_scope_sha256=events[-1]["previous_scope_review_sha256"],
                        scope_sha256=trusted_scope_sha256,
                        authorization_head_sha256=decision.sha256,
                        expected_audit_head_sha256=events[-1]["predecessor_sha256"],
                    )
                    return Allocation(source_id, previous_evidence_id if
                                      transition_action == "revoke" else evidence_id,
                                      head, False, transition_action == "correct")
                if current is None or current["evidence_id"] != previous_evidence_id:
                    raise PermissionError("transition predecessor is not active")
                new_evidence_id = evidence_id if transition_action == "correct" else None
                if transition_action == "revoke" and not self._matches_binding(
                        current, source_id=source_id, evidence_id=evidence_id,
                        payload=payload, event_sha=event_sha,
                        manifest_sha=registry.sha256, decision_sha=decision.sha256,
                        scope_sha=trusted_scope_sha256,
                        parser_revision=parser_revision):
                    raise PermissionError("revocation must replay the active binding")
                if (transition_action == "correct"
                        and (current["scope_review_sha256"] == trusted_scope_sha256
                             or any(item.get("evidence_id") == evidence_id for item in events))):
                    raise PermissionError("correction needs a new reviewed scope and ID")
                reason = _load_transition_review(
                    source_private_root, transition_review_reference,
                    trusted_transition_sha256, action=transition_action,
                    actor_id=actor_id, at_utc=at_utc, source_id=source_id,
                    previous_evidence_id=previous_evidence_id,
                    evidence_id=new_evidence_id,
                    previous_scope_sha256=current["scope_review_sha256"],
                    scope_sha256=trusted_scope_sha256,
                    authorization_head_sha256=decision.sha256,
                    expected_audit_head_sha256=head,
                )
                transition = {
                    "version": "d021-real-transition-1", "sequence": len(events) + 1,
                    "predecessor_sha256": head, "action": transition_action,
                    "actor_id": actor_id,
                    "at_utc": at_utc.astimezone(timezone.utc).isoformat(),
                    "source_payload": payload, "source_id": source_id,
                    "previous_evidence_id": previous_evidence_id,
                    "evidence_id": new_evidence_id,
                    "tenant_id": review.tenant_id, "incident_id": review.incident_id,
                    "source_manifest_sha256": registry.sha256,
                    "authorization_head_sha256": decision.sha256,
                    "previous_scope_review_sha256": current["scope_review_sha256"],
                    "scope_review_sha256": trusted_scope_sha256,
                    "parser_revision": parser_revision, "event_sha256": event_sha,
                    "raw_message_ref": raw_ref,
                    "review_reference": transition_review_reference,
                    "review_sha256": trusted_transition_sha256,
                    "reason_code": reason,
                }
                new_head = self._append(transition)
                return Allocation(source_id, previous_evidence_id if
                                  transition_action == "revoke" else evidence_id,
                                  new_head, transition_action == "correct",
                                  transition_action == "correct")
            if current is not None and self._matches_binding(
                    current, source_id=source_id, evidence_id=evidence_id,
                    payload=payload, event_sha=event_sha,
                    manifest_sha=registry.sha256, decision_sha=decision.sha256,
                    scope_sha=trusted_scope_sha256, parser_revision=parser_revision):
                assert head is not None
                return Allocation(source_id, evidence_id, head, False)
            accepted = [item for item in events if item["action"] in
                        ("allocate", "correct")]
            duplicate_locator = any(
                (item["source_payload"]["candidate_id"],
                 item["source_payload"]["artifact_sha256"],
                 item["source_payload"]["member_name"],
                 item["source_payload"]["ordinal"],
                 item["source_payload"]["byte_offset"]) == locator
                and item["source_id"] != source_id for item in accepted)
            reason = ("duplicate_locator_with_changed_source" if duplicate_locator else
                      "source_already_bound" if any(item["source_id"] == source_id
                                                    for item in accepted) else
                      "scoped_digest_collision" if any(item["evidence_id"] == evidence_id
                                                       for item in accepted) else None)
            if reason is not None:
                raise self._quarantine_conflict(
                    events, head, reason_code=reason, actor_id=actor_id,
                    at_utc=at_utc, payload=payload, source_id=source_id,
                    evidence_id=evidence_id,
                    prior_evidence_id=current["evidence_id"] if current else None,
                    tenant_id=review.tenant_id, incident_id=review.incident_id,
                    authorization_head_sha256=decision.sha256,
                    scope_review_sha256=trusted_scope_sha256,
                )
            audit = {
                "version": "d021-real-ledger-1", "sequence": len(events) + 1,
                "predecessor_sha256": head, "action": "allocate",
                "actor_id": actor_id, "at_utc": at_utc.astimezone(timezone.utc).isoformat(),
                "source_payload": payload, "source_id": source_id,
                "evidence_id": evidence_id, "tenant_id": review.tenant_id,
                "incident_id": review.incident_id,
                "source_manifest_sha256": registry.sha256,
                "authorization_head_sha256": decision.sha256,
                "scope_review_sha256": trusted_scope_sha256,
                "parser_revision": parser_revision, "event_sha256": event_sha,
                "raw_message_ref": raw_ref,
            }
            new_head = self._append(audit)
            return Allocation(source_id, evidence_id, new_head, True)
        finally:
            lock.unlink(missing_ok=True)
