"""Recount pinned diagnostic observations without giving them acceptance credit."""
from argparse import ArgumentParser
from collections import Counter
from math import log
from pathlib import Path
import re

from course_integrated_hybrid_diagnostic_v1 import ELIGIBILITY, INTEGRATED, summarize
from course_selection_source_inventory_v1 import audit as audit_inventory
from course_evidence_grounding_v2 import LOCK, LOCK_PIN, model_digest
from course_semantic_bench_v1 import metrics_for
from course_semantic_first_v1 import transition
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_evidence_grounding_v2 import REFUTE, SUPPORT
from egis_soc.course_semantic_first_v1 import C, I, S, combined_label, nli_label
from egis_soc.operational_runtime import ROOT
from operational_readiness import write_new

SOFTWARE = ("focused", "full", "security")
ACCEPTANCE_PENDING = "NOT RUN: no eligible grouped selection and no selected/frozen candidate"


def software_receipts(home):
    results = {}
    for name in SOFTWARE:
        log_path = home / f"{name}-01.log"
        exit_path = home / f"{name}-01.exit"
        log_text = log_path.read_text(encoding="utf-16") if log_path.read_bytes().startswith(
            (b"\xff\xfe", b"\xfe\xff")) else log_path.read_text(encoding="utf-8-sig")
        code = int(exit_path.read_text(encoding="utf-8-sig").strip())
        match = re.search(r"Ran (\d+) tests? in ", log_text)
        if not match:
            raise ValueError(f"missing_test_summary:{name}")
        results[name] = {"exit_code": code, "count": int(match[1]), "sha256": sha(log_path),
                         "status": "PASS" if code == 0 and re.search(r"^OK\s*$", log_text, re.M) else "FAIL"}
    return results


def reliability(rows, refs, view):
    """Uncalibrated finite-cohort reliability, never a fit or selection result."""
    bins = [[] for _ in range(10)]
    likelihood, brier, correct = [], [], 0
    for key, row in rows.items():
        receipt = row["score_receipts"].get(view)
        if not receipt or receipt["scores"] is None:
            continue
        scores = receipt["scores"]
        answer = refs[key]["label"]
        predicted = max(scores, key=scores.get)
        confidence = scores[predicted]
        is_correct = predicted == answer
        correct += is_correct
        likelihood.append(-log(max(scores[answer], 1e-30)))
        brier.append(sum((scores[label] - (label == answer)) ** 2 for label in (S, C, I)))
        bins[min(int(confidence * 10), 9)].append((confidence, is_correct))
    n = len(likelihood)
    return {
        "n": n, "correct_argmax": correct, "nll": sum(likelihood) / n if n else None,
        "multiclass_brier": sum(brier) / n if n else None,
        "ece_10_bins": sum(abs(sum(c - a for c, a in group)) for group in bins) / n if n else None,
        "bins": [{"lo": i / 10, "hi": (i + 1) / 10, "n": len(group),
                  "confidence": sum(c for c, _ in group) / len(group),
                  "accuracy": sum(a for _, a in group) / len(group)}
                 for i, group in enumerate(bins) if group],
    }


def representation_analysis(rows, refs):
    """Compare source-local representations and a diagnostic-only counterfactual."""
    alternatives = {}
    for key, row in rows.items():
        scores = row["score_receipts"]
        whole = combined_label(scores["legacy"]["scores"], scores["graph"]["scores"])
        compact_vote = nli_label((scores["compact_local"] or {}).get("scores"), minimum=.80, margin=.20)
        compact_ml = compact_vote if whole == I and compact_vote in {S, C} else whole
        direction = row["arms"][INTEGRATED]
        states = {atom["state"] for atom in row["obligations"] if atom["witnesses"]}
        merged = direction
        if direction == I and len(row["obligations"]) > 1:
            # Do not expose an executable no-sufficiency policy as a verifier.
            merged = C if REFUTE in states else S if SUPPORT in states else I
        alternatives[key] = {"arms": {
            INTEGRATED: direction, "compact-hybrid": row["arms"]["integrated-compact-local"],
            "compact-matched-ml": compact_ml, "exact-rules": row["arms"]["exact-rules"],
            "ignore-unresolved-conjunct-counterfactual": merged,
        }}
    return {
        "status": "DESCRIPTIVE_ONLY_NO_REPRESENTATION_SELECTION",
        "metrics": metrics_for(alternatives, refs),
        "compact_vs_full_local": transition(alternatives, refs, INTEGRATED, "compact-hybrid"),
        "compact_vs_exact_rules": transition(alternatives, refs, "exact-rules", "compact-hybrid"),
        "compact_vs_matched_ml": transition(alternatives, refs, "compact-matched-ml", "compact-hybrid"),
        "without_completeness": transition(alternatives, refs, INTEGRATED, "ignore-unresolved-conjunct-counterfactual"),
    }


