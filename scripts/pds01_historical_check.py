"""Verify an immutable D-035 archive against its preserved source snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from egis_soc.integrity import canonical_bytes


def _sha(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing_or_linked_historical_file")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(archive: Path, source_snapshot: Path) -> dict:
    archive, source_snapshot = Path(archive), Path(source_snapshot)
    if (not archive.is_dir() or archive.is_symlink()
            or not source_snapshot.is_dir() or source_snapshot.is_symlink()):
        raise ValueError("invalid_historical_archive_or_snapshot")
    manifest_path = archive / "manifest.json"
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if raw != canonical_bytes(manifest):
        raise ValueError("noncanonical_historical_manifest")
    source_hashes = manifest.get("source_sha256")
    files = manifest.get("file_sha256")
    if (type(source_hashes) is not dict or not source_hashes
            or type(files) is not dict or not files
            or {path.name for path in archive.iterdir()} != set(files) | {"manifest.json"}):
        raise ValueError("historical_manifest_file_set_invalid")
    for relative, expected in source_hashes.items():
        path = (source_snapshot / relative).resolve()
        if (not path.is_relative_to(source_snapshot.resolve())
                or _sha(path) != expected):
            raise ValueError("historical_source_hash_mismatch")
    for name, expected in files.items():
        if (Path(name).name != name or _sha(archive / name) != expected):
            raise ValueError("historical_output_hash_mismatch")
    result = json.loads((archive / "result.json").read_bytes())
    if result.get("status") != manifest.get("status"):
        raise ValueError("historical_result_status_mismatch")
    return {
        "archive_status": manifest["status"],
        "source_file_count": len(source_hashes),
        "output_file_count": len(files),
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "integrity": "PASS_SOURCE_SNAPSHOT",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--source-snapshot", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.archive, args.source_snapshot), sort_keys=True))


if __name__ == "__main__":
    main()
