"""Bounded source-only BOTSv3 XML probes, NOT native Splunk export or admission.

Consumes five already hash-pinned 8 MiB journal prefixes. All telemetry remains
private. No incident construction, scenario inference, labels, model calls or SIEM.
"""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from botsv3_qualify import OUT, PAYLOAD, hashes, private_check
from egis_soc.dataset_v2 import windows_xml

XML = re.compile(rb'<Event(?:\s[^>]*)?>.*?</Event>', re.S)
# Same baseline rule as eval_socbed_prepare_v2, plus existing owner-review CLI rule.
CREDENTIAL = re.compile(r'(?:password|passwd|pwd|api[_-]?key|secret)\s*[=:]\s*[^\s,;]{3,}', re.I)
CLI_CREDENTIAL = re.compile(r'(?:\s-p\s+|--password\b|password\s*=)', re.I)
DEST = OUT / 'execution-02' / 'targeted-qualification'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def xml_events(data):
    """Exact XML spans only; never claim recovered Splunk record framing."""
    for match in XML.finditer(data):
        raw = match.group()
        if len(raw) > 1024**2:
            raise ValueError('OVERSIZE_XML_CANDIDATE')
        yield match.start(), match.end(), raw


def flagged(raw):
    text = raw.decode('utf-8', errors='replace')
    return bool(CREDENTIAL.search(text) or CLI_CREDENTIAL.search(text))


