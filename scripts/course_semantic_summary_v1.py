"""Aggregate sealed evidence without exporting claims, prompts or raw telemetry."""
from argparse import ArgumentParser
from pathlib import Path
from statistics import median, quantiles

from course_socbed_v1 import read, sha
from operational_readiness import write_new

ORDER = ("supported", "contradicted", "insufficient")


def fraction(n, d):
    return {"numerator": n, "denominator": d, "value": n / d if d else None}


def ref_rates(row):
    return {"cfr": fraction(row["covered"], row["facts"]),
            "omission_rate": fraction(row["facts"] - row["covered"], row["facts"]),
            "ucr": fraction(row["unsupported"], row["claims"]),
            "csa": fraction(row["supported"], row["claims"]),
            "citation_validity": fraction(row["valid_citations"], row["claims"]),
            "counts": row}


def readiness_conclusion(result):
    challenge = result["populations"]["challenge"]["metrics"]["V3"]
    old_weak = result["populations"]["weak150"]["metrics"]["V3"]
    old_natural = result["populations"]["natural36"]["metrics"]["V3"]
    old18 = result["populations"]["natural18"]["metrics"]["V3"]
    repair = result["rq2"]["rq2_new"]["s1-S3-novel4"]
    gates = {"challenge_accuracy_90": challenge["accuracy"] >= .90,
             "challenge_macro_f1_90": challenge["full_class_macro_f1"] >= .90,
             "challenge_supported_precision_95": (challenge["per_class"]["supported"]["precision"]["value"] or 0) >= .95,
             "challenge_supported_recall_90": challenge["per_class"]["supported"]["recall"]["value"] >= .90,
             "challenge_contradicted_recall_80": challenge["per_class"]["contradicted"]["recall"]["value"] >= .80,
             "challenge_insufficient_recall_80": challenge["per_class"]["insufficient"]["recall"]["value"] >= .80,
             "challenge_fsr_under_5": challenge["false_support"]["value"] < .05,
             "weak150_recall_non_regression": old_weak["per_class"]["supported"]["recall"]["value"] >= .83,
             "weak150_f1_non_regression": old_weak["full_class_macro_f1"] >= .897,
             "natural36_recall_non_regression": old_natural["per_class"]["supported"]["recall"]["value"] >= .757,
             "natural36_fsr_under_5": old_natural["false_support"]["value"] < .05,
             "natural18_recall_non_regression": old18["per_class"]["supported"]["recall"]["value"] >= .95,
             "new_rq2_cfr_90": (repair["cfr"]["value"] or 0) >= .90,
             "new_rq2_ucr_under_5": (repair["ucr"]["value"] or 0) < .05,
             "new_rq2_csa_95": (repair["csa"]["value"] or 0) >= .95,
             "new_rq2_citations_100": repair["citation_validity"]["value"] == 1}
    return {"status": "COURSE_PROJECT_MODEL_ACCEPTED" if all(gates.values()) else "MODEL_QUALITY_TARGET_NOT_MET",
            "engineering_gates": gates, "full_natural_class_quality": "NOT_ESTABLISHED",
            "live_homelab": "NOT_RUN", "rq3": "DEFERRED / NOT RUN",
            "current_operational_default_unchanged": "D03+R2 provisional review-only, disabled",
            "automatic_admission": False}


def summary(args):
    evaluation = read(args.evaluation / "course-semantic-evaluation-results.json")
    generation = read(args.generation / "generation-summary.json")
    profile, dataset = read(args.selection), read(args.dataset / "dataset-split-manifest.json")
    selected = {k: profile[k] for k in ("backend", "profile", "minimum", "margin", "development_utility",
                                        "fit", "candidate_source_sha256", "selection_criteria")}
    all_pop = evaluation["populations"]
    smoke = read(args.operational / "receipt.json") if args.operational else {}
    if smoke:
        smoke = {k: smoke[k] for k in ("status", "mode", "live_splunk", "elapsed_seconds",
                                       "timings", "memory", "api_auth_scope_stop", "streamlit_apptest")}
        smoke.pop("memory")
        mem = read(args.operational / "receipt.json")["memory"]
        smoke["peak_sampled_bytes"] = mem["peak_combined_rss_bytes"]
    res = {"selection": selected, "dataset": dataset, "populations": {
        k: v for k, v in all_pop.items() if not k.startswith("rq2_")},
        "rq2": {k: {arm: ref_rates(row) for arm, row in v["totals"].items()}
                for k, v in all_pop.items() if k.startswith("rq2_")},
        "latency_by_population_seconds": evaluation["per_scope_seconds"],
        "operational": smoke, "training_count_unchanged": 1335, "targeted_training_run": False,
        "generation_by_arm": {}, "source_artifact_sha256": {
            "selection": sha(args.selection), "dataset": sha(args.dataset / "manifest.json"),
            "generation": sha(args.generation / "manifest.json"),
            "evaluation": sha(args.evaluation / "manifest.json"),
        }}
    for arm in ("s0", "s1"):
        attempts = [row for row in generation["attempts"] if row["arm"] == arm]
        times = [row["generation_seconds"] for row in attempts]
        res["generation_by_arm"][arm] = {
            "attempts": len(attempts), "parsed": sum(row["status"] == "PARSED" for row in attempts),
            "count": sum(row["claim_count"] for row in attempts), "p50_seconds": median(times),
            "p95_seconds": quantiles(times, n=100, method="inclusive")[94]}
    res["acceptance"] = readiness_conclusion(res)
    write_new(args.output, res)
    if args.diagnostics_figure:
        diagnostics_figure(args.diagnostics_figure, res, args.selection.parent)
    if args.figure:
        figures(args.figure, res)


