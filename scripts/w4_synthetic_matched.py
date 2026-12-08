"""Archive a deterministic W4 matched diagnostic on authored synthetic train cases.

V2 probabilities come from the already pinned W4-03 synthetic run. This
replays those scores through the current matched V2/V3 path; it does not run
the model again or admit PDS-01, human gold, or held-out data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

from egis_soc.development.fusion import FusionPolicy, SyntheticV3Verifier
from egis_soc.development.matched_evaluation import synthetic_run_report
from egis_soc.development.w4_diagnostic import validate_fixture, verify_result
from egis_soc.development_v2 import DevelopmentV2, MODEL_ID, MODEL_REVISION
from egis_soc.public_pilot_intake import _assert_no_links


WORKSPACE = Path(__file__).resolve().parents[1]
FIXTURE = WORKSPACE / "tests/fixtures/w4_matched_synthetic_v1.json"
SOURCE_ROOT = WORKSPACE / "experiments/w4_matched_synthetic_v1"
ROOT = WORKSPACE / "experiments/w4_05_synthetic_matched_v1"
VERSION = "w4-05-synthetic-matched-archive-1"
SOURCE_MANIFEST_SHA256 = "4e0d32dc51ac029d3d90ddfe71d7945dfff9f72c4d264f7c0a96f7111efb9684"
SOURCE_RESULT_SHA256 = "1a454825997d3e315e05d2eb883d6fdcdc9ebc4a728d2a5da0605718b6314f7a"
CODE_PATHS = (
    "src/egis_soc/development/contract.py",
    "src/egis_soc/development/fusion.py",
    "src/egis_soc/development/rules.py",
    "src/egis_soc/development/matched_evaluation.py",
    "src/egis_soc/development/w4_diagnostic.py",
    "src/egis_soc/development_v2.py",
    "scripts/w4_synthetic_matched.py",
)
OUTPUT_NAMES = frozenset({"input-manifest.json", "config.json", "result.json",
                          "report.md", "manifest.json"})
SCORE_ORDER = ("contradiction", "entailment", "neutral")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _load_inputs() -> tuple[dict, dict, dict, bytes, bytes]:
    for path in (FIXTURE, SOURCE_ROOT / "manifest.json", SOURCE_ROOT / "result.json"):
        _assert_no_links(path)
    fixture_raw = FIXTURE.read_bytes()
    source_manifest_raw = (SOURCE_ROOT / "manifest.json").read_bytes()
    source_result_raw = (SOURCE_ROOT / "result.json").read_bytes()
    if (_sha(source_manifest_raw) != SOURCE_MANIFEST_SHA256
            or _sha(source_result_raw) != SOURCE_RESULT_SHA256):
        raise ValueError("w4_03_source_pin_changed")
    fixture = json.loads(fixture_raw)
    source_manifest = json.loads(source_manifest_raw)
    source_result = json.loads(source_result_raw)
    if (source_manifest["fixture_sha256"] != _sha(fixture_raw)
            or source_manifest["result_sha256"] != SOURCE_RESULT_SHA256
            or source_manifest["model_id"] != MODEL_ID
            or source_manifest["model_revision"] != MODEL_REVISION):
        raise ValueError("w4_03_source_binding_changed")
    verify_result(fixture, source_result)
    return fixture, source_manifest, source_result, fixture_raw, source_manifest_raw


class _ArchivedScoreReplay:
    """Replay V2 scores in pinned case order, without reading authored answers."""

    def __init__(self, records: list[dict]) -> None:
        self.records = records
        self.calls = 0

    def score(self, premise: str, hypothesis: str) -> tuple[tuple[float, float, float], bool]:
        if not premise or not hypothesis or self.calls >= len(self.records):
            raise ValueError("w4_03_score_replay_out_of_scope")
        arm = self.records[self.calls]["arms"]["V2"]
        self.calls += 1
        scores = arm["nli_scores"]
        if (set(scores) != set(SCORE_ORDER)
                or any(type(scores[label]) not in (int, float)
                       or not math.isfinite(scores[label]) or scores[label] <= 0
                       for label in SCORE_ORDER)
                or not math.isclose(sum(scores.values()), 1.0, abs_tol=1e-8)
                or type(arm["truncated"]) is not bool):
            raise ValueError("w4_03_scores_invalid")
        return tuple(math.log(scores[label]) for label in SCORE_ORDER), arm["truncated"]


def _summary(report: dict) -> bytes:
    evaluation = report["evaluation"]
    v2, v3 = (evaluation["arms"][arm] for arm in ("V2", "V3"))
    lines = [
        "# W4-05 matched synthetic diagnostic",
        "",
        "Authored synthetic train cases only; archived W4-03 V2 scores are replayed,",
        "not inferred again. Results are DESCRIPTIVE_NOT_CONFIRMATORY and NOT_GOLD.",
        "",
        f"- Cases: {evaluation['case_count']} (same ordered input and one V2 score call per pair).",
        f"- V2 errors: {json.dumps(v2['error_counts'], sort_keys=True)}; review {v2['review_count']}/{evaluation['case_count']}.",
        f"- V3 errors: {json.dumps(v3['error_counts'], sort_keys=True)}; review {v3['review_count']}/{evaluation['case_count']}.",
        f"- V2/V3 failure counts: {v2['failure_count']}/{v3['failure_count']}.",
        "- Undefined metric values are JSON null (NA); the FSR denominator remains proposed.",
        "- D-032 is uncalibrated; no PDS-01, real pilot M2, or confirmatory RQ1 claim.",
        "",
    ]
    return "\n".join(lines).encode("utf-8")


def _artifacts() -> dict[str, bytes]:
    fixture, source_manifest, source_result, fixture_raw, source_manifest_raw = _load_inputs()
    cases = validate_fixture(fixture)
    source_cases = source_result["cases"]
    if [request.pair.pair_id for request, _ in cases] != [
            row["case_id"] for row in source_cases]:
        raise ValueError("w4_03_case_order_changed")
    backend = _ArchivedScoreReplay(source_cases)
    policy = FusionPolicy()
    report = synthetic_run_report(cases, SyntheticV3Verifier(DevelopmentV2(backend),
                                                              policy=policy))
    diagnostics = report["evaluation"]["case_diagnostics"]
    if (backend.calls != len(cases)
            or report["evaluation"]["gold_provenance"] != "SYNTHETIC_KNOWN_ANSWER"
            or report["evaluation"]["status"] != "DESCRIPTIVE_NOT_CONFIRMATORY"
            or report["evaluation"]["confirmatory_eligible"] is not False
            or any(row["pair_id"] != source["case_id"]
                   or any(row["arms"][arm]["prediction"]
                          != source["arms"][arm]["prediction"]
                          for arm in ("V2", "V3"))
                   for row, source in zip(diagnostics, source_cases, strict=True))):
        raise ValueError("w4_03_matched_replay_changed")
    input_manifest = {
        "version": VERSION, "dataset_kind": "authored_synthetic_train",
        "gold_status": "NOT_GOLD", "fixture_sha256": _sha(fixture_raw),
        "ordered_cases": [
            {"pair_id": request.pair.pair_id,
             "incident_id": request.pair.incident_id,
             "tenant_id": request.pair.tenant_id,
             "ordered_evidence_ids": list(request.pair.evidence_ids),
             "citation_ids": list(request.citation_ids),
             "input_sha256": row["input_sha256"]}
            for (request, _), row in zip(cases, diagnostics, strict=True)
        ],
    }
    config = {
        "version": VERSION, "score_backend": "PINNED_W4_03_V2_PROBABILITY_REPLAY",
        "model_executed_in_this_run": False,
        "model_id": MODEL_ID, "model_revision": MODEL_REVISION,
        "source_manifest_sha256": _sha(source_manifest_raw),
        "source_result_sha256": SOURCE_RESULT_SHA256,
        "source_model_cache_hashes_sha256": _sha(_json_bytes(
            source_manifest["model_cache_file_sha256"])),
        "policy_version": policy.version, "policy_sha256": policy.sha256,
        "policy_calibration_status": policy.calibration_status,
        "minimum_top_probability": format(policy.minimum_top_probability, ".17g"),
        "minimum_margin": format(policy.minimum_margin, ".17g"),
        "seed": None, "rng_used": False,
        "pairing": "ONE_ORDERED_INPUT_ONE_SHARED_V2_SCORE_CALL",
        "failure_routing": "INSUFFICIENT_REVIEW_WITH_FAILURE_TAG",
        "python_version": ".".join(map(str, sys.version_info[:3])),
    }
    files = {
        "input-manifest.json": _json_bytes(input_manifest),
        "config.json": _json_bytes(config),
        "result.json": _json_bytes(report),
        "report.md": _summary(report),
    }
    code_hashes = {}
    for name in CODE_PATHS:
        path = WORKSPACE / name
        _assert_no_links(path)
        code_hashes[name] = _sha(path.read_bytes())
    manifest = {
        "version": VERSION, "dataset_kind": "authored_synthetic_train",
        "gold_status": "NOT_GOLD", "status": "DESCRIPTIVE_NOT_CONFIRMATORY",
        "fixture_sha256": _sha(fixture_raw),
        "source_manifest_sha256": SOURCE_MANIFEST_SHA256,
        "source_result_sha256": SOURCE_RESULT_SHA256,
        "code_sha256": code_hashes,
        "output_sha256": {name: _sha(raw) for name, raw in files.items()},
        "case_count": len(cases),
    }
    files["manifest.json"] = _json_bytes(manifest)
    return files


def create(root: Path = ROOT) -> dict:
    """Create one immutable local archive; existing output is never overwritten."""
    _assert_no_links(root)
    files = _artifacts()
    if root.exists():
        raise FileExistsError("w4_05_archive_exists; use --check")
    root.mkdir(parents=True, exist_ok=False)
    for name, raw in files.items():
        with (root / name).open("xb") as stream:
            stream.write(raw)
    return json.loads(files["manifest.json"])


def check(root: Path = ROOT) -> dict:
    """Check exact files, hashes, current code/source pins and deterministic replay."""
    _assert_no_links(root)
    if not root.is_dir() or {path.name for path in root.iterdir()} != OUTPUT_NAMES:
        raise ValueError("w4_05_archive_file_set_changed")
    expected = _artifacts()
    for name, raw in expected.items():
        path = root / name
        _assert_no_links(path)
        if path.read_bytes() != raw:
            raise ValueError(f"w4_05_archive_or_replay_changed:{name}")
    return json.loads(expected["manifest.json"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="Verify hashes, pins and exact deterministic replay")
    args = parser.parse_args()
    manifest = check() if args.check else create()
    print(json.dumps({
        "status": "PASS_SYNTHETIC_DEV_ONLY", "case_count": manifest["case_count"],
        "manifest_sha256": _sha(_json_bytes(manifest)),
        "model_executed_in_this_run": False,
        "confirmatory_eligible": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
