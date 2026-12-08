"""Safety/dispatch contracts with fake models; NOT evaluation references."""
import copy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from nca_benchmark_v1 import event
from test_evidence_nli_compact_v1 import Backend
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, SemanticVerdict
import phase4_ood_adapter as adapter
from phase4_candidate_lock import sha, verify, write_new


class FakeSemantic:
    spec = ModelSpec('tasksource/ModernBERT-base-nli',
        'de4ab7e77845098b7fab7f6ab9d370ddff27b19c', 'TEST_NO_WEIGHTS', 2048)

    def predict(self, request, rep):
        return SemanticVerdict('supported', 'supported', .8, False, True,
            'SYNTHETIC_CONTRACT_ONLY', self.spec.model_id, self.spec.revision, 1,
            {'model_called': True, 'truncated': False},
            {'supported': .8, 'contradicted': .1, 'insufficient': .1})


class AdapterTests(unittest.TestCase):
    def cohort(self):
        e = event('PHASE4-SYNTHETIC-CONTRACT', Image='fixture.exe')
        e['raw_sha256'] = 'a' * 64
        return dict(collection='SYNTHETIC_CONTRACT_NOT_REAL_OOD', events=[e], claims=[dict(
            pair_id='CONTRACT-1', incident_id=e['incident_id'], tenant_id=e['tenant_id'],
            component='SYNTHETIC_ONLY', claim='A process was observed.', evidence_ids=[e['evidence_id']],
            pointer_bearing=False, categories=['natural_language_semantic'])])

    def predictions(self):
        return adapter.predict_requests(adapter.canonical_requests(self.cohort(), 'b' * 64),
                                        Backend(), FakeSemantic())

    def test_all_arms_with_frozen_review_only_v5(self):
        rows = self.predictions()
        self.assertEqual(set(rows[0]['arms']), set(adapter.ARMS))
        for name in adapter.ABLATIONS:
            self.assertTrue(rows[0]['arms'][name]['review_required'])
            self.assertFalse(rows[0]['arms'][name]['automatic_admissible'])
        self.assertNotIn('label', rows[0])
        self.assertIsNone(rows[0]['arms']['V4_AAH']['abstained'])

    def test_original_v3_dispatch_not_remediated_substitute(self):
        with patch.object(adapter.SyntheticV3Verifier, 'compare', autospec=True,
                          wraps=None) as compare:
            compare.side_effect = RuntimeError('ORIGINAL_V3_REACHED')
            with self.assertRaisesRegex(RuntimeError, 'ORIGINAL_V3_REACHED'):
                self.predictions()
            compare.assert_called_once()

    def test_historical_uninstrumented_abstention_is_unknown(self):
        rows = self.predictions()
        refs = dict(provenance='INDEPENDENT_HUMAN', labels={'CONTRACT-1': 'insufficient'})
        scores = adapter.score_predictions(rows, refs, 'CONFIRMATORY_RQ3')
        for arm in ('V2', 'V3_original'):
            self.assertIsNone(rows[0]['arms'][arm]['abstained'])
            self.assertIsNone(scores[arm]['abstention_n'])
            self.assertIsNone(scores[arm]['nonabstained_coverage'])

    def test_citation_trace_is_not_factual_rule_applicability(self):
        rows = self.predictions()
        self.assertIsNone(rows[0]['arms']['V2']['rule_applicable'])
        self.assertFalse(rows[0]['arms']['V3_original']['rule_applicable'])
        refs = dict(provenance='INDEPENDENT_HUMAN', labels={'CONTRACT-1': 'insufficient'})
        scores = adapter.score_predictions(rows, refs, 'CONFIRMATORY_RQ3')
        self.assertIsNone(scores['V2']['rule_applicability_rate'])
        self.assertIsNone(scores['V2']['rule_applicability_n'])
        self.assertEqual(scores['V3_original']['rule_applicability_rate'], 0.)

    def test_cross_tenant_is_rejected(self):
        cohort = self.cohort()
        cohort['claims'][0]['tenant_id'] = 'FOREIGN'
        with self.assertRaises(ValueError):
            adapter.canonical_requests(cohort, 'b' * 64)

    def test_nested_label_leakage_is_rejected(self):
        cohort = self.cohort()
        cohort['events'][0]['event_data']['nested'] = {'gold_label': 'supported'}
        with self.assertRaisesRegex(ValueError, 'reference_leakage'):
            adapter.canonical_requests(cohort, 'b' * 64)

    def test_duplicate_ids_are_rejected(self):
        cohort = self.cohort()
        cohort['claims'].append(copy.deepcopy(cohort['claims'][0]))
        with self.assertRaisesRegex(ValueError, 'duplicate_pair_id'):
            adapter.canonical_requests(cohort, 'b' * 64)

    def test_changed_selected_model_rejected_before_inference(self):
        model = FakeSemantic()
        model.spec = replace(model.spec, context_cap=512)
        with self.assertRaisesRegex(ValueError, 'frozen_selected_spec_required'):
            adapter.predict_requests(adapter.canonical_requests(self.cohort(), 'b' * 64), Backend(), model)

    def test_reference_denominator_cannot_shrink(self):
        with self.assertRaisesRegex(ValueError, 'denominator'):
            adapter.score_predictions(self.predictions(), dict(provenance='INDEPENDENT_HUMAN', labels={}),
                                      'CONFIRMATORY_RQ3')

    def test_owner_labels_cannot_be_promoted_to_independent_gold(self):
        with self.assertRaisesRegex(ValueError, 'provenance'):
            adapter.score_predictions(self.predictions(), dict(provenance='OWNER_REVIEWED_EXPLORATORY',
                labels={'CONTRACT-1': 'supported'}), 'CONFIRMATORY_RQ3')

    def test_false_contradiction_denominator_and_abstention_separate(self):
        rows = self.predictions()
        rows[0]['arms']['V5_SEH']['prediction'] = 'contradicted'
        scores = adapter.score_predictions(rows, dict(provenance='INDEPENDENT_HUMAN',
            labels={'CONTRACT-1': 'insufficient'}), 'CONFIRMATORY_RQ3')
        self.assertEqual(scores['V5_SEH']['false_contradiction_n'], 1)
        self.assertEqual(scores['V5_SEH']['false_contradiction_denominator'], 1)
        self.assertEqual(scores['V5_SEH']['automatic_coverage'], 0.)
        self.assertIsNone(scores['Rule_only']['abstention_n'])

    def test_missing_authority_blocks_before_population_or_models(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'SYNTHETIC_UNAPPROVED.json'
            write_new(path, dict(route='CONFIRMATORY_RQ3', gates={},
                                 population_path='DOES_NOT_EXIST_MUST_NOT_OPEN'))
            with patch.object(adapter, 'HFVerifier', side_effect=AssertionError('MODEL_CALLED')):
                with self.assertRaisesRegex(PermissionError, 'missing_gate'):
                    adapter.execute_authorized(path, sha(path), Path(folder) / 'output')

    def test_new_adapter_cannot_use_only_historical_method_lock(self):
        packet = dict(method_path='UNOPENED', method_sha256='a' * 64)
        with patch.object(adapter.historical, 'check_authority', return_value=packet), \
             patch.object(adapter.historical, 'read_pinned', return_value=dict(source_sha256={})):
            with self.assertRaisesRegex(PermissionError, 'adapter_not_method_locked'):
                adapter.check_authority(Path('TEST'), 'a' * 64)

    def test_source_drift_and_create_only_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'TEST_SOURCE'
            path.write_text('original')
            lock = dict(source_sha256={'TEST_SOURCE': sha(path)}, historical_artifact_sha256={},
                        archive_manifests={}, models={})
            verify(lock, root)
            path.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'source_drift'):
                verify(lock, root)
            output = root / 'TEST_OUTPUT.json'
            write_new(output, {})
            with self.assertRaises(FileExistsError):
                write_new(output, {})

    def test_both_prediction_files_sealed_before_any_reference_open(self):
        # Everything below is a SYNTHETIC engineering fixture. Mock approvals
        # must never be serialized as real decisions or research observations.
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder)
            output = parent / 'SYNTHETIC_TEST_OUTPUT'
            cohorts = {env: self.cohort() for env in ('A', 'B')}
            environments = {}
            for env, cohort in cohorts.items():
                cohort['collection'] += env
                cohort['claims'][0]['component'] += env
                environments[env] = dict(collection=cohort['collection'],
                    components=[cohort['claims'][0]['component']], construction_sha256='c'*64,
                    inputs_path=env+'-INPUT', inputs_sha256='d'*64,
                    references_path=env+'-REFS', references_sha256='e'*64)
            packet = dict(population_path='POPULATION', population_sha256='b'*64,
                execution_root=str(parent), route='CONFIRMATORY_RQ3', method_sha256='f'*64,
                candidate_lock_sha256='a'*64)
            candidate = dict(models={'historical_current': {}, 'modernbert': dict(
                model_id=FakeSemantic.spec.model_id, revision=FakeSemantic.spec.revision, path='TEST')})
            reference_opens = []
            def pinned(path, digest):
                if path == 'POPULATION':
                    return dict(environments=environments)
                if path.endswith('-INPUT'):
                    return cohorts[path[0]]
                self.assertTrue((output/'prediction-seal.json').exists())
                seal = json.loads((output/'prediction-seal.json').read_text())
                for env in ('A', 'B'):
                    self.assertEqual(sha(output/(env+'-predictions.json')), seal['files_sha256'][env])
                reference_opens.append(path)
                return dict(provenance='INDEPENDENT_HUMAN', labels={'CONTRACT-1':'insufficient'})
            with patch.object(adapter, 'check_authority', return_value=(packet, candidate)), \
                 patch.object(adapter.historical, 'read_pinned', side_effect=pinned), \
                 patch.object(adapter.historical, 'restricted_acl'), \
                 patch.object(adapter, 'verify'), \
                 patch.object(adapter, 'PinnedHistoricalBackend', return_value=Backend()), \
                 patch.object(adapter, 'HFVerifier', return_value=FakeSemantic()):
                adapter.execute_authorized(parent/'TEST_AUTHORITY', 'a'*64, output)
            self.assertEqual(reference_opens, ['A-REFS', 'B-REFS'])
            self.assertTrue((output/'manifest.json').exists())


if __name__ == '__main__':
    unittest.main()
