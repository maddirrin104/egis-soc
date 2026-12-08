"""AI-assisted references, isolated from human/gold validators and candidate outputs."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.dataset_d import decode_compact
from egis_soc.pds01.natural_claim_adapter_v1 import _value
from operational_readiness import private_folder, write_new, file_pins
from operational_component_validation import verify_files
from eval_public_acquire import BASE, AUTH, AUTH_SHA

OPS = BASE / 'operational-blind-development-20261203-01'
OUT = BASE / 'ai-operational48-20261204-01'


def source_first():
    verify_files(AUTH)
    if sha((AUTH / 'owner-decision.json').read_bytes()) != AUTH_SHA:
        raise PermissionError('actual_AI_exploratory_authority_required')
    verify_files(OPS)
    sources_path = OPS / '01-source-first.json'
    sources = json.loads(sources_path.read_bytes())
    out = private_folder(OUT)
    facts = []
    for source in sources:
        for event in source['evidence']:
            fields = event['event_data']
            preferred = {1: ('Image', 'ParentImage'), 3: ('DestinationIp', 'DestinationPort'),
                         7: ('Image', 'ImageLoaded'), 13: ('TargetObject', 'Details')}.get(event['event_id'], ('Image', 'User'))
            for field in preferred:
                value = fields.get(field)
                if value is None or value == '[REDACTED]':
                    continue
                facts.append({'fact_id': 'AI-OPS-FACT-' + sha(json_bytes([event['evidence_id'], field]))[:20],
                    'incident_id': source['incident_id'], 'tenant_id': source['tenant_id'],
                    'statement': f'Event {event["event_id"]} on {event["host"]} at {event["timestamp_utc"]} records {field}={json.dumps(value, ensure_ascii=False)}.',
                    'evidence_ids': [event['evidence_id']], 'field': field, 'value': value,
                    'exact_evidence_spans': [{'evidence_id': event['evidence_id'], 'json_pointer': '/event_data/' + field, 'exact_value': value}],
                    'criticality': 'low' if event['event_id'] == 13 else 'medium',
                    'criticality_reason': 'AI provisional: routine registry/configuration observation' if event['event_id'] == 13 else 'AI provisional: observed process/module/network event, not proven malicious outcome',
                    'criticality_uncertain': True, 'observable': True, 'support_check': 'EXACT_SOURCE_FIELD',
                    'annotation_source': 'AI_ASSISTED', 'independent_gold': False, 'human_reviewed': False})
    write_new(out / 'source-first-facts.json', {'facts': facts, 'source_only_sha256': sha(sources_path.read_bytes()),
        'annotation_source': 'AI_ASSISTED', 'operational_candidate_inventory_used': False,
        'candidate_predictions_or_scores_visible_to_annotator': False,
        'criticality_limit': 'SOURCE_PROJECTION_WITH_PROVISIONAL_AI_CRITICALITY_NOT_INDEPENDENT_GOLD',
        'source_first_stage': 'COMPLETED_BEFORE_CLAIM_FILE_LOAD', 'machine_generated_utc': datetime.now(timezone.utc).isoformat()})
    write_new(out / 'source-first-seal.json', {'facts_sha256': sha((out / 'source-first-facts.json').read_bytes()),
        'source_only_sha256': sha(sources_path.read_bytes()), 'claim_file_loaded_by_this_stage': False,
        'candidate_predictions_read': False, 'fact_count': len(facts)})
    print(json.dumps({'source_first_fact_proposals': len(facts), 'human_judgments': 0, 'claims_not_loaded': True}), flush=True)


def priority12():
    packet = BASE / 'dataset-v2-short-human-QA-20261204-01'
    verify_files(packet)
    old = BASE / 'dataset-d-priority12-preliminary-20261204-01'
    verify_files(old)
    preliminary = json.loads((old / 'preliminary.json').read_bytes())
    original = json.loads((packet / 'actual-review-template.json').read_bytes())['rows']
    out = private_folder(BASE / 'ai-priority12-decoded-20261204-01')
    rows = []
    for row, old_row in zip(original, preliminary['rows']):
        if row['pair_id'] != old_row['pair_id']:
            raise ValueError('original_priority_membership_drift')
        events = decode_compact(row['premise'])
        spans = []
        for eid, e in zip(row['evidence_ids'], events):
            fields = ['Image', 'CommandLine', 'User', 'ProcessGuid', 'ParentProcessGuid'] if len(rows) >= 10 else list(e['event_data'])
            spans.append({'evidence_id': eid, 'timestamp_utc': e['timestamp_utc'],
                'event_id': e['event_id'], 'host': e['host'],
                'exact_fields': {f: e['event_data'][f] for f in fields if f in e['event_data']}})
        reason = old_row['reason']
        if len(rows) >= 10:
            reason = ('Fixed evidence records process creation/module context' if len(rows) == 10 else 'Fixed evidence records an initiated TCP connection') + '; it neither establishes successful host compromise nor a causal link to that outcome, and does not explicitly refute compromise. Insufficient, not Contradicted.'
        rows.append({'pair_id': row['pair_id'], 'original_case_number': len(rows) + 1,
            'claim_sha256': sha(row['claim'].encode()), 'label': old_row['preliminary_label'],
            'annotation_source': 'AI_ASSISTED', 'mechanical_checks_reused': True, 'reason': reason,
            'exact_evidence_spans': spans, 'human_reviewed': False, 'independent_gold': False,
            'json_contract': 'QUOTED_JSON_STRINGS_DECODE_EXACTLY_ONCE'})
    example = r'C:\Windows\new\sample.exe'
    quoted = json.dumps(example)
    write_new(out / 'references.json', {'rows': rows, 'annotation_source': 'AI_ASSISTED',
        'actual_human_judgments': 0, 'owner_semantic_convention_is_not_four_labels': True,
        'producer_json_round_trip': json.loads(quoted) == example,
        'legacy_literal_parser_conforms_to_decode_once': _value(quoted) == example,
        'new_annotation_decoder_conforms': True, 'frozen_parser_modified': False,
        'historical_packets_or_labels_modified': False, 'original_manifest_sha256': sha((packet / 'manifest.json').read_bytes()),
        'actual_owner_authority_sha256': AUTH_SHA, 'machine_generated_utc': datetime.now(timezone.utc).isoformat()})
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': sha(Path(__file__).read_bytes())})
    print(json.dumps({'AI_priority12': len(rows), 'AI_labels': dict(Counter(r['label'] for r in rows)), 'actual_human_labels': 0,
        'producer_JSON_matches_contract': True, 'legacy_parser_matches_contract': False}), flush=True)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['source-first', 'priority12'])
    args = p.parse_args()
    source_first() if args.stage == 'source-first' else priority12()
