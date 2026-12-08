"""Disposable PDS-01 custody/intake tests; no public payload is fetched."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from egis_soc.public_dev_intake import (
    PublicDevIntake, load_pds01_manifest, verify_pinned_lfs_pointer,
)
from egis_soc.public_pilot_intake import (
    Artifact, PublicPilotIntakeError, _canonical,
)
from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_v3_ledger import verify_v3_owner_grant


class PublicDevIntakeTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.workspace = root / "workspace"
        self.workspace.mkdir()
        self.external = root / "owner-offline-fixture"
        self.external.mkdir()
        for name in ("audit", "heads", "pins"):
            (self.external / name).mkdir()
        self.payloads = {
            "S01-01": b"synthetic first\n",
            "S04-01": b"synthetic system\r\n",
            "S04-02": b"synthetic sysmon\n",
        }
        self.manifest = self.workspace / "pds01.md"
        rows = []
        for key, raw in self.payloads.items():
            group = key[:3]
            rows.append(
                f"| {group} | `datasets/malware/synthetic/{key}.log` | "
                f"`{hashlib.sha256(raw).hexdigest()}` | {len(raw)} |")
        self.manifest.write_text("fixture only\n" + "\n".join(rows) + "\n",
                                 encoding="utf-8")
        self.digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        for name in ("public-dev-raw", "public-dev-audit", "public-dev-heads",
                     "public-dev-pins"):
            (self.workspace / "data" / name).mkdir(parents=True)
        self.store = PublicDevIntake(
            self.workspace, manifest=self.manifest,
            expected_manifest_sha256=self.digest, expected_count=3,
            expected_groups=frozenset({"S01", "S04"}), custody_check=lambda _: None,
            local_backup_root=self.external,
        )

    def pin(self, sequence: int, head: str | None) -> Path:
        record = {
            "version": "public-dev-owner-pin-1", "sequence": sequence,
            "head_sha256": head, "manifest_sha256": self.digest,
            "observed_at_utc": datetime.now(timezone.utc).isoformat(),
            "owner_id": "Minh An",
            "purpose": "genesis" if sequence == 0 else "current_head",
        }
        path = self.external / f"pin-{sequence}.json"
        path.write_bytes(_canonical(record))
        return path

    def local_pin(self, sequence: int, head: str | None) -> Path:
        for name, source in (("audit", self.store.audit), ("heads", self.store.heads),
                             ("pins", self.store.pins)):
            for item in source.iterdir():
                target = self.external / name / item.name
                if not target.exists():
                    target.write_bytes(item.read_bytes())
        record = {
            "backup_root": self.external.as_posix(),
            "classification": "LOCAL_SAME_HOST_DEV_BACKUP",
            "head_sha256": head, "manifest_sha256": self.digest,
            "observed_at_utc": datetime.now(timezone.utc).isoformat(),
            "owner_id": "Minh An", "purpose": "genesis" if sequence == 0 else "current_head",
            "raw_payload_backup": False, "sequence": sequence,
            "version": "public-dev-local-pin-2",
        }
        path = self.external / f"local-pin-{sequence}.json"
        path.write_bytes(_canonical(record))
        return path

    def test_manifest_and_separate_root_are_exact(self) -> None:
        artifacts, groups = load_pds01_manifest(
            self.manifest, expected_sha256=self.digest, expected_count=3,
            expected_groups=frozenset({"S01", "S04"}))
        self.assertEqual(set(artifacts), set(self.payloads))
        self.assertEqual(groups["S04-02"], "S04")
        self.assertEqual(self.store.metadata_status()["sequence"], 0)
        self.assertFalse((self.workspace / "data" / "public-pilot-raw").exists())
        foreign = self.store.raw / "foreign.log"
        foreign.write_bytes(b"fixture only")
        with self.assertRaisesRegex(PublicPilotIntakeError, "unexpected_or_missing_payload_path"):
            self.store.metadata_status()
        foreign.unlink()
        self.manifest.write_bytes(self.manifest.read_bytes() + b"changed\n")
        with self.assertRaisesRegex(PublicPilotIntakeError, "manifest_sha256_mismatch"):
            load_pds01_manifest(self.manifest, expected_sha256=self.digest,
                                expected_count=3,
                                expected_groups=frozenset({"S01", "S04"}))

    def test_genesis_pin_acquisition_and_stale_head_denial(self) -> None:
        genesis = self.pin(0, None)
        first = self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                          external_pin_path=genesis)
        self.assertEqual(first["sha256"], hashlib.sha256(self.payloads["S01-01"]).hexdigest())
        self.assertEqual(self.store.groups["S01-01"], "S01")
        self.assertEqual(self.store.audit_version, "public-dev-intake-1")
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        with self.assertRaisesRegex(PublicPilotIntakeError, "external_pin_does_not_match"):
            self.store.acquire_stream("S04-01", io.BytesIO(self.payloads["S04-01"]),
                                      external_pin_path=genesis)
        self.assertFalse((self.store.raw / "S04-01.log").exists())
        trusted = self.pin(2, first["audit_head_sha256"])
        second = self.store.acquire_stream("S04-01", io.BytesIO(self.payloads["S04-01"]),
                                           external_pin_path=trusted)
        self.store.pin_current_head(observed_head_sha256=second["audit_head_sha256"])
        self.assertEqual(self.store.metadata_status()["states"],
                         {"S01-01": "acquired", "S04-01": "acquired"})
        audit = "".join(path.read_text(encoding="utf-8")
                        for path in self.store.audit.glob("*.json"))
        self.assertNotIn("synthetic first", audit)

    def test_pin_location_tamper_and_failed_acquisition(self) -> None:
        genesis = self.pin(0, None)
        with self.assertRaisesRegex(PublicPilotIntakeError, "location_or_size"):
            self.store.verify_external_pin(self.manifest)
        genesis.write_bytes(genesis.read_bytes() + b" ")
        with self.assertRaisesRegex(PublicPilotIntakeError, "external_pin_does_not_match"):
            self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                      external_pin_path=genesis)
        genesis.write_bytes(genesis.read_bytes()[:-1])
        with self.assertRaisesRegex(PublicPilotIntakeError, "download_digest_or_size"):
            self.store.acquire_stream("S01-01", io.BytesIO(b"wrong bytes\n"),
                                      external_pin_path=genesis)
        self.assertEqual(self.store._replay()[2], {"S01-01": "acquire_failed"})
        self.assertEqual((self.store.raw / "S01-01.log").read_bytes(), b"wrong bytes\n")
        with self.assertRaisesRegex(PublicPilotIntakeError, "current_head_not_separately_pinned"):
            self.store.acquire_stream("S04-01", io.BytesIO(self.payloads["S04-01"]),
                                      external_pin_path=genesis)

    def test_duplicate_and_d026_path_rejected(self) -> None:
        row = ("| S01 | `datasets/malware/synthetic/x.log` | `" + "a" * 64 + "` | 4 |")
        self.manifest.write_text("fixture\n" + row + "\n" + row + "\n", encoding="utf-8")
        digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PublicPilotIntakeError, "invalid_or_duplicate"):
            load_pds01_manifest(self.manifest, expected_sha256=digest,
                                expected_count=2, expected_groups=frozenset({"S01"}))
        self.manifest.write_text(
            "fixture\n| S01 | `datasets/malware/ryuk/windows-sysmon.log` | `"
            + "a" * 64 + "` | 4 |\n", encoding="utf-8")
        digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PublicPilotIntakeError, "invalid_or_duplicate"):
            load_pds01_manifest(self.manifest, expected_sha256=digest,
                                expected_count=1, expected_groups=frozenset({"S01"}))

    def test_pointer_metadata_recheck_and_mismatch(self) -> None:
        raw = self.payloads["S01-01"]
        spec = Artifact("S01-01", "datasets/malware/synthetic/S01-01.log",
                        hashlib.sha256(raw).hexdigest(), len(raw))
        pointer = ("version https://git-lfs.github.com/spec/v1\n"
                   f"oid sha256:{spec.sha256}\nsize {spec.size}\n").encode()
        tree = {"sha": "eac2f8f675ec31a6618003399dcc53641524e673",
                "truncated": False, "tree": [{"path": spec.path, "type": "blob",
                                              "sha": "a" * 40, "size": len(pointer)}]}
        blob = {"sha": "a" * 40, "size": len(pointer), "encoding": "base64",
                "content": base64.b64encode(pointer).decode()}
        with mock.patch("egis_soc.public_dev_intake._api_json", side_effect=[tree, blob]):
            verify_pinned_lfs_pointer(spec)
        bad = blob | {"content": base64.b64encode(pointer.replace(
            spec.sha256.encode(), b"0" * 64)).decode()}
        with mock.patch("egis_soc.public_dev_intake._api_json", side_effect=[tree, bad]):
            with self.assertRaisesRegex(PublicPilotIntakeError, "oid_or_size_mismatch"):
                verify_pinned_lfs_pointer(spec)
        oversized = {"sha": tree["sha"], "truncated": False,
                     "tree": [{"path": spec.path, "type": "blob",
                               "sha": "a" * 40, "size": 1024}]}
        with mock.patch("egis_soc.public_dev_intake._api_json", return_value=oversized):
            with self.assertRaisesRegex(PublicPilotIntakeError, "not_pointer"):
                verify_pinned_lfs_pointer(spec)

    def test_local_same_host_backup_pin_and_next_read(self) -> None:
        genesis = self.local_pin(0, None)
        self.assertIsNone(self.store.verify_external_pin(genesis))
        first = self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                          external_pin_path=genesis)
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        current = self.local_pin(2, first["audit_head_sha256"])
        self.assertEqual(self.store.verify_external_pin(current), first["audit_head_sha256"])
        checked = self.store.verify_one("S01-01", external_pin_path=current)
        self.assertEqual(checked["sha256"], hashlib.sha256(self.payloads["S01-01"]).hexdigest())
        with self.assertRaisesRegex(PublicPilotIntakeError, "current_head_not_separately_pinned"):
            self.store.acquire_stream("S04-01", io.BytesIO(self.payloads["S04-01"]),
                                      external_pin_path=current)

    def test_local_backup_rejects_wrong_classification_and_tampered_copy(self) -> None:
        genesis = self.local_pin(0, None)
        record = json.loads(genesis.read_bytes())
        record["classification"] = "INDEPENDENT_OFFLINE"
        genesis.write_bytes(_canonical(record))
        with self.assertRaisesRegex(PublicPilotIntakeError, "classification_or_path"):
            self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                      external_pin_path=genesis)
        self.assertEqual(self.store.metadata_status()["sequence"], 0)
        record["classification"] = "LOCAL_SAME_HOST_DEV_BACKUP"
        genesis.write_bytes(_canonical(record))
        first = self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                          external_pin_path=genesis)
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        current = self.local_pin(2, first["audit_head_sha256"])
        copied = next((self.external / "audit").iterdir())
        copied.write_bytes(copied.read_bytes() + b"tampered")
        with self.assertRaisesRegex(PublicPilotIntakeError, "metadata_hash_mismatch"):
            self.store.acquire_stream("S04-01", io.BytesIO(self.payloads["S04-01"]),
                                      external_pin_path=current)
        self.assertFalse((self.store.raw / "S04-01.log").exists())

    def test_private_xml_screen_audits_before_read_and_returns_only_locators(self) -> None:
        xml = (
            b'<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
            b'<EventID>1</EventID><TimeCreated SystemTime="2026-01-01T00:00:01Z"/>'
            b'<Computer>SYN-HOST</Computer><Channel>Microsoft-Windows-Sysmon/Operational'
            b'</Channel><EventRecordID>1</EventRecordID></System></Event>\r\n'
        )
        self.payloads["S01-01"] = xml
        rows = []
        for key, raw in self.payloads.items():
            rows.append(f"| {key[:3]} | `datasets/malware/synthetic/{key}.log` | "
                        f"`{hashlib.sha256(raw).hexdigest()}` | {len(raw)} |")
        self.manifest.write_text("fixture only\n" + "\n".join(rows) + "\n",
                                 encoding="utf-8")
        self.digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        self.store = PublicDevIntake(
            self.workspace, manifest=self.manifest,
            expected_manifest_sha256=self.digest, expected_count=3,
            expected_groups=frozenset({"S01", "S04"}), custody_check=lambda _: None,
            local_backup_root=self.external,
        )
        genesis = self.local_pin(0, None)
        first = self.store.acquire_stream("S01-01", io.BytesIO(xml),
                                          external_pin_path=genesis)
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        current = self.local_pin(2, first["audit_head_sha256"])
        screened = self.store.inspect_xml_structure("S01-01", external_pin_path=current)
        self.assertEqual(screened["record_count"], 1)
        self.assertEqual(screened["event_code_counts"], {1: 1})
        self.assertFalse(screened["observed_span_is_incident_boundary"])
        self.assertEqual(screened["first_12_source_locators"][0]["byte_length"], len(xml))
        self.assertNotIn("SYN-HOST", json.dumps(screened))
        audit = "".join(item.read_text(encoding="utf-8")
                        for item in self.store.audit.glob("*.json"))
        self.assertIn('"action":"xml_inventory_read"', audit)
        self.assertNotIn("SYN-HOST", audit)
        self.store.pin_current_head(observed_head_sha256=screened["audit_head_sha256"])
        next_pin = self.local_pin(3, screened["audit_head_sha256"])
        worklist = self.store.create_review_worklist(
            "S01-01", external_pin_path=next_pin)
        packet = json.loads(Path(worklist["worklist_path"]).read_bytes())
        self.assertEqual(packet["owner_review_status"], "PENDING_OWNER_REVIEW")
        self.assertEqual(packet["gold_status"], "NOT_GOLD")
        self.assertEqual(packet["candidate_proposal_count"], 1)
        self.assertEqual(packet["candidate_proposals"][0]["candidate_pair"]["status"],
                         "AI_PROPOSED")
        self.assertTrue(packet["candidate_proposals"][0]["provisional_source_ref"]
                        .startswith("PDS01-LOC3-"))
        with self.assertRaisesRegex(PublicPilotIntakeError, "current_head_not_separately_pinned"):
            self.store.create_review_worklist("S01-01", external_pin_path=next_pin)
        self.store.pin_current_head(observed_head_sha256=worklist["audit_head_sha256"])
        owner_pin = self.local_pin(4, worklist["audit_head_sha256"])
        inventory = self.store.screen_source_for_owner(
            "S01-01", external_pin_path=owner_pin)
        self.assertEqual(inventory["record_count"], 1)
        private_summary = json.loads(Path(inventory["summary_path"]).read_bytes())
        self.assertEqual(private_summary["host_counts"], {"SYN-HOST": 1})
        self.assertEqual(private_summary["incident_boundary_status"],
                         "PENDING_OWNER_REVIEW")
        self.assertEqual(hashlib.sha256(Path(inventory["inventory_path"]).read_bytes())
                         .hexdigest(), inventory["inventory_sha256"])
        self.assertNotIn("SYN-HOST", json.dumps(inventory))
        with self.assertRaisesRegex(PublicPilotIntakeError, "current_head_not_separately_pinned"):
            self.store.screen_source_for_owner("S01-01", external_pin_path=owner_pin)

    def test_xml_prefix_diagnostic_returns_reason_without_raw(self) -> None:
        genesis = self.local_pin(0, None)
        first = self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                          external_pin_path=genesis)
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        current = self.local_pin(2, first["audit_head_sha256"])
        result = self.store.diagnose_xml_prefix("S01-01", external_pin_path=current)
        self.assertEqual(result["first_three_line_results"][0]["reason_code"],
                         "malformed_xml")
        self.assertNotIn("synthetic first", json.dumps(result))
        audit = "".join(item.read_text(encoding="utf-8")
                        for item in self.store.audit.glob("*.json"))
        self.assertIn('"action":"format_read"', audit)

    def test_v3_replay_denies_missing_owner_grant_without_audit_mutation(self) -> None:
        genesis = self.local_pin(0, None)
        first = self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                          external_pin_path=genesis)
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        current = self.local_pin(2, first["audit_head_sha256"])
        before = self.store.metadata_status()
        with self.assertRaisesRegex(PermissionError, "pds01_v3_source_not_authorized"):
            self.store.read_authorized_v3_artifact(
                "S01-01", external_pin_path=current, grant=None)
        self.assertEqual(self.store.metadata_status(), before)

    def test_v3_replay_audits_fixture_read_after_verified_grant(self) -> None:
        genesis = self.local_pin(0, None)
        first = self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                          external_pin_path=genesis)
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        current = self.local_pin(2, first["audit_head_sha256"])
        spec = self.store.manifest["S01-01"]
        rights = self.external / "rights-fixture.txt"
        rights.write_bytes(b"synthetic owner rights review")
        grant_data = {
            "version": "pds01-d020-source-grant-1", "decision": "APPROVE_D020",
            "owner_id": "Minh An", "reviewed_at_utc": "2026-10-26T12:00:00+00:00",
            "candidate_id": "S01", "artifact_key": "S01-01",
            "artifact_path": spec.path, "artifact_sha256": spec.sha256,
            "pds01_manifest_sha256":
                "882ee7a221303ba36d9414932ebdba017a46686194a3411953679542023d4786",
            "source_review_package_sha256": "a" * 64,
            "owner_response_sha256": "d" * 64,
            "boundary_manifest_sha256": "b" * 64,
            "membership_manifest_sha256": "c" * 64,
            "membership_action": "ACCEPT_PROPOSAL", "reviewed_member_count": 1,
            "custody_head_sha256": first["audit_head_sha256"],
            "tenant_id": "SYN-TENANT", "incident_id": "SYN-INCIDENT",
            "triage_anchor_ref": "PDS01-LOC3-" + "A" * 52,
            "start_utc": "2026-01-01T00:00:00+00:00",
            "end_utc": "2026-01-01T00:00:01+00:00",
            "original_run_id": "UNKNOWN",
            "lineage_component": "PDS01-ATTACK_RANGE-UNRESOLVED",
            "partition": "train", "rights_evidence_ref": rights.name,
            "rights_evidence_sha256": hashlib.sha256(rights.read_bytes()).hexdigest(),
            "rights_status": "A_DEVELOPMENT_LOCAL_VERIFIED",
            "privacy_status": "REVIEWED_LOCAL_ONLY", "notices_status": "RETAINED",
            "rationale": "synthetic fixture only",
        }
        grant_raw = canonical_bytes(grant_data)
        grant = verify_v3_owner_grant(
            grant_raw, trusted_sha256=hashlib.sha256(grant_raw).hexdigest(),
            private_root=self.external, expected_candidate_id="S01",
            expected_artifact_key="S01-01", expected_artifact_path=spec.path,
            expected_artifact_sha256=spec.sha256,
            expected_boundary_manifest_sha256="b" * 64,
            expected_membership_manifest_sha256="c" * 64,
            expected_reviewed_member_count=1,
            expected_source_review_package_sha256="a" * 64,
            expected_owner_response_sha256="d" * 64,
            verified_custody_head_sha256=first["audit_head_sha256"])
        raw, head = self.store.read_authorized_v3_artifact(
            "S01-01", external_pin_path=current, grant=grant)
        self.assertEqual(raw, self.payloads["S01-01"])
        self.assertEqual(self.store._replay()[0], 3)
        audit = "".join(item.read_text(encoding="utf-8")
                        for item in self.store.audit.glob("*.json"))
        self.assertIn('"action":"v3_replay_read"', audit)
        with self.assertRaisesRegex(PublicPilotIntakeError, "current_head_not_separately_pinned"):
            self.store.metadata_status()
        self.store.pin_current_head(observed_head_sha256=head)
        later_pin = self.local_pin(3, head)
        self.assertEqual(self.store.metadata_status()["sequence"], 3)
        replayed, later_head = self.store.read_authorized_v3_artifact(
            "S01-01", external_pin_path=later_pin, grant=grant)
        self.assertEqual(replayed, raw)
        self.store.pin_current_head(observed_head_sha256=later_head)
        self.local_pin(4, later_head)
        self.assertEqual(self.store.metadata_status()["sequence"], 4)

    def test_missing_local_pin_and_tampered_audit_fail_closed(self) -> None:
        genesis = self.pin(0, None)
        first = self.store.acquire_stream("S01-01", io.BytesIO(self.payloads["S01-01"]),
                                          external_pin_path=genesis)
        with self.assertRaisesRegex(PublicPilotIntakeError, "current_head_not_separately_pinned"):
            self.store.metadata_status()
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        event = sorted(self.store.audit.glob("*.json"))[0]
        event.write_bytes(event.read_bytes() + b" ")
        with self.assertRaisesRegex(PublicPilotIntakeError, "audit_chain_or_head_mismatch"):
            self.store.metadata_status()

    def test_interrupted_attempt_requires_owner_review(self) -> None:
        spec = self.store.manifest["S01-01"]
        with self.store._lock():
            self.store._append("acquire_started", "S01-01", {
                "expected_sha256": spec.sha256, "expected_size": spec.size,
                "repository_path": spec.path,
                "revision": "eac2f8f675ec31a6618003399dcc53641524e673",
            })
        with self.assertRaisesRegex(PublicPilotIntakeError, "interrupted_acquisition"):
            self.store.metadata_status()
        self.assertEqual(tuple(self.store.raw.iterdir()), ())


if __name__ == "__main__":
    unittest.main()
