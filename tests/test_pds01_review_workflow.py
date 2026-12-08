"""Local owner-action audit tests on synthetic decisions, without real sources."""

import tempfile
import unittest
from pathlib import Path

from egis_soc.pds01_review_workflow import ReviewWorkflow


class ReviewActionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.workflow = ReviewWorkflow.__new__(ReviewWorkflow)
        self.workflow.fixed_population_version = "v1"
        self.workflow.root = root
        self.workflow.events_root = root / "events"
        self.workflow.events_root.mkdir()
        self.workflow.completed_root = root / "completed"
        self.workflow.completed_root.mkdir()
        self.workflow.sources = {"S05": {"scenario": "S05"}}
        self.workflow.pairs = {"PAIR-1": {"pair_id": "PAIR-1", "scenario": "S05"}}
        self.workflow.facts = {"FACT-1": {"fact_id": "FACT-1", "scenario": "S05"}}
        self.workflow.source_first_facts = {
            "SF-1": {"candidate_id": "SF-1", "scenario": "S05",
                     "source_ref": "LOC-1", "evidence_id": "EV-1",
                     "raw_sha256": "a" * 64}}
        self.workflow.history = []

    def test_identity_and_individual_actions_checkpoint_and_resume(self):
        with self.assertRaises(PermissionError):
            self.workflow.record("source", "S05", "PENDING", {"rationale": "unclear rights"})
        with self.assertRaises(ValueError):
            self.workflow.confirm_identity("AI assistant", True)
        self.workflow.confirm_identity("Minh An", True)
        self.workflow.record("source", "S05", "PENDING", {"rationale": "rights need review"})
        with self.assertRaisesRegex(ValueError, "source_must_be_approved"):
            self.workflow.record("pair", "PAIR-1", "ACCEPT", {
                "criticality": "medium", "observability": "direct source event",
                "human_label": "supported", "evidence_viewed": True,
                "rationale": "direct field and context checked"})
        # Synthetic audit fixture for the downstream pair gate only.
        self.workflow._append("source", "S05", "ACCEPT", {"rationale": "synthetic fixture"})
        self.workflow.record("pair", "PAIR-1", "ACCEPT", {
            "criticality": "medium", "observability": "direct source event",
            "human_label": "supported", "evidence_viewed": True,
            "rationale": "direct field and context checked"})
        self.assertEqual(self.workflow.state()["counts"]["pairs_human_labeled"], 1)
        self.assertEqual(self.workflow.state()["counts"]["sources_decided"], 1)
        self.assertEqual(self.workflow.state()["counts"]["facts_human_reviewed"], 0)
        self.assertEqual(self.workflow.state()["audit_sequence"], 4)
        restarted = ReviewWorkflow.__new__(ReviewWorkflow)
        restarted.fixed_population_version = "v1"
        restarted.events_root = self.workflow.events_root
        restarted.history = restarted._replay_actions()
        restarted.sources, restarted.pairs, restarted.facts = (
            self.workflow.sources, self.workflow.pairs, self.workflow.facts)
        restarted.source_first_facts = self.workflow.source_first_facts
        self.assertEqual(restarted.state()["counts"], self.workflow.state()["counts"])
        self.assertTrue((self.workflow.root / "checkpoint.json").is_file())

    def test_acceptance_requires_specific_review_and_does_not_write(self):
        self.workflow.confirm_identity("Minh An", True)
        before = self.workflow.state()["audit_sequence"]
        with self.assertRaisesRegex(ValueError, "source_specific_review_fields_missing"):
            self.workflow.record("source", "S05", "ACCEPT", {
                "rationale": "approved without source evidence"})
        self.workflow._append("source", "S05", "ACCEPT", {"rationale": "synthetic fixture"})
        before = self.workflow.state()["audit_sequence"]
        with self.assertRaisesRegex(ValueError, "annotation_review_fields_missing"):
            self.workflow.record("pair", "PAIR-1", "ACCEPT", {
                "rationale": "proposed label", "human_label": "supported",
                "criticality": "medium", "observability": "direct source event",
                "evidence_viewed": False})
        self.assertEqual(self.workflow.state()["audit_sequence"], before)

    def test_source_first_review_is_checkpointed_but_not_gold_or_fixed_response(self):
        self.workflow.confirm_identity("Minh An", True)
        with self.assertRaisesRegex(ValueError, "source_first_fact_judgment_missing"):
            self.workflow.record("source_first_fact", "SF-1", "ACCEPT", {
                "rationale": "observed source field", "evidence_viewed": True})
        event = self.workflow.record("source_first_fact", "SF-1", "ACCEPT", {
            "rationale": "observed source field", "evidence_viewed": True,
            "support_status": "supported", "criticality": "medium",
            "observability": "observable"})
        self.assertEqual(event["values"]["gold_status"], "NOT_GOLD")
        self.assertEqual(event["values"]["source_ref"], "LOC-1")
        self.assertEqual(self.workflow.state()["counts"]["source_first_reviewed"], 1)
        self.assertEqual(self.workflow.state()["counts"]["facts_human_reviewed"], 0)
        resumed = ReviewWorkflow.__new__(ReviewWorkflow)
        resumed.fixed_population_version = "v1"
        resumed.events_root = self.workflow.events_root
        resumed.history = resumed._replay_actions()
        resumed.sources, resumed.pairs, resumed.facts = (
            self.workflow.sources, self.workflow.pairs, self.workflow.facts)
        resumed.source_first_facts = self.workflow.source_first_facts
        self.assertEqual(resumed.state()["counts"]["source_first_reviewed"], 1)

    def test_tampered_action_cannot_resume(self):
        self.workflow.confirm_identity("Minh An", True)
        action = next(self.workflow.events_root.iterdir())
        action.write_bytes(action.read_bytes() + b"x")
        with self.assertRaises((ValueError, TypeError)):
            self.workflow._replay_actions()

    def test_empty_or_incomplete_review_cannot_finalize(self):
        with self.assertRaisesRegex(ValueError, "all_ten_source_actions_required"):
            self.workflow.finalize(object())
        self.workflow.confirm_identity("Minh An", True)
        with self.assertRaisesRegex(ValueError, "all_ten_source_actions_required"):
            self.workflow.finalize(object())

    def test_orphan_receipt_does_not_look_like_completed_response(self):
        receipt = self.workflow.completed_root / "owner-response-fixture.receipt.json"
        receipt.write_bytes(b"synthetic receipt")
        self.assertIsNone(self.workflow.completed_response())
        response = self.workflow.completed_root / "owner-response-fixture.json"
        response.write_bytes(b'{"source_decisions":[]}')
        self.assertEqual(self.workflow.completed_response()["approved_sources"], [])


if __name__ == "__main__":
    unittest.main()
