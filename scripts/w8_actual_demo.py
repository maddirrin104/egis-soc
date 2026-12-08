"""Create or verify a W8 synthetic actual-model diagnostic archive."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.summarization.atomization import AtomizationFailure
from egis_soc.summarization.generation import GenerationConfig, GenerationFailure
from egis_soc.w8_actual import ACTUAL_FIXTURES, VERSION, run_actual_case
from egis_soc.w8_demo import ROOT


SOURCE_FILES = (
    "src/egis_soc/w8_actual.py", "src/egis_soc/w8_demo.py",
    "src/egis_soc/development_v2.py", "src/egis_soc/development/fusion.py",
    "src/egis_soc/development/rules.py",
    "src/egis_soc/summarization/generation.py",
    "src/egis_soc/summarization/atomization.py",
    "src/egis_soc/summarization/s1.py", "src/egis_soc/summarization/s2.py",
    "src/egis_soc/summarization/s3.py",
    "src/egis_soc/summarization/omission.py",
    "src/egis_soc/summarization/final_report.py",
    "scripts/w8_actual_demo.py",
    "scripts/w8_natural_train_demo.py",
)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _write_new(path: Path, value: object) -> None:
    with path.open("xb") as stream:
        stream.write(canonical_bytes(value))
        stream.flush()
        os.fsync(stream.fileno())


def _manifest(target: Path, case: str, status: str) -> dict:
    return {"version": VERSION, "status": status, "case": case,
            "classification": "SYNTHETIC_DEVELOPMENT_NOT_GOLD",
            "fixture_sha256": _sha(ACTUAL_FIXTURES[case].read_bytes()),
            "source_sha256": {name: _sha((ROOT / name).read_bytes())
                              for name in SOURCE_FILES},
            "file_sha256": {path.relative_to(target).as_posix(): _sha(path.read_bytes())
                            for path in sorted(target.rglob("*"))
                            if path.is_file() and
                            path.relative_to(target).as_posix() != "manifest.json"},
            "research_evaluation": "NOT_RUN", "real_splunk": "NOT_RUN"}


def create(target: Path, case: str, config: GenerationConfig, *,
           generation_backend=None, nli_backend=None,
           replay_generation: Path | None = None) -> dict:
    target = Path(target)
    if case not in ACTUAL_FIXTURES:
        raise ValueError("unknown_synthetic_case")
    if target.exists() or target.is_symlink():
        raise FileExistsError("w8_actual_archive_exists")
    if not target.parent.is_dir() or target.parent.is_symlink():
        raise ValueError("w8_actual_archive_parent_required")
    target.mkdir(exist_ok=False)
    try:
        report, diagnostics = run_actual_case(
            case, target / "generation", config,
            generation_backend=generation_backend, nli_backend=nli_backend,
            replay_generation=replay_generation)
        _write_new(target / "report.json", report)
        _write_new(target / "diagnostics.json", diagnostics)
        status = "PASS"
    except Exception as error:
        # Do not persist exception text: backend exceptions may contain private data.
        safe_reasons = {"PINNED_NLI_UNAVAILABLE_OR_MISMATCH",
                        "PINNED_NLI_LABEL_MISMATCH",
                        "generated_cross_incident_or_unknown_citation",
                        "MODEL_NOT_AVAILABLE", "MODEL_DIGEST_CHANGED",
                        "GENERATION_TIMEOUT", "GENERATION_TRUNCATED",
                        "INVALID_JSON", "INVALID_DRAFT_SCHEMA",
                        "LOCAL_BACKEND_UNAVAILABLE",
                        "CITATION_POSITION_UNRESOLVED",
                        "CITATION_OUTSIDE_FIXED_EVIDENCE",
                        "replayed_generation_drift"}
        reason = (str(error) if type(error) in {ValueError, RuntimeError,
                                              GenerationFailure, AtomizationFailure}
                  and str(error) in safe_reasons else type(error).__name__)
        status = ("BLOCKED" if reason in {
            "PINNED_NLI_UNAVAILABLE_OR_MISMATCH", "MODEL_NOT_AVAILABLE",
            "LOCAL_BACKEND_UNAVAILABLE"} else "FAIL")
        _write_new(target / "failure.json", {"status": status, "reason": reason})
    manifest = _manifest(target, case, status)
    _write_new(target / "manifest.json", manifest)
    return manifest


def check(target: Path) -> dict:
    target = Path(target)
    if not target.is_dir() or target.is_symlink():
        raise ValueError("w8_actual_archive_missing")
    path = target / "manifest.json"
    if not path.is_file() or path.is_symlink():
        raise ValueError("w8_actual_manifest_missing")
    raw = path.read_bytes()
    manifest = json.loads(raw)
    if (raw != canonical_bytes(manifest)
            or manifest.get("case") not in ACTUAL_FIXTURES
            or manifest != _manifest(target, manifest["case"], manifest["status"])
            or {item.relative_to(target).as_posix() for item in target.rglob("*")
                if item.is_file()} != set(manifest["file_sha256"]) | {"manifest.json"}
            or any(item.is_symlink() for item in target.rglob("*"))):
        raise ValueError("w8_actual_archive_drift")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", choices=tuple(ACTUAL_FIXTURES), default="positive")
    parser.add_argument("--model")
    parser.add_argument("--digest")
    parser.add_argument("--replay-generation", type=Path,
                        help="Verify and copy a saved W5 generation archive; no LLM call")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        result = check(args.output)
    else:
        if not args.model or not args.digest:
            parser.error("--model and --digest are required for a new run")
        result = create(args.output, args.case,
                        GenerationConfig(args.model, args.digest),
                        replay_generation=args.replay_generation)
    print(json.dumps({"archive": str(args.output), "status": result["status"],
                      "check": args.check}, sort_keys=True))
    return 0 if result["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
