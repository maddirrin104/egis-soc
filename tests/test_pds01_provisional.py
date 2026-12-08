"""Provisional replay and scope contracts on generated XML only."""

import hashlib
import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_provisional import (
    VERSION, _id, jsonl, load_bundle, replay_artifact, validate_membership,
)
from egis_soc.public_xml_boundary_preview import preview_direct_xml_lines
from egis_soc.real_identity_preview import V2_REPOSITORY, V2_REVISION


class ProvisionalTests(unittest.TestCase):
    def setUp(self):
        self.path = "datasets/malware/dcrat/dcrat_explorer_url/sysmon.log"
        self.raw = (b'<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
                    b'<EventID>1</EventID><TimeCreated SystemTime="2026-01-01T00:00:01Z"/>'
                    b'<Computer>SYN</Computer><Channel>Microsoft-Windows-Sysmon/Operational'
                    b'</Channel><EventRecordID>1</EventRecordID></System>'
                    b'<EventData><Data Name="Image">synthetic.exe</Data></EventData></Event>\n')
        self.source_sha = hashlib.sha256(self.raw).hexdigest()
        self.boundary = canonical_bytes({
            "version": "d021-v3-xml-boundaries-1", "candidate_id": "S05",
            "repository": V2_REPOSITORY, "artifact_path": self.path,
            "upstream_revision": V2_REVISION, "artifact_sha256": self.source_sha,
            "member_name": None, "member_sha256": None, "record_kind": "xml_record",
            "records": [asdict(row) for row in preview_direct_xml_lines(self.raw)],
        })
        self.row = {
            "source_key": "S05-01", "ordinal": "1", "byte_offset": "0",
            "byte_length": str(len(self.raw)), "raw_sha256": self.source_sha,
            "event_time_utc": "2026-01-01T00:00:01+00:00", "host": "SYN",
            "provider": "Microsoft-Windows-Sysmon", "event_id": "1",
            "event_record_id": "1", "provisional_source_ref": "SYN-REF-1",
            "proposed_membership": "PROPOSED_INCLUDE", "owner_decision": "",
        }

    def test_exact_replay_and_tamper(self):
        kwargs = dict(group="S05", key="S05-01", path=self.path,
                      source_sha256=self.source_sha,
                      boundary_sha256=hashlib.sha256(self.boundary).hexdigest())
        events, refs = replay_artifact(self.raw, self.boundary, [self.row], **kwargs)
        self.assertEqual((events, refs), replay_artifact(
            self.raw, self.boundary, [self.row], **kwargs))
        self.assertEqual(len(events), 1)
        self.assertEqual(refs, {"SYN-REF-1": _id("S05", "SYN-REF-1")})
        self.assertFalse(events[0]["evidence_id"].startswith("REAL-"))
        self.assertEqual(events[0]["raw_sha256"], self.source_sha)
        with self.assertRaises(ValueError):
            replay_artifact(self.raw, self.boundary,
                            [self.row | {"byte_offset": "1"}], **kwargs)
        with self.assertRaises(ValueError):
            validate_membership("S05", [self.row | {
                "proposed_membership": "PROPOSED_EXCLUDE_TIME"}], {
                    "start": {"artifact_key": "S05-01", "ordinal": 1},
                    "end": {"artifact_key": "S05-01", "ordinal": 1}})

    def test_loader_rejects_cross_incident_and_gold(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            event = {"version": VERSION, "evidence_id": _id("S05", "SYN-REF-1"),
                     "incident_id": "PDS01-DEV-S05-v1", "tenant_id": "UNKNOWN",
                     "source_ref": "SYN-REF-1", "source_dataset": "PDS-01"}
            bundle = {"version": VERSION, "status": "UNREVIEWED_DEVELOPMENT",
                      "incident_id": "PDS01-DEV-S05-v1", "scenario": "S05",
                      "evidence_ids": [event["evidence_id"]]}
            (root / "bundle.json").write_bytes(canonical_bytes(bundle))
            (root / "events.jsonl").write_bytes(jsonl([event]))
            annotation = {"incident_id": bundle["incident_id"], "tenant_id": "UNKNOWN",
                          "evidence_ids": [event["evidence_id"]], "gold_status": "NOT_GOLD",
                          "source_ref": "SYN-REF-1"}
            for name in ("pairs.jsonl", "facts.jsonl"):
                (root / name).write_bytes(jsonl([annotation]))
            self.assertEqual(len(load_bundle(root)[1]), 1)
            (root / "pairs.jsonl").write_bytes(jsonl([annotation | {
                "incident_id": "PDS01-DEV-S08-v1"}]))
            with self.assertRaisesRegex(ValueError, "cross_incident_or_gold"):
                load_bundle(root)
            (root / "pairs.jsonl").write_bytes(jsonl([annotation | {"gold_status": "GOLD"}]))
            with self.assertRaisesRegex(ValueError, "cross_incident_or_gold"):
                load_bundle(root)
