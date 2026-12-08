"""Create-only offline diagnosis. No inference, training, network or reserved data.

All case text, spans and quarantine locators stay in inherited private custody.
Public exports contain aggregates only. This does not produce evaluation gold.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import zipfile

from egis_soc.dataset_v2 import json_bytes, sha
from egis_soc.operational_quality import classification
from egis_soc.pds01.development_claim_contract_v1 import parse_observed_claim
from egis_soc.pds01.natural_claim_adapter_v1 import parse_clause
from operational_readiness import private_folder, write_new, file_pins
from eval_public_acquire import BASE, OUT as ACQUISITION
from eval_socbed_prepare_v2 import normalize, safe_member, CREDENTIAL
from eval_population_bridge import fingerprint
from remediation_actual_v3 import _operational_inventory, canonical_bytes

ROOT = Path(__file__).resolve().parents[1]
NAME = 'final-quality-diagnosis-20261205-01'
ARMS = ('original', 'frozen-v5', 'pilot', 'full-C', 'D-budget540')
INPUTS = ('ai-operational48-20261204-01', 'ai-operational48-matched-20261204-01',
          'ai-priority12-decoded-20261204-01', 'ai-RQ2-matched-20261204-01',
          'socbed-selection-qualification-20261204-02',
          'socbed-run-boundary-metadata-20261204-01', 'eval-population-bridge-20261204-01',
          'operational-blind-development-20261203-01',
          'dataset-v2-short-human-QA-20261204-01', 'priority12-actual-json-contract-20261204-01')


def read(path):
    return json.loads(Path(path).read_bytes())


def verify(folder):
    """Bind relative files only; never follow manifest paths outside an archive."""
    manifest = read(folder / 'manifest.json')
    pins = manifest.get('files_sha256', manifest.get('file_sha256'))
    if not isinstance(pins, dict):
        raise ValueError('explicit_archive_file_pins_required')
    for name, expected in pins.items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()) or sha(path.read_bytes()) != expected:
            raise ValueError('archive_pin_mismatch:' + folder.name + ':' + name)
    return sha((folder / 'manifest.json').read_bytes())


def ops_analysis():
    refs = read(BASE / INPUTS[0] / 'references.json')['rows']
    predictions = read(BASE / INPUTS[1] / 'predictions.json')
    claims = read(BASE / 'operational-blind-development-20261203-01/02-blind-claims.json')
    if not ([r['pair_id'] for r in refs] == [p['pair_id'] for p in predictions]
            == [c['pair_id'] for c in claims]):
        raise ValueError('exact_parent48_membership_required')
    rows = []
    for ref, pred, claim in zip(refs, predictions, claims):
        if ref['claim_sha256'] != sha(claim['text'].encode()):
            raise ValueError('original_claim_drift')
        rows.append({'pair_id': ref['pair_id'], 'AI_reference': ref['reference_label'],
            'atomicity': ref['atomicity'], 'ambiguity_flags': ref['ambiguity_flags'],
            'reference_reason': ref['reason'], 'evidence_count': len(claim['citation_ids']),
            'per_arm': pred['arms'], 'claim_sha256': ref['claim_sha256']})
    metrics, transitions = {}, {}
    for arm in ARMS:
        metrics[arm] = classification([r['reference_label'] for r in refs],
                                      [p['arms'][arm]['prediction'] for p in predictions])
        transitions[arm] = {source + '->' + target: [r['pair_id'] for r, p in zip(refs, predictions)
            if r['reference_label'] == source and p['arms'][arm]['prediction'] == target]
            for source in ('supported', 'contradicted', 'insufficient')
            for target in ('supported', 'contradicted', 'insufficient') if source != target}
    semantic = [p['arms'][arm]['semantic'] for p in predictions
                for arm in ('original', 'pilot', 'full-C', 'D-budget540')]
    summary = {'scope': 'EXPOSED_AI_PARENT48_NOT_ATOMIC_ACCEPTANCE', 'n': len(rows),
        'AI_prevalence': dict(Counter(r['reference_label'] for r in refs)),
        'metrics': metrics, 'transitions': transitions,
        'truncated_semantic_inputs': sum(s['token_diagnostics']['truncated'] for s in semantic),
        'semantic_input_count': len(semantic),
        'tokens_before_range': [min(s['token_diagnostics']['tokens_before'] for s in semantic),
                                max(s['token_diagnostics']['tokens_before'] for s in semantic)],
        'rule_reasons': dict(Counter(p['arms']['rule-only']['rule_reason'] for p in predictions)),
        'v5_route_reasons': dict(Counter(p['arms']['frozen-v5']['decision']['reason'] for p in predictions)),
        'policy_review_n_by_arm': {a: sum(p['arms'][a]['policy_review_required'] for p in predictions) for a in ARMS},
        'semantic_abstained_by_arm': {a: sum(p['arms'][a]['semantic']['abstained'] for p in predictions)
                                     for a in ('original', 'pilot', 'full-C', 'D-budget540')},
        'evidence_count_distribution': dict(Counter(len(c['citation_ids']) for c in claims)),
        'compound_parent_ids': [r['pair_id'] for r in refs if r['atomicity'] == 'requires_split'],
        'calibration': 'UNAVAILABLE_POLICY_REVIEW_IS_NOT_ABSTENTION',
        'causality_limits': ['REFERENCE_SEMANTICS_AI_NOT_HUMAN', 'NO_INPUT_ABLATION_RUN',
                            'NO_CONFIRMED_TRAINING_DISTRIBUTION_CAUSAL_EFFECT'],
        'candidate_selected': None, 'formal_metrics': None}
    return summary, rows, refs, claims


def rq2_analysis():
    annotated = read(BASE / INPUTS[3] / 'annotations-and-coverage.json')
    facts = {f['fact_id']: f for f in read(BASE / INPUTS[3] / 'source-first-facts.json')['facts']}
    sources = read(BASE / 'eval-population-bridge-20261204-01/RQ2-source-only.json')['sources']
    old_summary = read(ROOT / 'experiments/accelerated_research_20261202/rq2-summary.json')
    results, unseen, receipts = [], [], {}
    for source in sources:
        folder = BASE / source['archive']
        expected = old_summary['archive_manifest_sha256'][folder.name]
        if verify(folder) != expected or expected != source['archive_manifest_sha256']:
            raise ValueError('exact_ten_archive_binding_required')
        receipts[folder.name] = expected
        result = read(folder / 'result.json')
        if sha(canonical_bytes(result['s2_fork'])) != result['s3']['s2_fork_sha256']:
            raise ValueError('matched_S2_fork_drift')
        inventory = _operational_inventory(tuple(source['events']))
        kept = [r for r in result['s2_claims'] if r['claim_id'] in result['s2_fork']['s2_kept_claim_ids']]
        covered = {(r['field'], r['value'], r['host'], r['event_code'], tuple(r['citation_ids'])) for r in kept}
        def key(p):
            return (p.field, p.value, p.host, p.event_code, p.evidence_ids)
        omissions = [p for p in inventory if key(p) not in covered]
        if len(omissions) != result['omission_candidate_count']:
            raise ValueError('historical_omission_reconstruction_failed')
        repairs = result['s3']['repair_actions']
        if [(r['field'], r['value'], r['host'], r['event_code'], tuple(r['citation_ids'])) for r in repairs] != [key(p) for p in omissions[:2]]:
            raise ValueError('historical_repair_selection_reconstruction_failed')
        for cov in annotated['coverage']['S3']:
            if cov['case'] != source['case'] or cov['fully_covered_AI']:
                continue
            fact = facts[cov['fact_id']]
            def same(p):
                return (p.field == fact['field'] and p.value == str(fact['value'])
                        and p.host == fact['host'] and p.event_code == fact['event_id']
                        and fact['evidence_id'] in p.evidence_ids)
            indices = [i for i, p in enumerate(omissions) if same(p)]
            retrieved = fact['evidence_id'] in result['retrieved_evidence_ids']
            stage = ('REPAIR_SELECTION_FIXED_FIRST_TWO_NO_CRITICALITY_RANKING' if indices and min(indices) >= 2
                     else 'INVENTORY_NOT_REPRESENTED' if not any(same(p) for p in inventory) else 'UNRESOLVED')
            diagnosis = {'case': source['case'], 'fact_id': fact['fact_id'], 'field': fact['field'],
                'evidence_id': fact['evidence_id'], 'source_span': fact['exact_evidence_span'],
                'retrieval_present': retrieved, 'inventory_present': any(same(p) for p in inventory),
                'omission_present': bool(indices), 'zero_based_omission_ranks': indices,
                'repair_selected': any(r['field'] == fact['field'] and fact['evidence_id'] in r['citation_ids'] for r in repairs),
                'failure_stage': stage, 'reverification_rejected': False,
                'reverification_status': 'NOT_ATTEMPTED_FOR_THIS_FACT',
                'token_budget_causality': 'NOT_EVIDENCED_FOR_DETERMINISTIC_REPAIR_SELECTION',
                'criticality': 'AI_PROVISIONAL_NOT_GOLD'}
            unseen.append(diagnosis)
        results.append({'case': source['case'], 'repair_fields': [r['field'] for r in repairs],
            'repair_results': [r['result'] for r in repairs], 'omission_count': len(omissions),
            's2_fork_sha256': result['s3']['s2_fork_sha256']})
    return {'cases': results, 'uncovered_facts': unseen, 'archive_manifest_sha256': receipts,
            'failure_stages': dict(Counter(x['failure_stage'] for x in unseen)),
            'original_AI_metrics': read(BASE / INPUTS[3] / 'AI-exploratory-RQ2-metrics.json'),
            'formal_metrics': None, 'new_model_calls': 0}


def conflict_fields(raw):
    row = json.loads(raw)
    fields = row.get('winlog', {}).get('event_data', {})
    conflicts = []
    for line in row.get('message', '').splitlines():
        m = re.match(r'^\s*([A-Za-z][A-Za-z0-9_]+):\s?(.*)$', line)
        if not m or m[1] not in fields or str(fields[m[1]]) == m[2]:
            continue
        left, right = str(fields[m[1]]), m[2]
        try:
            if m[1] == 'LogonId' and int(left, 0) == int(right, 0):
                continue
        except ValueError:
            pass
        # Classification only: no conflicting value is repaired or exported.
        kind = ('WHITESPACE_ONLY' if left.strip() == right.strip() else
                'CASE_ONLY' if left.casefold() == right.casefold() else 'DISTINCT_CONTENT')
        conflicts.append({'field': m[1], 'difference_class': kind})
    return conflicts


def socbed_analysis(out):
    """Full mechanical scan, privacy-first ledger; zero eligibility until triage."""
    archive = ACQUISITION / 'socbed/dataset.zip'
    raw_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
    if raw_hash != '7eda65f08bbe6f274c1feff178ae132cfd0e8edbdf0a10ef08321259b6facc54':
        raise ValueError('SOCBED_payload_changed')
    counts, errors, conflict_counts = Counter(), Counter(), Counter()
    raw_fps, content_fps, template_fps = Counter(), Counter(), Counter()
    member_checks = []
    # Policy fixed before this scan/scoring: every occurrence remains HOLD;
    # unsupported/conflicting/credential-like occurrences have explicit locators.
    with (out / 'SOCBED-quarantine-ledger.jsonl').open('x', encoding='utf-8') as ledger:
        with zipfile.ZipFile(archive) as z:
            members = sorted(i for i in z.namelist() if safe_member(i))
            if len(members) != 40:
                raise ValueError('fixed_SOCBED_members_required')
            for name in members:
                digest, n = hashlib.sha256(), 0
                with z.open(name) as stream:
                    for n, raw in enumerate(stream, 1):
                        digest.update(raw); counts['raw'] += 1
                        reasons, conflict = [], []
                        # Evaluate on every raw record, not only normalized ones.
                        sensitive = bool(CREDENTIAL.search(raw.decode('utf-8', errors='replace')))
                        if sensitive:
                            counts['credential_like_all_raw'] += 1
                            reasons.append('CREDENTIAL_LIKE_PRIVATE_EXCLUDE_NO_VALUES')
                        try:
                            event = normalize(raw, name, n, raw_hash)
                            counts['normalized'] += 1
                            if sensitive:
                                counts['credential_like_normalized'] += 1
                            else:
                                counts['normalized_noncredential_hold_boundary'] += 1
                                raw_fps[event['raw_sha256']] += 1
                                content_fps[fingerprint(event)] += 1
                                # Explicit template proxy: remove all timestamps,
                                # record/GUID/PID identity and retain source values.
                                projected = {k: v for k, v in event['event_data'].items()
                                             if k not in {'UtcTime', 'ProcessGuid', 'ParentProcessGuid',
                                                          'ProcessId', 'ParentProcessId', 'LogonGuid', 'LogonId'}}
                                template_fps[sha(json_bytes([event['provider'], event['channel'],
                                    event['host'], event['event_id'], projected]))] += 1
                        except (ValueError, KeyError, TypeError) as error:
                            reason = str(error) if isinstance(error, ValueError) and str(error).isidentifier() else type(error).__name__
                            errors[reason] += 1; reasons.append(reason)
                            if reason == 'MESSAGE_STRUCTURED_FIELD_CONFLICT':
                                conflict = conflict_fields(raw)
                                for item in conflict:
                                    conflict_counts[item['field'] + ':' + item['difference_class']] += 1
                        if reasons:
                            ledger.write(json.dumps({'member': name, 'ordinal': n, 'raw_sha256': sha(raw),
                                'reasons': reasons, 'conflict_fields_no_values': conflict}) + '\n')
                member_checks.append({'member': name, 'raw_records': n, 'sha256': digest.hexdigest()})
                print(json.dumps({'SOCBED_scanned': len(member_checks), 'of': 40}), flush=True)
    previous = read(BASE / 'socbed-selection-qualification-20261204-02/qualification.json')
    old_members = {r['member']: r['sha256'] for r in previous['source_files']}
    if any(old_members[r['member']] != r['sha256'] for r in member_checks):
        raise ValueError('immutable_SOCBED_member_drift')
    def dup(c):
        return {'occurrences': sum(c.values()), 'unique_groups': len(c),
                'repeated_groups': sum(v > 1 for v in c.values()),
                'extra_occurrences': sum(v - 1 for v in c.values())}
    boundaries = read(BASE / 'socbed-run-boundary-metadata-20261204-01/run-boundaries.json')
    return {'policy': 'ALL_HOLD_BEFORE_SCORING_NO_FORCE_ADMISSION', 'counts': dict(counts),
        'normalization_quarantine': dict(errors), 'conflict_field_classification': dict(conflict_counts),
        'raw_duplicate_noncredential_normalized': dup(raw_fps),
        'content_fingerprint_duplicate_noncredential_normalized': dup(content_fps),
        'template_proxy_noncredential_normalized': dup(template_fps),
        'template_proxy_is_not_semantic_near_duplicate_or_independence_proof': True,
        'source_archive_sha256': raw_hash, 'member_checks': member_checks,
        'run_metadata_timezone_explicit_n': sum(r['timezone_explicit'] for r in boundaries['metadata_records']),
        'original_run_identity': boundaries['original_run_identity_basis'],
        'scenario_membership': 'HOLD_NO_REVIEWED_TRIAGED_WINDOWS', 'incident_count_qualified': 0,
        'conservative_lineage_components': 1, 'independent_lineage_components_qualified': 0,
        'eligible_selection_records': 0, 'new_candidate_inference': 0,
        'overlap': read(BASE / 'eval-population-bridge-20261204-01/overlap-and-lineage.json'),
        'overlap_scope': 'EXISTING_2335_RESERVOIR_ONLY_NOT_FULL_SOURCE',
        'new_human_references': 0, 'selection_prevalence_S_C_I': None,
        'privacy_limit': 'REGEX_FLAGGING_NOT_PII_OR_CREDENTIAL_CLEARANCE'}


def render_review(packet):
    esc = lambda x: html.escape(str(x), quote=True)
    sections = []
    for i, row in enumerate(packet['rows']):
        sections.append('<article><h2>' + esc(row['item_id']) + '</h2><p>' + esc(row['original_claim'])
            + '</p><p>AI suggestion: <b>' + esc(row['proposed_label']) + '</b> — ' + esc(row['reason'])
            + '</p><p>Atomicity: ' + esc(row['atomicity']) + '; confidence: ' + esc(row['annotation_confidence'])
            + '</p><p>Alternatives: ' + esc(row['ambiguities']) + '</p><details><summary>Exact source spans / atoms</summary><pre>'
            + esc(json.dumps({'spans': row['exact_evidence_spans'], 'atoms': row['atomic_claims']}, indent=2, ensure_ascii=False))
            + '</pre></details><label>Actual decision <select data-label="' + str(i) + '"><option value="">Pending</option>'
            + ''.join('<option>' + label + '</option>' for label in ('supported', 'contradicted', 'insufficient', 'undecided'))
            + '</select></label> <label>Reason / corrected atoms / source span <textarea data-reason="' + str(i) + '"></textarea></label></article>')
    data = json.dumps(packet, ensure_ascii=True).replace('<', '\\u003c')
    return '''<!doctype html><html lang="vi"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; connect-src 'none'">
<title>EGIS private AI-assisted development review</title>
<style>body{font:16px system-ui;max-width:1000px;margin:2em auto;padding:1em}article{border:1px solid #aaa;padding:1em;margin:1em 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}textarea{width:95%;height:4em}.warning{background:#fff2bb;padding:1em}</style>
<h1>Private development review — NOT GOLD</h1>
<p class="warning">AI suggestions are visible: this is NOT blind or independent review. Original packets stay unchanged.
Start with the priority IDs in review-priority.json; no need to review all 64 now. Unanswered items remain pending.
This page does not submit, authenticate, or approve anything. Exported decisions require separate validation and actual owner confirmation.</p>
<label>Actual reviewer (leave blank until reviewing) <input id="reviewer"></label>
<button id="export">Export only explicit decisions locally</button>''' + ''.join(sections) + '''<script>
const packet = ''' + data + ''';
document.getElementById('export').onclick = () => {
 const reviewer = document.getElementById('reviewer').value.trim();
 const decisions = packet.rows.flatMap((row,i) => {
  const label = document.querySelector('[data-label="'+i+'"]').value;
  if (!label) return [];
  return [{item_id:row.item_id, original_claim_sha256:row.original_claim_sha256,
   actual_label:label, actual_reason:document.querySelector('[data-reason="'+i+'"]').value,
   actual_reviewer:reviewer || null, actual_reviewed_utc:null,
   exported_machine_utc:new Date().toISOString(), authenticated_human:false,
   review_mode:'AI_ASSISTED_NONBLIND_DEVELOPMENT_NOT_INDEPENDENT_GOLD'}];
 });
 const payload={packet_binding:packet.binding, decisions, import_status:'UNVALIDATED_NO_AUTHENTICATED_REVIEW'};
 const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));
 const link=document.createElement('a');link.href=url;link.download='development-review-decisions.json';link.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
};</script></html>'''


def review_packet(refs, claims, ops):
    rows = []
    errors = set(x for by in ops['transitions'].values() for ids in by.values() for x in ids)
    for ref, claim in zip(refs, claims):
        atomic = [{'text': claim['text'], 'proposed_label': ref['reference_label']}]
        if ref['pair_id'] == 'OPS-FRESH-S03-05':
            atomic = [
                {'text': 'The process D:\\Onedrive_fotos.exe has a SHA256 hash of EF0DE008500A8C9C7908383AF11AE55845EBBE28C96C013EA720950BA89D3D28.', 'proposed_label': 'insufficient'},
                {'text': 'The process D:\\Onedrive_fotos.exe is signed by Microsoft Corporation.', 'proposed_label': 'insufficient'}]
        elif ref['pair_id'] == 'OPS-FRESH-S05-06':
            atomic = [
                {'text': 'The process splunk-regmon.exe had a parent process id of 2008.', 'proposed_label': 'supported'},
                {'text': 'The process splunk-regmon.exe was associated with the product splunk Application.', 'proposed_label': 'supported'}]
        rows.append({'item_id': ref['pair_id'], 'population': 'Operational48',
            'original_claim': claim['text'], 'proposed_label': ref['reference_label'],
            'reason': ref['reason'], 'reason_code': 'SOURCE_SEMANTIC_PARENT_REVIEW',
            'evidence_ids': ref['evidence_ids'], 'exact_evidence_spans': ref['exact_evidence_spans'],
            'atomicity': ref['atomicity'], 'atomic_claims': atomic, 'ambiguities': ref['ambiguity_flags'],
            'priority': ref['pair_id'] in errors or ref['atomicity'] == 'requires_split'})
    priority = read(BASE / 'ai-priority12-decoded-20261204-01/references.json')['rows']
    originals = read(BASE / 'dataset-v2-short-human-QA-20261204-01/actual-review-template.json')['rows']
    for ref, original in zip(priority, originals):
        if ref['pair_id'] != original['pair_id'] or ref['claim_sha256'] != sha(original['claim'].encode()):
            raise ValueError('Priority12_original_binding_drift')
        rows.append({'item_id': ref['pair_id'], 'population': 'Priority12', 'original_claim': original['claim'],
            'proposed_label': ref['label'], 'reason': ref['reason'], 'reason_code': 'PRIORITY12_SOURCE_REVIEW',
            'evidence_ids': original['evidence_ids'], 'exact_evidence_spans': ref['exact_evidence_spans'],
            'atomicity': 'REVIEW_ORIGINAL_FULL_RELATION', 'atomic_claims': [{'text': original['claim'], 'proposed_label': ref['label']}],
            'ambiguities': [original['issue']], 'priority': True})
    for seed in read(BASE / 'eval-population-bridge-20261204-01/SOCBED-unreviewed-natural-batch.json')['rows']:
        spans = [{'evidence_id': e['evidence_id'], 'raw_sha256': e['raw_sha256'],
            'source_ref': e['source_ref'], 'original_field_provenance': e['field_provenance'],
            'context': {k: e[k] for k in ('provider', 'channel', 'host', 'event_id', 'timestamp_utc')},
            'exact_fields': e['event_data']} for e in seed['fixed_evidence']]
        rows.append({'item_id': seed['pair_id'], 'population': 'SOCBED_HOLD_PREVIEW', 'original_claim': seed['claim'],
            'proposed_label': 'supported', 'reason': 'AI proposal for recorded-field observation only; not source admission, criticality or attack outcome.',
            'reason_code': 'SOURCE_OBSERVATION_ONLY_BOUNDARY_HOLD', 'evidence_ids': seed['evidence_ids'],
            'exact_evidence_spans': spans, 'atomicity': 'SINGLE_EVENT_OBSERVATION_REQUIRES_REVIEW',
            'atomic_claims': [{'text': seed['claim'], 'proposed_label': 'supported'}],
            'ambiguities': ['UNQUALIFIED_SCENARIO_LINEAGE_UTC_BOUNDARY', 'SOURCE_PROJECTED_NOT_LLM_GENERATED_EVALUATION'], 'priority': True})
    for row in rows:
        row.update(original_claim_sha256=sha(row['original_claim'].encode()),
            annotation_source='AI_ASSISTED_NONBLIND_DEVELOPMENT_NOT_GOLD',
            annotation_confidence='UNCALIBRATED_PROPOSAL_NO_NUMERIC_PROBABILITY',
            review_status='PENDING_ACTUAL_HUMAN_JUDGMENT', actual_label=None,
            actual_reviewer=None, actual_reviewed_utc=None, independent_gold=False)
    binding = sha(json_bytes(rows))
    return {'binding': binding, 'rows': rows, 'human_judgments_created': 0,
            'proposed_atom_labels_not_new_scoring_population': True, 'import_authorized': False}


def run():
    # All old manifests checked BEFORE any output. None include reserved sources.
    pins = {n: verify(BASE / n) for n in INPUTS}
    out = private_folder(BASE / NAME)
    write_new(out / 'plan.json', {'scope': 'OFFLINE_DIAGNOSIS_AND_DEVELOPMENT_PARSER_ONLY',
        'SOCBED_policy': 'ALL_HOLD_BEFORE_SCAN_NO_SCORING',
        'conflicts': 'QUARANTINE_NO_VALUE_RECONCILIATION', 'credentials': 'EXCLUDE_NO_VALUES',
        'duplicates': 'DESCRIPTIVE_GROUPING_NO_ELIGIBILITY', 'model_calls': 0,
        'Windows_payload_or_mapping_access': False, 'AIT_B_access': False,
        'input_manifest_sha256': pins})
    ops, detail, refs, claims = ops_analysis()
    write_new(out / 'Operational48-failure-analysis.json', {'summary': ops, 'rows': detail})
    rq2 = rq2_analysis()
    write_new(out / 'RQ2-eight-fact-stage-analysis.json', rq2)
    socbed = socbed_analysis(out)
    write_new(out / 'SOCBED-full-mechanical-qualification.json', socbed)
    packet = review_packet(refs, claims, ops)
    write_new(out / 'AI-review-packet.json', packet)
    priority_ids = [r['item_id'] for r in packet['rows'] if r['priority']]
    write_new(out / 'review-priority.json', {'first_batch_max': 12,
        'first_batch_ids': priority_ids[:12], 'remaining_priority_ids': priority_ids[12:],
        'all_items': len(packet['rows']), 'priority_items': len(priority_ids),
        'no_all64_review_requirement': True, 'no_import_or_admission': True})
    with (out / 'review.html').open('x', encoding='utf-8') as stream:
        stream.write(render_review(packet))
    contract = []
    for original in read(BASE / 'dataset-v2-short-human-QA-20261204-01/actual-review-template.json')['rows']:
        old = parse_clause(original['claim']); new = parse_observed_claim(original['claim'])
        contract.append({'pair_id': original['pair_id'], 'legacy_parsed': old is not None,
            'new_observation_contract_parsed': new is not None,
            'legacy_constraints': list(old.constraints) if old else None,
            'development_constraints': list(new.constraints) if new else None,
            'label_or_runtime_changed': False})
    write_new(out / 'decode-once-engineering-replay.json', {'cases': contract,
        'new_model_calls': 0, 'frozen_parser_changed': False, 'semantic_metrics': None})
    public = {'status': 'PARTIAL_NOT_READY_NO_QUALIFIED_CANDIDATE',
        'worktree': str(ROOT), 'private_output': str(out),
        'Operational48': ops, 'RQ2_uncovered_count': len(rq2['uncovered_facts']),
        'RQ2_failure_stages': rq2['failure_stages'],
        'RQ2_uncovered_fact_rows': [{k: v for k, v in x.items() if k not in ('source_span', 'evidence_id')}
                                  for x in rq2['uncovered_facts']],
        'SOCBED': {k: v for k, v in socbed.items() if k not in ('member_checks', 'overlap')},
        'review_packet_rows': len(packet['rows']), 'priority_review_rows': len(priority_ids),
        'actual_new_human_judgments': 0, 'new_model_calls': 0, 'new_training_steps': 0,
        'Windows_status': 'RESERVED_HOLD_CUSTODY_FAILURE_NO_READ_NO_RESTORE',
        'Windows_historical_budget_remaining_bytes': 51518502,
        'Windows_payload_currently_exists': (ACQUISITION / 'windows-reserved/combined.csv').exists(),
        'formal_metrics': None, 'new_metric_gain_claimed': False,
        'created_machine_utc': datetime.now(timezone.utc).isoformat()}
    write_new(out / 'summary.json', public)
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'input_manifest_sha256': pins,
        'source_sha256': {str(Path(__file__).relative_to(ROOT)): sha(Path(__file__).read_bytes()),
            'src/egis_soc/pds01/development_claim_contract_v1.py': sha((ROOT / 'src/egis_soc/pds01/development_claim_contract_v1.py').read_bytes())}})
    write_new(ROOT / 'experiments' / (NAME + '.json'), {**public,
        'private_manifest_sha256': sha((out / 'manifest.json').read_bytes())})
    print(json.dumps({'private_output': str(out), 'Ops_n': ops['n'],
        'RQ2_uncovered': len(rq2['uncovered_facts']), 'SOCBED_counts': socbed['counts'],
        'review_rows': len(packet['rows']), 'new_model_calls': 0}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        print(json.dumps({'manifest_sha256': verify(BASE / NAME), 'status': 'PASS'}))
    else:
        run()
