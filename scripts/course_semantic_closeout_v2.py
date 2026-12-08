"""Close the sealed course-semantic sprint without rerunning any inference."""
from argparse import ArgumentParser
from pathlib import Path
import operator

from course_opt_generate_v1 import BASE, checked_lock
from course_opt_score_v1 import load_generation, repair_reference
from course_semantic_bench_v1 import CANDIDATE
from course_semantic_evaluate_v1 import OLD_GEN, OLD_GEN_PIN, load_new
from course_socbed_v1 import pinned, read, sha
from operational_readiness import file_pins, private_folder, write_new

START = BASE / "course-semantic-start-v1-20261207-01"
CHECKPOINT_PIN = "6717c4c3be49c18770bf7e4a0d3479f9edf2c803e66c4438c75ef9643a6b70f2"
EVAL_PIN = "0820a34f5b818f680deb716c7416116920c4742d8a0ee44abda8c6d85c76843c"
OPER_PIN = "0a7435741b35cd9b169263c36f57c678c1ca5fb8edba1e99c5d7fbfbabed8ca7"
ROLLBACK = Path("experiments/course-natural-homelab-lock-v2.json")
EXPECTED_R1 = {"challenge": 168, "order_probe": 32, "new_natural": 48, "natural18": 18,
               "controlled200": 200, "draft20": 20, "natural36": 36, "weak150": 150}


def verify_manifest(path, expected=None):
    if expected is not None:
        pinned(path, expected)
    body = read(path)
    for filename, checksum in body["files_sha256"].items():
        member = (path.parent / filename).resolve()
        if not member.is_relative_to(path.parent.resolve()):
            raise PermissionError("manifest_member_outside_custody_scope")
        pinned(member, checksum)
    return body


def verify_reports(directory, inputs):
    by_stem = {receipt["stem"]: snapshot for receipt, snapshot, _ in inputs if receipt["arm"] == "s1"}
    forks = read(directory / "s2-forks.json")
    repairs = read(directory / "repair-traces.json")
    mismatches, unsupported_repairs, accepted_repairs, checked_citations = 0, 0, 0, 0
    technical = 0
    if forks.keys() != by_stem.keys():
        raise ValueError("incomplete_rq2_fork_roster")
    for stem, record in forks.items():
        snapshot = by_stem[stem]
        s2 = read(pinned(directory / f"{stem}-s2.json", record["s2_sha256"]))
        s3 = read(directory / f"{stem}-s3-novel4.json")
        if s3[:len(s2)] != s2 or len(record["plans"]["novel4"]) > 4:
            raise ValueError("matched_s2_prefix_or_repair_cap_changed")
        events = {event["evidence_id"]: event for event in snapshot["events"]}
        checked_citations += sum(len(row["citation_ids"]) for row in s3)
        mismatches += sum(not row["citation_ids"] or not set(row["citation_ids"]) <= events.keys() for row in s3)
        technical += sum(not repairs[cid]["outcome"]["semantic"]["model_called"]
                         for cid in record["plans"]["novel4"])
        for row in s3[len(s2):]:
            repair = repairs[row["claim_id"]]
            eid = repair["fact"]["key"][0]
            accepted_repairs += 1
            if not repair_reference(row, events[eid], repair["fact"]["key"]):
                unsupported_repairs += 1
    return {"exact_forks": len(forks), "citation_members_checked": checked_citations,
            "scope_mismatches": mismatches, "accepted_repairs": accepted_repairs,
            "unsupported_repairs": unsupported_repairs, "repair_model_unavailable": technical,
            "independent_source_check": "exact final repair sentence to cited event fields; not verifier verdict",
            "reference_limitation": "shared record semantics and field inventory, not independent human gold"}


OPERATORS = {">=": operator.ge, "<=": operator.le, "<": operator.lt, "=": operator.eq}


def gate(actual, relation, target, scope):
    status = "NOT_ESTABLISHED" if actual is None else (
        "PASS" if OPERATORS[relation](actual, target) else "FAIL")
    return dict(actual=actual, comparison=relation, target=target, scope=scope, status=status)


def recall(metrics, label):
    return metrics["per_class"][label]["recall"]["value"]


