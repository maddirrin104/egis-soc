"""One approved BOTSv3 transfer and bounded, non-executing archive inventory.

No Splunk loader, general extraction, source admission, annotation or inference.
The stage action copies one exact bounded bucket privately for owner offline export.
Every transfer is charged before GET; a failed attempt cannot be retried here.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
import urllib.request

URL = 'https://botsdataset.s3.amazonaws.com/botsv3/botsv3_data_set.tgz'
SIZE = 335251397
MD5 = 'd7ccca99a01cff070dff3c139cdc10eb'
ETAG = '"449754311eb35ba52ea57e8b41327632-20"'
MODIFIED = 'Mon, 01 Jun 2020 19:42:59 GMT'
PRIVATE = Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
OUT = PRIVATE / 'botsv3-acquisition-20261205-01'
PAYLOAD = OUT / 'botsv3_data_set.tgz'
MAX_EXPANDED = 8 * 1024**3


def utc():
    return datetime.now(timezone.utc).isoformat()


def write(name, value):
    with (OUT / name).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def read(name):
    return json.loads((OUT / name).read_text(encoding='utf-8-sig'))


def hashes(path):
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''):
            sha.update(block)
            md5.update(block)
    return {'bytes': path.stat().st_size, 'sha256': sha.hexdigest(), 'md5': md5.hexdigest()}


def private_check():
    # A child of an existing private custody root; no linked/reparse descendants.
    for path in (OUT, *OUT.parents):
        if path.is_symlink() or path.is_junction():
            raise ValueError('LINKED_PRIVATE_PATH')
    if OUT.parent != PRIVATE or not OUT.is_dir():
        raise ValueError('PRIVATE_CUSTODY_ROOT_REQUIRED')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('UNAPPROVED_REDIRECT')


def acquire():
    private_check()
    grant = read('owner-grant.json')
    if (grant.get('payload_url') != URL or grant.get('payload_bytes') != SIZE
            or grant.get('max_payload_bytes') != 340000000
            or grant.get('privacy_policy_confirmed') is not True
            or not grant.get('privacy_owner') or not grant.get('retention_review_date')
            or not grant.get('owner_message_provenance')):
        raise ValueError('EXACT_OWNER_GRANT_AND_PRIVACY_POLICY_REQUIRED')
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(URL, method='HEAD'), timeout=60) as response:
        head = dict(response.headers.items())
        if (response.status != 200 or int(response.headers['Content-Length']) != SIZE
                or response.headers['ETag'] != ETAG or response.headers['Last-Modified'] != MODIFIED):
            raise ValueError('SOURCE_IDENTITY_CHANGED')
    write('payload-head.json', {'observed_utc': utc(), 'url': URL, 'headers': head})
    # 'x' is the one-attempt guard, including failed or interrupted responses.
    write('transfer-attempt.json', {'started_utc': utc(), 'url': URL,
        'charged_bytes': SIZE, 'max_payload_budget': 340000000, 'retry_allowed': False,
        'grant_sha256': hashes(OUT / 'owner-grant.json')['sha256']})
    count = 0
    try:
        with opener.open(urllib.request.Request(URL), timeout=90) as response:
            if (response.status != 200 or int(response.headers['Content-Length']) != SIZE
                    or response.headers['ETag'] != ETAG or response.headers['Last-Modified'] != MODIFIED):
                raise ValueError('GET_IDENTITY_CHANGED')
            headers = dict(response.headers.items())
            with PAYLOAD.open('xb') as stream:
                while block := response.read(min(1024**2, SIZE - count + 1)):
                    count += len(block)
                    if count > SIZE:
                        raise ValueError('TRANSFER_EXCEEDS_DECLARED_SIZE')
                    stream.write(block)
        actual = hashes(PAYLOAD)
        if count != SIZE or actual['bytes'] != SIZE or actual['md5'] != MD5:
            raise ValueError('PUBLISHER_INTEGRITY_MISMATCH_QUARANTINE')
        receipt = {'status': 'ACQUIRED_VERIFIED_NOT_ADMITTED', 'completed_utc': utc(),
            'url': URL, 'headers': headers, **actual, 'charged_bytes': SIZE,
            'payload_attempts': 1, 'publisher_checksum_algorithm': 'MD5',
            'sha256_is_new_local_pin_not_publisher_signature': True,
            'raw_redistribution': False, 'executed_or_loaded': False}
        write('acquisition-receipt.json', receipt)
        print(json.dumps(receipt), flush=True)
    except Exception as exc:
        write('transfer-failure.json', {'failed_utc': utc(), 'received_bytes': count,
            'charged_bytes': SIZE, 'error_type': type(exc).__name__, 'error': str(exc),
            'retry_allowed': False, 'status': 'QUARANTINE_NO_ADMISSION'})
        raise


def safe_member(member):
    name = member.name
    parts = PurePosixPath(name).parts
    reserved = re.compile(r'^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)', re.I)
    if (not name or name.startswith('/') or '\\' in name or ':' in name
            or any(p in ('.', '..') or p.endswith((' ', '.')) or reserved.match(p) for p in parts)
            or any(ord(c) < 32 for c in name)):
        raise ValueError('UNSAFE_ARCHIVE_PATH')
    if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE) or member.issparse():
        raise ValueError('NONREGULAR_OR_SPARSE_ARCHIVE_MEMBER')
    if member.size < 0:
        raise ValueError('NEGATIVE_ARCHIVE_MEMBER_SIZE')
    return str(PurePosixPath(name)).casefold()


class BoundedReader:
    def __init__(self, stream):
        self.stream, self.total = stream, 0

    def read(self, size=-1):
        block = self.stream.read(min(size if size >= 0 else 1024**2, 1024**2))
        self.total += len(block)
        if self.total > MAX_EXPANDED:
            raise ValueError('EXPANSION_BUDGET_EXCEEDED')
        return block


def inventory():
    private_check()
    actual = hashes(PAYLOAD)
    receipt = read('acquisition-receipt.json')
    if actual['bytes'] != SIZE or actual['md5'] != MD5 or actual['sha256'] != receipt['sha256']:
        raise ValueError('ARCHIVE_DRIFT')
    members, seen, extracted = [], set(), 0
    # Selected configuration bytes only, never executable code or general untar.
    selected = OUT / 'selected-metadata'
    selected.mkdir(exist_ok=False)
    with gzip.open(PAYLOAD, 'rb') as compressed:
        bounded = BoundedReader(compressed)
        with tarfile.open(fileobj=bounded, mode='r|') as archive:
            for member in archive:
                key = safe_member(member)
                if key in seen or len(seen) >= 100000:
                    raise ValueError('DUPLICATE_CASEFOLD_OR_TOO_MANY_MEMBERS')
                seen.add(key)
                row = {'name': member.name, 'bytes': member.size,
                    'type': 'file' if member.isfile() else 'directory', 'mtime': member.mtime}
                members.append(row)
                if sum(x['bytes'] for x in members) > MAX_EXPANDED:
                    raise ValueError('DECLARED_EXPANSION_BUDGET_EXCEEDED')
                suffix = PurePosixPath(member.name).suffix.lower()
                if member.isfile() and suffix in ('.conf', '.meta') and member.size <= 1024**2:
                    extracted += member.size
                    if extracted > 32 * 1024**2:
                        raise ValueError('METADATA_BUDGET_EXCEEDED')
                    data = archive.extractfile(member).read(member.size + 1)
                    if len(data) != member.size:
                        raise ValueError('TRUNCATED_METADATA')
                    # Numeric names prevent archive names from affecting local paths.
                    target = selected / f'{len(members):05d}.txt'
                    with target.open('xb') as stream:
                        stream.write(data)
                    row['selected_file'] = str(target.relative_to(OUT)).replace('\\', '/')
                    row['sha256'] = hashlib.sha256(data).hexdigest()
        # Consume gzip trailer/CRC and any remaining padding within the same cap.
        while bounded.read(1024**2):
            pass
    write('archive-inventory.json', {'observed_utc': utc(), 'payload_sha256': actual['sha256'],
        'members': members, 'member_count': len(members),
        'declared_file_bytes': sum(x['bytes'] for x in members),
        'expanded_stream_bytes': bounded.total, 'metadata_bytes_copied': extracted,
        'gzip_crc': 'PASS', 'safe_regular_path_scan': 'PASS', 'general_extraction': False,
        'executed': False, 'source_admitted': False})
    print(json.dumps({'members': len(members), 'declared_bytes': sum(x['bytes'] for x in members),
        'metadata_bytes': extracted, 'status': 'INVENTORIED_NOT_ADMITTED'}))


def stage():
    """Byte-exact one-bucket copy; does not install an app or touch a SIEM."""
    private_check()
    receipt = read('acquisition-receipt.json')
    if hashes(PAYLOAD)['sha256'] != receipt['sha256']:
        raise ValueError('ARCHIVE_DRIFT')
    bucket = 'db_1534778280_1534776480_307'
    prefix = 'botsv3_data_set/var/lib/splunk/botsv3/db/' + bucket + '/'
    wanted = {r['name']: r for r in read('archive-inventory.json')['members']
              if r['name'].startswith(prefix)}
    if not wanted or sum(r['bytes'] for r in wanted.values()) > 128 * 1024**2:
        raise ValueError('BOUNDED_NATIVE_BUCKET_REQUIRED')
    folder = OUT / 'execution-02' / 'native-export-stage'
    folder.mkdir(exist_ok=False)
    dest = folder / bucket
    dest.mkdir()
    pins = {}
    with tarfile.open(PAYLOAD, 'r|gz') as archive:
        for member in archive:
            if member.name not in wanted:
                continue
            safe_member(member)
            if member.size != wanted[member.name]['bytes']:
                raise ValueError('MEMBER_INVENTORY_DRIFT')
            relative = member.name[len(prefix):]
            target = dest / relative
            if not target.resolve().is_relative_to(dest.resolve()):
                raise ValueError('OUTSIDE_PRIVATE_STAGE')
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            size = 0
            with target.open('xb') as stream:
                while block := source.read(1024**2):
                    size += len(block)
                    if size > member.size:
                        raise ValueError('STAGED_MEMBER_SIZE_EXCEEDED')
                    stream.write(block)
            if size != member.size:
                raise ValueError('TRUNCATED_BUCKET_COPY')
            pins[target.relative_to(folder).as_posix()] = hashes(target)
    expected_files = sum(r['type'] == 'file' for r in wanted.values())
    if len(pins) != expected_files:
        raise ValueError('INCOMPLETE_NATIVE_BUCKET_COPY')
    manifest = {'status': 'STAGED_PRIVATE_NOT_INSTALLED_NOT_EXECUTED_NOT_INCIDENT',
        'payload_sha256': receipt['sha256'], 'original_tar_prefix': prefix,
        'bucket': bucket, 'files': pins, 'raw_redistribution': False,
        'qualified_incidents': 0, 'live_SIEM_changed': False}
    with (folder / 'manifest.json').open('x', encoding='utf-8') as stream:
        json.dump(manifest, stream, indent=2)
    print(json.dumps({'status': manifest['status'], 'files': len(pins),
                      'bytes': sum(p['bytes'] for p in pins.values())}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('acquire', 'inventory', 'stage', 'check'))
    action = parser.parse_args().action
    if action == 'acquire':
        acquire()
    elif action == 'inventory':
        inventory()
    elif action == 'stage':
        stage()
    else:
        private_check()
        actual = hashes(PAYLOAD)
        assert actual['bytes'] == SIZE and actual['md5'] == MD5
        assert actual['sha256'] == read('acquisition-receipt.json')['sha256']
        for row in read('archive-inventory.json')['members']:
            if 'selected_file' in row:
                assert hashes(OUT / row['selected_file'])['sha256'] == row['sha256']
        print('PASS: payload + selected metadata; no admission or inference')
