"""Source-only overlap/RQ2 inputs and small unreviewed SOCBED natural-claim packet."""
from collections import Counter
import json
import ntpath
from pathlib import Path

from egis_soc.dataset_v2 import sha, json_bytes
from egis_soc.dataset_d import decode_compact, nanoseconds
from egis_soc.operational_runtime import load_source
from egis_soc.pds01.accepted_development import ACCEPTED_FILE_HASHES
from operational_readiness import private_folder, write_new, file_pins
from operational_component_validation import verify_files
from eval_public_acquire import BASE, OUT as ACQUISITION, AUTH_SHA

ROOT = Path(__file__).resolve().parents[1]
QUAL = BASE / 'socbed-selection-qualification-20261204-02'
OUT = BASE / 'eval-population-bridge-20261204-01'


def read(path):
    return json.loads(Path(path).read_bytes())


def fingerprint(e):
    keys = ('Image', 'ParentImage', 'ProcessGuid', 'ParentProcessGuid', 'TargetObject',
            'DestinationIp', 'DestinationPort', 'SourceIp', 'SourcePort', 'User')
    values = []
    for k in keys:
        v = e['event_data'].get(k)
        if v is None:
            continue
        value = str(v)
        if k in ('Image', 'ParentImage', 'TargetObject'):
            value = ntpath.normcase(ntpath.normpath(value))
        elif 'Guid' in k:
            value = value.casefold()
        values.append((k, value))
    return sha(json_bytes([e['provider'], e['channel'], e['host'].casefold(), e['event_id'],
                           nanoseconds(e['timestamp_utc']), values]))


