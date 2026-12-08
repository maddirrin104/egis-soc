"""Matched RQ1 diagnostics on exposed development cohorts (not selection)."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from time import perf_counter

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, design, model_digest
from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN, refs_from
from course_integrated_hybrid_diagnostic_v1 import SOURCE_FILES, diagnostic_roster
from course_semantic_bench_v1 import immutable_requests, metrics_for
from course_semantic_first_v1 import transition
from course_socbed_v1 import pinned, sha
from egis_soc.course_integrated_hybrid_verifier_v6 import adjudicate, plan
from egis_soc.course_integrated_hybrid_verifier_v7 import VERSION, bind_observation, compact_attribute_input
from egis_soc.course_semantic_first_v1 import I
from egis_soc.operational_runtime import ROOT, digest
from egis_soc.pds01.evidence_nli_compact_v1 import request_digest
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new


SCOPE = "EXPOSED_DEVELOPMENT_NOT_GOLD_NO_SELECTION"
COUNTS = {"grounding-v2-fixtures": 120, "witness-v3-pilot": 28,
          "v4-source-propositions": 24, "v5-source-clocks": 24, "development-168": 168}
MAX_FORWARDS = 800
V7 = "v7-compact"


def summarize(rows, refs):
    return {
        "metrics": metrics_for(rows, refs),
        "transitions_vs_v7": {arm: transition(rows, refs, arm, V7) for arm in
                              ("v6-compact", "exact-v7-rules", "matched-compact-ml")},
        "abstained_supported_or_contradicted": {arm: sum(
            row["arms"][arm] == I and refs[key]["label"] != I for key, row in rows.items()
        ) for arm in next(iter(rows.values()))["arms"]},
        "previous_reasons": dict(Counter(row["v6_reason"] for row in rows.values())),
        "new_reasons": dict(Counter(row["v7_reason"] for row in rows.values())),
        "technical_failures": sum(row["technical_failure"] for row in rows.values()),
        "eligibility_changes": sum(row["eligibility_changed"] for row in rows.values()),
    }


def evaluate(requests, model):
    _, legacy, graph, _ = design(requests)
    previous = {key: plan(req) for key, req in requests.items()}
    new = {key: bind_observation(req, previous[key]) for key, req in requests.items()}
    compact = {key: compact_attribute_input(view) for key, view in new.items()}
    local_pairs = tuple(dict.fromkeys(
        pair for key, view in previous.items()
        for pair in (view.local_input, compact[key]) if pair is not None
    ))
    inputs = (*legacy, *graph, *local_pairs)
    if len(inputs) > MAX_FORWARDS:
        raise ValueError("development_forward_budget_exceeded")
    scores = list(model.scorer.scores(inputs, batch_size=6))
    n = len(requests)
    local = dict(zip(local_pairs, scores[2*n:], strict=True))
    rows = {}
    for key, left, right in zip(requests, scores[:n], scores[n:2*n], strict=True):
        old_view, new_view = previous[key], new[key]
        full_result, compact_result = local.get(old_view.local_input), local.get(compact[key])
        shared = left["scores"], right["scores"]
        full_scores = full_result["scores"] if full_result else None
        compact_scores = compact_result["scores"] if compact_result else None
        v6_full = adjudicate(old_view, *shared, full_scores)
        v6_compact = adjudicate(old_view, *shared, compact_scores)
        v7 = adjudicate(new_view, *shared, compact_scores)
        rows[key] = {
            "arms": {"v6-full": v6_full.label, "v6-compact": v6_compact.label,
                     "exact-v6-rules": old_view.rules_verdict, "exact-v7-rules": new_view.rules_verdict,
                     "matched-compact-ml": v7.matched_ml or I, V7: v7.label},
            "v6_reason": v6_compact.reason, "v7_reason": v7.reason,
            "technical_failure": v7.technical_failure,
            "eligibility_changed": new_view.operational_fact_eligible != old_view.operational_fact_eligible,
            "witnesses": [w.evidence_id for o in new_view.obligations for w in o.witnesses],
            "views_sha256": {"legacy": digest(legacy[len(rows)]), "graph": digest(graph[len(rows)]),
                             "full_local": digest(old_view.local_input), "compact_local": digest(compact[key])},
            "score_receipts": {"legacy": left, "graph": right, "full_local": full_result,
                               "compact_local": compact_result},
        }
    return rows, {"requested": len(inputs), "actual_inputs": sum(r["model_called"] for r in scores),
                  "over_budget": sum(r["over_budget_abstained"] for r in scores),
                  "max_tokens": max(r["input_tokens"] for r in scores),
                  "local_inputs": len(local_pairs)}


def run(out):
    pinned(LOCK, LOCK_PIN)
    cohorts = diagnostic_roster()
    development, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    cohorts["development-168"] = development, refs_from("development")
    cases, refs = {}, {}
    for name, (requests, references) in cohorts.items():
        if requests.keys() != references.keys() or len(requests) != COUNTS[name] or cases.keys() & requests.keys():
            raise ValueError(f"development_roster_mismatch:{name}")
        cases.update(requests)
        refs.update(references)
    code = (*SOURCE_FILES, "src/egis_soc/course_integrated_hybrid_verifier_v7.py",
            "src/egis_soc/course_scoped_proof_v2.py", "scripts/course_rq1_observation_development_v1.py",
            "scripts/course_semantic_bench_v1.py", "scripts/course_opt_score_v1.py")
    write_new(out / "references.json", refs)
    write_new(out / "design.json", {
        "scope": SCOPE, "version": VERSION, "max_input_forwards": MAX_FORWARDS, "batch_size": 6,
        "cohorts": {name: list(requests) for name, (requests, _) in cohorts.items()},
        "request_sha256": digest({key: request_digest(req) for key, req in cases.items()}),
        "reference_sha256": sha(out / "references.json"), "model_lock_sha256": model_digest(),
        "deployment_lock_sha256": LOCK_PIN, "code_sha256": {name: sha(ROOT / name) for name in code},
        "criteria": {"diagnostic": "positive paired gain vs v6-compact and exact-v7-rules",
                     "all_cohorts": "no new false support, false contradiction, eligibility changes or technical failures"},
    })
    write_new(out / "design-seal.json", {"files_sha256": file_pins(out)})
    started = perf_counter()
    with MemoryProbe() as memory:
        model = Model()
        load_seconds = perf_counter() - started
        inference_started = perf_counter()
        rows, compute = evaluate(cases, model)
        compute["evaluate_seconds"] = perf_counter() - inference_started
    write_new(out / "predictions.json", rows)
    metrics = {name: summarize({k: rows[k] for k in requests}, references)
               for name, (requests, references) in cohorts.items()}
    diagnostic_keys = [key for name in COUNTS if name != "development-168" for key in cohorts[name][0]]
    metrics["diagnostic-196"] = summarize({k: rows[k] for k in diagnostic_keys},
                                         {k: refs[k] for k in diagnostic_keys})
    result = {"scope": SCOPE, "version": VERSION, "cohorts": metrics, "compute": compute,
              "cold_load_seconds": load_seconds, "memory": memory.record,
              "prescore_design_sha256": sha(out / "design-seal.json")}
    pinned(LOCK, LOCK_PIN)
    write_new(out / "results.json", result)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