def close(result, thresholds, audit, security, historical):
    populations = result["populations"]
    challenge = populations["challenge"]["metrics"]["V3"]
    weak = populations["weak150"]["metrics"]["V3"]
    natural36 = populations["natural36"]["metrics"]["V3"]
    natural18 = populations["natural18"]["metrics"]["V3"]
    natural = populations["new_natural"]["metrics"]["V3"]
    rq2 = result["rq2"]["rq2_new"]["s1-S3-novel4"]
    g = dict()
    for key, value, thresh, op in (
        ("accuracy", challenge["accuracy"], "accuracy_min", ">="),
        ("macro_f1", challenge["full_class_macro_f1"], "macro_f1_min", ">="),
        ("s_precision", challenge["per_class"]["supported"]["precision"]["value"], "s_precision_min", ">="),
        ("s_recall", recall(challenge, "supported"), "s_recall_min", ">="),
        ("c_recall", recall(challenge, "contradicted"), "c_recall_min", ">="),
        ("i_recall", recall(challenge, "insufficient"), "i_recall_min", ">="),
        ("fsr", challenge["false_support"]["value"], "fsr_max_exclusive", "<"),
    ):
        g[key] = gate(value, op, thresholds[thresh], "Locked challenge 168, exposed SOCBED lineage")
    for key, actual, previous, limit, scope in (
        ("weak150_recall", recall(weak, "supported"), historical["weak_recall"], "weak150_recall_max_loss_pp", "Weak-150"),
        ("weak150_f1", weak["full_class_macro_f1"], historical["weak_f1"], "weak150_f1_max_loss_pp", "Weak-150"),
        ("natural36_recall", recall(natural36, "supported"), historical["natural36_recall"],
         "natural36_s_recall_max_loss_pp", "Natural-36"),
        ("natural18_recall", recall(natural18, "supported"), 1.0, "natural18_s_recall_max_loss_pp", "Natural-18"),
    ):
        # Freeze expresses the published baselines rounded to the documented
        # precision and a permitted loss in percentage points.
        minimum = round(previous - thresholds[limit] / 100, 3)
        g[key] = gate(actual, ">=", minimum, scope)
    g["natural36_fsr"] = gate(natural36["false_support"]["value"], "<",
                             thresholds["natural36_fsr_max_exclusive"], "Natural-36")
    for key, thresh, op in (("cfr", "rq2_cfr_min", ">="), ("ucr", "rq2_ucr_max_exclusive", "<"),
                            ("csa", "rq2_csa_min", ">="), ("citation_validity", "rq2_citation_validity", "=")):
        g[f"rq2_{key}"] = gate(rq2[key]["value"], op, thresholds[thresh], "New matched S3")
    g["technical_failures"] = gate(security["technical_failures"], "=", thresholds["technical_failures"],
                                   "Sealed inference, Qwen and matched repairs; opt-in fixture")
    g["scope_violations"] = gate(security["scope_violations"], "=", thresholds["scope_violations"],
                                 "Exact scoped membership for reports; authenticated offline fixture")
    g["operational_smoke"] = gate(security["operational_smoke_pass"], "=", True, "Synthetic transport, real models")
    utility = audit["challenge"]["model_filter_changes_vs_gate_alone"]
    g["useful_ml_beyond_source_gate"] = gate(utility["net_correct"], ">=", 1, "Locked challenge attribution")
    acceptance = ("COURSE_PROJECT_MODEL_ACCEPTED" if all(row["status"] == "PASS" for row in g.values())
                  else "MODEL_QUALITY_TARGET_NOT_MET")
    return {"status": acceptance, "gates": g, "frozen_thresholds": thresholds,
            "undefined": {"natural_s1_fsr": natural["false_support"]["value"],
                          "natural_s1_macro_f1": natural["full_class_macro_f1"],
                          "pds_cfr": None, "d03_composite_ucr_csa": None},
            "rq1_execution": "COMPLETE", "rq1_overall_hypothesis": "NOT_SUPPORTED_V3_BELOW_V2_MACRO_F1",
            "rq1_safety_tradeoff": "LOWER_FALSE_SUPPORT_WITH_LOWER_C_RECALL",
            "rq2_execution": "COMPLETE", "rq2_hypothesis": "SUPPORTED_DESCRIPTIVELY_ONLY_NOT_STATISTICAL_NI",
            "readiness": "READY_FOR_AUTHORIZED_HOMELAB_INTEGRATION_D03_REVIEW_ONLY",
            "experimental_worker": "PASS_LOCAL_FIXTURE_NOT_PROMOTED",
            "retained_pilot": "D03+R2 PROVISIONAL_REVIEW_ONLY_MODEL_ACCEPTED; disabled by default",
            "d03_composite": "NOT_PROMOTED_NO_PROOF_ELIGIBLE_CLAIMS_ON_MATCHED_REPLAY",
            "automatic_admission": False, "live_homelab": "NOT_RUN", "rq3": "DEFERRED / NOT RUN",
            "limitations": ["No independent test lineage", "AI-assisted NOT_GOLD references",
                            "No natural S1 C/I denominator", "Bounded authored challenge, not universal coverage"]}


