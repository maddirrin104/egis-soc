"""Reference-gated, matched three-arm development scoring; never independent gold.

Predict seals label-free outputs before score. Actual references must be supplied;
this tool does not fill labels or certify the identity/independence of a reviewer.
"""
import argparse
from dataclasses import replace
from datetime import datetime
import hashlib
import json
from pathlib import Path

from egis_soc.operational_runtime import (
    ROOT, RuntimeConfig, ActualVerifier, load_source, make_request, digest,
)
from egis_soc.operational_quality import classification, LABELS
from operational_readiness import private_folder, write_new, file_pins

ARMS = ("rule-only", "modernbert-only", "v5-seh")


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_files(folder):
    folder = Path(folder)
    manifest = read(folder / "manifest.json")
    for name, expected in manifest["files_sha256"].items():
        path = folder / name
        if (not path.resolve().is_relative_to(folder.resolve()) or path.is_symlink()
                or sha(path) != expected):
            raise ValueError("sealed_artifact_drift")
    return manifest


def actual_review(value, packet, sources, manifest_sha):
    if value.get("packet_manifest_sha256") != manifest_sha:
        raise ValueError("review_packet_binding_failed")
    claims = value.get("claims", [])
    if (len(claims) != len(packet) or not claims
            or [c.get("pair_id") for c in claims] != [c["pair_id"] for c in packet]):
        raise ValueError("complete_original_claim_population_required")
    for row, original in zip(claims, packet):
        if any(row.get(k) != original[k] for k in ("pair_id", "text", "citation_ids", "incident_id", "tenant_id", "evidence")):
            raise ValueError("review_changed_original_input")
        if (row.get("reference_label") not in LABELS or not row.get("reviewer")
                or not row.get("reason") or not row.get("exact_evidence_spans")
                or row.get("atomicity") != "atomic"
                or row.get("criticality") not in {"high", "medium", "low", "not_applicable"}
                or row.get("citation_support") not in {"full", "partial", "not_supported", "insufficient"}
                or row.get("annotation_status") != "HUMAN_REVIEWED_DEVELOPMENT_NOT_GOLD"):
            raise ValueError("actual_complete_atomic_human_references_required_no_exclusion")
        if datetime.fromisoformat(row.get("reviewed_utc") or "").utcoffset() is None:
            raise ValueError("actual_review_time_required")
    reviewed_sources = value.get("sources", [])
    if [r.get("group") for r in reviewed_sources] != [r["group"] for r in sources]:
        raise ValueError("source_first_population_mismatch")
    for row, original in zip(reviewed_sources, sources):
        if (row.get("evidence") != original["evidence"] or not row.get("reviewer")
                or row.get("status") != "HUMAN_SOURCE_FIRST_DEVELOPMENT_REVIEW"
                or not row.get("reviewed_utc") or not isinstance(row.get("independent_critical_facts"), list)
                or (not row["independent_critical_facts"] and not row.get("no_critical_facts_reason"))):
            raise ValueError("actual_source_first_reference_review_required")
        source_time = datetime.fromisoformat(row["reviewed_utc"])
        if source_time.utcoffset() is None:
            raise ValueError("source_first_utc_required")
        for claim in claims:
            if claim["incident_id"] == original.get("incident_id") and source_time > datetime.fromisoformat(claim["reviewed_utc"]):
                raise ValueError("source_first_review_must_precede_claim_review")
        allowed = {e["evidence_id"] for e in original["evidence"]}
        for fact in row["independent_critical_facts"]:
            if (not isinstance(fact, dict) or not isinstance(fact.get("statement"), str)
                    or not fact["statement"].strip() or not fact.get("exact_quote")
                    or not isinstance(fact.get("evidence_ids"), list) or not fact["evidence_ids"]
                    or not set(fact["evidence_ids"]) <= allowed
                    or fact.get("criticality") not in {"high", "medium", "low"}):
                raise ValueError("independent_fact_source_binding_required")
    return claims


def inputs(packet_folder, review_path):
    packet_folder = Path(packet_folder)
    manifest = verify_files(packet_folder)
    if manifest["failed_incidents"]:
        # Failed incident enrollment must be resolved by an explicit versioned plan,
        # not by silently scoring only the successfully generated incident subset.
        raise ValueError("generation_failures_preserved_partial_cohort_not_full_acceptance")
    packet = read(packet_folder / "02-blind-claims.json")
    sources = read(packet_folder / "01-source-first.json")
    review = actual_review(read(review_path), packet, sources, sha(packet_folder / "manifest.json"))
    return packet, review


