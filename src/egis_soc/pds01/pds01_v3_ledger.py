"""Guarded, append-only D-021 v3 identity ledger for PDS-01 XML.

No source is active merely because this code exists. A caller must supply an
actual hash-pinned owner D-020 source grant, approved exact-byte manifest,
reviewed membership, and a custody-gated raw replay before allocation.
"""

from __future__ import annotations

import hashlib
import csv
import io
import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from egis_soc.ingestion import _canonical_projection
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.public_pilot_intake import _assert_no_links
from egis_soc.sources.real_identity_preview import (
    V3_POLICY_VERSION, canonical_source_preimage_v3,
    preview_scoped_id_v3, preview_source_id_v3,
)
from egis_soc.schemas import EvidenceEvent, EvidenceProvenance, IncidentBundle
from egis_soc.sources.splunk_xml_replay import (
    PreparedXmlOccurrence, SyntheticXmlReplayIndex,
    prepare_synthetic_pds01_xml_replay,
)


_SHA = re.compile(r"[0-9a-f]{64}\Z")
_EVENT = re.compile(r"([0-9]{6})-([0-9a-f]{64})\.json\Z")
_GRANT_FIELDS = frozenset({
    "version", "decision", "owner_id", "reviewed_at_utc", "candidate_id",
    "artifact_key", "artifact_path", "artifact_sha256",
    "pds01_manifest_sha256", "source_review_package_sha256",
    "owner_response_sha256",
    "boundary_manifest_sha256", "membership_manifest_sha256",
    "membership_action", "reviewed_member_count",
    "custody_head_sha256", "tenant_id", "incident_id", "triage_anchor_ref",
    "start_utc", "end_utc", "original_run_id", "lineage_component",
    "partition", "rights_evidence_ref", "rights_evidence_sha256",
    "rights_status", "privacy_status", "notices_status", "rationale",
})
_TRANSITION_FIELDS = frozenset({
    "version", "action", "owner_id", "reviewed_at_utc", "source_id",
    "previous_evidence_id", "new_evidence_id", "previous_ledger_head_sha256",
    "reason",
})
_PDS01_MANIFEST = "882ee7a221303ba36d9414932ebdba017a46686194a3411953679542023d4786"
_LINEAGE = "PDS01-ATTACK_RANGE-UNRESOLVED"
_VERIFIED_GRANT_TOKEN = object()


class V3LedgerError(ValueError):
    """A v3 grant, binding, audit or scope failed closed."""


class V3Quarantined(V3LedgerError):
    def __init__(self, reason: str, audit_head_sha256: str):
        super().__init__(reason)
        self.audit_head_sha256 = audit_head_sha256


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _valid_sha(value: object) -> bool:
    return type(value) is str and _SHA.fullmatch(value) is not None


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise V3LedgerError("duplicate_json_key")
        value[key] = item
    return value


def _canonical_json(raw: bytes) -> dict[str, object]:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        if type(value) is not dict or canonical_bytes(value) != raw:
            raise V3LedgerError("noncanonical_json")
        return value
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as exc:
        raise V3LedgerError("invalid_json") from exc


def _utc(value: object) -> datetime:
    if type(value) is not str:
        raise V3LedgerError("review_utc_required")
    try:
        result = datetime.fromisoformat(value)
    except ValueError as exc:
        raise V3LedgerError("review_utc_required") from exc
    if result.tzinfo is None or result.utcoffset() != timedelta(0):
        raise V3LedgerError("review_utc_required")
    return result


@dataclass(frozen=True, slots=True)
class V3OwnerGrant:
    sha256: str
    candidate_id: str
    artifact_key: str
    artifact_path: str
    artifact_sha256: str
    boundary_manifest_sha256: str
    membership_manifest_sha256: str
    reviewed_member_count: int
    custody_head_sha256: str
    tenant_id: str
    incident_id: str
    start_utc: datetime
    end_utc: datetime
    triage_anchor_ref: str
    reviewed_at_utc: datetime
    _verification_seal: object


def grant_is_verified(value: object) -> bool:
    """Detect accidental construction outside the exact grant verifier."""
    return (type(value) is V3OwnerGrant
            and value._verification_seal is _VERIFIED_GRANT_TOKEN)


