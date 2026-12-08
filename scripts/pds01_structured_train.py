"""Matched synthetic train diagnostic for versioned field grounding and NLI text."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path

from egis_soc.development.contract import VerifierInput
from egis_soc.development.fusion import FusionPolicy, SyntheticV3Verifier
from egis_soc.development_data import DevelopmentData
from egis_soc.development_v2 import (
    MODEL_ID, MODEL_REVISION, DevelopmentV2, NLIPair,
)
from egis_soc.development_benchmark import ClassificationCase, classification_metrics
from egis_soc.integrity import canonical_bytes
from egis_soc.pds01.structured_candidate import (
    CandidateFieldRules, CandidateVerbalizedV2, FieldProposition, VERSION,
)
from egis_soc.w8_actual import LocalOnlyNLIBackend


FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/pds01_structured_train_v1.json"
RUN_VERSION = "pds01-structured-matched-train-1"
SOURCE_FILES = (
    "scripts/pds01_structured_train.py",
    "src/egis_soc/pds01/structured_candidate.py",
    "src/egis_soc/pds01/development_runtime.py",
    "src/egis_soc/development_v2.py",
    "src/egis_soc/development/fusion.py",
    "src/egis_soc/development/rules.py",
    "src/egis_soc/development_benchmark.py",
)
LABELS = ("supported", "contradicted", "insufficient")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical_value(value):
    if isinstance(value, float):
        return format(value, ".17g")
    if isinstance(value, dict):
        return {key: _canonical_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_canonical_value(item) for item in value]
    return value


def _write_new(path: Path, value: object) -> None:
    raw = canonical_bytes(_canonical_value(value))
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def prepare() -> tuple[DevelopmentData, tuple, dict]:
    raw = FIXTURE.read_bytes()
    fixture = json.loads(raw)
    if (fixture.get("version") != "pds01-structured-authored-train-1"
            or fixture.get("classification") != "SYNTHETIC_TRAIN_NOT_GOLD"
            or len(fixture.get("cases", [])) != 18
            or Counter(item["expected"] for item in fixture["cases"])
            != Counter({"supported": 6, "contradicted": 6, "insufficient": 6})):
        raise ValueError("invalid_fixed_synthetic_train_population")
    events = tuple({
        **row, "incident_id": fixture["incident_id"],
        "tenant_id": fixture["tenant_id"],
        "source_ref": "synthetic:" + row["evidence_id"],
    } for row in fixture["events"])
    data = DevelopmentData(fixture["incident_id"], fixture["tenant_id"],
                           "train", "SYNTHETIC", "synthetic", None, events)
    requests = []
    propositions = {}
    for row in fixture["cases"]:
        proposition = FieldProposition(
            row["field"], row["value"], row["host"], row["event_code"],
            row["time_utc"], tuple(row["evidence_ids"]))
        pair = NLIPair(row["case_id"], data.incident_id, data.tenant_id,
                       proposition.text, proposition.evidence_ids)
        request = VerifierInput.from_synthetic_data(
            data, pair, citation_ids=proposition.evidence_ids)
        if CandidateFieldRules({pair.pair_id: proposition}).evaluate(
                request).prediction != row["expected"]:
            raise ValueError("synthetic_source_label_disagrees_with_rule")
        requests.append((request, row["expected"], row["family"]))
        propositions[pair.pair_id] = proposition
    return data, tuple(requests), propositions


def _summary(rows: list[dict], arm: str) -> dict:
    cases = tuple(ClassificationCase(row["case_id"], row["expected"],
                                     row[arm]["prediction"]) for row in rows)
    scored = classification_metrics(cases)
    matrix = scored["confusion_matrix"]
    false_supported = sum(matrix[label]["supported"] for label in LABELS
                          if label != "supported")
    non_supported = sum(sum(matrix[label].values()) for label in LABELS
                        if label != "supported")
    return {
        "macro_f1": scored["macro_f1"],
        "confusion_matrix": matrix,
        "by_class": scored["by_label"],
        "supported_precision": scored["by_label"]["supported"]["precision"],
        "supported_recall": scored["by_label"]["supported"]["recall"],
        "false_support_numerator": false_supported,
        "false_support_denominator": non_supported,
        "false_support_rate": false_supported / non_supported,
        "review_rate": sum(row[arm]["review_required"] for row in rows) / len(rows),
        "rule_applicability": (
            sum(row[arm].get("rule_applicable", False) for row in rows) / len(rows)
            if arm in {"baseline_v3", "candidate_v3"} else None),
        "truncated_count": sum(row[arm]["truncated"] for row in rows),
    }


def run() -> dict:
    _, requests, propositions = prepare()  # Labels fixed before model inference.
    if (os.environ.get("HF_HUB_OFFLINE") != "1"
            or os.environ.get("TRANSFORMERS_OFFLINE") != "1"):
        raise PermissionError("offline_nli_required")
    t = time.perf_counter_ns()
    backend = LocalOnlyNLIBackend()
    cold_ns = time.perf_counter_ns() - t
    policy = FusionPolicy()
    baseline = SyntheticV3Verifier(DevelopmentV2(backend), policy=policy)
    candidate = SyntheticV3Verifier(
        CandidateVerbalizedV2(backend, propositions),
        rules=CandidateFieldRules(propositions), policy=policy)
    rows = []
    for request, expected, family in requests:
        results = {}
        for name, verifier in (("baseline", baseline), ("candidate", candidate)):
            t = time.perf_counter_ns()
            v2, v3 = verifier.compare(request)
            elapsed = time.perf_counter_ns() - t
            results[name + "_v2"] = {
                "prediction": v2.prediction,
                "review_required": v2.review_required,
                "truncated": v2.truncated,
                "scores": {key: format(value, ".17g")
                           for key, value in v2.nli_scores.items()},
                "latency_ns": elapsed,
            }
            results[name + "_v3"] = {
                "prediction": v3.prediction,
                "review_required": v3.review_required,
                "truncated": v3.truncated,
                "decision_reason": v3.decision_reason,
                "rule_applicable": any(
                    trace.rule_id.endswith(":field")
                    and trace.outcome != "not_applicable"
                    for trace in v3.rule_trace),
                "latency_ns": elapsed,
            }
        rows.append({"case_id": request.pair.pair_id, "family": family,
                     "expected": expected, **results})
    arms = ("baseline_v2", "baseline_v3", "candidate_v2", "candidate_v3")
    return {
        "version": RUN_VERSION, "status": "SYNTHETIC_TRAIN_NOT_GOLD",
        "candidate_version": VERSION, "case_count": len(rows),
        "label_distribution": dict(Counter(row["expected"] for row in rows)),
        "nli_model_id": MODEL_ID, "nli_revision": MODEL_REVISION,
        "fusion_policy_sha256": policy.sha256,
        "baseline_premise": "W3_STRUCTURED_FIELD_SERIALIZATION",
        "candidate_premise": "SOURCE_EXACT_NATURAL_VERBALIZATION_V1",
        "candidate_rule": "CITATION_GROUNDED_FIELD_ASSERTION_V1",
        "same_claims_same_evidence": True,
        "cold_nli_load_ns": cold_ns, "arms": {
            arm: _summary(rows, arm) for arm in arms},
        "cases": rows,
        "confirmatory_eligible": False,
    }


def create(output: Path) -> dict:
    output = Path(output)
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise FileExistsError("structured_train_archive_exists_or_parent_missing")
    output.mkdir()
    try:
        result = run()
    except Exception as exc:
        result = {"version": RUN_VERSION, "status": "FAIL",
                  "failure_type": type(exc).__name__}
    _write_new(output / "result.json", result)
    workspace = Path(__file__).resolve().parents[1]
    manifest = {
        "version": RUN_VERSION, "status": result["status"],
        "fixture_sha256": _sha(FIXTURE),
        "source_sha256": {name: _sha(workspace / name) for name in SOURCE_FILES},
        "file_sha256": {"result.json": _sha(output / "result.json")},
    }
    _write_new(output / "manifest.json", manifest)
    return manifest


def check(output: Path) -> dict:
    output = Path(output)
    raw = (output / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    workspace = Path(__file__).resolve().parents[1]
    if (raw != canonical_bytes(manifest)
            or manifest.get("version") != RUN_VERSION
            or manifest.get("fixture_sha256") != _sha(FIXTURE)
            or manifest.get("source_sha256") != {
                name: _sha(workspace / name) for name in SOURCE_FILES}
            or manifest.get("file_sha256") != {
                "result.json": _sha(output / "result.json")}
            or {path.name for path in output.iterdir()} != {
                "manifest.json", "result.json"}
            or any(path.is_symlink() for path in output.iterdir())):
        raise ValueError("structured_train_archive_drift")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifest = check(args.output) if args.check else create(args.output)
    print(json.dumps({"status": manifest["status"], "check": args.check},
                     sort_keys=True))
    return 0 if manifest["status"] == "SYNTHETIC_TRAIN_NOT_GOLD" else 2


if __name__ == "__main__":
    raise SystemExit(main())
