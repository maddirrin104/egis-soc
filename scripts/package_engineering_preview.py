"""Create-only preview ZIP from the tested RC-derived tree; no telemetry or models."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import zipfile

from egis_soc.offline_v6 import ROOT, verify_freeze
from egis_soc.engineering_preview import SyntheticBundle, STATUS

BASE = Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
ADDITIONS = ('src/egis_soc/engineering_preview.py', 'api/engineering_preview.py',
    'dashboard/engineering_preview.py', 'scripts/engineering_preview.py',
    'scripts/package_engineering_preview.py', 'configs/engineering-preview-structured-20261205.json',
    'tests/test_engineering_preview.py', 'tests/test_pds01_structured_candidate.py')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def package(tree, example_export, revision):
    verify_freeze()
    tree = tree.absolute()
    if not tree.is_relative_to(BASE) or any(p.is_symlink() or p.is_junction() for p in (tree, *tree.parents)):
        raise ValueError('UNLINKED_PRIVATE_TREE_REQUIRED')
    original = json.loads((BASE/'offline-v6-rc-20261205-02/manifest.json').read_bytes())
    for name, expected in original['files_sha256'].items():
        if sha(tree/name) != expected:
            raise ValueError('ORIGINAL_335_RC_PIN_DRIFT')
    export = json.loads(example_export.read_bytes())
    SyntheticBundle.model_validate(export['input'])
    if (export['report']['source_dataset'] != 'synthetic'
            or export['report']['execution'] != 'ACTUAL_LOCAL_MODELS'
            or export['report']['review_status'] != 'PENDING_ANALYST_REVIEW'
            or export['assessments']):
        raise ValueError('ACTUAL_UNREVIEWED_SYNTHETIC_EXAMPLE_ONLY')
    for name in ADDITIONS:
        target = tree/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    (tree/'examples/actual-synthetic-report.json').write_bytes(example_export.read_bytes())
    guide = (ROOT/'docs/engineering-preview-installation-2026-12-05.md').read_text(encoding='utf-8')
    (tree/'README-PREVIEW.md').write_text(guide, encoding='utf-8', newline='\n')
    versions = {d.metadata['Name']:d.version for d in importlib.metadata.distributions()}
    (tree/'installed-environment.json').write_text(json.dumps(versions, indent=2, sort_keys=True), encoding='utf-8')
    (tree/'requirements-engineering-preview-observed.txt').write_text(
        '# Observed exact versions; NOT verified wheels or clean-install proof\n' +
        '\n'.join(f'{k}=={v}' for k,v in sorted(versions.items(), key=lambda x:x[0].lower()))+'\n', encoding='utf-8')
    names = set(original['files_sha256']) | set(ADDITIONS) | {
        'INTERNAL-RC-NOTICE.txt', 'installed-environment.json', 'README-PREVIEW.md',
        'requirements-engineering-preview-observed.txt', 'examples/synthetic-incident.json',
        'examples/actual-synthetic-report.json'}
    pins = {}
    for name in sorted(names):
        path = tree/name
        if (not path.resolve().is_relative_to(tree.resolve()) or path.is_symlink()
                or path.suffix not in {'.py','.json','.md','.txt','.css'}
                or any(part in {'private','data','.env','secrets','.git','__pycache__'} for part in Path(name).parts)):
            raise ValueError('SOURCE_SYNTHETIC_ALLOWLIST_VIOLATION')
        pins[name] = sha(path)
    archive = tree.parent/f'egis-soc-engineering-preview-20261205-{revision:02d}.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
        for name in sorted(pins):
            z.write(tree/name, name)
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist()) == set(pins)
        assert all(hashlib.sha256(z.read(n)).hexdigest() == h for n,h in pins.items())
    manifest = {'schema':'ENGINEERING_PREVIEW_RELEASE_1','status':STATUS,
        'archive':archive.name,'archive_sha256':sha(archive),'archive_bytes':archive.stat().st_size,
        'files_sha256':pins,'original_RC_pins_preserved':len(original['files_sha256']),
        'demo_candidate':'V6 Structured provisional','selected_final_model':None,
        'operational_acceptance':'NOT_GRANTED','portable_release':False,
        'clean_dependencies_installed':False,'model_weights_included':False,
        'private_telemetry_or_gold_included':False,
        'README_links':'Companion report/repository references are external to this minimal runtime ZIP'}
    with (tree.parent/f'preview-release-manifest-{revision:02d}.json').open('x', encoding='utf-8') as stream:
        json.dump(manifest, stream, indent=2)
    return {k:v for k,v in manifest.items() if k!='files_sha256'} | {'files':len(pins)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tree', type=Path, required=True)
    parser.add_argument('--example-export', type=Path, required=True)
    parser.add_argument('--revision', type=int, choices=range(1, 100), required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.tree, args.example_export, args.revision)))