def verify_v3_owner_grant(
    raw: bytes, *, trusted_sha256: str, private_root: Path,
    expected_candidate_id: str, expected_artifact_key: str,
    expected_artifact_path: str, expected_artifact_sha256: str,
    expected_boundary_manifest_sha256: str,
    expected_membership_manifest_sha256: str,
    expected_reviewed_member_count: int,
    expected_source_review_package_sha256: str,
    expected_owner_response_sha256: str,
    verified_custody_head_sha256: str,
) -> V3OwnerGrant:
    """Require a separately supplied owner digest and exact source evidence.

    This validates a human response; it cannot manufacture one. ``trusted``
    must be supplied by the owner outside the response file being checked.
    """
    if (type(raw) is not bytes or type(trusted_sha256) is not str
            or not _valid_sha(trusted_sha256)
            or _sha(raw) != trusted_sha256):
        raise PermissionError("owner_grant_hash_not_trusted")
    data = _canonical_json(raw)
    if (set(data) != _GRANT_FIELDS
            or data["version"] != "pds01-d020-source-grant-1"
            or data["decision"] != "APPROVE_D020"
            or data["owner_id"] != "Minh An"
            or data["candidate_id"] != expected_candidate_id
            or data["artifact_key"] != expected_artifact_key
            or data["artifact_path"] != expected_artifact_path
            or data["artifact_sha256"] != expected_artifact_sha256
            or data["boundary_manifest_sha256"]
            != expected_boundary_manifest_sha256
            or data["membership_manifest_sha256"]
            != expected_membership_manifest_sha256
            or data["membership_action"] not in {
                "ACCEPT_PROPOSAL", "ACCEPT_CORRECTED"}
            or type(data["reviewed_member_count"]) is not int
            or data["reviewed_member_count"] != expected_reviewed_member_count
            or data["custody_head_sha256"] != verified_custody_head_sha256
            or data["pds01_manifest_sha256"] != _PDS01_MANIFEST
            or data["source_review_package_sha256"]
            != expected_source_review_package_sha256
            or data["owner_response_sha256"]
            != expected_owner_response_sha256
            or data["partition"] != "train"
            or data["original_run_id"] != "UNKNOWN"
            or data["lineage_component"] != _LINEAGE
            or data["rights_status"] != "A_DEVELOPMENT_LOCAL_VERIFIED"
            or data["privacy_status"] != "REVIEWED_LOCAL_ONLY"
            or data["notices_status"] != "RETAINED"
            or any(type(data[name]) is not str or not data[name].strip()
                   for name in ("tenant_id", "incident_id", "triage_anchor_ref",
                                "rationale"))
            or not data["triage_anchor_ref"].startswith("PDS01-LOC3-")
            or not _valid_sha(data["rights_evidence_sha256"])):
        raise PermissionError("source_specific_d020_grant_incomplete")
    if (not expected_artifact_key.startswith(expected_candidate_id + "-")
            or not _valid_sha(expected_artifact_sha256)
            or not _valid_sha(expected_boundary_manifest_sha256)
            or not _valid_sha(expected_membership_manifest_sha256)
            or not _valid_sha(expected_source_review_package_sha256)
            or not _valid_sha(expected_owner_response_sha256)
            or not _valid_sha(verified_custody_head_sha256)
            or expected_reviewed_member_count <= 0):
        raise PermissionError("source_or_custody_binding_invalid")
    _assert_no_links(private_root)
    rights_ref = data["rights_evidence_ref"]
    if (type(rights_ref) is not str or not rights_ref
            or rights_ref.startswith(("/", "\\")) or "\\" in rights_ref
            or any(part in ("", ".", "..") for part in rights_ref.split("/"))):
        raise PermissionError("unsafe_rights_evidence_ref")
    rights = private_root.joinpath(*rights_ref.split("/"))
    _assert_no_links(rights)
    if (not rights.is_file() or not rights.resolve().is_relative_to(private_root.resolve())
            or _sha(rights.read_bytes()) != data["rights_evidence_sha256"]):
        raise PermissionError("rights_evidence_missing_or_changed")
    start, end, reviewed = (_utc(data["start_utc"]), _utc(data["end_utc"]),
                             _utc(data["reviewed_at_utc"]))
    if start > end:
        raise PermissionError("owner_boundary_invalid")
    return V3OwnerGrant(
        trusted_sha256, expected_candidate_id, expected_artifact_key,
        expected_artifact_path, expected_artifact_sha256,
        expected_boundary_manifest_sha256,
        expected_membership_manifest_sha256, expected_reviewed_member_count,
        verified_custody_head_sha256,
        data["tenant_id"], data["incident_id"], start, end,
        data["triage_anchor_ref"], reviewed, _VERIFIED_GRANT_TOKEN)


