"""Consolidate and verify the existing V5 lock; never change the candidate.

All inputs are archived development artifacts. No new inference, labels, source
acquisition, calibration or approval is performed. Output is exclusive-create.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
P3_LOCK = 'cad72b639398c67439b14cfecbc837272440964965329ce1e5fa67864b76d8b2'
V5_LOCK = '95fb8cc57d63fac6ca43acdd382937c6f2799c58152d87926e554f79be3fe3cd'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while block := stream.read(4 * 1024 * 1024):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        stream.write('\n')


def verify(lock, root=ROOT, *, models=True):
    for name, expected in lock['source_sha256'].items():
        path = root / name
        if (not path.resolve().is_relative_to(root.resolve())
                or any(p.is_symlink() or p.is_junction() for p in (path, *path.parents))
                or sha(path) != expected):
            raise ValueError('candidate_source_drift:' + name)
    for name, expected in lock['historical_artifact_sha256'].items():
        if sha(root / name) != expected:
            raise ValueError('historical_artifact_drift:' + name)
    for name, info in lock['archive_manifests'].items():
        folder = Path(info['path'])
        if sha(folder / 'manifest.json') != info['sha256']:
            raise ValueError('archive_manifest_drift:' + name)
        for filename, expected in read(folder / 'manifest.json')['files_sha256'].items():
            if not (folder / filename).resolve().is_relative_to(folder.resolve()):
                raise ValueError('archive_path_escape')
            if sha(folder / filename) != expected:
                raise ValueError('archive_content_drift:' + name + '/' + filename)
    if models:
        for model in lock['models'].values():
            folder = Path(model['path'])
            if any(p.is_symlink() or p.is_junction() for p in (folder, *folder.parents)):
                raise ValueError('linked_model_snapshot')
            for filename, expected in model['file_sha256'].items():
                if sha(folder / filename) != expected:
                    raise ValueError('model_tokenizer_drift:' + filename)
    return True


def consolidate():
    p3_path = PRIVATE / 'phase3-run-20261203-01/lock.json'
    v5_path = PRIVATE / 'v5-seh-run-20261203-01/lock.json'
    if sha(p3_path) != P3_LOCK or sha(v5_path) != V5_LOCK:
        raise ValueError('original_lock_drift')
    p3, v5 = read(p3_path), read(v5_path)
    sources = {}
    for pins in (p3['source_sha256'], p3['frozen_dependency_sha256'], v5['source_sha256']):
        for name, digest in pins.items():
            if name in sources and sources[name] != digest:
                raise ValueError('inconsistent_archived_source_pin')
            sources[name] = digest
    # Bind the historical metric implementation, not a newly improved definition.
    for name in ('scripts/nca_benchmark_v1.py', 'scripts/pds01_development_experiment.py',
                 'scripts/phase3_benchmark.py', 'scripts/v5_seh_replay.py'):
        sources.setdefault(name, sha(ROOT / name))
    modern = p3['model_specs']['modernbert']
    models = {
        'modernbert': dict(model_id=modern['model_id'], revision=modern['revision'],
            path=modern['path'], context_cap=2048,
            file_sha256={n: i['sha256'] for n, i in modern['files'].items()},
            tokenizer_configuration=read(Path(modern['path']) / 'tokenizer_config.json'),
            id2label=modern['id2label']),
        'historical_current': dict(model_id='cross-encoder/nli-distilroberta-base',
            revision='b14d131f9d32668a5e6a982729b57ff6ed5dfcbd', path=p3['baseline_path'],
            context_cap=512, file_sha256=p3['baseline_model_tokenizer_sha256']),
    }
    historical = read(ROOT / 'experiments/phase3_validation_20261203.json')
    artifacts = {n: h for n, h in historical['source_report_output_context_sha256'].items()
                 if not n.startswith('docs/context/')}
    archives = {}
    for name, folder in [('dataset', PRIVATE / 'phase3-fresh-20261203-01'),
                         ('run', PRIVATE / 'phase3-run-20261203-01'),
                         ('v5_replay', PRIVATE / 'v5-seh-run-20261203-01')]:
        archives[name] = dict(path=str(folder), sha256=historical['archives'][name]['manifest_sha256'])
    for name in ('current', 'deberta', 'modernbert', 'qwen', 'rules'):
        archives[name] = dict(path=str(PRIVATE / 'phase3-run-20261203-01' / name),
                              sha256=historical['archives'][name]['manifest_sha256'])
    lock = dict(schema='FROZEN_V5_SEH_PHASE4_LOCK_1', observed_utc=datetime.now(timezone.utc).isoformat(),
        candidate='V5-SEH-development-1', status='FROZEN_REVIEW_ONLY_NOT_VALIDATED',
        original_locks_sha256={'phase3': P3_LOCK, 'v5': V5_LOCK}, source_sha256=sources,
        historical_artifact_sha256=artifacts, archive_manifests=archives, models=models,
        fusion_configuration=v5['config'], runtime_configuration=p3['config'],
        representation_contract=dict(mode='compact', premise_first=True,
            visible='ALL_EVENT_DATA_AND_timestamp_utc_host_provider_channel_event_id',
            provenance='EXACT_IDS_SOURCE_REF_RAW_SHA256_SIDECAR_NOT_HF_PREMISE',
            hypothesis='WHOLE_ORIGINAL_CLAIM', truncation='only_first_GUARDED_ABSTENTION',
            context_cap=2048, source='src/egis_soc/pds01/semantic_verifier_v1.py'),
        metric_contract=dict(labels=['supported', 'contradicted', 'insufficient'],
            macro_f1='UNWEIGHTED_THREE_CLASS_MEAN', false_support='PRED_S_AND_REF_NOT_S / REF_NOT_S',
            false_contradiction='PRED_C_AND_REF_NOT_C / REF_NOT_C',
            abstention='SEPARATE_FLAG_NOT_A_FOURTH_CLASS;RETAIN_IN_FULL_DENOMINATOR',
            missing_outputs='ABORT_COMPLETED_TABLE_RETAIN_PARTIAL_ARCHIVE',
            source='scripts/v5_seh_replay.py'),
        review_policy=dict(mandatory_review=True, automatic_admission=False,
                           confidence='UNCALIBRATED', calibrator=None),
        prohibition='NO_POST_EVALUATION_EDITS;NO_B_DEVELOPMENT_CALIBRATION;NO_HISTORICAL_RELABELING')
    verify(lock)
    return lock


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if bool(args.output) == bool(args.verify):
        parser.error('choose --output NEW_LOCK or --verify EXISTING_LOCK')
    if args.output:
        value = consolidate()
        write_new(args.output, value)
    else:
        value = read(args.verify)
        verify(value)
    print(json.dumps(dict(candidate=value['candidate'], verified=True,
                         source_pins=len(value['source_sha256']), automatic_admission=False)))
