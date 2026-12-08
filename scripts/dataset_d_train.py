"""One predeclared C-budget-matched exploratory D run; never Full C retraining."""
from collections import Counter, defaultdict
import gc
import importlib.metadata
import json
from pathlib import Path
import random
import time

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.dataset_d import LABELS
from operational_component_validation import verify_files
from operational_readiness import private_folder, write_new, file_pins
from train_modernbert_v2 import full_fixed_steps
from dataset_d_complete import ROOT, BASE, ADMISSION, DATASET

OUTPUT = BASE / 'modernbert-d-budget540-20261204-01'


def read(path):
    return json.loads(Path(path).read_bytes())


def select_budget(rows):
    # Same class exposure as historical C; no loss/score-guided sample selection.
    targets = {'supported': 216, 'contradicted': 171, 'insufficient': 153}
    buckets = defaultdict(list)
    for row in rows:
        buckets[(row['source_id'], row['claim_type'], row['label'])].append(row)
    for pool in buckets.values():
        pool.sort(key=lambda r: sha(('BUDGET31:' + r['pair_id']).encode()))
    selected, counts = [], Counter()
    while any(counts[k] < targets[k] for k in targets):
        progress = False
        for key in sorted(buckets):
            if buckets[key] and counts[key[2]] < targets[key[2]]:
                selected.append(buckets[key].pop(0))
                counts[key[2]] += 1
                progress = True
        if not progress:
            raise ValueError('not_enough_new_D_examples_for_matched_class_budget')
    return selected