def figures(path, result):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    challenge = result["populations"]["challenge"]
    natural = result["populations"]["new_natural"]
    palette = ["#64748b", "#79adc4", "#087e6b"]
    arms = ("V0", "V2", "V3")
    fig, ax = plt.subplots(2, 3, figsize=(13, 8.5), layout="constrained")
    fig.suptitle("EGIS-SOC | Three-class verification and matched repair", size=17, weight="bold")
    classes = challenge["metrics"]["V3"]["reference_class_counts"]
    natural_classes = natural["metrics"]["V3"]["reference_class_counts"]
    ax[0,0].bar(["S", "C", "I"], [classes[k] for k in ORDER], color=palette[2], label="Challenge")
    ax[0,0].bar(["S", "C", "I"], [natural_classes.get(k, 0) for k in ORDER],
                color=palette[1], alpha=.85, width=.45, label="Natural S1")
    ax[0,0].set(title="Reference labels", ylabel="Claim count")
    ax[0,0].legend(frameon=False)
    scores = [100 * challenge["metrics"][arm]["full_class_macro_f1"] for arm in arms]
    ax[0,1].bar(arms, scores, color=palette)
    ax[0,1].set(title="Challenge Macro-F1", ylabel="Percent", ylim=(0, 105))
    for i, value in enumerate(scores):
        ax[0,1].text(i, value + 2, f"{value:.1f}", ha="center")
    confusion = [row[:3] for row in challenge["metrics"]["V3"]["confusion_matrix"]]
    ax[0,2].imshow(confusion, cmap="GnBu", vmin=0, vmax=max(max(row) for row in confusion))
    ax[0,2].set(title="V3 challenge confusion", xticks=[0, 1, 2], yticks=[0, 1, 2],
                xticklabels=["S", "C", "I"], yticklabels=["S", "C", "I"], xlabel="Predicted", ylabel="Reference")
    for i, row in enumerate(confusion):
        for j, value in enumerate(row):
            ax[0,2].text(j, i, value, ha="center", va="center",
                         color="white" if value > .63 * max(max(r) for r in confusion) else "#122134")
    utility = challenge["utility"]
    ax[1,0].bar(["Correct", "Incorrect"], [utility["correct_changes"], utility["incorrect_changes"]],
                color=[palette[2], "#b54e40"])
    ax[1,0].set(title="ML-induced V3 changes from V0", ylabel="Claim count")
    populations = ["controlled200", "draft20", "natural36", "natural18", "weak150"]
    recall = [result["populations"][key]["metrics"]["V3"]["per_class"]["supported"]["recall"]["value"]
              for key in populations]
    ax[1,1].barh(["Controlled-200", "PDS draft-20", "Natural-36", "Natural-18", "PDS weak-150"],
                 [100 * item for item in recall], color=palette[1])
    ax[1,1].invert_yaxis()
    ax[1,1].set(title="Historical replay: Supported Recall", xlabel="Percent", xlim=(0, 105))
    reports = result["rq2"]["rq2_new"]
    shown = ["s1", "s1-S2", "s1-S3-novel4"]
    cfr = [100 * reports[k]["cfr"]["value"] for k in shown]
    ax[1,2].bar(["S1", "S2", "S3 cap 4"], cfr, color=palette)
    ax[1,2].set(title="New SOCBED report coverage", ylabel="CFR percent", ylim=(0, 105))
    for i, key in enumerate(shown):
        rate = reports[key]["cfr"]
        ax[1,2].text(i, cfr[i] + 2, f"{rate['numerator']}/{rate['denominator']}", ha="center")
    for panel in [ax[0,0], ax[0,1], ax[1,0], ax[1,1], ax[1,2]]:
        panel.spines[["top", "right"]].set_visible(False)
        panel.grid(alpha=.15)
        panel.set_axisbelow(True)
    with path.open("xb") as stream:
        fig.savefig(stream, format="png", dpi=170)
    plt.close(fig)


