"""Generated acceptance fixtures; no private PDS-01 content is copied here."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from egis_soc.pds01 import accepted_development as accepted
from egis_soc.development_data import DevelopmentData
from egis_soc.development_v2 import NLIPair
from egis_soc.pds01.development_runtime import (
    AcceptedDevelopmentRetriever as DevelopmentRetriever,
    AcceptedVerifierInput as VerifierInput,
)
from egis_soc.schemas import IncidentBundle
from egis_soc.sources.real_identity_preview import (
    V3_POLICY_VERSION, V2_REPOSITORY, V2_REVISION,
    preview_scoped_id_v3, preview_source_id_v3,
)


def _bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode() + b"\n"


class AcceptedDevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        folder = self.root / "S05"
        folder.mkdir()
        bundle = IncidentBundle(
            incident_id="PDS01-DEV-S05-v1", tenant_id="PDS01-AR-eac2f8f675ec",
            environment_id="A-DEV-PDS01", source_dataset="splunk-attack-data-pds01",
            scenario_family="S05", alert_ids=(), evidence_ids=("REAL-EV3-SYN-1",),
        )
        pair = {"pair_id": "SYN-PAIR-1", "incident_id": bundle.incident_id,
                "tenant_id": bundle.tenant_id, "evidence_ids": ["REAL-EV3-SYN-1"],
                "annotation_source": "human_reviewed_development_only",
                "evaluation_gold": False, "label": "supported"}
        fact = {"fact_id": "SYN-FACT-1", "incident_id": bundle.incident_id,
                "tenant_id": bundle.tenant_id, "evidence_ids": ["REAL-EV3-SYN-1"],
                "annotation_source": "human_reviewed_development_only",
                "evaluation_gold": False, "support_status": "supported"}
        pairs = [pair | {"pair_id": f"SYN-PAIR-{i}"} for i in range(1, 6)]
        facts = [fact | {"fact_id": f"SYN-FACT-{i}"} for i in range(1, 3)]
        files = (bundle.model_dump_json().encode(), b"".join(map(_bytes, pairs)),
                 b"".join(map(_bytes, facts)))
        for name, data in zip(accepted.FILE_NAMES, files):
            (folder / name).write_bytes(data)
        report = {"version": "pds01-reviewed-development-acceptance-1",
                  "accepted_dev_pilot_count": 10, "original_m1_accepted_count": 0,
                  "fixed_population_version": "v2",
                  "scenario_results": [
                      {"scenario": group, "incident_id": f"PDS01-DEV-{group}-v1",
                       "accepted_dev_pilot": True, "evidence_count": 1}
                      for group in accepted.ACCEPTED_FILE_HASHES]}
        report_data = _bytes(report)
        (self.root / "report.json").write_bytes(report_data)
        self.hashes = tuple(hashlib.sha256(item).hexdigest() for item in files)
        self.patches = (
            patch.object(accepted, "ACCEPTANCE_NAME", "report.json"),
            patch.object(accepted, "ACCEPTANCE_SHA256", hashlib.sha256(report_data).hexdigest()),
            patch.object(accepted, "ACCEPTED_FILE_HASHES",
                         {group: self.hashes for group in accepted.ACCEPTED_FILE_HASHES}),
        )
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)
        self.report = report

    def test_bundle_excludes_review_labels_and_foreign_group(self):
        loaded = accepted.load_accepted_development_bundle(self.root, "S05")
        self.assertEqual(loaded.bundle.evidence_ids, ("REAL-EV3-SYN-1",))
        self.assertFalse(loaded.evaluation_gold)
        self.assertFalse(hasattr(loaded, "pairs"))
        with self.assertRaisesRegex(ValueError, "unapproved_pds01_group"):
            accepted.load_accepted_development_bundle(self.root, "S04")
        pair_path = self.root / "S05" / "reviewed-pairs.jsonl"
        pair_path.write_bytes(pair_path.read_bytes() + b" ")
        self.assertEqual(accepted.load_accepted_development_bundle(
            self.root, "S05").bundle.incident_id, "PDS01-DEV-S05-v1")
        with self.assertRaisesRegex(ValueError, "accepted_file_hash_mismatch"):
            accepted.load_reviewed_development_rows(self.root, "S05")

    def test_review_requires_explicit_api_and_scoped_citations(self):
        rows = accepted.load_reviewed_development_rows(self.root, "S05")
        self.assertEqual((len(rows.pairs), len(rows.facts)), (5, 2))
        self.assertFalse(rows.evaluation_gold)
        path = self.root / "S05" / "reviewed-pairs.jsonl"
        data = [json.loads(line) for line in path.read_bytes().splitlines()]
        data[0]["evidence_ids"] = ["FOREIGN"]
        path.write_bytes(b"".join(map(_bytes, data)))
        hashes = (self.hashes[0], hashlib.sha256(path.read_bytes()).hexdigest(),
                  self.hashes[2])
        with patch.object(accepted, "ACCEPTED_FILE_HASHES",
                          {row["scenario"]: hashes
                           for row in self.report["scenario_results"]}):
            with self.assertRaisesRegex(ValueError, "reviewed_row_scope_or_gold_mismatch"):
                accepted.load_reviewed_development_rows(self.root, "S05")

    def test_tampered_bundle_and_report_are_rejected(self):
        path = self.root / "S05" / "incident-bundle.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "accepted_file_hash_mismatch"):
            accepted.load_accepted_development_bundle(self.root, "S05")
        path.write_bytes(path.read_bytes()[:-1])
        report_path = self.root / "report.json"
        report_path.write_bytes(report_path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "accepted_file_hash_mismatch"):
            accepted.load_accepted_development_bundle(self.root, "S05")


class AcceptedNormalizedEvidenceTests(unittest.TestCase):
    def setUp(self):
        source = {
            "evidence_id": "PROVISIONAL-SYN-1", "incident_id": "PDS01-DEV-S05-v1",
            "tenant_id": "UNKNOWN", "source_ref": "SYN-REF-1", "source_key": "S05-01",
            "repository_path": "datasets/malware/dcrat/dcrat_explorer_url/sysmon.log",
            "artifact_sha256": "a" * 64,
            "raw_sha256": "b" * 64, "ordinal": 1, "byte_offset": 0,
            "byte_length": 100, "timestamp_utc": "2026-01-01T00:00:01+00:00",
            "timestamp_original": "2026-01-01T00:00:01Z",
            "provider": "synthetic-provider", "channel": "synthetic-channel",
            "host": "SYN-HOST", "event_id": 1, "event_record_id": "1",
            "event_data": {"Image": "synthetic.exe"},
        }
        payload = {
            "policy_version": V3_POLICY_VERSION, "repository": V2_REPOSITORY,
            "upstream_revision": V2_REVISION, "candidate_id": "S05",
            "artifact_path": source["repository_path"],
            "artifact_sha256": source["artifact_sha256"],
            "member_name": None, "member_sha256": None,
            "record_kind": "xml_record", "ordinal": 1, "byte_offset": 0,
            "byte_length": 100, "raw_sha256": source["raw_sha256"],
        }
        source_id = preview_source_id_v3(payload)
        self.accepted_id = preview_scoped_id_v3({
            "policy_version": V3_POLICY_VERSION, "source_event_key": source_id,
            "tenant_id": "PDS01-AR-eac2f8f675ec",
            "incident_id": "PDS01-DEV-S05-v1",
        })
        self.source = source
        self.bundle = IncidentBundle(
            incident_id="PDS01-DEV-S05-v1", tenant_id="PDS01-AR-eac2f8f675ec",
            environment_id="A-DEV-PDS01", source_dataset="splunk-attack-data-pds01",
            scenario_family="S05", alert_ids=(), evidence_ids=(self.accepted_id,),
        )

    def load(self, source=None):
        provisional = DevelopmentData(
            "PDS01-DEV-S05-v1", "UNKNOWN", "train_designated_grouped",
            "PDS01_ALL", "PDS-01", "synthetic-pin", (source or self.source,))
        with patch.object(accepted, "load_accepted_development_bundle",
                          return_value=SimpleNamespace(bundle=self.bundle)), patch.object(
                              accepted, "load_private_pds01_group",
                              return_value=provisional):
            return accepted.load_accepted_development_events(Path("unused"),
                                                             Path("unused"), "S05")

    def test_scoped_identity_retrieval_and_no_review_labels(self):
        data = self.load()
        self.assertEqual(len(data.events), 1)
        self.assertEqual(data.events[0]["evidence_id"], self.accepted_id)
        self.assertNotIn("membership_status", data.events[0])
        self.assertNotIn("label", data.events[0])
        self.assertEqual(len(DevelopmentRetriever(data).search(
            "synthetic.exe", incident_id=data.incident_id,
            tenant_id=data.tenant_id, limit=1)), 1)
        with self.assertRaises(PermissionError):
            DevelopmentRetriever(data).search(
                "synthetic.exe", incident_id="OTHER", tenant_id=data.tenant_id)
        with self.assertRaises(KeyError):
            accepted.select_accepted_evidence(data, ("FOREIGN",))
        pair = NLIPair("SYN-PAIR", data.incident_id, data.tenant_id,
                       "synthetic.exe ran", (self.accepted_id,))
        request = VerifierInput.from_accepted_development(
            accepted.select_accepted_evidence(data, pair.evidence_ids), pair,
            citation_ids=pair.evidence_ids)
        self.assertTrue(request.citation_checks[0].valid)
        with self.assertRaises(ValueError):
            VerifierInput.from_accepted_development(data, NLIPair(
                "FOREIGN", "OTHER", data.tenant_id, pair.claim, pair.evidence_ids))

    def test_changed_source_binding_and_missing_member_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "identity_mismatch"):
            self.load(self.source | {"raw_sha256": "c" * 64})
        foreign_bundle = IncidentBundle.model_validate(
            self.bundle.model_dump(mode="json") | {"evidence_ids": ["FOREIGN"]})
        with patch.object(self, "bundle", foreign_bundle):
            with self.assertRaisesRegex(ValueError, "identity_mismatch"):
                self.load()


if __name__ == "__main__":
    unittest.main()
