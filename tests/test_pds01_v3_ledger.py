"""Disposable guarded v3 ledger tests; generated XML, no real source IDs."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.public_xml_boundary_preview import preview_direct_xml_lines
from egis_soc.pds01_v3_ledger import (
    Pds01V3Ledger, V3LedgerError, V3Quarantined,
    load_approved_v3_membership, prepare_authorized_v3_artifact,
    iter_authorized_v3_batches,
    verify_v3_owner_grant,
)
from egis_soc.splunk_xml_replay import prepare_synthetic_pds01_xml_replay


PATH = "datasets/malware/dcrat/dcrat_explorer_url/sysmon.log"
REVISION = "eac2f8f675ec31a6618003399dcc53641524e673"
MANIFEST_SHA = "882ee7a221303ba36d9414932ebdba017a46686194a3411953679542023d4786"
NOW = datetime(2026, 1, 3, tzinfo=timezone.utc)


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def xml(number: int) -> bytes:
    return (
        '<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
        '<EventID>1</EventID><TimeCreated SystemTime="2026-01-01T00:00:01Z"/>'
        '<Computer>SYN-HOST</Computer>'
        '<Channel>Microsoft-Windows-Sysmon/Operational</Channel>'
        f'<EventRecordID>{number}</EventRecordID></System></Event>'
    ).encode()


class Pds01V3LedgerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.private = self.root / "private"
        self.private.mkdir()
        (self.private / "rights.txt").write_bytes(b"synthetic rights only")
        self.ledger_root = self.root / "ledger"
        (self.ledger_root / "events").mkdir(parents=True)
        self.pin_root = self.root / "owner-pins"
        self.pin_root.mkdir()
        self.ledger = Pds01V3Ledger(self.ledger_root)
        self.artifact = xml(1) + b"\n" + xml(2) + b"\r\n"
        rows = preview_direct_xml_lines(self.artifact)
        self.manifest = canonical_bytes({
            "version": "d021-v3-xml-boundaries-1", "candidate_id": "S05",
            "repository": "github.com/splunk/attack_data",
            "artifact_path": PATH, "upstream_revision": REVISION,
            "artifact_sha256": sha(self.artifact), "member_name": None,
            "member_sha256": None, "record_kind": "xml_record",
            "records": [dict(ordinal=row.ordinal, byte_offset=row.byte_offset,
                             byte_length=row.byte_length, raw_sha256=row.raw_sha256,
                             event_record_id=row.event_record_id,
                             event_time_utc=row.event_time_utc,
                             event_code=row.event_code, channel=row.channel)
                        for row in rows],
        })
        self.occurrences = prepare_synthetic_pds01_xml_replay(
            self.artifact, self.manifest,
            trusted_manifest_sha256=sha(self.manifest),
            expected_candidate_id="S05", expected_artifact_path=PATH,
            expected_artifact_sha256=sha(self.artifact))
        tsv = io.StringIO(newline="")
        writer = csv.writer(tsv, delimiter="\t", lineterminator="\n")
        writer.writerow(("source_key", "ordinal", "byte_offset", "byte_length",
                         "raw_sha256", "proposed_membership"))
        for row in rows:
            writer.writerow(("S05-01", row.ordinal, row.byte_offset, row.byte_length,
                             row.raw_sha256, "PROPOSED_INCLUDE"))
        self.membership = tsv.getvalue().encode("utf-8-sig")
        self.grant_data = {
            "version": "pds01-d020-source-grant-1", "decision": "APPROVE_D020",
            "owner_id": "Minh An", "reviewed_at_utc": "2026-01-02T00:00:00+00:00",
            "candidate_id": "S05", "artifact_key": "S05-01",
            "artifact_path": PATH, "artifact_sha256": sha(self.artifact),
            "pds01_manifest_sha256": MANIFEST_SHA,
            "source_review_package_sha256": "a" * 64,
            "owner_response_sha256": "d" * 64,
            "boundary_manifest_sha256": sha(self.manifest),
            "membership_manifest_sha256": sha(self.membership),
            "membership_action": "ACCEPT_PROPOSAL", "reviewed_member_count": 2,
            "custody_head_sha256": "b" * 64,
            "tenant_id": "SYN-TENANT", "incident_id": "SYN-INCIDENT",
            "triage_anchor_ref": "PDS01-LOC3-" + "A" * 52,
            "start_utc": "2026-01-01T00:00:00+00:00",
            "end_utc": "2026-01-01T00:00:02+00:00",
            "original_run_id": "UNKNOWN",
            "lineage_component": "PDS01-ATTACK_RANGE-UNRESOLVED",
            "partition": "train", "rights_evidence_ref": "rights.txt",
            "rights_evidence_sha256": sha(b"synthetic rights only"),
            "rights_status": "A_DEVELOPMENT_LOCAL_VERIFIED",
            "privacy_status": "REVIEWED_LOCAL_ONLY",
            "notices_status": "RETAINED",
            "rationale": "synthetic fixture approval only",
        }

    def grant(self, **changes):
        raw = canonical_bytes(self.grant_data | changes)
        return verify_v3_owner_grant(
            raw, trusted_sha256=sha(raw), private_root=self.private,
            expected_candidate_id="S05", expected_artifact_key="S05-01",
            expected_artifact_path=PATH,
            expected_artifact_sha256=sha(self.artifact),
            expected_boundary_manifest_sha256=sha(self.manifest),
            expected_membership_manifest_sha256=sha(self.membership),
            expected_reviewed_member_count=2,
            expected_source_review_package_sha256="a" * 64,
            expected_owner_response_sha256="d" * 64,
            verified_custody_head_sha256="b" * 64)

    def prepared(self, **changes):
        grant = self.grant(**changes)
        return grant, prepare_authorized_v3_artifact(
            self.artifact, self.manifest, self.membership, grant=grant)

    def test_full_replay_ledger_restart_idempotence_and_bundle(self):
        grant, prepared = self.prepared()
        genesis_path, genesis_sha = self.ledger.pin_current_head(
            head_sha256=None, pin_root=self.pin_root)
        self.assertIsNone(self.ledger.verify_owner_pin(
            pin_path=genesis_path, trusted_pin_sha256=genesis_sha))
        chunks = list(iter_authorized_v3_batches(
            self.artifact, self.manifest, self.membership,
            grant=grant, batch_size=1))
        self.assertEqual(tuple(item for batch in chunks for item in batch), prepared)
        head, ids = self.ledger.allocate_batch(
            prepared, grant=grant, trusted_head_sha256=None,
            boundary_manifest_sha256=sha(self.manifest),
            membership_manifest_sha256=sha(self.membership),
            actor_id="Minh An", at_utc=NOW)
        self.assertEqual(len(ids), 2)
        self.assertTrue(all(value.startswith("REAL-EV3-") for value in ids))
        self.assertEqual(self.ledger.verify_head(head), 1)
        pin_path, pin_sha = self.ledger.pin_current_head(
            head_sha256=head, pin_root=self.pin_root)
        self.assertEqual(self.ledger.verify_owner_pin(
            pin_path=pin_path, trusted_pin_sha256=pin_sha), head)
        with self.assertRaises(V3LedgerError):
            self.ledger.verify_owner_pin(
                pin_path=genesis_path, trusted_pin_sha256=genesis_sha)
        restarted = Pds01V3Ledger(self.ledger_root)
        self.assertEqual(restarted.allocate_batch(
            prepared, grant=grant, trusted_head_sha256=head,
            boundary_manifest_sha256=sha(self.manifest),
            membership_manifest_sha256=sha(self.membership),
            actor_id="Minh An", at_utc=NOW), (head, ids))
        bundle = restarted.build_bundle(
            trusted_head_sha256=head, grant=grant, expected_evidence_ids=ids)
        self.assertEqual(bundle.evidence_ids, ids)
        self.assertEqual(bundle.tenant_id, "SYN-TENANT")
        with self.assertRaisesRegex(PermissionError, "unallocated_or_cross_scope"):
            restarted.build_bundle(trusted_head_sha256=head, grant=grant,
                                   expected_evidence_ids=ids[:1])

    def test_missing_approval_or_tampered_membership_no_mutation(self):
        for changes in ({"decision": "PENDING"},
                        {"privacy_status": "UNKNOWN"},
                        {"custody_head_sha256": "c" * 64}):
            with self.subTest(changes=changes), self.assertRaises(PermissionError):
                self.grant(**changes)
        grant = self.grant()
        with self.assertRaisesRegex(PermissionError, "membership_manifest_hash_mismatch"):
            load_approved_v3_membership(self.membership + b"x", grant=grant)
        with self.assertRaisesRegex(PermissionError, "approved_v3_byte_manifest_missing"):
            prepare_authorized_v3_artifact(
                self.artifact, self.manifest + b"x", self.membership,
                grant=grant)
        self.assertEqual(tuple(self.ledger.events.iterdir()), ())

    def test_scope_collision_quarantine_and_stale_head(self):
        grant, prepared = self.prepared()
        head, _ = self.ledger.allocate_batch(
            prepared, grant=grant, trusted_head_sha256=None,
            boundary_manifest_sha256=sha(self.manifest),
            membership_manifest_sha256=sha(self.membership),
            actor_id="Minh An", at_utc=NOW)
        other_grant, other = self.prepared(incident_id="SYN-OTHER")
        with self.assertRaises(V3Quarantined) as raised:
            self.ledger.allocate_batch(
                other, grant=other_grant, trusted_head_sha256=head,
                boundary_manifest_sha256=sha(self.manifest),
                membership_manifest_sha256=sha(self.membership),
                actor_id="Minh An", at_utc=NOW)
        quarantine_head = raised.exception.audit_head_sha256
        self.assertEqual(self.ledger.verify_head(quarantine_head), 2)
        with self.assertRaisesRegex(V3LedgerError, "stale_or_unpinned"):
            self.ledger.verify_head(head)
        with self.assertRaisesRegex(PermissionError, "unallocated_or_cross_scope"):
            self.ledger.build_bundle(trusted_head_sha256=quarantine_head,
                                     grant=other_grant,
                                     expected_evidence_ids=tuple(x.evidence_id for x in other))

    def test_append_only_reviewed_correction_and_revocation(self):
        grant, prepared = self.prepared()
        head, old_ids = self.ledger.allocate_batch(
            prepared, grant=grant, trusted_head_sha256=None,
            boundary_manifest_sha256=sha(self.manifest),
            membership_manifest_sha256=sha(self.membership),
            actor_id="Minh An", at_utc=NOW)
        corrected_grant, corrected = self.prepared(incident_id="SYN-OTHER")

        def review(action, source_id, previous, replacement, previous_head):
            return canonical_bytes({
                "version": "pds01-v3-transition-review-1",
                "action": action, "owner_id": "Minh An",
                "reviewed_at_utc": NOW.isoformat(),
                "source_id": source_id,
                "previous_evidence_id": previous,
                "new_evidence_id": replacement,
                "previous_ledger_head_sha256": previous_head,
                "reason": "synthetic owner scope correction",
            })

        first_review = review("correct", prepared[0].source_id, old_ids[0],
                              corrected[0].evidence_id, head)
        corrected_head = self.ledger.append_transition(
            action="correct", source_id=prepared[0].source_id,
            review_raw=first_review, trusted_review_sha256=sha(first_review),
            trusted_head_sha256=head, actor_id="Minh An", at_utc=NOW,
            new_binding=corrected[0], new_grant=corrected_grant)
        self.assertEqual(self.ledger.verify_head(corrected_head), 2)
        with self.assertRaises(PermissionError):
            self.ledger.build_bundle(trusted_head_sha256=corrected_head,
                                     grant=grant, expected_evidence_ids=old_ids)
        with self.assertRaises(PermissionError):
            self.ledger.build_bundle(
                trusted_head_sha256=corrected_head, grant=corrected_grant,
                expected_evidence_ids=tuple(item.evidence_id for item in corrected))
        second_review = review("correct", prepared[1].source_id, old_ids[1],
                               corrected[1].evidence_id, corrected_head)
        complete_head = self.ledger.append_transition(
            action="correct", source_id=prepared[1].source_id,
            review_raw=second_review, trusted_review_sha256=sha(second_review),
            trusted_head_sha256=corrected_head, actor_id="Minh An", at_utc=NOW,
            new_binding=corrected[1], new_grant=corrected_grant)
        new_ids = tuple(item.evidence_id for item in corrected)
        self.assertEqual(self.ledger.build_bundle(
            trusted_head_sha256=complete_head, grant=corrected_grant,
            expected_evidence_ids=new_ids).evidence_ids, new_ids)
        revoke_review = review("revoke", prepared[0].source_id, new_ids[0],
                               None, complete_head)
        revoked_head = self.ledger.append_transition(
            action="revoke", source_id=prepared[0].source_id,
            review_raw=revoke_review,
            trusted_review_sha256=sha(revoke_review),
            trusted_head_sha256=complete_head,
            actor_id="Minh An", at_utc=NOW)
        self.assertEqual(self.ledger.verify_head(revoked_head), 4)
        with self.assertRaises(PermissionError):
            self.ledger.build_bundle(
                trusted_head_sha256=revoked_head, grant=corrected_grant,
                expected_evidence_ids=new_ids)

    def test_orphan_lock_and_tampered_event_fail_closed(self):
        grant, prepared = self.prepared()
        lock = self.ledger_root / ".writer.lock"
        lock.write_bytes(b"interrupted synthetic writer")
        with self.assertRaises(FileExistsError):
            self.ledger.allocate_batch(
                prepared, grant=grant, trusted_head_sha256=None,
                boundary_manifest_sha256=sha(self.manifest),
                membership_manifest_sha256=sha(self.membership),
                actor_id="Minh An", at_utc=NOW)
        self.assertEqual(tuple(self.ledger.events.iterdir()), ())
        lock.unlink()
        head, _ = self.ledger.allocate_batch(
            prepared, grant=grant, trusted_head_sha256=None,
            boundary_manifest_sha256=sha(self.manifest),
            membership_manifest_sha256=sha(self.membership),
            actor_id="Minh An", at_utc=NOW)
        event = next(self.ledger.events.iterdir())
        event.write_bytes(event.read_bytes() + b" ")
        with self.assertRaises(V3LedgerError):
            self.ledger.verify_head(head)


if __name__ == "__main__":
    unittest.main()
