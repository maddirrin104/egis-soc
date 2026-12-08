"""Owner-authorized bounded acquisition; reserved Windows payload is never parsed."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.request

from operational_readiness import private_folder, write_new
from operational_component_validation import verify_files

BASE = Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
AUTH = BASE / 'eval-public-authority-20261204-01'
OUT = BASE / 'eval-public-acquisition-20261204-01'
AUTH_SHA = '55b1bb5e4d5b41ac6aa41857314be2dd2e76029bb5d35245c9db06eb908e0fbf'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def authorized_root():
    verify_files(AUTH)
    if sha(AUTH / 'owner-decision.json') != AUTH_SHA:
        raise PermissionError('actual_owner_authority_changed')
    if not OUT.exists():
        private_folder(OUT)
    if OUT.is_symlink() or OUT.is_junction():
        raise ValueError('linked_acquisition_root')
    return OUT


def append_budget(entry):
    entry['recorded_utc'] = datetime.now(timezone.utc).isoformat()
    with (OUT / 'transfer-budget.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(entry) + '\n')


def charged_bytes():
    journal = OUT / 'transfer-budget.jsonl'
    if not journal.exists():
        return 0
    return sum(json.loads(line).get('charged_bytes', 0) for line in journal.read_text(encoding='utf-8').splitlines())


def download(url, destination, *, expected_size=None, expected_sha256=None, git_blob=None, reference=None):
    authorized_root()
    destination = Path(destination)
    if not destination.resolve().is_relative_to(OUT.resolve()) or destination.exists():
        raise ValueError('new_private_download_path_required')
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={'User-Agent': 'EGIS-SOC-private-academic-evaluation', 'Accept-Encoding': 'identity'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    started = datetime.now(timezone.utc).isoformat()
    n = 0
    h = hashlib.sha256()
    blob = hashlib.sha1(b'blob ' + str(expected_size).encode() + b'\0') if git_blob else None
    remaining = 400_000_000 - charged_bytes()
    if remaining <= 0:
        raise PermissionError('acquisition_budget_exhausted')
    with opener.open(request, timeout=90) as response:
        length = response.headers.get('Content-Length')
        length = int(length) if length else expected_size
        if length is None:
            raise ValueError('declared_size_required_for_reserved_bounded_transfer')
        if length > remaining or expected_size is not None and length != expected_size:
            raise ValueError('declared_size_or_budget_mismatch')
        # Charge the full declared response before reading; aborted attempts stay charged.
        append_budget({'file': str(destination.relative_to(OUT)), 'charged_bytes': length, 'status': 'RESERVED_BEFORE_READ'})
        with destination.open('xb') as stream:
            for block in iter(lambda: response.read(1024 * 1024), b''):
                n += len(block)
                if n > length:
                    raise ValueError('response_exceeds_declared_size')
                stream.write(block)
                h.update(block)
                if blob:
                    blob.update(block)
    if n != length or expected_sha256 and h.hexdigest() != expected_sha256 or blob and blob.hexdigest() != git_blob:
        raise ValueError('download_integrity_failed_retain_untrusted_bytes_no_retry')
    receipt = {'reference': reference, 'path': str(destination.relative_to(OUT)), 'bytes': n,
        'sha256': h.hexdigest(), 'git_blob': blob.hexdigest() if blob else None,
        'started_utc': started, 'completed_utc': datetime.now(timezone.utc).isoformat(),
        'status': 'ACQUIRED_NOT_ADMITTED', 'payload_parsed': False, 'authority_sha256': AUTH_SHA,
        'charged_cumulative_bytes': charged_bytes()}
    write_new(destination.with_name(destination.name + '.receipt.json'), receipt)
    print(json.dumps(receipt), flush=True)
    return receipt


def socbed():
    return download('https://raw.githubusercontent.com/fkie-cad/socbed-eval-acsac-2021/c264060f0e65ea69c2d891525ae835a543f851ca/dataset.zip',
        OUT / 'socbed/dataset.zip', expected_size=77_984_817,
        git_blob='270ea757ade54a9fe6f6cf730658c053a04f4460',
        reference='SOCBED_PINNED_c264060f0e65ea69c2d891525ae835a543f851ca_SELECTION_ONLY')


if __name__ == '__main__':
    socbed()