def load_approved_v3_membership(
    raw: bytes, *, grant: V3OwnerGrant,
) -> dict[int, tuple[int, int, str]]:
    """Bind each approved included record to exact offset, length and SHA."""
    if (not grant_is_verified(grant) or type(raw) is not bytes
            or _sha(raw) != grant.membership_manifest_sha256):
        raise PermissionError("membership_manifest_hash_mismatch")
    try:
        stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
        reader = csv.DictReader(stream, delimiter="\t")
        required = {"source_key", "ordinal", "byte_offset", "byte_length",
                    "raw_sha256", "proposed_membership"}
        if reader.fieldnames is None or not required <= set(reader.fieldnames):
            raise ValueError("membership_columns_missing")
        included: dict[int, tuple[int, int, str]] = {}
        seen: set[tuple[str, int]] = set()
        for item in reader:
            key, ordinal = item["source_key"], int(item["ordinal"])
            if (key, ordinal) in seen or ordinal < 1 or not _valid_sha(item["raw_sha256"]):
                raise ValueError("duplicate_or_invalid_membership_row")
            seen.add((key, ordinal))
            state = item["proposed_membership"]
            if state not in {"PROPOSED_INCLUDE", "PROPOSED_EXCLUDE_TIME",
                             "PROPOSED_EXCLUDE_HOST", "PROPOSED_EXCLUDE_DUPLICATE"}:
                raise ValueError("invalid_membership_state")
            if key == grant.artifact_key and state == "PROPOSED_INCLUDE":
                offset, length = int(item["byte_offset"]), int(item["byte_length"])
                if offset < 0 or length < 1:
                    raise ValueError("invalid_membership_locator")
                included[ordinal] = (offset, length, item["raw_sha256"])
        if len(included) != grant.reviewed_member_count:
            raise ValueError("reviewed_member_count_mismatch")
        return included
    except (UnicodeDecodeError, csv.Error, KeyError, TypeError, ValueError) as exc:
        raise PermissionError("invalid_approved_membership_manifest") from exc


@dataclass(frozen=True, slots=True)
class PreparedV3Binding:
    source_id: str
    evidence_id: str
    source_payload: dict[str, object]
    event: EvidenceEvent


def prepare_v3_bindings(
    grant: V3OwnerGrant, occurrences: tuple[PreparedXmlOccurrence, ...], *,
    approved_membership: dict[int, tuple[int, int, str]],
) -> tuple[PreparedV3Binding, ...]:
    """Normalize exact replayed slices only within approved owner scope."""
    if (not grant_is_verified(grant) or not occurrences or not approved_membership
            or len(approved_membership) != grant.reviewed_member_count
            or len({item.ordinal for item in occurrences}) != len(occurrences)
            or any(approved_membership.get(item.ordinal) != (
                item.byte_offset, len(item.raw_bytes), _sha(item.raw_bytes))
                   for item in occurrences)):
        raise PermissionError("reviewed_membership_not_exact_batch")
    index = SyntheticXmlReplayIndex(policy_version=V3_POLICY_VERSION)
    scopes = {item.ordinal: (grant.tenant_id, grant.incident_id)
              for item in occurrences}
    preview = index.bind_batch(occurrences, scopes)
    prepared: list[PreparedV3Binding] = []
    for item, binding in zip(occurrences, preview, strict=True):
        payload = _canonical_json(item.source_payload)
        if (payload["candidate_id"] != grant.candidate_id
                or payload["artifact_path"] != grant.artifact_path
                or payload["artifact_sha256"] != grant.artifact_sha256
                or item.parsed.timestamp_utc < grant.start_utc
                or item.parsed.timestamp_utc > grant.end_utc):
            raise PermissionError("source_outside_owner_reviewed_scope")
        parsed = item.parsed
        fields = {
            "provider": parsed.provider, "channel": parsed.channel,
            "event_id": parsed.event_id, "computer": parsed.computer,
            "event_record_id": parsed.event_record_id,
            "event_time_original": parsed.timestamp_original,
            "event_time_precision_digits": parsed.timestamp_precision_digits,
            "event_data": parsed.event_data,
        }
        fields.update(_canonical_projection(
            provider=parsed.provider, channel=parsed.channel,
            event_id=parsed.event_id, host=parsed.computer,
            event_data=parsed.event_data, timestamp=parsed.timestamp_utc,
            source_format="windows_xml_v1"))
        event = EvidenceEvent(
            evidence_id=binding.evidence_id, incident_id=grant.incident_id,
            tenant_id=grant.tenant_id, normalized_fields=fields,
            provenance=EvidenceProvenance(
                source=parsed.channel, timestamp_utc=parsed.timestamp_utc,
                raw_message=item.raw_bytes.decode("utf-8"),
                raw_message_ref="real-occurrence:" + binding.source_id,
                sha256=payload["raw_sha256"],
                acquisition_method="pds01_pinned_public_dev"))
        prepared.append(PreparedV3Binding(
            binding.source_id, binding.evidence_id, payload, event))
    return tuple(prepared)


def prepare_authorized_v3_artifact(
    artifact: bytes, boundary_manifest: bytes, membership_manifest: bytes, *,
    grant: V3OwnerGrant,
) -> tuple[PreparedV3Binding, ...]:
    """Replay complete raw bytes, then normalize exact approved membership.

    The bytes must come from ``PublicDevIntake.read_authorized_v3_artifact``
    and its new access-audit head must be pinned before ledger allocation.
    """
    return tuple(item for batch in iter_authorized_v3_batches(
        artifact, boundary_manifest, membership_manifest, grant=grant,
        batch_size=10000) for item in batch)


