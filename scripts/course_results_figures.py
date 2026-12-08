"""Plot the course corpus, actual matched outcomes, and measured utilization."""
import argparse
from pathlib import Path
import math

from course_socbed_v1 import pinned, read


def report(data, prepared, fit, result, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    output.mkdir(exist_ok=True)
    expansion = read(data / "incident-expansion-manifest.json")
    training = read(fit / "training-receipt.json")
    classes = read(prepared / "rq1-evaluation-manifest.json")["classes"]
    result_manifest = read(result / "manifest.json")["files_sha256"]

    def load(name):
        return read(pinned(result / name, result_manifest[name]))

    predictions = load("rq1-metrics.json")
    replay = load("rq2-metrics.json")
    runtime = load("execution-receipt.json")
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    blue, teal, red, mid = "#27649A", "#13796F", "#B75647", "#8795A1"

    fig, axes = plt.subplots(2, 2, figsize=(10, 7.7), layout="constrained")
    fig.suptitle("EGIS-SOC · Course corpus and development roles", fontsize=17)
    new = expansion["new_incidents"]
    values = [10, new, 10 + new]
    axes[0, 0].bar(["PDS-01\nretained", "SOCBED\nadded", "Combined"], values, color=[blue, teal, mid])
    axes[0, 0].bar_label(axes[0, 0].containers[0])
    axes[0, 0].set(ylabel="Incident bundles", title="Admitted bundles by source")
    axes[0, 1].bar(["PDS-01", "SOCBED"], [162320, expansion["new_evidence_members"]], color=[blue, teal])
    axes[0, 1].bar_label(axes[0, 1].containers[0], fmt=lambda n: f"{n:,.0f}")
    axes[0, 1].set(ylabel="Canonical members (log scale)", title="Evidence members by source", yscale="log",
                   ylim=(1e3, 3e5))
    x = np.arange(3)
    for idx, (name, counts, color) in enumerate(
        [("Train", training["labels"], blue), ("Validation", classes, teal)]
    ):
        bars = axes[1, 0].bar(x + (idx - .5) * .28,
                              [counts[k] for k in ("supported", "contradicted", "insufficient")],
                              width=.28, label=name, color=color)
        axes[1, 0].bar_label(bars, padding=2)
    axes[1, 0].set(xticks=x, xticklabels=["S", "C", "I"], ylabel="Pairs", title="NOT_GOLD class counts")
    axes[1, 0].legend(frameon=False)
    bars = axes[1, 1].bar(["Train", "Validation", "Untouched test"], [10, new, 0], color=[blue, teal, mid])
    axes[1, 1].bar_label(bars, padding=2)
    axes[1, 1].set(ylabel="Incident bundles", title="Split (whole source/template lineage)")
    fig.savefig(output / "course-dataset.png", dpi=185)
    plt.close(fig)

    arms = ["V2", "V3", "D03-R2", "Structured-R2", "D03-CLS", "Expanded-CLS", "Typed-rules"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.8), layout="constrained")
    fig.suptitle("RQ1 · Same-evidence source-authored diagnostic (not a natural-draft test)", fontsize=16)
    y = np.arange(len(arms))
    def barh(ax, values, title, color=blue):
        vals = [0 if v is None else v for v in values]
        bars = ax.barh(y, vals, color=color)
        ax.bar_label(bars, labels=["NA" if v is None else f"{v:.2f}" for v in values], fontsize=8, padding=3)
        ax.set(yticks=y, yticklabels=arms, title=title, xlim=(0, 1.18))
        ax.invert_yaxis()
    barh(axes[0, 0], [predictions[a]["macro_f1"] for a in arms], "Macro-F1")
    barh(axes[0, 1], [predictions[a]["false_support"]["value"] for a in arms], "False Support Rate", red)
    prec = [predictions[a]["per_class"]["supported"]["precision"]["value"] for a in arms]
    recall = [predictions[a]["per_class"]["supported"]["recall"]["value"] for a in arms]
    b1 = axes[1, 0].barh(y-.17, [v or 0 for v in prec], height=.32, color=blue, label="Precision")
    axes[1, 0].barh(y+.17, [v or 0 for v in recall], height=.32, color=teal, label="Recall")
    axes[1, 0].bar_label(b1, labels=["NA" if v is None else "" for v in prec], fontsize=8, padding=3)
    axes[1, 0].set(yticks=y, yticklabels=arms, xlim=(0, 1.12), title="Supported precision / recall")
    axes[1, 0].invert_yaxis()
    axes[1, 0].legend(frameon=False, loc="upper right")
    ablation = ["Typed-rules", "without-entity", "without-time", "without-typed", "without-abstention"]
    bars = axes[1, 1].barh(ablation, [predictions[a]["macro_f1"] for a in ablation], color=teal)
    axes[1, 1].bar_label(bars, fmt="%.2f", padding=3)
    axes[1, 1].set(xlim=(0, 1.18), title="Typed proof ablation · Macro-F1")
    axes[1, 1].invert_yaxis()
    fig.savefig(output / "course-rq1.png", dpi=185)
    plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(11, 6.4), layout="constrained")
    fig.suptitle("RQ1 · Confusion matrices (true rows, predicted columns)", fontsize=16)
    models = ["V2", "V3", "D03-R2", "Structured-R2", "Expanded-CLS", "Typed-rules"]
    for name, ax in zip(models, axes.flat, strict=True):
        matrix = predictions[name]["confusion_matrix"]
        image = ax.imshow(matrix, cmap="Blues", vmin=0, vmax=max(classes.values()))
        for row in range(3):
            for col in range(4):
                val = matrix[row][col]
                ax.text(col, row, str(val), va="center", ha="center",
                        color="white" if val > max(classes.values()) * .55 else "#142A38")
        ax.set(xticks=range(4), yticks=range(3), xticklabels=["S", "C", "I", "Fail"],
               yticklabels=["S", "C", "I"], title=name)
    fig.colorbar(image, ax=axes, shrink=.8, label="Pair count")
    fig.savefig(output / "course-rq1-confusion.png", dpi=185)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(10.8, 7.5), layout="constrained")
    fig.suptitle("RQ2 · Common-S2 verifier replay (structured source draft, no Qwen)", fontsize=16)
    keys = list(replay)
    x = np.arange(len(keys))
    for axis, fields, den, title in (
        (axes[0, 0], ("covered", "omissions"), "facts", "Critical-fact proxy / omission"),
        (axes[0, 1], ("unsupported", "supported"), "claims", "Unsupported claim rate / citation support"),
    ):
        for i, field in enumerate(fields):
            vals = [replay[k][field] / replay[k][den] if replay[k][den] else math.nan for k in keys]
            bars = axis.bar(x + (i-.5)*.31, vals, .31, label=field, color=(blue, teal)[i])
            axis.bar_label(bars, fmt="%.2f", padding=2)
        axis.set(xticks=x, xticklabels=keys, ylim=(0, 1.40), title=title)
        axis.legend(frameon=False)
    call_rows = read(result / "rq2-metrics.json")
    bars = axes[1, 0].bar(keys, [call_rows[k]["claims"] for k in keys], color=teal)
    axes[1, 0].bar_label(bars, padding=2)
    axes[1, 0].set(title="Retained claims by arm", ylabel="Claim count")
    names = ["fit", "RQ1 + RQ2"]
    peaks = [training["memory"]["peak_combined_rss_bytes"], runtime["memory"]["peak_combined_rss_bytes"]]
    bars = axes[1, 1].bar(names, [n / 2**30 for n in peaks], color=mid)
    axes[1, 1].bar_label(bars, fmt="%.2f", padding=2)
    axes[1, 1].set(title="Sampled worker + Ollama RSS", ylabel="GiB (not target RAM)")
    fig.savefig(output / "course-rq2.png", dpi=185)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9.5, 5.9), layout="constrained")
    y = np.arange(len(arms))
    for i, (metric, color) in enumerate((("latency_p50_ms", blue), ("latency_p95_ms", teal))):
        ax.barh(y+(i-.5)*.32, [predictions[a][metric] for a in arms], height=.30, color=color,
                label=metric.removeprefix("latency_").replace("_ms", ""))
    ax.set(yticks=y, yticklabels=arms, xlabel="Measured processing time (ms, log scale)",
           xscale="log", title="RQ1 · Scoped validation latency (some model forwards are shared)")
    ax.invert_yaxis()
    ax.legend(frameon=False)
    fig.savefig(output / "course-runtime.png", dpi=185)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "prepared", "fit", "result", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    report(**vars(parser.parse_args()))
