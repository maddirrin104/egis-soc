"""Create/check private D-035 PDS-01 retrieval and V0–V3 diagnostics."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import threading
import time
from collections import Counter
from pathlib import Path

from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.development_v1 import DevelopmentPair
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION, NLIPair
from egis_soc.integrity import canonical_bytes
from egis_soc.pds01.accepted_development import (
    ACCEPTANCE_SHA256, ACCEPTED_FILE_HASHES,
    load_accepted_development_events, load_reviewed_development_rows,
    select_accepted_evidence,
)
from egis_soc.pds01.development_runtime import (
    AcceptedDevelopmentRetriever as DevelopmentRetriever,
    AcceptedDevelopmentV1 as DevelopmentV1,
    AcceptedDevelopmentV2 as DevelopmentV2,
    AcceptedVerifierInput as VerifierInput,
)
from egis_soc.w8_actual import LocalOnlyNLIBackend
from egis_soc.w6_profiling import _tree_rss


VERSION = "pds01-development-diagnostic-2"
LABELS = ("supported", "contradicted", "insufficient")
SOURCE_FILES = (
    "scripts/pds01_development_experiment.py",
    "src/egis_soc/pds01/accepted_development.py",
    "src/egis_soc/development_data.py",
    "src/egis_soc/development_retrieval.py",
    "src/egis_soc/development/contract.py",
    "src/egis_soc/development/rules.py",
    "src/egis_soc/development/fusion.py",
    "src/egis_soc/development_v1.py",
    "src/egis_soc/development_v2.py",
    "src/egis_soc/pds01/development_runtime.py",
)
NLI_WEIGHT_SHA256 = "9df3eb5d37118f952f4ba4fb46fde6889e3a9ccedeee0bad09b0110fc64c5c29"


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical_metric_value(value: object) -> object:
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("nonfinite_development_metric")
        return format(value, ".17g")
    if isinstance(value, dict):
        return {key: _canonical_metric_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_canonical_metric_value(item) for item in value]
    return value


def _write_new(path: Path, value: object) -> None:
    raw = canonical_bytes(_canonical_metric_value(value))
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _percentile(values: list[int], fraction: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * fraction + 0.999999))]


def _metrics(rows: list[dict], arm: str) -> dict:
    matrix = {actual: {predicted: 0 for predicted in LABELS} for actual in LABELS}
    for row in rows:
        matrix[row["label"]][row["arms"][arm]["prediction"]] += 1
    by_class = {}
    for label in LABELS:
        tp = matrix[label][label]
        predicted = sum(matrix[actual][label] for actual in LABELS)
        actual = sum(matrix[label].values())
        precision = tp / predicted if predicted else None
        recall = tp / actual if actual else None
        f1 = 2 * tp / (predicted + actual) if predicted + actual else 0.0
        by_class[label] = {"support": actual, "predicted": predicted,
                           "precision": precision, "recall": recall, "f1": f1}
    non_supported = sum(sum(matrix[label].values()) for label in LABELS
                        if label != "supported")
    false_supported = sum(matrix[label]["supported"] for label in LABELS if label != "supported")
    reviews = [row["arms"][arm].get("review_required") for row in rows]
    failures = sum(row["arms"][arm].get("failure_type") is not None for row in rows)
    return {
        "confusion_matrix": matrix, "by_class": by_class,
        "macro_f1": sum(item["f1"] for item in by_class.values()) / 3,
        "supported_precision": by_class["supported"]["precision"],
        "supported_recall": by_class["supported"]["recall"],
        "false_support_rate": false_supported / non_supported if non_supported else None,
        "false_support_numerator": false_supported,
        "false_support_denominator": non_supported,
        "review_rate": sum(reviews) / len(rows) if rows and all(
            type(item) is bool for item in reviews) else None,
        "failure_rate": failures / len(rows) if rows else None,
        "rule_applicability_rate": (
            sum(row["arms"][arm].get("rule_applicable", False) for row in rows) / len(rows)
            if arm in {"V0", "V3"} and rows else None),
        "latency_ns_p50": _percentile(
            [row["arms"][arm]["latency_ns"] for row in rows], .5),
        "latency_ns_p95": _percentile(
            [row["arms"][arm]["latency_ns"] for row in rows], .95),
    }


def _safe_attempt(prediction: str, *, review: bool | None, reason: str,
                  latency_ns: int, rule_applicable: bool | None = None,
                  scores: dict | None = None, failure_type: str | None = None) -> dict:
    result = {"prediction": prediction, "review_required": review,
              "decision_reason": reason, "latency_ns": latency_ns,
              "failure_type": failure_type}
    if rule_applicable is not None:
        result["rule_applicable"] = rule_applicable
    if scores is not None:
        result["nli_scores"] = scores
    return result


def _preflight_model_cache() -> None:
    if os.environ.get("HF_HUB_OFFLINE") != "1" or os.environ.get("TRANSFORMERS_OFFLINE") != "1":
        raise PermissionError("offline_nli_flags_required")
    cache = Path(os.environ.get("HF_HUB_CACHE", ""))
    weights = (cache / "models--cross-encoder--nli-distilroberta-base"
               / "snapshots" / MODEL_REVISION / "model.safetensors")
    if (not cache.is_absolute() or not weights.is_file() or weights.is_symlink()
            or _sha(weights.read_bytes()) != NLI_WEIGHT_SHA256):
        raise ValueError("pinned_nli_weight_unavailable_or_changed")


def run(root: Path, groups: tuple[str, ...]) -> dict:
    _preflight_model_cache()
    peak = [0]
    stop = threading.Event()

    def sample_rss() -> None:
        while not stop.is_set():
            peak[0] = max(peak[0], _tree_rss())
            stop.wait(.01)

    monitor = threading.Thread(target=sample_rss, daemon=True)
    monitor.start()
    started = time.perf_counter_ns()
    try:
        t = time.perf_counter_ns()
        backend = LocalOnlyNLIBackend()
        cold_load_ns = time.perf_counter_ns() - t
        verifier = SyntheticV3Verifier(DevelopmentV2(backend))
        rows: list[dict] = []
        retrieval: list[dict] = []
        samples: list[tuple] = []
        incident_counts: dict[str, int] = {}
        for group in groups:
            t = time.perf_counter_ns()
            data = load_accepted_development_events(
                root / "reviewed-development-v1",
                root / "development-provisional-v1", group)
            load_ns = time.perf_counter_ns() - t
            reviewed = load_reviewed_development_rows(root / "reviewed-development-v1", group)
            incident_counts[group] = len(data.events)
            retriever = DevelopmentRetriever(data)
            for row in reviewed.pairs:
                evidence_ids = tuple(row["evidence_ids"])
                # Label is deliberately not passed into retrieval or VerifierInput.
                t = time.perf_counter_ns()
                hits = retriever.search(row["claim"], incident_id=data.incident_id,
                                        tenant_id=data.tenant_id, limit=10)
                retrieval_ns = time.perf_counter_ns() - t
                ranked = tuple(hit.evidence_id for hit in hits)
                reference_rank = next((i for i, item in enumerate(ranked, 1)
                                       if item in evidence_ids), None)
                retrieval.append({
                    "group": group, "pair_id": row["pair_id"],
                    "candidate_pool_size": len(data.events),
                    "retrieved_count": len(ranked),
                    "fixed_evidence_rank": reference_rank,
                    "latency_ns": retrieval_ns,
                    "scored_as_support_reference": row["label"] == "supported",
                })
                subset = select_accepted_evidence(data, evidence_ids)
                pair = NLIPair(row["pair_id"], data.incident_id, data.tenant_id,
                               row["claim"], evidence_ids)
                request = VerifierInput.from_accepted_development(
                    subset, pair, citation_ids=evidence_ids)
                t = time.perf_counter_ns()
                try:
                    v0 = verifier.rules.evaluate(request)
                    v0_failure = None
                except Exception as exc:
                    v0 = None
                    v0_failure = type(exc).__name__
                v0_ns = time.perf_counter_ns() - t
                t = time.perf_counter_ns()
                try:
                    v2, v3 = verifier.compare(request)
                    nli_failure = None
                except Exception as exc:
                    v2 = v3 = None
                    nli_failure = type(exc).__name__
                paired_ns = time.perf_counter_ns() - t
                applicable = bool(v0 is not None and any(
                    item.outcome != "not_applicable" and item.rule_id.endswith(":entity")
                    for item in v0.rule_trace))
                attempts = {
                    "V0": _safe_attempt(v0.prediction if v0 else "insufficient",
                                        review=v0.review_required if v0 else True,
                                        reason=v0.decision_reason if v0 else "INFERENCE_ERROR",
                                        latency_ns=v0_ns, rule_applicable=applicable,
                                        failure_type=v0_failure),
                    "V2": _safe_attempt(v2.prediction if v2 else "insufficient",
                                        review=v2.review_required if v2 else True,
                                        reason=v2.decision_reason if v2 else "INFERENCE_ERROR",
                                        latency_ns=paired_ns, scores=dict(v2.nli_scores) if v2 else None,
                                        failure_type=nli_failure),
                    "V3": _safe_attempt(v3.prediction if v3 else "insufficient",
                                        review=v3.review_required if v3 else True,
                                        reason=v3.decision_reason if v3 else "INFERENCE_ERROR",
                                        latency_ns=paired_ns, rule_applicable=applicable,
                                        scores=dict(v3.nli_scores) if v3 else None,
                                        failure_type=nli_failure),
                }
                rows.append({"group": group, "pair_id": row["pair_id"],
                             "label": row["label"], "arms": attempts,
                             "nli_truncated": v2.truncated if v2 else None,
                             "fixed_evidence_count": len(evidence_ids)})
                samples.append((subset, DevelopmentPair(
                    row["pair_id"], data.incident_id, data.tenant_id,
                    row["claim"], evidence_ids, row["label"],
                    "HUMAN_REVIEWED_DEV")))
            print(f"{group}: events={len(data.events)} pairs={len(reviewed.pairs)} "
                  f"load_s={load_ns / 1e9:.3f}", flush=True)
            del data, retriever
        v1_status = "NOT_RUN_NO_THREE_CLASS_POPULATION"
        if {pair.label for _, pair in samples} == set(LABELS):
            t = time.perf_counter_ns()
            v1 = DevelopmentV1().fit(tuple(samples))
            fit_ns = time.perf_counter_ns() - t
            by_id = {row["pair_id"]: row for row in rows}
            for data, pair in samples:
                t = time.perf_counter_ns()
                result = v1.predict(data, pair)
                latency = time.perf_counter_ns() - t
                by_id[pair.pair_id]["arms"]["V1"] = _safe_attempt(
                    result["prediction"], review=None,
                    reason="IN_SAMPLE_DEVELOPMENT_DIAGNOSTIC", latency_ns=latency)
            v1_status = "IN_SAMPLE_SAME_PDS01_ALL_LINEAGE"
        else:
            fit_ns = None
        scored = [row for row in retrieval if row["scored_as_support_reference"]]
        result = {
            "version": VERSION, "status": "PASS",
            "population": "AI_ASSISTED_SOLO_DEVELOPMENT_NOT_GOLD",
            "lineage_component_count": 1, "lineage_group": "PDS01_ALL",
            "independent_validation": False, "confirmatory_eligible": False,
            "groups": list(groups), "incident_counts": incident_counts,
            "reviewed_pair_count": len(rows),
            "label_distribution": dict(Counter(row["label"] for row in rows)),
            "retrieval": {
                "query_population": "ALL_REVIEWED_DEVELOPMENT_CLAIMS",
                "support_reference_population": len(scored),
                "non_supported_pairs_excluded_from_reference_recall": len(retrieval) - len(scored),
                "recall_at_5": sum(row["fixed_evidence_rank"] is not None and
                                   row["fixed_evidence_rank"] <= 5 for row in scored) / len(scored)
                if scored else None,
                "recall_at_10": sum(row["fixed_evidence_rank"] is not None for row in scored) / len(scored)
                if scored else None,
                "mrr": sum(1 / row["fixed_evidence_rank"] if row["fixed_evidence_rank"]
                           else 0 for row in scored) / len(scored) if scored else None,
                "latency_ns_p50": _percentile([row["latency_ns"] for row in retrieval], .5),
                "latency_ns_p95": _percentile([row["latency_ns"] for row in retrieval], .95),
                "cases": retrieval,
            },
            "verifier": {
                "v1_status": v1_status, "v1_fit_ns": fit_ns,
                "metrics": {arm: _metrics(rows, arm) for arm in
                            (("V0", "V1", "V2", "V3") if v1_status.startswith("IN_SAMPLE")
                             else ("V0", "V2", "V3"))},
                "cases": rows,
                "v2_v3_same_nli_scores": all(
                    row["arms"]["V2"].get("nli_scores") ==
                    row["arms"]["V3"].get("nli_scores") for row in rows),
                "fixed_pair_ids_as_v3_citations": True,
            },
            "profiling": {
                "cold_nli_load_ns": cold_load_ns,
                "total_ns": time.perf_counter_ns() - started,
                "peak_process_tree_rss_bytes": max(peak[0], _tree_rss()),
                "rss_sampling_interval_ms": 10,
                "ollama_server_rss_included": False,
                "hardware": {"platform": platform.platform(),
                             "python": platform.python_version(),
                             "processor": platform.processor(),
                             "logical_cpus": os.cpu_count()},
                "nli_input_tokens": None, "llm_input_tokens": None,
                "llm_output_tokens": None,
                "reason": "VERIFIER_ONLY_NO_LLM_GENERATION",
            },
        }
        return result
    finally:
        stop.set()
        monitor.join()


def create(root: Path, output: Path, groups: tuple[str, ...]) -> dict:
    root, output = Path(root), Path(output)
    if (not output.parent.is_dir() or output.parent.is_symlink()
            or output.exists() or output.is_symlink()
            or output.parent.resolve() != (root / "development-experiments-v1").resolve()
            or set(groups) - set(ACCEPTED_FILE_HASHES)):
        raise ValueError("unsafe_or_existing_development_output")
    output.mkdir()
    try:
        result = run(root, groups)
    except Exception as exc:
        result = {"version": VERSION, "status": "FAIL",
                  "failure_type": type(exc).__name__}
    try:
        _write_new(output / "result.json", result)
        payload_name = "result.json"
    except Exception as exc:
        _write_new(output / "failure.json", {"version": VERSION, "status": "FAIL",
                                             "failure_type": type(exc).__name__})
        payload_name = "failure.json"
    source_hashes = {name: _sha((Path(__file__).resolve().parents[1] / name).read_bytes())
                     for name in SOURCE_FILES}
    manifest = {"version": VERSION, "status": result["status"] if
                payload_name == "result.json" else "FAIL",
                "groups": list(groups), "acceptance_sha256": ACCEPTANCE_SHA256,
                "model_id": MODEL_ID, "model_revision": MODEL_REVISION,
                "nli_weight_sha256": NLI_WEIGHT_SHA256,
                "source_sha256": source_hashes,
                "file_sha256": {payload_name: _sha((output / payload_name).read_bytes())}}
    _write_new(output / "manifest.json", manifest)
    return manifest


def check(output: Path) -> dict:
    output = Path(output)
    if not output.is_dir() or output.is_symlink():
        raise ValueError("missing_development_archive")
    manifest_raw = (output / "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    source_hashes = {name: _sha((Path(__file__).resolve().parents[1] / name).read_bytes())
                     for name in SOURCE_FILES}
    payloads = manifest.get("file_sha256", {})
    if (manifest_raw != canonical_bytes(manifest)
            or manifest.get("version") != VERSION
            or manifest.get("source_sha256") != source_hashes
            or manifest.get("acceptance_sha256") != ACCEPTANCE_SHA256
            or set(payloads) not in ({"result.json"}, {"failure.json"})
            or payloads != {name: _sha((output / name).read_bytes()) for name in payloads}
            or set(path.name for path in output.iterdir()) != set(payloads) | {"manifest.json"}
            or any(path.is_symlink() for path in output.iterdir())):
        raise ValueError("development_archive_drift")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--group", choices=sorted(ACCEPTED_FILE_HASHES))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        manifest = check(args.output)
    else:
        if args.root is None:
            parser.error("--root is required for a new run")
        manifest = create(args.root, args.output,
                          (args.group,) if args.group else tuple(sorted(ACCEPTED_FILE_HASHES)))
    print(json.dumps({"status": manifest["status"], "groups": manifest["groups"],
                      "check": args.check}, sort_keys=True))
    return 0 if manifest["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
