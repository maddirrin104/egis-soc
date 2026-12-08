"""Additive frozen-V5 adapter over the historical gated canonical OOD runner.

No default authority, population or reference data exists. The CLI verifies all
gates before reading telemetry. Local contract tests are not an OOD experiment.
Frozen original/compact premises remain unchanged, so pointer-bearing capability
results must NOT be described as an equal-information semantic comparison.
"""
import argparse
import hashlib
from pathlib import Path
import re
import time

from phase4_candidate_lock import ROOT, P3_LOCK, V5_LOCK, sha, verify, write_new
import v4_ood_execute as historical
from egis_soc.development.contract import OrderedEvidence
from egis_soc.development.data import DevelopmentData
from egis_soc.development.v2 import NLIPair
from egis_soc.development_v2 import TransformersNLIBackend, NLI_LABELS
from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.development_retrieval import _passage
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.hybrid_nca_candidate_v1 import NCARules
from egis_soc.pds01.applicability_hybrid_v1 import ApplicabilityHybrid
from egis_soc.pds01.semantic_verifier_v1 import HFVerifier, ModelSpec, representation
from egis_soc.pds01.semantic_hybrid_v5 import BoundSemantic, SemanticHybrid
from nca_benchmark_v1 import metrics

VERSION = 'phase4-frozen-v5-ood-adapter-2'
ARMS = ('V2', 'ModernBERT_semantic_only', 'Rule_only', 'V3_original', 'V4_AAH',
        'V5_SEH', 'V5_without_rules', 'V5_without_semantic', 'V5_without_applicability')
ABLATIONS = {'V5_SEH': 'full', 'V5_without_rules': 'without_rules',
             'V5_without_semantic': 'without_semantic',
             'V5_without_applicability': 'without_applicability'}
CATEGORIES = {'structured_field', 'exact_source_binding', 'natural_language_semantic',
              'temporal', 'multi_event', 'negation', 'missing_evidence', 'conflicting_evidence'}
FORBIDDEN = {'label', 'reference', 'expected', 'prediction', 'verifier_output',
             'support_status', 'annotation_source', 'annotation_record_id'}


class PinnedHistoricalBackend(TransformersNLIBackend):
    """Same historical score method; explicit verified local safetensors path."""
    def __init__(self, model):
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        self.tokenizer = AutoTokenizer.from_pretrained(model['path'], local_files_only=True,
                                                       trust_remote_code=False)
        self.model = AutoModelForSequenceClassification.from_pretrained(model['path'],
            local_files_only=True, trust_remote_code=False, use_safetensors=True)
        mapping = {int(k): v.casefold() for k, v in self.model.config.id2label.items()}
        if tuple(mapping.get(i) for i in range(3)) != NLI_LABELS:
            raise ValueError('historical_label_mapping_drift')
        self.model.eval()


def no_labels(value):
    if isinstance(value, dict):
        for key, child in value.items():
            k = key.casefold()
            if k in FORBIDDEN or 'gold' in k or k.startswith('human_'):
                raise ValueError('reference_leakage')
            no_labels(child)
    elif isinstance(value, list):
        for child in value:
            no_labels(child)


def canonical_requests(cohort, population_sha):
    no_labels(cohort)
    events = cohort['events']
    indexed = {e['evidence_id']: e for e in events}
    if len(indexed) != len(events):
        raise ValueError('duplicate_event_id')
    # Validate EVERY request before the first model call; a late invalid case
    # must not cause partial unauthorized inference.
    requests, seen = [], set()
    for claim in cohort['claims']:
        if (type(claim.get('pointer_bearing')) is not bool or
                not claim.get('categories') or not set(claim['categories']) <= CATEGORIES):
            raise ValueError('prelocked_source_reviewed_claim_strata_required')
        pid, ids = claim['pair_id'], tuple(claim['evidence_ids'])
        if pid in seen:
            raise ValueError('duplicate_pair_id')
        seen.add(pid)
        selected = tuple(indexed[eid] for eid in ids)
        data = DevelopmentData(claim['incident_id'], claim['tenant_id'], 'authorized_evaluation',
            claim['component'], cohort['collection'], population_sha, selected)
        pair = NLIPair(pid, claim['incident_id'], claim['tenant_id'], claim['claim'], ids)
        evidence = tuple(OrderedEvidence(e['evidence_id'], _passage(e), e['incident_id'],
                                         e['tenant_id']) for e in selected)
        request = historical.CanonicalEvaluationRequest(data, pair, evidence, ids)
        checked_events(request)
        requests.append(request)
    if not requests:
        raise ValueError('empty_population')
    return requests


