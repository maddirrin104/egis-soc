import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import eval_public_acquire as acquire
from eval_socbed_prepare import normalize as normalize_v1, safe_member
from eval_socbed_prepare_v2 import normalize as normalize_v2
from rq2_ai_assess import check_proposition


def source_row(logon='0x3e7', message_logon='0x3E7'):
    return json.dumps({'@timestamp':'2021-06-18T12:34:03.619Z','message':'Process Create:\n LogonId: '+message_logon+'\n Image: C:\\Windows\\a.exe',
        'winlog':{'provider_name':'Microsoft-Windows-Sysmon','channel':'Microsoft-Windows-Sysmon/Operational',
                  'computer_name':'CLIENT','event_id':1,'record_id':12,'event_data':{'LogonId':logon}}}).encode()


class Response(io.BytesIO):
    def __init__(self, value, length=None):
        super().__init__(value)
        self.headers={'Content-Length':str(len(value) if length is None else length)}


class EvaluationExecutionTests(unittest.TestCase):
    def test_zip_allowlist_and_no_traversal(self):
        self.assertTrue(safe_member('host1_bestpractice/winlogbeat_01.jsonl'))
        for name in ('../winlogbeat_01.jsonl','/host1_bestpractice/winlogbeat_01.jsonl','host1_bestpractice/attackconsole_01.log','host1_bestpractice/x.py'):
            self.assertFalse(safe_member(name))

    def test_reproduced_numeric_alias_preserves_structured_spelling(self):
        raw=source_row()
        with self.assertRaises(ValueError):
            normalize_v1(raw,'host1_bestpractice/winlogbeat_01.jsonl',1,'a'*64)
        row=normalize_v2(raw,'host1_bestpractice/winlogbeat_01.jsonl',1,'a'*64)
        self.assertEqual(row['event_data']['LogonId'],'0x3e7')
        self.assertEqual(row['original_source_json']['winlog']['event_data']['LogonId'],'0x3e7')
        self.assertEqual(row['raw_sha256'],hashlib.sha256(raw).hexdigest())

    def test_actual_different_alias_is_not_silently_resolved(self):
        with self.assertRaises(ValueError):
            normalize_v2(source_row(message_logon='0x123'),'host1_bestpractice/winlogbeat_01.jsonl',1,'a'*64)

    def test_explicit_timezone_and_provider_required(self):
        raw=json.loads(source_row())
        raw['@timestamp']='2021-06-18T12:34:03'
        with self.assertRaises(ValueError):
            normalize_v2(json.dumps(raw).encode(),'host1_bestpractice/winlogbeat_01.jsonl',1,'a'*64)
        raw['@timestamp']='2021-06-18T12:34:03Z';raw['winlog']['provider_name']='UnverifiedProvider'
        with self.assertRaises(ValueError):
            normalize_v2(json.dumps(raw).encode(),'host1_bestpractice/winlogbeat_01.jsonl',1,'a'*64)

    def test_download_budget_rejects_before_body_write(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            fake=type('Opener',(),{'open':lambda *a,**k:Response(b'abc')})()
            with patch.object(acquire,'OUT',root),patch.object(acquire,'authorized_root',return_value=root),patch.object(acquire,'charged_bytes',return_value=399_999_999),patch.object(acquire.urllib.request,'build_opener',return_value=fake):
                with self.assertRaises(ValueError):
                    acquire.download('https://unit.invalid/fixture',root/'synthetic',expected_size=3)
                self.assertFalse((root/'synthetic').exists())

    def test_stream_integrity_and_no_reserved_payload_parse(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);payload=b'opaque synthetic bytes, not a dataset case'
            fake=type('Opener',(),{'open':lambda *a,**k:Response(payload)})()
            with patch.object(acquire,'OUT',root),patch.object(acquire,'authorized_root',return_value=root),patch.object(acquire.urllib.request,'build_opener',return_value=fake):
                result=acquire.download('https://unit.invalid/fixture',root/'opaque',expected_size=len(payload),expected_sha256=hashlib.sha256(payload).hexdigest())
                self.assertFalse(result['payload_parsed'])
                self.assertEqual(acquire.charged_bytes(),len(payload))
                with self.assertRaises(ValueError):
                    acquire.download('https://unit.invalid/fixture',root/'opaque',expected_size=len(payload))

    def test_failed_integrity_retains_attempt_and_does_not_create_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            fake=type('Opener',(),{'open':lambda *a,**k:Response(b'abc')})()
            with patch.object(acquire,'OUT',root),patch.object(acquire,'authorized_root',return_value=root),patch.object(acquire.urllib.request,'build_opener',return_value=fake):
                with self.assertRaises(ValueError):
                    acquire.download('https://unit.invalid/fixture',root/'opaque',expected_size=3,expected_sha256='0'*64)
                self.assertTrue((root/'opaque').exists())
                self.assertFalse((root/'opaque.receipt.json').exists())
                self.assertEqual(acquire.charged_bytes(),3)

    def test_RQ2_entire_finite_claim_not_only_structured_value(self):
        row={'field':'Image','value':'a.exe','host':'h','event_code':1,'time_utc':None,'citation_ids':['e'],
             'claim_text':'Event 1 on host h recorded Image as a.exe.'}
        events={'e':{'host':'h','event_id':1,'timestamp_utc':'2026-01-01T00:00:00Z','raw_sha256':'fixture',
                     'event_data':{'Image':'a.exe'}}}
        self.assertEqual(check_proposition(row,events)[0],'supported')
        row['claim_text']+=' The host was compromised.'
        self.assertEqual(check_proposition(row,events)[0],'insufficient')

    def test_RQ2_missing_field_not_counterevidence_and_foreign_scope_fails(self):
        row={'field':'Image','value':'a.exe','host':'h','event_code':1,'time_utc':None,'citation_ids':['e'],
             'claim_text':'Event 1 on host h recorded Image as a.exe.'}
        events={'e':{'host':'h','event_id':1,'timestamp_utc':'2026-01-01T00:00:00Z','raw_sha256':'fixture','event_data':{}}}
        self.assertEqual(check_proposition(row,events)[0],'insufficient')
        with self.assertRaises(ValueError):check_proposition(row,{})


if __name__=='__main__':unittest.main()
