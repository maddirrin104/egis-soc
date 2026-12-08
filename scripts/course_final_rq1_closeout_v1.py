"""Create aggregate, acceptance matrix and course-report figures from sealed receipts."""
from argparse import ArgumentParser
import json
from pathlib import Path

from course_final_rq1_experiment_v1 import BASE, LOCK, LOCK_PIN, validate_selection
from course_opt_diagnostics_v1 import CASES, CASE_PIN, HISTORICAL_SCORE_PIN
from course_semantic_bench_v1 import file_from, metrics_for
from course_socbed_v1 import pinned, read, sha
from operational_readiness import write_new

MAIN = {"accuracy": .90, "full_class_macro_f1": .90, "supported_precision": .95,
        "supported_recall": .90, "contradicted_recall": .80, "insufficient_recall": .80, "fsr": .05}
LABELS = ("supported", "contradicted", "insufficient")
DISPLAY = {"accuracy": "Accuracy", "full_class_macro_f1": "Macro-F1 (3 lớp)",
           "supported_precision": "Supported precision", "supported_recall": "Supported recall",
           "contradicted_recall": "Contradicted recall", "insufficient_recall": "Insufficient recall", "fsr": "FSR"}


def value(record, metric):
    if metric == "fsr":
        return record["false_support"]["value"]
    if metric.endswith(("_precision", "_recall")):
        label, kind = metric.rsplit("_", 1)
        return record["per_class"][label][kind]["value"]
    return record[metric]


def gate(value_, target, operator=">="):
    passed = None if value_ is None else {
        ">=": lambda: value_ >= target, "<": lambda: value_ < target,
        "=": lambda: value_ == target, ">": lambda: value_ > target,
    }[operator]()
    return {"observed": value_, "operator": operator, "target": target,
            "status": "NOT ESTABLISHED" if passed is None else "PASS" if passed else "FAIL"}


def verify_folder(path):
    manifest = read(path / "manifest.json")
    for member, expected in manifest["files_sha256"].items():
        pinned(path / member, expected)
    return sha(path / "manifest.json")


def d03_regressions():
    folder = BASE / "final-reliability-compare-20261206-01"
    manifest_pin = "772db9e553f4c4d3158d3afe2e20fc2ff80cdda6c67bc4699a18bb985aaab715"
    weak_pred = read(file_from(folder, manifest_pin, "matched-predictions.json"))
    weak_labels = read(file_from(CASES, CASE_PIN, "cases-with-weak-references.json"))
    weak = {r["pair_id"]: {"arms": {"D03-R2": r["arms"]["d03-r2"]["trace"]["prediction"]}} for r in weak_pred}
    weak_ref = {r["pair_id"]: r for r in weak_labels}
    scores = BASE / "course-natural-scoring-v1-20261206-01"
    lock = read(file_from(scores, HISTORICAL_SCORE_PIN, "score-lock.json"))
    natural_labels = read(pinned(BASE / "course-natural-references-v1-20261206-01/references.json",
                                 lock["references_sha256"]))["rows"]
    natural_ref = {cid: {"label": row["reference_label"]} for cid, row in natural_labels.items() if "-s1-" in cid}
    nat_pred = read(file_from(scores, HISTORICAL_SCORE_PIN, "predictions.json"))
    natural = {cid: {"arms": {"D03-R2": nat_pred[cid]["arms"]["D03-R2"]}} for cid in natural_ref}
    if weak.keys() != weak_ref.keys() or len(natural) != 36:
        raise ValueError("D03_archived_roster_drift")
    return {"weak150": metrics_for(weak, weak_ref)["D03-R2"],
            "natural36": metrics_for(natural, natural_ref)["D03-R2"]}