def decision_record(decision, overhead, shared_semantic_ns=0):
    return dict(prediction=decision.semantic_prediction, abstained=decision.abstained,
        review_required=decision.analyst_review_required,
        rule_applicable=decision.rule_state.startswith('APPLICABLE_'),
        fallback_used=decision.fallback_used, fallback_invoked=decision.fallback_invoked,
        latency_ns=overhead + shared_semantic_ns, component_ns=overhead,
        shared_model_service_ns=shared_semantic_ns, reason=decision.reason,
        automatic_admissible=False, confidence_calibrated=False)


def predict_requests(requests, baseline, semantic, claim_metadata=None):
    selected = semantic.spec
    if (selected.model_id != 'tasksource/ModernBERT-base-nli'
            or selected.revision != 'de4ab7e77845098b7fab7f6ab9d370ddff27b19c'
            or selected.context_cap != 2048 or selected.provider != 'hf'):
        raise ValueError('frozen_selected_spec_required')
    rows = []
    for request in requests:
        rep = representation(request, 'compact')
        started = time.perf_counter_ns()
        verdict = semantic.predict(request, rep)
        semantic_elapsed = time.perf_counter_ns() - started
        bound = BoundSemantic(request, rep, verdict)
        started = time.perf_counter_ns()
        # Use ORIGINAL V3, not the remediated V3 class used by the older runner.
        v2, v3 = SyntheticV3Verifier(historical.CanonicalNLI(baseline)).compare(request)
        baseline_elapsed = time.perf_counter_ns() - started
        arms = {}
        for name, value in (('V2', v2), ('V3_original', v3)):
            arms[name] = dict(prediction=value.prediction, review_required=value.review_required,
                historical_review_required=value.review_required, abstained=None,
                rule_applicable=(None if name == 'V2' else
                    any(t.outcome != 'not_applicable' for t in value.rule_trace[1:])),
                latency_ns=baseline_elapsed,
                timing_scope='SHARED_V2_PLUS_ORIGINAL_V3_NOT_ISOLATED', reason=value.decision_reason)
        started = time.perf_counter_ns()
        rule = NCARules().evaluate(request)
        arms['Rule_only'] = dict(prediction=rule.prediction, review_required=True,
            abstained=None,
            rule_applicable=rule.decision_reason != 'RULE_NOT_APPLICABLE',
            latency_ns=time.perf_counter_ns() - started, reason=rule.decision_reason)
        started = time.perf_counter_ns()
        aah = ApplicabilityHybrid().evaluate(request, v2)
        arms['V4_AAH'] = dict(prediction=aah.prediction, review_required=aah.review_required,
            abstained=None, rule_applicable=aah.rule_state.startswith('APPLICABLE_'),
            latency_ns=baseline_elapsed + time.perf_counter_ns() - started,
            fallback_used=aah.reason == 'UNREWRITTEN_NLI_FALLBACK_NOT_DETERMINISTIC_PROOF',
            fallback_invoked=(aah.rule_state == 'NOT_APPLICABLE'), reason=aah.reason)
        arms['ModernBERT_semantic_only'] = dict(prediction=verdict.verdict,
            abstained=verdict.abstained, review_required=True, rule_applicable=False,
            latency_ns=semantic_elapsed, reason=verdict.reason,
            semantic_scores=verdict.scores, semantic_confidence=verdict.confidence,
            confidence_calibrated=False, token_diagnostics=verdict.token_diagnostics)
        candidate = SemanticHybrid(selected)
        for name, ablation in ABLATIONS.items():
            started = time.perf_counter_ns()
            if ablation == 'without_semantic':
                decision = candidate.evaluate(request, ablation=ablation)
            else:
                decision = candidate.evaluate(request, bound, ablation=ablation)
            arms[name] = decision_record(decision, time.perf_counter_ns() - started,
                0 if ablation == 'without_semantic' else semantic_elapsed)
        pointer = bool(re.search(r'\b(?:REAL-EV3-|PDS01-LOC3-)', request.pair.claim))
        rows.append(dict(pair_id=request.pair.pair_id, arms=arms,
            pointer_bearing_heuristic=pointer, request_sha256=rep.request_sha256,
            semantic_representation_sha256=hashlib.sha256(rep.premise.encode()).hexdigest(),
            review_overlay='ALL_OUTPUTS_REQUIRE_ANALYST_REVIEW;HISTORICAL_ROUTING_REPORTED_SEPARATELY',
            information_access='FROZEN_CAPABILITY_REPLAY_NOT_EQUAL_INFORMATION_SEMANTIC_PRIMARY'))
        if claim_metadata is not None:
            meta = claim_metadata[request.pair.pair_id]
            rows[-1].update(pointer_bearing=meta['pointer_bearing'], categories=meta['categories'])
    return rows


