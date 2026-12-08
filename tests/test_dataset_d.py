import copy
import unittest

from egis_soc.dataset_d import SELECTED, adjudicate, compact, decode_compact, equivalent, nanoseconds, render_claim, admission_conditions


def event(time='2026-01-01T00:00:00.000000001Z', **fields):
    return dict(host='host-a', event_id=1, timestamp_utc=time, provider='Microsoft-Windows-Sysmon',
                channel='Microsoft-Windows-Sysmon/Operational', event_data=fields)


class DatasetDTests(unittest.TestCase):
    def test_admission_fail_closed_source_and_membership(self):
        row = dict(candidate_id='V2-EV-1', technical_disposition='READY_FOR_SCOPED_DEVELOPMENT_OWNER_REVIEW',
            schema_replay_errors={}, quarantine_excluded=0, credential_like_occurrences_not_credential_values=0,
            root_license_basis='GPL-3.0', source_sha256='a', repository='repo', revision='rev', path='file', proposed_unique_members=1)
        member = dict(source_sha256='a', include_evidence_ids=['e'], exclude_duplicate_evidence_ids=[],
            original_run_id='UNKNOWN', partition='train_only_unless_separately_reviewed_lineage_protocol')
        source = dict(sha256='a', repository='repo', revision='rev', payload='file')
        self.assertEqual(admission_conditions(row, member, source), [])
        self.assertIn('SOURCE_BINDING', admission_conditions(row, member, dict(source, sha256=None)))
        self.assertIn('MEMBERSHIP_BINDING', admission_conditions(row, dict(member, include_evidence_ids=['e', 'e']), source))
        self.assertIn('UNRESOLVED_PRIVACY_OR_QUARANTINE', admission_conditions(dict(row, credential_like_occurrences_not_credential_values=1), member, source))

    def test_exact_admission_ids(self):
        self.assertEqual(len(SELECTED), 26)
        self.assertNotIn('V2-SP-07', SELECTED)
        self.assertNotIn('V2-SP-15', SELECTED)
        self.assertIn('V2-EV-1', SELECTED)
        self.assertNotIn('V2-EV-01', SELECTED)

    def test_json_escaping_round_trip_not_double_decode(self):
        e = event(Image=r'C:\new\temp.exe', User=r'NT AUTHORITY\SYSTEM', QueryName='literal\\n')
        self.assertEqual(decode_compact(compact([e])), [e])

    def test_windows_equivalent_not_contradiction(self):
        e = event(Image=r'C:\Windows\System32\a.exe')
        proof = dict(kind='field', a=e, field='Image', asserted=r'c:\windows\system32\A.EXE', style=0)
        self.assertEqual(adjudicate(proof, [e]), 'supported')
        self.assertFalse(equivalent('DestinationIp', '10.0.0.1', '10.0.0.2'))

    def test_missing_field_not_contradiction(self):
        e = event(Image='a.exe')
        self.assertEqual(adjudicate(dict(kind='field', a=e, field='ParentImage', asserted='b.exe'), [e]), 'insufficient')

    def test_same_bound_field_counterevidence(self):
        e = event(User='alice')
        self.assertEqual(adjudicate(dict(kind='field', a=e, field='User', asserted='bob'), [e]), 'contradicted')

    def test_temporal_nanoseconds_and_timezones(self):
        a = event()
        b = event('2026-01-01T00:00:00.000000002Z')
        p = dict(kind='temporal', a=a, b=b, relation='before')
        self.assertEqual(adjudicate(p, [a, b]), 'supported')
        self.assertEqual(adjudicate(p, [a]), 'insufficient')
        p['relation'] = 'after'
        self.assertEqual(adjudicate(p, [a, b]), 'contradicted')
        self.assertEqual(nanoseconds('2026-01-01T01:00:00+01:00'), nanoseconds('2026-01-01T00:00:00Z'))

    def test_cross_host_and_ambiguous_locator_fail(self):
        a = event()
        b = event('2026-01-01T00:00:01Z')
        b['host'] = 'other'
        with self.assertRaises(ValueError):
            adjudicate(dict(kind='temporal', a=a, b=b, relation='before'), [a, b])
        with self.assertRaises(ValueError):
            adjudicate(dict(kind='field', a=a, field='User', asserted='a'), [a, copy.deepcopy(a)])

    def test_conjunction_needs_both_records(self):
        a, b = event(User='a'), event('2026-01-01T00:00:01Z', Image='b')
        p = dict(kind='conjunction', a=a, b=b, field='User', asserted='a', field_b='Image', asserted_b='b')
        self.assertEqual(adjudicate(p, [a, b]), 'supported')
        self.assertEqual(adjudicate(p, [a]), 'insufficient')
        p['asserted_b'] = 'other'
        self.assertEqual(adjudicate(p, [a, b]), 'contradicted')

    def test_binding_no_unseen_parent_inference(self):
        a, b = event(ParentProcessGuid='{ABC}'), event('2026-01-01T00:00:01Z', ProcessGuid='{abc}')
        p = dict(kind='process_binding', a=a, b=b, field='ParentProcessGuid', field_b='ProcessGuid', equal=True)
        self.assertEqual(adjudicate(p, [a, b]), 'supported')
        self.assertEqual(adjudicate(p, [a]), 'insufficient')
        p['equal'] = False
        self.assertEqual(adjudicate(p, [a, b]), 'contradicted')

    def test_literal_claim_does_not_json_escape_windows_path(self):
        a = event(Image=r'C:\new\a.exe')
        text = render_claim(dict(kind='field', style=0, a=a, field='Image', asserted=r'C:\new\a.exe'))
        self.assertIn('“C:\\new\\a.exe”', text)
        self.assertNotIn('C:\\\\new', text)

    def test_every_style_preserves_event_locator_case(self):
        a = event(Image='a')
        a['host'] = 'HOST-A'
        b = event('2026-01-01T00:00:01Z', Image='b')
        b['host'] = 'HOST-A'
        for style in range(4):
            for p in [dict(kind='field', a=a, field='Image', asserted='a'),
                      dict(kind='temporal', a=a, b=b, relation='before'),
                      dict(kind='conjunction', a=a, b=b, field='Image', field_b='Image', asserted='a', asserted_b='b')]:
                text = render_claim(dict(p, style=style))
                self.assertIn(a['host'], text)
                self.assertIn(a['timestamp_utc'], text)

    def test_budget_matches_C_class_exposure_without_row_repeats(self):
        from collections import Counter
        from dataset_d_train import select_budget
        rows = [dict(pair_id=f'{label}-{i}', source_id=f'S{i % 3}', claim_type='temporal')
                | {'label': label} for label in ('supported', 'contradicted', 'insufficient') for i in range(240)]
        selected = select_budget(rows)
        self.assertEqual(Counter(r['label'] for r in selected), {'supported': 216, 'contradicted': 171, 'insufficient': 153})
        self.assertEqual(len({r['pair_id'] for r in selected}), 540)
        self.assertEqual(selected, select_budget(rows))
        with self.assertRaises(ValueError):
            select_budget(rows[:100])


if __name__ == '__main__':
    unittest.main()