def iter_authorized_v3_batches(
    artifact: bytes, boundary_manifest: bytes, membership_manifest: bytes, *,
    grant: V3OwnerGrant, batch_size: int = 5000,
) -> Iterator[tuple[PreparedV3Binding, ...]]:
    """Bound normalization memory while retaining complete preflight checks."""
    if (type(batch_size) is not int or not 1 <= batch_size <= 10000
            or not grant_is_verified(grant) or type(artifact) is not bytes
            or type(boundary_manifest) is not bytes
            or _sha(boundary_manifest) != grant.boundary_manifest_sha256):
        raise PermissionError("approved_v3_byte_manifest_missing_or_changed")
    all_occurrences = prepare_synthetic_pds01_xml_replay(
        artifact, boundary_manifest,
        trusted_manifest_sha256=grant.boundary_manifest_sha256,
        expected_candidate_id=grant.candidate_id,
        expected_artifact_path=grant.artifact_path,
        expected_artifact_sha256=grant.artifact_sha256)
    approved = load_approved_v3_membership(membership_manifest, grant=grant)
    chosen = [item for item in all_occurrences if item.ordinal in approved]
    if (len(chosen) != grant.reviewed_member_count
            or any(not grant.start_utc <= item.parsed.timestamp_utc
                   <= grant.end_utc for item in chosen)):
        raise PermissionError("approved_member_count_not_replayed")
    for offset in range(0, len(chosen), batch_size):
        yield prepare_v3_bindings(
            grant, tuple(chosen[offset:offset + batch_size]),
            approved_membership=approved)


