"""One predeclared, matched recovery experiment on authorized development only."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, model_digest
from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN, refs_from
from course_integrated_hybrid_diagnostic_v1 import SOURCE_FILES, diagnostic_roster
from course_rq1_observation_development_v1 import COUNTS
from course_semantic_bench_v1 import immutable_requests, metrics_for
from course_semantic_first_v1 import ANNOTATION, event_for, transition
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_integrated_hybrid_verifier_v6 import PARSER_UNRESOLVED, adjudicate as v7_decide
from egis_soc.course_proof_compatibility_v3 import analyze
from egis_soc.course_semantic_first_v1 import C, I, S, adjudicate as semantic_first, combined_label, nli_label, prepare
from egis_soc.course_verifier_recovery_v8 import MINIMUM, MARGIN, VERSION, baseline_view, decide, make_plan
from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.operational_runtime import ROOT, digest, make_request
from egis_soc.pds01.evidence_nli_compact_v1 import request_digest
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new


FIXTURE = ROOT / "experiments/course-verifier-recovery-v8-fixtures-v1.json"
SCOPE = "D052_EXPOSED_NOT_GOLD_DEVELOPMENT_ONLY_NO_HISTORICAL"
AUTHORED = "authored-recovery"
V8 = "v8-source-bound-hybrid"
V7 = "v7-compact"
RULES = "exact-without-learned"
MATCHED = "matched-nli-only"
MAX_INPUTS = 1200
POLICY = {
    "budget": "one experiment, no post-score tuning; maximum 1200 forward pairs excluding runtime probe",
    "authored": "full-class macro F1 >= .80, S and C recall >= .70; positive net vs V7, exact rules and matched NLI",
    "corrections": "at least one S and one C recovery over exact rules on authored",
    "all_cohorts": "no new false S/C, no lost correct cases vs V7; no failures or eligibility changes",
    "ranking": "V8 is the only challenger; retain V7 as control (not promote) if any criterion fails",
}


def authored():
    fixture = read(FIXTURE)
    if fixture["annotation"] != ANNOTATION or fixture["schema"] != "course-recovery-v8-authored-fixtures-v1":
        raise ValueError("invalid_fixture_annotation_contract")
    requests, refs = {}, {}
    for group in fixture["groups"]:
        family = f"recovery-{group['family']}"
        events = tuple(_freeze(event_for(family, i, row)) for i, row in enumerate(group["records"], 1))
        first = events[0]
        data = DevelopmentData(first["incident_id"], first["tenant_id"], "train", "SYNTHETIC",
                               "synthetic", None, events)
        here = f"on host {first['host']} at {first['timestamp_utc']}"
        later = f"on host {first['host']} at 2026-01-08T16:00:10+00:00"
        for case in group["cases"]:
            key = f"{family}-{case['category']}"
            text = case["claim"].format(here=here, later=later)
            selected = [events[i - 1] for i in case.get("citations", range(1, len(events) + 1))]
            requests[key] = make_request(data, key, text, tuple(e["evidence_id"] for e in selected))
            refs[key] = {"label": {"S": S, "C": C, "I": I}[case["label"]], "rationale": case["reason"],
                         "lineage": family, "annotation": ANNOTATION,
                         "evidence": {e["evidence_id"]: e["raw_sha256"] for e in selected}}
    if len(requests) != 38 or requests.keys() != refs.keys():
        raise ValueError("authored_roster_drift")
    return requests, refs


def compile_views(requests):
    plans = {key: make_plan(request) for key, request in requests.items()}
    views = {}
    for key, request in requests.items():
        semantic = prepare(request)
        recovery = plans[key]
        views[key] = (
            (semantic.legacy, request.pair.claim), (semantic.graph, request.pair.claim), baseline_view(recovery),
            tuple(atom.factual_pair for atom in recovery.atoms), recovery.alignment_pairs,
        )
    return plans, views


def infer(requests, model, *, batch_size=6, remaining=MAX_INPUTS):
    plans, views = compile_views(requests)
    pairs = tuple(dict.fromkeys(p for whole, graph, prior, factual, aligned in views.values()
                                 for p in (whole, graph, prior, *factual, *aligned) if p is not None))
    if len(pairs) > remaining:
        raise ValueError("predeclared_forward_budget_exceeded")
    receipts = dict(zip(pairs, model.scorer.scores(pairs, batch_size=batch_size), strict=True))

    def scores(pair):
        return receipts[pair]["scores"] if pair is not None else None

    output = {}
    for key, (whole, graph, prior, factual, aligned) in views.items():
        recovery = plans[key]
        common = scores(whole), scores(graph), scores(prior)
        current = decide(recovery, *common, tuple(scores(p) for p in aligned))
        baseline = v7_decide(recovery.baseline, *common)
        anchored = semantic_first(requests[key], *common[:2], mode="anchored")
        # NLI-only can use the same actual evidence views, but never sees the
        # hard direction calculated from the slot equality test.
        matched = baseline.matched_ml or I
        factual_votes = tuple(nli_label(scores(p), minimum=MINIMUM, margin=MARGIN) for p in factual)
        if matched == I and factual_votes and all(vote in {S, C} for vote in factual_votes):
            matched = C if C in factual_votes else S
        technical = current.technical_failure or any(vote is None for vote in factual_votes)
        output[key] = {
            "arms": {V8: current.label, V7: baseline.label, RULES: recovery.baseline.rules_verdict,
                     MATCHED: matched, "global-nli-only": combined_label(*common[:2]) or I,
                     "semantic-first-anchored": anchored.research_verdict,
                     "legacy-source-gate": analyze(requests[key]).legacy_direction or I},
            "v7_state": recovery.baseline.state,
            "status": recovery.status,
            "reason": current.reason,
            "technical_failure": technical,
            "eligibility_change": current.operational_fact_eligible != baseline.operational_fact_eligible,
            "bound_atoms": [asdict(atom) for atom in recovery.atoms],
            "baseline_witness_ids": sorted({w.evidence_id for a in recovery.baseline.obligations for w in a.witnesses}),
            "baseline_local_eligible": prior is not None,
            "local_eligible": bool(aligned) or prior is not None,
            "view_sha256": {"whole": digest(whole), "graph": digest(graph), "baseline_local": digest(prior),
                            "factual": digest(factual), "alignment": digest(aligned)},
            "score_receipts": [receipts[p] for p in (whole, graph, prior, *factual, *aligned) if p is not None],
        }
    return output, {"forwards": sum(item["model_called"] for item in receipts.values()), "requested": len(pairs),
                    "over_budget": sum(item["over_budget_abstained"] for item in receipts.values()),
                    "max_tokens": max(item["input_tokens"] for item in receipts.values())}


def summarize(rows, refs):
    return {
        "metrics": metrics_for(rows, refs),
        "paired_to_v8": {arm: transition(rows, refs, arm, V8)
                         for arm in next(iter(rows.values()))["arms"] if arm != V8},
        "s_c_abstentions": {arm: sum(row["arms"][arm] == I and refs[key]["label"] != I for key, row in rows.items())
                             for arm in next(iter(rows.values()))["arms"]},
        "prediction_distribution": {arm: dict(Counter(row["arms"][arm] for row in rows.values()))
                                    for arm in next(iter(rows.values()))["arms"]},
        "v7_parser_unresolved": sum(row["v7_state"] == PARSER_UNRESOLVED for row in rows.values()),
        "v7_local_eligible": sum(row["baseline_local_eligible"] for row in rows.values()),
        "v8_local_eligible": sum(row["local_eligible"] for row in rows.values()),
        "v8_resolved_new_propositions": sum(
            row["reason"] == "COMPLETE_SOURCE_BOUND_SEMANTIC_COMPOSITION" for row in rows.values()),
        "v8_new_resolution_by_label": dict(Counter(row["arms"][V8] for row in rows.values()
                            if row["reason"] == "COMPLETE_SOURCE_BOUND_SEMANTIC_COMPOSITION")),
        "planning_reasons": dict(Counter(row["status"] for row in rows.values())),
        "fusion_reasons": dict(Counter(row["reason"] for row in rows.values())),
        "technical_failures": sum(row["technical_failure"] for row in rows.values()),
        "scope_failures": 0,  # Scope-invalid fixtures are rejected by checked_events before scoring.
        "operational_eligibility_changes": sum(row["eligibility_change"] for row in rows.values()),
    }


def quality_checks(reports, shots, refs):
    authored_report = reports[AUTHORED]
    metric = authored_report["metrics"][V8]
    return {
        "authored_macro_f1": metric["full_class_macro_f1"] >= .80,
        "authored_recall": all(metric["per_class"][label]["recall"]["value"] >= .70 for label in (S, C)),
        "authored_net_vs_all_3_controls": all(authored_report["paired_to_v8"][arm]["net_correct"] > 0
                                             for arm in (V7, MATCHED, RULES)),
        "authored_s_and_c_recovered": all(any(
            row["arms"][RULES] != label and row["arms"][V8] == refs[key]["label"] == label
            for key, row in shots.items()) for label in (S, C)),
        "no_new_false_s_c_vs_v7": all(not any(r["paired_to_v8"][V7][metric]
                                   for metric in ("false_supports_introduced", "false_contradictions_introduced"))
                                   for r in reports.values()),
        "no_lost_correct_vs_v7": all(not r["paired_to_v8"][V7]["correct_to_wrong"] for r in reports.values()),
        "no_technical_scope_or_eligibility_failures": all(not any(r[field] for field in (
            "technical_failures", "scope_failures", "operational_eligibility_changes")) for r in reports.values()),
    }


def runtime_probe(cases, model):
    keys = tuple(cases)[:4]
    before = {}
    for key in keys:
        rows, _ = infer({key: cases[key]}, model, batch_size=1)
        before[key] = rows[key]
    measurements = []
    for width in (1, 4):
        for count in range(1, 7):
            selected = keys[:width] if count % 2 else keys[:width][::-1]
            tick = perf_counter()
            rows, compute = infer({key: cases[key] for key in selected}, model, batch_size=6 if width == 4 else 1)
            duration = perf_counter() - tick
            differences = []
            for key, row in rows.items():
                old = before[key]
                if (old["arms"], old["view_sha256"], old["bound_atoms"]) != (
                        row["arms"], row["view_sha256"], row["bound_atoms"]) or row["technical_failure"]:
                    raise ValueError("runtime_batch_parity_drift")
                for a, b in zip(old["score_receipts"], row["score_receipts"], strict=True):
                    if a["input_tokens"] != b["input_tokens"]:
                        raise ValueError("runtime_token_parity_drift")
                    differences.extend(abs(a["scores"][label]-b["scores"][label]) for label in (S, C, I))
            delta = max(differences)
            if delta > 1e-4:
                raise ValueError("runtime_probability_parity_drift")
            measurements.append({"claims": width, "iteration": count, "wall_seconds": duration,
                                 "max_probability_delta": delta, **compute})
    return measurements


def run(out):
    pinned(LOCK, LOCK_PIN)
    cohorts = {AUTHORED: authored(), **diagnostic_roster()}
    old_development, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    cohorts["development-168"] = old_development, refs_from("development")
    sources = (*SOURCE_FILES, "scripts/course_verifier_recovery_v8_development.py",
               "src/egis_soc/course_verifier_recovery_v8.py", "src/egis_soc/course_integrated_hybrid_verifier_v7.py",
               "src/egis_soc/course_scoped_proof_v2.py", "scripts/course_semantic_bench_v1.py",
               "scripts/course_opt_score_v1.py", "src/egis_soc/operational_quality.py")
    checkpoint = ROOT / "experiments/phase4_v5_candidate_lock_20261203.json"
    modern = read(checkpoint)["models"]["modernbert"]
    for name, pin in modern["file_sha256"].items():
        pinned(Path(modern["path"]) / name, pin)
    for name, (requests, refs) in cohorts.items():
        if len(requests) != (38 if name == AUTHORED else COUNTS[name]) or requests.keys() != refs.keys():
            raise ValueError(f"authorized_roster_drift:{name}")
    write_new(out / "development-design.json", {
        "scope": SCOPE, "version": VERSION, "predeclared_policy": POLICY, "local_thresholds": (MINIMUM, MARGIN),
        "fixture_sha256": sha(FIXTURE), "model_lock_sha256": model_digest(), "deployment_lock_sha256": LOCK_PIN,
        "source_sha256": {name: sha(ROOT / name) for name in sources},
        "cohorts": {name: {"n": len(reqs), "requests_sha256": digest({k: request_digest(r) for k, r in reqs.items()}),
                           "references_sha256": digest(refs)} for name, (reqs, refs) in cohorts.items()},
    })
    all_reports, rows_by_cohort, compute = {}, {}, {}
    budget = MAX_INPUTS
    with MemoryProbe() as memory:
        tick = perf_counter()
        model = Model()
        load_seconds = perf_counter() - tick
        for name, (requests, _) in cohorts.items():
            tick = perf_counter()
            rows, stats = infer(requests, model, remaining=budget)
            stats["wall_seconds"] = perf_counter() - tick
            budget -= stats["requested"]
            compute[name], rows_by_cohort[name] = stats, rows
            write_new(out / f"{name}-predictions.json", rows)
            print(name, len(rows), "actual forwards", stats["forwards"], flush=True)
        measurements = runtime_probe(cohorts[AUTHORED][0], model)
    write_new(out / "prediction-seal.json", {"files_sha256": file_pins(out)})
    for name, (_, refs) in cohorts.items():
        all_reports[name] = summarize(rows_by_cohort[name], refs)
    diagnostic_names = [k for k in cohorts if k not in {AUTHORED, "development-168"}]
    merge_rows = {k: row for name in diagnostic_names for k, row in rows_by_cohort[name].items()}
    merge_refs = {k: ref for name in diagnostic_names for k, ref in cohorts[name][1].items()}
    all_reports["archived-style-diagnostic-196"] = summarize(merge_rows, merge_refs)
    guards = quality_checks(all_reports, rows_by_cohort[AUTHORED], cohorts[AUTHORED][1])
    pinned(LOCK, LOCK_PIN)
    write_new(out / "results.json", {"scope": SCOPE, "version": VERSION, "development_eligibility": all(guards.values()),
                                    "checks": guards, "cohorts": all_reports, "compute": compute,
                                    "runtime_probe": measurements, "memory": memory.record,
                                    "cold_load_seconds": load_seconds,
                                    "prediction_seal_sha256": sha(out / "prediction-seal.json")})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
