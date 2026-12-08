"""Create/check a public-safe exploratory package from saved synthetic outputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.development.w4_diagnostic import validate_fixture
from egis_soc.development_v2 import DevelopmentV2
from egis_soc.integrity import canonical_bytes
from egis_soc.w7.ablation import AblatedV3, run_ablation_suite
from w4_synthetic_matched import (
    ROOT as W4_ROOT, _ArchivedScoreReplay, _load_inputs,
    check as check_w4,
)
from w8_actual_demo import check as check_natural
from w8_offline_demo import check as check_w8
import w6_synthetic_profile as w6
import w7_synthetic_infra as w7


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "experiments/w8_engineering_package_v6"
SOURCE_DIRS = {
    "w4": W4_ROOT,
    "w6": ROOT / "experiments/w6_synthetic_engineering_v3",
    "w7": ROOT / "experiments/w7_00_synthetic_infra_v8",
    "w8": ROOT / "experiments/w8_02_synthetic_demo_v17",
    "natural": ROOT / "experiments/w8_natural_train_v1",
    "actual": ROOT / "experiments/w8_natural_actual_v1",
}
VERSION = "w8-engineering-package-1"


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _read(path: Path) -> bytes:
    if not path.is_file() or path.is_symlink():
        raise ValueError("engineering_source_missing_or_linked")
    return path.read_bytes()


def _verified_sources() -> tuple[dict, dict]:
    check_w4(SOURCE_DIRS["w4"])
    check_w8(SOURCE_DIRS["w8"])
    check_natural(SOURCE_DIRS["natural"])
    check_natural(SOURCE_DIRS["actual"])
    for name, module, fixture_names in (
        ("w6", w6, ("fixture_sha256",)),
        ("w7", w7, ("fixture_sha256", "adverse_fixture_sha256")),
    ):
        root = SOURCE_DIRS[name]
        if root.is_symlink() or {item.name for item in root.iterdir()} != {
                "manifest.json", "report.json"}:
            raise ValueError("engineering_source_file_set_drift")
        raw = _read(root / "manifest.json")
        manifest = json.loads(raw)
        canonical = canonical_bytes(manifest) if name == "w6" else w7._canonical(manifest)
        if (raw != canonical
                or manifest["report_sha256"] != _sha(_read(root / "report.json"))
                or manifest["code_sha256"] != {
                    item: _sha(_read(ROOT / item)) for item in module.CODE_FILES}
                or manifest["fixture_sha256"] != _sha(_read(module.FIXTURE))
                or ("adverse_fixture_sha256" in fixture_names
                    and manifest["adverse_fixture_sha256"]
                    != _sha(_read(module.ADVERSE)))):
            raise ValueError("engineering_source_manifest_drift")
    manifests = {name: _sha(_read(root / "manifest.json"))
                 for name, root in SOURCE_DIRS.items()}
    reports = {
        "w4": json.loads(_read(SOURCE_DIRS["w4"] / "result.json")),
        "w6": json.loads(_read(SOURCE_DIRS["w6"] / "report.json")),
        "w7": json.loads(_read(SOURCE_DIRS["w7"] / "report.json")),
        "w8_positive": json.loads(_read(SOURCE_DIRS["w8"] / "positive.json")),
        "w8_negative": json.loads(_read(SOURCE_DIRS["w8"] / "negative.json")),
        "natural": json.loads(_read(SOURCE_DIRS["natural"] / "report.json")),
        "natural_diagnostics": json.loads(_read(
            SOURCE_DIRS["natural"] / "diagnostics.json")),
        "actual": json.loads(_read(SOURCE_DIRS["actual"] / "report.json")),
        "actual_diagnostics": json.loads(_read(
            SOURCE_DIRS["actual"] / "diagnostics.json")),
    }
    return manifests, reports


def _ablation() -> dict:
    fixture, _, source, _, _ = _load_inputs()
    requests = tuple(request for request, _ in validate_fixture(fixture))
    cases = source["cases"]
    baseline = SyntheticV3Verifier(DevelopmentV2(_ArchivedScoreReplay(cases)))
    result = run_ablation_suite(
        requests, baseline,
        lambda kind: AblatedV3(
            DevelopmentV2(_ArchivedScoreReplay(cases)),
            kind=kind, policy=baseline.policy))
    if (not all(row["nli_identical"] for rows in result["variants"].values()
                for row in rows) or result["confirmatory_eligible"]):
        raise ValueError("engineering_ablation_parity_drift")
    return result


def _case(report: dict) -> dict:
    if report["gold_status"] != "NOT_GOLD":
        raise ValueError("engineering_case_gold_drift")
    evidence_ids = {item["evidence_id"] for item in report["evidence"]}
    final = report["final_claims"]
    if any(not item["citation_ids"]
           or not set(item["citation_ids"]) <= evidence_ids
           or item["prediction"] != "supported"
           for item in final):
        raise ValueError("engineering_final_citation_or_support_drift")
    return {
        "incident_id": report["incident_id"],
        "draft_candidates": len(report["draft_candidates"]),
        "draft_actions": dict(sorted(Counter(
            item["s2_action"] for item in report["draft_candidates"]).items())),
        "final_claims": len(final),
        "valid_final_citation_ids": sum(len(item["citation_ids"])
                                        for item in final),
        "omission_findings": dict(sorted(Counter(
            item["outcome"] for item in report["omission_findings"]).items())),
        "repair_results": dict(sorted(Counter(
            item["result"] for item in report["repair_history"]).items())),
        "warnings": list(report["warnings"]),
    }


def _evaluation(manifests: dict, reports: dict) -> dict:
    w4_eval = reports["w4"]["evaluation"]
    w6_report = reports["w6"]
    natural = reports["natural_diagnostics"]
    actual = reports["actual_diagnostics"]
    if (w4_eval["case_count"] != 10
            or w4_eval["confirmatory_eligible"]
            or w4_eval["gold_provenance"] != "SYNTHETIC_KNOWN_ANSWER"
            or natural["execution"] != "INJECTED_TEST_BACKENDS"
            or natural["authored_review_matches"] != 0
            or natural["deterministic_groundings"] != 1):
        raise ValueError("engineering_evaluation_scope_drift")
    if actual["execution"] != "ACTUAL_LOCAL_MODELS":
        raise ValueError("engineering_actual_model_binding_drift")
    pairs = {arm: {key: w4_eval["arms"][arm][key]
                   for key in ("by_class", "confusion_matrix", "macro_f1",
                               "review_count", "error_counts")}
             for arm in ("V2", "V3")}
    return {
        "version": VERSION, "scope": "SYNTHETIC_EXPLORATORY_NOT_GOLD",
        "confirmatory_eligible": False,
        "source_manifest_sha256": manifests,
        "pairs": {"population": "AUTHORED_SYNTHETIC_TRAIN_W4_05",
                  "count": w4_eval["case_count"], "arms": pairs,
                  "fsr_denominator_status": w4_eval["fsr_denominator_status"]},
        "ablation": _ablation(),
        "robustness": w6_report["robustness"],
        "profiling": {"workload": w6_report["profiling"]["workload_ref"],
                      "summary": w6_report["profiling"]["summary"],
                      "model_inference": "NOT_MEASURED"},
        "summaries": {name: _case(reports[name]) for name in
                      ("w8_positive", "w8_negative", "natural", "actual")},
        "natural_diagnostic": {
            "generated_claims": natural["generated_claims"],
            "deterministic_groundings": natural["deterministic_groundings"],
            "v2": natural["diagnostics"][0]["nli_only"],
            "v3": natural["diagnostics"][0]["hybrid"],
            "mode": natural["execution"]},
        "actual_diagnostic": {
            "generated_claims": actual["generated_claims"],
            "deterministic_groundings": actual["deterministic_groundings"],
            "v2": [item["nli_only"] for item in actual["diagnostics"]],
            "v0": [item["rule_only"] for item in actual["diagnostics"]],
            "v3": [item["hybrid"] for item in actual["diagnostics"]],
            "citation_ids": [item["citation_ids"] for item in actual["diagnostics"]],
            "mode": actual["execution"]},
        "not_scored": {
            "semantic_citation_accuracy": "NO_INDEPENDENT_CITATION_GOLD",
            "w8_cfr_ucr_csa": "NO_INDEPENDENT_CRITICAL_FACT_GOLD",
            "rq1_rq2_rq3": "METHOD_GOLD_ACCESS_AND_OOD_GATES_OPEN",
            "actual_model_general_quality": "ONE_SYNTHETIC_CASE_NO_INDEPENDENT_GOLD",
            "model_cost": "NO_TOKEN_PRICES_OR_MODEL_PROFILE"},
    }


def _markdown(result: dict) -> bytes:
    pairs = result["pairs"]["arms"]
    lines = ["# EGIS-SOC exploratory synthetic engineering results", "",
             "All pair labels are authored synthetic train answers; no independent gold",
             "or confirmatory RQ1–RQ3 result is claimed. W8 natural output uses injected",
             "fixed-logit/draft adapters. A separate actual Qwen/NLI train case is",
             "reported without a quality or research claim. D-032 is uncalibrated.", "",
             "| Arm | Supported F1 | Contradicted F1 | Insufficient F1 | Macro-F1 | Review |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for arm in ("V2", "V3"):
        row = pairs[arm]
        lines.append("| " + arm + " | " + " | ".join(
            format(row["by_class"][label]["f1"], ".3f") for label in
            ("supported", "contradicted", "insufficient")) +
            f" | {row['macro_f1']:.3f} | {row['review_count']}/{result['pairs']['count']} |")
    lines += ["", "Confusion matrices (rows = authored answer, columns = prediction):", ""]
    for arm in ("V2", "V3"):
        lines += [f"**{arm}**", "", "| Answer | Supported | Contradicted | Insufficient |",
                  "| --- | ---: | ---: | ---: |"]
        for label in ("supported", "contradicted", "insufficient"):
            counts = pairs[arm]["confusion_matrix"][label]
            lines.append(f"| {label} | {counts['supported']} | {counts['contradicted']} | {counts['insufficient']} |")
        lines.append("")
    lines += ["| Case | Drafts | Final | Valid final citation IDs | S2 actions | Repair |",
              "| --- | ---: | ---: | ---: | --- | --- |"]
    for name, row in result["summaries"].items():
        lines.append(f"| {name} | {row['draft_candidates']} | {row['final_claims']} | "
                     f"{row['valid_final_citation_ids']} | {row['draft_actions']} | "
                     f"{row['repair_results']} |")
    profile = result["profiling"]["summary"]
    actual = result["actual_diagnostic"]
    lines += ["", f"W6 synthetic stage-sum latency p50/p95: "
              f"{profile['overall_latency_p50_ns']}/{profile['overall_latency_p95_ns']} ns; "
              f"sampled peak process-tree RSS: {profile['peak_process_tree_rss_bytes']} bytes. "
              "These are non-model measurements, not real incident throughput.", "",
              "W6 R1–R6 transformations are archived; R5/R6 relabel remains "
              "HUMAN_REVIEW_REQUIRED. W7 secondary ablations replay the same pinned "
              "W4 V2 scores and input with unchanged policy; see evaluation.json for "
              "per-case variant predictions. They are exploratory only.", "",
              f"Actual local-model natural train case: {actual['generated_claims']} draft, "
              f"{result['summaries']['actual']['final_claims']} final; "
              f"V2={actual['v2']}, V0={actual['v0']}, V3={actual['v3']}. "
              "The generated wording omitted record ID and timestamp, so the "
              "closed grammar did not bind it; S2 abstained. No threshold changed.", "",
              "N/A: semantic citation accuracy and W8 CFR/UCR/CSA lack independent "
              "gold; a single actual-model train case cannot establish quality; "
              "RQ1–RQ3 require method, gold, held-out and B gates. Negative V3 "
              "Supported-to-Insufficient transitions are retained in the table.", ""]
    return ("\n".join(lines)).encode("utf-8")


def _expected() -> dict[str, bytes]:
    manifests, reports = _verified_sources()
    result = _evaluation(manifests, reports)
    files = {"evaluation.json": _json_bytes(result),
             "report.md": _markdown(result)}
    manifest = {"version": VERSION, "scope": result["scope"],
                "source_manifest_sha256": manifests,
                "source_code_sha256": _sha(_read(Path(__file__))),
                "file_sha256": {name: _sha(raw) for name, raw in files.items()},
                "research_evaluation": "NOT_RUN"}
    files["manifest.json"] = canonical_bytes(manifest)
    return files


def create(output: Path = OUTPUT) -> dict:
    output = Path(output)
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise FileExistsError("engineering_package_requires_new_directory")
    files = _expected()
    output.mkdir()
    for name, raw in files.items():
        with (output / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    return json.loads(files["manifest.json"])


def check(output: Path = OUTPUT) -> dict:
    output = Path(output)
    files = _expected()
    if (not output.is_dir() or output.is_symlink()
            or {item.name for item in output.iterdir()} != set(files)
            or any(item.is_symlink() or _read(item) != files[item.name]
                   for item in output.iterdir())):
        raise ValueError("engineering_package_drift")
    return json.loads(files["manifest.json"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = check(args.output) if args.check else create(args.output)
    print(json.dumps({"output": str(args.output), "check": args.check,
                      "scope": result["scope"], "status": "PASS"}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
