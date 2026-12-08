"""Create/check public-safe D-043 figures from saved aggregate JSON only."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "experiments/accelerated_research_20261202/rq1-summary.json"
NAMES = ("rq1-macro-f1-supported-recall.png", "rq1-v2-v3-confusion.png")
LABELS = ("supported", "contradicted", "insufficient")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create(output: Path) -> None:
    if output.exists() or output.parent.resolve() != (ROOT / "docs/figures").resolve():
        raise ValueError("new_docs_figure_directory_required")
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    if source["population_n"] != 50 or source["excluded_n"] != 0 or not source["v2_v3_matched"]:
        raise ValueError("unexpected_rq1_population")
    metrics = source["metrics"]
    output.mkdir()

    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    arms = list(metrics)
    macro = [float(metrics[arm]["macro_f1"]) for arm in arms]
    recall = [float(metrics[arm]["supported_recall"]) for arm in arms]
    x = list(range(len(arms)))
    ax.bar([i - .18 for i in x], macro, width=.36, label="Macro-F1")
    ax.bar([i + .18 for i in x], recall, width=.36, label="Supported recall")
    ax.set_xticks(x, ["V0 rules", "V1 train fit", "V2 NLI", "V3 hybrid"])
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Development score")
    ax.set_title("PDS-01 original prose, 50 reviewed development pairs")
    ax.legend()
    ax.text(.02, -.23, "V1 is resubstitution; all data NOT_GOLD. V3 rule applicability 0/50.",
            transform=ax.transAxes, fontsize=9)
    fig.tight_layout()
    fig.savefig(output / NAMES[0], dpi=160, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 4.3), sharex=True, sharey=True)
    for ax, arm in zip(axes, ("V2", "V3")):
        matrix = [[metrics[arm]["confusion_matrix"][truth][pred]
                   for pred in LABELS] for truth in LABELS]
        ax.imshow(matrix, cmap="Blues", vmin=0, vmax=50)
        for row in range(3):
            for col in range(3):
                ax.text(col, row, str(matrix[row][col]), ha="center", va="center",
                        color="white" if matrix[row][col] > 25 else "black")
        ax.set_xticks(range(3), ("S", "C", "I"))
        ax.set_yticks(range(3), ("S", "C", "I"))
        ax.set_title(arm)
        ax.set_xlabel("Predicted")
    axes[0].set_ylabel("Reviewed development label")
    fig.suptitle("Matched original-prose confusion; S/C/I order")
    fig.tight_layout()
    fig.savefig(output / NAMES[1], dpi=160)
    plt.close(fig)
    manifest = {"scope": "D043_EXPLORATORY_NOT_GOLD", "input_sha256": digest(SOURCE),
                "files_sha256": {name: digest(output / name) for name in NAMES}}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def check(output: Path) -> None:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["scope"] != "D043_EXPLORATORY_NOT_GOLD"
            or manifest["input_sha256"] != digest(SOURCE)
            or set(manifest["files_sha256"]) != set(NAMES)
            or {p.name for p in output.iterdir()} != set(NAMES) | {"manifest.json"}):
        raise ValueError("figure_manifest_mismatch")
    for name, expected in manifest["files_sha256"].items():
        if digest(output / name) != expected:
            raise ValueError("figure_hash_mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        create(args.output)
    check(args.output)
    print("D-043 figures: PASS; original 50 development pairs, NOT_GOLD")
