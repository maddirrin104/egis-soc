"""Disposable D-021 ledger tests: synthetic metadata and bytes, no A source."""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from egis_soc.integrity import canonical_bytes
from egis_soc.otrf_replay_preview import replay_jsonl_occurrence, validate_zip_member
from egis_soc.real_evidence_ledger import (
    LedgerError, QuarantinedAllocation, RealEvidenceLedger,
)
from egis_soc.real_identity_preview import (
    POLICY_VERSION, preview_scoped_id, preview_source_id,
)
from egis_soc.schemas import EvidenceEvent, EvidenceProvenance
from egis_soc.solo_development_authorization import (
    SoloDevelopmentDecision, save_solo_development_decision,
)
from egis_soc.source_registry import CandidateSpec, SourceRegistry, save_private_manifest


NOW = datetime(2026, 10, 25, 8, 0, tzinfo=timezone.utc)
REVISION = "a" * 40
ARTIFACT_PATH = "datasets/compound/SYNTHETIC/host.zip"
FIRST = b'{"event":1}\n'
SECOND = b'{"event":2}\r\n'
MEMBER_BYTES = FIRST + SECOND


def sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class RealEvidenceLedgerTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.raw = self.root / "raw"
        self.raw.mkdir()
        self.private = self.root / "private"
        self.private.mkdir()
        self.ledger_root = self.root / "ledger"
        (self.ledger_root / "events").mkdir(parents=True)
        self.ledger = RealEvidenceLedger(self.ledger_root)

        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("host.jsonl", MEMBER_BYTES)
        self.archive = stream.getvalue()
        (self.raw / "host.zip").write_bytes(self.archive)
        (self.private / "rights.txt").write_bytes(b"synthetic acquisition rights")
        spec = CandidateSpec(
            candidate_id="SYN-A", source_kind="public",
            source_reference="https://example.invalid/synthetic/catalog",
            artifact_reference=(
                "https://raw.githubusercontent.com/OTRF/Security-Datasets/"
                + REVISION + "/" + ARTIFACT_PATH),
            upstream_revision=REVISION, license_status="identified",
            license_name="synthetic-test-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            environment_candidate="A", provisional_role="a_candidate",
            parent_dataset_id="SYN-DATASET", collection_id="SYN-COLLECTION",
            run_id="SYN-RUN",
            scenario_family="synthetic",
        )
        registry = SourceRegistry().register(spec, actor="synthetic", at_utc=NOW)
        save_private_manifest(registry, self.private)
        registry = registry.begin_rights_review("SYN-A", actor="synthetic", at_utc=NOW)
        save_private_manifest(registry, self.private)
        registry = registry.approve_acquisition(
            "SYN-A", private_root=self.private, evidence_ref="rights.txt",
            reviewer="synthetic", permission_scope="synthetic fixture only",
            reviewed_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.private)
        registry = registry.register_artifact(
            "SYN-A", raw_root=self.raw, private_root=self.private,
            raw_ref="host.zip", custodian="synthetic",
            method="synthetic_fixture", acquired_at_utc=NOW,
            recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.private)
        self.registry = registry
        self.docs = {}
        for name in ("approval", "a-rights", "lineage", "custody", "boundary", "id-policy"):
            content = f"synthetic {name} review only".encode()
            (self.private / f"{name}.txt").write_bytes(content)
            self.docs[name] = (f"{name}.txt", sha(content))
        source = self.registry.get("SYN-A")
        self.decision = SoloDevelopmentDecision(
            decision_id="SYN-SOLO", version=1, state="approved",
            candidate_id="SYN-A", source_manifest_sha256=registry.sha256,
            artifact_reference=source.artifact_reference,
            artifact_sha256=source.persisted_sha256, owner_id="Minh An",
            partition="train", approval_reference=self.docs["approval"][0],
            approval_sha256=self.docs["approval"][1],
            rights_reference=self.docs["a-rights"][0],
            rights_sha256=self.docs["a-rights"][1],
            lineage_reference=self.docs["lineage"][0],
            lineage_sha256=self.docs["lineage"][1],
            custody_reference=self.docs["custody"][0],
            custody_sha256=self.docs["custody"][1],
            boundary_reference=self.docs["boundary"][0],
            boundary_sha256=self.docs["boundary"][1],
            evidence_id_policy_reference=self.docs["id-policy"][0],
            evidence_id_policy_sha256=self.docs["id-policy"][1],
            limitations="synthetic fixture; no real A access",
            decided_at_utc=NOW + timedelta(minutes=1),
        )
        save_solo_development_decision(self.decision, self.private)
        member = validate_zip_member(
            self.archive, artifact_path=ARTIFACT_PATH,
            upstream_revision=REVISION, expected_artifact_sha256=sha(self.archive),
            member_name="host.jsonl", expected_member_sha256=sha(MEMBER_BYTES),
        )
        reviewed_ids = []
        for ordinal, offset, raw in ((1, 0, FIRST), (2, len(FIRST), SECOND)):
            occurrence = replay_jsonl_occurrence(
                member, candidate_id="SYN-A", ordinal=ordinal,
                byte_offset=offset, byte_length=len(raw), expected_raw_sha256=sha(raw))
            reviewed_ids.append(preview_scoped_id({
                "policy_version": POLICY_VERSION,
                "source_event_key": occurrence.source_id_preview,
                "tenant_id": "SYN-TENANT", "incident_id": "SYN-INCIDENT",
            }))
        scope = {
            "version": "d021-scope-review-2", "candidate_id": "SYN-A",
            "tenant_id": "SYN-TENANT", "incident_id": "SYN-INCIDENT",
            "partition": "train", "source_manifest_sha256": registry.sha256,
            "solo_decision_sha256": self.decision.sha256,
            "artifact_sha256": source.persisted_sha256,
            "boundary_reference": self.docs["boundary"][0],
            "boundary_sha256": self.docs["boundary"][1],
            "reviewer_id": "Minh An", "reviewed_at_utc": NOW.isoformat(),
            "alert_ids": ["SYN-ALERT"], "evidence_ids": reviewed_ids,
            "run_id": "SYN-RUN",
            "start_utc": (NOW - timedelta(minutes=1)).isoformat(),
            "end_utc": (NOW + timedelta(minutes=1)).isoformat(),
        }
        self.scope_content = canonical_bytes(scope)
        (self.private / "scope.json").write_bytes(self.scope_content)
        self.head: str | None = None

    def args(self, *, ordinal: int = 1, event: EvidenceEvent | None = None,
             head: str | None = None) -> dict[str, object]:
        raw = FIRST if ordinal == 1 else SECOND
        offset = 0 if ordinal == 1 else len(FIRST)
        member = validate_zip_member(
            self.archive, artifact_path=ARTIFACT_PATH,
            upstream_revision=REVISION, expected_artifact_sha256=sha(self.archive),
            member_name="host.jsonl", expected_member_sha256=sha(MEMBER_BYTES),
        )
        occurrence = replay_jsonl_occurrence(
            member, candidate_id="SYN-A", ordinal=ordinal,
            byte_offset=offset, byte_length=len(raw), expected_raw_sha256=sha(raw),
        )
        source_id = occurrence.source_id_preview
        evidence_id = preview_scoped_id({
            "policy_version": POLICY_VERSION, "source_event_key": source_id,
            "tenant_id": "SYN-TENANT", "incident_id": "SYN-INCIDENT",
        })
        if event is None:
            event = EvidenceEvent(
                evidence_id=evidence_id, incident_id="SYN-INCIDENT",
                tenant_id="SYN-TENANT", normalized_fields={"event": ordinal},
                provenance=EvidenceProvenance(
                    source="SYN-A", timestamp_utc=NOW,
                    raw_message=raw.decode("utf-8"),
                    raw_message_ref="real-occurrence:" + source_id,
                    sha256=sha(raw), acquisition_method="synthetic_fixture",
                ),
            )
        return dict(
            registry=self.registry, candidate_id="SYN-A",
            source_private_root=self.private, raw_root=self.raw,
            trusted_solo_head_sha256=self.decision.sha256, partition="train",
            scope_review_reference="scope.json",
            trusted_scope_sha256=sha(self.scope_content),
            trusted_audit_head_sha256=self.head if head is None else head,
            member_name="host.jsonl", member_sha256=sha(MEMBER_BYTES),
            ordinal=ordinal, byte_offset=offset, byte_length=len(raw),
            raw_sha256=sha(raw), event=event,
            parser_revision="d021-jsonl-outer-v1",
            actor_id="Minh An", at_utc=NOW + timedelta(minutes=2),
        )

    def allocate(self, **changes):
        arguments = self.args()
        arguments.update(changes)
        return self.ledger.allocate_zip_jsonl(**arguments)

    def corrected_args(self, *, incident_id: str = "SYN-CORRECTED",
                       tenant_id: str = "SYN-TENANT") -> dict[str, object]:
        scope = json.loads(self.scope_content)
        scope["tenant_id"] = tenant_id
        scope["incident_id"] = incident_id
        args = self.args()
        event_data = args["event"].model_dump(mode="json")
        source_id = event_data["provenance"]["raw_message_ref"].removeprefix(
            "real-occurrence:")
        event_data["evidence_id"] = preview_scoped_id({
            "policy_version": POLICY_VERSION, "source_event_key": source_id,
            "tenant_id": tenant_id, "incident_id": incident_id,
        })
        event_data["tenant_id"] = tenant_id
        event_data["incident_id"] = incident_id
        scope["evidence_ids"] = [event_data["evidence_id"]]
        content = canonical_bytes(scope)
        (self.private / "corrected-scope.json").write_bytes(content)
        args.update(scope_review_reference="corrected-scope.json",
                    trusted_scope_sha256=sha(content),
                    event=EvidenceEvent.model_validate(event_data))
        return args

    def transition_args(self, prior, *, action: str,
                        target: dict[str, object] | None = None,
                        reason_code: str = "reviewed_scope_correction") -> dict[str, object]:
        args = dict(target or self.args())
        new_id = args["event"].evidence_id if action == "correct" else None
        at_utc = NOW + timedelta(minutes=3)
        review = {
            "version": "d021-transition-review-1", "action": action,
            "actor_id": "Minh An", "at_utc": at_utc.isoformat(),
            "reason_code": reason_code, "source_id": prior.source_id,
            "previous_evidence_id": prior.evidence_id,
            "evidence_id": new_id,
            "previous_scope_review_sha256": (
                args["trusted_scope_sha256"] if action == "revoke"
                else sha(self.scope_content)),
            "scope_review_sha256": args["trusted_scope_sha256"],
            "authorization_head_sha256": self.decision.sha256,
            "expected_audit_head_sha256": prior.audit_head_sha256,
        }
        content = canonical_bytes(review)
        reference = f"transition-{action}-{prior.audit_head_sha256[:12]}.json"
        path = self.private / reference
        if path.exists():
            self.assertEqual(path.read_bytes(), content)
        else:
            with path.open("xb") as stream:
                stream.write(content)
        args.update(trusted_audit_head_sha256=prior.audit_head_sha256,
                    transition_action=action,
                    transition_review_reference=reference,
                    trusted_transition_sha256=sha(content),
                    previous_evidence_id=prior.evidence_id,
                    at_utc=at_utc)
        return args

    def test_durable_replay_idempotence_and_distinct_occurrences(self) -> None:
        first = self.allocate()
        self.assertTrue(first.newly_allocated)
        self.assertEqual(self.ledger.verify_head(first.audit_head_sha256), 1)
        self.head = first.audit_head_sha256
        again = self.allocate()
        self.assertEqual(again, type(first)(first.source_id, first.evidence_id,
                                            first.audit_head_sha256, False))
        self.assertFalse(self.allocate(permit_new=False).newly_allocated)
        with self.assertRaises(PermissionError):
            self.ledger.allocate_zip_jsonl(**(self.args(ordinal=2) | {
                "permit_new": False}))
        second = self.ledger.allocate_zip_jsonl(**self.args(ordinal=2))
        self.assertNotEqual(first.source_id, second.source_id)
        self.assertNotEqual(first.evidence_id, second.evidence_id)
        self.assertEqual(RealEvidenceLedger(self.ledger_root).verify_head(
            second.audit_head_sha256), 2)
        with self.assertRaisesRegex(LedgerError, "stale_or_unanchored"):
            self.ledger.verify_head(first.audit_head_sha256)

    def test_authorization_scope_and_actor_denials_precede_write(self) -> None:
        for change in (
            {"trusted_solo_head_sha256": "0" * 64},
            {"partition": "validation"},
            {"trusted_scope_sha256": "0" * 64},
            {"actor_id": "invented reviewer"},
        ):
            with self.subTest(change=change), self.assertRaises((ValueError, PermissionError)):
                self.allocate(**change)
        self.assertEqual(self.ledger.verify_head(None), 0)
        (self.private / "boundary.txt").write_bytes(b"tampered")
        with self.assertRaises((ValueError, PermissionError)):
            self.allocate()

    def test_changed_artifact_member_record_and_event_fail_closed(self) -> None:
        for change in ({"member_sha256": "0" * 64},
                       {"raw_sha256": "0" * 64}, {"byte_offset": 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.allocate(**change)
        event = self.args()["event"]
        wrong_scope = EvidenceEvent.model_validate(
            event.model_dump(mode="json") | {"tenant_id": "OTHER"})
        with self.assertRaises(PermissionError):
            self.allocate(event=wrong_scope)
        unsupported_view = EvidenceEvent.model_validate(
            event.model_dump(mode="json") | {
                "normalized_fields": {"incident_outcome": "invented"}})
        with self.assertRaises(PermissionError):
            self.allocate(event=unsupported_view)
        with self.assertRaises(LedgerError):
            self.allocate(parser_revision="unknown-parser")
        outside = event.model_dump(mode="json")
        outside["provenance"]["timestamp_utc"] = (
            NOW + timedelta(hours=2)).isoformat()
        with self.assertRaises(PermissionError):
            self.allocate(event=EvidenceEvent.model_validate(outside))
        (self.raw / "host.zip").write_bytes(b"changed archive")
        with self.assertRaises((ValueError, PermissionError)):
            self.allocate()
        self.assertEqual(self.ledger.verify_head(None), 0)

    def test_reviewed_membership_and_scope_version_are_required(self) -> None:
        scope = json.loads(self.scope_content)
        scope["evidence_ids"] = scope["evidence_ids"][1:]
        altered = canonical_bytes(scope)
        (self.private / "scope.json").write_bytes(altered)
        with self.assertRaises(PermissionError):
            self.allocate(trusted_scope_sha256=sha(altered))
        scope["evidence_ids"] = json.loads(self.scope_content)["evidence_ids"]
        scope["version"] = "d021-scope-review-1"
        altered = canonical_bytes(scope)
        (self.private / "scope.json").write_bytes(altered)
        with self.assertRaises(PermissionError):
            self.allocate(trusted_scope_sha256=sha(altered))
        self.assertEqual(self.ledger.verify_head(None), 0)

    def test_duplicate_scope_and_digest_collision_are_denied(self) -> None:
        first = self.allocate()
        self.head = first.audit_head_sha256
        original = self.args()["event"]
        changed = EvidenceEvent.model_validate(
            original.model_dump(mode="json") | {"normalized_fields": {"changed": True}})
        with self.assertRaises(PermissionError):
            self.allocate(event=changed)
        attempted = self.corrected_args()
        with self.assertRaises(QuarantinedAllocation) as result:
            self.ledger.allocate_zip_jsonl(**attempted)
        quarantine_head = result.exception.audit_head_sha256
        self.assertEqual(result.exception.reason_code, "source_already_bound")
        self.assertEqual(self.ledger.verify_head(quarantine_head), 2)
        attempted["trusted_audit_head_sha256"] = quarantine_head
        with self.assertRaises(QuarantinedAllocation) as duplicate:
            self.ledger.allocate_zip_jsonl(**attempted)
        self.assertEqual(duplicate.exception.audit_head_sha256, quarantine_head)
        self.assertEqual(self.ledger.verify_head(quarantine_head), 2)

    def test_reviewed_correction_and_revocation_preserve_immutable_history(self) -> None:
        first = self.allocate()
        original_path = next((self.ledger_root / "events").iterdir())
        original_bytes = original_path.read_bytes()
        correction_args = self.transition_args(
            first, action="correct", target=self.corrected_args())
        corrected = self.ledger.allocate_zip_jsonl(**correction_args)
        self.assertTrue(corrected.active)
        self.assertNotEqual(corrected.evidence_id, first.evidence_id)
        self.assertEqual(original_path.read_bytes(), original_bytes)
        self.assertEqual(RealEvidenceLedger(self.ledger_root).verify_head(
            corrected.audit_head_sha256), 2)
        with self.assertRaises(PermissionError):
            self.ledger.allocate_zip_jsonl(**(self.args() | {
                "trusted_audit_head_sha256": corrected.audit_head_sha256,
                "permit_new": False}))
        self.assertFalse(self.ledger.allocate_zip_jsonl(**(self.corrected_args() | {
            "trusted_audit_head_sha256": corrected.audit_head_sha256,
            "permit_new": False})).newly_allocated)
        retry = correction_args | {"trusted_audit_head_sha256": corrected.audit_head_sha256}
        self.assertEqual(self.ledger.allocate_zip_jsonl(**retry).audit_head_sha256,
                         corrected.audit_head_sha256)

        revoke_args = self.transition_args(
            corrected, action="revoke", target=self.corrected_args(),
            reason_code="source_scope_revoked")
        revoked = self.ledger.allocate_zip_jsonl(**revoke_args)
        self.assertFalse(revoked.active)
        self.assertEqual(original_path.read_bytes(), original_bytes)
        self.assertEqual(RealEvidenceLedger(self.ledger_root).verify_head(
            revoked.audit_head_sha256), 3)
        with self.assertRaises(PermissionError):
            self.ledger.allocate_zip_jsonl(**(self.corrected_args() | {
                "trusted_audit_head_sha256": revoked.audit_head_sha256,
                "permit_new": False}))
        retry_revoke = revoke_args | {"trusted_audit_head_sha256": revoked.audit_head_sha256}
        self.assertEqual(self.ledger.allocate_zip_jsonl(**retry_revoke).audit_head_sha256,
                         revoked.audit_head_sha256)
        with self.assertRaisesRegex(LedgerError, "stale_or_unanchored"):
            self.ledger.verify_head(corrected.audit_head_sha256)

    def test_transition_rejects_wrong_predecessor_actor_and_review_tamper(self) -> None:
        first = self.allocate()
        args = self.transition_args(first, action="correct", target=self.corrected_args())
        for change in ({"previous_evidence_id": "REAL-EV1-" + "A" * 52},
                       {"actor_id": "wrong actor"},
                       {"trusted_transition_sha256": "0" * 64},
                       {"transition_action": "unsupported"}):
            with self.subTest(change=change), self.assertRaises((ValueError, PermissionError)):
                self.ledger.allocate_zip_jsonl(**(args | change))
        self.assertEqual(self.ledger.verify_head(first.audit_head_sha256), 1)
        corrected = self.ledger.allocate_zip_jsonl(**args)
        review_file = self.private / args["transition_review_reference"]
        review_file.write_bytes(b"changed")
        with self.assertRaises((ValueError, PermissionError)):
            self.ledger.allocate_zip_jsonl(**(self.corrected_args() | {
                "trusted_audit_head_sha256": corrected.audit_head_sha256,
                "permit_new": False}))

    def test_interrupted_correction_does_not_publish_partial_binding(self) -> None:
        first = self.allocate()
        original_path = next((self.ledger_root / "events").iterdir())
        original_bytes = original_path.read_bytes()
        args = self.transition_args(first, action="correct", target=self.corrected_args())
        with mock.patch("egis_soc.real_evidence_ledger.os.link",
                        side_effect=OSError("synthetic link failure")):
            with self.assertRaises(OSError):
                self.ledger.allocate_zip_jsonl(**args)
        self.assertEqual(self.ledger.verify_head(first.audit_head_sha256), 1)
        self.assertEqual(original_path.read_bytes(), original_bytes)
        self.assertFalse((self.ledger_root / ".writer.lock").exists())

        real_link = os.link

        def link_then_interrupt(source, destination):
            real_link(source, destination)
            raise OSError("synthetic crash after correction publish")

        with mock.patch("egis_soc.real_evidence_ledger.os.link",
                        side_effect=link_then_interrupt):
            with self.assertRaises(OSError):
                self.ledger.allocate_zip_jsonl(**args)
        with self.assertRaisesRegex(LedgerError, "stale_or_unanchored"):
            self.ledger.verify_head(first.audit_head_sha256)
        event_paths = sorted((self.ledger_root / "events").iterdir())
        published_head = event_paths[-1].stem.split("-", 1)[1]
        self.assertEqual(self.ledger.verify_head(published_head), 2)
        self.assertEqual(original_path.read_bytes(), original_bytes)

    def test_replay_rejects_duplicate_locator_and_forged_digest_collision(self) -> None:
        first = self.allocate()
        path = next((self.ledger_root / "events").iterdir())
        original = json.loads(path.read_bytes())
        forged = dict(original)
        payload = dict(original["source_payload"])
        payload["raw_sha256"] = "f" * 64
        forged["sequence"] = 2
        forged["predecessor_sha256"] = first.audit_head_sha256
        forged["source_payload"] = payload
        forged["source_id"] = preview_source_id(payload)
        forged["evidence_id"] = preview_scoped_id({
            "policy_version": POLICY_VERSION,
            "source_event_key": forged["source_id"],
            "tenant_id": forged["tenant_id"],
            "incident_id": forged["incident_id"],
        })
        forged["raw_message_ref"] = "real-occurrence:" + forged["source_id"]
        content = canonical_bytes(forged)
        digest = sha(content)
        extra = self.ledger_root / "events" / f"000002-{digest}.json"
        extra.write_bytes(content)
        with self.assertRaisesRegex(LedgerError, "audit_duplicate_or_collision"):
            self.ledger.verify_head(digest)
        extra.unlink()

        forged["source_id"] = first.source_id
        content = canonical_bytes(forged)
        digest = sha(content)
        extra = self.ledger_root / "events" / f"000002-{digest}.json"
        extra.write_bytes(content)
        with self.assertRaisesRegex(LedgerError, "audit_identity_or_provenance"):
            self.ledger.verify_head(digest)

    def test_tamper_fork_orphan_lock_and_unpinned_publication_fail_closed(self) -> None:
        first = self.allocate()
        self.head = first.audit_head_sha256
        path = next((self.ledger_root / "events").iterdir())
        original = path.read_bytes()
        path.write_bytes(b"{}")
        with self.assertRaises(LedgerError):
            self.ledger.verify_head(self.head)
        path.write_bytes(original)
        fork = self.ledger_root / "events" / ("000001-" + "0" * 64 + ".json")
        fork.write_bytes(original)
        with self.assertRaises(LedgerError):
            self.ledger.verify_head(self.head)
        fork.unlink()
        (self.ledger_root / ".writer.lock").write_bytes(b"")
        with self.assertRaises(LedgerError):
            self.ledger.verify_head(self.head)
        (self.ledger_root / ".writer.lock").unlink()
        second = self.ledger.allocate_zip_jsonl(**self.args(ordinal=2))
        with self.assertRaisesRegex(LedgerError, "stale_or_unanchored"):
            self.ledger.verify_head(self.head)
        self.assertEqual(self.ledger.verify_head(second.audit_head_sha256), 2)

    def test_failed_publication_cleans_stage_and_requires_external_head(self) -> None:
        with mock.patch("egis_soc.real_evidence_ledger.os.link",
                        side_effect=OSError("synthetic publication failure")):
            with self.assertRaises(OSError):
                self.allocate()
        self.assertEqual(self.ledger.verify_head(None), 0)
        self.assertEqual(tuple(self.ledger_root.iterdir()), (self.ledger_root / "events",))

        real_link = os.link

        def link_then_interrupt(source, destination):
            real_link(source, destination)
            raise OSError("synthetic crash after exclusive publish")

        with mock.patch("egis_soc.real_evidence_ledger.os.link",
                        side_effect=link_then_interrupt):
            with self.assertRaises(OSError):
                self.allocate()
        with self.assertRaisesRegex(LedgerError, "stale_or_unanchored"):
            self.ledger.verify_head(None)
        self.assertFalse((self.ledger_root / ".writer.lock").exists())


if __name__ == "__main__":
    unittest.main()
