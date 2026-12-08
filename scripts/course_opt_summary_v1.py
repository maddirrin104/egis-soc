"""Export aggregate course evidence and a two-panel figure; no private records."""
from argparse import ArgumentParser
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean, median, quantiles

from course_opt_generate_v1 import checked_lock
from course_socbed_v1 import read, sha
from operational_readiness import write_new


def ratio(n, d):
    return n / d if d else None


def export(args):
    counts = defaultdict(lambda: defaultdict(float))
    with (args.retrieval / "retrieval-benchmark.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            for field in ("facts", "covered", "relevant_evidence", "recalled_evidence",
                          "records", "duplicates" if "duplicates" in row else "duplicate_records",
                          "evidence_bytes", "scope_violations", "retrieval_seconds_shared_ranking_cost"):
                counts[row["profile"]][field] += float(row[field])
    totals = read(args.scoring / "rq2-metrics.json")
    comparisons = {arm: dict(row, cfr=ratio(row["covered"], row["facts"]),
                             ucr=ratio(row["unsupported"], row["claims"]),
                             csa=ratio(row["supported"], row["claims"]),
                             citation_validity=ratio(row["valid_citations"], row["claims"]))
                   for arm, row in totals.items()}
    gen = read(args.generation / "generation-summary.json")
    attempts = gen["attempts"]
    rq1 = read(args.scoring / "rq1-metrics.json")
    for row in rq1.values():
        for measure in ("precision", "recall"):
            values = [entry[measure]["value"] for entry in row["per_class"].values()]
            row["three_class_macro_" + measure] = mean(values) if None not in values else None
        row["weighted_f1"] = sum((entry["f1"] or 0) * row["reference_class_counts"].get(label, 0)
                                 for label, entry in row["per_class"].items()) / row["n"]
    resources = read(args.scoring / "resources.json")
    resource_state = {}
    for arm in ("s0", "s1"):
        rows = [r for r in attempts if r["arm"] == arm]
        secs = [r["generation_seconds"] for r in rows]
        resource_state[arm] = {"attempted": len(rows), "parsed": sum(r["status"] == "PARSED" for r in rows),
            "p50_seconds": median(secs), "p95_seconds": quantiles(secs, n=100, method="inclusive")[94],
            "prompt_tokens": sum(r["diagnostics"].get("prompt_tokens") or 0 for r in rows),
            "output_tokens": sum(r["diagnostics"].get("output_tokens") or 0 for r in rows),
            "evidence_members": sum(r["event_count"] for r in rows)}
    acceptance = checked_lock()["criteria"]
    observed = rq1["V3"]
    report = comparisons["s1-S3-novel4"]
    targets = {
        "scope_violations": ("PASS_IN_SCOPED_FIXTURE_ONLY" if counts["RET5"]["scope_violations"] == 0 else "FAIL"),
        "accuracy": ("DESCRIPTIVE_PASS" if observed["accuracy"] >= acceptance["accuracy_min"] else "FAIL"),
        "macro_f1": ("NOT_ESTABLISHED_ABSENT_CLASSES" if not observed["full_three_class_quality_established"]
                     else "PASS" if observed["macro_f1"] >= acceptance["macro_f1_min"] else "FAIL"),
        "fsr": ("NOT_ESTABLISHED_ZERO_DENOMINATOR" if observed["false_support"]["value"] is None
                else "DESCRIPTIVE_PASS" if observed["false_support"]["value"] < acceptance["fsr_lt"] else "FAIL"),
        "cfr": "DESCRIPTIVE_PASS" if report["cfr"] >= acceptance["cfr_min"] else "FAIL",
    }
    status = {
        "optimization_candidate": "MODEL_QUALITY_TARGET_NOT_MET",
        "operational_default_unchanged": "d03-r2",
        "unchanged_operational_scope": "PROVISIONAL_REVIEW_ONLY_MODEL_ACCEPTED",
        "live_acceptance": "NOT_RUN", "rq3": "DEFERRED / NOT RUN",
        "independent_test_incidents": 0, "no_automatic_admission": True,
        "predeclared_targets": acceptance, "acceptance_breakdown": targets,
        "historical_retrieval": counts, "natural_rq1": rq1, "matched_rq2": comparisons,
        "resources": {"generator": resource_state, "generation_memory": gen["memory"], "scoring": resources},
        "files_sha256": {"generation": sha(args.generation / "manifest.json"),
                         "scoring": sha(args.scoring / "manifest.json"), "design": sha(args.design)},
    }
    write_new(args.output, status)
    if args.figure:
        figure(args.figure, counts, comparisons)


def figure(path, retrieval, comparisons):
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4.7), layout="constrained")
    fig.suptitle("EGIS-SOC | From evidence retrieval to report coverage", fontsize=16, weight="bold")
    colors = {"baseline": "#64748b", "selected": "#007865", "other": "#82b7cf"}
    profiles = list(retrieval)
    rates = [100 * retrieval[k]["covered"] / retrieval[k]["facts"] for k in profiles]
    left.barh(profiles, rates, color=[colors["selected"] if k == "RET5" else colors["baseline"]
              if k == "RET0" else colors["other"] for k in profiles])
    left.invert_yaxis()
    left.set_title("Evidence coverage | archived cohort")
    for i, k in enumerate(profiles):
        left.text(rates[i] + 1, i, f'{int(retrieval[k]["covered"])}/28', va="center", fontsize=9)
    labels = ["S0*", "S1", "S2", "S3 (2)", "S3 (4)", "S3 (6)"]
    arms = ["s0", "s1", "s1-S2", "s1-S3-novel2", "s1-S3-novel4", "s1-S3-novel6"]
    positions = [100 * comparisons[k]["cfr"] for k in arms]
    right.barh(labels, positions, color=[colors["selected"] if k.endswith("novel4") else
               colors["baseline"] if k in {"s0", "s1-S2"} else colors["other"] for k in arms])
    right.invert_yaxis()
    right.set_title("Report fact coverage | locked, exposed lineage")
    for i, k in enumerate(arms):
        row = comparisons[k]
        right.text(positions[i] + 1, i, f'{row["covered"]}/{row["facts"]}', va="center", fontsize=9)
    for ax in (left, right):
        ax.set(xlim=(0, 114), xticks=(0, 25, 50, 75, 100), xlabel="Percent")
        ax.grid(axis="x", alpha=.22)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    with path.open("xb") as stream:
        fig.savefig(stream, format="png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("retrieval", "generation", "scoring", "design", "output"):
        parser.add_argument("--" + arg, required=True, type=Path)
    parser.add_argument("--figure", type=Path)
    export(parser.parse_args())
