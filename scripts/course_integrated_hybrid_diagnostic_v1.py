"""Actual shared ModernBERT ablations on exposed engineering diagnostics only."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict
from itertools import chain
from pathlib import Path
from time import perf_counter

from course_evidence_grounding_clock_v5 import prepare as clock_cases
from course_evidence_grounding_development_v4 import source_diagnostics
from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, decisions, design, model_digest, suite
from course_evidence_grounding_witness_pilot_v3 import cases_from_fixture
from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN
from course_semantic_bench_v1 import immutable_requests, metrics_for
from course_semantic_first_v1 import ANNOTATION, transition
from course_socbed_v1 import pinned, sha
from egis_soc.course_evidence_grounding_clock_v5 import analyse as clock_plan
from egis_soc.course_evidence_grounding_obligations_v4 import analyse as roles_plan
from egis_soc.course_evidence_grounding_witness_v3 import analyse as witness_plan, decide
from egis_soc.course_integrated_hybrid_verifier_v6 import VERSION, adjudicate, plan
from egis_soc.course_semantic_first_v1 import I, combined_label, nli_label
from egis_soc.operational_runtime import ROOT, digest
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

INTEGRATED = "integrated-v6"
CONTROLS = ("anchored-v1", "legacy-source-gate", "grounding-v2", "witness-v3", "obligations-v4",
            "clock-v5", "exact-rules", "exact-matched-ml", "integrated-no-roles",
            "integrated-no-temporal", "integrated-no-local", "integrated-compact-local")
ELIGIBILITY = "DEVELOPMENT_MECHANISMS_ONLY_NO_SELECTION"
SOURCE_FILES = (
    "scripts/course_evidence_grounding_v2.py", "scripts/course_evidence_grounding_witness_pilot_v3.py",
    "scripts/course_evidence_grounding_development_v4.py", "scripts/course_evidence_grounding_clock_v5.py",
    "scripts/course_integrated_hybrid_diagnostic_v1.py", "src/egis_soc/course_evidence_grounding_v2.py",
    "src/egis_soc/course_evidence_grounding_witness_v3.py", "src/egis_soc/course_evidence_grounding_obligations_v4.py",
    "src/egis_soc/course_evidence_grounding_clock_v5.py", "src/egis_soc/course_integrated_hybrid_verifier_v6.py",
    "src/egis_soc/course_semantic_first_v1.py", "src/egis_soc/course_semantic_verifier_v1.py",
)


def diagnostic_roster():
    partitions, references = suite()
    base = {key: request for group in partitions.values() for key, request in group.items()}
    base_refs = {key: ref for group in references.values() for key, ref in group.items()}
    development, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    cohorts = {"grounding-v2-fixtures": (base, base_refs),
               "witness-v3-pilot": cases_from_fixture(),
               "v4-source-propositions": source_diagnostics(development),
               "v5-source-clocks": clock_cases()}
    if any(set(cases) != set(refs) or not cases for cases, refs in cohorts.values()):
        raise ValueError("unexpected_diagnostic_roster")
    if any(ref.get("annotation") != ANNOTATION for _, refs in cohorts.values() for ref in refs.values()):
        raise ValueError("diagnostic_reference_provenance_mismatch")
    return cohorts


def compact_local(analysis):
    """Represent only source location and the observed functional value."""
    if analysis.local_input is None:
        return None
    premise, hypothesis = analysis.local_input
    source_statement = premise.rsplit("\n", 1)[-1]
    witness, = analysis.obligations[0].witnesses
    _, _, event_time = witness.referent
    return f"On host {witness.subject} at {event_time}, the record specifies: {source_statement}", hypothesis


def evaluate(cases, model):
    old, legacy, graph, old_local = design(cases)
    timings = {}
    integrated = {}
    for arm, options in (
        (INTEGRATED, {}), ("integrated-no-roles", {"roles": False}),
        ("integrated-no-temporal", {"temporal": False}), ("integrated-no-local", {"local": False}),
    ):
        start = perf_counter()
        integrated[arm] = {key: plan(req, **options) for key, req in cases.items()}
        timings[arm] = perf_counter() - start
    old_views = {
        name: {key: analyse(req) for key, req in cases.items()}
        for name, analyse in (("witness-v3", witness_plan), ("obligations-v4", roles_plan), ("clock-v5", clock_plan))
    }
    compact = {key: compact_local(view) for key, view in integrated[INTEGRATED].items()}
    local_inputs = tuple(dict.fromkeys(chain(old_local.values(), (p for p in compact.values() if p), (
        view.local_input for arm in (*integrated.values(), *old_views.values())
        for view in arm.values() if view.local_input
    ))))
    inference = list(model.scorer.scores((*legacy, *graph, *local_inputs), batch_size=6))
    width = len(cases)
    whole = inference[:2 * width]
    spans = dict(zip(local_inputs, inference[2 * width:], strict=True))
    historic = decisions(cases, old, legacy, graph, old_local,
                         whole + [spans[span] for span in old_local.values()], "full")
    rows = {}
    for idx, key in enumerate(cases):
        legacy_result, graph_result = inference[idx], inference[width + idx]
        ls, gs = legacy_result["scores"], graph_result["scores"]
        global_vote = combined_label(ls, gs)
        old_decision = historic[key]["arms"]
        arms = {name: old_decision[name] for name in ("anchored-v1", "legacy-source-gate")}
        arms["grounding-v2"] = old_decision["full"]
        for arm, views in old_views.items():
            view = views[key]
            scores = spans.get(view.local_input, {}).get("scores")
            vote = nli_label(scores, minimum=.80, margin=.20)
            matched = vote if global_vote == I and vote not in {None, I} else global_vote
            arms[arm] = decide(view, matched, scores)[0]
        traces = {}
        main = integrated[INTEGRATED][key]
        local_scores = spans.get(main.local_input, {}).get("scores")
        main_verdict = adjudicate(main, ls, gs, local_scores)
        for arm, views in integrated.items():
            view = views[key]
            sample = adjudicate(view, ls, gs, spans.get(view.local_input, {}).get("scores"))
            arms[arm] = sample.label
            traces[arm] = {"state": view.state, "semantic_eligible": bool(view.local_input),
                           "directional": sample.label != I, "reason": sample.reason,
                           "operational_eligible": sample.operational_fact_eligible}
        compact_result = spans.get(compact[key])
        alternative = adjudicate(main, ls, gs, compact_result["scores"] if compact_result else None)
        arms.update({"exact-rules": main.rules_verdict, "exact-matched-ml": main_verdict.matched_ml,
                     "integrated-compact-local": alternative.label})
        rows[key] = {
            "arms": arms, "verdict": asdict(main_verdict), "traces": traces,
            "obligations": [asdict(atom) for atom in main.obligations],
            "evidence_ids": cases[key].citation_ids,
            "operational_eligibility_changed": main.operational_fact_eligible != old[key].operational_fact_eligible,
            "score_receipts": {"legacy": legacy_result, "graph": graph_result,
                               "local": spans.get(main.local_input), "compact_local": compact_result},
            "input_sha256": {"legacy": digest(legacy[idx]), "graph": digest(graph[idx]),
                             "local": digest(main.local_input) if main.local_input else None,
                             "compact_local": digest(compact[key]) if compact[key] else None},
        }
    return rows, {
        "model_forwards": sum(item["model_called"] for item in inference),
        "global_forwards": sum(item["model_called"] for item in whole),
        "unique_local_inputs_all_arms": len(spans),
        "over_budget": sum(item["over_budget_abstained"] for item in inference),
        "max_input_tokens": max(item["input_tokens"] for item in inference),
        "plan_wall_seconds": timings,
        "forward_seconds_batched_share_sum": sum(item["forward_seconds_batched_share"] for item in inference),
    }


def summarize(rows, refs):
    return {
        "metrics": metrics_for(rows, refs),
        "matched_transitions": {control: transition(rows, refs, control, INTEGRATED) for control in CONTROLS},
        "stage_reasons": dict(Counter(r["verdict"]["reason"] for r in rows.values())),
        "semantic_eligible": sum(r["traces"][INTEGRATED]["semantic_eligible"] for r in rows.values()),
        "bound_obligations": sum(bool(o["witnesses"]) for r in rows.values() for o in r["obligations"]),
        "operational_eligibility_changes": sum(r["operational_eligibility_changed"] for r in rows.values()),
        "technical_failures": sum(r["verdict"]["technical_failure"] for r in rows.values()),
    }


def run(out):
    pinned(LOCK, LOCK_PIN)
    cohorts = diagnostic_roster()
    refs = {k: v for _, group in cohorts.values() for k, v in group.items()}
    cases = {k: v for group, _ in cohorts.values() for k, v in group.items()}
    if len(cases) != sum(len(group) for group, _ in cohorts.values()):
        raise ValueError("duplicate_diagnostic_request")
    write_new(out / "references.json", refs)
    write_new(out / "design.json", {
        "version": VERSION, "scope": ELIGIBILITY, "annotation": ANNOTATION,
        "cohorts": {key: tuple(group) for key, (group, _) in cohorts.items()},
        "source_pins": {name: sha(ROOT / name) for name in SOURCE_FILES},
        "model_lock_sha256": model_digest(), "deployment_lock_sha256": LOCK_PIN,
        "reference_sha256": sha(out / "references.json"),
        "request_sha256": digest({key: (req.pair.claim, req.citation_ids) for key, req in cases.items()}),
        "selection": False, "retrospective": False, "calibration_fit": False, "new_training_rows": 0,
    })
    start = perf_counter()
    with MemoryProbe() as memory:
        model = Model()
        load_time = perf_counter() - start
        rows, compute = evaluate(cases, model)
    write_new(out / "predictions.json", rows)
    write_new(out / "prescore-seal.json", {"files_sha256": file_pins(out)})
    write_new(out / "results.json", {
        "scope": ELIGIBILITY, "overall_descriptive": summarize(rows, refs),
        "cohorts": {name: summarize({key: rows[key] for key in group}, group_refs)
                    for name, (group, group_refs) in cohorts.items()},
        "compute": compute, "cold_load_seconds": load_time,
        "wall_seconds": perf_counter() - start, "memory": memory.record,
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