def predict(packet_folder, review_path, output):
    packet, reviewed = inputs(packet_folder, review_path)
    # References are a gate only; no label/rationale/criticality is passed below.
    del reviewed
    plan = read(Path(packet_folder) / "plan-lock.json")
    for name, expected in plan["source_sha256"].items():
        if sha(ROOT / name) != expected:
            raise ValueError("development_candidate_changed_since_packet_lock")
    config = RuntimeConfig(plan["config"])
    if config.record["verifier"] != "v5-seh":
        raise ValueError("matched_frozen_v5_configuration_required")
    output = private_folder(output)
    write_new(output / "lock.json", {"packet_manifest_sha256": sha(Path(packet_folder) / "manifest.json"),
        "human_review_sha256": sha(review_path), "config_sha256": config.sha256,
        "runner_sha256": sha(__file__), "arms": ARMS, "n": len(packet),
        "no_fitting_or_tuning": True, "independent_validation": False})
    verifier = ActualVerifier(config)
    data_cache = {}
    for index, row in enumerate(packet):
        predictions = {arm: "FAILED" for arm in ARMS}
        diagnostics = {}
        try:
            group = row["pair_id"].split("-")[2]
            if group not in data_cache:
                data_cache[group] = load_source(group)
            data = data_cache[group]
            events = tuple(data.resolve(eid, incident_id=row["incident_id"], tenant_id=row["tenant_id"])
                for eid in row["citation_ids"])
            if {e["evidence_id"]: digest(e) for e in events} != {
                    e["evidence_id"]: digest(e) for e in row["evidence"]}:
                raise ValueError("canonical_source_binding_failed")
            request = make_request(replace(data, events=events), row["pair_id"], row["text"], row["citation_ids"])
            # One actual semantic call shared by semantic-only and frozen V5.
            predictions["rule-only"] = verifier.hybrid.rules.evaluate(request).prediction
            result = verifier.evaluate(request)
            predictions.update({"modernbert-only": result["semantic_only"], "v5-seh": result["prediction"]})
            diagnostics = {"semantic": result["semantic"], "decision": result["decision"],
                "representation_sha256": result["representation_sha256"]}
        except Exception as error:
            diagnostics["failure_type"] = type(error).__name__
        write_new(output / f"pair-{index:03d}.json", {"pair_id": row["pair_id"],
            "predictions": predictions, "diagnostics": diagnostics})
    write_new(output / "manifest.json", {"files_sha256": file_pins(output), "sealed_before_scoring": True})
    print(json.dumps({"sealed_predictions": len(packet), "human_labels_in_predictions": False}))


def score(packet_folder, review_path, predictions, output):
    packet, reviewed = inputs(packet_folder, review_path)
    verify_files(predictions)
    lock = read(Path(predictions) / "lock.json")
    if (lock["human_review_sha256"] != sha(review_path)
            or lock["packet_manifest_sha256"] != sha(Path(packet_folder) / "manifest.json")):
        raise ValueError("reference_or_population_changed_after_prediction")
    rows = [read(Path(predictions) / f"pair-{i:03d}.json") for i in range(len(packet))]
    if [r["pair_id"] for r in rows] != [r["pair_id"] for r in packet]:
        raise ValueError("prediction_denominator_mismatch")
    labels = [r["reference_label"] for r in reviewed]
    result = {"population": "HUMAN_REVIEWED_EXPOSED_PDS01_ALL_DEVELOPMENT_NOT_INDEPENDENT_GOLD",
        "n": len(packet), "lineage": "PDS01_ALL", "arms": {
            arm: classification(labels, [r["predictions"][arm] for r in rows]) for arm in ARMS},
        "summarization_metrics": "NA_REPAIRED_CLAIM_AND_GOLD_COVERAGE_REFERENCES_NOT_SUPPLIED",
        "automatic_admission": False, "calibration": "NOT_FIT",
        "input_sha256": {"review": sha(review_path), "packet_manifest": sha(Path(packet_folder) / "manifest.json"),
            "prediction_manifest": sha(Path(predictions) / "manifest.json")}}
    write_new(output, result)
    print(json.dumps({"scored": len(packet), "independent_validation": False}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["check-review", "predict", "score"])
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--predictions", type=Path)
    args = parser.parse_args()
    if args.mode == "check-review":
        packet, _ = inputs(args.packet, args.review)
        print(json.dumps({"complete_development_references": len(packet), "independent_gold": False}))
    elif args.mode == "predict":
        if args.output is None:
            parser.error("--output NEW_PRIVATE_FOLDER required")
        predict(args.packet, args.review, args.output)
    else:
        if args.output is None or args.predictions is None:
            parser.error("--predictions SEALED_FOLDER and --output NEW_JSON required")
        score(args.packet, args.review, args.predictions, args.output)
