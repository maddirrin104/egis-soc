"""Private token-level replay of archived36; no inference, tuning or label edits."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from transformers import AutoTokenizer, AutoConfig
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION
from egis_soc.development_retrieval import _passage
from egis_soc.pds01.accepted_development import load_accepted_development_events
from v4_research import private_new, sha
from nca_benchmark_v1 import write


def token_trace(tokenizer, premise, hypothesis):
    before = tokenizer(premise, hypothesis, truncation=False, return_offsets_mapping=True)
    after = tokenizer(premise, hypothesis, truncation=True, max_length=512,
                      return_offsets_mapping=True)
    kept = Counter((s, t, tuple(o)) for s, t, o in zip(
        after.sequence_ids(), after['input_ids'], after['offset_mapping']) if s is not None)
    tokens = []
    for s, t, o in zip(before.sequence_ids(), before['input_ids'], before['offset_mapping']):
        if s is None:
            continue
        key = (s, t, tuple(o))
        retained = kept[key] > 0
        if retained:
            kept[key] -= 1
        tokens.append({'sequence': s, 'token_id': t, 'offset': list(o), 'retained': retained})
    fields = []
    offset = 0
    for line in premise.splitlines(keepends=True):
        end = offset + len(line.rstrip('\n'))
        relevant = [t for t in tokens if t['sequence'] == 0 and t['offset'][1] > offset
                    and t['offset'][0] < end]
        fields.append({'field': line.split(':', 1)[0] if ':' in line else 'separator',
                       'span': [offset, end], 'tokens': len(relevant),
                       'lost_tokens': sum(not t['retained'] for t in relevant)})
        offset += len(line)
    return {'tokens_before': len(before['input_ids']), 'tokens_after': len(after['input_ids']),
            'premise_tokens': sum(t['sequence'] == 0 for t in tokens),
            'hypothesis_tokens': sum(t['sequence'] == 1 for t in tokens),
            'premise_lost': sum(t['sequence'] == 0 and not t['retained'] for t in tokens),
            'hypothesis_lost': sum(t['sequence'] == 1 and not t['retained'] for t in tokens),
            'tokens': tokens, 'fields': fields}


def run(root, dataset, output, public):
    manifest = json.loads((dataset / 'manifest.json').read_bytes())
    for name, digest in manifest['files_sha256'].items():
        if sha(dataset / name) != digest:
            raise ValueError('archive_drift')
    private_new(root, output)
    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION,
                                       local_files_only=True, trust_remote_code=False)
    config = AutoConfig.from_pretrained(MODEL_ID, revision=MODEL_REVISION, local_files_only=True)
    loaded = {}; rows = []; field_loss = Counter(); lengths = []
    for case in json.loads((dataset / 'cases.json').read_bytes()):
        group = case['group']
        if group not in loaded:
            loaded[group] = load_accepted_development_events(root / 'reviewed-development-v1',
                                                             root / 'development-provisional-v1', group)
        data = loaded[group]
        events = [data.resolve(eid, incident_id=data.incident_id, tenant_id=data.tenant_id)
                  for eid in case['parent_record_ids']]
        premise = '\n---\n'.join(_passage(e) for e in events)
        trace = token_trace(tok, premise, case['claim'])
        row = dict(pair_id=case['pair_id'], kind=case['kind'], **trace,
                   premise=premise, hypothesis=case['claim'],
                   evidence_ids=case['parent_record_ids'],
                   fields_not_serialized=['evidence_id', 'source_ref', 'raw_sha256', 'timestamp_utc'])
        write(output / (case['pair_id'] + '.json'), row)
        lengths.append(trace['tokens_before'])
        field_loss.update(f['field'] for f in trace['fields'] if f['lost_tokens'])
        rows.append({k:v for k,v in row.items() if k not in {'premise','hypothesis','tokens','fields','evidence_ids'}})
    result = {'scope': 'EXPOSED_ARCHIVED36_DEVELOPMENT_DIAGNOSTIC_NOT_FRESH_EVALUATION',
              'model_id': MODEL_ID, 'model_revision': MODEL_REVISION,
              'tokenizer_class': type(tok).__name__, 'model_max_length': tok.model_max_length,
              'max_position_embeddings': config.max_position_embeddings,
              'truncation_strategy': 'longest_first', 'truncation_side': tok.truncation_side,
              'pair_special_tokens': tok.num_special_tokens_to_add(pair=True),
              'special_tokens': tok.special_tokens_map, 'n':len(rows),
              'lengths_sorted':sorted(lengths), 'truncated_n':sum(r['premise_lost'] > 0 or r['hypothesis_lost'] > 0 for r in rows),
              'hypothesis_truncated_n':sum(r['hypothesis_lost'] > 0 for r in rows),
              'lost_tokens_total':sum(r['premise_lost']+r['hypothesis_lost'] for r in rows),
              'lost_field_occurrences':dict(field_loss), 'rows':rows,
              'supporting_span_gold': 'NONE: field/token loss measured; semantic support/negation/conflict loss requires source review',
              'retrieval': 'FIXED_CITED_EVIDENCE_REPLAY_NOT_A_RETRIEVAL_TEST',
              'dataset_manifest_sha256':sha(dataset/'manifest.json')}
    write(output/'summary.json',result)
    write(output/'manifest.json',{'files_sha256':{p.name:sha(p) for p in output.iterdir()}})
    write(public,result)
    print(json.dumps({k:result[k] for k in ('n','lengths_sorted','truncated_n','hypothesis_truncated_n','lost_tokens_total','lost_field_occurrences')}))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','dataset','output','public'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();run(a.root,a.dataset,a.output,a.public)