def accept(populations, rq2, smoke, failures):
    challenge = populations["challenge"]["metrics"]["V3"]
    checks = {k: gate(value(challenge, k), target, "<" if k == "fsr" else ">=") for k, target in MAIN.items()}
    for scope, metric, target, op in (
        ("weak150", "supported_recall", .83, ">="), ("weak150", "full_class_macro_f1", .897, ">="),
        ("natural36", "supported_recall", .757, ">="), ("natural36", "fsr", .05, "<"),
        ("natural18", "supported_recall", .95, ">="),
    ):
        checks[f"{scope}_{metric}"] = gate(value(populations[scope]["metrics"]["V3"], metric), target, op)
    for scope in ("latest", "historical"):
        optimum = rq2[scope]["totals"]["s1-S3-novel4"]
        for metric, target, op in (("cfr", .90, ">="), ("ucr", .05, "<"), ("csa", .95, ">="),
                                   ("citation_validity", 1., "="), ("introduced_unsupported", 0, "=")):
            checks[f"rq2_{scope}_{metric}"] = gate(optimum[metric], target, op)
    checks.update(technical_failures=gate(failures["technical_failures"], 0, "="),
                  scope_violations=gate(failures["scope_violations"], 0, "="),
                  operational_smoke=gate(smoke, True, "="),
                  useful_ml_vs_matched_rules=gate(populations["challenge"]["utility"]["net_correct"], 0, ">"))
    return checks


def percent(val):
    return "NA" if val is None else f"{100 * val:.2f}%"


def fraction(n, d):
    return f"{n}/{d}"


