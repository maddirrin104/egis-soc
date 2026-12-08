"""Archived eight-error audit only; never relabel, infer or tune a policy."""
import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path

from phase4_candidate_lock import PRIVATE, ROOT, read, sha, verify, write_new


def audit(lock):
    verify(lock)
    dataset = PRIVATE / 'phase3-fresh-20261203-01'
    cases = {row['pair_id']: row for row in read(dataset / 'cases.json')}
    inputs = read(dataset / 'inputs.json')
    ids = set(read(ROOT / 'experiments/phase3_selection_analysis_20261203.json')
              ['errors']['modernbert_2048_compact']['false_contradiction_ids'])
    errors = []
    for index, row in enumerate(inputs, 1):
        pid = row['pair_id']
        if pid not in ids:
            continue
        filename = f'pair-{index:03d}.json'
        v5 = read(PRIVATE / 'v5-seh-run-20261203-01' / filename)
        semantic = read(PRIVATE / 'phase3-run-20261203-01/modernbert' / filename)
        pred = semantic['arms']['modernbert_2048_compact']
        if (cases[pid]['reference'] != 'insufficient' or
                v5['arms']['V5_SEH']['prediction'] != 'contradicted' or
                pred['verdict'] != 'contradicted'):
            raise ValueError('archived_error_identity_drift')
        events = row['events']
        later = len(events) == 2 and datetime.fromisoformat(events[0]['timestamp_utc']) > datetime.fromisoformat(events[1]['timestamp_utc'])
        causal = row['kind'] == 'unproven_causal_relationship'
        errors.append(dict(pair_id=pid, kind=row['kind'], reference_status='NOT_GOLD_UNREVIEWED',
            reference='insufficient', prediction='contradicted',
            model_truncated=pred['token_diagnostics']['truncated'],
            retained_premise_fraction=pred['token_diagnostics']['retained_premise_fraction'],
            pointer_bearing=False, rule_state=v5['traces']['V5_SEH']['rule_state'],
            fallback_reason=v5['traces']['V5_SEH']['reason'],
            event_ids=[e['event_id'] for e in events],
            first_observation_later_than_second=later,
            first_is_process_creation=events[0]['event_id'] == 1,
            missing_relation_not_itself_refutation=causal,
            temporal_reference_ambiguity_priority=causal and later and events[0]['event_id'] == 1,
            human_adjudication_required=True, explicit_counter_evidence='NOT_HUMAN_ADJUDICATED',
            inference='CLASSIFICATION_OR_REFERENCE_AMBIGUITY_NOT_TRUNCATION;NO_POLICY_TUNING'))
    if len(errors) != 8:
        raise ValueError('exact_archived_eight_required')
    return dict(scope='ARCHIVED_EXPOSED_SELECTION_ERRORS_DIAGNOSTICS_ONLY_NOT_VALIDATION',
        errors=errors, taxonomy_counts=dict(Counter(e['kind'] for e in errors)),
        reference_labels_changed=False, candidate_changed=False, model_calls=0,
        policy_improvement_measured=False,
        source_pins={'selection_analysis': sha(ROOT / 'experiments/phase3_selection_analysis_20261203.json'),
                     'inputs': sha(dataset / 'inputs.json'), 'references': sha(dataset / 'cases.json')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    value = audit(read(args.lock))
    write_new(args.output, value)
    print(value['taxonomy_counts'])
