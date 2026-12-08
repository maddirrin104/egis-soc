"""Additive V4-AAH research: archive diagnosis, fresh PDS development, locked run.

Never a final/held-out runner. Labels below are separately authored development
references, not independent human gold; PDS01_ALL cannot be split independently.
"""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import time

import pds01_development_experiment as baseline
from nca_benchmark_v1 import RecordingNLI, attempt, metrics, write, verify_lock
from egis_soc.development.contract import run_v2
from egis_soc.development.rules import SyntheticV0Rules
from egis_soc.development_v2 import NLIPair
from egis_soc.pds01.accepted_development import (
    ACCEPTED_FILE_HASHES, load_accepted_development_events, load_reviewed_development_rows,
    select_accepted_evidence)
from egis_soc.pds01.development_runtime import AcceptedDevelopmentV2, AcceptedVerifierInput
from egis_soc.pds01.remediation_candidate_v3 import Verifier, RemediatedFieldRules
from egis_soc.pds01.applicability_hybrid_v1 import ApplicabilityHybrid, CONFIG, STRATEGIES
from egis_soc.w8_actual import LocalOnlyNLIBackend

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("src/egis_soc/pds01/applicability_hybrid_v1.py", "scripts/v4_research.py")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pins():
    return {n: sha(ROOT / n) for n in SOURCES}


def private_new(root, output):
    expected = (root / "development-experiments-v1").resolve()
    if (output.exists() or output.parent.resolve() != expected or expected.is_relative_to(ROOT)
            or any(p.is_symlink() or p.is_junction() for p in (output, *output.parents))):
        raise ValueError("new_private_direct_child_required")
    output.mkdir()


def diagnose(root, output):
    if output.exists():
        raise ValueError("new_output_required")
    historical = root / "development-experiments-v1/nca-v1-full50-20261202-01"
    manifest = json.loads((historical / "manifest.json").read_bytes())
    for name, digest in manifest["file_sha256"].items():
        if sha(historical / name) != digest:
            raise ValueError("historical_archive_drift")
    data = json.loads((historical / "result.json").read_bytes())
    traces = []
    for row in data["cases"]:
        nli, hybrid = row["arms"]["nli_v2"], row["arms"]["frozen_v3"]
        traces.append({"pair_id": row["pair_id"], "reference_label": row["label"],
                       "claim_sha256": row["claim_sha256"],
                       "nli_prediction": nli["prediction"], "hybrid_prediction": hybrid["prediction"],
                       "hybrid_reason": hybrid["decision_reason"],
                       "rule_applicable": hybrid["rule_applicable"],
                       "nca_status": row["extraction"]["status"],
                       "nca_reasons": row["extraction"]["reasons"],
                       "truncated": row["nli_truncated"],
                       "supported_true_positive_lost": row["label"] == "supported"
                          and nli["prediction"] == "supported" and hybrid["prediction"] != "supported"})
    result = {"scope": "ARCHIVED_FULL50_DIAGNOSIS_NO_V4_SCORING_NO_TUNING",
              "archive_manifest_sha256": sha(historical / "manifest.json"), "population": len(traces),
              "hybrid_reasons": dict(Counter(r["hybrid_reason"] for r in traces)),
              "nca_statuses": dict(Counter(r["nca_status"] for r in traces)),
              "nca_reasons": dict(Counter(reason for r in traces for reason in r["nca_reasons"])),
              "true_supported_lost_at_fusion": sum(r["supported_true_positive_lost"] for r in traces),
              "lost_true_supported_truncated": sum(r["supported_true_positive_lost"] and r["truncated"] for r in traces),
              "nli_supported_reference_misclassified_contradicted": sum(r["reference_label"] == "supported" and r["nli_prediction"] == "contradicted" for r in traces),
              "truncated": sum(r["truncated"] for r in traces), "trace": traces,
              "retrieval_causality": "NOT ESTABLISHED: fixed citation-set experiment; retrieval rank is a separate diagnostic",
              "source_pins": pins()}
    if len(traces) != 50:
        raise ValueError("fixed_full50_required")
    write(output, result)
    print(json.dumps({k:v for k,v in result.items() if k != "trace"}))