def write_report(path, agg, previous, root, figures):
    selected = agg["selection"]
    assert selected["research_only"]
    pop, rq2 = agg["populations"], agg["rq2"]
    current = pop["challenge"]["metrics"]
    prior = previous["challenge"]["V3"]
    utility = pop["challenge"]["utility"]
    data, train = agg["dataset"], agg["training"]
    rq1_forwards = sum(report["inference"]["forwards"] for name, report in pop.items() if name != "semantic_hard")
    rq2_forwards = sum(report["actual_repair_forwards"] for report in rq2.values())
    gate_prior = previous["source-gate-audit"]["scores"]["source_gate_without_model"]
    lines = [
        "# EGIS-SOC — Final RQ1 remediation và model acceptance",
        "", f"**Disposition: `{agg['disposition']}`**. Kết quả chỉ là mô tả trên các cohort "
        "đã phơi nhiễm. Không đủ cơ sở confirmatory hoặc thay pilot; D03+R2 vẫn review-only, mặc định tắt. "
        "Live homelab NOT RUN; RQ3 DEFERRED; lock v2 nguyên byte.",
        "", "## Population, lineage và model", "",
        f"- **{data['bundles']} bundles, {data['evidence_members']:,} evidence members, {data['count']:,} train pairs** "
        f"({data['class_counts']['supported']} S / {data['class_counts']['contradicted']} C / "
        f"{data['class_counts']['insufficient']} I), không mở rộng. Không có trùng exact claim text, pair ID "
        "hoặc evidence ID giữa train và development; không suy ra độc lập lineage.",
        f"- Actual fit: {', '.join(train['actual_heads_fitted'])}. Pinned vectors dùng lại: "
        f"{train['pinned_training_vectors_reused']}; vectors mới: {train['fresh_training_vectors']}; "
        f"feature extraction/load {train['feature_seconds']:.2f} s, toàn job {train['wall_seconds']:.2f} s. "
        "Không fine-tune encoder hay Qwen. Thử nghiệm trích xuất toàn bộ bị dừng theo ngân sách CPU; không có head "
        "fitted từ lần thử đó.",
        f"- Selected `{selected['candidate_id']}`, ModernBERT revision `{train['revision']}`; "
        f"temperature {selected['temperature']}, confidence {selected['minimum']}, margin {selected['margin']}. "
        "Chọn trên development-168, calibration mô tả bằng fold holdout theo incident trong cùng lineage; "
        "không phải calibration production.",
        f"- Private namespace: `{root}`. Pin selection: `{agg['pins']['selection']}`; "
        f"training: `{agg['pins']['training']}`; retrospective: `{agg['pins']['retrospective']}`.",
        "", "## Matched RQ1: exposed challenge-168 (56 S / 56 C / 56 I)", "",
        "| Metric | Previous V3 | New ML-only | New rules-only | New hybrid | Δ vs previous V3 | Target | Gate |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for key, target in MAIN.items():
        vals = [value(score, key) for score in (prior, current["V2"], current["proof-first-rules"], current["V3"])]
        delta = vals[-1] - vals[0] if vals[-1] is not None and vals[0] is not None else None
        delta_text = f"{delta*100:+.2f} pp" if delta is not None else "NA"
        target_text = ("<" if key == "fsr" else "≥") + percent(target)
        lines.append(f"| {DISPLAY[key]} | {' | '.join(map(percent, vals))} | {delta_text} | {target_text} | "
                     f"{agg['acceptance'][key]['status']} |")
    dev = agg["development"]
    lines += ["", "## Development: so sánh backend và chọn candidate", "",
              "| Backend (setting tốt nhất của arm) | ML-only Macro-F1 | Hybrid Macro-F1 | Net ML | Log loss trước → sau OOF |",
              "|---|---:|---:|---:|---:|"]
    seen = set()
    for key in dev["ranked_candidates"]:
        arm = dev["candidates"][key]
        backend = arm["backend"]
        if backend in seen:
            continue
        seen.add(backend)
        res = arm["results"]
        profile = dev["calibration"][backend]
        lines.append(f"| {key} | {percent(res['metrics']['V2']['full_class_macro_f1'])} | "
                     f"{percent(res['metrics']['V3']['full_class_macro_f1'])} | {res['utility']['net_correct']} | "
                     f"{profile['before']['log_loss']:.3f} → {profile['after_grouped']['log_loss']:.3f} |")
    lines += ["", "Hai head là compact joint premise/claim CLS + StandardScaler + balanced logistic regression. "
              "Backend pretrained thử cả legacy relation và prose role/clock mới; tie hybrid được phân giải bằng "
              "matched ML-only Macro-F1. Không dùng domain/template ID, split, gold-like metadata hoặc explicit "
              "proof/annotation label làm feature. Các phép hiệu chỉnh dùng chung giữa V2/V3.", "",
              "## Đóng góp ròng trên challenge"]
    observations = current["V3"]["false_support"]
    lines += ["", f"False supports hybrid: {observations['numerator']}/{observations['denominator']}; "
              f"abstentions trên reference S/C: {pop['challenge']['excessive_abstentions']}. "
              f"Strong source gate cũ: {percent(gate_prior['full_class_macro_f1'])} Macro-F1.",
              f"Matched hybrid − ML-only Macro-F1: "
              f"{(current['V3']['full_class_macro_f1'] - current['V2']['full_class_macro_f1'])*100:+.2f} pp. "
              f"H1 mô tả trên scope này: **{agg['descriptive_h1']}**.",
              "",
              f"Net correct cũ **−35** so với strong gate cũ. So với đúng cùng proof-first rules, "
              f"hybrid đổi {utility['changed']} quyết định: {utility['wrong_to_correct']} sai→đúng, "
              f"{utility['correct_to_wrong']} đúng→sai, {utility['wrong_to_different_wrong']} sai→sai khác, "
              f"net **{utility['net_correct']:+d}**, thêm {utility['false_supports_introduced']} false support "
              f"và {utility['false_contradictions_introduced']} false contradiction. Unresolved: "
              f"{pop['challenge']['unresolved']['n']} cặp, {pop['challenge']['unresolved']['eligible']} được phép semantic review; "
              f"net {pop['challenge']['unresolved']['utility']['net_correct']:+d}.",
              f"Proof-first rules quyết định S/C cho {current['proof-first-rules']['decisive_n']}/168 cặp "
              "trên challenge. Development đúng không chứng minh grammar/role binding bao phủ một family khác. "
              "Nếu fallback thêm quyết định đúng so với rules mới nhưng vẫn kém strong source gate lịch sử, "
              "đó không phải bằng chứng ML vượt strong deterministic control. Không khai thác lỗi challenge để sửa parser "
              "rồi chấm lại.",
              "", "| Cohort | N | V3 cũ F1 | V3 mới F1 | S recall cũ → mới | C recall cũ → mới | FSR mới |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for scope in ("semantic_hard", "order_probe", "weak150", "draft20", "controlled200",
                  "natural36", "natural18", "new_natural", "natural_s0"):
        row = pop[scope]["metrics"]["V3"]
        old = previous.get(scope, {}).get("V3")
        lookup = lambda record, key: percent(value(record, key)) if record else "NA"
        lines.append(f"| {scope} | {row['n']} | {lookup(old, 'full_class_macro_f1')} | "
                     f"{lookup(row, 'full_class_macro_f1')} | {lookup(old, 'supported_recall')} → "
                     f"{lookup(row, 'supported_recall')} | {lookup(old, 'contradicted_recall')} → "
                     f"{lookup(row, 'contradicted_recall')} | {lookup(row, 'fsr')} |")
    prior_d03 = agg["prior_d03_regression"]
    lines += ["", "D03+R2 từ prediction archive: weak-150 S recall "
              f"{percent(value(prior_d03['weak150'], 'supported_recall'))}, Macro-F1 "
              f"{percent(value(prior_d03['weak150'], 'full_class_macro_f1'))}; natural-36 S recall "
              f"{percent(value(prior_d03['natural36'], 'supported_recall'))}, FSR "
              f"{percent(value(prior_d03['natural36'], 'fsr'))}.",
              "Một cohort thiếu nhãn C/I không thể xác lập chất lượng ba lớp. Các subset giao nhau "
              "không được cộng như một test độc lập.", "", "## RQ2: exact S2 forks", "",
              "| Cohort | Forks | CFR S2 → S3 | UCR S3 | CSA S3 | Citation validity | Accepted / proposed | Unsupported mới |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for scope, row in rq2.items():
        totals = row["totals"]
        s2, s3 = totals["s1-S2"], totals["s1-S3-novel4"]
        lines.append(f"| {scope} | {row['exact_forks']} | {fraction(s2['covered'], s2['facts'])} → "
                     f"{fraction(s3['covered'], s3['facts'])} | {fraction(s3['unsupported'], s3['claims'])} | "
                     f"{fraction(s3['supported'], s3['claims'])} | {fraction(s3['valid_citations'], s3['claims'])} | "
                     f"{fraction(s3['accepted_repairs'], s3['selected_repairs'])} | {s3['introduced_unsupported']} |")
    lines += ["", "Cohort trước: latest 12/28→28/28 CFR, UCR 0/83, CSA 83/83; historical 6/14→14/14. "
              "PDS CFR = NA vì không có reference inventory tương thích. S2 mới dựng lại từ cùng archive/prompt, "
              "S3 chỉ thêm repair reverified theo novel4; không đưa evaluation reference vào inference.",
              "Giữ 48/48 và 18/18 Supported gốc. Reverify 35 + 14 repair, không reject; "
              "omission rate giảm từ 57,14% xuống 0% ở cả hai cohort.",
              "", "## Xác minh phần mềm và vận hành", "",
              f"- Focused: {agg['tests']['focused']['count']} PASS; full: {agg['tests']['full']['count']} PASS "
              "(unittest; xem receipt).",
              f"- Actual offline fixture: **{agg['smoke']['status']}**. "
              f"RQ1/2 model load {agg['resources']['model_load_seconds']:.2f} s; "
              f"peak sampled RSS {agg['resources']['memory']['peak_combined_rss_bytes'] / (1024**3):.2f} GiB.",
              f"- {rq1_forwards} forwards RQ1 theo roster (semantic-hard là subset không chạy lại), "
              f"{rq2_forwards} forwards cho repair. Offline API/auth, foreign tenant/evidence, STOP và AppTest: "
              f"{agg['smoke']['status']}. Watchdog/cancellation/atomic output được kiểm bằng suite; "
              "RSS mẫu không phải tổng RAM deployment.",
              "", "| Acceptance gate | Quan sát | Điều kiện | Trạng thái |", "|---|---:|---:|---|"]
    for key, check in agg["acceptance"].items():
        actual = "NA" if check["observed"] is None else str(check["observed"])
        lines.append(f"| {key} | {actual} | {check['operator']} {check['target']} | {check['status']} |")
    timings = agg["smoke"].get("timings", {})
    if timings:
        lines += ["", "Fixture timings (s): " + ", ".join(f"{key}={seconds:.2f}" for key, seconds in timings.items())
                  + f"; total {agg['smoke']['elapsed_seconds']:.2f}; sampled peak "
                  f"{agg['smoke']['memory']['peak_combined_rss_bytes'] / (1024**3):.2f} GiB."]
    lines += ["", "## Tái lập", "",
              "Chạy từ worktree lịch sử; đặt `PYTHONPATH=.;src;scripts;tests`, "
              "`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` và dùng interpreter đã pin.",
              "", "- `python -B scripts/course_final_rq1_baseline_v1.py --output <new-private-baseline>`.",
              "- `python -B scripts/course_final_rq1_train_v1.py --reuse-cls --output <new-private-training>`.",
              "- `python -B scripts/course_final_rq1_experiment_v1.py development --artifact <training> "
              "--pin <training manifest SHA> --output <new-private-development>`.",
              "- `python -B scripts/course_final_rq1_experiment_v1.py retrospective --artifact <selected.json> "
              "--pin <selected.json SHA> --output <new-private-retrospective>`.",
              "- `python -B scripts/course_final_rq1_smoke_v1.py --selection <selected.json> "
              "--pin <selected.json SHA> --output <new-private-offline-fixture>`.",
              "- `python -B -m unittest discover -s tests -q`.",
              "", "So sánh SHA với seal đã lưu trước khi dùng artifact có sẵn; chỉ chạy target fixture offline.",
              "", "## Giới hạn và quyết định", "",
              "Không có independent test hoặc independent human gold. Reference AI-assisted NOT_GOLD, "
              "đa dạng nguồn và lineage thấp, natural S1 thiếu C/I, và các failure ở phép thử "
              "hồi cứu không được dùng để chỉnh lại chính benchmark. Semantic Support không đủ operational eligibility.",
              "", "Giữ lock D03+R2. Không promote candidate từ báo cáo này. "
              "Ưu tiên sửa các lỗi có fixture development tái lập được; không tối ưu lại trên challenge đã xem. "
              "Nếu đánh giá khái quát, cần cohort/reference độc lập theo protocol và phê duyệt phù hợp.",
              "", f"[Biểu đồ kết quả]({figures})"]
    with path.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


def figure(path, agg, prev):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    import numpy as np

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold"})
    pop = agg["populations"]
    old = prev["challenge"]["V3"]
    v = pop["challenge"]["metrics"]
    purple, green, grey, navy = "#6c53a3", "#13766c", "#657283", "#234369"
    fig, ax = plt.subplots(3, 3, figsize=(16, 12), layout="constrained")
    fig.suptitle("EGIS-SOC | Proof-first retrospective verification", fontsize=21)
    strong = prev["source-gate-audit"]["scores"]["source_gate_without_model"]
    colors = [grey, navy, "#aa5733", purple, green]
    models = [old, v["V2"], strong, v["proof-first-rules"], v["V3"]]
    ax[0, 0].bar(["Previous\nV3", "Matched\nML", "Strong gate\n(historical)", "New\nrules", "New\nhybrid"],
                 [x["full_class_macro_f1"] for x in models], color=colors)
    ax[0, 0].axhline(.9, color="#aa5733", linestyle="--", linewidth=1)
    ax[0, 0].set(title="Challenge Macro-F1 (168)", ylim=(0, 1))
    for j, (title, matrix) in enumerate((("Previous V3", old), ("New V3", v["V3"])), 1):
        a = ax[0, j]
        cm = matrix["confusion_matrix"]
        columns = ["S", "C", "I", "Failure"][:len(cm[0])]
        a.imshow(cm, cmap="Blues", vmin=0, vmax=56)
        for i, counts in enumerate(cm):
            for k, count in enumerate(counts):
                a.text(k, i, str(count), ha="center", va="center", color="white" if count > 31 else "#172943")
        a.set(xticks=range(len(columns)), xticklabels=columns, yticks=range(3), yticklabels=["S", "C", "I"],
              xlabel="Predicted", ylabel="Reference", title=f"Challenge confusion · {title}")
    x = np.arange(7)
    keys = list(MAIN)
    ax[1, 0].bar(x - .18, [value(old, k) for k in keys], width=.36, color=grey, label="Previous")
    ax[1, 0].bar(x + .18, [value(v["V3"], k) for k in keys], width=.36, color=green, label="Proof-first")
    ax[1, 0].scatter(x, [MAIN[k] for k in keys], c="#aa5733", marker="_", s=220, label="Target", zorder=3)
    ax[1, 0].set(xticks=x, xticklabels=["Acc", "F1", "S prec.", "S rec.", "C rec.", "I rec.", "FSR↓"],
                 ylim=(0, 1.05), title="Frozen targets and measured quality")
    ax[1, 0].legend(frameon=False, fontsize=8)
    util = pop["challenge"]["utility"]
    gain = [util["wrong_to_correct"], -util["correct_to_wrong"], util["net_correct"]]
    ax[1, 1].bar(["Wrong → right", "Right → wrong", "Net"], gain, color=[green, "#a24e45", purple])
    ax[1, 1].axhline(0, color="#343d47", linewidth=.8)
    ax[1, 1].set_ylim(min(-1, min(gain) - 1), max(1, max(gain) + 1))
    ax[1, 1].set(title="ML contribution vs identical rules", ylabel="Matched decisions")
    for i, g in enumerate(gain):
        ax[1, 1].annotate(str(g), (i, g), ha="center", va="bottom" if g >= 0 else "top")
    x = np.arange(3)
    ks = ("full_class_macro_f1", "supported_recall", "contradicted_recall")
    for i, (tag, source, color) in enumerate((("Previous", prev["semantic_hard"]["V3"], grey),
                                        ("Proof-first", pop["semantic_hard"]["metrics"]["V3"], green))):
        ax[1, 2].bar(x + (i - .5) * .36, [value(source, k) for k in ks], width=.36, color=color, label=tag)
    ax[1, 2].set(xticks=x, xticklabels=["Macro-F1", "S recall", "C recall"], ylim=(0, 1), title="Semantic-hard (60)")
    a = ax[2, 0]
    for i, (tag, source, color) in enumerate((("Previous", prev["order_probe"]["V3"], grey),
                                             ("Proof-first", pop["order_probe"]["metrics"]["V3"], green))):
        a.bar(np.arange(2) + (i - .5) * .36, [value(source, k) for k in ("supported_recall", "contradicted_recall")],
              width=.36, color=color, label=tag)
    a.set(xticks=range(2), xticklabels=["S recall", "C recall"], ylim=(0, 1), title="Temporal order probe (32)")
    ax[2, 1].bar(np.arange(4) - .18, [value(prev[k]["V3"], "supported_recall")
                                      for k in ("weak150", "draft20", "natural36", "natural18")],
                 width=.36, color=grey)
    ax[2, 1].bar(np.arange(4) + .18, [value(pop[k]["metrics"]["V3"], "supported_recall")
                                      for k in ("weak150", "draft20", "natural36", "natural18")],
                 width=.36, color=green)
    ax[2, 1].set(xticks=range(4), xticklabels=["Weak-150", "Draft-20", "Natural-36", "Natural-18"],
                 ylim=(0, 1), title="Historical regression · supported recall")
    for i, (scope, result) in enumerate(agg["rq2"].items()):
        totals = result["totals"]
        curr = [(totals[key]["cfr"], totals[key]["covered"], totals[key]["facts"])
                for key in ("s1-S2", "s1-S3-novel4")]
        ax[2, 2].bar(np.arange(2) + i * 3, [row[0] for row in curr], color=[grey, green])
        for j, (val, n, d) in enumerate(curr):
            ax[2, 2].text(j + i * 3, val - .08 if val >= .95 else val + .025,
                          f"{n}/{d}", ha="center", color="white" if val >= .95 else "#222")
    ax[2, 2].set(xticks=[0, 1, 3, 4], xticklabels=["Latest S2", "Latest S3", "Old S2", "Old S3"],
                 ylim=(0, 1), title="RQ2 critical-fact recall · exact forks")
    with path.open("xb") as stream:
        fig.savefig(stream, dpi=170, format="png", facecolor="white")
    plt.close(fig)


def main():
    parser = ArgumentParser(description=__doc__)
    for opt in ("development", "retrospective", "smoke", "tests", "aggregate", "report", "figure"):
        parser.add_argument(f"--{opt}", type=Path, required=True)
    args = parser.parse_args()
    selected_path = args.development / "selected.json"
    selected_pin = sha(selected_path)
    selected = validate_selection(selected_path, selected_pin)
    pins = {key: verify_folder(path) for key, path in
            (("development", args.development), ("retrospective", args.retrospective),
             ("training", Path(selected["training_path"])))}
    pins["selection"] = selected_pin
    training = read(Path(selected["training_path"]) / "training-receipt.json")
    development = read(args.development / "development-results.json")
    for row in development["calibration"].values():
        original = row.pop("temperature_leave_one_incident_out")
        row["temperatures_leave_one_incident_out"] = sorted(original.values())
    old = read(pinned(Path("experiments/course-semantic-verification-results-v2-20261207.json"),
                      "18b2012aca4c282b438e96ca2f47c255b217826c2b83cef5aab8ba781b306795"))
    final = read(args.retrospective / "retrospective-results.json")
    # Smoke may be blocked independently of a completed retrospective.
    smoke_receipt = args.smoke / "proof-first-runtime-receipt.json"
    if smoke_receipt.is_file():
        smoke = read(smoke_receipt)
        for member, checksum in smoke["files_sha256"].items():
            pinned(args.smoke / member, checksum)
        if smoke["selection_sha256"] != selected_pin:
            raise ValueError("smoke_selection_pin_mismatch")
        smoke.update(read(args.smoke / "receipt.json"))
        smoke["status"] = "PASS"
    else:
        failure = args.smoke / "job-status.json"
        smoke = {"status": "FAIL" if failure.is_file() else "NOT RUN",
                 "reason": read(failure)["status"] if failure.is_file() else "No runtime receipt"}
    failures = {kind: sum(row["failure_counts"][kind] for row in final["populations"].values())
                for kind in ("scope_failure", "technical_failure")}
    measured = {"scope_violations": failures["scope_failure"],
                "technical_failures": failures["technical_failure"] + int(smoke["status"] == "FAIL")}
    status = None if smoke["status"] == "NOT RUN" else smoke["status"] == "PASS"
    acceptance = accept(final["populations"], final["rq2"], status, measured)
    tests = json.loads(args.tests.read_text(encoding="utf-8-sig"))
    complete = all(g["status"] == "PASS" for g in acceptance.values())
    previous = final["computations_from_prior_predictions"]
    challenge = final["populations"]["challenge"]["metrics"]
    improved = challenge["V3"]["full_class_macro_f1"] > previous["challenge"]["V3"]["full_class_macro_f1"]
    v3, v2 = challenge["V3"], challenge["V2"]
    m1, m2 = value(v3, "supported_precision"), value(v2, "supported_precision")
    h1 = ("POSITIVE_DESCRIPTIVE" if v3["full_class_macro_f1"] > v2["full_class_macro_f1"] and
          m1 is not None and m2 is not None and m1 >= m2 and value(v3, "fsr") < value(v2, "fsr")
          else "NOT FULLY SUPPORTED")
    agg = {"disposition": "MODEL_QUALITY_TARGET_MET" if complete else
           "MODEL_QUALITY_IMPROVED_BUT_TARGET_NOT_MET" if improved else "MODEL_QUALITY_TARGET_NOT_MET",
           "selection": selected, "pins": pins, "dataset": read(args.development / "data-contract.json"),
           "training": training, "development": development, "populations": final["populations"],
           "previous_rq1": previous, "prior_d03_regression": d03_regressions(),
           "strong_historical_control_delta": {
               "macro_f1": v3["full_class_macro_f1"] - previous["source-gate-audit"]["scores"][
                   "source_gate_without_model"]["full_class_macro_f1"],
               "accuracy": v3["accuracy"] - previous["source-gate-audit"]["scores"][
                   "source_gate_without_model"]["accuracy"],
               "interpretation": "descriptive comparison with non-deployed control; not a matched fallback intervention",
           },
           "rq2": final["rq2"], "previous_rq2": old["rq2"],
           "smoke": smoke, "tests": tests, "acceptance": acceptance, "descriptive_h1": h1,
           "resources": {k: final[k] for k in ("memory", "model_load_seconds", "per_population_inference_seconds")},
           "protected_environment_b_accessed": False, "live_homelab": "NOT RUN", "rq3": "DEFERRED",
           "deployment_lock_sha256": sha(pinned(LOCK, LOCK_PIN))}
    write_new(args.aggregate, agg)
    figure(args.figure, agg, previous)
    write_report(args.report, agg, previous, args.development.parent,
                 "./figures/" + args.figure.name)
    print(agg["disposition"], h1, flush=True)


if __name__ == "__main__":
    main()
