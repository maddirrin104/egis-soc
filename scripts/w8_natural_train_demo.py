"""Create/check a source-pinned synthetic train demonstration, without live models."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from egis_soc.summarization.generation import GenerationConfig, ModelReply
from egis_soc.w8_actual import load_fixture
from egis_soc.w8_demo import DeterministicDemoNLI, ROOT
from w8_actual_demo import check as check_actual_archive
from w8_actual_demo import create as create_actual_archive


OUTPUT = ROOT / "experiments/w8_natural_train_v1"
MODEL_NAME = "authored-synthetic-train"
MODEL_DIGEST = hashlib.sha256(b"w8-natural-train-fixed-draft-v1").hexdigest()


class AuthoredTrainDraft:
    """Fixed draft input; does not read labels or model-generated text."""

    def __init__(self, draft_text: str):
        self.draft_text = draft_text

    def generate(self, prompt: str, config: GenerationConfig) -> ModelReply:
        return ModelReply(json.dumps({"draft_text": self.draft_text}),
                          config.model_name, config.model_digest,
                          None, None, "synthetic_fixture")


def create(output: Path) -> dict:
    fixture, _ = load_fixture("natural")
    if fixture["reviews"]:
        raise ValueError("natural_train_answers_forbidden")
    return create_actual_archive(
        output, "natural", GenerationConfig(MODEL_NAME, MODEL_DIGEST),
        generation_backend=AuthoredTrainDraft(fixture["draft_text"]),
        nli_backend=DeterministicDemoNLI())


def check(output: Path) -> dict:
    result = check_actual_archive(output)
    if (result["case"] != "natural" or result["status"] != "PASS"):
        raise ValueError("natural_train_archive_required")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifest = check(args.output) if args.check else create(args.output)
    print(json.dumps({"output": str(args.output), "check": args.check,
                      "status": manifest["status"]}, sort_keys=True))
    return 0 if manifest["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
