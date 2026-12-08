"""Preparation cannot promote development evidence or tolerate altered packets."""
import json
import tempfile
import unittest
from pathlib import Path

from dataset_fasttrack_prepare import check_packet, preparation, write_packet


class PreparationTests(unittest.TestCase):
    def counts(self):
        return {"scope": "AI_ASSISTED_SOLO_DEVELOPMENT_NOT_GOLD",
                "lineage_group": "PDS01_ALL", "original_m1_accepted": 0,
                "incident_counts": {"S01": 2, "S02": 3}, "evidence_count": 5,
                "reviewed_development_facts": 4, "reviewed_development_pairs": 10}

    def test_no_promotion_or_prelabels(self):
        packet = preparation(self.counts())
        self.assertFalse(packet["lineage-proposal.json"]["held_out_eligible"])
        self.assertEqual(len(packet["lineage-proposal.json"]["components"]), 1)
        self.assertIsNone(packet["annotation/pair-template.json"]["label"])
        self.assertIsNone(packet["annotation/fact-template.json"]["atomic_statement"])
        self.assertEqual(packet["environment-b-screen.json"]["status"], "UNKNOWN")
        self.assertEqual(packet["readiness.json"]["original_m1_ready_for_human_acceptance"], 0)

    def test_reject_promoted_authority(self):
        counts = self.counts()
        counts["original_m1_accepted"] = 10
        with self.assertRaises(ValueError):
            preparation(counts)

    def test_integrity_create_only_and_extra_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "packet"
            artifacts = preparation(self.counts())
            write_packet(root, artifacts)
            self.assertEqual(check_packet(root), len(artifacts))
            with self.assertRaises(FileExistsError):
                write_packet(root, artifacts)
            (root / "prediction.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "file_set"):
                check_packet(root)

    def test_tamper_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "packet"
            write_packet(root, preparation(self.counts()))
            (root / "readiness.json").write_text(json.dumps({"original_m1_accepted": 10}))
            with self.assertRaisesRegex(ValueError, "hash_mismatch"):
                check_packet(root)
