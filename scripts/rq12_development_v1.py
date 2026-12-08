"""Create-only exploratory diagnostics on admitted PDS-01 archives; no Qwen calls."""
import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from egis_soc.development_v2 import NLIPair
from egis_soc.offline_v6 import V6Config, digest, sha
from egis_soc.operational_runtime import load_source
from egis_soc.pds01.d03_review_runtime import BASE_CONFIG, LEXICAL, ReviewVerifier, pinned_estimator
from egis_soc.pds01.development_candidate_v6 import structured_representation
from egis_soc.pds01.development_runtime import AcceptedVerifierInput
from egis_soc.pds01.remediation_candidate_v3 import CandidateVerbalizedV2, RemediatedFieldRules, Verifier
from egis_soc.pds01.semantic_verifier_v1 import representation
from egis_soc.w8_actual import LocalOnlyNLIBackend
from final_reliability import rule_trace, semantic_trace, simple_trace, verify_plan
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from pds01_development_experiment import _preflight_model_cache
from v6_r1_reliability import metrics, verified

ROOT = Path(__file__).resolve().parents[1]
BASE = Path("D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1")
DRAFTS = BASE / "final-reliability-replay-d03-r2-20261206-01"
DRAFT_PIN = "ab5fc9172cf7d71eb556d48991cb0fae695b806de519b203a093e7f7270f6740"
CASES = ("S03", "S06", "S12")
MODE = "EXPLORATORY_DEVELOPMENT_KNOWN_CASE_EXPOSED_LINEAGE_NOT_GOLD"


def read(path):
    return json.loads(Path(path).read_bytes())


def freeze(out, reviews, reviews_sha256):
    if sha(reviews) != reviews_sha256:
        raise ValueError("reference_review_hash_mismatch")
    judgments = read(reviews)
    if set(judgments) != set(CASES):
        raise ValueError("exact_case_roster_required")
    inputs, refs = [], []
    for case in CASES:
        report = read(verified(DRAFTS, DRAFT_PIN, f"{case}-report.json"))
        data = load_source(case)
        evidence = report["evidence"]
        if digest(evidence) != report["evidence_sha256"] or any(
            digest(data.resolve(e["evidence_id"], tenant_id=data.tenant_id,
                                incident_id=data.incident_id)) != digest(e) for e in evidence
        ):
            raise ValueError("archived_evidence_drift")
        originals = report["draft"]["claims"]
        if set(judgments[case]) != {str(i) for i in range(1, len(originals) + 1)}:
            raise ValueError("all_draft_claims_require_disposition")
        for index, original in enumerate(originals, 1):
            atoms = judgments[case][str(index)]
            if not atoms:
                raise ValueError("empty_atom_disposition")
            for ordinal, atom in enumerate(atoms, 1):
                text, label, rationale = atom
                if label not in {"supported", "contradicted", "insufficient"} or not rationale.strip():
                    raise ValueError("unreviewed_reference")
                key = f"{case}-D{index}-A{ordinal}"
                ids = original["citation_ids"]
                inputs.append({"case": case, "pair_id": key, "claim": text or original["text"],
                    "citation_ids": ids, "draft_parent_sha256": digest(original),
                    "evidence_sha256": [digest(next(e for e in evidence if e["evidence_id"] == i))
                                        for i in ids]})
                refs.append({"pair_id": key, "label": label, "rationale": rationale,
                    "actor": "Codex", "reviewer": "AI_AGENT", "authority": "OWNER_DELEGATED",
                    "gold": "NOT_GOLD", "citation_ids": ids})
    write_new(out / "rq1-inputs.json", inputs)
    write_new(out / "rq1-references.json", refs)
    write_new(out / "rq1-freeze.json", {
        "scope": MODE, "draft_archive_sha256": DRAFT_PIN, "source_sha256": sha(__file__),
        "review_sha256": reviews_sha256, "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "inputs_sha256": sha(out / "rq1-inputs.json"),
        "references_sha256": sha(out / "rq1-references.json"),
        "attempted": len(inputs), "incidents": len(CASES), "dependent_components": 1,
        "independently_qualified_components": 0, "sampling": "all draft claims in exact three archived cases",
        "policy": "released V3 prose fallback compared with its exact V2 input; engineering arms separate",
        "qwen_new_calls": 0})


