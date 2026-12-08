"""W2-03 synthetic accepted-event index with authoritative parser replay.

This is not a production evidence-ID policy. The host still owns ACLs, trusted
authorization heads, incident review and any future real-data namespace.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from pathlib import Path
from typing import Literal

from egis_soc.evidence.canonical_ingestion import (
    CanonicalHandoff, ScopedSourceRecord, SourceLineLocator,
    normalize_bound_o5_record, normalize_registered_line,
)
from egis_soc.evidence.evidence_identity import (
    EvidenceIdentity, IdentityInputs, SyntheticIdentityPolicy,
    SYNTHETIC_IDENTITY_VERSION,
)
from egis_soc.evidence.evidence_store import SyntheticEvidenceStore
from egis_soc.ingestion import PARSER_REVISION, SPLUNK_PARSER_REVISION, RecordContext, _source_gate
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.o5_adapter import MAX_ARCHIVE_BYTES, stage_o5_archive
from egis_soc.sources.o5_binding import SyntheticO5BindingBridge
from egis_soc.schemas import EvidenceEvent
from egis_soc.sources.source_authorization import verify_source_authorization
from egis_soc.source_registry import SourceRegistry, safe_private_file


ACCEPTED_INDEX_VERSION = "synthetic-accepted-evidence-v1"
AcceptedFormat = Literal["windows_jsonl", "splunk_export_jsonl", "o5_syslog_xml"]
_CURRENT_REVISIONS = {
    "windows_jsonl": PARSER_REVISION,
    "splunk_export_jsonl": SPLUNK_PARSER_REVISION,
    "o5_syslog_xml": "synthetic-o5-syslog-canonical-v1",
}


@dataclass(frozen=True, slots=True)
class AcceptedOutcome:
    status: Literal["accepted", "already_registered", "quarantined"]
    evidence_id: str
    reason_code: str | None = None
    event: EvidenceEvent | None = None


@dataclass(frozen=True, slots=True)
class VerificationResult:
    status: Literal["verified", "failed", "unavailable"]
    evidence_id: str
    reason_code: str | None = None
    event: EvidenceEvent | None = None


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _identity_inputs(handoff: CanonicalHandoff) -> IdentityInputs:
    return IdentityInputs(
        candidate_id=handoff.candidate_id,
        artifact_reference=handoff.source_artifact_reference,
        artifact_sha256=handoff.source_artifact_sha256,
        member_name=handoff.member_name, member_sha256=handoff.member_sha256,
        ordinal=handoff.ordinal, byte_offset=handoff.byte_offset,
        byte_length=handoff.byte_length, raw_sha256=handoff.raw_sha256,
        tenant_id=handoff.event.tenant_id, incident_id=handoff.event.incident_id,
    )


def _handoff_fingerprint(handoff: CanonicalHandoff) -> str:
    metadata = {field.name: getattr(handoff, field.name) for field in fields(handoff)
                if field.name not in {"event", "raw_bytes"}}
    return _sha(canonical_bytes({"event": handoff.event.model_dump(mode="json"),
                                 "metadata": metadata}))


def _scope_payload(scope: ScopedSourceRecord) -> dict[str, object]:
    payload = asdict(scope)
    payload["reviewed_at_utc"] = scope.reviewed_at_utc.isoformat()
    return payload


def _scope_from_payload(payload: dict[str, object]) -> ScopedSourceRecord:
    data = dict(payload)
    data["reviewed_at_utc"] = datetime.fromisoformat(data["reviewed_at_utc"])
    return ScopedSourceRecord(**data)


class SyntheticAcceptedEvidenceIndex:
    """Isolated accepted-event table sharing W2-03's exact snapshot writer."""

    def __init__(self, store: SyntheticEvidenceStore):
        if not isinstance(store, SyntheticEvidenceStore):
            raise TypeError("W2-03 synthetic evidence store is required")
        self.store = store
        self._db = store._db
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS synthetic_accepted_events (
                evidence_id TEXT PRIMARY KEY,
                source_event_key TEXT NOT NULL UNIQUE,
                tenant_id TEXT NOT NULL,
                incident_id TEXT NOT NULL,
                raw_ref TEXT NOT NULL UNIQUE COLLATE NOCASE,
                payload BLOB NOT NULL,
                payload_sha256 TEXT NOT NULL,
                event_json BLOB NOT NULL,
                event_sha256 TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS synthetic_accept_attempts (
                attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
                evidence_id TEXT NOT NULL,
                reason_code TEXT NOT NULL
            );
        """)

    def _reject(self, evidence_id: str, reason: str) -> AcceptedOutcome:
        self._db.execute(
            "INSERT INTO synthetic_accept_attempts (evidence_id, reason_code) VALUES (?, ?)",
            (evidence_id if isinstance(evidence_id, str) else "<invalid>", reason),
        )
        return AcceptedOutcome("quarantined", evidence_id, reason_code=reason)

    @staticmethod
    def _replay(
        payload: dict[str, object], *, registry: SourceRegistry,
        source_private_root: Path, source_raw_root: Path,
        trusted_authorization_sha256: str,
        bridge: SyntheticO5BindingBridge | None,
    ) -> CanonicalHandoff:
        source_format = payload["source_format"]
        if source_format not in _CURRENT_REVISIONS:
            raise ValueError("unsupported_source_format")
        scope = _scope_from_payload(payload["scope"])
        context = RecordContext(**payload["context"])
        candidate_id = context.candidate_id
        if source_format in ("windows_jsonl", "splunk_export_jsonl"):
            locator = SourceLineLocator(**payload["locator"])
            result = normalize_registered_line(
                registry=registry, candidate_id=candidate_id,
                locator=locator, scope=scope, context=context,
                source_format=source_format,
                source_private_root=source_private_root,
                source_raw_root=source_raw_root,
                trusted_authorization_sha256=trusted_authorization_sha256,
            )
        else:
            if bridge is None or bridge.store is None:
                raise ValueError("o5_binding_unavailable")
            source = registry.get(candidate_id)
            if _source_gate(source) is not None:
                raise PermissionError("source_restricted")
            verify_source_authorization(
                registry, candidate_id, required_use="a_development_export",
                private_root=source_private_root, raw_root=source_raw_root,
                trusted_head_sha256=trusted_authorization_sha256,
            )
            if source.raw_artifact_ref is None:
                raise ValueError("source_artifact_missing")
            archive_path = safe_private_file(source_raw_root, source.raw_artifact_ref)
            if archive_path.stat().st_size > MAX_ARCHIVE_BYTES:
                raise ValueError("source_archive_oversize")
            archive = archive_path.read_bytes()
            if (len(archive), _sha(archive)) != (source.persisted_size, source.persisted_sha256):
                raise ValueError("source_archive_changed")
            batch = stage_o5_archive(
                archive, registry=registry, candidate_id=candidate_id,
                member_name=payload["member_name"], kind="syslog_jsonl",
            )
            ordinal = payload["identity_inputs"]["ordinal"]
            if type(ordinal) is not int or not 1 <= ordinal <= len(batch.records):
                raise ValueError("source_record_missing")
            result = normalize_bound_o5_record(
                registry=registry, candidate_id=candidate_id,
                staged=batch.records[ordinal - 1],
                binding_key=payload["binding_key"], bridge=bridge,
                scope=scope, context=context,
                source_private_root=source_private_root,
                source_raw_root=source_raw_root,
                trusted_authorization_sha256=trusted_authorization_sha256,
            )
        if not isinstance(result, CanonicalHandoff):
            raise ValueError("parser_quarantined_or_staging_only")
        return result

    def register_handoff(
        self, handoff: CanonicalHandoff, *, policy: SyntheticIdentityPolicy,
        source_format: AcceptedFormat, registry: SourceRegistry,
        scope: ScopedSourceRecord, context: RecordContext,
        source_private_root: Path, source_raw_root: Path,
        trusted_authorization_sha256: str,
        locator: SourceLineLocator | None = None,
        bridge: SyntheticO5BindingBridge | None = None,
        binding_key: str | None = None,
    ) -> AcceptedOutcome:
        """Reconstruct from authority; never trust handoff/model validity alone."""

        if type(policy) is not SyntheticIdentityPolicy:
            raise PermissionError("real evidence-ID policy is not approved")
        if not isinstance(handoff, CanonicalHandoff):
            return self._reject("<unsupported>", "unsupported_input")
        evidence_id = handoff.event.evidence_id
        try:
            registry.get(handoff.candidate_id)
        except KeyError:
            return self._reject(evidence_id, "source_unknown")
        if source_format not in _CURRENT_REVISIONS:
            return self._reject(evidence_id, "unsupported_source_format")
        if handoff.parser_revision != _CURRENT_REVISIONS[source_format]:
            return self._reject(evidence_id, "parser_unavailable")
        if (source_format == "o5_syslog_xml") != (bridge is not None and binding_key is not None):
            return self._reject(evidence_id, "binding_contract_missing")
        if source_format == "o5_syslog_xml" and (
            not isinstance(bridge, SyntheticO5BindingBridge) or bridge.store is not self.store
        ):
            return self._reject(evidence_id, "binding_store_mismatch")
        if source_format != "o5_syslog_xml" and locator is None:
            return self._reject(evidence_id, "line_locator_missing")
        if (context.evidence_id, context.incident_id, context.tenant_id,
                context.candidate_id, context.sha256, context.raw_message_ref) != (
                    evidence_id, handoff.event.incident_id, handoff.event.tenant_id,
                    handoff.candidate_id, handoff.raw_sha256, handoff.locator_ref):
            return self._reject(evidence_id, "context_mismatch")
        inputs = _identity_inputs(handoff)
        identity = policy.allocate(inputs)
        if evidence_id != identity.evidence_id:
            return self._reject(evidence_id, "identity_mismatch")
        try:
            validated_event = EvidenceEvent.model_validate(handoff.event.model_dump(mode="json"))
        except (ValueError, TypeError):
            return self._reject(evidence_id, "schema_rejected")
        if validated_event != handoff.event:
            return self._reject(evidence_id, "schema_rejected")
        payload = {
            "index_version": ACCEPTED_INDEX_VERSION,
            "identity_policy_version": policy.version,
            "identity_inputs": asdict(inputs),
            "source_event_key": identity.source_event_key,
            "evidence_id": evidence_id,
            "source_format": source_format,
            "parser_revision": handoff.parser_revision,
            "source_manifest_sha256": handoff.source_manifest_sha256,
            "authorization_sha256": handoff.authorization_sha256,
            "scope": _scope_payload(scope),
            "context": asdict(context),
            "locator": asdict(locator) if locator is not None else None,
            "binding_key": binding_key,
            "member_name": handoff.member_name,
            "handoff_fingerprint": _handoff_fingerprint(handoff),
        }
        if (handoff.source_manifest_sha256 != registry.sha256
                or handoff.authorization_sha256 != trusted_authorization_sha256):
            return self._reject(evidence_id, "manifest_or_authorization_mismatch")
        try:
            replayed = self._replay(
                payload, registry=registry, source_private_root=source_private_root,
                source_raw_root=source_raw_root,
                trusted_authorization_sha256=trusted_authorization_sha256,
                bridge=bridge,
            )
        except PermissionError:
            return self._reject(evidence_id, "authorization_or_scope_denied")
        except (KeyError, ValueError, OSError, TypeError):
            return self._reject(evidence_id, "source_replay_invalid")
        if (replayed != handoff or _identity_inputs(replayed) != inputs
                or _handoff_fingerprint(replayed) != payload["handoff_fingerprint"]):
            return self._reject(evidence_id, "handoff_mismatch")
        body = canonical_bytes(payload)
        event_json = canonical_bytes(handoff.event.model_dump(mode="json"))
        self._db.execute("BEGIN IMMEDIATE")
        try:
            existing = self._db.execute(
                "SELECT * FROM synthetic_accepted_events WHERE evidence_id = ?",
                (evidence_id,),
            ).fetchone()
            if existing is not None:
                if (existing["payload"] != body or existing["event_json"] != event_json
                        or existing["source_event_key"] != identity.source_event_key):
                    outcome = self._reject(evidence_id, "identity_collision")
                else:
                    checked = self.verify(
                        evidence_id, tenant_id=context.tenant_id,
                        incident_id=context.incident_id, registry=registry,
                        source_private_root=source_private_root,
                        source_raw_root=source_raw_root,
                        trusted_authorization_sha256=trusted_authorization_sha256,
                        bridge=bridge,
                    )
                    outcome = (AcceptedOutcome("already_registered", evidence_id,
                                               event=checked.event)
                               if checked.status == "verified" else
                               self._reject(evidence_id, checked.reason_code or "existing_invalid"))
                self._db.commit()
                return outcome
            owner = self._db.execute(
                "SELECT evidence_id FROM synthetic_accepted_events WHERE source_event_key = ? "
                "OR raw_ref = ?", (identity.source_event_key, handoff.locator_ref),
            ).fetchone()
            legacy = self._db.execute(
                "SELECT evidence_id FROM evidence WHERE evidence_id = ? OR raw_ref = ?",
                (evidence_id, handoff.locator_ref),
            ).fetchone()
            if owner is not None or legacy is not None:
                outcome = self._reject(evidence_id, "source_scope_or_legacy_collision")
                self._db.commit()
                return outcome
            try:
                self.store._persist_bytes(handoff.locator_ref, handoff.raw_bytes,
                                          handoff.raw_sha256)
            except (OSError, ValueError):
                outcome = self._reject(evidence_id, "snapshot_conflict")
                self._db.commit()
                return outcome
            self._db.execute(
                "INSERT INTO synthetic_accepted_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (evidence_id, identity.source_event_key,
                 context.tenant_id, context.incident_id, handoff.locator_ref,
                 body, _sha(body), event_json, _sha(event_json)),
            )
            self._db.commit()
            return AcceptedOutcome("accepted", evidence_id, event=handoff.event)
        except Exception:
            self._db.rollback()
            raise

    def verify(
        self, evidence_id: str, *, tenant_id: str, incident_id: str,
        registry: SourceRegistry, source_private_root: Path,
        source_raw_root: Path, trusted_authorization_sha256: str,
        bridge: SyntheticO5BindingBridge | None = None,
    ) -> VerificationResult:
        """Replay the recorded parser contract and return an explicit verdict."""

        row = self._db.execute(
            "SELECT * FROM synthetic_accepted_events WHERE evidence_id = ?",
            (evidence_id,),
        ).fetchone()
        if row is None:
            return VerificationResult("failed", evidence_id, "unknown_evidence_id")
        if (row["tenant_id"], row["incident_id"]) != (tenant_id, incident_id):
            return VerificationResult("failed", evidence_id, "scope_mismatch")
        try:
            if (_sha(row["payload"]) != row["payload_sha256"]
                    or _sha(row["event_json"]) != row["event_sha256"]):
                return VerificationResult("failed", evidence_id, "index_corrupt")
            payload = json.loads(row["payload"])
            if canonical_bytes(payload) != row["payload"]:
                return VerificationResult("failed", evidence_id, "index_corrupt")
            if (payload["index_version"] != ACCEPTED_INDEX_VERSION
                    or payload["evidence_id"] != evidence_id
                    or payload["context"]["tenant_id"] != tenant_id
                    or payload["context"]["incident_id"] != incident_id
                    or payload["context"]["raw_message_ref"] != row["raw_ref"]):
                return VerificationResult("failed", evidence_id, "index_corrupt")
            if payload["identity_policy_version"] != SYNTHETIC_IDENTITY_VERSION:
                return VerificationResult("unavailable", evidence_id,
                                          "identity_policy_unavailable")
            source_format = payload["source_format"]
            if (source_format not in _CURRENT_REVISIONS
                    or payload["parser_revision"] != _CURRENT_REVISIONS[source_format]):
                return VerificationResult("unavailable", evidence_id, "parser_unavailable")
            if payload["source_manifest_sha256"] != registry.sha256:
                return VerificationResult("failed", evidence_id, "source_manifest_changed")
            if payload["authorization_sha256"] != trusted_authorization_sha256:
                return VerificationResult("failed", evidence_id, "authorization_changed")
            if source_format == "o5_syslog_xml" and (
                not isinstance(bridge, SyntheticO5BindingBridge) or bridge.store is not self.store
            ):
                return VerificationResult("failed", evidence_id, "binding_store_mismatch")
            inputs = IdentityInputs(**payload["identity_inputs"])
            identity: EvidenceIdentity = SyntheticIdentityPolicy().allocate(inputs)
            if (identity.evidence_id != evidence_id
                    or identity.source_event_key != row["source_event_key"]
                    or payload["source_event_key"] != row["source_event_key"]):
                return VerificationResult("failed", evidence_id, "identity_binding_mismatch")
            replayed = self._replay(
                payload, registry=registry, source_private_root=source_private_root,
                source_raw_root=source_raw_root,
                trusted_authorization_sha256=trusted_authorization_sha256,
                bridge=bridge,
            )
            if (replayed.event.evidence_id != evidence_id
                    or _identity_inputs(replayed) != inputs
                    or _handoff_fingerprint(replayed) != payload["handoff_fingerprint"]
                    or canonical_bytes(replayed.event.model_dump(mode="json")) != row["event_json"]):
                return VerificationResult("failed", evidence_id, "replay_mismatch")
            snapshot = safe_private_file(self.store.raw_root, row["raw_ref"]).read_bytes()
            if snapshot != replayed.raw_bytes or _sha(snapshot) != inputs.raw_sha256:
                return VerificationResult("failed", evidence_id, "snapshot_corrupt")
            event = EvidenceEvent.model_validate(json.loads(row["event_json"]))
            return VerificationResult("verified", evidence_id, event=event)
        except PermissionError:
            return VerificationResult("failed", evidence_id, "authorization_or_scope_denied")
        except (KeyError, ValueError, OSError, TypeError):
            return VerificationResult("failed", evidence_id, "source_or_snapshot_invalid")

    def lookup(self, evidence_id: str, *, tenant_id: str, incident_id: str,
               registry: SourceRegistry, source_private_root: Path,
               source_raw_root: Path, trusted_authorization_sha256: str,
               bridge: SyntheticO5BindingBridge | None = None) -> VerificationResult:
        return self.verify(
            evidence_id, tenant_id=tenant_id, incident_id=incident_id,
            registry=registry, source_private_root=source_private_root,
            source_raw_root=source_raw_root,
            trusted_authorization_sha256=trusted_authorization_sha256,
            bridge=bridge,
        )