def score_predictions(predictions, references, route):
    expected = 'INDEPENDENT_HUMAN' if route == 'CONFIRMATORY_RQ3' else 'OWNER_REVIEWED_EXPLORATORY'
    if references['provenance'] != expected:
        raise ValueError('reference_provenance_gate')
    return classification_metrics(predictions, references['labels'])


def classification_metrics(predictions, labels):
    """Pure aggregation, not reference authorization or evidence of independence."""
    if set(labels) != {r['pair_id'] for r in predictions} or any(
            value not in {'supported', 'contradicted', 'insufficient'} for value in labels.values()):
        raise ValueError('reference_denominator_mismatch')
    rows = [dict(row, label=labels[row['pair_id']]) for row in predictions]
    scores = metrics(rows, ARMS)
    for name, value in scores.items():
        entries = [r['arms'][name] for r in rows]
        value.update(false_contradiction_n=sum(r['label'] != 'contradicted' and
            r['arms'][name]['prediction'] == 'contradicted' for r in rows),
            false_contradiction_denominator=sum(r['label'] != 'contradicted' for r in rows),
            abstention_n=(sum(e['abstained'] for e in entries)
                          if all(type(e['abstained']) is bool for e in entries) else None),
            prediction_coverage=1.0,
            nonabstained_coverage=(sum(not e['abstained'] for e in entries) / len(rows)
                if all(type(e['abstained']) is bool for e in entries) else None),
            fallback_used_n=sum(e.get('fallback_used', False) for e in entries),
            fallback_invoked_n=sum(e.get('fallback_invoked', False) for e in entries),
            mandatory_review_overlay_rate=1.0, automatic_coverage=0.0, selective_risk=None)
        # Unknown historical instrumentation is NA, never an observed zero.
        if not all(type(e.get('rule_applicable')) is bool for e in entries):
            value.update(rule_applicability_n=None, rule_applicability_rate=None)
    return scores


def check_authority(path, expected):
    packet = historical.check_authority(path, expected)
    method = historical.read_pinned(packet['method_path'], packet['method_sha256'])
    required = {'scripts/phase4_ood_adapter.py', 'scripts/phase4_candidate_lock.py',
                'tests/test_phase4_ood_adapter.py'}
    if method.get('adapter_version') != VERSION or not required <= set(method['source_sha256']):
        raise PermissionError('phase4_adapter_not_method_locked')
    candidate = historical.read_pinned(packet['candidate_lock_path'], packet['candidate_lock_sha256'])
    if method.get('candidate_lock_sha256') != packet['candidate_lock_sha256']:
        raise PermissionError('candidate_method_lock_mismatch')
    if (candidate.get('schema') != 'FROZEN_V5_SEH_PHASE4_LOCK_1'
            or candidate.get('original_locks_sha256') != {'phase3': P3_LOCK, 'v5': V5_LOCK}
            or candidate['review_policy'] != dict(mandatory_review=True, automatic_admission=False,
                                                   confidence='UNCALIBRATED', calibrator=None)):
        raise PermissionError('frozen_review_only_candidate_required')
    if not set(candidate['source_sha256']) <= set(method['source_sha256']):
        raise PermissionError('candidate_closure_not_method_locked')
    verify(candidate)
    return packet, candidate


