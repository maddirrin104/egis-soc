"""Copy/check an explicit offline synthetic allowlist into an isolated folder."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST = ROOT / "docs/w8-offline-release-allowlist-v1.json"
MANIFEST = "clean-input-manifest.json"
COPIED_ALLOWLIST = "release-allowlist.json"
VERSION = "w8-offline-clean-input-1"


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _paths(raw: bytes) -> tuple[str, ...]:
    record = json.loads(raw)
    if (record.get("version") != "w8-offline-release-allowlist-1"
            or record.get("scope")
            != "OFFLINE_SYNTHETIC_INTERNAL_CANDIDATE_NOT_PUBLICATION_APPROVAL"
            or type(record.get("files")) is not list
            or type(record.get("deny_prefixes")) is not list
            or type(record.get("deny_exact")) is not list):
        raise ValueError("invalid_w8_release_allowlist")
    files = record["files"]
    if files != sorted(set(files)):
        raise ValueError("duplicate_or_unsorted_release_path")
    for name in files:
        path = PurePosixPath(name) if type(name) is str else None
        if (path is None or not name or name != path.as_posix()
                or "\\" in name or re.match(r"^[A-Za-z]:", name)
                or path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts)
                or name in record["deny_exact"]
                or any(name.startswith(prefix) for prefix in record["deny_prefixes"])):
            raise ValueError("unsafe_w8_release_path")
    return tuple(files)


def _safe_file(root: Path, name: str) -> Path:
    path = root / name
    current = root
    if current.is_symlink():
        raise ValueError("linked_release_root")
    for part in PurePosixPath(name).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("linked_release_path")
    if not path.is_file():
        raise ValueError("release_file_missing")
    return path


def prepare(output: Path, *, source: Path = ROOT,
            allowlist: Path = ALLOWLIST) -> dict:
    output = Path(output)
    if (output.exists() or output.is_symlink() or not output.parent.is_dir()
            or output.parent.is_symlink()):
        raise FileExistsError("clean_input_requires_new_directory")
    raw_list = _safe_file(allowlist.parent, allowlist.name).read_bytes()
    names = _paths(raw_list)
    source = Path(source)
    contents = {name: _safe_file(source, name).read_bytes() for name in names}
    output.mkdir()
    for name, raw in contents.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    with (output / COPIED_ALLOWLIST).open("xb") as stream:
        stream.write(raw_list)
    manifest = {"version": VERSION,
                "scope": "OFFLINE_SYNTHETIC_INTERNAL_CANDIDATE",
                "allowlist_sha256": _sha(raw_list),
                "file_sha256": {name: _sha(raw) for name, raw in contents.items()}}
    with (output / MANIFEST).open("xb") as stream:
        stream.write(_canonical(manifest))
    return check(output)


def check(output: Path) -> dict:
    output = Path(output)
    if not output.is_dir() or output.is_symlink():
        raise ValueError("clean_input_missing")
    raw_list = _safe_file(output, COPIED_ALLOWLIST).read_bytes()
    names = _paths(raw_list)
    raw_manifest = _safe_file(output, MANIFEST).read_bytes()
    manifest = json.loads(raw_manifest)
    expected_files = set(names) | {COPIED_ALLOWLIST, MANIFEST}
    actual_files = {path.relative_to(output).as_posix()
                    for path in output.rglob("*") if path.is_file() or path.is_symlink()}
    if (raw_manifest != _canonical(manifest)
            or manifest.get("version") != VERSION
            or manifest.get("scope") != "OFFLINE_SYNTHETIC_INTERNAL_CANDIDATE"
            or manifest.get("allowlist_sha256") != _sha(raw_list)
            or set(manifest.get("file_sha256", {})) != set(names)
            or actual_files != expected_files
            or any(_sha(_safe_file(output, name).read_bytes())
                   != manifest["file_sha256"][name] for name in names)):
        raise ValueError("clean_input_manifest_drift")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = check(args.output) if args.check else prepare(args.output)
    print(json.dumps({"status": "PASS", "files": len(result["file_sha256"]),
                      "check": args.check, "manifest_sha256": _sha(_canonical(result))},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
