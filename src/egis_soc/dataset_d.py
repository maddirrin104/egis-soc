"""Development-only Dataset D primitives. No human labels or REAL allocation."""
import json
import ntpath
import re
from datetime import datetime, timezone

from egis_soc.dataset_v2 import sha, json_bytes

LABELS = ('supported', 'contradicted', 'insufficient')
SELECTED = tuple(f'V2-SP-{n:02}' for n in range(1, 21) if n not in (7, 15)) + tuple(f'V2-EV-{n}' for n in range(1, 9))


def equivalent(field, a, b):
    if a is None or b is None:
        return a is b
    if field in {'Image', 'ParentImage', 'NewProcessName', 'TargetFilename'}:
        return ntpath.normcase(ntpath.normpath(str(a))) == ntpath.normcase(ntpath.normpath(str(b)))
    if field in {'ProcessGuid', 'ParentProcessGuid', 'LogonGuid'}:
        return str(a).casefold() == str(b).casefold()
    return str(a) == str(b)


def nanoseconds(value):
    match = re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(Z|[+-]\d\d:\d\d)', value)
    if not match:
        raise ValueError('explicit_precise_utc_timestamp_required')
    second = datetime.fromisoformat(match[1] + match[3].replace('Z', '+00:00')).astimezone(timezone.utc)
    delta = second - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (delta.days * 86400 + delta.seconds) * 10**9 + int((match[2] or '').ljust(9, '0'))


def compact(events):
    """Same reversible fields/order as frozen compact v1, no raw source mutation."""
    blocks = []
    for i, e in enumerate(events, 1):
        lines = [f'E{i}']
        for k in ('timestamp_utc', 'host', 'provider', 'channel', 'event_id'):
            lines.append(k + '=' + json.dumps(e[k], ensure_ascii=False, separators=(',', ':')))
        lines.extend('data.' + k + '=' + json.dumps(v, ensure_ascii=False, separators=(',', ':')) for k, v in sorted(e['event_data'].items()))
        blocks.append('\n'.join(lines))
    return '\n---\n'.join(blocks)


def decode_compact(text):
    """JSON decode exactly once; literal Windows backslashes remain literal."""
    events = []
    for block in text.split('\n---\n'):
        row = {'event_data': {}}
        for line in block.splitlines()[1:]:
            key, value = line.split('=', 1)
            value = json.loads(value)
            if key.startswith('data.'):
                row['event_data'][key[5:]] = value
            else:
                row[key] = value
        events.append(row)
    return events


def literal(value):
    value = str(value)
    if not value or len(value) > 120 or any(x in value for x in ('\n', '\r', '“', '”', '[REDACTED')):
        raise ValueError('unsafe_or_ambiguous_claim_literal')
    return '“' + value + '”'


def locator(e):
    return f'event {e["event_id"]} on host {literal(e["host"])} observed at {e["timestamp_utc"]}'


def leading_locator(e):
    text = locator(e)
    return text[0].upper() + text[1:]


def render_claim(proof):
    """Finite exact semantics; style is counterbalanced independently of labels."""
    a, b = proof['a'], proof.get('b')
    kind, style = proof['kind'], proof['style'] % 4
    if kind == 'field':
        f, value = proof['field'], literal(proof['asserted'])
        return [f'The {f} value in {locator(a)} is {value}.',
                f'{leading_locator(a)} records {value} in its {f} field.',
                f'According to {locator(a)}, {f} has the value {value}.',
                f'The observation for {locator(a)} gives {f} as {value}.'][style]
    if kind == 'temporal':
        rel = proof['relation']
        return [f'The observation of {locator(a)} occurred {rel} the observation of {locator(b)}.',
                f'On the recorded observation timeline, {locator(a)} comes {rel} {locator(b)}.',
                f'Comparing the observation timestamps, {locator(a)} is {rel} {locator(b)}.',
                f'{leading_locator(a)} was observed {rel} {locator(b)}.'][style]
    if kind == 'conjunction':
        x, y = literal(proof['asserted']), literal(proof['asserted_b'])
        f, g = proof['field'], proof['field_b']
        return [f'{leading_locator(a)} records {f}={x}, and {locator(b)} records {g}={y}.',
                f'The {f} value for {locator(a)} is {x}; the {g} value for {locator(b)} is {y}.',
                f'Two recorded observations show {f}={x} for {locator(a)} and {g}={y} for {locator(b)}.',
                f'For {locator(a)} the recorded {f} is {x}, while for {locator(b)} the recorded {g} is {y}.'][style]
    if kind in {'process_binding', 'authentication_binding'}:
        f, g = proof['field'], proof['field_b']
        relation = 'equal to' if proof['equal'] else 'different from'
        return [f'The {f} in {locator(a)} is {relation} the {g} in {locator(b)}.',
                f'Comparing these fields, {f} for {locator(a)} is {relation} {g} for {locator(b)}.',
                f'The recorded {f} of {locator(a)} is {relation} the recorded {g} of {locator(b)}.',
                f'For the two observations, {f} in {locator(a)} is {relation} {g} in {locator(b)}.'][style]
    raise ValueError('unknown_proof_kind')


