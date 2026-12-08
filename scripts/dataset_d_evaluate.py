"""Reuse sealed historical outputs; add only missing Pilot+TW and D arms. NOT acceptance."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.operational_runtime import load_source, make_request
from egis_soc.pds01.semantic_verifier_v1 import HFVerifier, SemanticVerdict, representation
from egis_soc.pds01.semantic_hybrid_v5 import BoundSemantic
from egis_soc.adapted_hybrid_v2 import LocalTrainedSpec, load_candidate
from egis_soc.temporal_grounding_v3 import TemporalGroundedHybrid
from egis_soc.operational_quality import classification
from operational_readiness import private_folder, write_new, file_pins
from operational_component_validation import verify_files
from dataset_v2_full_evaluate import score
from dataset_d_complete import BASE, DATASET
from dataset_d_train import OUTPUT as TRAINED

CASES = BASE / 'dataset-v2-new-development-20261204-01'
HISTORICAL = BASE / 'dataset-v2-full-comparison-20261204-01'
OUTPUT = BASE / 'dataset-d-matched-diagnostic-20261204-01'


def read(path):
    return json.loads(Path(path).read_bytes())


def run():
    import torch
    import psutil
    torch.set_num_threads(8)
    verify_files(CASES)
    verify_files(TRAINED)
    historical_seal = read(HISTORICAL / 'prediction-seal.json')
    if sha((HISTORICAL / 'predictions.json').read_bytes()) != historical_seal['predictions_sha256']:
        raise ValueError('historical_prediction_seal_failed')
    inputs = read(CASES / 'label-free-inputs.json')
    result = read(HISTORICAL / 'predictions.json')
    if [r['pair_id'] for r in inputs] != [r['pair_id'] for r in result]:
        raise ValueError('matched_population_drift')
    # Evidence IDs cannot overlap training; lineage still overlaps and remains exposed.
    train = [json.loads(x) for x in (DATASET / 'pairs.jsonl').read_bytes().splitlines()]
    if {eid for r in train for eid in r['evidence_ids']} & {eid for r in inputs for eid in r['evidence_ids']}:
        raise ValueError('diagnostic_evidence_overlap_with_D')
    out = private_folder(OUTPUT)
    write_new(out / 'inference-plan.json', {'scope': 'EXPOSED150_WEAK_TRAIN_DEVELOPMENT_DIAGNOSTIC_ONLY_NOT_MODEL_SELECTION_OR_ACCEPTANCE',
        'historical_predictions_sha256': historical_seal['predictions_sha256'],
        'case_manifest_sha256': sha((CASES / 'manifest.json').read_bytes()),
        'training_manifest_sha256': sha((TRAINED / 'manifest.json').read_bytes()),
        'reuse_original_pilot_full_semantic_calls': 450, 'new_D_semantic_calls_planned': len(inputs),
        'pilot_temporal_branch_from_saved_logits_no_model_reload': True,
        'no_old60_rerun': True, 'no_hyperparameter_or_threshold_selection': True,
        'candidate_selection': 'KEEP_FROZEN_V5_REGARDLESS_OF_WEAK_SCORES', 'human_references': 0})
    pilot_result = read(BASE / 'modernbert-v2-pilot-20261204-01/result.json')
    pilot_checkpoint = BASE / 'modernbert-v2-pilot-20261204-01' / pilot_result['checkpoint']
    if sha((pilot_checkpoint / 'model.safetensors').read_bytes()) != pilot_result['candidate_weights_sha256']:
        raise ValueError('pilot_changed')
    pilot_spec = LocalTrainedSpec('local-trained-modernbert-v2-pilot', pilot_result['candidate_weights_sha256'], str(pilot_checkpoint), 2048, 'hf')
    pilot_tw = TemporalGroundedHybrid(pilot_spec)
    spec, backend, _ = load_candidate(TRAINED)
    d_tw = TemporalGroundedHybrid(spec)
    cache = {}
    for i, row in enumerate(inputs):
        group = row['source_group']
        if group not in cache:
            cache[group] = load_source(group)
        data = cache[group]
        events = tuple(data.resolve(eid, incident_id=row['incident_id'], tenant_id=row['tenant_id']) for eid in row['evidence_ids'])
        req = make_request(replace(data, events=events), row['pair_id'], row['claim'], tuple(row['evidence_ids']))
        rep = representation(req, 'compact')
        if rep.premise != row['premise']:
            raise ValueError('source_or_representation_drift')
        ids = backend.tokenizer(rep.premise, row['claim'], truncation=False)['input_ids']
        if sha(json_bytes(ids)) != result[i]['token_ids_sha256']:
            raise ValueError('unequal_model_tokens')
        saved = dict(result[i]['arms']['pilot-modernbert']['semantic'])
        # Identity must match the exact historical semantic verdict, not an alias.
        pilot_spec = LocalTrainedSpec(saved['model_id'], saved['revision'], str(pilot_checkpoint), 2048, 'hf')
        pilot_tw = TemporalGroundedHybrid(pilot_spec)
        pilot_decision = pilot_tw.evaluate(req, BoundSemantic(req, rep, SemanticVerdict(**saved)))
        semantic = backend.predict(req, rep)
        decision = d_tw.evaluate(req, BoundSemantic(req, rep, semantic))
        result[i]['arms'].update({
            'pilot-plus-temporal-v3': {'prediction': pilot_decision.semantic_prediction, 'review_required': True, 'decision': pilot_decision.record},
            'expanded-D-budget540': {'prediction': semantic.verdict, 'review_required': True, 'semantic': semantic.record},
            'expanded-D-budget540-plus-temporal-v3': {'prediction': decision.semantic_prediction, 'review_required': True, 'decision': decision.record}})
        if (i + 1) % 25 == 0:
            print(json.dumps({'D_calls_completed': i + 1, 'total': len(inputs)}), flush=True)
    write_new(out / 'predictions.json', result)
    actual_calls = sum(r['arms']['expanded-D-budget540']['semantic']['token_diagnostics'].get('model_called') is True for r in result)
    write_new(out / 'prediction-seal.json', {'predictions_sha256': sha((out / 'predictions.json').read_bytes()),
        'case_manifest_sha256': sha((CASES / 'manifest.json').read_bytes()), 'n': len(result),
        'reference_labels_in_predictions': False, 'new_semantic_calls': actual_calls,
        'peak_worker_wset_bytes': getattr(psutil.Process().memory_info(), 'peak_wset', None),
        'automatic_admission': False})
    # References are opened only after predictions are sealed.
    score(CASES, out, out / 'metrics.json')
    refs = read(CASES / 'cases-with-weak-references.json')
    label_subsets = {}
    for label in ('contradicted', 'insufficient'):
        indices = [i for i, r in enumerate(refs) if r['label'] == label and r['pointer_free']]
        label_subsets[label] = {arm: classification([refs[i]['label'] for i in indices],
            [result[i]['arms'][arm]['prediction'] for i in indices]) for arm in result[0]['arms']}
    write_new(out / 'reference-label-subsets.json', {'scope': 'WEAK_REFERENCE_STRATA_NOT_HUMAN_ACCURACY', 'strata': label_subsets})
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': sha(Path(__file__).read_bytes()),
        'old_historical_artifacts_overwritten': False, 'human_reviewed_gates': 'NA', 'candidate_promoted': False})
    print(json.dumps({'status': 'MATCHED_WEAK_DIAGNOSTIC_ONLY', 'new_semantic_calls': actual_calls, 'arms': list(result[0]['arms'])}), flush=True)


if __name__ == '__main__':
    run()
