"""Create/check private, offline V2 batch and repeated-run development QA."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from egis_soc.development import DevelopmentV2, NLIPair, load_private_pds01_group
from egis_soc.development_data import PDS01_GROUPS
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION
from egis_soc.development_v2_qa import run_repeated_batch
from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_review_workflow import PROVISIONAL_ROOT, _checked, _write_new
from egis_soc.public_pilot_intake import _assert_no_links
from w2_pds01_automated_review import OUTPUT as AUTOMATED_ROOT, validate_output
from w3_development_smoke import (
    AUTOMATED_SHA256, CHECKPOINT, CHECKPOINT_SHA256, ROOT as SMOKE_ROOT,
    SMOKE_MANIFEST_SHA256, _model_cache_hashes,
)


WORKSPACE = Path(__file__).resolve().parents[1]
ROOT = Path("D:/ml-for-cs/egis-w2-backup/pds01/w3-v2-batch-qa-v1")
CACHE = Path("D:/ml-for-cs/egis-w2-backup/hf-model-cache")
VERSION = "w3-v2-batch-repeated-qa-1"
EXPECTED_PAIRS = 50


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _qa_bytes(value: dict) -> bytes:
    """Retain finite model probabilities without weakening manifest encoding."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _pinned_inputs() -> tuple[dict, dict, dict[str, str]]:
    _checked(CHECKPOINT, CHECKPOINT_SHA256)
    _checked(AUTOMATED_ROOT / "manifest.json", AUTOMATED_SHA256)
    review = validate_output(AUTOMATED_ROOT)
    _checked(SMOKE_ROOT / "manifest.json", SMOKE_MANIFEST_SHA256)
    smoke_manifest = json.loads((SMOKE_ROOT / "manifest.json").read_bytes())
    for name, digest in smoke_manifest["output_sha256"].items():
        _checked(SMOKE_ROOT / name, digest)
    smoke = json.loads((SMOKE_ROOT / "technical_smoke.json").read_bytes())
    synthetic = json.loads((SMOKE_ROOT / "synthetic_experiment.json").read_bytes())
    v2_path = WORKSPACE / "src/egis_soc/development_v2.py"
    if (_sha(v2_path) != synthetic["code_sha256"]["src/egis_soc/development_v2.py"]
            or smoke["v2"]["model_id"] != MODEL_ID
            or smoke["v2"]["revision"] != MODEL_REVISION
            or review["pair_label_counts"] != {
                "supported": 46, "contradicted": 1, "insufficient": 3}):
        raise ValueError("v2_qa_pinned_source_or_model_changed")
    os.environ["HF_HOME"] = str(CACHE)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    current_hashes = _model_cache_hashes()
    if current_hashes != smoke["v2"]["model_cache_file_sha256"]:
        raise ValueError("v2_qa_model_cache_changed")
    return review, smoke, current_hashes


def _batch() -> tuple[tuple, str]:
    pair_path = AUTOMATED_ROOT / "pairs.jsonl"
    rows = [json.loads(line) for line in pair_path.read_bytes().splitlines()]
    if (len(rows) != EXPECTED_PAIRS
            or Counter(row["scenario"] for row in rows) != {
                group: 5 for group in PDS01_GROUPS}
            or len({row["pair_id"] for row in rows}) != EXPECTED_PAIRS):
        raise ValueError("v2_qa_pair_population_changed")
    by_group: dict[str, list[dict]] = {group: [] for group in PDS01_GROUPS}
    for row in rows:
        if (row["gold_status"] != "NOT_GOLD"
                or row["status"] != "AI_REVIEWED_DEV"):
            raise ValueError("v2_qa_unreviewed_pair_status_changed")
        by_group[row["scenario"]].append(row)
    pairs = []
    for group in sorted(PDS01_GROUPS):
        data = load_private_pds01_group(PROVISIONAL_ROOT, group)
        for row in by_group[group]:
            pairs.append((data, NLIPair(
                row["pair_id"], row["incident_id"], row["tenant_id"],
                row["claim"], tuple(row["evidence_ids"]), row["gold_status"])))
    return tuple(pairs), _sha(pair_path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    _assert_no_links(ROOT)
    review, _, model_hashes = _pinned_inputs()
    if args.check:
        manifest = json.loads((ROOT / "manifest.json").read_bytes())
        if (manifest.get("version") != VERSION
                or manifest.get("checkpoint_manifest_sha256") != CHECKPOINT_SHA256
                or manifest.get("smoke_manifest_sha256") != SMOKE_MANIFEST_SHA256
                or manifest.get("automated_manifest_sha256") != AUTOMATED_SHA256
                or manifest.get("model_cache_file_sha256") != model_hashes
                or set(manifest.get("output_sha256", {})) != {"qa.json"}):
            raise ValueError("v2_qa_manifest_invalid")
        _checked(ROOT / "qa.json", manifest["output_sha256"]["qa.json"])
        qa = json.loads((ROOT / "qa.json").read_bytes())
        if (qa["pair_count"] != EXPECTED_PAIRS or qa["run_count"] != 2
                or qa["real_f1"] != "NOT_RUN_NO_HUMAN_REVIEWED_GOLD"
                or len(qa["cases"]) != EXPECTED_PAIRS):
            raise ValueError("v2_qa_output_invalid")
    else:
        if ROOT.exists() and any(ROOT.iterdir()):
            raise FileExistsError("v2_qa_exists; use --check")
        pairs, pair_sha = _batch()
        qa = run_repeated_batch(pairs, DevelopmentV2)
        qa.update({"version": VERSION, "created_at_utc": datetime.now(timezone.utc).isoformat(),
                   "source": "PDS-01", "lineage_group": "PDS01_ALL",
                   "pair_label_provenance": "AI_REVIEWED_DEV_NOT_GOLD",
                   "accepted_pilot_count": 0, "model_id": MODEL_ID,
                   "model_revision": MODEL_REVISION,
                   "automated_pairs_sha256": pair_sha,
                   "python_dependencies": {name: version(name) for name in
                                           ("torch", "transformers")}})
        if review["counts"]["ai_reviewed_development_pilots_accepted"] != 0:
            raise ValueError("v2_qa_source_acceptance_changed")
        ROOT.mkdir(exist_ok=True)
        raw = _qa_bytes(qa)
        _write_new(ROOT / "qa.json", raw)
        manifest = {"version": VERSION,
                    "checkpoint_manifest_sha256": CHECKPOINT_SHA256,
                    "smoke_manifest_sha256": SMOKE_MANIFEST_SHA256,
                    "automated_manifest_sha256": AUTOMATED_SHA256,
                    "model_cache_file_sha256": model_hashes,
                    "output_sha256": {"qa.json": hashlib.sha256(raw).hexdigest()}}
        _write_new(ROOT / "manifest.json", canonical_bytes(manifest))
    print(json.dumps({"result": "PASS_DEV_ONLY", "manifest": str(ROOT / "manifest.json"),
                      "manifest_sha256": _sha(ROOT / "manifest.json"),
                      "pairs": qa["pair_count"], "runs": qa["run_count"],
                      "max_probability_delta": qa["max_probability_delta"],
                      "real_f1": qa["real_f1"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
