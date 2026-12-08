"""Actual pinned NLI, matched engineering checks; authored references, NOT_GOLD."""
import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import time

from egis_soc.development.contract import VerifierInput
from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.development.rules import SyntheticV0Rules
from egis_soc.development_data import DevelopmentData
from egis_soc.development_v2 import DevelopmentV2, NLIPair, MODEL_ID, MODEL_REVISION, _probabilities
from egis_soc.development_retrieval import _passage
from egis_soc.pds01.remediation_candidate_v3 import FieldProposition, verbalize_event, natural_text
from egis_soc.pds01.remediation_candidate_v3 import BoundProposition as SourceBoundProposition, RemediatedFieldRules, Verifier as RemediatedVerifier
from egis_soc.w8_actual import LocalOnlyNLIBackend
from pds01_structured_train import _summary

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ('scripts/remediation_benchmark_v3.py',
           'src/egis_soc/pds01/remediation_candidate_v2.py', 'src/egis_soc/pds01/remediation_candidate_v3.py',
           'src/egis_soc/pds01/structured_candidate.py',
           'src/egis_soc/development/fusion.py', 'src/egis_soc/development_v2.py')


def cases():
    """Predeclared 20/20/20 authored checks, distinct from unit/debug examples.

    Reference semantics are specified here, never calculated from predictions.
    Repeated templates are not independent observations or gold labels.
    """
    result = []
    fields = [('Image', 'agent.exe'), ('User', 'engineering-user'),
              ('IpAddress', '192.0.2.44'), ('TargetFilename', 'example.txt'),
              ('Outcome', 'success')]
    for i in range(20):
        field, value = fields[i % 5]
        eid, host = f'CHECK-{i:02d}', f'CHECKNODE{i:02d}'
        event = dict(evidence_id=eid, incident_id='ENGINEERING-CHECK', tenant_id='SYNTHETIC',
                     source_ref=f'synthetic:check-source-{i}:row-1',
                     timestamp_utc='2026-12-01T00:00:00+00:00', provider='SyntheticProvider',
                     channel='SyntheticChannel', event_id=1, event_record_id=str(i),
                     host=host, event_data={field: value})
        for label in ('supported', 'contradicted', 'insufficient'):
            args = dict(field=field, value=value, host=host, event_code=1,
                        time_utc=event['timestamp_utc'] if i % 2 else None,
                        evidence_ids=(eid,))
            if label != 'supported':
                # Contradiction varies host/code/time/value, with explicit identity.
                key = ('value', 'host', 'event_code', 'time_utc')[i % 4]
                args[key] = {'value':'different-value', 'host':'OTHER-NODE',
                             'event_code':2, 'time_utc':'2026-12-01T00:01:00+00:00'}[key]
            bound = label == 'contradicted' or (label == 'supported' and i % 2 == 0)
            if bound:
                args['source_ref'] = event['source_ref']
            result.append(dict(case_id=f'{eid}-{label}', expected=label,
                               reference_provenance='AI_AUTHORED_ENGINEERING_NOT_GOLD',
                               bound=bound, proposition=args, events=[event]))
    return result


class RecordedBackend:
    def __init__(self, backend):
        self.backend, self.rows, self.cache = backend, [], {}
    def score(self, premise, hypothesis):
        key = (premise, hypothesis)
        if key not in self.cache:
            started = time.perf_counter_ns()
            logits, truncated = self.backend.score(premise, hypothesis)
            tokens = self.backend.tokenizer(premise, hypothesis, truncation=False)['input_ids']
            self.rows.append(dict(premise=premise, hypothesis=hypothesis,
                logits=logits, probabilities=_probabilities(logits), truncated=truncated,
                token_count=len(tokens), latency_ns=time.perf_counter_ns()-started))
            self.cache[key] = logits, truncated
        return self.cache[key]


class RepresentationV2(DevelopmentV2):
    def __init__(self, backend, premise):
        super().__init__(backend)
        self.premise = premise
    def predict(self, data, pair):
        # Original V2 performs scope validation; only its backend premise differs.
        parent = self.backend
        class Renderer:
            def score(_, ignored, hypothesis): return parent.score(self.premise, hypothesis)
        return DevelopmentV2(Renderer()).predict(data, pair)