class Pds01V3Ledger:
    """Persistent append-only fixture-tested allocation, with external head gate."""

    def __init__(self, root: Path):
        _assert_no_links(root)
        self.root = root
        self.events = root / "events"
        if not root.is_dir() or not self.events.is_dir():
            raise V3LedgerError("owner_ledger_directories_must_preexist")

    def _replay(self, trusted_head_sha256: str | None,
                *, writing: bool = False) -> tuple[list[dict[str, object]], str | None]:
        if trusted_head_sha256 is not None and not _valid_sha(trusted_head_sha256):
            raise V3LedgerError("invalid_trusted_ledger_head")
        if not writing and (self.root / ".writer.lock").exists():
            raise V3LedgerError("orphan_writer_lock")
        if any(path.name.startswith(".pending-") for path in self.root.iterdir()):
            raise V3LedgerError("orphan_pending_event")
        files = sorted(self.events.iterdir())
        if any(not path.is_file() or path.is_symlink()
               or not _EVENT.fullmatch(path.name) for path in files):
            raise V3LedgerError("unsafe_or_unrecognized_ledger_file")
        entries: list[dict[str, object]] = []
        head: str | None = None
        sources: dict[str, dict[str, object]] = {}
        active: dict[str, dict[str, object] | None] = {}
        evidence_ids: set[str] = set()
        locators: set[tuple[object, ...]] = set()
        for sequence, path in enumerate(files, 1):
            match = _EVENT.fullmatch(path.name)
            assert match is not None
            raw = path.read_bytes()
            entry = _canonical_json(raw)
            digest = _sha(raw)
            action = entry.get("action")
            fields = {"version", "sequence", "previous_sha256", "action",
                      "reason", "grant_sha256", "actor_id", "at_utc", "bindings"}
            if action in {"correct", "revoke"}:
                fields |= {"source_id", "previous_evidence_id",
                           "transition_review", "transition_review_sha256"}
            if (int(match[1]) != sequence or match[2] != digest
                    or set(entry) != fields
                    or entry.get("version") != "pds01-v3-ledger-1"
                    or entry.get("sequence") != sequence
                    or entry.get("previous_sha256") != head
                    or action not in {
                        "allocate", "quarantine", "correct", "revoke"}
                    or type(entry.get("bindings")) is not list
                    or not _valid_sha(entry.get("grant_sha256"))):
                raise V3LedgerError("ledger_chain_or_schema_invalid")
            _utc(entry.get("at_utc"))
            if entry.get("actor_id") != "Minh An":
                raise V3LedgerError("ledger_actor_invalid")
            if action == "quarantine":
                if entry["bindings"] or entry.get("reason") not in {
                        "source_already_bound", "duplicate_locator", "evidence_collision"}:
                    raise V3LedgerError("invalid_quarantine_event")
            else:
                if action == "allocate" and entry["reason"] is not None:
                    raise V3LedgerError("allocation_reason_must_be_null")
                if (action in {"allocate", "correct"} and not entry["bindings"]
                        or action == "revoke" and entry["bindings"]):
                    raise V3LedgerError("empty_allocation_event")
                if action in {"correct", "revoke"}:
                    review = entry.get("transition_review")
                    source_id = entry.get("source_id")
                    current = active.get(source_id)
                    if (type(review) is not dict
                            or set(review) != _TRANSITION_FIELDS
                            or review["version"] != "pds01-v3-transition-review-1"
                            or review["action"] != action
                            or review["owner_id"] != "Minh An"
                            or review["source_id"] != source_id
                            or review["previous_evidence_id"]
                            != entry.get("previous_evidence_id")
                            or review["previous_ledger_head_sha256"] != head
                            or review["reason"] != entry["reason"]
                            or not _valid_sha(entry.get("transition_review_sha256"))
                            or _sha(canonical_bytes(review))
                            != entry["transition_review_sha256"]
                            or current is None
                            or current["evidence_id"] != entry["previous_evidence_id"]
                            or type(review["reason"]) is not str
                            or not review["reason"].strip()
                            or _utc(review["reviewed_at_utc"])
                            > _utc(entry["at_utc"])):
                        raise V3LedgerError("invalid_reviewed_transition")
                    if action == "correct" and (
                            len(entry["bindings"]) != 1
                            or review["new_evidence_id"]
                            != entry["bindings"][0].get("evidence_id")
                            or entry["grant_sha256"]
                            == current["grant_sha256"]):
                        raise V3LedgerError("invalid_corrected_scope")
                    if action == "revoke" and review["new_evidence_id"] is not None:
                        raise V3LedgerError("invalid_revocation")
                    if action == "revoke" and (
                            entry["grant_sha256"] != current["grant_sha256"]):
                        raise V3LedgerError("revocation_grant_changed")
                for binding in entry["bindings"]:
                    payload = binding.get("source_payload")
                    source_id = binding.get("source_id")
                    evidence_id = binding.get("evidence_id")
                    if (type(payload) is not dict
                            or canonical_source_preimage_v3(payload) != canonical_bytes(payload)
                            or preview_source_id_v3(payload) != source_id
                            or preview_scoped_id_v3({
                                "policy_version": V3_POLICY_VERSION,
                                "source_event_key": source_id,
                                "tenant_id": binding.get("tenant_id"),
                                "incident_id": binding.get("incident_id"),
                            }) != evidence_id
                            or binding.get("raw_sha256") != payload["raw_sha256"]
                            or binding.get("raw_message_ref")
                            != "real-occurrence:" + source_id
                            or not _valid_sha(binding.get("event_sha256"))):
                        raise V3LedgerError("ledger_binding_integrity_invalid")
                    locator = (payload["candidate_id"], payload["artifact_sha256"],
                               payload["ordinal"], payload["byte_offset"])
                    if ((action == "allocate" and (source_id in sources
                            or locator in locators))
                            or (action == "correct" and (
                                source_id != entry["source_id"]
                                or payload != sources[source_id]["source_payload"]
                                or binding["raw_sha256"]
                                != sources[source_id]["raw_sha256"]))
                            or evidence_id in evidence_ids):
                        raise V3LedgerError("ledger_duplicate_or_collision")
                    if action == "allocate":
                        sources[source_id] = binding
                        locators.add(locator)
                    active[source_id] = binding | {
                        "grant_sha256": entry["grant_sha256"]}
                    evidence_ids.add(evidence_id)
                if action == "revoke":
                    active[entry["source_id"]] = None
            entries.append(entry)
            head = digest
        if head != trusted_head_sha256:
            raise V3LedgerError("stale_or_unpinned_ledger_head")
        return entries, head

    def verify_head(self, trusted_head_sha256: str | None) -> int:
        return len(self._replay(trusted_head_sha256)[0])

    def pin_current_head(self, *, head_sha256: str | None,
                         pin_root: Path) -> tuple[Path, str]:
        """Create a prospective D-029 same-host head receipt outside ledger."""
        _assert_no_links(pin_root)
        if (not pin_root.is_dir()
                or pin_root.resolve().is_relative_to(self.root.resolve())
                or self.root.resolve().is_relative_to(pin_root.resolve())):
            raise V3LedgerError("ledger_pin_location_not_separate")
        sequence = self.verify_head(head_sha256)
        record = {
            "version": "pds01-v3-ledger-pin-1",
            "classification": "LOCAL_SAME_HOST_DEV_BACKUP",
            "owner_id": "Minh An",
            "sequence": sequence,
            "head_sha256": head_sha256,
            "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        stem = f"{sequence:06d}-{head_sha256 or 'genesis'}"
        path = pin_root / f"{stem}.pin.json"
        raw = canonical_bytes(record)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return path, _sha(raw)

    def verify_owner_pin(self, *, pin_path: Path,
                         trusted_pin_sha256: str) -> str | None:
        """Bind replay to exact owner-preserved local pin bytes and head."""
        _assert_no_links(pin_path)
        if (not pin_path.is_file() or pin_path.stat().st_size > 2048
                or pin_path.parent.resolve().is_relative_to(self.root.resolve())
                or not _valid_sha(trusted_pin_sha256)):
            raise V3LedgerError("ledger_pin_location_or_digest_invalid")
        raw = pin_path.read_bytes()
        if _sha(raw) != trusted_pin_sha256:
            raise V3LedgerError("ledger_pin_hash_mismatch")
        pin = _canonical_json(raw)
        if (set(pin) != {"version", "classification", "owner_id", "sequence",
                         "head_sha256", "observed_at_utc"}
                or pin["version"] != "pds01-v3-ledger-pin-1"
                or pin["classification"] != "LOCAL_SAME_HOST_DEV_BACKUP"
                or pin["owner_id"] != "Minh An"
                or type(pin["sequence"]) is not int
                or (pin["head_sha256"] is not None
                    and not _valid_sha(pin["head_sha256"]))):
            raise V3LedgerError("ledger_pin_contents_invalid")
        _utc(pin["observed_at_utc"])
        if pin["sequence"] != self.verify_head(pin["head_sha256"]):
            raise V3LedgerError("ledger_pin_sequence_mismatch")
        return pin["head_sha256"]

    def _append(self, entry: dict[str, object]) -> str:
        raw = canonical_bytes(entry)
        digest = _sha(raw)
        target = self.events / f"{entry['sequence']:06d}-{digest}.json"
        if target.exists():
            raise V3LedgerError("ledger_target_exists")
        staged: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                    dir=self.root, prefix=".pending-", delete=False) as stream:
                staged = Path(stream.name)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            if staged.read_bytes() != raw:
                raise V3LedgerError("staged_event_changed")
            os.link(staged, target)
        finally:
            if staged is not None:
                staged.unlink(missing_ok=True)
        return digest

    def allocate_batch(
        self, bindings: tuple[PreparedV3Binding, ...], *,
        grant: V3OwnerGrant, trusted_head_sha256: str | None,
        boundary_manifest_sha256: str, membership_manifest_sha256: str,
        actor_id: str, at_utc: datetime,
    ) -> tuple[str, tuple[str, ...]]:
        """Atomically append a verified batch or quarantine a real conflict."""
        if (not bindings or len(bindings) > 10000 or actor_id != "Minh An"
                or not grant_is_verified(grant)
                or type(at_utc) is not datetime or at_utc.tzinfo is None
                or at_utc.utcoffset() != timedelta(0)
                or at_utc < grant.reviewed_at_utc
                or boundary_manifest_sha256 != grant.boundary_manifest_sha256
                or membership_manifest_sha256 != grant.membership_manifest_sha256):
            raise PermissionError("owner_grant_or_batch_invalid")
        records: list[dict[str, object]] = []
        seen_batch: set[str] = set()
        for item in bindings:
            if type(item) is not PreparedV3Binding:
                raise V3LedgerError("invalid_prepared_binding")
            payload = item.source_payload
            expected_evidence = preview_scoped_id_v3({
                "policy_version": V3_POLICY_VERSION,
                "source_event_key": item.source_id,
                "tenant_id": grant.tenant_id,
                "incident_id": grant.incident_id,
            })
            event = item.event
            if (item.source_id in seen_batch
                    or preview_source_id_v3(payload) != item.source_id
                    or item.evidence_id != expected_evidence
                    or payload["candidate_id"] != grant.candidate_id
                    or payload["artifact_path"] != grant.artifact_path
                    or payload["artifact_sha256"] != grant.artifact_sha256
                    or event.evidence_id != expected_evidence
                    or event.tenant_id != grant.tenant_id
                    or event.incident_id != grant.incident_id
                    or event.provenance.sha256 != payload["raw_sha256"]
                    or event.provenance.raw_message_ref
                    != "real-occurrence:" + item.source_id
                    or _sha(event.provenance.raw_message.encode("utf-8"))
                    != payload["raw_sha256"]
                    or not grant.start_utc <= event.provenance.timestamp_utc
                    <= grant.end_utc):
                raise PermissionError("binding_outside_verified_source_or_scope")
            seen_batch.add(item.source_id)
            records.append({
                "source_payload": payload,
                "source_id": item.source_id,
                "evidence_id": item.evidence_id,
                "tenant_id": grant.tenant_id,
                "incident_id": grant.incident_id,
                "raw_sha256": payload["raw_sha256"],
                "raw_message_ref": event.provenance.raw_message_ref,
                "event_sha256": _sha(canonical_bytes(event.model_dump(mode="json"))),
            })
        lock = self.root / ".writer.lock"
        with lock.open("xb") as stream:
            stream.write(b"pds01-v3-ledger-writer\n")
            stream.flush()
            os.fsync(stream.fileno())
        try:
            prior, head = self._replay(trusted_head_sha256, writing=True)
            allocated = [item for entry in prior if entry["action"] == "allocate"
                         for item in entry["bindings"]]
            by_source = {item["source_id"]: item for item in allocated}
            by_evidence = {item["evidence_id"]: item for item in allocated}
            by_locator = {(item["source_payload"]["candidate_id"],
                           item["source_payload"]["artifact_sha256"],
                           item["source_payload"]["ordinal"],
                           item["source_payload"]["byte_offset"]): item
                          for item in allocated}
            active: dict[str, dict[str, object] | None] = {}
            for prior_entry in prior:
                if prior_entry["action"] == "allocate":
                    for prior_item in prior_entry["bindings"]:
                        active[prior_item["source_id"]] = prior_item | {
                            "grant_sha256": prior_entry["grant_sha256"]}
                elif prior_entry["action"] == "correct":
                    prior_item = prior_entry["bindings"][0]
                    active[prior_item["source_id"]] = prior_item | {
                        "grant_sha256": prior_entry["grant_sha256"]}
                elif prior_entry["action"] == "revoke":
                    active[prior_entry["source_id"]] = None
            same = [active.get(item["source_id"])
                    == item | {"grant_sha256": grant.sha256} for item in records]
            if all(same):
                return head or "", tuple(item["evidence_id"] for item in records)
            if any(same):
                raise V3LedgerError("partial_batch_replay_requires_review")
            reason: str | None = None
            for item in records:
                payload = item["source_payload"]
                locator = (payload["candidate_id"], payload["artifact_sha256"],
                           payload["ordinal"], payload["byte_offset"])
                if item["source_id"] in by_source:
                    reason = "source_already_bound"
                elif locator in by_locator:
                    reason = "duplicate_locator"
                elif item["evidence_id"] in by_evidence:
                    reason = "evidence_collision"
                if reason:
                    break
            if reason:
                new_head = self._append({
                    "version": "pds01-v3-ledger-1",
                    "sequence": len(prior) + 1,
                    "previous_sha256": head,
                    "action": "quarantine", "reason": reason,
                    "grant_sha256": grant.sha256,
                    "actor_id": actor_id, "at_utc": at_utc.isoformat(),
                    "bindings": [],
                })
                raise V3Quarantined(reason, new_head)
            new_head = self._append({
                "version": "pds01-v3-ledger-1",
                "sequence": len(prior) + 1,
                "previous_sha256": head,
                "action": "allocate", "reason": None,
                "grant_sha256": grant.sha256,
                "actor_id": actor_id, "at_utc": at_utc.isoformat(),
                "bindings": records,
            })
            return new_head, tuple(item["evidence_id"] for item in records)
        finally:
            lock.unlink()

    def append_transition(
        self, *, action: str, source_id: str, review_raw: bytes,
        trusted_review_sha256: str, trusted_head_sha256: str,
        actor_id: str, at_utc: datetime,
        new_binding: PreparedV3Binding | None = None,
        new_grant: V3OwnerGrant | None = None,
    ) -> str:
        """Append an owner-reviewed correction/revocation; keep source immutable."""
        if (action not in {"correct", "revoke"} or actor_id != "Minh An"
                or type(at_utc) is not datetime or at_utc.tzinfo is None
                or at_utc.utcoffset() != timedelta(0)
                or not _valid_sha(trusted_review_sha256)
                or _sha(review_raw) != trusted_review_sha256):
            raise PermissionError("transition_review_not_trusted")
        review = _canonical_json(review_raw)
        if (set(review) != _TRANSITION_FIELDS
                or review["version"] != "pds01-v3-transition-review-1"
                or review["action"] != action or review["owner_id"] != "Minh An"
                or review["source_id"] != source_id
                or review["previous_ledger_head_sha256"] != trusted_head_sha256
                or type(review["reason"]) is not str
                or not review["reason"].strip()
                or _utc(review["reviewed_at_utc"]) > at_utc):
            raise PermissionError("transition_review_incomplete")
        if ((action == "correct" and (type(new_binding) is not PreparedV3Binding
                                      or type(new_grant) is not V3OwnerGrant))
                or (action == "revoke" and (new_binding is not None
                                          or new_grant is not None))):
            raise PermissionError("transition_action_or_binding_invalid")
        if action == "correct" and not grant_is_verified(new_grant):
            raise PermissionError("corrected_source_grant_unverified")
        lock = self.root / ".writer.lock"
        with lock.open("xb") as stream:
            stream.write(b"pds01-v3-transition-writer\n")
            stream.flush()
            os.fsync(stream.fileno())
        try:
            entries, head = self._replay(trusted_head_sha256, writing=True)
            original: dict[str, object] | None = None
            current: dict[str, object] | None = None
            for entry in entries:
                if entry["action"] == "allocate":
                    for item in entry["bindings"]:
                        if item["source_id"] == source_id:
                            original = item
                            current = item | {"grant_sha256": entry["grant_sha256"]}
                elif entry["action"] == "correct" and entry["source_id"] == source_id:
                    current = entry["bindings"][0] | {
                        "grant_sha256": entry["grant_sha256"]}
                elif entry["action"] == "revoke" and entry["source_id"] == source_id:
                    current = None
            if (original is None or current is None
                    or review["previous_evidence_id"] != current["evidence_id"]):
                raise PermissionError("unknown_or_revoked_source_binding")
            records: list[dict[str, object]] = []
            grant_sha = current["grant_sha256"]
            if action == "correct":
                assert new_binding is not None and new_grant is not None
                payload, event = new_binding.source_payload, new_binding.event
                expected = preview_scoped_id_v3({
                    "policy_version": V3_POLICY_VERSION,
                    "source_event_key": source_id,
                    "tenant_id": new_grant.tenant_id,
                    "incident_id": new_grant.incident_id,
                })
                if (new_binding.source_id != source_id
                        or payload != original["source_payload"]
                        or new_binding.evidence_id != expected
                        or expected == current["evidence_id"]
                        or review["new_evidence_id"] != expected
                        or new_grant.sha256 == current["grant_sha256"]
                        or new_grant.artifact_sha256 != payload["artifact_sha256"]
                        or new_grant.artifact_path != payload["artifact_path"]
                        or event.tenant_id != new_grant.tenant_id
                        or event.incident_id != new_grant.incident_id
                        or event.evidence_id != expected
                        or event.provenance.sha256 != payload["raw_sha256"]
                        or _sha(event.provenance.raw_message.encode("utf-8"))
                        != payload["raw_sha256"]
                        or event.provenance.raw_message_ref
                        != "real-occurrence:" + source_id
                        or not new_grant.start_utc <= event.provenance.timestamp_utc
                        <= new_grant.end_utc):
                    raise PermissionError("corrected_scope_or_source_invalid")
                grant_sha = new_grant.sha256
                records.append({
                    "source_payload": payload, "source_id": source_id,
                    "evidence_id": expected,
                    "tenant_id": new_grant.tenant_id,
                    "incident_id": new_grant.incident_id,
                    "raw_sha256": payload["raw_sha256"],
                    "raw_message_ref": event.provenance.raw_message_ref,
                    "event_sha256": _sha(canonical_bytes(event.model_dump(mode="json"))),
                })
            elif review["new_evidence_id"] is not None:
                raise PermissionError("revocation_must_not_issue_evidence")
            return self._append({
                "version": "pds01-v3-ledger-1", "sequence": len(entries) + 1,
                "previous_sha256": head, "action": action,
                "reason": review["reason"], "grant_sha256": grant_sha,
                "actor_id": actor_id, "at_utc": at_utc.isoformat(),
                "source_id": source_id,
                "previous_evidence_id": current["evidence_id"],
                "transition_review": review,
                "transition_review_sha256": trusted_review_sha256,
                "bindings": records,
            })
        finally:
            lock.unlink()

    def build_bundle(self, *, trusted_head_sha256: str,
                     grant: V3OwnerGrant, expected_evidence_ids: tuple[str, ...]
                     ) -> IncidentBundle:
        """Resolve exact same-scope membership; annotations remain separate."""
        if not grant_is_verified(grant):
            raise PermissionError("source_grant_unverified")
        events, _ = self._replay(trusted_head_sha256)
        active: dict[str, dict[str, object] | None] = {}
        for entry in events:
            if entry["action"] in {"allocate", "correct"}:
                for item in entry["bindings"]:
                    active[item["source_id"]] = item | {
                        "grant_sha256": entry["grant_sha256"]}
            elif entry["action"] == "revoke":
                active[entry["source_id"]] = None
        actual_ids = {item["evidence_id"] for item in active.values()
                      if item is not None
                      and item["grant_sha256"] == grant.sha256
                      and item["source_payload"]["artifact_path"]
                      == grant.artifact_path
                      and item["source_payload"]["artifact_sha256"]
                      == grant.artifact_sha256
                      and item["tenant_id"] == grant.tenant_id
                      and item["incident_id"] == grant.incident_id}
        if (len(expected_evidence_ids) != grant.reviewed_member_count
                or len(actual_ids) != grant.reviewed_member_count
                or set(expected_evidence_ids) != actual_ids):
            raise PermissionError("unallocated_or_cross_scope_bundle_evidence")
        return IncidentBundle(
            incident_id=grant.incident_id, tenant_id=grant.tenant_id,
            environment_id="A-DEV-PDS01", source_dataset="splunk-attack-data-pds01",
            scenario_family=grant.candidate_id, alert_ids=(),
            evidence_ids=expected_evidence_ids)