def execute_authorized(authority_path, authority_sha, output):
    # Re-validate authority at execution, not just in the CLI/preflight.
    packet, candidate = check_authority(authority_path, authority_sha)
    population = historical.read_pinned(packet['population_path'], packet['population_sha256'])
    envs = population['environments']
    if set(envs) != {'A', 'B'}:
        raise ValueError('matched_A_B_required')
    a, b = envs['A'], envs['B']
    if a['collection'] == b['collection'] or set(a['components']) & set(b['components']):
        raise ValueError('declared_lineage_overlap')
    if a['construction_sha256'] != b['construction_sha256']:
        raise ValueError('incomparable_populations')
    output = Path(output)
    parent = Path(packet['execution_root'])
    if (not parent.is_absolute() or not output.is_absolute() or parent.resolve().is_relative_to(ROOT)
            or output.exists() or output.parent.resolve() != parent.resolve() or not parent.is_dir()
            or any(p.is_symlink() or p.is_junction() for p in (output, *output.parents))):
        raise ValueError('restricted_create_only_execution_destination_required')
    historical.restricted_acl(parent)
    cohorts, claim_metadata = {}, {}
    for env, meta in envs.items():
        cohort = historical.read_pinned(meta['inputs_path'], meta['inputs_sha256'])
        if (cohort['collection'] != meta['collection'] or
                {c['component'] for c in cohort['claims']} != set(meta['components'])):
            raise ValueError('collection_component_mismatch')
        cohorts[env] = canonical_requests(cohort, packet['population_sha256'])
        claim_metadata[env] = {c['pair_id']: c for c in cohort['claims']}
    output.mkdir()
    import torch
    import psutil
    from phase3_benchmark import Memory
    torch.set_num_threads(8)
    baseline = PinnedHistoricalBackend(candidate['models']['historical_current'])
    model = candidate['models']['modernbert']
    semantic = HFVerifier(ModelSpec(model['model_id'], model['revision'], model['path'], 2048))
    memory = Memory().start()
    try:
        predictions = {}
        for env in ('A', 'B'):
            predictions[env] = predict_requests(cohorts[env], baseline, semantic, claim_metadata[env])
            write_new(output / (env + '-predictions.json'), predictions[env])
    finally:
        sampled_peak = memory.finish()
    # Both environments sealed BEFORE any reference file is opened.
    seal = {env: sha(output / (env + '-predictions.json')) for env in ('A', 'B')}
    write_new(output / 'prediction-seal.json', dict(files_sha256=seal,
        method_sha256=packet['method_sha256'], candidate_lock_sha256=packet['candidate_lock_sha256']))
    verify(candidate)
    results, strata = {}, {}
    for env, meta in envs.items():
        if any(sha(output / (key + '-predictions.json')) != digest for key, digest in seal.items()):
            raise ValueError('prediction_seal_drift')
        refs = historical.read_pinned(meta['references_path'], meta['references_sha256'])
        results[env] = score_predictions(predictions[env], refs, packet['route'])
        strata[env] = {}
        groups = {name: [r for r in predictions[env] if name in r['categories']]
                  for name in sorted(CATEGORIES)}
        groups.update(pointer_bearing=[r for r in predictions[env] if r['pointer_bearing']],
                      pointer_free=[r for r in predictions[env] if not r['pointer_bearing']])
        for name, subset in groups.items():
            subrefs = dict(provenance=refs['provenance'],
                           labels={r['pair_id']: refs['labels'][r['pair_id']] for r in subset})
            strata[env][name] = dict(n=len(subset), metrics=(
                score_predictions(subset, subrefs, packet['route']) if subset else None))
    drops = {arm: results['A'][arm]['macro_f1'] - results['B'][arm]['macro_f1'] for arm in ARMS}
    write_new(output / 'results.json', dict(route=packet['route'], scores=results, strata=strata,
        macro_f1_A_minus_B=drops,
        relative_robustness_advantage_over_V2={arm: drops['V2'] - drops[arm] for arm in ARMS},
        memory=dict(sampled_process_tree_rss_peak_bytes=sampled_peak,
                    worker_peak_wset_bytes=getattr(psutil.Process().memory_info(), 'peak_wset', None),
                    scope='BOTH_MODELS_PLUS_RUNTIME_SHARED_PROCESS_NOT_PER_ARM_NOT_PSS'),
        timing='SHARED_COMPONENT_SERVICE_ACCOUNTING_NOT_ISOLATED_END_TO_END_ARM_BENCHMARK',
        warning='CHECK_ABSOLUTE_A_B_PERFORMANCE;SMALL_DROP_IS_NOT_HIGH_ROBUSTNESS;POINTER_ARMS_NOT_EQUAL_INFORMATION'))
    write_new(output / 'manifest.json', dict(files_sha256={p.name: sha(p) for p in output.iterdir()}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authority', type=Path, required=True)
    parser.add_argument('--authority-sha256', required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if args.execute:
        if args.output is None:
            parser.error('--execute needs --output')
        execute_authorized(args.authority, args.authority_sha256, args.output)
    else:
        check_authority(args.authority, args.authority_sha256)
        print('PINNED_GATES_ONLY;TELEMETRY_AND_REFERENCES_UNOPENED;NO_EXECUTION_APPROVAL_CREATED')
