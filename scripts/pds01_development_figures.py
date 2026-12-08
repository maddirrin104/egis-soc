"""Render aggregate PDS-01 development diagnostics from a checked private run."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from egis_soc.integrity import canonical_bytes


VERSION = "pds01-development-figures-1"
FILES = ("pds01-development-v2-metrics.png", "pds01-development-v2-confusion.png")
LABELS = ("supported", "contradicted", "insufficient")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(archive: Path) -> tuple[dict, str]:
    manifest_path = archive / "manifest.json"
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw)
    result_path = archive / "result.json"
    if (manifest_raw != canonical_bytes(manifest)
            or manifest.get("status") != "PASS"
            or manifest.get("file_sha256") != {"result.json": _sha(result_path)}
            or manifest.get("groups") != [
                "S01", "S02", "S03", "S05", "S06",
                "S07", "S08", "S10", "S11", "S12"]):
        raise ValueError("unverified_private_development_result")
    result = json.loads(result_path.read_bytes())
    if (result.get("version") != "pds01-development-diagnostic-1"
            or result.get("population") != "AI_ASSISTED_SOLO_DEVELOPMENT_NOT_GOLD"
            or result.get("reviewed_pair_count") != 50
            or result.get("label_distribution") != {
                "supported": 46, "contradicted": 1, "insufficient": 3}):
        raise ValueError("unexpected_development_population")
    return result, hashlib.sha256(manifest_raw).hexdigest()


def create(archive: Path, output: Path) -> dict:
    result, source_sha = _source(archive)
    output = Path(output)
    if not output.is_dir() or output.is_symlink() or any(
            (output / name).exists() or (output / name).is_symlink()
            for name in (*FILES, "pds01-development-v2-figures.json")):
        raise FileExistsError("development_figure_output_exists")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    metrics = result["verifier"]["metrics"]
    arms = ("V0", "V1", "V2", "V3")
    macro = [float(metrics[arm]["macro_f1"]) for arm in arms]
    recall = [float(metrics[arm]["supported_recall"]) for arm in arms]
    fig, ax = plt.subplots(figsize=(8.2, 4.2), layout="constrained")
    x = np.arange(len(arms))
    ax.bar(x - .18, macro, width=.36, label="Macro-F1", color="#345995")
    ax.bar(x + .18, recall, width=.36, label="Supported recall", color="#e39c32")
    ax.set_xticks(x, arms)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Development diagnostic score")
    ax.set_title("PDS-01 verifier diagnostics (50 pairs; 46/1/3 S/C/I)")
    ax.legend(loc="upper right")
    ax.text(0, -.19, "V1 is in-sample; all scenarios share PDS01_ALL. Not confirmatory.",
            transform=ax.transAxes, fontsize=9)
    fig.savefig(output / FILES[0], dpi=160,
                metadata={"SourceManifestSHA256": source_sha})
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.1), layout="constrained")
    for ax, arm in zip(axes, ("V2", "V3"), strict=True):
        matrix = np.array([[metrics[arm]["confusion_matrix"][actual][predicted]
                            for predicted in LABELS] for actual in LABELS])
        ax.imshow(matrix, cmap="Blues", vmin=0, vmax=46)
        for i in range(3):
            for j in range(3):
                ax.text(j, i, str(matrix[i, j]), ha="center", va="center",
                        color="white" if matrix[i, j] > 23 else "black")
        ax.set_title(arm)
        ax.set_xticks(range(3), ("S", "C", "I"))
        ax.set_yticks(range(3), ("S", "C", "I"))
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Reviewed development label")
    fig.suptitle("PDS-01 development confusion matrices (not independent gold)")
    fig.savefig(output / FILES[1], dpi=160,
                metadata={"SourceManifestSHA256": source_sha})
    plt.close(fig)

    manifest = {
        "version": VERSION,
        "status": "AGGREGATE_DEVELOPMENT_NOT_GOLD",
        "source_manifest_sha256": source_sha,
        "matplotlib_version": matplotlib.__version__,
        "file_sha256": {name: _sha(output / name) for name in FILES},
    }
    with (output / "pds01-development-v2-figures.json").open("xb") as stream:
        stream.write(canonical_bytes(manifest))
    return manifest


def check(archive: Path, output: Path) -> dict:
    _, source_sha = _source(archive)
    output = Path(output)
    path = output / "pds01-development-v2-figures.json"
    raw = path.read_bytes()
    manifest = json.loads(raw)
    if (raw != canonical_bytes(manifest)
            or manifest.get("version") != VERSION
            or manifest.get("source_manifest_sha256") != source_sha
            or manifest.get("file_sha256") != {name: _sha(output / name) for name in FILES}
            or any((output / name).is_symlink() for name in (*FILES, path.name))):
        raise ValueError("development_figure_drift")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = check(args.archive, args.output) if args.check else create(
        args.archive, args.output)
    print(json.dumps({"status": result["status"],
                      "source_manifest_sha256": result["source_manifest_sha256"],
                      "check": args.check}, sort_keys=True))


if __name__ == "__main__":
    main()