def prepare(root, output):
    private_new(root, output)
    # Exclude original fact/pair evidence and every saved final-v3 RQ2 citation.
    excluded = set()
    for group in ACCEPTED_FILE_HASHES:
        reviewed = load_reviewed_development_rows(root / "reviewed-development-v1", group)
        for row in (*reviewed.pairs, *reviewed.facts):
            excluded.update(row["evidence_ids"])
    summary = json.loads((ROOT / "experiments/accelerated_research_20261202/rq2-summary.json").read_bytes())
    for name in summary["archive_manifest_sha256"]:
        archived = root / "development-experiments-v1" / name
        if sha(archived / "manifest.json") != summary["archive_manifest_sha256"][name]:
            raise ValueError("fixed_rq2_manifest_changed")
        result = json.loads((archived / "result.json").read_bytes())
        for claim in result["s3"]["final_claims"]:
            excluded.update(claim["citation_ids"])
    cases = []
    for group in ("S03", "S06", "S08", "S10"):
        data = load_accepted_development_events(root / "reviewed-development-v1", root / "development-provisional-v1", group)
        candidates = sorted((e for e in data.events if e["evidence_id"] not in excluded
                             and e["event_id"] == 1 and isinstance(e["event_data"].get("Image"), str)
                             and len(e["event_data"]["Image"]) < 150), key=lambda e: e["evidence_id"])
        a = candidates[0]
        b = next(e for e in candidates[1:] if e["timestamp_utc"] != a["timestamp_utc"])
        ids = [a["evidence_id"], b["evidence_id"]]
        image = a["event_data"]["Image"]
        prefix = f'Record {ids[0]} from {a["source_ref"]}: '
        core = f'Event 1 on host {a["host"]} recorded Image as "{image}".'
        earlier = datetime.fromisoformat(a["timestamp_utc"].replace("Z", "+00:00")) < datetime.fromisoformat(b["timestamp_utc"].replace("Z", "+00:00"))
        order, inverse = ("before", "after") if earlier else ("after", "before")
        examples = [
            (prefix + core, "supported", "source_bound_field"),
            (f'The image field in the first cited record contains "{image}".', "supported", "fresh_natural_syntax"),
            (f'Record {ids[0]} occurred {order} record {ids[1]}.', "supported", "multi_event_temporal"),
            (prefix + f'Event 1 on host {a["host"]} recorded Image as V4_nonobserved.exe.', "contradicted", "source_bound_mismatch"),
            (f'Record {ids[0]} occurred {inverse} record {ids[1]}.', "contradicted", "temporal_refutation"),
            (f'The first cited record does not contain the image value "{image}".', "contradicted", "negation"),
            (f'The process with image "{image}" successfully stole credentials.', "insufficient", "unobserved_causal_outcome"),
            ('Every process on the host was controlled by the same attacker.', "insufficient", "universal_entity_ambiguity"),
            ('The two cited records report V4AbsentField equal to approved.', "insufficient", "missing_field_multi_event"),
        ]
        for text, reference, kind in examples:
            cases.append({"pair_id": f'V4F-{group}-{len(cases)+1:03d}', "group": group,
                          "parent_record_ids": ids, "claim": text, "reference": reference,
                          "reference_status": "AI_AUTHORED_SOURCE_CONTRACT_NOT_GOLD_PENDING_OWNER",
                          "kind": kind, "lineage_component": "PDS01_ALL",
                          "checking_batch": "design_development" if group in {"S03", "S06"} else "within_lineage_check_NOT_INDEPENDENT_VALIDATION"})
    # Exact lexical novelty, not a claim of unseen semantics or incident novelty.
    old_texts = set()
    for group in ACCEPTED_FILE_HASHES:
        old_texts.update(r["claim"] for r in load_reviewed_development_rows(root / "reviewed-development-v1", group).pairs)
    old_texts.update(r["claim"] for r in json.loads((ROOT / "experiments/nca_v1_20261202_01/cases.json").read_bytes()))
    if any(c["claim"] in old_texts for c in cases):
        raise ValueError("fresh_claim_exact_overlap")
    write(output / "cases.json", cases)
    review = [{"pair_id": c["pair_id"], "claim": c["claim"], "evidence_ids": c["parent_record_ids"],
               "owner_label": None, "reviewer": None, "actual_review_utc": None,
               "note": "Resolve cited records from accepted private source; assess full meaning, not field match"}
              for c in cases if c["group"] in {"S03", "S08"} and c["kind"] in {
                  "fresh_natural_syntax", "negation", "unobserved_causal_outcome", "universal_entity_ambiguity", "missing_field_multi_event"}]
    write(output / "owner-review.json", review)
    write(output / "manifest.json", {"scope": "FRESH_CLAIMS_EXISTING_AUTHORIZED_PDS_DEVELOPMENT_NOT_GOLD",
          "cases": len(cases), "class_counts": dict(Counter(c["reference"] for c in cases)),
          "fresh_record_ids": len({eid for c in cases for eid in c["parent_record_ids"]}),
          "original_incident_yield": 0, "lineage_components": 1, "independent_validation": False,
          "excluded_previously_reviewed_evidence_ids": len(excluded),
          "novelty": "exact claim text absent full50/authored72; evidence IDs absent original70 and fixed RQ2 citations; other historic exposure not exhaustively excluded",
          "files_sha256": {p.name: sha(p) for p in output.iterdir()}, "preparation_source_sha256": sha(Path(__file__))})
    print(json.dumps(json.loads((output / "manifest.json").read_bytes())))


