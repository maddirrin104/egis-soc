import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from fasttrack_offline_replay import RejectRedirects, replay, verify_report


class FasttrackOfflineReplayTests(unittest.TestCase):
    def test_nonaccepted_inputs_cannot_open_a_run_archive(self):
        with patch("fasttrack_offline_replay.private_folder") as folder:
            for group in ("synthetic", "SOCBED", "BOTSv3", "../S12"):
                with self.subTest(group=group), self.assertRaisesRegex(ValueError, "ACCEPTED_PDS01"):
                    replay(group, None)
            folder.assert_not_called()

    def test_loopback_post_does_not_follow_redirect(self):
        request = Request("http://127.0.0.1:11434/api/generate", data=b"test")
        opener = build_opener(ProxyHandler({}), RejectRedirects())
        with self.assertRaises(HTTPError) as rejected:
            opener.error("http", request, None, 307, "Redirect",
                         {"location": "https://example.invalid/"})
        rejected.exception.close()

    def test_provenance_and_citations_must_remain_in_the_accepted_scope(self):
        event = dict(evidence_id="E1", incident_id="INC", tenant_id="TEN", raw_sha256="hash",
                     source_ref="source", raw_message_ref="raw", artifact_sha256="artifact",
                     ordinal=1, byte_offset=2, byte_length=3, timestamp_original="time")
        data = Mock(incident_id="INC", tenant_id="TEN")
        data.resolve.return_value = event.copy()
        claim = {"citation_ids": ["E1"], "review_required": True,
                 "semantic": {"token_diagnostics": {"model_called": True}}}
        report = dict(evidence=[event], incident_id="INC", tenant_id="TEN",
                      execution="ACTUAL_LOCAL_MODELS", review_status="PENDING_ANALYST_REVIEW",
                      automatic_admission=False, claims=[claim], repair_history=[], s2_claims=[],
                      s3_claims=[])
        self.assertEqual(verify_report(report, data), 1)
        data.resolve.assert_called_with("E1", incident_id="INC", tenant_id="TEN")
        claim["citation_ids"] = ["FOREIGN"]
        with self.assertRaisesRegex(ValueError, "REPLAY_CITATION"):
            verify_report(report, data)
        claim["citation_ids"] = ["E1"]
        event["raw_sha256"] = "drift"
        with self.assertRaisesRegex(ValueError, "REPLAY_LOST_ORIGINAL_PROVENANCE"):
            verify_report(report, data)
