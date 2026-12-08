"""Synthetic development S2/S3 candidate tests with injected local backends."""

import json
import unittest
from unittest.mock import patch

from egis_soc.summarization.generation import ModelReply
from pds01_structured_actual import MODEL_DIGEST, MODEL_NAME, run


class FixedNLI:
    def score(self, premise, hypothesis):
        assert "Evidence EV-P1" in premise
        assert hypothesis
        return (0.0, 4.0, 0.0), False


class StructuredActualCandidateTests(unittest.TestCase):
    def test_supported_claim_refutation_and_forked_repair(self):
        claims = [
            {"field": "Image", "value": value, "host": "LAB9",
             "event_code": 1, "time_utc": None, "evidence_ids": ["EV-P1"],
             "claim_type": "observed_field"}
            for value in ("C:/Tools/beacon.exe", "C:/Tools/other.exe")
        ]
        reply = ModelReply(
            json.dumps({"claims": claims, "uncertainties": []}),
            MODEL_NAME, MODEL_DIGEST, 100, 50, "stop")
        with patch.dict("os.environ", {"HF_HUB_OFFLINE": "1",
                                       "TRANSFORMERS_OFFLINE": "1",
                                       "HF_HUB_CACHE": "synthetic-cache"}), patch(
                "pds01_structured_actual.StructuredOllamaBackend") as generator, patch(
                "pds01_structured_actual.LocalOnlyNLIBackend",
                return_value=FixedNLI()):
            generator.return_value.generate_structured.return_value = reply
            result = run(None, "synthetic", "process")
        self.assertEqual(result["status"], "PASS_EXECUTION_DEVELOPMENT_CANDIDATE")
        self.assertEqual([row["action"] for row in result["s2_claims"]],
                         ["keep", "remove"])
        self.assertEqual(len(result["s2_fork"]["s2_kept_claim_ids"]), 1)
        self.assertEqual(result["s2_fork"]["operational_inventory_status"],
                         "NOT_ACCESSED_S2")
        self.assertEqual(len(result["s3"]["repair_actions"]), 1)
        self.assertEqual(result["s3"]["repair_actions"][0]["result"],
                         "reverified_supported")
        self.assertEqual(len(result["s3"]["final_claims"]), 2)
        self.assertIsNone(result["s3"]["cfr"])

    def test_cross_incident_generated_id_is_rejected_before_verification(self):
        claim = {"field": "Image", "value": "C:/Tools/beacon.exe",
                 "host": "LAB9", "event_code": 1, "time_utc": None,
                 "evidence_ids": ["EV-FOREIGN"],
                 "claim_type": "observed_field"}
        reply = ModelReply(json.dumps({"claims": [claim], "uncertainties": []}),
                           MODEL_NAME, MODEL_DIGEST, 100, 50, "stop")
        with patch.dict("os.environ", {"HF_HUB_OFFLINE": "1",
                                       "TRANSFORMERS_OFFLINE": "1",
                                       "HF_HUB_CACHE": "synthetic-cache"}), patch(
                "pds01_structured_actual.StructuredOllamaBackend") as generator, patch(
                "pds01_structured_actual.LocalOnlyNLIBackend") as nli:
            generator.return_value.generate_structured.return_value = reply
            result = run(None, "synthetic", "process")
        self.assertEqual(result["status"], "FAIL_REVIEW_REQUIRED")
        self.assertEqual(result["structured_claim_count"]
                         if "structured_claim_count" in result else None, None)
        self.assertFalse(nli.called)
        self.assertNotIn("s3", result)


if __name__ == "__main__":
    unittest.main()
