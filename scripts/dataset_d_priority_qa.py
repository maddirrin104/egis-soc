"""Preliminary machine QA of the existing12, kept separate from blind human packet."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from egis_soc.dataset_d import decode_compact, equivalent, nanoseconds
from egis_soc.dataset_v2 import sha
from operational_component_validation import verify_files
from operational_readiness import private_folder, write_new, file_pins
from dataset_d_complete import BASE


def run():
    original = BASE / 'dataset-v2-short-human-QA-20261204-01'
    verify_files(original)
    rows = json.loads((original / 'actual-review-template.json').read_bytes())['rows']
    out = private_folder(BASE / 'dataset-d-priority12-preliminary-20261204-01')
    results = []
    for i, row in enumerate(rows, 1):
        events = decode_compact(row['premise'])
        claim = row['claim']
        if i <= 4:
            times = re.findall(r'\d{4}-\d\d-\d\dT[\d:.]+[+-]\d\d:\d\d', claim)
            relation = 'before' if ' before ' in claim else 'after'
            endpoints = [[e for e in events if e['timestamp_utc'] == t] for t in times]
            if len(times) != 2 or any(len(e) != 1 for e in endpoints):
                proposal, reason = 'insufficient', 'Claim requires two bound observation endpoints; fixed evidence does not provide both.'
            else:
                actual = 'before' if nanoseconds(times[0]) < nanoseconds(times[1]) else 'after'
                proposal = 'supported' if actual == relation else 'contradicted'
                reason = 'Exact observation timestamp ordering under the fixed host/event/entity scope; not physical causality.'
            spans = [{'evidence_id': eid, 'fields': ['timestamp_utc', 'host', 'event_id', 'data.ProcessGuid']}
                     for eid in row['evidence_ids']]
            convention = 'EXPLICIT_OBSERVATION_TIMESTAMPS'
        elif i <= 10:
            match = re.search(r'(?P<field>User|Image|ParentImage|ProcessGuid)(?: as |\s*=)(?P<value>"(?:\\.|[^"\\])*")', claim)
            if not match:
                raise ValueError('existing_QA_claim_parse_failed')
            field = match['field']
            value = json.loads(match['value'])
            actual = events[0]['event_data'].get(field)
            proposal = 'insufficient' if actual is None else ('supported' if equivalent(field, actual, value) else 'contradicted')
            reason = 'Canonical source field comparison after exactly one JSON decode; historical literal-quote semantics still require human convention adjudication.'
            spans = [{'evidence_id': row['evidence_ids'][0], 'field': 'data.' + field,
                      'field_present': actual is not None,
                      'canonical_value_sha256': sha(str(actual).encode()) if actual is not None else None}]
            convention = 'CONDITIONAL_ON_JSON_STRING_SEMANTICS_NOT_HUMAN_APPROVAL'
        else:
            proposal = 'insufficient'
            reason = 'AI preliminary reading: fixed process/network observation alone does not establish successful host compromise or causation; actual semantic adjudication still required.'
            spans = [{'evidence_id': row['evidence_ids'][0], 'fields': ['host', 'event_id', 'timestamp_utc', 'data.Image'],
                      'security_outcome_reference': 'NO_EXPLICIT_SUCCESSFUL_COMPROMISE_FIELD_IN_FIXED_RECORD'}]
            convention = 'AI_ASSISTED_OUTCOME_INTERPRETATION_HOLD_NOT_TRAINING'
        results.append({'pair_id': row['pair_id'], 'original_case_number': i, 'preliminary_label': proposal,
            'annotation_source': 'AI_ASSISTED' if i > 10 else 'RULE_DERIVED', 'reason': reason,
            'evidence_spans': spans, 'interpretation': convention, 'actual_human_label': None,
            'actual_human_reviewer': None, 'actual_human_reviewed_utc': None,
            'used_to_relabel_historical_data': False, 'used_for_operational_acceptance': False})
    write_new(out / 'preliminary.json', {'rows': results, 'actual_human_judgments': 0,
        'machine_preliminary_rows': len(results), 'recorded_utc': datetime.now(timezone.utc).isoformat(),
        'original_packet_manifest_sha256': sha((original / 'manifest.json').read_bytes()),
        'blind_packet_modified': False, 'human_semantic_items': [5, 6, 7, 8, 11, 12],
        'warning': 'PRELIMINARY_PROPOSALS_NOT_GOLD_NOT_HUMAN_LABELS_NOT_DATASET_CERTIFICATION'})
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': sha(Path(__file__).read_bytes())})
    print(json.dumps({'existing_cases_preliminarily_checked': len(results), 'new_human_judgments': 0,
        'blind_packet_changed': False, 'preliminary_labels_not_printed': True}), flush=True)


if __name__ == '__main__':
    run()