def diagnostics_figure(path, result, bench):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    names = ("distil-observation", "distil-compact", "distil-typed", "distil-relation",
             "modern-structured", "modern-typed", "modern-relation", "D03-compact", "Expanded-compact")
    dev = read(bench / "development-metrics.json")
    scores = [dev[name + ("@0.80/0.20" if name == "modern-relation" else "@0.60/0.15")]
              for name in names]
    challenge = result["populations"]["challenge"]["metrics"]
    fig, ax = plt.subplots(2, 3, figsize=(15.2, 8.5), layout="constrained")
    fig.suptitle("EGIS-SOC | Representation, safeguards and runtime", size=17, weight="bold")
    blue, green, gray = "#6f9eb5", "#0b806c", "#64748b"
    y = np.arange(len(names))
    ax[0,0].barh(y-.18, [100 * x["metrics"]["V2"]["full_class_macro_f1"] for x in scores],
                 height=.35, color=blue, label="V2")
    ax[0,0].barh(y+.18, [100 * x["metrics"]["V3"]["full_class_macro_f1"] for x in scores],
                 height=.35, color=green, label="V3")
    ax[0,0].set(yticks=y, yticklabels=names, title="Development: Macro-F1 by premise", xlabel="Percent", xlim=(0,105))
    ax[0,0].invert_yaxis()
    ax[0,0].legend(frameon=False, loc="lower right")
    levels = [(ORDER[0], "precision"), *((k, "recall") for k in ORDER)]
    x = np.arange(len(levels))
    for slot, arm in enumerate(("V0", "V2", "V3")):
        values = [challenge[arm]["per_class"][label][key]["value"] for label,key in levels]
        for idx, value in enumerate(values):
            if value is None:
                ax[0,1].text(idx+(slot-1)*.25, 2, "NA", rotation=90, ha="center", va="bottom", fontsize=7)
        ax[0,1].bar(x+(slot-1)*.25,[100 * (value or 0) for value in values],
                    width=.23, label=arm, color=(gray,blue,green)[slot])
    ax[0,1].set(xticks=x,xticklabels=["S precision", "S recall", "C recall", "I recall"],
                title="Locked challenge: class performance",ylabel="Percent",ylim=(0,105))
    ax[0,1].tick_params(axis="x", labelrotation=15)
    ax[0,1].legend(frameon=False, loc="lower right")
    for i,name in enumerate(("false_support", "false_contradiction")):
        adverse=[challenge[arm][name]["numerator"] for arm in ("V0","V2","V3")]
        ax[0,2].bar(np.arange(3)+(i-.5)*.3,adverse,width=.28,
                    color=(blue,"#b54e40")[i],label=name.replace("_"," "))
    ax[0,2].set(xticks=range(3),xticklabels=["V0","V2","V3"],title="Locked challenge: false decisions",
                ylabel="Count")
    ax[0,2].legend(frameon=False)
    roles = ["challenge", "semantic_hard", "order_probe"]
    ax[1,0].bar(["All", "Hard", "Order reversed"], [100*result["populations"][k]["metrics"]["V3"]["accuracy"]
            for k in roles],color=green)
    ax[1,0].set(title="V3 robustness on separately counted slices",ylabel="Accuracy (%)",ylim=(0,105))
    r = result["rq2"]["rq2_new"]
    provided = ["s1","s1-S2","s1-S3-novel4"]
    for i, k in enumerate(("cfr","ucr","csa")):
        ax[1,1].bar(np.arange(3)+(i-1)*.25,[100*(r[arm][k]["value"] or 0) for arm in provided],
                    width=.23,color=(green,"#b54e40",blue)[i],label=k.upper())
    ax[1,1].set(xticks=range(3),xticklabels=["S1","S2","S3"],title="New reports: coverage and support",
                ylabel="Percent",ylim=(0,105))
    ax[1,1].legend(frameon=False, loc="lower right")
    fixture = result["operational"]
    stages = fixture.get("timings", {})
    if stages:
        ax[1,2].barh([k.replace("_"," ") for k in stages],list(stages.values()),color=green)
        ax[1,2].invert_yaxis()
        ax[1,2].set(title=f"Actual local fixture | peak {fixture['peak_sampled_bytes']/2**30:.2f} GiB",xlabel="Stage seconds")
    else:
        ax[1,2].set(title="Actual local fixture not verified")
    for panel in ax.flat:
        panel.spines[["top","right"]].set_visible(False)
        panel.grid(alpha=.15)
        panel.set_axisbelow(True)
    with path.open("xb") as stream:
        fig.savefig(stream, format="png", dpi=170)
    plt.close(fig)

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for argument in ("evaluation", "generation", "dataset", "selection", "output"):
        parser.add_argument("--" + argument, type=Path, required=True)
    parser.add_argument("--operational", type=Path)
    parser.add_argument("--figure", type=Path)
    parser.add_argument("--diagnostics-figure", type=Path)
    summary(parser.parse_args())
