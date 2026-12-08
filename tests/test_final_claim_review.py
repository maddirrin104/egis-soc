"""Source assessment must not trust verifier output or allow appended inference."""
import unittest
import final_claim_review as review


class SourceAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.event = dict(evidence_id='E1', host='H', event_id=1,
            timestamp_utc='2026-12-01T00:00:00+00:00', source_ref='synthetic:1',
            event_data={'Image': 'agent.exe'})
        self.row = dict(claim_id='C1', citation_ids=['E1'], event_code=1, host='H',
            field='Image', value='agent.exe', time_utc=None,
            claim_text='Event 1 on host H recorded Image as agent.exe.', v3='contradicted')

    def check_row(self):
        return review.assess(self.row, [self.event], ['E1'])

    def test_source_not_prediction(self):
        self.assertEqual(self.check_row()['assessment'], 'source_supported_observed_field')
        self.row['v3'] = 'supported'
        self.row['value'] = 'different.exe'
        self.assertEqual(self.check_row()['assessment'], 'OWNER_REVIEW_REQUIRED')

    def test_missing_outcome_not_support(self):
        self.row.update(field='Outcome', value='success',
                        claim_text='Event 1 on host H recorded Outcome as success.')
        self.assertEqual(self.check_row()['assessment'], 'OWNER_REVIEW_REQUIRED')

    def test_appended_inference_rejected(self):
        self.row['claim_text'] += ' The attacker succeeded.'
        self.assertTrue(self.check_row()['unsupported_inference_detected'])

    def test_foreign_citation_rejected(self):
        self.row['citation_ids'] = ['E2']
        self.assertFalse(self.check_row()['citation_valid'])

    def test_cross_event_fragments_rejected(self):
        other = dict(self.event, evidence_id='E2', host='OTHER', event_data={'Image': 'x.exe'})
        self.row.update(value='x.exe', citation_ids=['E1', 'E2'],
                        claim_text='Event 1 on host H recorded Image as x.exe.')
        actual = review.assess(self.row, [self.event, other], ['E1', 'E2'])
        self.assertEqual(actual['assessment'], 'OWNER_REVIEW_REQUIRED')


if __name__ == '__main__':
    unittest.main()
