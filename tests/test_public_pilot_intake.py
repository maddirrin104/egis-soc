"""Disposable D-026 intake tests; no approved artifact or real pilot is read."""

import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from egis_soc.public_pilot_intake import (
    PublicPilotIntake, PublicPilotIntakeError, load_approved_manifest,
)


class PublicPilotIntakeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.payloads = {"A01": b"synthetic one\n", "A02": b"synthetic two\n"}
        self.proposal = self.workspace / "approved.md"
        rows = []
        for key, payload in self.payloads.items():
            rows.append(f"| {key} | `datasets/malware/synthetic/{key}.log` | "
                        f"`{hashlib.sha256(payload).hexdigest()}` | {len(payload)} |")
        self.proposal.write_text("synthetic approved manifest\n" + "\n".join(rows) + "\n",
                                 encoding="utf-8")
        self.proposal_sha = hashlib.sha256(self.proposal.read_bytes()).hexdigest()
        for name in ("public-pilot-raw", "public-pilot-audit", "public-pilot-heads",
                     "public-pilot-pins"):
            (self.workspace / "data" / name).mkdir(parents=True)
        self.checks = 0

        def custody(_workspace):
            self.checks += 1

        self.store = PublicPilotIntake(
            self.workspace, proposal=self.proposal,
            expected_proposal_sha256=self.proposal_sha, expected_count=2,
            custody_check=custody,
        )

    def test_successful_no_overwrite_acquisition_and_replay(self):
        result = self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        self.assertEqual(result["sha256"], hashlib.sha256(self.payloads["A01"]).hexdigest())
        self.store.pin_current_head(observed_head_sha256=result["audit_head_sha256"])
        verified = self.store.verify(trusted_head_sha256=result["audit_head_sha256"])
        self.assertEqual(verified["acquired_keys"], ["A01"])
        self.store.pin_current_head(observed_head_sha256=verified["head_sha256"])
        self.assertGreaterEqual(self.checks, 3)
        audit_text = "".join(path.read_text(encoding="utf-8") for path in self.store.audit.iterdir())
        self.assertNotIn("synthetic one", audit_text)
        self.assertIn('"action":"integrity_read"', audit_text)
        with self.assertRaisesRegex(PublicPilotIntakeError, "already_attempted"):
            self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]),
                trusted_head_sha256=verified["head_sha256"])

    def test_single_artifact_replay_logs_access_before_hashing(self):
        first = self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        result = self.store.verify_one("A01",
            trusted_head_sha256=first["audit_head_sha256"])
        self.assertEqual(result["sha256"], hashlib.sha256(self.payloads["A01"]).hexdigest())
        self.assertNotEqual(result["audit_head_sha256"], first["audit_head_sha256"])
        with self.assertRaisesRegex(PublicPilotIntakeError, "missing_or_stale_external_head"):
            self.store.verify_one("A01", trusted_head_sha256=first["audit_head_sha256"])

    def test_second_artifact_requires_external_head(self):
        first = self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        with self.assertRaisesRegex(PublicPilotIntakeError, "missing_or_stale_external_head"):
            self.store.acquire_stream("A02", io.BytesIO(self.payloads["A02"]))
        with self.assertRaisesRegex(PublicPilotIntakeError, "missing_or_stale_external_head"):
            self.store.verify()
        second = self.store.acquire_stream("A02", io.BytesIO(self.payloads["A02"]),
            trusted_head_sha256=first["audit_head_sha256"])
        self.store.pin_current_head(observed_head_sha256=second["audit_head_sha256"])
        self.assertEqual(self.store.verify(trusted_head_sha256=second["audit_head_sha256"])
                         ["acquired_keys"], ["A01", "A02"])

    def test_bounded_format_probe_records_access_without_payload(self):
        first = self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        self.store.pin_current_head(observed_head_sha256=first["audit_head_sha256"])
        with self.assertRaisesRegex(PublicPilotIntakeError, "missing_or_stale_external_head"):
            self.store.probe_format("A01", trusted_head_sha256="0" * 64)
        result = self.store.probe_format("A01",
            trusted_head_sha256=first["audit_head_sha256"])
        self.assertEqual(result["first_three_record_kinds"], ["not_json"])
        self.store.pin_current_head(observed_head_sha256=result["audit_head_sha256"])
        self.assertEqual(self.store.verify(trusted_head_sha256=result["audit_head_sha256"])
                         ["acquired_keys"], ["A01"])
        audit_text = "".join(path.read_text(encoding="utf-8") for path in self.store.audit.glob("*.json"))
        self.assertIn('"action":"format_read"', audit_text)
        self.assertNotIn("synthetic one", audit_text)

    def test_hash_failure_retains_partial_and_audits_failure(self):
        with self.assertRaisesRegex(PublicPilotIntakeError, "download_digest_or_size_mismatch"):
            self.store.acquire_stream("A01", io.BytesIO(b"wrong bytes!\n"))
        self.assertEqual((self.store.raw / "A01.log").read_bytes(), b"wrong bytes!\n")
        _, head, states = self.store._replay()
        self.assertEqual(states, {"A01": "acquire_failed"})
        self.store.pin_current_head(observed_head_sha256=head)
        self.assertEqual(self.store.verify(trusted_head_sha256=head)["failed_keys"], ["A01"])
        with self.assertRaisesRegex(PublicPilotIntakeError, "already_attempted"):
            self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]),
                trusted_head_sha256=head)

    def test_tampered_audit_or_head_fails_closed(self):
        result = self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        self.store.pin_current_head(observed_head_sha256=result["audit_head_sha256"])
        event = sorted(self.store.audit.glob("*.json"))[0]
        event.write_bytes(event.read_bytes() + b" ")
        with self.assertRaisesRegex(PublicPilotIntakeError, "audit_chain_or_head_mismatch"):
            self.store.verify(trusted_head_sha256=result["audit_head_sha256"])

    def test_interrupted_or_orphan_publication_fails_closed(self):
        with self.store._lock():
            spec = self.store.manifest["A01"]
            self.store._append("acquire_started", "A01", {
                "expected_sha256": spec.sha256, "expected_size": spec.size,
                "repository_path": spec.path,
                "revision": "eac2f8f675ec31a6618003399dcc53641524e673",
            })
        with self.assertRaisesRegex(PublicPilotIntakeError, "interrupted_acquisition"):
            self.store.verify(trusted_head_sha256=self.store._replay(allow_pending=True)[1])
        (self.store.audit / "active.lock").write_text("synthetic orphan", encoding="utf-8")
        with self.assertRaisesRegex(PublicPilotIntakeError, "audit_orphan"):
            self.store.verify(trusted_head_sha256=self.store._replay(allow_pending=True,
                                                                    allow_lock=True)[1])

    def test_manifest_collision_changed_bytes_and_unapproved_key(self):
        self.proposal.write_bytes(self.proposal.read_bytes() + b"tampered\n")
        with self.assertRaisesRegex(PublicPilotIntakeError, "approved_proposal_changed"):
            self.store.verify()
        with self.assertRaisesRegex(PublicPilotIntakeError, "approved_proposal_sha256_mismatch"):
            load_approved_manifest(self.proposal, self.proposal_sha, 2)
        self.proposal.write_bytes(self.proposal.read_bytes()[:-len(b"tampered\n")])
        with self.assertRaisesRegex(PublicPilotIntakeError, "artifact_not_approved"):
            self.store.acquire_stream("A03", io.BytesIO(b"unknown"))

    def test_persisted_hash_and_unexpected_path_fail_closed(self):
        result = self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        self.store.pin_current_head(observed_head_sha256=result["audit_head_sha256"])
        (self.store.raw / "A01.log").write_bytes(b"changed\n")
        with self.assertRaisesRegex(PublicPilotIntakeError, "persisted_payload_hash_mismatch"):
            self.store.verify(trusted_head_sha256=result["audit_head_sha256"])
        self.store.pin_current_head(observed_head_sha256=self.store._replay()[1])
        (self.store.raw / "unexpected.txt").write_bytes(b"other")
        with self.assertRaisesRegex(PublicPilotIntakeError, "unexpected_or_missing_payload_path"):
            self.store.verify(trusted_head_sha256=self.store._replay()[1])

    def test_separate_pin_is_required_and_tampering_fails_closed(self):
        result = self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        with self.assertRaisesRegex(PublicPilotIntakeError, "current_head_not_separately_pinned"):
            self.store.verify(trusted_head_sha256=result["audit_head_sha256"])
        with self.assertRaisesRegex(PublicPilotIntakeError, "observed_head_does_not_match_chain"):
            self.store.pin_current_head(observed_head_sha256="0" * 64)
        pinned = self.store.pin_current_head(observed_head_sha256=result["audit_head_sha256"])
        self.assertFalse(pinned["already_pinned"])
        self.assertTrue(self.store.pin_current_head(
            observed_head_sha256=result["audit_head_sha256"])["already_pinned"])
        pin_file = next(self.store.pins.iterdir())
        pin_file.write_bytes(pin_file.read_bytes() + b" ")
        with self.assertRaisesRegex(PublicPilotIntakeError, "pin_content_mismatch"):
            self.store.verify(trusted_head_sha256=result["audit_head_sha256"])

    def test_xml_inventory_is_bounded_and_reports_structure_only(self):
        first_event = (
            b'<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">'
            b'<System><EventID>1</EventID><TimeCreated SystemTime="2026-01-01T00:00:01Z"/>'
            b'<Computer>SYN-HOST</Computer><Channel>Microsoft-Windows-Sysmon/Operational'
            b'</Channel><EventRecordID>10</EventRecordID></System><EventData>'
            b'<Data Name="ProcessGuid">{SYN-PROC}</Data><Data Name="Image">Ryuk.exe</Data>'
            b'</EventData></Event>\n'
        )
        second_event = (
            b'<Event><System><EventID>1</EventID><TimeCreated '
            b'SystemTime="2026-01-01T00:00:02+00:00"/><Computer>SYN-HOST</Computer>'
            b'<Channel>Microsoft-Windows-Sysmon/Operational</Channel>'
            b'<EventRecordID>11</EventRecordID></System><EventData>'
            b'<Data Name="ParentProcessGuid">{SYN-PROC}</Data><Data Name="User">SYN-USER'
            b'</Data></EventData></Event>\n'
        )
        third_event = (
            b'<Event><System><EventID>11</EventID><TimeCreated '
            b'SystemTime="2026-01-01T00:00:03Z"/><Computer>SYN-HOST</Computer>'
            b'<Channel>Microsoft-Windows-Sysmon/Operational</Channel>'
            b'<EventRecordID>12</EventRecordID></System><EventData>'
            b'<Data Name="TargetFilename">C:\\Temp\\RyukReadMe.txt</Data>'
            b'<Data Name="ProcessGuid">{SYN-PROC}</Data>'
            b'</EventData></Event>\n'
        )
        self.payloads["A01"] = first_event + second_event + third_event + b"not xml\n"
        rows = []
        for key, payload in self.payloads.items():
            rows.append(f"| {key} | `datasets/malware/synthetic/{key}.log` | "
                        f"`{hashlib.sha256(payload).hexdigest()}` | {len(payload)} |")
        self.proposal.write_text("synthetic approved manifest\n" + "\n".join(rows) + "\n",
                                 encoding="utf-8")
        self.store = PublicPilotIntake(
            self.workspace, proposal=self.proposal,
            expected_proposal_sha256=hashlib.sha256(self.proposal.read_bytes()).hexdigest(),
            expected_count=2, custody_check=lambda _workspace: None)
        acquired = self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        self.store.pin_current_head(observed_head_sha256=acquired["audit_head_sha256"])
        report = self.store.inspect_xml_structure(
            "A01", trusted_head_sha256=acquired["audit_head_sha256"])
        self.assertEqual((report["physical_lines"], report["parsed_xml_events"],
                          report["quarantined_lines"]), (4, 3, 1))
        self.assertEqual(report["event_code_counts"], {1: 2, 11: 1})
        self.assertEqual(report["parent_guid_links_in_capture"], 1)
        self.assertEqual(report["first_event_utc"], "2026-01-01T00:00:01+00:00")
        self.assertEqual(report["candidate_execution_signal_count"], 1)
        self.assertEqual(report["candidate_execution_signals_first_20"][0]["physical_line"], 1)
        self.assertEqual(report["candidate_execution_signals_first_20"][0]["signal_category"],
                         "scenario_named_binary")
        self.assertEqual(report["candidate_execution_signals_first_20"][0]
                         ["captured_child_process_starts"], 1)
        self.assertEqual(report["review_revision"], "public-xml-structure-4")
        self.assertEqual(report["candidate_file_signal_count"], 1)
        self.assertEqual(report["candidate_file_signals_first_20"][0]["physical_line"], 3)
        self.assertEqual(report["candidate_file_signals_first_20"][0]
                         ["source_process_start_line"], 1)
        self.assertNotIn("SYN-HOST", str(report))
        self.assertNotIn("SYN-USER", str(report))

    def test_custody_denial_blocks_before_any_event(self):
        self.store.custody_check = lambda _workspace: (_ for _ in ()).throw(
            PublicPilotIntakeError("synthetic_denied_access"))
        with self.assertRaisesRegex(PublicPilotIntakeError, "synthetic_denied_access"):
            self.store.acquire_stream("A01", io.BytesIO(self.payloads["A01"]))
        self.assertEqual(list(self.store.audit.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
