"""Synthetic control-plane tests; no human record, data download or optimizer."""
import json
from pathlib import Path
import tempfile
import unittest

from scripts.dataset_v2_ingest import xml_records
from scripts.train_modernbert_v2 import check_exploratory,sha


class ExecutionTests(unittest.TestCase):
    def test_local_candidate_identity_does_not_relax_original_hub_spec(self):
        from egis_soc.pds01.semantic_verifier_v1 import ModelSpec
        from egis_soc.adapted_hybrid_v2 import LocalTrainedSpec,AdaptedHybridCandidate
        with self.assertRaises(ValueError):
            ModelSpec('tasksource/ModernBERT-base-nli','a'*64,'unused',2048)
        spec=LocalTrainedSpec('local-trained-modernbert-test','a'*64,'unused',2048)
        self.assertEqual(spec.revision_kind,'SHA256_LOCAL_TRAINED_WEIGHTS_NOT_HF_HUB_REVISION')
        self.assertFalse(AdaptedHybridCandidate(spec).automatic_admission)
        with self.assertRaises(ValueError):
            LocalTrainedSpec('tasksource/ModernBERT-base-nli','a'*64,'unused',2048)

    def test_multiline_framing_preserves_exact_byte_slices(self):
        raw=b'\n<Event>\n<EventData>first\nsecond</EventData>\n</Event>\n<Event>two</Event>\n'
        records=list(xml_records(raw))
        self.assertEqual(len(records),2)
        self.assertEqual(records[0][2],b'<Event>\n<EventData>first\nsecond</EventData>\n</Event>')
        for _,offset,record,complete in records:
            self.assertTrue(complete)
            self.assertEqual(raw[offset:offset+len(record)],record)

    def test_incomplete_frame_is_not_silently_accepted(self):
        rows=list(xml_records(b'<Event>incomplete'))
        self.assertEqual(len(rows),1)
        self.assertFalse(rows[0][3])

    def test_exploratory_requires_explicit_bound_owner_pilot_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            decision=root/'decision.json'
            decision.write_text(json.dumps({'status':'OWNER_APPROVED_PROSPECTIVE','training':{'exploratory_pilot_without_independent_validation':False}}))
            rows=[{'pair_id':'TEST-'+label,'partition':'train','parent_partition':'train',
                'source_parent_partition':'train_designated_grouped','lineage_component':'PDS01_ALL',
                'label':label,'annotation_source':'RULE_DERIVED','review_status':'AUTHORIZED_TRAINING_INPUT',
                'source_manifest_sha256':'a'*64,'premise':'SYNTHETIC TEST ONLY','claim':'test',
                'evaluation_gold':False,'evidence_ids':['TEST-EV-'+label]} for label in ('supported','contradicted','insufficient')]
            pairs=root/'pairs.jsonl';pairs.write_text('\n'.join(json.dumps(r) for r in rows))
            manifest={'scope':'AUTHORIZED_DEVELOPMENT_TRAINING_V2','partition':'train','evaluation_gold':False,
                'source_admission_evidence_sha256':'a'*64,'actual_owner_protocol_decision_sha256':sha(decision),
                'actual_owner_decision_path':str(decision),'representation':'frozen_compact_v1',
                'pairs_file':'pairs.jsonl','pairs_sha256':sha(pairs),'mode':'EXPLORATORY_TRAIN_ONLY_NO_VALIDATION'}
            path=root/'train.json';path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(PermissionError,'exploratory_authorization'):
                check_exploratory(path)
