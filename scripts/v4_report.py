"""Verify locked V4 archive and export sanitized descriptive counts only."""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import statistics


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    manifest=json.loads((a.archive/'manifest.json').read_bytes())
    if {x.name for x in a.archive.iterdir()} != set(manifest['files_sha256']) | {'manifest.json'}:
        raise ValueError('archive_file_set_changed')
    for name,expected in manifest['files_sha256'].items():
        if digest(a.archive/name)!=expected: raise ValueError('archive_hash_changed')
    lock=json.loads((a.archive/'lock.json').read_bytes())
    root=Path(__file__).resolve().parents[1]
    for name,expected in lock['source_sha256'].items():
        if digest(root/name)!=expected: raise ValueError('candidate_source_changed')
    r=json.loads((a.archive/'result.json').read_bytes())
    arms=copy.deepcopy(r['metrics'])
    for name,metrics in arms.items():
        metrics['classification_abstention_n']=sum(x['arms'][name]['prediction']=='insufficient' for x in r['cases'])
        metrics['decision_only_latency_ns_p50']=metrics.pop('latency_ns_p50') if name.startswith('V4') or name.startswith('no_') else None
        metrics['decision_only_latency_ns_p95']=metrics.pop('latency_ns_p95') if name.startswith('V4') or name.startswith('no_') else None
        metrics.pop('latency_ns_p50',None);metrics.pop('latency_ns_p95',None)
        if name=='V2':
            metrics['rule_applicability_n']=None;metrics['rule_applicability_rate']=None
    public={'scope':r['scope'],'population':r['n'],'reference_counts':r['reference_counts'],
        'independent_validation':False,'independent_original_incidents':0,'lineage_components':1,
        'frozen_default':lock['config']['default'],'arms':arms,
        'semantic_full_n':r['semantic_full_n'],'rule_states':r['rule_states'],
        'binding_n':sum(x['trace']['V4_conflict_aware']['rule_state'] not in {'BINDING_FAILED','SCOPE_VIOLATION'} for x in r['cases']),
        'rule_proof_binding_note':'scope/citation/provenance success is distinct from successful semantic proof',
        'fallback_executed_n':sum(x['trace']['V4_conflict_aware']['reason']=='UNREWRITTEN_NLI_FALLBACK_NOT_DETERMINISTIC_PROOF' for x in r['cases']),
        'default_reasons':dict(Counter(x['trace']['V4_conflict_aware']['reason'] for x in r['cases'])),
        'truncated_n':sum(x['truncated'] for x in r['nli_inputs']),
        'tokens_before_min_max':[min(x['tokens_before'] for x in r['nli_inputs']),max(x['tokens_before'] for x in r['nli_inputs'])],
        'shared_nli_inputs':len(r['nli_inputs']),'nli_score_audit_p50_ms':statistics.median(x['score_ns'] for x in r['nli_inputs'])/1e6,
        'wall_seconds_including_cold_model':r['wall_ns']/1e9,
        'V1':r['V1'],'full_semantic_checks_off_ablation':r['full_semantic_checks_off_ablation'],
        'no_nli_qualification':'classification/proof ablation only; direct-refutation review guard still receives shared NLI flags; not a NLI-free runtime',
        'no_positive_rules_qualification':'mandatory contradiction guard retained; not all-rules-off',
        'latency_qualification':'V2/V3 timers were placeholders in private raw result; intentionally NA here. V4 timings are cached decision-only; NLI scoring is shared. No arm speedup claim.',
        'archive_manifest_sha256':digest(a.archive/'manifest.json'),'source_lock_sha256':digest(a.archive/'lock.json'),
        'claim_text_or_private_evidence_exported':False,'confirmatory_eligible':False}
    with a.output.open('x',encoding='utf-8') as f:
        json.dump(public,f,indent=2);f.write('\n')
    print(json.dumps({'status':'PASS_SANITIZED_EXPORT','n':r['n'],'default_macro_f1':arms['V4_conflict_aware']['macro_f1'],'fallback_calls':public['fallback_executed_n']}))


if __name__=='__main__': main()
