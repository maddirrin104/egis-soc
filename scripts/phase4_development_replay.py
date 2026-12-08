"""Actual frozen adapter integration replay on ONLY the exposed Phase3-48.

Not fresh validation, calibration, independent A, OOD or a fair semantic primary.
No arbitrary dataset option: this entry point cannot admit reserved B inputs.
Inference seals label-free predictions before the separate retrospective score.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from phase4_candidate_lock import ROOT, PRIVATE, read, sha, verify, write_new
from phase4_ood_adapter import (ARMS, PinnedHistoricalBackend, classification_metrics,
                               historical, no_labels, predict_requests)
from phase3_benchmark import Memory
from v4_phase2_research import make_request
from v4_research import private_new
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events, plain
from egis_soc.pds01.semantic_verifier_v1 import HFVerifier, ModelSpec, representation

SCOPE = 'EXPOSED_PHASE3_48_DEVELOPMENT_ADAPTER_INTEGRATION_REPLAY_NOT_GOLD'
DATASET = PRIVATE / 'phase3-fresh-20261203-01'
LOCK = ROOT / 'experiments/phase4_v5_candidate_lock_20261203.json'
SOURCES = ('scripts/phase4_development_replay.py', 'scripts/phase4_ood_adapter.py',
           'scripts/phase4_candidate_lock.py', 'tests/test_phase4_development_replay.py',
           'tests/test_phase4_ood_adapter.py')


def digest_text(value):
    return hashlib.sha256(value.encode()).hexdigest()


def check_development_custody():
    # Development child legitimately inherits its protected PDS root. This is
    # NOT a relaxation of the separately protected/sealed OOD execution gate.
    historical.restricted_acl(PRIVATE.parent)
    script = r'''
$ErrorActionPreference='Stop'
$cursor=Get-Item -LiteralPath $env:EGIS_DEVELOPMENT_PARENT
while ($null -ne $cursor) {
  if ($cursor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked development path' }
  $cursor=$cursor.Parent
}
$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$allowed=@($sid,'S-1-5-18','S-1-5-32-544')
foreach ($rule in (Get-Acl -LiteralPath $env:EGIS_DEVELOPMENT_PARENT).Access) {
  $principal=$rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
  if ($rule.AccessControlType -eq 'Allow' -and $principal -notin $allowed) { throw 'Broad development ACL' }
}
'''
    subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script],
        env={**os.environ, 'EGIS_DEVELOPMENT_PARENT': str(PRIVATE)},
        check=True, capture_output=True)


def prepare_requests(inputs):
    """Validate ALL accepted development bindings before any inference."""
    no_labels(inputs)
    requests, audits, seen, loaded = [], [], set(), {}
    for row in inputs:
        pid = row['pair_id']
        if pid in seen:
            raise ValueError('duplicate_pair_id')
        seen.add(pid)
        request = make_request(PRIVATE.parent,
                               dict(row, parent_record_ids=row['evidence_ids']), loaded)
        events = checked_events(request)
        if plain(events) != row['events']:
            raise ValueError('accepted_source_binding_drift')
        reps = {mode: representation(request, mode) for mode in ('original', 'compact')}
        if any(digest_text(rep.premise) != row['representation_sha256'][mode]
               for mode, rep in reps.items()):
            raise ValueError('historical_representation_drift')
        # Mechanical visibility only; no human sufficiency certificate inferred.
        compact = reps['compact'].premise
        pointers = any(e['evidence_id'] in request.pair.claim or
                       e['source_ref'] in request.pair.claim for e in events)
        audits.append(dict(pair_id=pid, kind=row['kind'], stratum=row['stratum'],
            pointer_bearing=pointers, evidence_n=len(events),
            compact_sha256=digest_text(compact),
            original_sha256=digest_text(reps['original'].premise),
            binding_identifiers_visible_in_compact=all(
                e['evidence_id'] in compact and e['source_ref'] in compact for e in events),
            semantic_and_v5_share_representation=True,
            rules_receive_exact_provenance_sidecar=True,
            source_reviewed_semantic_matching=False))
        requests.append(request)
    if not requests:
        raise ValueError('empty_population')
    return requests, audits


def checked_run(folder):
    folder = Path(folder)
    if (folder.parent.resolve() != PRIVATE.resolve() or
            any(p.is_symlink() or p.is_junction() for p in (folder, *folder.parents))):
        raise ValueError('private_development_archive_required')
    lock = read(folder / 'lock.json')
    if lock['scope'] != SCOPE or lock['dataset'] != str(DATASET):
        raise ValueError('exposed_development_only')
    if sha(LOCK) != lock['candidate_lock_sha256']:
        raise ValueError('candidate_lock_drift')
    verify(read(LOCK))
    for name, expected in lock['source_sha256'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('replay_source_drift:' + name)
    for name, expected in lock['dataset_sha256'].items():
        if sha(DATASET / name) != expected:
            raise ValueError('exposed_dataset_drift:' + name)
    return lock


def infer(output):
    import torch
    torch.set_num_threads(8)
    candidate = read(LOCK)
    verify(candidate)
    check_development_custody()
    manifest = read(DATASET / 'manifest.json')
    if manifest['scope'] != 'PHASE3_AUTHORIZED_A_METHOD_SELECTION_DEVELOPMENT_NOT_GOLD':
        raise ValueError('exposed_development_only')
    for name, expected in manifest['files_sha256'].items():
        if sha(DATASET / name) != expected:
            raise ValueError('exposed_dataset_drift')
    requests, audits = prepare_requests(read(DATASET / 'inputs.json'))
    private_new(PRIVATE.parent, output)
    write_new(output / 'lock.json', dict(scope=SCOPE, observed_utc=datetime.now(timezone.utc).isoformat(),
        dataset=str(DATASET), candidate_lock_sha256=sha(LOCK),
        source_sha256={name: sha(ROOT / name) for name in SOURCES},
        dataset_sha256=dict(manifest['files_sha256'], **{'manifest.json': sha(DATASET / 'manifest.json')}),
        n=len(requests), threads=8, fresh_population=False, independent_validation=False,
        thresholds='UNCHANGED', automatic_admission=False,
        information_access='SAME_SCOPED_RECORDS_BUT_RULE_SIDECAR_NOT_MODEL_VISIBLE'))
    write_new(output / 'visibility-audit.json', audits)
    memory = Memory().start()
    started = time.perf_counter_ns()
    try:
        baseline = PinnedHistoricalBackend(candidate['models']['historical_current'])
        model = candidate['models']['modernbert']
        semantic = HFVerifier(ModelSpec(model['model_id'], model['revision'], model['path'], 2048))
        load_ns = time.perf_counter_ns() - started
        predictions = []
        for index, request in enumerate(requests, 1):
            predictions.extend(predict_requests([request], baseline, semantic))
            write_new(output / f'pair-{index:03d}.json', predictions[-1])
            if index % 12 == 0:
                print(f'INFERRED {index}/{len(requests)} label-free development cases', flush=True)
        write_new(output / 'predictions.json', predictions)
    finally:
        peak = memory.finish()
    checked_run(output)
    write_new(output / 'prediction-seal.json', dict(scope=SCOPE,
        files_sha256={p.name: sha(p) for p in output.iterdir()},
        sealed_utc=datetime.now(timezone.utc).isoformat(), references_opened=False,
        semantic_model_calls=sum(r['arms']['ModernBERT_semantic_only']['token_diagnostics']['model_called']
                                 for r in predictions),
        baseline_requests=len(requests), model_load_ns=load_ns,
        elapsed_ns=time.perf_counter_ns() - started, sampled_process_tree_rss_peak_bytes=peak,
        timing_scope='SHARED_SERVICE_NOT_ISOLATED_PER_ARM'))
    print('SEALED', len(predictions), 'predictions; no reference labels opened', flush=True)


def sealed_predictions(folder):
    checked_run(folder)
    seal = read(folder / 'prediction-seal.json')
    for name, expected in seal['files_sha256'].items():
        if sha(folder / name) != expected:
            raise ValueError('prediction_seal_drift')
    rows = read(folder / 'predictions.json')
    ids = [r['pair_id'] for r in rows]
    inputs = read(DATASET / 'inputs.json')
    if ids != [r['pair_id'] for r in inputs] or len(set(ids)) != len(ids):
        raise ValueError('prediction_denominator_drift')
    return rows, seal


def score(folder, public):
    rows, seal = sealed_predictions(folder)  # Must precede opening any references.
    cases = read(DATASET / 'cases.json')
    refs = {row['pair_id']: row['reference'] for row in cases}
    scores = classification_metrics(rows, refs)
    audits = read(folder / 'visibility-audit.json')
    pointer = {r['pair_id']: r['pointer_bearing'] for r in audits}
    strata = {}
    for name, flag in (('pointer_bearing', True), ('pointer_free', False)):
        subset = [r for r in rows if pointer[r['pair_id']] == flag]
        strata[name] = dict(n=len(subset), metrics=classification_metrics(
            subset, {r['pair_id']: refs[r['pair_id']] for r in subset}) if subset else None)
    # Retrospective comparison only, after replay predictions are sealed.
    old_modern = [read(PRIVATE / 'phase3-run-20261203-01/modernbert' / f'pair-{i:03d}.json')
                  for i in range(1, len(rows) + 1)]
    old_v5 = [read(PRIVATE / 'v5-seh-run-20261203-01' / f'pair-{i:03d}.json')
              for i in range(1, len(rows) + 1)]
    old_v5_by_id = {r['pair_id']: r for r in old_v5}
    modern_changed = [r['pair_id'] for r, old in zip(rows, old_modern)
                      if r['pair_id'] != old['pair_id'] or r['arms']['ModernBERT_semantic_only']['prediction']
                      != old['arms']['modernbert_2048_compact']['verdict']]
    v5_changed = [r['pair_id'] for r in rows if r['arms']['V5_SEH']['prediction']
                  != old_v5_by_id[r['pair_id']]['arms']['V5_SEH']['prediction']]
    result = dict(scope=SCOPE, observed_utc=datetime.now(timezone.utc).isoformat(), n=len(rows),
        reference_provenance='AI_AUTHORED_SOURCE_CONTRACT_NOT_GOLD', lineage_components=['PDS01_ALL'],
        fresh_population=False, independent_validation=False, equal_information_primary=False,
        scores=scores, strata=strata, semantic_model_calls=seal['semantic_model_calls'],
        baseline_requests=seal['baseline_requests'], seal_sha256=sha(folder / 'prediction-seal.json'),
        candidate_lock_sha256=sha(LOCK), original_modern_predictions_changed=modern_changed,
        original_v5_predictions_changed=v5_changed,
        automatic_admission=False, confidence_calibration='NOT_FIT',
        OOD_metrics=None, scientific_warning='POST_SELECTION_EXPOSED_CLASS_BALANCED_DIAGNOSTIC_NOT_EFFICACY_OR_GENERALIZATION',
        timing_scope=seal['timing_scope'], model_load_ns=seal['model_load_ns'],
        sampled_process_tree_rss_peak_bytes=seal['sampled_process_tree_rss_peak_bytes'])
    write_new(folder / 'results.json', result)
    write_new(folder / 'manifest.json', dict(files_sha256={p.name: sha(p) for p in folder.iterdir()}))
    write_new(public, result)
    print(json.dumps(dict(n=len(rows), semantic_model_calls=seal['semantic_model_calls'],
        macro_f1={a: scores[a]['macro_f1'] for a in ('Rule_only','ModernBERT_semantic_only','V5_SEH')},
        original_modern_changed=len(modern_changed), original_v5_changed=len(v5_changed))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('infer', 'score'))
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--public', type=Path)
    args = parser.parse_args()
    if args.phase == 'infer':
        infer(args.run)
    elif args.public is None:
        parser.error('score requires --public NEW_SANITIZED_RESULT')
    else:
        score(args.run, args.public)