def closeout(home, inventory_path):
    pinned(LOCK, LOCK_PIN)
    inventory = read(inventory_path)
    if inventory != audit_inventory():
        raise ValueError("selection_inventory_recount_mismatch")
    diagnostic = home / "diagnostic-02"
    manifest_path = diagnostic / "manifest.json"
    manifest = read(manifest_path)["files_sha256"]
    for name, pin in manifest.items():
        if Path(name).name != name:
            raise ValueError("invalid_diagnostic_manifest_path")
        pinned(diagnostic / name, pin)
    seal = read(diagnostic / "prescore-seal.json")["files_sha256"]
    for name, pin in seal.items():
        if manifest.get(name) != pin:
            raise ValueError("prescore_seal_drift")
    design = read(diagnostic / "design.json")
    if (design["scope"] != ELIGIBILITY or design["model_lock_sha256"] != model_digest()
            or design["reference_sha256"] != manifest["references.json"]):
        raise ValueError("diagnostic_identity_drift")
    for name, pin in design["source_pins"].items():
        pinned(ROOT / name, pin)
    recorded = read(diagnostic / "results.json")
    rows = read(diagnostic / "predictions.json")
    refs = read(diagnostic / "references.json")
    if rows.keys() != refs.keys():
        raise ValueError("diagnostic_reference_roster_drift")
    recounted = {
        name: summarize({key: rows[key] for key in ids}, {key: refs[key] for key in ids})
        for name, ids in design["cohorts"].items()
    }
    if recorded["cohorts"] != recounted or recorded["overall_descriptive"] != summarize(rows, refs):
        raise ValueError("diagnostic_metric_recount_mismatch")
    reliability_report = {name: reliability(rows, refs, name)
                          for name in ("legacy", "graph", "local", "compact_local")}
    model_lock = ROOT / "experiments/phase4_v5_candidate_lock_20261203.json"
    modern = read(model_lock)["models"]["modernbert"]
    for name, pin in modern["file_sha256"].items():
        pinned(Path(modern["path"]) / name, pin)
    stage = recorded["overall_descriptive"]
    history_path = home / "historical-v2-recomputed.json"
    history = read(history_path)
    historical = history["acceptance"] | history["controlled200_additional"]
    if len(historical) != 59:
        raise ValueError("frozen_gate_roster_drift")
    matrix = {
        name: {"group": gate.get("group", "controlled-200"), "operator": gate["operator"],
               "target_historical_v2": gate["target"],
               "historical_v2": {"observed": gate["observed"], "status": gate["status"]},
               "integrated_v6": {"observed": None, "status": "NOT RUN", "reason": ACCEPTANCE_PENDING}}
        for name, gate in historical.items()
    }
    risk = {
        "scope": ELIGIBILITY,
        "eligible_directional_cases": sum(row["traces"][INTEGRATED]["directional"] for row in rows.values()),
        "known_local_direction_cases": stage["semantic_eligible"],
        "operational_eligibility_changes": stage["operational_eligibility_changes"],
        "technical_failures": stage["technical_failures"],
    }
    return {
        "schema": "egis-course-integrated-hybrid-final-results-v1",
        "gate_a": {"status": "FAIL", "disposition": inventory["status"], "path": inventory["decision"],
                   "fresh_groups": inventory["fresh_eligible_groups"], "inventory_sha256": sha(inventory_path)},
        "integrated_verifier": {"state": "DEVELOPMENT_ONLY", "source": design["version"],
                                "source_pins": design["source_pins"], "risk": risk},
        "selected_candidate": None, "frozen_candidate": None,
        "training": inventory["training"] | {"new_training": "NOT RUN", "rows_added": 0,
                                              "adaptation": "NOT RUN", "fitted_calibration": "NOT RUN"},
        "diagnostic_aggregate": recorded,
        "representation_analysis": representation_analysis(rows, refs),
        "diagnostic_reliability_descriptive": reliability_report,
        "model_receipt": {key: modern[key] for key in ("model_id", "revision", "context_cap", "file_sha256")},
        "diagnostic_reproducibility": {"status": "PASS", "scope": "source/receipt pins and exact score recount",
                                       "manifest_sha256": sha(manifest_path)},
        "historical_v2": {"recomputed_sha256": sha(history_path),
                          "counts": dict(Counter(gate["status"] for gate in historical.values())),
                          "challenge": history["retrospective"]["populations"]["challenge"],
                          "rq2": history["retrospective"]["rq2"]},
        "integrated_v6_acceptance_counts": {"PASS": 0, "FAIL": 0, "NOT RUN": len(matrix)},
        "acceptance_matrix_59": matrix,
        "software_checks": software_receipts(home),
        "integrated_v6_retrospective": "NOT RUN", "integrated_v6_rq2": "NOT RUN",
        "actual_selected_candidate_smoke": "NOT RUN", "actual_12_batch_runtime_profile": "NOT RUN",
        "model_disposition": "MODEL_QUALITY_TARGET_NOT_MET",
        "engineering_disposition": "PRE_HOMELAB_ENGINEERING_ACCEPTANCE_NOT_MET",
        "deployment": {"status": "LOCK_UNCHANGED_DISABLED_BY_DEFAULT", "sha256": LOCK_PIN,
                       "proposal": None, "live": "NOT RUN", "environment_b": "OUT OF SCOPE", "rq3": "NOT RUN"},
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_new(args.output, closeout(args.run, args.inventory))
