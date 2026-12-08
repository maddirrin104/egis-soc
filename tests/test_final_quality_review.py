import copy
import unittest

from final_quality_review import inspect_review


def fixture():
    e = {'evidence_id': 'e1'}
    claims = [dict(pair_id='p1', text='Observed fact.', citation_ids=['e1'], incident_id='i1', tenant_id='t1', evidence=[e],
                   reference_label=None, reviewer=None, reviewed_utc=None, reason=None, exact_evidence_spans=[], atomicity=None,
                   criticality=None, citation_support=None, annotation_status='UNREVIEWED_NOT_GOLD')]
    sources = [dict(group='s1', incident_id='i1', tenant_id='t1', evidence=[e], independent_critical_facts=[],
                    reviewer=None, reviewed_utc=None, status='PENDING_ACTUAL_HUMAN_SOURCE_FIRST_REVIEW')]
    return dict(packet_manifest_sha256='sha', claims=copy.deepcopy(claims), sources=copy.deepcopy(sources)), claims, sources


class ReviewTransportTests(unittest.TestCase):
    def test_blank_remains_unreviewed_and_no_metrics(self):
        value, claims, sources = fixture()
        r = inspect_review(value, claims, sources, 'sha', 'original_blank')
        self.assertEqual(r['declared_complete_claim_rows'], 0)
        self.assertFalse(r['structurally_valid_for_existing_guarded_checker'])
        self.assertTrue(all(x is None for x in r['metrics'].values()))

    def test_no_favorable_population_drop(self):
        value, claims, sources = fixture()
        value['claims'] = []
        with self.assertRaises(ValueError):
            inspect_review(value, claims, sources, 'sha', 'owner_supplied_export')

    def test_immutable_hypothesis_or_evidence(self):
        for key, changed in [('text', 'Rewritten.'), ('evidence', [{'evidence_id': 'foreign'}])]:
            value, claims, sources = fixture()
            value['claims'][0][key] = changed
            with self.assertRaises(ValueError):
                inspect_review(value, claims, sources, 'sha', 'owner_supplied_export')

    def test_foreign_fact_rejected(self):
        value, claims, sources = fixture()
        value['sources'][0]['independent_critical_facts'] = [{'evidence_ids': ['foreign']}]
        with self.assertRaises(ValueError):
            inspect_review(value, claims, sources, 'sha', 'owner_supplied_export')

    def test_ai_cannot_be_human_by_marker(self):
        value, claims, sources = fixture()
        value['claims'][0]['reviewer'] = 'Invented'
        with self.assertRaises(ValueError):
            inspect_review(value, claims, sources, 'sha', 'ai_assisted_exploratory')

    def test_structural_pass_not_identity_authentication_or_gold(self):
        value, claims, sources = fixture()
        value['claims'][0].update(reference_label='supported', reviewer='SYNTHETIC_TEST_ONLY',
            reviewed_utc='2026-01-01T00:01:00Z', reason='fixture', exact_evidence_spans=['e1 fixture'],
            atomicity='atomic', criticality='low', citation_support='full', annotation_status='HUMAN_REVIEWED_DEVELOPMENT_NOT_GOLD')
        value['sources'][0].update(reviewer='SYNTHETIC_TEST_ONLY', reviewed_utc='2026-01-01T00:00:00Z',
            status='HUMAN_SOURCE_FIRST_DEVELOPMENT_REVIEW', no_critical_facts_reason='synthetic fixture only')
        r = inspect_review(value, claims, sources, 'sha', 'owner_supplied_export')
        self.assertTrue(r['structurally_valid_for_existing_guarded_checker'])
        self.assertFalse(r['human_identity_or_actual_response_authenticated_by_this_tool'])
        self.assertFalse(r['independent_gold'])

    def test_source_first_order_and_atomicity_not_silently_fixed(self):
        value, claims, sources = fixture()
        value['claims'][0].update(reference_label='supported', reviewer='SYNTHETIC_TEST_ONLY',
            reviewed_utc='2026-01-01T00:00:00Z', reason='fixture', exact_evidence_spans=['e1 fixture'],
            atomicity='requires_split', criticality='low', citation_support='full', annotation_status='HUMAN_REVIEWED_DEVELOPMENT_NOT_GOLD')
        value['sources'][0].update(reviewer='SYNTHETIC_TEST_ONLY', reviewed_utc='2026-01-01T00:01:00Z',
            status='HUMAN_SOURCE_FIRST_DEVELOPMENT_REVIEW', no_critical_facts_reason='fixture')
        r = inspect_review(value, claims, sources, 'sha', 'owner_supplied_export')
        self.assertFalse(r['structurally_valid_for_existing_guarded_checker'])
        self.assertEqual(value['claims'][0]['atomicity'], 'requires_split')


if __name__ == '__main__':
    unittest.main()
