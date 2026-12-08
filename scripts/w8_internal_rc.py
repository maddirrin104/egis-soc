"""Build, seal and verify a local-only W8 offline release candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
README_TEMPLATE = ROOT / "docs/w8-internal-rc-readme-v1.md"
NOTICE_TEMPLATE = ROOT / "docs/w8-internal-rc-notice-v1.md"
ARCHIVE = "experiments/w8_02_synthetic_demo_internal_rc1"
OLD_ARCHIVE_PREFIX = "experiments/w8_02_synthetic_demo_v14/"
MANIFEST = "INTERNAL_RC_MANIFEST.json"
ACCEPTANCE = "INTERNAL_RC_ACCEPTANCE.md"
VERSION = "egis-soc-offline-synthetic-internal-rc1"


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(record: object) -> bytes:
    return (json.dumps(record, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _write_new(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _files(root: Path) -> dict[str, Path]:
    if not root.is_dir() or root.is_symlink():
        raise ValueError("internal_rc_root_invalid")
    result = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("internal_rc_link_forbidden")
        if path.is_file():
            name = path.relative_to(root).as_posix()
            if (name == ".env" or name.startswith((".git/", ".venv/", "data/",
                    "private/", "review/", "egis-w2-backup/"))
                    or "owner-response" in name or "rights-receipt" in name
                    or name.startswith(("experiments/w8_natural_actual_",
                                         "experiments/w8_02_actual_"))):
                raise ValueError("internal_rc_denied_file")
            result[name] = path
    return result


def _links(root: Path, *, allow_pending: bool = False) -> list[str]:
    text = (root / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\[[^]]+\]\(([^)]+)\)", text)
    pending = {MANIFEST, ACCEPTANCE} if allow_pending else set()
    return [link for link in links if not re.match(r"^[a-z]+://", link)
            and link.split("#", 1)[0].strip("<>") not in pending
            and not (root / link.split("#", 1)[0].strip("<>")).exists()]


def _expected_names(source: dict) -> set[str]:
    base = {name for name in source["file_sha256"]
            if not name.startswith(OLD_ARCHIVE_PREFIX)}
    return base | {"scripts/w8_internal_rc.py", "INTERNAL_USE_NOTICE.md",
                   "release-source-allowlist.json", "origin-snapshot-manifest.json",
                   "release-build-plan.json", ACCEPTANCE,
                   ARCHIVE + "/manifest.json", ARCHIVE + "/positive.json",
                   ARCHIVE + "/negative.json"}


def build(output: Path, source_snapshot: Path) -> dict:
    from w8_release_preflight import check as check_source

    output = Path(output)
    source_snapshot = Path(source_snapshot)
    if (output.exists() or output.is_symlink() or not output.parent.is_dir()
            or output.parent.is_symlink()):
        raise FileExistsError("internal_rc_stage_requires_new_directory")
    origin = check_source(source_snapshot)
    names = sorted(origin["file_sha256"])
    readme_raw = README_TEMPLATE.read_bytes()
    notice_raw = NOTICE_TEMPLATE.read_bytes()
    output.mkdir()
    for name in names:
        if name.startswith(OLD_ARCHIVE_PREFIX):
            continue
        raw = readme_raw if name == "README.md" else (source_snapshot / name).read_bytes()
        _write_new(output / name, raw)
    _write_new(output / "scripts/w8_internal_rc.py", Path(__file__).read_bytes())
    _write_new(output / "INTERNAL_USE_NOTICE.md", notice_raw)
    _write_new(output / "release-source-allowlist.json",
               (source_snapshot / "release-allowlist.json").read_bytes())
    _write_new(output / "origin-snapshot-manifest.json",
               (source_snapshot / "clean-input-manifest.json").read_bytes())
    stage = {
        "version": VERSION, "status": "STAGING_NOT_ACCEPTED",
        "origin_manifest_sha256": _sha((output / "origin-snapshot-manifest.json").read_bytes()),
        "origin_allowlist_sha256": _sha((output / "release-source-allowlist.json").read_bytes()),
        "readme_override_sha256": _sha(readme_raw),
        "excluded_historical_archive": OLD_ARCHIVE_PREFIX,
        "created_archive": ARCHIVE,
    }
    _write_new(output / "release-build-plan.json", _canonical(stage))
    environment = {**os.environ, "PYTHONPATH":
                   os.pathsep.join((str(output / "src"), str(output / "scripts"))),
                   "PYTHONDONTWRITEBYTECODE": "1"}
    (output / ARCHIVE).parent.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        [sys.executable, "-B", str(output / "scripts/w8_offline_demo.py"),
         "--output", str(output / ARCHIVE)],
        cwd=output, env=environment, capture_output=True, text=True,
        check=False, timeout=60)
    if completed.returncode != 0:
        raise RuntimeError("internal_rc_offline_archive_create_failed")
    if _links(output, allow_pending=True):
        raise ValueError("internal_rc_readme_missing_links")
    return {"status": "STAGING", "files": len(_files(output)),
            "origin_manifest_sha256": stage["origin_manifest_sha256"]}


def seal(output: Path) -> dict:
    output = Path(output)
    if (output / MANIFEST).exists() or not (output / ACCEPTANCE).is_file():
        raise ValueError("internal_rc_acceptance_required_for_seal")
    files = _files(output)
    if (_links(output, allow_pending=True) or set(files) != _expected_names(
            json.loads((output / "origin-snapshot-manifest.json").read_bytes()))
            or not (output / ARCHIVE / "manifest.json").is_file()
            or files.get("README.md") is None
            or files.get("INTERNAL_USE_NOTICE.md") is None):
        raise ValueError("internal_rc_stage_incomplete")
    source = json.loads((output / "origin-snapshot-manifest.json").read_bytes())
    if _sha((output / "origin-snapshot-manifest.json").read_bytes()) != json.loads(
            (output / "release-build-plan.json").read_bytes())["origin_manifest_sha256"]:
        raise ValueError("internal_rc_origin_drift")
    for name, digest in source["file_sha256"].items():
        if name != "README.md" and not name.startswith(OLD_ARCHIVE_PREFIX):
            if name not in files or _sha(files[name].read_bytes()) != digest:
                raise ValueError("internal_rc_source_drift")
    result = {
        "version": VERSION, "classification": "LOCAL_INTERNAL_ONLY_NOT_PUBLIC",
        "origin_manifest_sha256": _sha((output / "origin-snapshot-manifest.json").read_bytes()),
        "origin_allowlist_sha256": _sha((output / "release-source-allowlist.json").read_bytes()),
        "readme_sha256": _sha((output / "README.md").read_bytes()),
        "archive_manifest_sha256": _sha((output / ARCHIVE / "manifest.json").read_bytes()),
        "file_sha256": {name: _sha(path.read_bytes()) for name, path in sorted(files.items())},
        "public_release": "BLOCKED_PENDING_RIGHTS_AND_LICENSE",
        "research_completion": "BLOCKED_NOT_GOLD",
    }
    _write_new(output / MANIFEST, _canonical(result))
    return check(output)


def check(output: Path) -> dict:
    output = Path(output)
    files = _files(output)
    if MANIFEST not in files:
        raise ValueError("internal_rc_manifest_missing")
    raw = files[MANIFEST].read_bytes()
    manifest = json.loads(raw)
    source = json.loads(files["origin-snapshot-manifest.json"].read_bytes())
    if (raw != _canonical(manifest)
            or manifest.get("version") != VERSION
            or manifest.get("classification") != "LOCAL_INTERNAL_ONLY_NOT_PUBLIC"
            or set(files) != _expected_names(source) | {MANIFEST}
            or set(manifest.get("file_sha256", {})) != set(files) - {MANIFEST}
            or any(_sha(files[name].read_bytes()) != digest
                   for name, digest in manifest["file_sha256"].items())
            or manifest.get("archive_manifest_sha256")
            != _sha(files[ARCHIVE + "/manifest.json"].read_bytes())
            or manifest.get("readme_sha256") != _sha(files["README.md"].read_bytes())
            or _links(output)):
        raise ValueError("internal_rc_manifest_or_link_drift")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--seal", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-snapshot", type=Path)
    args = parser.parse_args()
    if args.build:
        if args.source_snapshot is None:
            parser.error("--source-snapshot is required with --build")
        result = build(args.output, args.source_snapshot)
    else:
        result = seal(args.output) if args.seal else check(args.output)
    print(json.dumps({"status": result.get("status", "PASS"),
                      "files": len(result.get("file_sha256", {})) or result.get("files"),
                      "manifest_sha256": _sha(_canonical(result)) if "file_sha256" in result else None},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
