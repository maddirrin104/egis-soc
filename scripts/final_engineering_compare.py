"""Replay unchanged v2/v3 policies against archived actual logits; no inference/tuning."""
import argparse
import hashlib
import json
from pathlib import Path

import remediation_benchmark_v3 as bench
import remediation_benchmark_v2 as old_bench
from egis_soc.pds01 import remediation_candidate_v2 as v2
from egis_soc.pds01 import remediation_candidate_v3 as v3
from egis_soc.pds01.structured_candidate import FieldProposition as OldProposition

ROOT = Path(__file__).resolve().parents[1]


def replay(folder):
    bench.check(folder)
    saved = json.loads((folder / 'result.json').read_bytes())
    cases = json.loads((folder / 'cases.json').read_bytes())
    renderer = old_bench.verbalize_event if '_v2_' in folder.name else v3.verbalize_event
    cache = {(r['premise'], r['hypothesis']): (r['logits'], r['truncated'])
             for r in saved['actual_inferences']}
    class Replay:
        def score(self, premise, hypothesis):
            return cache[premise, hypothesis]  # Missing input fails; never invent logits.
    rows = []
    for old in saved['rows']:
        item = next(c for c in cases if c['case_id'] == old['case_id'])
        args = dict(item['proposition'])
        args['evidence_ids'] = tuple(args['evidence_ids'])
        p = (v3.BoundProposition if item['bound'] else v3.FieldProposition)(**args)
        # Match the actual saved hypothesis, not the reference label.
        hypotheses = {h for _, h in cache if h in (p.text, v3.natural_text(p))}
        assert len(hypotheses) == 1
        claim = hypotheses.pop()
        natural = claim == v3.natural_text(p)
        data = bench.DevelopmentData('ENGINEERING-CHECK', 'SYNTHETIC', 'train',
                                    'SYNTHETIC', 'synthetic', None, tuple(item['events']))
        pair = bench.NLIPair(item['case_id'], data.incident_id, data.tenant_id, claim, p.evidence_ids)
        request = bench.VerifierInput.from_synthetic_data(data, pair, citation_ids=p.evidence_ids)
        event = item['events'][0]
        premise = {'raw': bench._passage(event), 'canonical': json.dumps(event, sort_keys=True),
                   'semantic': f"Record {event['evidence_id']} from {event['source_ref']}. "
                               + renderer(event, p.field)}[old['representation']]
        nli = bench.RepresentationV2(Replay(), premise)
        row = dict(old)
        for name, cls in [('remediation_v2', v2.RemediatedVerifier), ('remediation_v3', v3.Verifier)]:
            try:
                prop = ((v2.SourceBoundProposition if item['bound'] else OldProposition)(**args)
                        if name == 'remediation_v2' else p)
            except ValueError:
                # Interface rejection is reported separately, not an invented model prediction.
                row[name] = dict(prediction='insufficient', review_required=True, truncated=False,
                                 rule_applicable=False, decision_reason='SCHEMA_REJECTED_NO_PREDICTION')
                continue
            kwargs = dict(rules=v2.RemediatedFieldRules({} if natural else {pair.pair_id: prop}))
            if name == 'remediation_v3':
                kwargs['certificates'] = {pair.pair_id: prop} if natural else {}
            _, pred = cls(nli, **kwargs).compare(request)
            row[name] = dict(prediction=pred.prediction, review_required=pred.review_required,
                             truncated=pred.truncated, decision_reason=pred.decision_reason,
                             rule_applicable=any(t.outcome in {'pass', 'contradiction', 'insufficient'}
                                 and not t.rule_id.endswith(':citation') for t in pred.rule_trace))
        assert all(row['remediation_v3'][k] == old['candidate_v3'][k]
                   for k in row['remediation_v3']), item['case_id']
        rows.append(row)
    arms = ['baseline_v0', 'baseline_v2', 'baseline_v3', 'candidate_v0',
            'candidate_v2', 'candidate_v3', 'remediation_v2', 'remediation_v3']
    summaries = {}
    for rep in ('raw', 'canonical', 'semantic'):
        selected = [r for r in rows if r['representation'] == rep]
        summaries[rep] = {}
        for arm in arms:
            summary = bench._summary(selected, arm)
            summary['rule_applicability'] = (sum(r[arm]['rule_applicable'] for r in selected) / len(selected)
                                             if arm not in {'baseline_v2', 'candidate_v2'} else None)
            summary['review_count'] = sum(r[arm]['review_required'] for r in selected)
            summary['supported_nonreview_count'] = sum(r[arm]['prediction'] == 'supported'
                and not r[arm]['review_required'] for r in selected)
            summaries[rep][arm] = summary
    common = [r for r in rows if r['representation'] == 'semantic'
              and r['remediation_v2']['decision_reason'] != 'SCHEMA_REJECTED_NO_PREDICTION']
    return dict(classification='ARCHIVED_LOGIT_REPLAY_AUTHORED_ENGINEERING_NOT_GOLD',
                input_manifest_sha256=hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest(),
                new_model_inferences=0, rows=rows, summaries=summaries,
                common_schema_semantic_count=len(common),
                common_schema_semantic={arm: bench._summary(common, arm)
                                        for arm in ('remediation_v2', 'remediation_v3')},
                schema_rejection_note='Full-cohort v2 uses explicit fail-closed routing for schema rejects; see common-schema comparison.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        manifest = json.loads((args.output/'manifest.json').read_bytes())
        for name, sha in manifest['files'].items():
            assert hashlib.sha256((args.output/name).read_bytes()).hexdigest() == sha
        for name, sha in manifest['sources'].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == sha
        print('PASS consolidation replay integrity')
        return
    assert args.output.parent.resolve() == (ROOT/'experiments').resolve()
    args.output.mkdir(exist_ok=False)
    result = {version: replay(ROOT/'experiments'/f'remediation_matched_{version}_01')
              for version in ('v2', 'v3')}
    (args.output/'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    sources = set(bench.SOURCES) | {'scripts/final_engineering_compare.py', 'scripts/pds01_structured_train.py'}
    manifest = dict(files={'result.json': hashlib.sha256((args.output/'result.json').read_bytes()).hexdigest()},
                    sources={n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sorted(sources)})
    (args.output/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    for version, value in result.items():
        print(version, json.dumps({a: {k: s[k] for k in ('macro_f1', 'supported_precision',
            'supported_recall', 'false_support_rate', 'review_count', 'rule_applicability',
            'supported_nonreview_count')} for a, s in value['summaries']['semantic'].items()}))


if __name__ == '__main__':
    main()
