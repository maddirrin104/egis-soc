"""Create/check a pinned local NLI behavior probe on authored synthetic text."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from egis_soc.development_v2 import (
    LABEL_MAP, MODEL_ID, MODEL_REVISION, NLI_LABELS, _probabilities,
)
from egis_soc.integrity import canonical_bytes
from egis_soc.w8_actual import LocalOnlyNLIBackend


VERSION = "nli-authored-synthetic-probe-1"
CASES = (
    ("natural_entailment",
     "The event record reports a successful logon by Mira on NODE7.",
     "Mira successfully logged on to NODE7."),
    ("natural_contradiction",
     "The event record reports a successful logon by Mira on NODE7.",
     "Mira failed to log on to NODE7."),
    ("natural_neutral",
     "The event record reports a successful logon by Mira on NODE7.",
     "Mira deleted a file on NODE7."),
    ("structured_entailment",
     "record_ref: NT42\nevent_type: logon\nactor: Mira\nhost: NODE7\noutcome: success",
     "Mira successfully logged on to NODE7."),
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_new(path: Path, value: object) -> None:
    raw = canonical_bytes(value)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def create(output: Path) -> dict:
    if (output.exists() or output.is_symlink()
            or not output.parent.is_dir() or output.parent.is_symlink()
            or os.environ.get("HF_HUB_OFFLINE") != "1"
            or os.environ.get("TRANSFORMERS_OFFLINE") != "1"):
        raise ValueError("unsafe_or_nonoffline_nli_probe")
    output.mkdir()
    backend = LocalOnlyNLIBackend()
    rows = []
    for case_id, premise, hypothesis in CASES:
        logits, truncated = backend.score(premise, hypothesis)
        scores = _probabilities(logits)
        prediction = LABEL_MAP[max(NLI_LABELS, key=lambda label: scores[label])]
        rows.append({
            "case_id": case_id, "premise": premise, "hypothesis": hypothesis,
            "input_order": "premise_then_hypothesis",
            "pair_token_count": len(backend.tokenizer(
                premise, hypothesis, truncation=False)["input_ids"]),
            "scores": {label: format(value, ".17g") for label, value in scores.items()},
            "prediction": prediction, "truncated": truncated,
        })
    result = {
        "version": VERSION, "status": "SYNTHETIC_DEVELOPMENT_NOT_GOLD",
        "model_id": MODEL_ID, "model_revision": MODEL_REVISION,
        "id2label": {str(key): value for key, value in
                     backend.model.config.id2label.items()},
        "cases": rows,
    }
    _write_new(output / "result.json", result)
    workspace = Path(__file__).resolve().parents[1]
    manifest = {
        "version": VERSION, "status": result["status"],
        "source_sha256": {name: _sha(workspace / name) for name in (
            "scripts/nli_synthetic_probe.py",
            "src/egis_soc/development_v2.py",
            "src/egis_soc/w8_actual.py")},
        "file_sha256": {"result.json": _sha(output / "result.json")},
    }
    _write_new(output / "manifest.json", manifest)
    return manifest


def check(output: Path) -> dict:
    raw = (output / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    workspace = Path(__file__).resolve().parents[1]
    if (raw != canonical_bytes(manifest)
            or manifest.get("version") != VERSION
            or manifest.get("file_sha256") != {
                "result.json": _sha(output / "result.json")}
            or manifest.get("source_sha256") != {name: _sha(workspace / name)
                for name in ("scripts/nli_synthetic_probe.py",
                             "src/egis_soc/development_v2.py",
                             "src/egis_soc/w8_actual.py")}
            or {path.name for path in output.iterdir()} != {
                "manifest.json", "result.json"}
            or any(path.is_symlink() for path in output.iterdir())):
        raise ValueError("nli_probe_archive_drift")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifest = check(args.output) if args.check else create(args.output)
    print(json.dumps({"status": manifest["status"], "check": args.check},
                     sort_keys=True))


if __name__ == "__main__":
    main()
