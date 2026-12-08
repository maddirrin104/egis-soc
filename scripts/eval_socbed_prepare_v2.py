"""Selection-only SOCBED preview; never touches Windows acceptance payload."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

from egis_soc.dataset_v2 import sha, json_bytes, PROVIDERS
from egis_soc.dataset_d import nanoseconds
from operational_readiness import private_folder, write_new, file_pins
from eval_public_acquire import OUT as ACQUISITION, BASE, AUTH_SHA

OUT = BASE / 'socbed-selection-qualification-20261204-02'
CREDENTIAL = re.compile(r'(?:password|passwd|pwd|api[_-]?key|secret)\s*[=:]\s*[^\s,;]{3,}', re.I)
MEMBER = re.compile(r'^host[12]_(?:bestpractice|default)/winlogbeat_\d\d\.jsonl$')


def safe_member(name):
    path = PurePosixPath(name)
    return not path.is_absolute() and '..' not in path.parts and bool(MEMBER.fullmatch(name))


def normalize(raw, member, ordinal, archive_sha):
    row = json.loads(raw)
    win = row.get('winlog', {})
    provider, channel = win.get('provider_name'), win.get('channel')
    if PROVIDERS.get(channel) != provider:
        raise ValueError('UNSUPPORTED_PROVIDER_CHANNEL_PRESERVE')
    stamp = row.get('@timestamp')
    nanoseconds(stamp)
    if not stamp.endswith('Z') and not stamp.endswith('+00:00'):
        raise ValueError('NON_UTC_NORMALIZATION_NOT_IMPUTED')
    host = win.get('computer_name')
    code, record = int(win['event_id']), str(win['record_id'])
    if not host or not record or not record.isdecimal():
        raise ValueError('SOURCE_IDENTITY_MISSING')
    fields = dict(win.get('event_data', {}))
    provenance = {k: '/winlog/event_data/' + k for k in fields}
    # Source message is retained. Recover explicit named Sysmon fields only;
    # no guessed ECS aliases, no field relabeling from a security scenario name.
    if provider == 'Microsoft-Windows-Sysmon':
        seen = set()
        for line in row.get('message', '').splitlines():
            match = re.match(r'^\s*([A-Za-z][A-Za-z0-9_]+):\s?(.*)$', line)
            if not match:
                continue
            field, value = match.groups()
            if field in seen:
                raise ValueError('DUPLICATE_MESSAGE_FIELD')
            seen.add(field)
            if field in fields and str(fields[field]) != value:
                # Version02: source LogonId hex spelling is not a semantic conflict.
                # Preserve the full original structured spelling; never lowercase raw.
                numeric_equal = False
                if field == 'LogonId':
                    try:
                        numeric_equal = int(str(fields[field]), 0) == int(value, 0)
                    except ValueError:
                        pass
                if not numeric_equal:
                    raise ValueError('MESSAGE_STRUCTURED_FIELD_CONFLICT')
            if field not in fields:
                fields[field] = value
                provenance[field] = '/message:' + field
    rid = sha(raw)
    return {'evidence_id': 'EVAL-SOCBED-' + sha(json_bytes([archive_sha, member, ordinal, rid])),
        'timestamp_utc': stamp.replace('Z', '+00:00'), 'timestamp_original': stamp,
        'provider': provider, 'channel': channel, 'host': host, 'event_id': code,
        'event_record_id': record, 'event_data': fields, 'field_provenance': provenance,
        'source_ref': f'{archive_sha}:{member}:{ordinal}', 'raw_sha256': rid,
        'source_archive_sha256': archive_sha, 'member': member, 'ordinal': ordinal,
        'run_id': member.split('/')[0] + ':' + Path(member).stem,
        'lineage_component': 'SOCBED_ACSAC2021_SHARED_LAB_TEMPLATE_UNRESOLVED',
        'role': 'DEVELOPMENT_MODEL_SELECTION_ONLY', 'original_source_json': row,
        'admission': 'QUALIFICATION_PREVIEW_NOT_SELECTION_ACTIVE'}


def run():
    archive = ACQUISITION / 'socbed/dataset.zip'
    receipt = json.loads((archive.parent / 'dataset.zip.receipt.json').read_bytes())
    if receipt['sha256'] != '7eda65f08bbe6f274c1feff178ae132cfd0e8edbdf0a10ef08321259b6facc54' or receipt['git_blob'] != '270ea757ade54a9fe6f6cf730658c053a04f4460':
        raise ValueError('SOCBED_ACQUISITION_BINDING_FAILED')
    out = private_folder(OUT)
    # Locked before records/derived claims, no claim-random split or reallocation.
    write_new(out / 'partition-map.json', {'SOCBED_ACSAC2021_SHARED_LAB_TEMPLATE_UNRESOLVED': {
        'role': 'development_model_selection_only', 'training': False, 'acceptance': False,
        'independent_components_claimed': 0, 'repeat_runs_not_independent': True}})
    counters, quarantines, providers, files, credential_flags = Counter(), Counter(), Counter(), [], Counter()
    samples = defaultdict(list)
    selected = {}
    with zipfile.ZipFile(archive) as z:
        approved = sorted((i for i in z.infolist() if safe_member(i.filename)), key=lambda i: i.filename)
        if len(approved) != 40 or sum(i.file_size for i in approved) > 2_000_000_000:
            raise ValueError('FIXED_WINDOWS_MEMBERSHIP_OR_EXPANSION_BOUND_FAILED')
        for info in approved:
            if info.external_attr >> 16 & 0o170000 == 0o120000:
                raise ValueError('ZIP_LINK_FORBIDDEN')
            digest = hashlib.sha256()
            counts, f_providers, f_errors = Counter(), Counter(), Counter()
            with z.open(info) as stream:
                for ordinal, raw in enumerate(stream, 1):
                    digest.update(raw)
                    counts['raw'] += 1
                    try:
                        e = normalize(raw, info.filename, ordinal, receipt['sha256'])
                        counts['supported_normalized'] += 1
                        key = e['provider'] + ':' + str(e['event_id'])
                        f_providers[key] += 1
                        if CREDENTIAL.search(raw.decode('utf-8', errors='replace')):
                            credential_flags[info.filename] += 1
                            counts['credential_like_records_held'] += 1
                            continue
                        # Bound source/run/provider/event reservoir, not raw random sampling.
                        sk = (e['run_id'], e['provider'], e['event_id'])
                        fingerprint = sha(('SOCBED-SELECTION11:' + e['evidence_id']).encode())
                        pool = samples[sk]
                        pool.append((fingerprint, e))
                        pool.sort(key=lambda x: x[0])
                        del pool[2:]
                    except (ValueError, TypeError, KeyError) as error:
                        f_errors[str(error) if isinstance(error, ValueError) and str(error).isidentifier() else type(error).__name__] += 1
            counters.update(counts)
            providers.update(f_providers)
            quarantines.update(f_errors)
            files.append({'member': info.filename, 'bytes': info.file_size, 'sha256': digest.hexdigest(),
                'run_id': info.filename.replace('.jsonl', ''), 'counts': dict(counts),
                'provider_event_counts': dict(f_providers), 'quarantine_reasons': dict(f_errors)})
            print(json.dumps({'member': info.filename, 'records': counts['raw'], 'supported': counts['supported_normalized']}), flush=True)
    for pool in samples.values():
        for _, e in pool:
            selected[e['evidence_id']] = e
    with (out / 'normalized-selection-reservoir.jsonl').open('x', encoding='utf-8') as stream:
        for e in sorted(selected.values(), key=lambda x: x['evidence_id']):
            stream.write(json.dumps(e, ensure_ascii=False) + '\n')
    write_new(out / 'qualification.json', {'scope': 'SOCBED_SELECTION_ONLY_PREVIEW', 'authority_sha256': AUTH_SHA,
        'archive_sha256': receipt['sha256'], 'source_files': files, 'counts': dict(counters),
        'provider_event_counts': dict(providers), 'quarantine_reasons': dict(quarantines),
        'credential_like_record_counts_no_values': dict(credential_flags), 'bounded_reservoir_records': len(selected),
        'rights_basis': 'PINNED_ROOT_MIT_OWNER_CONDITIONAL_SCOPE_NOT_PER_ARTIFACT_CLEARANCE',
        'privacy': 'RESTRICTED_LOCAL_FLAGGED_RECORDS_HELD_NOT_PII_FREE_CERTIFICATION',
        'original_runs': '40_ARCHIVE_RUN_FILES_4_HOST_CONFIGURATION_GROUPS_SHARED_TEMPLATE',
        'independent_components': 0, 'lineage_qualification': 'HOLD_PENDING_ANCESTRY_OVERLAP_REVIEW',
        'selection_admission': 'HOLD_NO_ACTUAL_HUMAN_REFERENCES_OR_QUALIFIED_INDEPENDENCE',
        'candidate_predictions': 0, 'training_use': False, 'acceptance_payload_opened': False})
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': sha(Path(__file__).read_bytes())})
    print(json.dumps({'counts': dict(counters), 'reservoir': len(selected), 'quarantine': dict(quarantines), 'candidate_predictions': 0}), flush=True)


if __name__ == '__main__':
    run()