def run():
    verify_files(ADMISSION)
    manifest = verify_files(DATASET)
    tm = read(DATASET / 'train-manifest.json')
    qa = read(DATASET / 'quality-review.json')
    authority = read(ADMISSION / 'owner-decision.json')
    if (tm['scope'] != 'AUTHORIZED_DEVELOPMENT_DATASET_D1' or tm['partition'] != 'train'
            or tm['evaluation_gold'] is not False or authority['training']['fixed_schedule_exploratory_without_validation'] is not True
            or tm['actual_owner_protocol_decision_sha256'] != sha((ADMISSION / 'owner-decision.json').read_bytes())
            or not qa['eligible_for_fixed_schedule_exploratory_training'] or qa['errors']
            or qa['single_label_templates'] or qa['excluded_historical_and_review_evidence_overlap']):
        raise PermissionError('D_authority_source_quality_gate_failed')
    for name, expected in [('scripts/dataset_d_complete.py', manifest['source_sha256']), ('src/egis_soc/dataset_d.py', manifest['primitive_sha256'])]:
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('dataset_producer_changed_since_generation')
    rows = [json.loads(x) for x in (DATASET / 'pairs.jsonl').read_bytes().splitlines()]
    for r in rows:
        if (r['partition'] != 'train' or r['parent_partition'] != 'train' or r['evaluation_gold'] is not False
                or r['annotation_source'] != 'RULE_DERIVED' or r['lineage_component'] != 'DEVELOPMENT_UNRESOLVED_ALL'
                or r['review_status'] != 'AUTHORIZED_TRAINING_INPUT'):
            raise ValueError('D_role_or_annotation_provenance_failed')
    selected = select_budget(rows)
    cfg = read(ROOT / 'configs/modernbert-v2-full-fixed-20261204.json')
    cfg.update(mode='D_BUDGET_MATCHED_FIXED_EXPLORATORY_NO_VALIDATION',
        candidate_model_id='local-trained-modernbert-d-budget540-20261204-01',
        schedule_authority_sha256=sha((ADMISSION / 'owner-decision.json').read_bytes()),
        data_selection='SOURCE_FAMILY_LABEL_ROUND_ROBIN_MATCHED_C_216S_171C_153I',
        training_population_available=len(rows), samples_budget=540,
        unused_D_rows_role='TRAIN_ONLY_UNUSED_THIS_BUDGET_NOT_VALIDATION')
    model_path = Path(cfg['model_path'])
    for name, expected in cfg['initial_file_sha256'].items():
        if sha((model_path / name).read_bytes()) != expected:
            raise ValueError('original_pinned_model_or_tokenizer_changed')
    import torch
    from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer
    torch.set_num_threads(8)
    torch.manual_seed(31)
    random.seed(31)
    torch.use_deterministic_algorithms(True)
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True, trust_remote_code=False)
    encoded = []
    for r in selected:
        features = tokenizer(r['premise'], r['claim'], truncation=False, return_tensors='pt')
        if features['input_ids'].shape[1] > 2048:
            raise ValueError('no_truncation_or_postselection_sample_drop')
        encoded.append((features, {'supported': 0, 'insufficient': 1, 'contradicted': 2}[r['label']]))
    out = private_folder(OUTPUT)
    write_new(out / 'configuration.json', cfg)
    write_new(out / 'budget-selection.json', {'pair_ids': [r['pair_id'] for r in selected],
        'samples': len(selected), 'class_counts': dict(Counter(r['label'] for r in selected)),
        'source_counts': dict(Counter(r['source_id'] for r in selected)),
        'family_counts': dict(Counter(r['claim_type'] for r in selected)),
        'total_tokens': sum(r['input_tokens'] for r in selected),
        'expected_optimizer_steps': 68, 'class_counts_samples_steps_LR_seed_accumulation_match_C': True,
        'token_exposure_equal_to_C': False, 'scope': 'DATA_MIX_AND_DIVERSITY_COMPARISON_NOT_ISOLATED_EXTRA_TRAINING_VOLUME',
        'selection_before_losses_or_new_inference': True})
    write_new(out / 'lock.json', {'configuration': cfg,
        'owner_authority_sha256': sha((ADMISSION / 'owner-decision.json').read_bytes()),
        'dataset_manifest_sha256': sha((DATASET / 'manifest.json').read_bytes()),
        'quality_sha256': sha((DATASET / 'quality-review.json').read_bytes()),
        'runner_sha256': sha(Path(__file__).read_bytes()),
        'reused_full_loop_sha256': sha((ROOT / 'scripts/train_modernbert_v2.py').read_bytes()),
        'dependencies': {n: importlib.metadata.version(n) for n in ('torch', 'transformers', 'safetensors')},
        'device': 'cpu', 'automatic_admission': False, 'human_validation': None,
        'hyperparameter_search': False, 'early_stopping': False, 'promotion': False})
    # Persist exact producer snapshots before any gradients or losses.
    snapshot = out / 'source'
    snapshot.mkdir()
    for name in ('scripts/dataset_d_train.py', 'scripts/dataset_d_complete.py', 'src/egis_soc/dataset_d.py'):
        target = snapshot / Path(name).name
        with target.open('xb') as stream:
            stream.write((ROOT / name).read_bytes())
    config = AutoConfig.from_pretrained(model_path, local_files_only=True, trust_remote_code=False)
    if config.max_position_embeddings != 2048 or {int(k): v.lower() for k, v in config.id2label.items()} != {0: 'entailment', 1: 'neutral', 2: 'contradiction'}:
        raise ValueError('native_context_or_label_mapping_changed')
    config.reference_compile = False
    started = time.perf_counter()
    model = AutoModelForSequenceClassification.from_pretrained(model_path, config=config,
        local_files_only=True, trust_remote_code=False, use_safetensors=True, dtype=torch.float32, attn_implementation='eager').to('cpu')
    model.gradient_checkpointing_enable()
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg['learning_rate'], weight_decay=cfg['weight_decay'],
        betas=tuple(cfg['adam_betas']), eps=cfg['adam_epsilon'])
    full_fixed_steps(model, tokenizer, optimizer, encoded, selected, cfg, out, 'cpu')
    for name, expected in cfg['initial_file_sha256'].items():
        if sha((model_path / name).read_bytes()) != expected:
            raise ValueError('original_source_changed_after_training')
    write_new(out / 'frozen-initial-weights-verification.json', {'unchanged': True, 'weights_sha256': {'model.safetensors': cfg['initial_file_sha256']['model.safetensors']}})
    import psutil
    write_new(out / 'completion.json', {'samples_processed': len(selected), 'available_D_pairs': len(rows),
        'unused_train_only_pairs': len(rows) - len(selected), 'full_D_epoch_claimed': False,
        'seconds_model_init_training_save_reload': time.perf_counter() - started,
        'peak_wset_bytes': getattr(psutil.Process().memory_info(), 'peak_wset', None),
        'quality': 'EXPLORATORY_WEAK_LABELS_NOT_HUMAN_VALIDATED', 'automatic_admission': False})
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'model_promoted': False})
    print(json.dumps(read(out / 'completion.json')), flush=True)


if __name__ == '__main__':
    run()