def run():
    verify_files(QUAL)
    out = private_folder(OUT)
    selected = [json.loads(x) for x in (QUAL / 'normalized-selection-reservoir.jsonl').read_bytes().splitlines()]
    source_fp = {fingerprint(e) for e in selected}
    source_raw = {e['raw_sha256'] for e in selected}
    source_hosts = {e['host'].casefold() for e in selected}
    source_guids = {(e['host'].casefold(), str(e['event_data']['ProcessGuid']).casefold()) for e in selected if e['event_data'].get('ProcessGuid')}
    historical_fp, historical_raw, historical_hosts, historical_guids = set(), set(), set(), set()
    summary = read(ROOT / 'experiments/accelerated_research_20261202/rq2-summary.json')
    archive_by_case = {r['case']: next(name for name in summary['archive_manifest_sha256'] if name.startswith('remediation-' + r['case'] + '-v3-')) for r in summary['cases']}
    rq2_sources = []
    source_count = 0
    for group in sorted(ACCEPTED_FILE_HASHES):
        data = load_source(group)
        source_count += len(data.events)
        for e in data.events:
            historical_fp.add(fingerprint(e))
            historical_raw.add(e['raw_sha256'])
            historical_hosts.add(e['host'].casefold())
            if e['event_data'].get('ProcessGuid'):
                historical_guids.add((e['host'].casefold(), str(e['event_data']['ProcessGuid']).casefold()))
        # Projection is source metadata only: never copy candidate verdicts, model
        # scores, operational inventory, final report text or generator responses.
        archive = BASE / archive_by_case[group]
        if sha((archive / 'manifest.json').read_bytes()) != summary['archive_manifest_sha256'][archive.name]:
            raise ValueError('MATCHED_RQ2_ARCHIVE_MANIFEST_DRIFT')
        manifest = read(archive / 'manifest.json')
        for name, expected in manifest['file_sha256'].items():
            if sha((archive / name).read_bytes()) != expected:
                raise ValueError('MATCHED_RQ2_FILE_DRIFT')
        metadata = read(archive / 'result.json')
        ids = metadata['retrieved_evidence_ids']
        events = [dict(data.resolve(eid, incident_id=data.incident_id, tenant_id=data.tenant_id)) for eid in ids]
        from egis_soc.pds01.evidence_nli_compact_v1 import plain
        rq2_sources.append({'case': group, 'incident_id': data.incident_id, 'tenant_id': data.tenant_id,
            'retrieved_evidence_ids': ids, 'events': plain(events), 'archive': archive.name,
            'archive_manifest_sha256': summary['archive_manifest_sha256'][archive.name],
            'scope': 'MATCHED_S2_S3_RETRIEVED_SOURCE_ONLY_NOT_OPERATIONAL48'})
        print(json.dumps({'PDS_scope_checked': group, 'events': len(data.events), 'RQ2_source_only_records': len(events)}), flush=True)
    dataset_d = BASE / 'dataset-d-train-20261204-02'
    verify_files(dataset_d)
    d_fp, d_ids = set(), set()
    for line in (dataset_d / 'pairs.jsonl').read_bytes().splitlines():
        r = json.loads(line)
        for e, eid in zip(decode_compact(r['premise']), r['evidence_ids']):
            d_fp.add(fingerprint(e)); d_ids.add(eid)
    overlap = {'SOCBED_reservoir_occurrences': len(selected), 'SOCBED_unique_content_fingerprints_in_reservoir': len(source_fp),
        'PDS_accepted_records_checked': source_count, 'Dataset_D_unique_cited_ids_checked': len(d_ids),
        'PDS_content_overlap': len(source_fp & historical_fp), 'D_content_overlap': len(source_fp & d_fp),
        'raw_record_digest_overlap_with_PDS': len(source_raw & historical_raw),
        'host_overlap_with_PDS': len(source_hosts & historical_hosts), 'host_process_guid_overlap_with_PDS': len(source_guids & historical_guids),
        'historical_population_coverage': 'ALL_ACCEPTED_PDS_RECORDS_COVER_PDS_BASED_540_60_150_PHASE3_AND_OPERATIONAL_EXPOSURES_PLUS_D_INPUTS',
        'limitations': ['BOUNDED_SOCBED_RESERVOIR_NOT_COMPLETE_SOURCE_CONTENT_OVERLAP_PROOF',
            'DIFFERENT_SOURCE_OPERATORS_FORMATS_OR_HOSTS_DO_NOT_PROVE_TEMPLATE_ANCESTRY_INDEPENDENCE',
            '40_RUN_FILES_SHARE_LAB_TEMPLATE_CONSERVATIVE_ONE_SOCBED_COMPONENT'],
        'qualified_independent_components': 0, 'source_admission': 'HOLD_UNRESOLVED_LINEAGE_PRIVACY_FLAGS_AND_REMAINING_SCHEMA_CONFLICTS',
        'candidate_predictions': 0, 'acceptance_payload_opened': False}
    write_new(out / 'overlap-and-lineage.json', overlap)
    write_new(out / 'RQ2-source-only.json', {'sources': rq2_sources, 'originals_modified': False,
        'candidate_scores_or_predictions_projected': False, 'operational_inventory_projected': False})
    write_new(out / 'RQ2-source-only-seal.json', {'source_only_sha256': sha((out / 'RQ2-source-only.json').read_bytes()),
        'source_projection_before_generated_claim_annotation': True})
    # Small review batch from actual records, not balanced negatives or a promised
    # 60-100 independent sample. No weak label is attached to these draft claims.
    wanted = [(1,'Image'), (3,'DestinationIp'), (13,'TargetObject'), (7,'ImageLoaded'), (11,'TargetFilename'), (10,'TargetImage')]
    chosen, used = [], set()
    for code, field in wanted:
        candidates = [e for e in selected if e['event_id'] == code and e['provider'] == 'Microsoft-Windows-Sysmon'
                      and e['event_data'].get(field) and e['evidence_id'] not in used]
        if not candidates:
            continue
        candidates.sort(key=lambda e: sha(('NATURAL-SOCBED19:' + e['evidence_id']).encode()))
        e = candidates[0]; used.add(e['evidence_id']); chosen.append((e, field))
    packet = []
    for i, (e, field) in enumerate(chosen, 1):
        f = e['event_data']; value = str(f[field]); t = e['timestamp_utc']; host = e['host']
        if e['event_id'] == 1:
            text = f'The recorded process-creation observation on {host} at {t} names {value} as the executable.'
        elif e['event_id'] == 3:
            text = f'On {host}, the network event recorded at {t} lists destination address {value} and destination port {f.get("DestinationPort", "NOT_PRESENT")}.'
        elif e['event_id'] == 13:
            text = f'A registry observation on {host}, recorded at {t}, names {value} as its target object.'
        elif e['event_id'] == 7:
            text = f'The module-load record on {host} at {t} identifies the loaded image as {value}.'
        elif e['event_id'] == 11:
            text = f'The file-creation observation recorded at {t} on {host} gives the target filename {value}.'
        else:
            text = f'The process-access observation on {host} at {t} records target image {value}.'
        packet.append({'pair_id': f'SOCBED-NATURAL-REVIEW-{i:02}', 'claim': text,
            'evidence_ids': [e['evidence_id']], 'fixed_evidence': [e], 'lineage_component': e['lineage_component'],
            'role': 'SELECTION_QUALIFICATION_PREVIEW_ONLY_NOT_ADMITTED_OR_ACCEPTANCE',
            'construction': 'ARM_INDEPENDENT_SOURCE_OBSERVATION_NATURAL_LANGUAGE_DRAFT_NO_NEGATIVE_MUTATION',
            'annotation_source': 'AI_AUTHORED_DRAFT_NOT_REFERENCE', 'reference_label': None,
            'human_reviewer': None, 'human_reviewed_utc': None, 'rationale': None, 'exact_evidence_spans': []})
    write_new(out / 'SOCBED-unreviewed-natural-batch.json', {'rows': packet, 'natural_claim_count': len(packet),
        'no_class_balance_or_synthetic_negatives': True, 'human_references': 0, 'primary_evaluation_claim': False,
        'source_status': 'HOLD_PREVIEW_ONLY', 'scope_limit': 'SIX_REVIEW_SEEDS_NOT_A_QUALIFIED_SELECTION_POPULATION'})
    lines = ['# SOCBED — source-backed natural review seeds', '',
        'Qualification preview / HOLD. No model scores, reference labels or synthetic negatives. All runs remain one conservative shared-template component.', '']
    for row in packet:
        e = row['fixed_evidence'][0]
        lines += ['## ' + row['pair_id'], '', row['claim'], '', '```json',
            json.dumps({k:e[k] for k in ('evidence_id','member','ordinal','timestamp_utc','provider','channel','host','event_id','event_data','raw_sha256')}, ensure_ascii=False, indent=2),
            '```', '', 'Actual S/C/I (or undecided), reason and source span: ___', '']
    with (out / 'SOCBED-review-batch.md').open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(lines))
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': sha(Path(__file__).read_bytes())})
    print(json.dumps({'overlap': overlap, 'SOCBED_unreviewed_natural_claims': len(packet), 'RQ2_source_sections': len(rq2_sources)}), flush=True)


if __name__ == '__main__':
    run()
