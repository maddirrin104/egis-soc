"""OOD adapter and review-gate contracts on explicitly synthetic fixtures."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from nca_benchmark_v1 import event
from test_evidence_nli_compact_v1 import Backend
from v4_ood_execute import predict_cohort, check_authority
from v4_phase2_review import validate


class BoundaryTests(unittest.TestCase):
    def cohort(self):
        e=event('OOD-SYNTHETIC-CONTRACT',Image='p.exe');e['raw_sha256']='a'*64
        return {'collection':'SYNTHETIC_CONTRACT_NOT_REAL_OOD','events':[e],
                'claims':[{'pair_id':'SYN-1','incident_id':e['incident_id'],'tenant_id':e['tenant_id'],
                           'component':'SYNTHETIC_ONLY','claim':'A process was observed.','evidence_ids':[e['evidence_id']]}]}

    def test_label_free_inference_returns_all_matched_arms(self):
        rows=predict_cohort(self.cohort(),Backend(),'b'*64)
        self.assertEqual(len(rows),1)
        self.assertEqual(set(rows[0]['arms']),{'V2','V3','V4-AAH','V4-Compact'})
        self.assertNotIn('label',rows[0])

    def test_foreign_tenant_rejected_before_model(self):
        c=self.cohort();c['claims'][0]['tenant_id']='FOREIGN';b=Backend()
        with self.assertRaises(ValueError):predict_cohort(c,b,'b'*64)
        self.assertEqual(b.calls,0)

    def test_reference_leakage_rejected(self):
        c=self.cohort();c['claims'][0]['label']='supported'
        with self.assertRaises(ValueError):predict_cohort(c,Backend(),'b'*64)
        c=self.cohort();c['events'][0]['event_data']['gold_label']='supported'
        with self.assertRaises(ValueError):predict_cohort(c,Backend(),'b'*64)

    def test_missing_gate_blocks_before_population_access(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'SYNTHETIC_UNAPPROVED_GATE_TEST.json'
            path.write_text(json.dumps({'route':'CONFIRMATORY_RQ3','gates':{},
                'population_path':'DOES_NOT_EXIST_NO_ACCESS'}))
            with self.assertRaises(PermissionError):check_authority(path,hashlib.sha256(path.read_bytes()).hexdigest())

    def test_gate_record_cannot_substitute_for_another_gate(self):
        with tempfile.TemporaryDirectory() as folder:
            record=Path(folder)/'SYNTHETIC_OTHER_GATE.json'
            record.write_text(json.dumps({'gate':'SYNTHETIC_OTHER_GATE','status':'PROPOSED'}))
            packet=Path(folder)/'SYNTHETIC_UNAPPROVED_GATE_TEST.json'
            packet.write_text(json.dumps({'route':'CONFIRMATORY_RQ3','gates':{
                'source_admission':{'path':str(record),'sha256':hashlib.sha256(record.read_bytes()).hexdigest()}},
                'method_sha256':'a'*64,'population_sha256':'b'*64}))
            with self.assertRaises(PermissionError):check_authority(packet,hashlib.sha256(packet.read_bytes()).hexdigest())

    def packet(self):
        return {'scope':'PRIVATE_V4_NEW_OUTPUT_REVIEW_NOT_INDEPENDENT_GOLD','rows':[
            {'pair_id':str(i),'claim':'SYNTHETIC_REVIEW_CONTRACT','owner_label':None,
             'reviewer':None,'actual_review_utc':None,'evidence_ids':['SYN-1']} for i in range(10)]}

    def test_blank_review_is_zero_not_human_gold(self):
        packet=self.packet();result=validate(packet,copy.deepcopy(packet))
        self.assertEqual(result['reviewed_n'],0)
        self.assertFalse(result['all36_human_reviewed'])

    def test_review_cannot_replace_evidence_or_drop_items(self):
        packet=self.packet();copy_packet=copy.deepcopy(packet)
        copy_packet['rows'][0]['evidence_ids']=['OTHER']
        with self.assertRaises(ValueError):validate(packet,copy_packet)
        with self.assertRaises(ValueError):validate(packet,dict(packet,rows=packet['rows'][:-1]))


if __name__=='__main__':unittest.main()
