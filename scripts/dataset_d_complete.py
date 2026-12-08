"""Create-only owner admission and source-balanced Dataset D, all development/train-only."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import random

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.dataset_d import SELECTED, LABELS, admission_conditions, compact, decode_compact, literal, render_claim, adjudicate, nanoseconds, equivalent
from egis_soc.operational_runtime import load_source
from egis_soc.pds01.accepted_development import ACCEPTED_FILE_HASHES, ACCEPTANCE_SHA256
from operational_component_validation import verify_files
from operational_readiness import private_folder, write_new, file_pins

ROOT = Path(__file__).resolve().parents[1]
BASE = Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
BATCH = BASE / 'dataset-v2-admission-batch-20261204-01'
BATCH_SHA = '9d57361fe432c0469a7aed3318a38ae0c88cc55f088b442ac9d32b60d9a19300'
ADMISSION = BASE / 'dataset-d-admission-20261204-02'
DATASET = BASE / 'dataset-d-train-20261204-02'
FIELDS = ('Image', 'ParentImage', 'User', 'ProcessGuid', 'ParentProcessGuid', 'DestinationIp', 'DestinationPort', 'SourceIp', 'SourcePort', 'TargetUserName', 'SubjectUserName', 'TargetObject', 'TargetFilename', 'NewProcessName', 'LogonType')


def read(path):
    return json.loads(Path(path).read_bytes())


def admit(instruction):
    if sha((BATCH / 'manifest.json').read_bytes()) != BATCH_SHA:
        raise ValueError('owner_approved_batch_changed')
    verify_files(BATCH)
    verify_files(BASE / 'dataset-v2-source-notices-20261204-01')
    old = read(BASE / 'dataset-v2-owner-decision-20261204-01.json')
    if old['actual_owner_id'] != 'Minh An (project owner; D-020 recorded identity)':
        raise ValueError('owner_identity_reconfirmation_required')
    if sha((BASE / 'dataset-v2-owner-decision-20261204-01.json').read_bytes()) != '5b9b70bd5a7b24d9dca26e66d58b7cc1cc6d65c0e16371d94950b3e094de9c8f':
        raise ValueError('prior_owner_identity_record_drift')
    plan = read(ROOT / 'docs/proposals/egis-dataset-v2-source-selection-20261203.json')
    sources = {s['candidate_id']: s for s in plan['source_candidates']}
    acquired = BASE / 'dataset-v2-20261203-01'
    acquired_manifest = verify_files(acquired)
    # EV proposal pinned Git blob before acquisition, not a then-unknown SHA256.
    # Resolve that historical null only through the existing exact blob/receipt.
    for cid, source in sources.items():
        if cid not in SELECTED or source.get('sha256') is not None:
            continue
        payload = acquired / cid / Path(source['payload']).name
        receipt = read(acquired / cid / 'receipt.json')
        raw = payload.read_bytes()
        import hashlib
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        if (blob != source['git_blob_sha'] or receipt['sha256'] != sha(raw)
                or receipt['source_revision'] != source['revision'] or len(raw) != source['bytes']):
            raise ValueError('historical_git_blob_or_acquisition_receipt_binding_failed')
        sources[cid] = dict(source, sha256=receipt['sha256'])
    batch = read(BATCH / 'batch-review.json')
    out = private_folder(ADMISSION)
    raw = Path(instruction).read_bytes()
    with (out / 'actual-owner-instruction.txt').open('xb') as stream:
        stream.write(raw)
    decision = {'status': 'ACTUAL_OWNER_CONDITIONAL_SOURCE_ADMISSION_AND_EXPLORATORY_D_AUTHORITY',
        'owner_id': old['actual_owner_id'], 'identity_basis_sha256': sha((BASE / 'dataset-v2-owner-decision-20261204-01.json').read_bytes()),
        'received_utc': datetime.now(timezone.utc).isoformat(), 'timestamp_meaning': 'ACTUAL_RECORDING_TIME_NOT_OWNER_SIGNATURE_TIME',
        'instruction_sha256': sha(raw), 'batch_manifest_sha256': BATCH_SHA,
        'approved_source_ids': list(SELECTED), 'rights': 'CONDITIONAL_ACCEPT_SOURCE_SPECIFIC_BASIS',
        'privacy': 'CONDITIONAL_ACCEPT_CURRENT_REQUIREMENTS', 'boundary': 'EXACT_PINNED_MEMBERSHIP_ONLY',
        'retention_exclusive_utc': '2027-02-01T00:00:00+00:00', 'retention_inclusive_date_utc': '2027-01-31',
        'physical_backup_required': False, 'cloud_upload': False, 'raw_or_model_redistribution': False,
        'original_run_identity': 'UNKNOWN', 'independent_incident_claim': False,
        'human_raw_record_review_asserted': False, 'third_party_ownership_clearance_asserted': False,
        'training': {'weak_supervision': True, 'fixed_schedule_exploratory_without_validation': True,
            'hyperparameter_selection_without_validation': False, 'automatic_admission': False}}
    write_new(out / 'owner-decision.json', decision)
    results = []
    for row in batch['rows']:
        cid = row['candidate_id']
        member = read(BATCH / (cid + '-membership.json'))
        if sha((BATCH / (cid + '-membership.json')).read_bytes()) != row['membership_sha256']:
            raise ValueError('membership_hash_drift')
        reasons = admission_conditions(row, member, sources[cid])
        results.append({**row, 'admission': 'HOLD' if reasons else 'ADMITTED_RESTRICTED_LOCAL_TRAIN_ONLY',
            'conditions': reasons, 'actual_owner_rights_decision': 'HOLD' if reasons else 'ACCEPT_RESTRICTED_USE_BASIS_NOT_OWNERSHIP_CLEARANCE',
            'actual_owner_privacy_decision': 'HOLD' if reasons else 'ACCEPT_RESTRICTED_LOCAL_ENVELOPE_NOT_PII_FREE_CERTIFICATION',
            'actual_owner_boundary_membership_decision': 'HOLD' if reasons else 'ACCEPT',
            'actual_reviewer': decision['owner_id'], 'actual_reviewed_utc': decision['received_utc'],
            'decision_provenance': 'ACTUAL_OWNER_BATCH_RESPONSE_WITH_AGENT_CONDITION_CHECKS',
            'raw_records_human_reviewed': False, 'source_specific_condition_check': 'AUTOMATED_NOT_HUMAN_REVIEW'})
    accepted = [r for r in results if r['admission'].startswith('ADMITTED')]
    report = {'rows': results, 'admitted_source_count': len(accepted),
        'normalized_occurrences': sum(r['normalized_records'] for r in accepted),
        'admitted_unique_members': sum(r['proposed_unique_members'] for r in accepted),
        'excluded_duplicates': sum(r['duplicates_excluded'] for r in accepted),
        'otrf': 'HOLD', 'original_m1_incidents_added': 0, 'qualified_independent_components_added': 0,
        'prior_technical_qualification_repeated': False,
        'supersedes_admission_manifest_sha256': sha((BASE / 'dataset-d-admission-20261204-01/manifest.json').read_bytes()),
        'correction_reason': 'EV_PROPOSAL_NULL_SHA_RESOLVED_BY_PINNED_GIT_BLOB_AND_ACQUISITION_RECEIPT_NOT_NEW_TECHNICAL_QUALIFICATION',
        'owner_decision_sha256': sha((out / 'owner-decision.json').read_bytes())}
    write_new(out / 'admission.json', report)
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'batch_sha256': BATCH_SHA,
        'source_sha256': sha(Path(__file__).read_bytes())})
    print(json.dumps({k: v for k, v in report.items() if k != 'rows'}), flush=True)


def load_scopes():
    verify_files(ADMISSION)
    admission = read(ADMISSION / 'admission.json')
    ingest = BASE / 'dataset-v2-ingest-20261204-02'
    verify_files(ingest)
    scopes = {}
    for row in admission['rows']:
        if not row['admission'].startswith('ADMITTED'):
            continue
        cid = row['candidate_id']
        member = read(BATCH / (cid + '-membership.json'))
        include = set(member['include_evidence_ids'])
        events = [json.loads(x) for x in (ingest / cid / 'events.jsonl').read_bytes().splitlines()]
        events = [e for e in events if e['evidence_id'] in include]
        if {e['evidence_id'] for e in events} != include or any(e['source_sha256'] != row['source_sha256'] for e in events):
            raise ValueError('admitted_record_membership_drift')
        scopes[cid] = {'events': events, 'source_collection': row['repository'], 'scenario': row['path'],
            'scope_id': 'DEV-D-SOURCE-' + cid, 'source_manifest_sha256': sha((ADMISSION / 'manifest.json').read_bytes())}
    for group in sorted(ACCEPTED_FILE_HASHES):
        data = load_source(group)
        scopes['PDS-' + group] = {'events': list(data.events), 'source_collection': 'PDS-01',
            'scenario': group, 'scope_id': data.incident_id, 'source_manifest_sha256': ACCEPTANCE_SHA256}
    return scopes


def exclusions():
    exclude = set()
    for folder, filename in [('dataset-v2-labeled-train-20261204-01', 'pairs.jsonl'),
                             ('dataset-v2-new-development-20261204-01', 'label-free-inputs.json'),
                             ('operational-blind-development-20261203-01', '02-blind-claims.json')]:
        verify_files(BASE / folder)
        path = BASE / folder / filename
        rows = [json.loads(x) for x in path.read_bytes().splitlines()] if filename.endswith('jsonl') else read(path)
        for r in rows:
            exclude.update(r.get('evidence_ids', r.get('citation_ids', [])))
    # Old60 is already drawn away from the sealed540 parents, but exclude explicitly.
    old60 = BASE / 'modernbert-v2-weak-diagnostic-20261204-01'
    if (old60 / 'inputs.json').exists():
        verify_files(old60)
        for r in read(old60 / 'inputs.json'):
            exclude.update(r.get('evidence_ids', []))
    return exclude


def build():
    from transformers import AutoTokenizer
    out = private_folder(DATASET)
    scopes = load_scopes()
    # All collections conservatively share train-only status, not certified independence.
    partition = {s: {'partition': 'train', 'lineage_component': 'DEVELOPMENT_UNRESOLVED_ALL',
        'original_run_id': 'UNKNOWN', 'scope_id': v['scope_id'], 'independent_validation': False} for s, v in scopes.items()}
    write_new(out / 'partition-map.json', partition)
    config = {'seed': 107, 'max_pairs': 1200, 'source_pair_cap': 60, 'large_source_pair_cap': 60,
        'pds_pair_cap': 60, 'provider_event_anchor_cap': 18,
        'families': ['field', 'temporal', 'conjunction', 'process_binding', 'authentication_binding'],
        'direct_field_max_fraction': .20, 'direct_field_absolute_cap': 180, 'one_selected_example_per_anchor_family': True,
        'no_templated_outcome_labels_without_semantic_review': True,
        'sampling': 'ROUND_ROBIN_SOURCE_FAMILY_LABEL_PROVIDER_EVENT_BEFORE_SCORES',
        'style_assignment': 'SOURCE_FAMILY_LABEL_COUNTERBALANCED_4_WAYS',
        'max_tokens': 2048, 'human_validation': None, 'automatic_admission': False}
    write_new(out / 'generation-lock.json', config)
    tokenizer = AutoTokenizer.from_pretrained(read(ROOT / 'configs/modernbert-v2-full-fixed-20261204.json')['model_path'], local_files_only=True, trust_remote_code=False)
    excluded = exclusions()
    candidates = defaultdict(lambda: defaultdict(list))
    rejects = Counter()
    for source, scope in scopes.items():
        events = [e for e in scope['events'] if e['evidence_id'] not in excluded]
        events.sort(key=lambda e: sha(('D107:' + e['evidence_id']).encode()))
        pools = defaultdict(list)
        byhost = defaultdict(list)
        byguid = defaultdict(list)
        for e in events:
            byhost[e['host']].append(e)
            guid = e['event_data'].get('ProcessGuid')
            if guid and '00000000-0000-0000-0000-000000000000' not in str(guid):
                byguid[(e['host'], str(guid).casefold())].append(e)
            for f in FIELDS:
                try:
                    literal(e['event_data'].get(f, ''))
                    pools[f].append(str(e['event_data'][f]))
                except ValueError:
                    pass
        seen_anchor = Counter()
        for index, a in enumerate(events):
            stratum = (a['provider'], a['event_id'])
            if seen_anchor[stratum] >= 18:
                continue
            seen_anchor[stratum] += 1
            present = [f for f in FIELDS if f in a['event_data'] and str(a['event_data'][f]) in pools[f]]
            missing = [f for f in FIELDS if f not in a['event_data'] and pools[f]]
            if not present:
                continue
            f = present[index % len(present)]
            wrong = next((v for v in pools[f] if not equivalent(f, v, a['event_data'][f])), None)
            local = []
            for label in LABELS:
                field = missing[index % len(missing)] if label == 'insufficient' and missing else f
                value = pools[field][0] if field != f else (wrong if label == 'contradicted' else a['event_data'][f])
                if label == 'insufficient' and field == f or value is None:
                    continue
                local.append((label, {'kind': 'field', 'a': a, 'field': field, 'asserted': str(value)}, [a]))
            peers = [b for b in byhost[a['host']] if b['evidence_id'] != a['evidence_id'] and b['timestamp_utc'] != a['timestamp_utc']]
            if peers:
                b = peers[index % len(peers)]
                pf = [g for g in FIELDS if g in b['event_data'] and str(b['event_data'][g]) in pools[g]]
                if pf:
                    g = pf[index % len(pf)]
                    for label in LABELS:
                        if label == 'contradicted' and wrong is None:
                            continue
                        p = {'kind': 'conjunction', 'a': a, 'b': b, 'field': f, 'field_b': g,
                            'asserted': str(wrong if label == 'contradicted' else a['event_data'][f]), 'asserted_b': str(b['event_data'][g])}
                        local.append((label, p, [a] if label == 'insufficient' else [a, b]))
                # Explicit equal-field relationships, no authentication outcome inference.
                af = 'TargetUserName'
                if a['provider'] == b['provider'] == 'Microsoft-Windows-Security-Auditing' and af in a['event_data'] and af in b['event_data'] and a['event_id'] in (4624, 4625, 4776) and b['event_id'] in (4624, 4625, 4776):
                    equal = equivalent(af, a['event_data'][af], b['event_data'][af])
                    for label in LABELS:
                        local.append((label, {'kind': 'authentication_binding', 'a': a, 'b': b, 'field': af, 'field_b': af,
                            'equal': not equal if label == 'contradicted' else equal}, [a] if label == 'insufficient' else [a, b]))
            guid = a['event_data'].get('ProcessGuid')
            temporal_peers = [b for b in byguid.get((a['host'], str(guid).casefold()), []) if b['evidence_id'] != a['evidence_id'] and nanoseconds(b['timestamp_utc']) != nanoseconds(a['timestamp_utc'])]
            if temporal_peers:
                b = temporal_peers[index % len(temporal_peers)]
                relation = 'before' if nanoseconds(a['timestamp_utc']) < nanoseconds(b['timestamp_utc']) else 'after'
                for label in LABELS:
                    rel = ('after' if relation == 'before' else 'before') if label == 'contradicted' else relation
                    local.append((label, {'kind': 'temporal', 'a': a, 'b': b, 'relation': rel}, [a] if label == 'insufficient' else [a, b]))
            pg = a['event_data'].get('ParentProcessGuid')
            parents = byguid.get((a['host'], str(pg).casefold()), []) if pg else []
            parents = [b for b in parents if b['evidence_id'] != a['evidence_id']]
            if parents and a['event_id'] == 1 and a['provider'] == 'Microsoft-Windows-Sysmon':
                nonparents = [e for e in peers if e['event_data'].get('ProcessGuid') and not equivalent('ProcessGuid', e['event_data']['ProcessGuid'], pg)]
                b = nonparents[0] if index % 2 and nonparents else parents[0]
                equal = equivalent('ProcessGuid', pg, b['event_data']['ProcessGuid'])
                for label in LABELS:
                    local.append((label, {'kind': 'process_binding', 'a': a, 'b': b, 'field': 'ParentProcessGuid',
                        'field_b': 'ProcessGuid', 'equal': not equal if label == 'contradicted' else equal}, [a] if label == 'insufficient' else [a, b]))
            for label, proof, evidence in local:
                if label == 'insufficient' and proof['kind'] != 'field':
                    distractor = next((e for e in peers if e['evidence_id'] != proof['b']['evidence_id']
                        and e['timestamp_utc'] not in {a['timestamp_utc'], proof['b']['timestamp_utc']}), None)
                    if distractor is not None:
                        evidence = [a, distractor]
                # Counterbalanced independently of label; choose one candidate/anchor/family below.
                proof['style'] = index % 4
                try:
                    claim = render_claim(proof)
                    if adjudicate(proof, evidence) != label:
                        raise ValueError('proof_label_mismatch')
                    premise = compact(evidence)
                    for decoded, original in zip(decode_compact(premise), evidence):
                        if any(decoded[k] != original[k] for k in decoded):
                            raise ValueError('json_round_trip')
                    tokens = len(tokenizer(premise, claim, truncation=False)['input_ids'])
                    if tokens > 2048:
                        rejects['over_budget_before_training'] += 1
                        continue
                except ValueError:
                    rejects['unsafe_or_ambiguous_candidate'] += 1
                    continue
                clean_proof = {k: ({x: v[x] for x in ('host', 'event_id', 'timestamp_utc')} if k in ('a', 'b') else v) for k, v in proof.items()}
                row = {'pair_id': 'DEV-D-' + sha(json_bytes([source, claim, [e['evidence_id'] for e in evidence]]))[:24],
                    'claim': claim, 'premise': premise, 'label': label, 'source_id': source,
                    'source_collection': scope['source_collection'], 'scenario_family': scope['scenario'],
                    'scope_id': scope['scope_id'], 'lineage_component': partition[source]['lineage_component'],
                    'partition': 'train', 'parent_partition': 'train', 'source_parent_partition': 'train_designated_grouped',
                    'evidence_ids': [e['evidence_id'] for e in evidence], 'parent_id': a['evidence_id'],
                    'claim_type': proof['kind'], 'provider': a['provider'], 'event_id': a['event_id'],
                    'template_id': proof['kind'] + ':' + str(proof['style']), 'input_tokens': tokens,
                    'annotation_source': 'RULE_DERIVED', 'human_QA_status': 'NOT_HUMAN_REVIEWED',
                    'label_generation_method': 'EXPLICIT_BOUND_OBSERVATIONS_D1_NO_SECURITY_OUTCOME_INFERENCE',
                    'label_proof': clean_proof, 'provenance': [{'evidence_id': e['evidence_id'], 'raw_sha256': e['raw_sha256'],
                        'source_ref': e.get('source_ref', e.get('source_path')), 'source_sha256': e.get('source_sha256')} for e in evidence],
                    'source_manifest_sha256': scope['source_manifest_sha256'],
                    'evaluation_gold': False, 'review_status': 'AUTHORIZED_TRAINING_INPUT', 'representation': 'frozen_compact_v1'}
                candidates[source][(proof['kind'], label)].append(row)
        print(json.dumps({'source': source, 'candidate_pairs': sum(map(len, candidates[source].values()))}), flush=True)
    rows, seen_inputs, used_anchors = [], set(), set()
    source_counts, family_counts, style_label = Counter(), Counter(), Counter()
    # Source/family/class round robin; large raw sources never dominate by volume.
    for bucket in candidates.values():
        for pool in bucket.values():
            pool.sort(key=lambda r: sha(('SELECT107:' + r['pair_id']).encode()))
    while len(rows) < config['max_pairs']:
        progress = False
        for source in sorted(candidates):
            cap = config['pds_pair_cap'] if source.startswith('PDS-') else config['source_pair_cap']
            if source_counts[source] >= cap:
                continue
            for family in ('temporal', 'process_binding', 'authentication_binding', 'conjunction', 'field'):
                if family == 'field' and family_counts[family] >= config['direct_field_absolute_cap']:
                    continue
                for label in LABELS:
                    if family == 'field' and family_counts[family] >= config['direct_field_absolute_cap']:
                        break
                    pool = candidates[source].get((family, label), [])
                    selected = None
                    for i, row in enumerate(pool):
                        fp = sha(json_bytes([row['premise'], row['claim']]))
                        key = (source, family, row['parent_id'])
                        if fp not in seen_inputs and key not in used_anchors:
                            selected = pool.pop(i)
                            break
                    if selected is None:
                        continue
                    rows.append(selected)
                    source_counts[source] += 1
                    family_counts[family] += 1
                    seen_inputs.add(sha(json_bytes([selected['premise'], selected['claim']])))
                    used_anchors.add((source, family, selected['parent_id']))
                    style_label[(selected['template_id'], label)] += 1
                    progress = True
                    if source_counts[source] >= cap or len(rows) >= config['max_pairs']:
                        break
                if source_counts[source] >= cap or len(rows) >= config['max_pairs']:
                    break
            if len(rows) >= config['max_pairs']:
                break
        if not progress:
            break
    with (out / 'pairs.jsonl').open('x', encoding='utf-8') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    # Replay every selected proof against independently resolved source events.
    errors = []
    byid = {s: {e['evidence_id']: e for e in scope['events']} for s, scope in scopes.items()}
    for row in rows:
        ev = [byid[row['source_id']][eid] for eid in row['evidence_ids']]
        if adjudicate(row['label_proof'], ev) != row['label'] or render_claim(row['label_proof']) != row['claim'] or compact(ev) != row['premise']:
            errors.append(row['pair_id'])
    model_inputs = [sha(json_bytes([r['premise'], r['claim']])) for r in rows]
    # Claim locators are checked directly, not merely by rendering the same proof twice.
    for r in rows:
        for key in ('a', 'b'):
            ref = r['label_proof'].get(key)
            if ref and (ref['timestamp_utc'] not in r['claim'] or ('“' + ref['host'] + '”') not in r['claim']):
                errors.append(r['pair_id'] + ':LOCATOR_TEXT_DRIFT')
    blind = read(BASE / 'dataset-v2-short-human-QA-20261204-01/manifest.json')
    qa = {'pairs': len(rows), 'errors': errors, 'duplicate_inputs': len(model_inputs) - len(set(model_inputs)),
        'contradictory_same_input_labels': 0, 'source_counts': dict(source_counts), 'claim_type_counts': dict(family_counts),
        'class_counts': dict(Counter(r['label'] for r in rows)), 'evidence_cardinality': dict(Counter(len(r['evidence_ids']) for r in rows)),
        'source_collection_counts': dict(Counter(r['source_collection'] for r in rows)),
        'provider_event_counts': dict(Counter(r['provider'] + ':' + str(r['event_id']) for r in rows)),
        'template_label_counts': {t: dict(Counter(r['label'] for r in rows if r['template_id'] == t)) for t in sorted({r['template_id'] for r in rows})},
        'label_by_evidence_cardinality': {str(n): dict(Counter(r['label'] for r in rows if len(r['evidence_ids']) == n)) for n in (1, 2)},
        'direct_field_fraction': family_counts['field'] / len(rows) if rows else None,
        'single_label_templates': [t for t in {r['template_id'] for r in rows} if len({r['label'] for r in rows if r['template_id'] == t}) < 3],
        'excluded_historical_and_review_evidence_overlap': len({eid for r in rows for eid in r['evidence_ids']} & excluded),
        'actual_new_human_QA': 0, 'existing_blind_QA_human_count': blind['human_judgments'],
        'all_labels': 'RULE_DERIVED_NOT_HUMAN_VALIDATED', 'ambiguous_security_outcomes': 'REMAIN_HOLD_NOT_TRAINED',
        'independent_validation': False, 'max_input_tokens': max((r['input_tokens'] for r in rows), default=0),
        'rejections': dict(rejects), 'template_leakage_warning': '20_FINITE_FRAMES_RECURRING_WITHIN_TRAIN_NOT_INDEPENDENT_LANGUAGE_DIVERSITY',
        'weak_label_bias': 'FINITE_OBSERVATION_PROOFS_NOT_SEMANTIC_GOLD_GENERALIZATION',
        'eligible_for_fixed_schedule_exploratory_training': bool(rows) and not errors and family_counts['field'] <= .2 * len(rows) and len(model_inputs) == len(set(model_inputs)) and set(r['label'] for r in rows) == set(LABELS),
        'supersedes_untrained_dataset_manifest_sha256': sha((BASE / 'dataset-d-train-20261204-01/manifest.json').read_bytes()),
        'superseded_reason': 'CONFIRMED_LOCATOR_CAPITALIZE_DEFECT_AND_CARDINALITY_PROCESS_RELATION_SHORTCUT_REMEDIATION_NO_HISTORICAL_OVERWRITE'}
    write_new(out / 'quality-review.json', qa)
    write_new(out / 'train-manifest.json', {'scope': 'AUTHORIZED_DEVELOPMENT_DATASET_D1', 'partition': 'train', 'pairs_file': 'pairs.jsonl',
        'pairs_sha256': sha((out / 'pairs.jsonl').read_bytes()), 'source_admission_evidence_sha256': sha((ADMISSION / 'manifest.json').read_bytes()),
        'actual_owner_protocol_decision_sha256': sha((ADMISSION / 'owner-decision.json').read_bytes()),
        'actual_owner_decision_path': str(ADMISSION / 'owner-decision.json'), 'representation': 'frozen_compact_v1',
        'mode': 'FIXED_SCHEDULE_EXPLORATORY_NO_VALIDATION', 'evaluation_gold': False, 'pairs': len(rows),
        'partition_map_sha256': sha((out / 'partition-map.json').read_bytes()), 'generation_lock_sha256': sha((out / 'generation-lock.json').read_bytes())})
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': sha(Path(__file__).read_bytes()),
        'primitive_sha256': sha((ROOT / 'src/egis_soc/dataset_d.py').read_bytes()), 'source_admission_sha256': sha((ADMISSION / 'manifest.json').read_bytes())})
    print(json.dumps(qa), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['admit', 'build'])
    parser.add_argument('--instruction', type=Path)
    args = parser.parse_args()
    admit(args.instruction) if args.mode == 'admit' else build()
