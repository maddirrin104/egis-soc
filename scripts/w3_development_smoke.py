"""Create/check one private W3 technical smoke and synthetic metric log."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from egis_soc.development_benchmark import (
    ClassificationCase, RetrievalCase, classification_metrics, retrieval_metrics,
    write_experiment_log,
)
from egis_soc.development_data import DevelopmentData, load_private_pds01_group
from egis_soc.development_retrieval import DevelopmentRetriever
from egis_soc.development_v1 import DevelopmentPair, DevelopmentV1, SEED
from egis_soc.development_v2 import (
    MODEL_ID, MODEL_LICENSE, MODEL_REVISION, DevelopmentV2, NLIPair,
)
from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_review_workflow import PROVISIONAL_ROOT, _checked, _write_new
from egis_soc.public_pilot_intake import _assert_no_links
from w2_pds01_automated_review import OUTPUT as AUTOMATED_ROOT, validate_output


WORKSPACE = Path(__file__).resolve().parents[1]
ROOT = Path("D:/ml-for-cs/egis-w2-backup/pds01/w3-development-smoke-v1")
CHECKPOINT = Path("D:/ml-for-cs/egis-w2-backup/pds01/development-checkpoint-v1/manifest.json")
CHECKPOINT_SHA256 = "0bb8d141d899a1f7618eebb6c9942838c321dcb511962e4f436c4fc8ee30f2e5"
AUTOMATED_SHA256 = "e2cc4dff8e6c77ef8f69b408630da33ce781c324fd81e64fd89f0e7f093d0f23"
GROUPS = ("S01", "S02", "S12")
VERSION = "w3-development-technical-smoke-1"
SMOKE_MANIFEST_SHA256 = "f1f64c4d99b4c661a79d2e7a635e5edd0c6b2ff7b702c48e03ae1b2b4b3b0c76"


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _model_cache_hashes() -> dict[str, str]:
    cache = Path(os.environ["HF_HOME"])
    snapshot = cache / "hub" / "models--cross-encoder--nli-distilroberta-base" / "snapshots" / MODEL_REVISION
    names = ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json",
             "vocab.json", "merges.txt", "special_tokens_map.json")
    if not snapshot.is_dir():
        raise FileNotFoundError("pinned_nli_local_snapshot_missing")
    result = {}
    for name in names:
        path = snapshot / name
        if path.is_symlink():
            # Hugging Face may use content-addressed blob symlinks; the resolved
            # target must still remain inside this explicitly selected cache.
            resolved = path.resolve()
            if not resolved.is_relative_to(cache.resolve()):
                raise ValueError("model_cache_link_escape")
        result[name] = _sha(path)
    return result


def _synthetic_harness_log(path: Path) -> str:
    data = DevelopmentData("SYN-W3", "SYN-TENANT", "train", "SYNTHETIC",
                           "synthetic", None, (
                               {"evidence_id": "SYN-E1", "incident_id": "SYN-W3",
                                "tenant_id": "SYN-TENANT", "source_ref": "synthetic:1",
                                "timestamp_utc": "2026-01-01T00:00:01+00:00",
                                "event_data": {"message": "beacon observed"}},
                               {"evidence_id": "SYN-E2", "incident_id": "SYN-W3",
                                "tenant_id": "SYN-TENANT", "source_ref": "synthetic:2",
                                "timestamp_utc": "2026-01-01T00:00:02+00:00",
                                "event_data": {"message": "unrelated event"}},
                           ))
    hits = DevelopmentRetriever(data).search(
        "beacon", incident_id="SYN-W3", tenant_id="SYN-TENANT")
    retrieval = retrieval_metrics((RetrievalCase(
        "SYN-Q1", ("SYN-E1",), tuple(hit.evidence_id for hit in hits)),))
    classification = classification_metrics((
        ClassificationCase("SYN-C1", "supported", "supported"),
        ClassificationCase("SYN-C2", "contradicted", "contradicted"),
        ClassificationCase("SYN-C3", "insufficient", "insufficient"),
    ))
    code_hashes = {name: _sha(WORKSPACE / name) for name in (
        "src/egis_soc/development_benchmark.py",
        "src/egis_soc/development_retrieval.py",
        "src/egis_soc/development_v1.py",
        "src/egis_soc/development_v2.py")}
    return write_experiment_log(path, retrieval=retrieval,
                                classification=classification,
                                code_sha256=code_hashes, seed=SEED)


def _technical_smoke() -> dict:
    _checked(CHECKPOINT, CHECKPOINT_SHA256)
    automated = validate_output(AUTOMATED_ROOT)
    _checked(AUTOMATED_ROOT / "manifest.json", AUTOMATED_SHA256)
    selected = []
    loaded = {}
    for group in GROUPS:
        data = load_private_pds01_group(PROVISIONAL_ROOT, group)
        loaded[group] = data
        for line in (AUTOMATED_ROOT / "pairs.jsonl").read_bytes().splitlines():
            row = json.loads(line)
            if row["scenario"] != group:
                continue
            pair = DevelopmentPair(row["pair_id"], row["incident_id"], row["tenant_id"],
                                   row["claim"], tuple(row["evidence_ids"]),
                                   row["reviewed_label"], "AI_REVIEWED_DEV")
            selected.append((data, pair))
    if (len(selected) != 15 or automated["pair_label_counts"] != {
            "supported": 46, "contradicted": 1, "insufficient": 3}):
        raise ValueError("weak_development_sample_changed")
    v1 = DevelopmentV1().fit(tuple(selected))
    v1_probe = v1.predict(*selected[0])
    v2 = DevelopmentV2()
    pair_row = next(json.loads(line) for line in (AUTOMATED_ROOT / "pairs.jsonl").read_bytes().splitlines()
                    if json.loads(line)["pair_id"] == "PDS01-S02-PAIR-05")
    v2_probe = v2.predict(loaded["S02"], NLIPair(
        pair_row["pair_id"], pair_row["incident_id"], pair_row["tenant_id"],
        pair_row["claim"], tuple(pair_row["evidence_ids"])))
    return {
        "version": VERSION, "status": "DEVELOPMENT_TECHNICAL_SMOKE_ONLY",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "checkpoint_manifest_sha256": CHECKPOINT_SHA256,
        "automated_review_manifest_sha256": AUTOMATED_SHA256,
        "python_dependencies": {name: version(name) for name in
                                ("scikit-learn", "numpy", "scipy", "torch", "transformers")},
        "v1": {"status": "WEAK_TRAIN_ONLY_NO_VALIDATION_METRIC",
               "source": "PDS-01", "lineage": "PDS01_ALL",
               "groups": list(GROUPS), "training_pair_count": len(selected),
               "weak_label_counts": dict(Counter(pair.label for _, pair in selected)),
               "prediction_smoke_status": v1_probe["prediction_status"],
               "validation_f1": "NOT_RUN_NO_HUMAN_REVIEWED_GOLD"},
        "v2": {"status": "PINNED_LOCAL_MODEL_ONE_WEAK_PAIR_DIAGNOSTIC",
               "model_id": MODEL_ID, "revision": MODEL_REVISION,
               "license_metadata": MODEL_LICENSE,
               "model_cache_file_sha256": _model_cache_hashes(),
               "probe_pair_id": pair_row["pair_id"],
               "probe_prediction": v2_probe["prediction"],
               "probe_truncated": v2_probe["truncated"],
               "weak_reference_label": pair_row["reviewed_label"],
               "f1": "NOT_RUN_NO_HUMAN_REVIEWED_GOLD"},
        "synthetic_harness_metric_status": "KNOWN_ANSWER_TEST_ONLY",
        "real_retrieval_recall_at_k": "NOT_RUN_NO_HUMAN_SUPPORTING_EVIDENCE",
        "real_verifier_f1": "NOT_RUN_NO_HUMAN_REVIEWED_GOLD",
        "raw_text_in_output": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    _assert_no_links(ROOT)
    if args.check:
        manifest = json.loads(_checked(ROOT / "manifest.json", SMOKE_MANIFEST_SHA256))
        if (manifest.get("version") != VERSION
                or set(manifest.get("output_sha256", {})) != {
                    "synthetic_experiment.json", "technical_smoke.json"}):
            raise ValueError("w3_smoke_manifest_invalid")
        for name, digest in manifest["output_sha256"].items():
            _checked(ROOT / name, digest)
        technical = json.loads((ROOT / "technical_smoke.json").read_bytes())
        if technical["checkpoint_manifest_sha256"] != CHECKPOINT_SHA256:
            raise ValueError("w3_smoke_checkpoint_changed")
    else:
        if ROOT.exists() and any(ROOT.iterdir()):
            raise FileExistsError("w3_smoke_exists; use --check")
        technical = _technical_smoke()
        ROOT.mkdir(exist_ok=True)
        synthetic_path = ROOT / "synthetic_experiment.json"
        synthetic_sha = _synthetic_harness_log(synthetic_path)
        technical_raw = canonical_bytes(technical)
        _write_new(ROOT / "technical_smoke.json", technical_raw)
        manifest = {"version": VERSION,
                    "checkpoint_manifest_sha256": CHECKPOINT_SHA256,
                    "output_sha256": {"synthetic_experiment.json": synthetic_sha,
                                      "technical_smoke.json": hashlib.sha256(technical_raw).hexdigest()}}
        _write_new(ROOT / "manifest.json", canonical_bytes(manifest))
    print(json.dumps({"result": "PASS_DEV_ONLY", "manifest": str(ROOT / "manifest.json"),
                      "manifest_sha256": _sha(ROOT / "manifest.json"),
                      "v1_training_pairs": technical["v1"]["training_pair_count"],
                      "v2_probe_prediction": technical["v2"]["probe_prediction"],
                      "real_f1": technical["real_verifier_f1"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
