"""D-035 full-population development replay; never rewrite prose as field gold."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import pds01_development_experiment as baseline
from egis_soc.development_v2 import NLIPair
from egis_soc.pds01.accepted_development import (
    ACCEPTED_FILE_HASHES, load_accepted_development_events,
    load_reviewed_development_rows, select_accepted_evidence,
)
from egis_soc.pds01.development_runtime import AcceptedVerifierInput
from egis_soc.pds01.remediation_candidate_v3 import (
    CandidateVerbalizedV2, RemediatedFieldRules, Verifier,
)
from egis_soc.w8_actual import LocalOnlyNLIBackend

ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(root: Path, historical: Path, output: Path) -> dict:
    baseline._preflight_model_cache()
    historical_manifest = baseline.check(historical)
    if historical_manifest['status'] != 'PASS':
        raise ValueError('historical_run_not_pass')
    prior = json.loads((historical / 'result.json').read_bytes())
    old = {r['pair_id']: r for r in prior['verifier']['cases']}
    if len(old) != 50:
        raise ValueError('full_historical_population_required')
    if (output.exists() or output.is_symlink()
            or output.parent.resolve() != (root / 'development-experiments-v1').resolve()):
        raise ValueError('create_only_private_output_required')
    release = json.loads((ROOT / 'configs/engineering-release-2026-12-02.json').read_bytes())
    for name, digest in release['file_sha256'].items():
        if sha(ROOT/name) != digest:
            raise ValueError('engineering_release_drift')
    # Existing accepted pairs are prose, with no independently authored structured
    # proposition/certificate. Empty mappings exercise the released public fallback.
    # Never derive a certificate from its expected label or replace its claim bytes.
    verifier = Verifier(CandidateVerbalizedV2(LocalOnlyNLIBackend(), {}),
                        rules=RemediatedFieldRules({}))
    rows = []
    for group in sorted(ACCEPTED_FILE_HASHES):
        data = load_accepted_development_events(
            root / 'reviewed-development-v1', root / 'development-provisional-v1', group)
        reviewed = load_reviewed_development_rows(root / 'reviewed-development-v1', group)
        for row in reviewed.pairs:
            pid = row['pair_id']
            ids = tuple(row['evidence_ids'])
            if old[pid]['group'] != group or old[pid]['label'] != row['label']:
                raise ValueError('historical_population_mismatch')
            pair = NLIPair(pid, data.incident_id, data.tenant_id, row['claim'], ids)
            request = AcceptedVerifierInput.from_accepted_development(
                select_accepted_evidence(data, ids), pair, citation_ids=ids)
            started = time.perf_counter_ns()
            v0 = verifier.rules.evaluate(request)
            v2, v3 = verifier.compare(request)
            latency = time.perf_counter_ns() - started
            applicable = v0.decision_reason != 'RULE_NOT_APPLICABLE'
            arms = {'V1': old[pid]['arms']['V1']}
            for arm, prediction in (('V0', v0), ('V2', v2), ('V3', v3)):
                arms[arm] = baseline._safe_attempt(
                    prediction.prediction, review=prediction.review_required,
                    reason=prediction.decision_reason, latency_ns=latency,
                    rule_applicable=applicable if arm != 'V2' else None,
                    scores=dict(prediction.nli_scores) if arm != 'V0' else None)
            rows.append(dict(group=group, pair_id=pid, label=row['label'], arms=arms,
                claim_sha256=hashlib.sha256(row['claim'].encode()).hexdigest(),
                ordered_evidence_sha256=hashlib.sha256(
                    baseline.canonical_bytes(list(ids))).hexdigest(),
                structured_proposition_available=False,
                nli_truncated=v2.truncated,
                v2_v3_same_scores=dict(v2.nli_scores) == dict(v3.nli_scores)))
        print(json.dumps({'group': group, 'completed_pairs': len(rows)}), flush=True)
    if len(rows) != 50 or set(old) != {r['pair_id'] for r in rows}:
        raise ValueError('full_population_not_preserved')
    result = dict(status='PASS', classification='DEVELOPMENT_EXPLORATORY_NOT_GOLD',
        independent_components=1, groups=sorted(ACCEPTED_FILE_HASHES),
        population_n=50, excluded_n=0, missing_outputs_n=0,
        structured_subset_n=0, structured_subset_metrics=None,
        schema_note='Unmodified prose; no structured proposition or whole-text certificate supplied. All 50 fallback outputs retained.',
        failure_policy='Abort with no completed metric table on inference exception; never exclude a failed pair.',
        v1_status='REUSED_HISTORICAL_RESUBSTITUTION_TRAIN_DIAGNOSTIC',
        v2_v3_matched=all(r['v2_v3_same_scores'] for r in rows),
        metrics={a: baseline._metrics(rows, a) for a in ('V0','V1','V2','V3')},
        cases=rows, confirmatory_metrics=None)
    output.mkdir()
    baseline._write_new(output / 'result.json', result)
    sources = set(baseline.SOURCE_FILES) | {
        'scripts/pds01_frozen_v3_evaluation.py',
        'src/egis_soc/pds01/structured_candidate.py',
        'src/egis_soc/pds01/remediation_candidate_v2.py',
        'src/egis_soc/pds01/remediation_candidate_v3.py',
        'src/egis_soc/w8_actual.py'}
    baseline._write_new(output / 'manifest.json', dict(
        classification=result['classification'],
        source_sha256={n: sha(ROOT/n) for n in sorted(sources)},
        release_sha256=sha(ROOT/'configs/engineering-release-2026-12-02.json'),
        historical_manifest_sha256=sha(historical/'manifest.json'),
        acceptance_sha256=baseline.ACCEPTANCE_SHA256,
        nli_weight_sha256=baseline.NLI_WEIGHT_SHA256,
        result_sha256=sha(output/'result.json')))
    return {k:v for k,v in result.items() if k != 'cases'}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--historical', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(run(args.root, args.historical, args.output), sort_keys=True))


if __name__ == '__main__':
    main()