def adjudicate(proof, events):
    """Independent evidence lookup, NOT a human semantic judgment."""
    def resolve(ref):
        found = [e for e in events if all(e[k] == ref[k] for k in ('host', 'event_id', 'timestamp_utc'))]
        if len(found) > 1:
            raise ValueError('ambiguous_event_locator')
        return found[0] if found else None
    a, b = resolve(proof['a']), resolve(proof['b']) if proof.get('b') else None
    if a is None:
        return 'insufficient'
    kind = proof['kind']
    if kind == 'field':
        value = a['event_data'].get(proof['field'])
        return 'insufficient' if value is None else ('supported' if equivalent(proof['field'], value, proof['asserted']) else 'contradicted')
    if b is None:
        return 'insufficient'
    if a['host'] != b['host']:
        raise ValueError('cross_host_relationship_not_authorized')
    if kind == 'temporal':
        ta, tb = nanoseconds(a['timestamp_utc']), nanoseconds(b['timestamp_utc'])
        if ta == tb:
            return 'insufficient'
        return 'supported' if proof['relation'] == ('before' if ta < tb else 'after') else 'contradicted'
    if kind == 'conjunction':
        results = []
        for e, f, v in ((a, proof['field'], proof['asserted']), (b, proof['field_b'], proof['asserted_b'])):
            actual = e['event_data'].get(f)
            results.append(None if actual is None else equivalent(f, actual, v))
        return 'contradicted' if False in results else ('insufficient' if None in results else 'supported')
    if kind in {'process_binding', 'authentication_binding'}:
        x, y = a['event_data'].get(proof['field']), b['event_data'].get(proof['field_b'])
        if x is None or y is None:
            return 'insufficient'
        match = equivalent(proof['field'], x, y)
        return 'supported' if match == proof['equal'] else 'contradicted'
    raise ValueError('unknown_proof_kind')


def admission_conditions(row, member, source):
    reasons = []
    if row['candidate_id'] not in SELECTED:
        reasons.append('OWNER_HOLD')
    if row['technical_disposition'] != 'READY_FOR_SCOPED_DEVELOPMENT_OWNER_REVIEW' or row['schema_replay_errors']:
        reasons.append('TECHNICAL_NOT_READY')
    if row['quarantine_excluded'] or row['credential_like_occurrences_not_credential_values']:
        reasons.append('UNRESOLVED_PRIVACY_OR_QUARANTINE')
    if row['root_license_basis'] not in {'Apache-2.0', 'GPL-3.0'}:
        reasons.append('RIGHTS_BASIS_MISSING')
    if row['source_sha256'] != member['source_sha256'] or source['sha256'] != row['source_sha256']:
        reasons.append('SOURCE_BINDING')
    if (source['repository'], source['revision'], source['payload']) != (row['repository'], row['revision'], row['path']):
        reasons.append('SOURCE_POLICY_BINDING')
    ids = member['include_evidence_ids']
    if len(ids) != len(set(ids)) or len(ids) != row['proposed_unique_members'] or set(ids) & set(member['exclude_duplicate_evidence_ids']):
        reasons.append('MEMBERSHIP_BINDING')
    if member['original_run_id'] != 'UNKNOWN' or member['partition'] != 'train_only_unless_separately_reviewed_lineage_protocol':
        reasons.append('ROLE_DRIFT')
    return reasons