def run(args):
    checkpoint = read(pinned(START / "phase-checkpoint-02.json", CHECKPOINT_PIN))
    initial = read(pinned(START / "checkpoint.json", "f84d7d241a1cdff9281602c224e4869e32cecd960716a5e14030357e286d36a3"))
    for item in checkpoint["artifacts"].values():
        target = pinned(Path(item["path"]), item["sha256"])
        if target.name == "manifest.json":
            verify_manifest(target)
    pinned(ROLLBACK, initial["rollback_lock_sha256"])
    baseline = checked_lock()
    for item, checksum in baseline["snapshots"].items():
        pinned(Path(item), checksum)
    for item in baseline["datasets"].values():
        record = pinned(BASE / item["path"], item["sha256"])
        if "files_sha256" in read(record):
            verify_manifest(record)

    e = BASE / "course-semantic-evaluation-v1-20261207-01"
    verify_manifest(e / "manifest.json", EVAL_PIN)
    ev = read(e / "rq1-evaluation-manifest.json")
    if ev["selection_sha256"] != checkpoint["artifacts"]["selected_policy"]["sha256"]:
        raise ValueError("selection_continuity_failure")
    pinned(Path("scripts/course_semantic_evaluate_v1.py"), ev["runner_sha256"])
    choice = read(Path(checkpoint["artifacts"]["selected_policy"]["path"]))
    pinned(CANDIDATE, choice["candidate_source_sha256"])
    pinned(Path("scripts/course_semantic_bench_v1.py"), choice["benchmark_sha256"])
    evaluation = read(e / "course-semantic-evaluation-results.json")
    result = read(args.source)
    for key in ("dataset", "generation", "selection", "evaluation"):
        pin = EVAL_PIN if key == "evaluation" else checkpoint["artifacts"][
            {"dataset": "dataset_manifest", "generation": "generation_manifest", "selection": "selected_policy"}[key]]["sha256"]
        if result["source_artifact_sha256"][key] != pin:
            raise ValueError("v1_aggregate_root_drift")
    if any(result["populations"][key] != value for key, value in evaluation["populations"].items() if "metrics" in value):
        raise ValueError("v1_aggregate_prediction_metrics_drift")
    for scope, count in EXPECTED_R1.items():
        rows = read(e / f"{scope}-predictions.json")
        if len(rows) != count or result["populations"][scope]["metrics"]["V3"]["n"] != count:
            raise ValueError("rq1_population_roster_drift")

    audit_path = BASE / "course-semantic-gate-audit-v1-20261207-01"
    verify_manifest(audit_path / "manifest.json")
    audit = read(audit_path / "gate-only-ablation.json")
    if audit["evaluation_sha256"] != EVAL_PIN or audit["dataset_sha256"] != ev["dataset_sha256"]:
        raise ValueError("post_lock_ablation_scope_changed")
    for slice_ in ("challenge", "natural"):
        delta = audit[slice_]["model_filter_changes_vs_gate_alone"]
        delta["wrong_to_different_wrong"] = delta["changed"] - delta["helpful"] - delta["harmful"]

    op = BASE / "course-semantic-operational-v1-20261207-01"
    receipt = verify_manifest(op / "selected-semantic-runtime-receipt.json", OPER_PIN)
    verify_manifest(op / "manifest.json")
    ops_metrics = read(op / "receipt.json")
    report = read(op / "analyst-report.json")
    qa = BASE / "course-semantic-verification-v1-20261207-01"
    exits = {step: int((qa/f"{step}.exit.txt").read_text().strip()) for step in ("focused", "full", "operational")}
    fixture = (receipt["operational_shell_smoke"] == ops_metrics["api_auth_scope_stop"]
               == ops_metrics["streamlit_apptest"] == "PASS" and receipt["actual_semantic_forwards"] > 0
               and receipt["semantic_policy_sha256"] == report["semantic_policy_sha256"] == ev["selection_sha256"]
               and ops_metrics["generation"]["model_called"] and not report["automatic_admission"]
               and not report["confirmed_incident_outcomes"] and exits["operational"] == 0)
    new = list(load_new(BASE / "course-semantic-generation-v1-20261207-01", ev["natural_generation_sha256"]))
    old = list(load_generation(OLD_GEN, OLD_GEN_PIN))
    rq2_integrity = {name: verify_reports(e/name, inputs)
                     for name, inputs in (("rq2-new", new), ("rq2-historical", old), ("rq2-d03-composite", old))}
    tech = sum(result["populations"][k]["metrics"]["V3"]["failed_predictions"] for k in EXPECTED_R1)
    tech += sum(r["status"] != "PARSED" for r, _, _ in new)
    tech += sum(r["repair_model_unavailable"] for r in rq2_integrity.values()) + int(not fixture)
    security = {"scope_violations": sum(r["scope_mismatches"] for r in rq2_integrity.values()),
                "technical_failures": tech, "operational_smoke_pass": fixture, "historical_native_exits": exits,
                "verified_rq2": rq2_integrity,
                "scope_evidence": "All admitted citation memberships and exact S2 forks checked; fixture auth/foreign scope/STOP receipt verified"}
    accepted = close(result, initial["acceptance"], audit, security,
                     {"weak_recall": .88, "weak_f1": .947, "natural36_recall": .857})
    result.update(schema_version=2, scope_and_execution_audit=security, source_gate_only_ablation=audit,
                  final_disposition=accepted, correction={"kind": "AGGREGATION_ONLY_NO_REINFERENCE_OR_TUNING",
                      "v1_aggregate_sha256": sha(args.source), "checkpoint_sha256": CHECKPOINT_PIN,
                      "input_evaluation_sha256": EVAL_PIN, "runtime_receipt_sha256": OPER_PIN,
                      "closeout_code_sha256": sha(Path(__file__))})
    out = private_folder(args.receipt)
    write_new(args.output, result)
    write_new(out / "model-acceptance-report.json", accepted)
    write_new(out / "selected-pipeline-config.json", {
        "active_default_enabled": False, "selected_deployment": "retained existing D03+R2 review-only",
        "unchanged_deployment_lock": ROLLBACK.as_posix(), "rollback_sha256": initial["rollback_lock_sha256"],
        "experimental_fixture_policy_sha256": ev["selection_sha256"], "experimental_promoted": False,
        "source_config_not_changed": True, "exact_experimental_runtime_receipt_sha256": OPER_PIN,
        "live_homelab": "NOT_RUN", "owner_prerequisites": ["authorized endpoint", "trusted TLS CA",
         "restricted read-only role/token", "exact already-triaged incident/tenant/host/index/source/time scope"],
        "transport_limits": {"seconds": 15, "events": 50, "maximum_bytes": 1_000_000, "window_minutes": 15},
    })
    write_new(out / "scope-execution-audit.json", security)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out),
                                     "aggregate_v2_sha256": sha(args.output)})
    print(accepted["status"], "failed gates", [k for k, v in accepted["gates"].items() if v["status"] == "FAIL"])
    print("verified scopes", rq2_integrity, "technical failures", tech)
    print("v2 aggregate", sha(args.output), "acceptance manifest", sha(out / "manifest.json"))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for arg in ("source", "output", "receipt"):
        cli.add_argument("--" + arg, required=True, type=Path)
    run(cli.parse_args())