def run(root, dataset, output):
    manifest = json.loads((dataset / "manifest.json").read_bytes())
    if manifest["scope"] != "FRESH_CLAIMS_EXISTING_AUTHORIZED_PDS_DEVELOPMENT_NOT_GOLD":
        raise ValueError("only_fresh_authorized_development")
    for name, digest in manifest["files_sha256"].items():
        if sha(dataset / name) != digest:
            raise ValueError("fresh_dataset_drift")
    cases = json.loads((dataset / "cases.json").read_bytes())
    private_new(root, output)
    lock = {"source_sha256": pins(), "config": CONFIG,
            "dataset_manifest_sha256": sha(dataset / "manifest.json"),
            "nli_weights": baseline.NLI_WEIGHT_SHA256,
            "release_manifest_sha256": sha(ROOT / "configs/engineering-release-2026-12-02.json"),
            "selection": "default_conflict_aware_predeclared_no_score_based_selection",
            "missing_policy": "abort_no_completed_table_on_error", "scope": "DEVELOPMENT_NOT_GOLD"}
    write(output / "lock.json", lock)
    for name in SOURCES:
        with (output / (Path(name).stem + "-source.py")).open("xb") as stream:
            stream.write((ROOT / name).read_bytes())
    historical_lock = json.loads((ROOT / "experiments/nca_v1_20261202_01/lock.json").read_bytes())
    verify_lock(historical_lock)
    baseline._preflight_model_cache()
    started = time.perf_counter_ns()
    backend = RecordingNLI(LocalOnlyNLIBackend())
    rows = []; loaded = {}
    for case in cases:
        group = case["group"]
        if group not in loaded:
            loaded[group] = load_accepted_development_events(root / "reviewed-development-v1", root / "development-provisional-v1", group)
        data = select_accepted_evidence(loaded[group], tuple(case["parent_record_ids"]))
        pair = NLIPair(case["pair_id"], data.incident_id, data.tenant_id, case["claim"], tuple(case["parent_record_ids"]))
        request = AcceptedVerifierInput.from_accepted_development(data, pair, citation_ids=pair.evidence_ids)
        nli = AcceptedDevelopmentV2(backend)
        v2, v3 = Verifier(nli, rules=RemediatedFieldRules({})).compare(request)
        arms = {"V2": attempt(v2, 0), "V3": attempt(v3, 0), "V0": attempt(SyntheticV0Rules().evaluate(request), 0)}
        candidate = ApplicabilityHybrid(); traces = {}
        settings = [("V4_" + s, s, "full") for s in STRATEGIES] + [(a, "conflict_aware", a) for a in ("no_nli", "no_positive_rules", "no_applicability_fusion")]
        for arm, strategy, ablation in settings:
            t = time.perf_counter_ns()
            out = candidate.evaluate(request, v2, strategy=strategy, ablation=ablation)
            arms[arm] = baseline._safe_attempt(out.prediction, review=out.review_required, reason=out.reason,
                latency_ns=time.perf_counter_ns()-t, rule_applicable=out.rule_state.startswith("APPLICABLE_"))
            traces[arm] = out.record
        rows.append({"pair_id": case["pair_id"], "label": case["reference"], "reference_status": case["reference_status"],
                     "kind": case["kind"], "checking_batch": case["checking_batch"], "arms": arms,
                     "trace": traces, "nli_truncated": v2.truncated})
        write(output / f'pair-{len(rows):03d}.json', rows[-1])
    if pins() != lock["source_sha256"]:
        raise ValueError("candidate_changed_during_run")
    verify_lock(historical_lock)
    scores = metrics(rows, tuple(rows[0]["arms"]))
    for arm, score in scores.items():
        selected = [r for r in rows if not r["arms"][arm]["review_required"]]
        score["prediction_coverage"] = len(selected)/len(rows)
        score["selective_risk"] = sum(r["arms"][arm]["prediction"] != r["label"] for r in selected)/len(selected) if selected else None
        score["contradiction_recall"] = score["by_class"]["contradicted"]["recall"]
    result = {"scope": "AI_AUTHORED_SOURCE_CONTRACT_DEVELOPMENT_NOT_GOLD", "n": len(rows),
              "metrics": scores, "reference_counts": dict(Counter(c["reference"] for c in cases)),
              "cases": rows, "nli_inputs": backend.records,
              "semantic_full_n": sum(r["trace"]["V4_conflict_aware"]["semantic_status"] == "VALID_FULL" for r in rows),
              "rule_states": dict(Counter(r["trace"]["V4_conflict_aware"]["rule_state"] for r in rows)),
              "wall_ns": time.perf_counter_ns()-started, "independent_validation": False,
              "V1": "NOT RUN: no disjoint training population; old resubstitution not comparable",
              "full_semantic_checks_off_ablation": "NOT RUN: mandatory safety/contradiction guards retained",
              "confirmatory_eligible": False}
    write(output / "result.json", result)
    write(output / "manifest.json", {"files_sha256": {p.name: sha(p) for p in output.iterdir()}, "scope": result["scope"]})
    print(json.dumps({"n": len(rows), "metrics": scores, "semantic_full_n": result["semantic_full_n"], "rule_states": result["rule_states"]}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("diagnose", "prepare", "run"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dataset", type=Path)
    a = parser.parse_args()
    if a.phase == "diagnose": diagnose(a.root, a.output)
    elif a.phase == "prepare": prepare(a.root, a.output)
    else:
        if a.dataset is None: parser.error("--dataset required")
        run(a.root, a.dataset, a.output)


if __name__ == "__main__":
    main()
