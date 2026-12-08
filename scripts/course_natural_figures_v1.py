"""Create descriptive course figures from hash-bound, aggregate result files."""
import argparse
from pathlib import Path

from course_socbed_v1 import pinned, read


def draw(generation, generation_pin, results, results_pin, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    run = read(pinned(results / "manifest.json", results_pin))["files_sha256"]
    gen = read(pinned(generation / "manifest.json", generation_pin))["files_sha256"]
    rq1 = read(pinned(results / "rq1-metrics.json", run["rq1-metrics.json"]))
    rq2 = read(pinned(results / "rq2-metrics.json", run["rq2-metrics.json"]))
    attempts = read(pinned(generation / "generation-summary.json", gen["generation-summary.json"]))["attempts"]

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    blue, green, orange = "#285C8D", "#117564", "#BB6132"
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), layout="constrained")
    fig.suptitle("EGIS-SOC | Actual Qwen course development evaluation · NOT GOLD", fontsize=15)
    models = ["V2", "V3-Released", "V3", "D03-R2", "Expanded-CLS"]
    x = list(range(len(models)))
    axes[0, 0].barh([i - .16 for i in x], [rq1[k]["accuracy"] for k in models], .30,
                   color=blue, label="Accuracy")
    axes[0, 0].barh([i + .16 for i in x], [rq1[k]["per_class"]["supported"]["recall"]["value"]
                                        for k in models], .30, color=green, label="Supported recall")
    axes[0, 0].set(yticks=x, yticklabels=models, xlim=(0, 1), title="RQ1 | 36 matched natural claims")
    axes[0, 0].invert_yaxis()
    axes[0, 0].legend(loc="upper right", bbox_to_anchor=(1, -.10), ncol=2, frameon=False)
    counts = [rq1[k]["false_support"]["numerator"] for k in models]
    bars = axes[0, 1].barh(x, counts, color=orange)
    axes[0, 1].bar_label(bars, padding=3)
    axes[0, 1].set(yticks=x, yticklabels=models, xlim=(0, max(counts) + 2),
                   xlabel="False supports (out of 15 non-S)", title="RQ1 | False support")
    axes[0, 1].invert_yaxis()
    arms = ["S0*", "S1", "S2", "S3-baseline", "S3-role-aware"]
    totals = rq2["totals"]
    upper = sum(row["repair_coverage_upper_bounds"]["2"] for row in rq2["cases"])
    labels = ["S0*", "S1", "S2", "S3 baseline", "S3 role-aware", "S3 ceiling"]
    bars = axes[1, 0].barh(labels, [totals[key]["covered"] for key in arms] + [upper],
                          color=[blue, blue, blue, green, green, "#9BABB3"])
    axes[1, 0].bar_label(bars, fmt=lambda value: f"{int(value)}/{totals['S2']['facts']}", padding=3)
    axes[1, 0].set(xlim=(0, max(upper, totals["S0*"]["covered"]) + 3),
                   xlabel="Source-first SOCBED proxies covered", title="RQ2 | Coverage vs. retrieval ceiling")
    axes[1, 0].invert_yaxis()
    for arm, color in (("S0*", blue), ("S1", green)):
        picked = [row for row in attempts if row["baseline_arm"] == arm]
        axes[1, 1].plot([row["case"] for row in picked], [row["seconds"] for row in picked],
                        color=color, marker="o", label=arm)
    axes[1, 1].set(xlabel="Fixed incident order", ylabel="Seconds", xticks=range(1, 11),
                   title="Qwen | Actual guarded generation latency")
    axes[1, 1].legend(frameon=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as artifact:
        fig.savefig(artifact, format="png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("generation", "results", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--generation-pin", required=True)
    parser.add_argument("--results-pin", required=True)
    args = parser.parse_args()
    draw(args.generation, args.generation_pin, args.results, args.results_pin, args.output)
