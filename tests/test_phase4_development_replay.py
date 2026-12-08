"""Development-only replay binding regressions; fixtures are NOT research data."""
import copy
import unittest
from unittest.mock import patch

import phase4_development_replay as replay
import phase4_ood_adapter as adapter
import test_phase4_ood_adapter as adapter_tests
from egis_soc.pds01.semantic_verifier_v1 import representation


class ReplayTests(unittest.TestCase):
    def fixture(self):
        cohort = adapter_tests.AdapterTests().cohort()
        request = adapter.canonical_requests(cohort, 'b' * 64)[0]
        row = dict(pair_id=request.pair.pair_id, claim=request.pair.claim,
            evidence_ids=list(request.pair.evidence_ids), events=cohort['events'],
            kind='fixture', stratum='contract', representation_sha256={
                mode: replay.digest_text(representation(request, mode).premise)
                for mode in ('original', 'compact')})
        return request, row

    def test_accepted_source_bytes_are_rechecked_not_just_ids(self):
        request, row = self.fixture()
        row['events'][0]['event_data']['Image'] = 'tampered.exe'
        with patch.object(replay, 'make_request', return_value=request):
            with self.assertRaisesRegex(ValueError, 'accepted_source_binding_drift'):
                replay.prepare_requests([row])

    def test_historical_serializer_cannot_silently_change(self):
        request, row = self.fixture()
        row['representation_sha256']['compact'] = 'c' * 64
        with patch.object(replay, 'make_request', return_value=request):
            with self.assertRaisesRegex(ValueError, 'historical_representation_drift'):
                replay.prepare_requests([row])

    def test_late_bad_case_prevents_any_inference(self):
        request, row = self.fixture()
        second = copy.deepcopy(row)
        second['pair_id'] = 'SECOND'
        second['events'][0]['tenant_id'] = 'FOREIGN'
        with patch.object(replay, 'make_request', return_value=request), \
                patch.object(replay, 'predict_requests') as predict:
            with self.assertRaisesRegex(ValueError, 'accepted_source_binding_drift'):
                replay.prepare_requests([row, second])
            predict.assert_not_called()

    def test_no_reference_field_can_reach_inference(self):
        _, row = self.fixture()
        row['reference'] = 'supported'
        with patch.object(replay, 'make_request') as make:
            with self.assertRaisesRegex(ValueError, 'reference_leakage'):
                replay.prepare_requests([row])
            make.assert_not_called()

    def test_visibility_is_not_certified_semantic_matching(self):
        request, row = self.fixture()
        with patch.object(replay, 'make_request', return_value=request):
            requests, audit = replay.prepare_requests([row])
        self.assertEqual(len(requests), 1)
        self.assertFalse(audit[0]['source_reviewed_semantic_matching'])
        self.assertTrue(audit[0]['semantic_and_v5_share_representation'])

    def test_scoring_opens_no_references_if_seal_fails(self):
        with patch.object(replay, 'sealed_predictions', side_effect=ValueError('seal')), \
                patch.object(replay, 'read') as read:
            with self.assertRaisesRegex(ValueError, 'seal'):
                replay.score(None, None)
            read.assert_not_called()


if __name__ == '__main__':
    unittest.main()