def run():
    private_check()
    receipt = read(OUT / 'acquisition-receipt.json')
    if hashes(PAYLOAD)['sha256'] != receipt['sha256']:
        raise ValueError('PAYLOAD_DRIFT')
    probe_dir = OUT / 'execution-02' / 'journal-prefix-probes'
    prefixes = read(probe_dir / 'summary.json')
    if len(prefixes) != 5 or any(p['prefix_bytes'] != 8 * 1024**2 for p in prefixes):
        raise ValueError('EXACT_FIVE_BOUNDED_PREFIXES_REQUIRED')
    DEST.mkdir(exist_ok=False)
    raw_dir = DEST / 'xml-payload-candidates'
    raw_dir.mkdir()
    counts, providers, codes, errors = Counter(), Counter(), Counter(), Counter()
    times, selected, unique_raw, identities = [], [], set(), set()
    bucket_stats = []
    for prefix in prefixes:
        data = (probe_dir / prefix['file']).read_bytes()
        if sha(data) != prefix['prefix_sha256'] or len(data) != prefix['prefix_bytes']:
            raise ValueError('PINNED_PREFIX_DRIFT')
        text = data.decode('utf-8', errors='replace')
        bucket = Path(prefix['member']).parent.parent.name
        local, emitted = Counter(), 0
        local['prefix_bytes'] = len(data)
        local['credential_pattern_occurrences_in_prefix'] = len(CREDENTIAL.findall(text))
        local['cli_credential_pattern_occurrences_in_prefix'] = len(CLI_CREDENTIAL.findall(text))
        local['security_text_eventcode_occurrences'] = len(re.findall(rb'EventCode=\d+', data))
        for ordinal, (start, end, raw) in enumerate(xml_events(data), 1):
            counts['complete_xml_payloads'] += 1
            local['xml_payloads'] += 1
            raw_hash = sha(raw)
            counts['duplicate_xml_raw_occurrences'] += int(raw_hash in unique_raw)
            unique_raw.add(raw_hash)
            privacy = flagged(raw)
            counts['credential_like_xml_excluded'] += int(privacy)
            try:
                event = windows_xml(raw, source_sha256=prefix['prefix_sha256'],
                    source_path=prefix['member'], ordinal=ordinal, collection='BOTSV3',
                    lineage='BOTSV3_WHOLE_DISTRIBUTION_SELECTION_ONLY')
            except (ValueError, TypeError) as exc:
                errors[str(exc) if isinstance(exc, ValueError) else type(exc).__name__] += 1
                continue
            counts['xml_normalized_source_previews'] += 1
            providers[event['provider']] += 1
            codes[str(event['event_id'])] += 1
            stamp = event['timestamp_original']
            counts['explicit_zero_offset_time'] += int(stamp.endswith(('Z', '+00:00')))
            times.append(event['timestamp_utc'])
            ident = (event['host'], event['channel'], event['event_record_id'])
            counts['duplicate_host_channel_record_ids'] += int(ident in identities)
            identities.add(ident)
            counts['xml_with_user_or_identity_fields'] += int(any(
                k.lower() in {'user', 'username', 'subjectusername', 'targetusername'}
                for k in event['event_data']))
            counts['xml_with_commandline_fields'] += int('CommandLine' in event['event_data'])
            if privacy or emitted >= 6:
                continue
            # First six unflagged XML payloads per bucket, without scores/labels.
            emitted += 1
            target = raw_dir / f'{len(selected)+1:03d}.xml'
            with target.open('xb') as stream:
                stream.write(raw)
            event.update(payload_locator={'archive_sha256': receipt['sha256'],
                'tar_member': prefix['member'], 'gzip_uncompressed_start': start,
                'gzip_uncompressed_end_exclusive': end, 'raw_xml_sha256': raw_hash,
                'prefix_sha256': prefix['prefix_sha256']},
                raw_xml_file=target.relative_to(DEST).as_posix(),
                splunk_native_record_boundary_verified=False,
                privacy_status='LOCAL_RESTRICTED_PREVIEW_NOT_PII_CLEARED',
                selection_eligible=False, inference_allowed=False)
            selected.append(event)
        bucket_stats.append({'bucket': bucket, **dict(local), 'xml_previews_saved': emitted})
    with (DEST / 'xml-source-previews.jsonl').open('x', encoding='utf-8', newline='\n') as stream:
        for event in selected:
            stream.write(json.dumps(event, ensure_ascii=False) + '\n')
    # Metadata-only enumeration; no account/host/source-path values in stdout.
    source_types = set()
    probes = read(OUT / 'execution-02/format-probes/probes.json')
    for probe in probes:
        if probe['member'].endswith('/SourceTypes.data'):
            raw = (OUT / 'execution-02/format-probes' / probe['probe']).read_bytes()
            source_types.update(s.decode('ascii') for s in re.findall(rb'sourcetype::([\x20-\x7e]+)', raw))
    inv = read(OUT / 'archive-inventory.json')
    journals = [r for r in inv['members'] if r['name'].endswith('/rawdata/journal.gz')]
    result = {'observed_utc': datetime.now(timezone.utc).isoformat(),
        'status': 'SOURCE_PREVIEW_HOLD_NOT_QUALIFIED_NOT_NATIVE_EXPORT',
        'payload_sha256': receipt['sha256'], 'prefix_bytes_screened': 5 * 8 * 1024**2,
        'counts': dict(counts), 'providers_from_complete_xml': dict(providers),
        'event_ids_from_complete_xml': dict(codes), 'xml_normalization_errors': dict(errors),
        'unique_xml_payload_hashes': len(unique_raw), 'saved_xml_source_previews': len(selected),
        'timestamp_utc_min': min(times) if times else None,
        'timestamp_utc_max': max(times) if times else None,
        'journal_members': len(journals),
        'disabled_journal_members': sum('/DISABLED-' in r['name'] for r in journals),
        'indexed_sourcetypes': sorted(source_types), 'indexed_sourcetype_count': len(source_types),
        'bucket_prefixes': bucket_stats,
        'privacy_screen_scope': 'EXACT_FIVE_8MiB_PREFIXES_ONLY_NOT_FULL_CORPUS',
        'credential_flag_is_not_proof_of_real_secret': True,
        'raw_identity_command_fields_restricted_not_redistributable': True,
        'journal_full_CRC': 'NOT_CHECKED_PREFIX_PROBES_ONLY',
        'complete_Splunk_metadata_and_native_record_boundary_export': False,
        'qualified_incidents': 0, 'qualified_independent_components': 0, 'fresh_claims': 0,
        'blockers': ['native_record_metadata_export_or_verified_decoder',
            'source_triaged_incident_membership', 'scenario_membership_and_original_run_sensor_lineage',
            'source_clock_alignment_and_environment_tenant_scope',
            'complete_source_privacy_disposition', 'whole_lineage_exposure_and_overlap_disposition'],
        'source_admission': False, 'human_annotations_created': 0, 'model_calls': 0}
    write(DEST / 'summary.json', result)
    write(DEST / 'manifest.json', {'files_sha256': {p.relative_to(DEST).as_posix(): sha(p.read_bytes())
        for p in DEST.rglob('*') if p.is_file()}, 'source_script_sha256': sha(Path(__file__).read_bytes())})
    print(json.dumps({k: result[k] for k in ('status', 'counts', 'providers_from_complete_xml',
        'event_ids_from_complete_xml', 'saved_xml_source_previews', 'indexed_sourcetype_count',
        'qualified_incidents', 'fresh_claims')}, indent=2))


if __name__ == '__main__':
    run()
