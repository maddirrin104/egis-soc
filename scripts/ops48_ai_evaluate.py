"""Separate AI-reference exploratory diagnostic. Never invokes/bypasses human scoring."""
from collections import Counter
from dataclasses import replace
import gc
import json
from pathlib import Path
import time

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.operational_runtime import load_source, make_request, digest
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, HFVerifier, representation
from egis_soc.pds01.semantic_hybrid_v5 import SemanticHybrid, BoundSemantic
from egis_soc.adapted_hybrid_v2 import load_candidate
from egis_soc.temporal_grounding_v3 import TemporalGroundedHybrid
from egis_soc.operational_quality import classification
from operational_readiness import private_folder, write_new, file_pins
from operational_component_validation import verify_files, actual_review
from ai_exploratory_references import OPS, OUT as REFERENCES
from eval_public_acquire import BASE

ROOT = Path(__file__).resolve().parents[1]
OUT = BASE / 'ai-operational48-matched-20261204-01'


def read(path):
    return json.loads(Path(path).read_bytes())


def run():
    import torch
    import psutil
    torch.set_num_threads(8)
    verify_files(OPS)
    verify_files(REFERENCES)
    ref_seal = read(REFERENCES / 'reference-seal.json')
    if sha((REFERENCES / 'references.json').read_bytes()) != ref_seal['references_sha256']:
        raise ValueError('AI_REFERENCE_SEAL_DRIFT')
    original = read(OPS / '02-blind-claims.json')
    # References remain outside the model-input plane. Only hashes read before inference.
    out = private_folder(OUT)
    write_new(out / 'inference-plan.json', {'scope': 'AI_ASSISTED_EXPOSED_DEVELOPMENT_NONATOMIC_PARENT_DIAGNOSTIC_NOT_ACCEPTANCE',
        'original_packet_manifest_sha256': sha((OPS / 'manifest.json').read_bytes()),
        'AI_reference_seal_sha256': sha((REFERENCES / 'reference-seal.json').read_bytes()),
        'n': len(original), 'planned_semantic_calls': 4 * len(original),
        'no_Qwen_regeneration': True, 'no_exposed60_150_replay': True,
        'no_human_labels_or_formal_selection': True, 'automatic_admission': False,
        'source_sha256': sha(Path(__file__).read_bytes())})
    requests = []
    cache = {}
    for row in original:
        group = row['pair_id'].split('-')[2]
        if group not in cache:
            cache[group] = load_source(group)
        data = cache[group]
        events = tuple(data.resolve(eid, incident_id=row['incident_id'], tenant_id=row['tenant_id']) for eid in row['citation_ids'])
        if {e['evidence_id']: digest(e) for e in events} != {e['evidence_id']: digest(e) for e in row['evidence']}:
            raise ValueError('EXACT_FIXED_EVIDENCE_REQUIRED')
        request = make_request(replace(data, events=events), row['pair_id'], row['text'], tuple(row['citation_ids']))
        requests.append((request, representation(request, 'compact')))
    result = [{'pair_id': r['pair_id'], 'arms': {}} for r in original]
    lock = read(ROOT / 'experiments/phase4_v5_candidate_lock_20261203.json')
    from phase4_candidate_lock import verify
    verify(lock)
    spec_meta = lock['models']['modernbert']
    model_sources = [('original', None), ('pilot', BASE / 'modernbert-v2-pilot-20261204-01'),
                     ('full-C', BASE / 'modernbert-v2-full540-20261204-01'),
                     ('D-budget540', BASE / 'modernbert-d-budget540-20261204-01')]
    model_load_seconds = {}
    for model_name, folder in model_sources:
        started = time.perf_counter()
        if folder is None:
            spec = ModelSpec(spec_meta['model_id'], spec_meta['revision'], spec_meta['path'], 2048)
            backend = HFVerifier(spec)
            core = SemanticHybrid(spec)
        else:
            spec, backend, core = load_candidate(folder)
        temporal = TemporalGroundedHybrid(spec)
        model_load_seconds[model_name] = time.perf_counter() - started
        for i, (request, rep) in enumerate(requests):
            ids_sha = sha(json_bytes(backend.tokenizer(rep.premise, request.pair.claim, truncation=False)['input_ids']))
            if model_name == 'original':
                result[i]['token_ids_sha256'] = ids_sha
                started = time.perf_counter()
                rule = core.rules.evaluate(request)
                result[i]['arms']['rule-only'] = {'prediction': rule.prediction,
                    'native_review_required': rule.review_required, 'policy_review_required': True,
                    'rule_applicable': rule.decision_reason != 'RULE_NOT_APPLICABLE',
                    'rule_reason': rule.decision_reason, 'rule_seconds': time.perf_counter() - started}
            elif ids_sha != result[i]['token_ids_sha256']:
                raise ValueError('MATCHED_MODEL_INPUT_TOKENS_REQUIRED')
            semantic = backend.predict(request, rep)
            bound = BoundSemantic(request, rep, semantic)
            d = temporal.evaluate(request, bound)
            result[i]['arms'][model_name] = {'prediction': semantic.verdict, 'semantic': semantic.record,
                'native_review_required': semantic.analyst_review_required, 'policy_review_required': True}
            result[i]['arms'][model_name + '+Temporal'] = {'prediction': d.semantic_prediction, 'decision': d.record,
                'native_review_required': d.analyst_review_required, 'policy_review_required': True}
            if model_name == 'original':
                fusion = core.evaluate(request, bound)
                result[i]['arms']['frozen-v5'] = {'prediction': fusion.semantic_prediction,
                    'decision': fusion.record, 'native_review_required': fusion.analyst_review_required,
                    'policy_review_required': True}
        print(json.dumps({'checkpoint_completed': model_name, 'semantic_cases': len(original)}), flush=True)
        del backend, core, temporal
        gc.collect()
    write_new(out / 'predictions.json', result)
    actual_calls = sum(r['arms'][m]['semantic']['token_diagnostics'].get('model_called') is True for r in result for m, _ in model_sources)
    write_new(out / 'prediction-seal.json', {'predictions_sha256': sha((out / 'predictions.json').read_bytes()),
        'actual_semantic_calls': actual_calls, 'reference_labels_in_inputs': False,
        'model_load_seconds': model_load_seconds, 'peak_sequential_worker_wset_bytes': getattr(psutil.Process().memory_info(), 'peak_wset', None),
        'memory_boundary': 'SEQUENTIAL_WORKER_NOT_ISOLATED_ARMS_OR_DEPLOYED_APP', 'sealed_before_scoring': True})
    # Only now open reference labels; never represent them as human annotations.
    references = read(REFERENCES / 'references.json')
    if references['annotation_source'] != 'AI_ASSISTED' or references['actual_human_judgments'] != 0:
        raise ValueError('EXPLICIT_AI_ONLY_REFERENCE_PROVENANCE_REQUIRED')
    if [r['pair_id'] for r in references['rows']] != [r['pair_id'] for r in original]:
        raise ValueError('AI_REFERENCE_POPULATION_DRIFT')
    attempted = {'packet_manifest_sha256': sha((OPS / 'manifest.json').read_bytes()),
        'claims': [{**r, 'reference_label': ref['reference_label'], 'annotation_status': 'AI_ASSISTED_EXPLORATORY', 'reviewer': None}
                   for r, ref in zip(original, references['rows'])], 'sources': read(OPS / '01-source-first.json')}
    try:
        actual_review(attempted, original, attempted['sources'], attempted['packet_manifest_sha256'])
        raise RuntimeError('HUMAN_GUARD_UNEXPECTEDLY_ACCEPTED_AI_REFERENCES')
    except ValueError as error:
        rejected = str(error)
    strata = {}
    groups = {'all_original48_nonatomic_parent_diagnostic': list(range(len(original))),
        'single_evidence': [i for i, r in enumerate(original) if len(r['citation_ids']) == 1],
        'multi_evidence': [i for i, r in enumerate(original) if len(r['citation_ids']) > 1],
        'pointer_free': [i for i, r in enumerate(original) if not any(eid in r['text'] for eid in r['citation_ids'])],
        'source_binding_capability': [], 'temporal_relationships': []}
    for name, indices in groups.items():
        if not indices:
            strata[name] = {'n': 0, 'metrics': None, 'status': 'NOT_COVERED_DO_NOT_INVENT_CHALLENGE_CASES'}
            continue
        metrics = {}
        for arm in result[0]['arms']:
            m = classification([references['rows'][i]['reference_label'] for i in indices], [result[i]['arms'][arm]['prediction'] for i in indices])
            m['policy_review_rate'] = {'numerator': len(indices), 'denominator': len(indices)}
            m['native_review_rate'] = {'numerator': sum(result[i]['arms'][arm]['native_review_required'] for i in indices), 'denominator': len(indices)}
            if arm == 'rule-only':
                m['rule_applicability'] = {'numerator': sum(result[i]['arms'][arm]['rule_applicable'] for i in indices), 'denominator': len(indices)}
            sem = [result[i]['arms'][arm]['semantic'] for i in indices if 'semantic' in result[i]['arms'][arm]]
            m['actual_semantic_seconds_sum'] = sum(s['latency_ns'] / 1e9 for s in sem) if sem else None
            m['truncated_inputs'] = sum(s['token_diagnostics'].get('truncated', False) for s in sem) if sem else None
            metrics[arm] = m
        strata[name] = {'n': len(indices), 'AI_label_counts': dict(Counter(references['rows'][i]['reference_label'] for i in indices)), 'metrics': metrics}
    write_new(out / 'AI-exploratory-metrics.json', {'scope': 'AI_ASSISTED_EXPOSED_PDS01_ALL_NONATOMIC_PARENT_DIAGNOSTIC',
        'strata': strata, 'human_guard_rejected_AI': rejected, 'guarded_evaluator_modified': False,
        'actual_human_references': 0, 'candidate_selected': None, 'candidate_promoted': False,
        'formal_quality_acceptance': None, 'formal_RQ1_RQ2_RQ3': None,
        'limits': ['AI_REFERENCE_BIAS', '2_NONATOMIC_PARENTS_RETAINED', 'ONE_CORRELATED_PDS_LINEAGE',
                   'SOURCE_PROJECTION_RULE_CIRCULARITY', 'UNCALIBRATED_ALL_MANDATORY_REVIEW',
                   'TIMESTAMP_AND_SEMANTIC_ALTERNATIVES_REQUIRE_REAL_REVIEW']})
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': sha(Path(__file__).read_bytes())})
    print(json.dumps({'AI_exploratory_scoring_complete': True, 'actual_calls': actual_calls, 'human_guard_not_bypassed': True,
        'actual_human_references': 0, 'winner': None}), flush=True)


if __name__ == '__main__':
    run()
