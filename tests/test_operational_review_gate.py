"""Synthetic records only: incomplete or input-changing references fail closed."""
import copy
import unittest
from scripts.operational_component_validation import actual_review


class ReviewGateTests(unittest.TestCase):
    def setUp(self):
        self.packet = [{"pair_id": "TEST-ONLY-1", "text": "test claim",
            "citation_ids": ["TEST-E1"], "incident_id": "TEST-I1", "tenant_id": "TEST-T1",
            "evidence": [{"evidence_id": "TEST-E1", "event_data": {"Image": "test"}}]}]
        self.sources = [{"group": "TEST-ONLY", "evidence": self.packet[0]["evidence"]}]
        self.review = {"packet_manifest_sha256": "a" * 64,
            "sources": [{**self.sources[0], "reviewer": "SYNTHETIC-TEST-ONLY",
                "status": "HUMAN_SOURCE_FIRST_DEVELOPMENT_REVIEW", "reviewed_utc": "2026-01-01T00:00:00Z",
                "independent_critical_facts": [], "no_critical_facts_reason": "synthetic test only"}],
            "claims": [{**self.packet[0], "reference_label": "supported", "reviewer": "SYNTHETIC-TEST-ONLY",
                "reason": "synthetic test only", "exact_evidence_spans": ["test"], "atomicity": "atomic",
                "criticality": "low", "citation_support": "full", "reviewed_utc": "2026-01-01T00:01:00Z",
                "annotation_status": "HUMAN_REVIEWED_DEVELOPMENT_NOT_GOLD"}]}

    def test_no_reference_replacement_missing_rows_or_silent_compound_exclusion(self):
        for changes in ({"reference_label": None}, {"reviewer": None}, {"atomicity": "requires_split"},
                        {"text": "different claim"}, {"exact_evidence_spans": []}):
            with self.subTest(changes=changes):
                review = copy.deepcopy(self.review)
                review["claims"][0].update(changes)
                with self.assertRaises(ValueError):
                    actual_review(review, self.packet, self.sources, "a" * 64)

    def test_source_first_and_original_packet_hash_required(self):
        review = copy.deepcopy(self.review)
        review["sources"][0]["reviewer"] = None
        with self.assertRaises(ValueError):
            actual_review(review, self.packet, self.sources, "a" * 64)
        with self.assertRaises(ValueError):
            actual_review(self.review, self.packet, self.sources, "b" * 64)

    def test_structurally_complete_synthetic_record_preserves_denominator(self):
        checked = actual_review(self.review, self.packet, self.sources, "a" * 64)
        self.assertEqual(len(checked), 1)
        self.assertEqual(checked[0]["pair_id"], "TEST-ONLY-1")
