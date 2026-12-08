"""Automated development labels on synthetic fixed evidence only."""

import unittest

from egis_soc.pds01_automated_review import review_fact, review_pair


class AutomatedReviewTests(unittest.TestCase):
    def setUp(self):
        self.bundle = {
            "scenario": "S05", "incident_id": "PDS01-DEV-S05-v1",
            "tenant_id": "UNKNOWN", "evidence_ids": ["PDS01-DEV-EV1-SYN"],
        }
        self.event = {
            "source_ref": "PDS01-LOC3-SYN", "source_key": "S05-01",
            "evidence_id": "PDS01-DEV-EV1-SYN",
            "incident_id": "PDS01-DEV-S05-v1",
            "timestamp_utc": "2026-01-01T00:00:00+00:00",
            "event_id": 1, "event_data": {"Image": "synthetic.exe"},
            "raw_sha256": "a" * 64,
        }
        self.row = {
            "pair_id": "PDS01-S05-PAIR-01", "scenario": "S05",
            "source_ref": "PDS01-LOC3-SYN", "source_key": "S05-01",
            "event_time_utc": "2026-01-01T00:00:00+00:00",
            "event_code": "1",
            "claim": "The cited Sysmon event recorded Image as synthetic.exe.",
            "ai_proposed_label": "insufficient",  # deliberately wrong suggestion
        }

    def test_direct_observation_uses_evidence_not_old_suggestion(self):
        reviewed = review_pair(self.row, self.event, bundle=self.bundle)
        self.assertEqual(reviewed["reviewed_label"], "supported")
        self.assertFalse(reviewed["agrees_with_prior_proposal"])
        self.assertEqual(reviewed["status"], "AI_REVIEWED_DEV")
        self.assertEqual(reviewed["gold_status"], "NOT_GOLD")
        contradicted = review_pair(self.row | {
            "claim": "The cited Sysmon event recorded Image as another.exe."},
            self.event, bundle=self.bundle)
        self.assertEqual(contradicted["reviewed_label"], "contradicted")
        missing = review_pair(self.row | {
            "claim": "The cited Sysmon event recorded User as analyst."},
            self.event, bundle=self.bundle)
        self.assertEqual(missing["reviewed_label"], "insufficient")

    def test_diagnostic_loopback_is_direct_refutation(self):
        event = self.event | {
            "event_id": 3, "event_data": {"DestinationIp": "127.0.0.1"}}
        row = self.row | {"event_code": "3",
                          "claim": "The cited network event contacted an external Internet host.",
                          "ai_proposed_label": "supported"}
        reviewed = review_pair(row, event, bundle=self.bundle)
        self.assertEqual(reviewed["reviewed_label"], "contradicted")
        self.assertEqual(reviewed["reason_code"],
                         "NONPUBLIC_DESTINATION_DIRECT_REFUTATION")

    def test_outcome_claim_is_insufficient_and_cross_scope_fails(self):
        event = self.event | {"event_id": 11,
                              "event_data": {"TargetFilename": "synthetic.exe"}}
        row = self.row | {"event_code": "11",
                          "claim": "The cited file creation proves host files were encrypted.",
                          "ai_proposed_label": "supported"}
        self.assertEqual(review_pair(row, event, bundle=self.bundle)[
            "reviewed_label"], "insufficient")
        with self.assertRaisesRegex(ValueError, "pair_evidence_entity_time_or_scope"):
            review_pair(self.row, self.event | {"incident_id": "OTHER"},
                        bundle=self.bundle)

    def test_fact_is_direct_field_only_never_gold(self):
        row = {"fact_id": "PDS01-S05-FACT-01", "scenario": "S05",
               "fixed_source_ref": "PDS01-LOC3-SYN",
               "candidate_fact": "The cited Sysmon event recorded Image as synthetic.exe.",
               "relevant_evidence_field": "Image",
               "observed_value": "synthetic.exe"}
        reviewed = review_fact(row, self.event, bundle=self.bundle)
        self.assertEqual(reviewed["decision"], "ACCEPTED_DEV_ONLY")
        self.assertEqual(reviewed["criticality"], "medium")
        self.assertEqual(reviewed["gold_status"], "NOT_GOLD")
        rejected = review_fact(row | {"observed_value": "other.exe"},
                               self.event, bundle=self.bundle)
        self.assertEqual(rejected["decision"], "REJECTED_UNSUPPORTED")


if __name__ == "__main__":
    unittest.main()