def predict(row, request, primary, engineering, lexical):
    arms = {}

    def record(name, call, shared_ns=0):
        start = time.perf_counter_ns()
        try:
            value = call()
        except (OSError, ValueError, TypeError, RuntimeError, MemoryError) as exc:
            value = {"prediction": "FAILED", "abstained": False, "review_required": True,
                     "failure_type": type(exc).__name__}
        arms[name] = {**value, "latency_ns": shared_ns + time.perf_counter_ns() - start}

    def output(value):
        return {"prediction": value.prediction, "review_required": value.review_required,
                "abstained": value.prediction == "insufficient" and value.review_required,
                "reason": value.decision_reason, "truncated": value.truncated,
                "rule_trace": [r.__dict__ for r in value.rule_trace]}

    record("V0", lambda: output(primary.rules.evaluate(request)))
    start = time.perf_counter_ns()
    try:
        v2, v3 = primary.compare(request)
        if dict(v2.nli_scores) != dict(v3.nli_scores) or v2.truncated != v3.truncated:
            raise ValueError("unmatched_v2_v3")
        pair = (output(v2), output(v3))
        shared_scores = dict(v2.nli_scores)
    except (OSError, ValueError, TypeError, RuntimeError, MemoryError) as exc:
        pair = ({"prediction": "FAILED", "abstained": False, "review_required": True,
                 "failure_type": type(exc).__name__},) * 2
        shared_scores = None
    shared = time.perf_counter_ns() - start
    for arm, value in zip(("V2", "V3"), pair, strict=True):
        record(arm, lambda: value, shared_ns=shared)

    def as_record(trace):
        return {**trace.record, "abstained": trace.disposition == "ABSTAINED"}

    record("V1-D03-TFIDF", lambda: as_record(simple_trace(str(lexical.predict([
        "Claim: " + row["claim"] + "\nEvidence:\n" +
        representation(request, "compact").premise])[0]), "lexical")))
    record("rules-v6", lambda: as_record(rule_trace(engineering.candidate.rules.evaluate(request))))
    semantic = {}
    for view, names in (
        ("compact", ("pretrained-compact-nli", "pretrained-compact-v6")),
        ("structured", ("pretrained-structured-nli", "structured-v6", "structured-r2")),
        ("d03", ("d03-v6", "d03-r2")),
    ):
        start = time.perf_counter_ns()
        try:
            rep = structured_representation(request) if view == "structured" else representation(request, "compact")
            backend = engineering.d03 if view == "d03" else engineering.backend
            verdict = backend.predict(request, rep)
            semantic[view] = verdict.record
        except (OSError, ValueError, TypeError, RuntimeError, MemoryError) as exc:
            value = {"prediction": "FAILED", "abstained": False, "review_required": True,
                     "failure_type": type(exc).__name__}
            for arm in names:
                record(arm, lambda: value, shared_ns=time.perf_counter_ns() - start)
            continue
        shared = time.perf_counter_ns() - start
        for arm in names:
            record(arm, lambda: as_record(semantic_trace(verdict) if arm.endswith("-nli")
                   else engineering.fuse(request, rep, verdict, arm.rsplit("-", 1)[1])), shared)
    return {"pair_id": row["pair_id"], "case": row["case"], "arms": arms,
            "primary_shared_scores": shared_scores, "engineering_semantic": semantic}


