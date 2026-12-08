"""Verify the engineering delivery configuration without importing model runtimes."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path,
                        default=Path('configs/engineering-release-2026-12-02.json'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads(args.manifest.read_bytes())
    assert manifest['scope'] == 'DEVELOPMENT_ENGINEERING_RELEASE_NOT_CONFIRMATORY_LOCK'
    for name, digest in manifest['file_sha256'].items():
        path = root / name
        assert path.resolve().is_relative_to(root) and not path.is_symlink(), name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, name
    print(f"PASS engineering release pins: {len(manifest['file_sha256'])} files")


if __name__ == '__main__':
    main()
