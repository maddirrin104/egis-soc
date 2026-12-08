"""Synthetic-only validation of review provenance/tamper/pending boundaries."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import automated_review64 as review


def fixture():
    atoms=[{'text':'SYNTHETIC record has Image=demo.exe.','AI_assessed_label':'supported'}]
    row={'item_id':'SYNTHETIC-ITEM-01','original_claim_sha256':'1'*64,
        'new_AI_assessed_label':'supported','reason_vi':'Lý do AI cho synthetic fixture.',
        'atomic_claims':atoms}
    assessment={'packet_binding':'P','assessment_binding':'A','rows':[row]}
    decision={'item_id':row['item_id'],'original_claim_sha256':row['original_claim_sha256'],
        'actual_label':'supported','actual_reason':row['reason_vi'],
        'actual_reviewer':'SYNTHETIC_TEST_REVIEWER_NOT_AN_ACTUAL_PERSON',
        'actual_reviewed_utc':'2026-01-01T00:00:00+00:00','choice':'agree','corrected_atoms':atoms}
    export={'packet_binding':'P','assessment_binding':'A','decisions':[decision]}
    confirmation={'source':'ACTUAL_OWNER_ITEM_LEVEL_CONFIRMATION',
        'reviewer':decision['actual_reviewer'],'provenance':'SYNTHETIC_TEST_ONLY_NOT_AN_OWNER_RESPONSE',
        'decisions_file_sha256':'EXPORT-SHA',
        'confirmed_decision_sha256':{decision['item_id']:review.sha(review.canonical(decision))}}
    return assessment,export,confirmation


class ReviewValidationTests(unittest.TestCase):
    def validate(self,a,e,c):return review.validate_decisions(a,e,c,'EXPORT-SHA')

    def test_exact_partial_decision_only(self):
        a,e,c=fixture()
        a['rows'].append({**a['rows'][0],'item_id':'SYNTHETIC-ITEM-02'})
        self.assertEqual(list(self.validate(a,e,c)),['SYNTHETIC-ITEM-01'])

    def test_packet_and_assessment_binding(self):
        for key in ('packet_binding','assessment_binding'):
            with self.subTest(key=key):
                a,e,c=fixture();e[key]='WRONG'
                with self.assertRaisesRegex(ValueError,'BINDING'):self.validate(a,e,c)

    def test_claim_hash_tampering(self):
        a,e,c=fixture();e['decisions'][0]['original_claim_sha256']='2'*64
        with self.assertRaisesRegex(ValueError,'CLAIM_HASH'):self.validate(a,e,c)

    def test_no_blanket_confirmation(self):
        a,e,c=fixture();c['confirmed_decision_sha256']={};c['approve_all']=True
        with self.assertRaisesRegex(ValueError,'NOT_BLANKET'):self.validate(a,e,c)

    def test_reviewer_must_match_owner_item_confirmation(self):
        a,e,c=fixture();c['reviewer']='DIFFERENT_SYNTHETIC_ID'
        with self.assertRaisesRegex(ValueError,'IDENTITY'):self.validate(a,e,c)

    def test_export_hash_and_provenance_required(self):
        for key in ('decisions_file_sha256','provenance'):
            with self.subTest(key=key):
                a,e,c=fixture();c[key]=None
                with self.assertRaises(ValueError):self.validate(a,e,c)

    def test_utc_time_and_reason_required(self):
        for key,value in [('actual_reviewed_utc',None),('actual_reviewed_utc','2026-01-01T00:00:00'),('actual_reason','')]:
            with self.subTest(key=key,value=value):
                a,e,c=fixture();e['decisions'][0][key]=value
                with self.assertRaises(ValueError):self.validate(a,e,c)

    def test_unknown_and_duplicate_items_rejected(self):
        a,e,c=fixture();e['decisions'].append(deepcopy(e['decisions'][0]))
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):self.validate(a,e,c)
        a,e,c=fixture();e['decisions'][0]['item_id']='UNKNOWN'
        with self.assertRaisesRegex(ValueError,'UNKNOWN'):self.validate(a,e,c)

    def test_agree_cannot_change_displayed_label_or_atoms(self):
        for key,value in [('actual_label','contradicted'),('corrected_atoms',[])]:
            with self.subTest(key=key):
                a,e,c=fixture();e['decisions'][0][key]=value
                with self.assertRaisesRegex(ValueError,'ADOPTION'):self.validate(a,e,c)

    def test_missing_and_invalid_atoms_rejected(self):
        for value in [None,[],[{'text':'','label':'supported'}],[{'text':'x','label':'probably'}]]:
            with self.subTest(value=value):
                a,e,c=fixture();d=e['decisions'][0];d['choice']='insufficient';d['corrected_atoms']=value
                with self.assertRaises(ValueError):self.validate(a,e,c)

    def test_explicit_undecided_is_allowed_not_fourth_gold(self):
        a,e,c=fixture();d=e['decisions'][0]
        d.update(actual_label='undecided',choice='undecided',actual_reason='Synthetic ambiguity requires adjudication.')
        c['confirmed_decision_sha256'][d['item_id']]=review.sha(review.canonical(d))
        self.assertEqual(self.validate(a,e,c)[d['item_id']]['actual_label'],'undecided')

    def test_decode_once_and_missing_evidence_count(self):
        premise='E1\nhost="h"\nevent_id=1\ndata.Image="C:\\\\Windows\\\\demo.exe"'
        out=review.decode_premise(premise,['SYNTH-E1'])
        self.assertEqual(out[0]['event_data']['Image'],r'C:\Windows\demo.exe')
        with self.assertRaisesRegex(ValueError,'COUNT'):review.decode_premise(premise,['SYNTH-E1','SYNTH-E2'])

    def test_duplicate_fields_and_duplicate_json_keys_rejected(self):
        with self.assertRaisesRegex(ValueError,'DUPLICATE_PREMISE'):
            review.decode_premise('E1\nhost="h"\nhost="other"',['E1'])
        with self.assertRaisesRegex(ValueError,'DUPLICATE_JSON'):
            review.parse_json('{"actual_label":"supported","actual_label":"contradicted"}')

    def test_corrected_atoms_cannot_expand_fixed_evidence(self):
        a,e,c=fixture();d=e['decisions'][0]
        a['rows'][0]['evidence_ids']=['SYNTHETIC-E1']
        d['choice']='supported'
        d['corrected_atoms']=[{'text':'Synthetic corrected atom.','label':'supported','evidence_ids':['FOREIGN-E2']}]
        with self.assertRaisesRegex(ValueError,'FOREIGN_EVIDENCE'):self.validate(a,e,c)

    def test_exact_json_pointer(self):
        self.assertEqual(review.resolve_pointer({'rows':[{'a/b':{'~key':'v'}}]},'/rows/0/a~1b/~0key'),'v')

    def test_html_12_pending_and_injection_literal(self):
        dangerous='</script><script>untrusted()</script>'
        rows=[]
        for i in range(12):
            rows.append({'item_id':f'SYNTHETIC-{i}','original_claim_sha256':'1'*64,
                'original_claim':dangerous,'claim_vi':'Synthetic translation','compact_evidence':[],
                'new_AI_assessed_label':'supported','reason_vi':dangerous,
                'atomic_claims':[{'text':dangerous,'AI_assessed_label':'supported'}],'ambiguities':[]})
        page=review.render_html({'packet_binding':'P','assessment_binding':'A',
            'first12':[r['item_id'] for r in rows],'rows':rows},
            {'rows':[{'item_id':r['item_id'],'fixed_evidence':[]} for r in rows]})
        self.assertEqual(page.count('<select data-label='),12)
        self.assertEqual(page.count('<option value="">Chưa chọn — Pending</option>'),12)
        self.assertNotIn(' selected',page)
        self.assertNotIn(' checked',page)
        self.assertNotIn(dangerous,page)
        self.assertIn('connect-src',page)

    def test_import_keeps_unanswered_pending_and_undecided_not_reference(self):
        a,e,c=fixture()
        a['rows'][0].update(actual_label=None,actual_reviewer=None,actual_reviewed_utc=None)
        a['rows'].append({**a['rows'][0],'item_id':'SYNTHETIC-ITEM-02'})
        decision=e['decisions'][0]
        decision.update(choice='undecided',actual_label='undecided',actual_reason='SYNTHETIC unresolved interpretation.')
        c['confirmed_decision_sha256'][decision['item_id']]=review.sha(review.canonical(decision))
        with tempfile.TemporaryDirectory(prefix='egis-synthetic-review-test-') as directory:
            root=Path(directory)
            assessment=root/'assessment.json';review.write_new(assessment,a)
            review.write_new(root/'manifest.json',{'files_sha256':{'assessment.json':review.sha(assessment.read_bytes())}})
            export=root/'SYNTHETIC-decisions.json';review.write_new(export,e)
            c['decisions_file_sha256']=review.sha(export.read_bytes())
            confirmation=root/'SYNTHETIC-confirmation.json';review.write_new(confirmation,c)
            output=root/'SYNTHETIC-import-output'
            def create(path):
                path.mkdir(exist_ok=False)
                return path
            with patch.object(review,'private_folder',side_effect=create),patch.object(review,'verified_packet'):
                status=review.import_decisions(assessment,export,confirmation,output)
            state=json.loads((output/'development-review-state.json').read_bytes())
            self.assertEqual(status['submitted_items'],1)
            self.assertEqual(status['human_SCI_references'],0)
            self.assertEqual(state['rows'][0]['review_status'],'PENDING_ADJUDICATION')
            self.assertIsNone(state['rows'][0]['human_reviewed_development_reference'])
            self.assertEqual(state['rows'][1]['review_status'],'PENDING')
            self.assertIsNone(state['rows'][1]['actual_label'])
            self.assertFalse(any(r['independent_human_gold'] for r in state['rows']))
            self.assertEqual((output/'supplied-decisions.json').read_bytes(),export.read_bytes())


if __name__=='__main__':unittest.main()