def infer_and_score(out):
    freeze_receipt = read(out / "rq1-freeze.json")
    for key in ("inputs", "references"):
        if sha(out / f"rq1-{key}.json") != freeze_receipt[f"{key}_sha256"]:
            raise ValueError("freeze_digest_mismatch")
    verify_plan()
    _preflight_model_cache()
    import torch
    torch.set_num_threads(8)
    rows = read(out / "rq1-inputs.json")
    started = time.perf_counter()
    with MemoryProbe() as memory:
        primary = Verifier(CandidateVerbalizedV2(LocalOnlyNLIBackend(), {}),
                           rules=RemediatedFieldRules({}))
        engineering = ReviewVerifier(V6Config.load(BASE_CONFIG), "d03-r2", matched=True)
        lexical = pinned_estimator("tfidf-lr.joblib", LEXICAL)
        model_load_seconds = time.perf_counter() - started
        predictions = []
        for case in CASES:
            data = load_source(case)
            for row in (r for r in rows if r["case"] == case):
                ids = tuple(row["citation_ids"])
                evidence = tuple(data.resolve(i, incident_id=data.incident_id, tenant_id=data.tenant_id)
                                 for i in ids)
                if [digest(e) for e in evidence] != row["evidence_sha256"]:
                    raise ValueError("prescoring_evidence_drift")
                pair = NLIPair(row["pair_id"], data.incident_id, data.tenant_id, row["claim"], ids)
                request = AcceptedVerifierInput.from_accepted_development(
                    replace(data, events=evidence), pair, citation_ids=ids)
                predictions.append(predict(row, request, primary, engineering, lexical))
            print(f"RQ1 actual attempted: {len(predictions)}/{len(rows)}", flush=True)
    target = out / "rq1-predictions.json"
    write_new(target, predictions)
    prediction_pin = sha(target)
    write_new(out / "rq1-prediction-seal.json", {"sha256": prediction_pin,
              "freeze_sha256": sha(out / "rq1-freeze.json"), "references_not_loaded_in_inference": True})
    refs = read(out / "rq1-references.json")
    if [r["pair_id"] for r in refs] != [p["pair_id"] for p in predictions]:
        raise ValueError("prediction_roster_changed")
    tables = {}
    for stratum in ("overall", *CASES):
        indices = [i for i, p in enumerate(predictions) if stratum in ("overall", p["case"])]
        labels = [refs[i]["label"] for i in indices]
        tables[stratum] = {}
        for arm in predictions[0]["arms"]:
            attempts = [predictions[i]["arms"][arm] for i in indices]
            frame = metrics(labels, attempts)
            frame["accuracy"] = sum(y == p["prediction"] for y, p in zip(labels, attempts)) / len(labels)
            for measure in ("precision", "recall"):
                values = [m[measure]["value"] for m in frame["per_class"].values()]
                frame[f"macro_{measure}"] = sum(values) / 3 if None not in values else None
            frame["verdict_counts"] = dict(Counter(a["prediction"] for a in attempts))
            tables[stratum][arm] = frame
    write_new(out / "rq1-errors.json", [
        {"pair_id": p["pair_id"], "arm": arm, "reference": ref["label"],
         "prediction": value["prediction"], "reason": value.get("reason", value.get("failure_type"))}
        for p, ref in zip(predictions, refs, strict=True) for arm, value in p["arms"].items()
        if value["prediction"] != ref["label"]])
    write_new(out / "rq1-metrics.json", {"scope": MODE, "tables": tables,
        "primary_matched_actual_forwards": sum(p["primary_shared_scores"] is not None for p in predictions),
        "latency_note": "paired V2/V3 shares one timed forward and fusion; engineering views share forwards",
        "memory": memory.record, "model_load_seconds": model_load_seconds,
        "seconds": time.perf_counter() - started, "confirmatory": None})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--reviews-sha256", required=True)
    args = parser.parse_args()
    folder = private_folder(args.output)
    freeze(folder, args.reviews, args.reviews_sha256)
    infer_and_score(folder)
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder), "scope": MODE})


if __name__ == "__main__":
    main()
