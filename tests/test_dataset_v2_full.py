"""Full schedule authority tests use synthetic temporary control records only."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts.train_modernbert_v2 import check_fixed_schedule,sha


class FullScheduleTests(unittest.TestCase):
    def test_fixed_schedule_is_explicit_bound_and_not_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);train=root/'train.json';train.write_text('{}')
            review=root/'review.json';review.write_text(json.dumps({'eligible_for_fixed_schedule_exploratory_training':True,
                'errors':[],'training_manifest_sha256':sha(train)}))
            authority=root/'authority.json'
            record={'status':'ACTUAL_OWNER_TASK_AUTHORITY','full_fixed_schedule_exploratory':True,
                'training_manifest_sha256':sha(train),'quality_review_path':str(review),'quality_review_sha256':sha(review),
                'hyperparameter_search':False,'early_stopping_or_checkpoint_selection':False}
            authority.write_text(json.dumps(record))
            with patch('scripts.train_modernbert_v2.check_exploratory',return_value=([{'synthetic_test_only':True}],[],{})):
                rows,val,proof=check_fixed_schedule(train,authority,sha(authority))
                self.assertEqual(val,[])
                self.assertEqual(proof['human_QA_new'],0)
                self.assertIn('FULL_FIXED_SCHEDULE',proof['mode'])
                with self.assertRaises(PermissionError):check_fixed_schedule(train,authority,'0'*64)
                record['hyperparameter_search']=True;authority.write_text(json.dumps(record))
                with self.assertRaises(PermissionError):check_fixed_schedule(train,authority,sha(authority))