def payload(output):
    if os.environ.get('HF_HUB_OFFLINE') != '1' or os.environ.get('TRANSFORMERS_OFFLINE') != '1':
        raise PermissionError('offline_models_required')
    fixture = cases()
    # Persist fixed source/label/configuration before any actual inference.
    (output/'cases.json').write_text(json.dumps(fixture, indent=2), encoding='utf-8')
    pins = {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in SOURCES}
    (output/'pre_inference_lock.json').write_text(json.dumps(pins, indent=2), encoding='utf-8')
    actual = LocalOnlyNLIBackend()
    backend = RecordedBackend(actual)
    rows = []
    for item in fixture:
        args = dict(item['proposition']); args['evidence_ids'] = tuple(args['evidence_ids'])
        p = (SourceBoundProposition if item['bound'] else FieldProposition)(**args)
        data = DevelopmentData('ENGINEERING-CHECK', 'SYNTHETIC', 'train', 'SYNTHETIC',
                               'synthetic', None, tuple(item['events']))
        use_fallback = item['case_id'].startswith(('CHECK-01-', 'CHECK-06-', 'CHECK-11-', 'CHECK-16-'))
        pair = NLIPair(item['case_id'], data.incident_id, data.tenant_id,
                       natural_text(p) if use_fallback else p.text, p.evidence_ids)
        req = VerifierInput.from_synthetic_data(data, pair, citation_ids=p.evidence_ids)
        event = item['events'][0]
        representations = {
            'raw': _passage(event),
            'canonical': json.dumps(event, sort_keys=True),
            'semantic': (f"Record {event['evidence_id']} from {event['source_ref']}. "
                         + verbalize_event(event, p.field)),
        }
        for representation, premise in representations.items():
            nli = RepresentationV2(backend, premise)
            rules = RemediatedFieldRules({} if use_fallback else {pair.pair_id:p})
            row = dict(case_id=pair.pair_id, expected=item['expected'], representation=representation)
            for name, verifier in (
                ('baseline', SyntheticV3Verifier(nli)),
                ('candidate', RemediatedVerifier(nli, rules=rules,
                    certificates={pair.pair_id:p} if use_fallback else {}))):
                start = time.perf_counter_ns()
                v0 = verifier.rules.evaluate(req)
                v2, v3 = verifier.compare(req)
                elapsed = time.perf_counter_ns()-start
                for arm, v in (('v0', v0), ('v2', v2), ('v3', v3)):
                    row[name+'_'+arm] = dict(prediction=v.prediction,
                        review_required=v.review_required, truncated=v.truncated,
                        decision_reason=v.decision_reason,
                        rule_applicable=any(t.outcome in {'pass','contradiction','insufficient'}
                            and not t.rule_id.endswith(':citation') for t in v.rule_trace),
                        latency_ns=elapsed)
            rows.append(row)
    probes = [
        ('entailment', 'The service stopped.', 'The service stopped.'),
        ('contradiction', 'The service is running.', 'The service is not running.'),
        ('neutral', 'The service stopped.', 'The account was deleted.'),
        ('multi_evidence', 'Record A reports user alex. Record B reports process agent.exe.',
         'A record reports user alex and another reports process agent.exe.'),
        ('truncation', 'Background message. '*650+' The service stopped.', 'The service stopped.'),
    ]
    diagnostic = []
    for name, premise, claim in probes:
        for order, a, b in [('premise_first',premise,claim), ('reversed',claim,premise)]:
            logits, truncated = backend.score(a,b)
            diagnostic.append(dict(name=name, order=order, logits=logits,
                                   probabilities=_probabilities(logits), truncated=truncated))
    arms = ['baseline_v0','baseline_v2','baseline_v3','candidate_v0','candidate_v2','candidate_v3']
    summaries = {rep:{arm:_summary([r for r in rows if r['representation']==rep],arm)
                      for arm in arms} for rep in ('raw','canonical','semantic')}
    return dict(classification='AUTHORED_ENGINEERING_CHECK_NOT_GOLD', model_id=MODEL_ID,
        revision=MODEL_REVISION, tokenizer=actual.tokenizer.name_or_path,
        runtime_id2label=actual.model.config.id2label, rows=rows, summaries=summaries,
        diagnostic=diagnostic, actual_inferences=backend.rows, source_pins=pins,
        timing_note='Shared cached actual logits ensure parity; arm timings are not independent inference latency.')


def check(output):
    manifest = json.loads((output/'manifest.json').read_text())
    for name, digest in manifest['files'].items():
        if hashlib.sha256((output/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('artifact_drift')
    for name, digest in manifest['sources'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('source_drift')
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    if args.check:
        check(args.output); print('PASS archive integrity'); return
    if args.output.parent.resolve() != (ROOT/'experiments').resolve():
        raise ValueError('synthetic_experiments_directory_required')
    args.output.mkdir(exist_ok=False)
    result=payload(args.output)
    (args.output/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    manifest=dict(files={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in args.output.iterdir()},sources=result['source_pins'])
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    check(args.output)
    print(json.dumps(result['summaries'],indent=2))

if __name__=='__main__': main()
