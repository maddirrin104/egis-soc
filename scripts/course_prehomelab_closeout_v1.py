"""Seal comprehensive acceptance from measured private receipts; no per-pair data exported."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import median

from course_final_rq1_closeout_v1 import DISPLAY, MAIN, gate, value, verify_folder
from course_prehomelab_evaluate_v1 import BASE, LOCK, LOCK_PIN, validate_selection
from course_semantic_bench_v1 import file_from
from course_socbed_v1 import pinned, read, sha
from operational_readiness import write_new

PREVIOUS = Path("experiments/course-final-rq1-remediation-results-v1-20261207.json")
PREVIOUS_PIN = "41d7dd9acf24e769b2aa1363a6688433f7801dfd203842565a93845e1ee2d0de"
LIMITATIONS = Path("experiments/course-comprehensive-prehomelab-limitations-v1.json")
HISTORY = (
    ("weak150", "supported_recall", .83, ">="), ("weak150", "full_class_macro_f1", .897, ">="),
    ("natural36", "supported_recall", .757, ">="), ("natural36", "fsr", .05, "<"),
    ("natural18", "supported_recall", .95, ">="),
)
OBJECTIVES = (
    ("semantic_hard", "full_class_macro_f1", .80), ("semantic_hard", "supported_recall", .80),
    ("semantic_hard", "contradicted_recall", .80), ("order_probe", "supported_recall", .90),
    ("order_probe", "contradicted_recall", .80),
)
RQ2 = (("cfr", .90, ">="), ("ucr", .05, "<"), ("csa", .95, ">="),
       ("citation_validity", 1., "="), ("introduced_unsupported", 0, "="))
FORKS = (("latest", 10), ("historical", 4))
TESTS = ("focused", "full", "security", "reproducibility")


def metrics(result, cohort, arm="V3"):
    return result["retrospective"]["populations"][cohort]["metrics"][arm]


def acceptance(result):
    out = {}

    def add(group, key, observed, target, operator=">="):
        out[key] = {"group": group, **gate(observed, target, operator)}

    challenge = metrics(result, "challenge")
    for metric, target in MAIN.items():
        add("frozen-model", f"challenge_{metric}", value(challenge, metric), target,
            "<" if metric == "fsr" else ">=")
    for cohort, metric, target, op in HISTORY:
        add("frozen-model", f"{cohort}_{metric}", value(metrics(result, cohort), metric), target, op)
    for cohort, metric, target in OBJECTIVES:
        add("owner-objective", f"{cohort}_{metric}", value(metrics(result, cohort), metric), target)
    for label, target in (("supported", 15), ("contradicted", 13)):
        observed = metrics(result, "order_probe")["per_class"][label]["recall"]["numerator"]
        add("owner-objective", f"order_probe_{label}_correct", observed, target)
    pops = result["retrospective"]["populations"]
    for arm, contribution in pops["challenge"]["attribution"].items():
        add("useful-ml", f"contribution_vs_{arm}", contribution["net_correct"], 0, ">")
    for metric, op in (("full_class_macro_f1", ">"), ("supported_precision", ">"), ("fsr", "<")):
        add("descriptive-h1", f"hybrid_vs_matched_ml_{metric}", value(challenge, metric),
            value(metrics(result, "challenge", "V2"), metric), op)
    for cohort, target_forks in FORKS:
        row = result["retrospective"]["rq2"][cohort]
        for metric, target, op in RQ2:
            add("rq2", f"{cohort}_{metric}", row["totals"]["s1-S3-novel4"][metric], target, op)
        add("rq2", f"{cohort}_exact_s2_forks", row["exact_forks"], target_forks, "=")
    for key in ("technical_failure", "scope_failure"):
        # semantic_hard is a subset of challenge, not an additional denominator.
        observed = sum(report["failure_counts"][key] for name, report in pops.items() if name != "semantic_hard")
        add("engineering", key, observed, 0, "=")
    for name, observed, goal in (
        ("dataset_population_fixed",
         result["dataset"]["bundles"] == 50 and result["dataset"]["evidence_members"] == 165306
         and result["dataset"]["count"] == 1335
         and result["dataset"]["class_counts"] == {"supported": 528, "contradicted": 451, "insufficient": 356},
         True),
        ("dataset_exact_development_overlap", sum(result["dataset"]["exact_training_development_overlap"].values()), 0),
        ("deployment_lock", result["lock_sha256"], LOCK_PIN),
        ("paired_feature_parity", result["parity"]["fresh_feature_parity"], True),
        ("actual_fixed_training_rows", result["training"]["training_rows"], 1335),
        ("actual_offline_smoke", result["smoke"]["status"] if result["smoke"] else None,
         "PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE"),
        ("retrieval_scope_violations", result["retrieval"]["scope_violations"], 0),
        ("retrieval_fields_truncated", result["retrieval"]["fields_truncated"], 0),
        ("offline_runtime_within_supervised_worker_limits",
         result["smoke"]["status"] if result["smoke"] else None, "PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE"),
        ("runtime_profile_measured_batches", len(result["runtime_profile"]["measurements"]), 12),
    ):
        add("engineering", name, observed, goal, "=")
    for name in TESTS:
        item = result["tests"].get(name)
        add("engineering", name, item["exit_code"] if item else None, 0, "=")
    return out


def collect(root):
    folders = ("baseline", "d03-control", "data-audit-01", "retrieval-01", "training-paired",
               "adaptation-01", "actual-probe-01", "development", "development-stage-audit", "retrospective",
               "runtime-profile", "compatibility-freeze", "compatibility-replay")
    pins = {name: verify_folder(root / name) for name in folders}

    def sealed(folder, member):
        return read(file_from(root / folder, pins[folder], member))

    selection = root / "development/selected.json"
    selection_pin = sha(selection)
    selected = validate_selection(selection, selection_pin)
    if sealed("retrospective", "evaluation-design.json")["selection_sha256"] != selection_pin:
        raise ValueError("retrospective_receipt_wrong_candidate")
    runtime_profile = sealed("runtime-profile", "runtime-profile.json")
    if runtime_profile["selection_sha256"] != selection_pin:
        raise ValueError("runtime_profile_wrong_candidate")
    compatibility = sealed("compatibility-replay", "summary.json")
    compatibility_freeze = file_from(root / "compatibility-freeze", pins["compatibility-freeze"], "freeze.json")
    if (compatibility["freeze_sha256"] != sha(compatibility_freeze)
            or compatibility["prior_retrospective_sha256"] != pins["retrospective"]):
        raise ValueError("compatibility_scope_mismatch")
    compatibility_pops = compatibility["population_comparisons"]
    model_gates = {}
    for metric, target in MAIN.items():
        observed = value(compatibility_pops["challenge"]["metrics"]["V3"], metric)
        model_gates[f"challenge_{metric}"] = gate(observed, target, "<" if metric == "fsr" else ">=")
    for cohort, metric, target, op in HISTORY:
        model_gates[f"{cohort}_{metric}"] = gate(value(compatibility_pops[cohort]["metrics"]["V3"], metric), target, op)
    compatibility["frozen_numerical_gates"] = model_gates
    smoke = None
    if (root / "offline-smoke/candidate-smoke.json").is_file():
        pins["offline-smoke"] = verify_folder(root / "offline-smoke")
        receipt = read(root / "offline-smoke/candidate-smoke.json")
        smoke = sealed("offline-smoke", "receipt.json")
        if receipt["selection_sha256"] != selection_pin or receipt["status"] != smoke["status"]:
            raise ValueError("smoke_receipt_wrong_candidate")
        for member, checksum in receipt["files_sha256"].items():
            pinned(root / "offline-smoke" / member, checksum)
        pins["candidate-smoke"] = sha(root / "offline-smoke/candidate-smoke.json")
    tests = {}
    if (root / "validation.json").is_file():
        tests = read(root / "validation.json")
        for record in tests.values():
            pinned(root / record["log"], record["sha256"])
        pins["validation"] = sha(root / "validation.json")
    probe = sealed("actual-probe-01", "probe.json")
    probe_summary = {}
    for profile, row in probe["results"].items():
        probe_summary[profile] = {
            "forwards": row["actual_forwards"],
            "fixture_expected_behavior": sum(
                decision["arms"]["V3"] == probe["reference_behavior"][key]["label"]
                for key, decision in row["decisions"].items()),
            "review_only_semantic": sum(decision["origin"] == "semantic_hypothesis"
                                        for decision in row["decisions"].values()),
            "fixture_count": len(row["decisions"]),
        }
    result = {
        "scope": "D-052 engineering retrospective, NOT_GOLD; no independent or production-calibrated result",
        "pins": pins | {"selection": selection_pin, "previous_aggregate": PREVIOUS_PIN, "limitations": sha(LIMITATIONS)},
        "dataset": sealed("baseline", "baseline.json")["development_custody"],
        "historical_d03": sealed("d03-control", "d03.json")["metrics"],
        "shortcut_audit": sealed("data-audit-01", "shortcut-audit.json"),
        "parity": sealed("training-paired", "parity.json"),
        "training": sealed("training-paired", "training-receipt.json"),
        "adaptation": sealed("adaptation-01", "adaptation-receipt.json"),
        "actual_software_probe": {"scope": probe["scope"], "profiles": probe_summary},
        "development": sealed("development", "development-results.json"),
        "development_stage_audit": sealed("development-stage-audit", "stage-comparison.json"),
        "retrospective": sealed("retrospective", "retrospective-results.json"),
        "runtime_profile": runtime_profile,
        "compatibility_attempt": compatibility,
        "retrieval": sealed("retrieval-01", "retrieval-diagnostics.json"),
        "selected": {key: selected[key] for key in ("candidate_id", "backend", "minimum", "margin", "temperature")},
        "smoke": smoke, "tests": tests, "lock_sha256": sha(pinned(LOCK, LOCK_PIN)), "rq3": "DEFERRED",
        "live": "NOT_RUN", "protected_access": False, "dataset_expansion": False, "independence": "NOT_ESTABLISHED",
    }
    checks = result["acceptance"] = acceptance(result)
    result["status_counts"] = dict(Counter(check["status"] for check in checks.values()))
    model_ok = all(check["status"] == "PASS" for check in checks.values() if check["group"] == "frozen-model")
    ready = model_ok and all(check["status"] == "PASS" for check in checks.values() if check["group"] != "descriptive-h1")
    result["model_disposition"] = "MODEL_QUALITY_TARGET_MET" if model_ok else "MODEL_QUALITY_TARGET_NOT_MET"
    result["pre_homelab_disposition"] = ("PRE_HOMELAB_ENGINEERING_ACCEPTANCE_MET" if ready
                                          else "PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET")
    result["component_review"] = {
        "dataset_integrity": checks["dataset_population_fixed"]["status"],
        "parser_and_proof_coverage": result["retrospective"]["populations"]["challenge"]["parser_paths"],
        "entity_ownership_and_identity_join": "AUTHORED_BEHAVIOR_TESTED_NOT_INDEPENDENTLY_ESTABLISHED",
        "semantic_and_temporal": {key: gate_ for key, gate_ in checks.items() if gate_["group"] == "owner-objective"},
        "calibration": "DEPENDENT_DEVELOPMENT_DIAGNOSTICS_ONLY",
        "retrieval": "EVIDENCE_RETENTION_DIAGNOSTICS_NOT_CFR",
        "generation_and_repair": "SEE_EXACT_RQ2_FORK_AND_OFFLINE_FIXTURE_RECEIPTS",
        "full_deployment_memory_and_traffic": "REQUIRES_SEPARATE_LIVE_VALIDATION",
        "independent_gold_and_generalization": "NOT_ESTABLISHED_WITH_FIXED_COURSE_DATA",
    }
    return result


def pct(number):
    return "NA" if number is None else f"{number:.2%}"


def limitation_table():
    fields = ("id", "severity", "baseline", "root_cause_hypothesis", "intervention",
              "actual_remediation_evidence", "status", "remaining_risk")
    yield "| ID | Mức độ | Vấn đề trước | Root cause / giả thuyết | Remediation | Bằng chứng thật | Trạng thái | Còn lại |"
    yield "|---|---|---|---|---|---|---|---|"
    for row in read(LIMITATIONS)["limitations"]:
        values = [str(row[key] or "Chưa có receipt mới").replace("|", r"\|").replace("\n", " ") for key in fields]
        yield "| " + " | ".join(values) + " |"


def report(path, result, previous, figure):
    old_rq1 = previous["previous_rq1"]
    strong = old_rq1["source-gate-audit"]["scores"]["source_gate_without_model"]
    old_v3 = old_rq1["challenge"]["V3"]
    prior = previous["populations"]["challenge"]["metrics"]["V3"]
    challenge = metrics(result, "challenge")
    pops = result["retrospective"]["populations"]
    rows = [
        "# EGIS-SOC — Comprehensive Pre-Homelab Remediation",
        "",
        f"**{result['model_disposition']} · {result['pre_homelab_disposition']}**",
        "",
        "Scope: hồi cứu, NOT_GOLD, không phải test độc lập. D03+R2 chưa được thay thế, runtime mặc định tắt. "
        "Không live Splunk, Environment B hay RQ3.",
        "", "## A. Tóm tắt thực thi", "",
        f"Challenger {result['selected']['candidate_id']}, challenge Macro-F1 {pct(value(challenge, 'full_class_macro_f1'))}. "
        f"Gates: {result['status_counts']}.",
        "", "## B. Limitation register và root causes", "",
        "[Limitation register và root-cause matrix](../experiments/course-comprehensive-prehomelab-limitations-v1.json). "
        "Sửa đường dẫn mất thứ tự từ, GUID toàn số 0, binding theo vai trò và so sánh đồng hồ nguồn. "
        "Tách whole-claim proof, ML review và operational eligibility.",
        "", *limitation_table(),
        "", "## C. Chất lượng và toàn vẹn corpus", "",
        f"Corpus: 50 bundle, 165.306 evidence member, 1.335 train rows (528/451/356 S/C/I). "
        f"Near-duplicate lexical: {result['shortcut_audit']['train_near_duplicate_pairs']} cặp ở ngưỡng đã định trước. "
        "Không đổi nhãn, split, thành viên hoặc thêm training input; không suy luận lineage độc lập.",
        "", "## D. Mô hình, huấn luyện và calibration", "",
        f"Actual paired feature extraction: {result['training']['fresh_features']}/1335. "
        f"Fit {', '.join(result['training']['actual_heads_fitted'])}; không reuse vector cũ khi fit. "
        f"Adaptation: {len(result['adaptation']['loss_curve'])} cập nhật trên {result['adaptation']['training_rows_used']} "
        "train rows có sẵn, gồm final encoder normalization và NLI head. Không fine-tune Qwen.",
        "",
        f"Development alignment {result['development']['eligible_alignment_rows']}/168. "
        f"Chọn model: {result['development']['selection_reason']}. Calibration phụ thuộc lineage, không bảo đảm production.",
        "", "| Backend | Raw argmax F1 | V2 F1 sau calibration/confidence | Log loss raw → calibrated | V3 F1 |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, profile in result["development"]["candidates"].items():
        score = profile["after"]["metrics"]
        after = profile["after_descriptive_development_folds"]["log_loss"]
        raw = result["development_stage_audit"]["stages"][name]["raw_argmax"]["full_class_macro_f1"]
        rows.append(f"| {name} | {pct(raw)} | {pct(score['V2']['full_class_macro_f1'])} | "
                    f"{profile['before']['log_loss']:.4f} → {after:.4f} | {pct(score['V3']['full_class_macro_f1'])} |")
    adaptation = result["adaptation"]["dependent_development"]
    rows.extend(("", f"Adaptation compact (argmax): {pct(adaptation['baseline_compact']['metrics']['argmax']['full_class_macro_f1'])} → "
                 f"{pct(adaptation['adapted_compact']['metrics']['argmax']['full_class_macro_f1'])}. "
                 "Đây là phép thử feasibility, không dùng để xác nhận generalization.",
        "", "## E. RQ1 challenge-168: trước/sau", "",
        "| Metric | Strong lịch sử | V3 trước | Proof-first lỗi | V2 mới | Rules mới | V3 mới | Gate |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ))
    arms = (strong, old_v3, prior, metrics(result, "challenge", "V2"),
            metrics(result, "challenge", "strong-rules"), challenge)
    for key in MAIN:
        rows.append("| " + " | ".join([DISPLAY[key], *(pct(value(arm, key)) for arm in arms),
                                       result["acceptance"][f"challenge_{key}"]["status"]]) + " |")
    compat = result["compatibility_attempt"]
    compatible_metrics = compat["population_comparisons"]["challenge"]["metrics"]["V3"]
    repair_parity = sum(cohort["repair_eligibility_equal"] for cohort in compat["repair_parity"].values())
    rows.extend(("", "### Vòng sửa tương thích v3 (tách khỏi candidate smoke)", "",
                 "Sau khi tái hiện độc lập câu ghi thuộc tính thiếu từ as và câu nêu bản ghi đến trước, "
                 "v3 được khóa trước khi tái tính. Tính lại quy tắc trên đúng roster và điểm NLI đã seal; "
                 "không chạy lại encoder, không dùng nhãn hồi cứu để sửa rules.",
                 "",
                 f"Challenge Macro-F1 v3 **{pct(value(compatible_metrics, 'full_class_macro_f1'))}**, "
                 f"S recall {pct(value(compatible_metrics, 'supported_recall'))}, "
                 f"C recall {pct(value(compatible_metrics, 'contradicted_recall'))}, "
                 f"FSR {pct(value(compatible_metrics, 'fsr'))}. "
                 f"Kiểm tra lại eligibility trên {repair_parity} repair inputs, không đổi. "
                 "Actual smoke bên dưới là của v2 đã khóa, không gán kết quả đó cho v3."))
    rows.extend(("", "## F. Semantic capability", "",
                 f"Parser paths: {pops['challenge']['parser_paths']}. "
                 f"Abstain trên reference S/C: {pops['challenge']['excessive_abstentions']}.",
                 f"Probe phần mềm gọi model thật, không đưa vào metric RQ1: {result['actual_software_probe']['profiles']}.",
                 "", "## G. Đóng góp của ML", "",
                 "| Control | Sai → đúng | Đúng → sai | Net | False S mới | False C mới |",
                 "|---|---:|---:|---:|---:|---:|"))
    for arm, counts in pops["challenge"]["attribution"].items():
        rows.append(f"| {arm} | {counts['wrong_to_correct']} | {counts['correct_to_wrong']} | "
                    f"{counts['net_correct']} | {counts['false_supports_introduced']} | "
                    f"{counts['false_contradictions_introduced']} |")
    rows.extend(("", "## H. Hồi quy trên toàn bộ cohort lịch sử", "",
                 "| Cohort | N | Macro-F1 cũ → mới | S recall cũ → mới | C recall mới | FSR mới |",
                 "|---|---:|---:|---:|---:|---:|"))
    for cohort in pops:
        now = metrics(result, cohort)
        prior_metrics = previous["populations"][cohort]["metrics"]["V3"]
        rows.append(f"| {cohort} | {now['n']} | {pct(value(prior_metrics, 'full_class_macro_f1'))} → "
                    f"{pct(value(now, 'full_class_macro_f1'))} | {pct(value(prior_metrics, 'supported_recall'))} → "
                    f"{pct(value(now, 'supported_recall'))} | {pct(value(now, 'contradicted_recall'))} | "
                    f"{pct(value(now, 'fsr'))} |")
    d03_weak = result["historical_d03"]["weak150"]
    d03_nat = result["historical_d03"]["natural36"]
    rows.extend(("", f"D03+R2 đối chứng lịch sử (recomputed): Weak-150 F1 "
                 f"{pct(value(d03_weak, 'full_class_macro_f1'))}, S recall {pct(value(d03_weak, 'supported_recall'))}; "
                 f"Natural-36 S recall {pct(value(d03_nat, 'supported_recall'))}, FSR {pct(value(d03_nat, 'fsr'))}."))
    coverage = result["retrieval"]["paired_witness_coverage"]
    base, extra = (coverage[key] for key in ("RET5:20:10000", "anchors_plus_repeats:20:10000"))
    rows.extend(("", "## I. Retrieval và RQ2", "",
                 f"RET5 không đổi. Development: đủ citation sets {base['complete_citation_sets']}/{base['pairs']} với RET5, "
                 f"{extra['complete_citation_sets']}/{extra['pairs']} với thử nghiệm bổ sung bản ghi lặp. "
                 "Citation retention không phải support hay CFR; CFR trên PDS không có reference phù hợp là NA.", "",
                 "| Cohort | Exact S2 forks | CFR S2 → S3 | S gốc giữ lại | Repair giữ / đề xuất | UCR | CSA | Cites | Unsupported mới |",
                 "|---|---:|---:|---:|---:|---:|---:|---:|---:|"))
    for cohort, arm in result["retrospective"]["rq2"].items():
        stage = arm["totals"]["s1-S3-novel4"]
        s1, s2 = arm["totals"]["s1"], arm["totals"]["s1-S2"]
        rows.append(f"| {cohort} | {arm['exact_forks']} | {pct(s2['cfr'])} → {pct(stage['cfr'])} | "
                    f"{s2['supported']}/{s1['supported']} | {stage['accepted_repairs']}/{stage['selected_repairs']} | {pct(stage['ucr'])} | "
                    f"{pct(stage['csa'])} | {pct(stage['citation_validity'])} | {stage['introduced_unsupported']} |")
    rows.extend(("", "## J. Software, security và offline", ""))
    for name, receipt in result["tests"].items():
        rows.append(f"- {name}: exit {receipt['exit_code']} — {receipt['command']} — SHA-256 {receipt['sha256']}.")
    profile = result["runtime_profile"]
    samples = [row for row in profile["measurements"] if row["iteration"] > 1]
    rows.extend(("", f"Cold load profile {profile['cold_load_seconds']:.2f} s. Warm median (software fixture): "
                 f"batch 1 {median(row['wall_seconds'] for row in samples if row['batch'] == 1):.3f} s; "
                 f"batch 4 {median(row['wall_seconds'] for row in samples if row['batch'] == 4):.3f} s. "
                 "Không phải SLA production."))
    rows.extend(("", f"Actual offline smoke: **{result['smoke']['status'] if result['smoke'] else 'NOT RUN'}**. "
                 "RSS lấy mẫu không chứng minh RAM toàn host triển khai.", "", "## K. Acceptance matrix", "",
                 "| Nhóm | Gate | Quan sát | Điều kiện | Trạng thái |", "|---|---|---:|---:|---|"))
    for name, item in result["acceptance"].items():
        rows.append(f"| {item['group']} | {name} | {item['observed']} | {item['operator']} {item['target']} | {item['status']} |")
    checks = result["acceptance"]
    def group_status(group):
        return "PASS" if all(check["status"] == "PASS" for check in checks.values() if check["group"] == group) else "CHƯA ĐẠT"

    order = metrics(result, "order_probe")
    temporal_cells = [order["per_class"][label]["recall"] for label in ("supported", "contradicted")]
    temporal_counts = ", ".join(f"{c['numerator']}/{c['denominator']}" for c in temporal_cells)
    semantic_status = "PASS" if all(checks[k]["status"] == "PASS" for k in checks
                                    if k.startswith("semantic_hard_")) else "CHƯA ĐẠT"
    historical_status = "PASS" if all(checks[f"{cohort}_{metric}"]["status"] == "PASS"
                                      for cohort, metric, _, _ in HISTORY) else "CHƯA ĐẠT"
    smoke_status = checks["actual_offline_smoke"]["status"]
    rows.extend(("", "## L. Giới hạn còn lại", "",
                 "- Kỹ thuật: xem từng dòng không PASS trong acceptance matrix và limitation register.",
                 "- Khoa học: gold, lineage độc lập và natural C/I không thể xác lập bằng các cohort hồi cứu hiện có.",
                 "- Vận hành: TLS/RBAC, tải và RAM toàn host cần kiểm chứng live dưới quyền riêng.",
                 "", "## M. Quyết định", "",
                 "1. Toàn bộ bottleneck đã xử lý: không đánh dấu là hoàn tất nếu còn FAIL/NOT ESTABLISHED ở trên.",
                 f"2. Frozen model gates: {group_status('frozen-model')}.",
                 f"3. Hybrid vượt matched ML-only: F1 {checks['hybrid_vs_matched_ml_full_class_macro_f1']['status']}; "
                 f"ba mục tiêu H1 mô tả {group_status('descriptive-h1')}.",
                 f"4. Useful ML vượt đối chứng deterministic mạnh: {group_status('useful-ml')}.",
                 f"5. Temporal order probe (S, C): {temporal_counts}; không suy diễn causality.",
                 f"6. Semantic-hard: {semantic_status}.",
                 f"7. Historical thresholds: {historical_status}.",
                 "8. Dataset giữ nguyên: có; không mở rộng hoặc đổi nhãn.",
                 f"9. RQ2: {group_status('rq2')}.",
                 f"10. Security/full regression: {checks['security']['status']}/{checks['full']['status']}.",
                 f"11. Actual offline smoke: {smoke_status}.",
                 f"12. Đủ cơ sở đề xuất thay D03+R2: {'có, chỉ proposal' if result['pre_homelab_disposition'].endswith('_ACCEPTANCE_MET') else 'không'}.",
                 f"13. Pre-homelab: {result['pre_homelab_disposition']}.",
                 "14. Technical limitations chưa giải quyết: xem từng gate không PASS và register.",
                 "15. Cần independent data/review: generalization, independent gold, natural C/I.",
                 "16. Cần live validation riêng: xác thực/TLS/RBAC, tải và RSS toàn host, dữ liệu operational thật.", "",
                 "Mọi gate FAIL hoặc NOT ESTABLISHED vẫn mở. Không dùng lỗi hồi cứu để tinh chỉnh cohort đã chấm. "
                 "Chất lượng natural C/I, gold và lineage độc lập cần dữ liệu hoặc reviewer độc lập; "
                 "TLS/RBAC, tải thật và RSS toàn host cần kiểm chứng live được cấp quyền riêng.", "",
                 "Nếu tiếp tục trong phạm vi hiện tại: viết fixture mới từ thư viện claim/evidence do nhóm tác giả tự soạn "
                 "để tái hiện cơ chế chưa giải quyết; chạy python -B -m unittest test_course_scoped_proof_v2 "
                 "test_course_prehomelab_tools_v1 -v và evaluator probe vào một thư mục private mới. "
                 "Không rerun để chọn model trên challenge hoặc thay các báo cáo đã seal.",
                 "",
                 f"[Biểu đồ]({figure}) · [Aggregate](../experiments/course-comprehensive-prehomelab-remediation-results-v1.json)"))
    with path.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(rows) + "\n")


def figure(path, result, previous):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pops = result["retrospective"]["populations"]
    challenge = pops["challenge"]
    fig, axes = plt.subplots(4, 4, figsize=(20, 15), layout="constrained")
    fig.suptitle("EGIS-SOC | Retrospective engineering (NOT_GOLD)", fontsize=17)

    def bars(axis, labels, values, title, rate=False):
        observed = [(label, metric) for label, metric in zip(labels, values, strict=True) if metric is not None]
        axis.bar([p[0] for p in observed], [p[1] for p in observed], color="#427d82")
        axis.set_title(title)
        axis.tick_params(axis="x", labelrotation=20)
        axis.set_axisbelow(True)
        axis.grid(axis="y", alpha=.17)
        if rate:
            axis.set_ylim(0, 1)
        for index, (_, number) in enumerate(observed):
            if number == 0:
                axis.annotate("0", (index, 0), textcoords="offset points", xytext=(0, 3), ha="center")

    def confusion(axis, arm, title):
        score = metrics(result, "challenge", arm)
        matrix = score["confusion_matrix"]
        maximum = max(max(row) for row in matrix)
        axis.imshow(matrix, cmap="Blues", vmin=0, vmax=maximum)
        names = {"supported": "S", "contradicted": "C", "insufficient": "I", "FAILED": "Failed"}
        axis.set(xticks=range(len(score["prediction_columns"])), yticks=range(len(score["class_order"])),
                 xticklabels=[names[label] for label in score["prediction_columns"]],
                 yticklabels=[names[label] for label in score["class_order"]],
                 title=title, xlabel="Prediction", ylabel="Reference")
        for row, cells in enumerate(matrix):
            for col, count in enumerate(cells):
                axis.text(col, row, str(count), ha="center", va="center",
                          color="white" if count > maximum / 2 else "#173247")

    f1 = "full_class_macro_f1"
    prior = previous["populations"]["challenge"]["metrics"]["V3"][f1]
    legacy = previous["previous_rq1"]["source-gate-audit"]["scores"]["source_gate_without_model"][f1]
    compat = result["compatibility_attempt"]["population_comparisons"]["challenge"]["metrics"]["V3"][f1]
    bars(axes[0, 0], ["Legacy gate", "Proof-first", "ML-only", "Hybrid v2", "Compat v3"],
         [legacy, prior, *(metrics(result, "challenge", arm)[f1] for arm in ("V2", "V3")), compat],
         "Challenge macro-F1", True)
    confusion(axes[0, 1], "V3", "Hybrid confusion")
    confusion(axes[0, 3], "V2", "Matched ML-only confusion")
    confusion(axes[1, 3], "strong-rules", "Matched scoped rules confusion")
    paths = challenge["parser_paths"]
    bars(axes[0, 2], list(paths), list(paths.values()), "Parser coverage paths")
    bars(axes[1, 0], ["Strong rules", "Anchor only", "Legacy"],
         [x["net_correct"] for x in challenge["attribution"].values()], "Net correct vs controls")
    bars(axes[1, 1], ["Semantic S", "Semantic C", "Order S", "Order C"],
         [value(metrics(result, scope), f"{label}_recall") for scope in ("semantic_hard", "order_probe")
          for label in ("supported", "contradicted")], "Semantic-hard & temporal recall", True)
    bars(axes[1, 2], ["Weak-150", "Natural-36", "Natural-18", "Natural-48"],
         [value(metrics(result, name), "supported_recall") for name in
          ("weak150", "natural36", "natural18", "new_natural")], "Historical supported recall", True)
    rq2 = result["retrospective"]["rq2"]
    bars(axes[2, 0], ["Latest CFR", "Older CFR", "Latest CSA", "Older CSA"],
         [rq2[scope]["totals"]["s1-S3-novel4"][key] for key in ("cfr", "csa") for scope, _ in FORKS],
         "Exact S2/S3 forks", True)
    smoke = result["smoke"]
    bars(axes[2, 1], ["Retrospective", "Offline smoke"],
         [result["retrospective"]["memory"]["peak_combined_rss_bytes"] / 2**30,
          smoke["memory"]["peak_combined_rss_bytes"] / 2**30 if smoke else None], "Sampled peak RSS (GiB)")
    bars(axes[2, 2], list(result["status_counts"]), list(result["status_counts"].values()), "Acceptance gates")
    retrieval = result["retrieval"]["paired_witness_coverage"]
    bars(axes[2, 3], ["RET5", "Repeat-aware"],
         [retrieval[key]["complete_citation_sets"] for key in ("RET5:20:10000", "anchors_plus_repeats:20:10000")],
         "Development complete citations / 168")
    candidates = result["development"]["candidates"]
    bars(axes[3, 0], [name.removeprefix("pretrained-") for name in candidates],
         [candidate["after"]["metrics"]["V2"][f1] for candidate in candidates.values()],
         "Development models: matched V2 F1", True)
    bars(axes[3, 1], ["Proof S/C", "ML eligible", "ML applied", "S/C abstentions"],
         [metrics(result, "challenge", "strong-rules")["decisive_n"], challenge["unresolved"]["eligible"],
          challenge["review_routing"].get("semantic_hypothesis", 0), challenge["excessive_abstentions"]],
         "Proof coverage and semantic fallback")
    losses = result["adaptation"]["loss_curve"]
    axes[3, 2].plot([row["step"] for row in losses], [row["loss"] for row in losses],
                    marker="o", color="#427d82")
    axes[3, 2].set(title="Adaptation training loss", xlabel="Optimizer step")
    profile = result["runtime_profile"]["measurements"]
    bars(axes[3, 3], ["Batch 1", "Batch 4"],
         [median(row["forwards_per_second"] for row in profile if row["batch"] == n and row["iteration"] > 1)
          for n in (1, 4)], "Warm NLI forwards / second")
    with path.open("xb") as stream:
        fig.savefig(stream, format="png", dpi=140)
    plt.close(fig)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sprint", required=True, type=Path)
    parser.add_argument("--aggregate", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--figure", required=True, type=Path)
    args = parser.parse_args()
    if not args.sprint.resolve().is_relative_to(BASE.resolve()):
        parser.error("sprint receipts must remain private")
    if any(path.exists() for path in (args.aggregate, args.report, args.figure)):
        raise FileExistsError("never_overwrite_course_deliverables")
    previous = read(pinned(PREVIOUS, PREVIOUS_PIN))
    result = collect(args.sprint)
    history = previous["previous_rq1"]
    result["comparison_challenge_baselines"] = {
        "historical_strong_source_gate": history["source-gate-audit"]["scores"]["source_gate_without_model"],
        "previous_bound_semantic_v3": history["challenge"]["V3"],
        "failed_proof_first_v1": previous["populations"]["challenge"]["metrics"]["V3"],
    }
    result["pins"]["acceptance_controller"] = sha(Path(__file__))
    figure(args.figure, result, previous)
    report(args.report, result, previous, "./figures/" + args.figure.name)
    result["deliverable_sha256"] = {
        args.report.as_posix(): sha(args.report), args.figure.as_posix(): sha(args.figure),
    }
    write_new(args.aggregate, result)
    if result["pre_homelab_disposition"] == "PRE_HOMELAB_ENGINEERING_ACCEPTANCE_MET":
        proposal = args.aggregate.with_name("course-comprehensive-prehomelab-candidate-lock-proposal-v1.json")
        write_new(proposal, {"status": "PROPOSED_NOT_ACTIVE", "selection_sha256": result["pins"]["selection"],
                             "candidate": result["selected"], "acceptance_sha256": sha(args.aggregate),
                             "unchanged_active_lock_sha256": LOCK_PIN, "activation_default": "disabled",
                             "review_only": True})
    print(result["model_disposition"], result["pre_homelab_disposition"], result["status_counts"])


if __name__ == "__main__":
    main()

