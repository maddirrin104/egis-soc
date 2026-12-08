"""Create/check a hash-bound synthetic W3 retrieval/V1/V2 benchmark report."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from egis_soc.development_benchmark import (
    PROVENANCE, _canonical_metric_value, write_experiment_log,
)
from egis_soc.development_benchmark_run import run_fixture, verify_result
from egis_soc.development_v1 import SEED
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION
from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_review_workflow import _checked, _write_new
from egis_soc.public_pilot_intake import _assert_no_links
from w3_development_smoke import (
    ROOT as SMOKE_ROOT, SMOKE_MANIFEST_SHA256, _model_cache_hashes,
)
from w3_v2_batch_qa import CACHE


WORKSPACE = Path(__file__).resolve().parents[1]
FIXTURE = WORKSPACE / "tests/fixtures/w3_development_benchmark_v1.json"
ROOT = Path("D:/ml-for-cs/egis-w2-backup/pds01/w3-development-benchmark-v1")
VERSION = "w3-synthetic-development-benchmark-run-1"
CODE_PATHS = (
    "src/egis_soc/development_benchmark.py",
    "src/egis_soc/development_benchmark_run.py",
    "src/egis_soc/development_data.py",
    "src/egis_soc/development_retrieval.py",
    "src/egis_soc/development_v1.py",
    "src/egis_soc/development_v2.py",
    "scripts/w3_development_benchmark.py",
)
OUTPUT_NAMES = ("result.json", "v1_experiment.json", "v2_experiment.json")


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _result_bytes(result: dict) -> bytes:
    return json.dumps(result, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _inputs() -> tuple[dict, dict[str, str]]:
    _assert_no_links(FIXTURE)
    fixture = json.loads(FIXTURE.read_bytes())
    _checked(SMOKE_ROOT / "manifest.json", SMOKE_MANIFEST_SHA256)
    smoke_manifest = json.loads((SMOKE_ROOT / "manifest.json").read_bytes())
    for name, digest in smoke_manifest["output_sha256"].items():
        _checked(SMOKE_ROOT / name, digest)
    technical = json.loads((SMOKE_ROOT / "technical_smoke.json").read_bytes())
    synthetic = json.loads((SMOKE_ROOT / "synthetic_experiment.json").read_bytes())
    if (technical["v2"]["model_id"] != MODEL_ID
            or technical["v2"]["revision"] != MODEL_REVISION
            or any(_sha(WORKSPACE / name) != synthetic["code_sha256"][name]
                   for name in ("src/egis_soc/development_benchmark.py",
                                "src/egis_soc/development_retrieval.py",
                                "src/egis_soc/development_v1.py",
                                "src/egis_soc/development_v2.py"))):
        raise ValueError("w3_benchmark_pinned_implementation_changed")
    os.environ["HF_HOME"] = str(CACHE)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    hashes = _model_cache_hashes()
    if hashes != technical["v2"]["model_cache_file_sha256"]:
        raise ValueError("w3_benchmark_pinned_model_changed")
    return fixture, hashes


def _logs(result: dict, code_hashes: dict[str, str]) -> dict[str, bytes]:
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        raw = {}
        for arm in ("v1", "v2"):
            name = f"{arm}_experiment.json"
            path = folder / name
            write_experiment_log(
                path, retrieval=result["retrieval"]["metrics"],
                classification=result["classification"][arm]["metrics"],
                code_sha256=code_hashes, seed=SEED)
            raw[name] = path.read_bytes()
        return raw


def _verify_logs(result: dict) -> None:
    for arm in ("v1", "v2"):
        record = json.loads((ROOT / f"{arm}_experiment.json").read_bytes())
        if (record["dataset_kind"] != "synthetic"
                or record["label_provenance"] != PROVENANCE
                or record["gold_status"] != "NOT_GOLD"
                or record["real_pilot_recall_f1"] != "NOT_RUN_NO_HUMAN_REVIEWED_GOLD"
                or record["retrieval"] != _canonical_metric_value(result["retrieval"]["metrics"])
                or record["classification"] != _canonical_metric_value(
                    result["classification"][arm]["metrics"])):
            raise ValueError("w3_benchmark_experiment_log_changed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    _assert_no_links(ROOT)
    fixture, model_hashes = _inputs()
    fixture_hash = _sha(FIXTURE)
    code_hashes = {name: _sha(WORKSPACE / name) for name in CODE_PATHS}
    if args.check:
        manifest = json.loads((ROOT / "manifest.json").read_bytes())
        if (manifest.get("version") != VERSION
                or manifest.get("fixture_sha256") != fixture_hash
                or manifest.get("code_sha256") != code_hashes
                or manifest.get("smoke_manifest_sha256") != SMOKE_MANIFEST_SHA256
                or manifest.get("model_id") != MODEL_ID
                or manifest.get("model_revision") != MODEL_REVISION
                or manifest.get("model_cache_file_sha256") != model_hashes
                or set(manifest.get("output_sha256", {})) != set(OUTPUT_NAMES)
                or {path.name for path in ROOT.iterdir()} != set(OUTPUT_NAMES) | {"manifest.json"}):
            raise ValueError("w3_benchmark_manifest_invalid")
        for name, digest in manifest["output_sha256"].items():
            _checked(ROOT / name, digest)
        result = json.loads((ROOT / "result.json").read_bytes())
        verify_result(fixture, result)
        _verify_logs(result)
    else:
        if ROOT.exists() and any(ROOT.iterdir()):
            raise FileExistsError("w3_benchmark_exists; use --check")
        result = run_fixture(fixture)
        verify_result(fixture, result)
        result.update({"run_version": VERSION,
                       "created_at_utc": datetime.now(timezone.utc).isoformat(),
                       "fixture_sha256": fixture_hash,
                       "model_id": MODEL_ID, "model_revision": MODEL_REVISION,
                       "v1_seed": SEED,
                       "python_dependencies": {name: version(name) for name in
                                               ("scikit-learn", "torch", "transformers")}})
        output = {"result.json": _result_bytes(result), **_logs(result, code_hashes)}
        manifest = {"version": VERSION, "fixture_sha256": fixture_hash,
                    "code_sha256": code_hashes,
                    "smoke_manifest_sha256": SMOKE_MANIFEST_SHA256,
                    "model_id": MODEL_ID, "model_revision": MODEL_REVISION,
                    "model_cache_file_sha256": model_hashes,
                    "output_sha256": {name: hashlib.sha256(raw).hexdigest()
                                      for name, raw in output.items()}}
        ROOT.mkdir(exist_ok=True)
        for name, raw in output.items():
            _write_new(ROOT / name, raw)
        _write_new(ROOT / "manifest.json", canonical_bytes(manifest))
    print(json.dumps({"result": "PASS_SYNTHETIC_DEV_ONLY",
                      "manifest": str(ROOT / "manifest.json"),
                      "manifest_sha256": _sha(ROOT / "manifest.json"),
                      "queries": len(result["retrieval"]["cases"]),
                      "pairs": result["evaluation_pair_count"],
                      "real_pilot_recall_f1": result["real_pilot_recall_f1"]},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
