"""Matched proof-first inference on authored, non-gold development fixtures."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from time import perf_counter

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, model_digest
from course_semantic_bench_v1 import metrics_for
from course_semantic_first_v1 import ANNOTATION, event_for, transition
from course_socbed_v1 import pinned, read, sha
from course_verifier_recovery_v8_development import compile_views
from egis_soc.course_integrated_hybrid_verifier_v6 import PARSER_UNRESOLVED, adjudicate as v7_decide
from egis_soc.course_proof_compatibility_v3 import analyze
from egis_soc.course_proof_first_development import adjudicate, make_proof
from egis_soc.course_semantic_first_v1 import C, I, S, adjudicate as semantic_first, nli_label
from egis_soc.course_verifier_recovery_v8 import MARGIN, MINIMUM, decide as v8_decide
from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.operational_runtime import ROOT, digest, make_request
from egis_soc.pds01.evidence_nli_compact_v1 import request_digest
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new


FIXTURES = ROOT / "experiments/course-proof-first-fixtures-v1.json"
DESIGN = ROOT / "docs/course-rq1-rq2-recovery-authorization-v1.md"
PHASES = {"optimization": 21, "selection": 26}
V7, V8, EXACT, HYBRID, MATCHED = "v7", "v8", "strong-structural-exact-no-learned", "adaptive", "matched-nli"
MAX_FORWARDS = 320
MAX_COHORT_SECONDS = 480


def cohorts():
    fixture = read(FIXTURES)
    if fixture["schema"] != "course-proof-first-fixtures-v1" or fixture["annotation"] != ANNOTATION:
        raise ValueError("unexpected_fixture_contract")
    output = {phase: ({}, {}) for phase in PHASES}
    families = set()
    for group in fixture["groups"]:
        phase, family = group["partition"], "proof-first-" + group["family"]
        if family in families:
            raise ValueError("reused_family")
        families.add(family)
        requests, references = output[phase]
        events = tuple(_freeze(event_for(family, i, row)) for i, row in enumerate(group["records"], 1))
        first = events[0]
        scope = DevelopmentData(first["incident_id"], first["tenant_id"], "train", "SYNTHETIC",
                                "synthetic", None, events)
        host = first["host"]
        here = f"on host {host} at {first['timestamp_utc']}"
        later = f"on host {host} at 2026-01-08T16:00:10+00:00"
        for case in group["cases"]:
            key = f"{family}-{case['id']}"
            if key in requests or not case["rationale"].strip():
                raise ValueError("invalid_reference_identity")
            text = case["claim"].format(here=here, later=later, wrong_host=here.replace(host, "unlisted-host"))
            cited = tuple(events[i - 1] for i in case.get("citations", range(1, len(events) + 1)))
            requests[key] = make_request(scope, key, text, tuple(event["evidence_id"] for event in cited))
            references[key] = {
                "label": {"S": S, "C": C, "I": I}[case["label"]], "rationale": case["rationale"],
                "source_sha256": {e["evidence_id"]: e["raw_sha256"] for e in cited},
                "lineage": family, "annotation": ANNOTATION,
            }
    for phase, (requests, refs) in output.items():
        if len(requests) != PHASES[phase] or {r["label"] for r in refs.values()} != {S, C, I}:
            raise ValueError(f"cohort_drift:{phase}")
    return output


def infer(requests, model, *, batch_size=6):
    original, views = compile_views(requests)
    proofs = {key: make_proof(request, original[key].baseline) for key, request in requests.items()}
    # NLI-only gets every actual source view used in either system, but never
    # the inferred rule direction or the hypothetical asserted-value premises.
    factual = {key: tuple(dict.fromkeys((*view[3], *(a.factual_pair for a in proofs[key].atoms))))
               for key, view in views.items()}
    used = {key: tuple(p for p in (*view[:3], *factual[key], *view[4], *proofs[key].alignment_pairs)
                       if p is not None) for key, view in views.items()}
    pairs = tuple(dict.fromkeys(pair for items in used.values() for pair in items))
    if len(pairs) > MAX_FORWARDS:
        raise ValueError("forward_budget_exceeded")
    receipts = dict(zip(pairs, model.scorer.scores(pairs, batch_size=batch_size), strict=True))

    def scores(pair):
        return receipts[pair]["scores"] if pair is not None else None

    rows = {}
    for key, (whole, graph, local, _, old_alignment) in views.items():
        proof = proofs[key]
        common = scores(whole), scores(graph), scores(local)
        old = v7_decide(proof.baseline, *common)
        v8 = v8_decide(original[key], *common, tuple(map(scores, old_alignment)))
        structural = adjudicate(proof, old, (), learned=False)
        adaptive = adjudicate(proof, old, tuple(map(scores, proof.alignment_pairs)), learned=True)
        anchored = semantic_first(requests[key], *common[:2], mode="anchored")
        match = old.matched_ml or I
        votes = tuple(nli_label(scores(pair), minimum=MINIMUM, margin=MARGIN) for pair in factual[key])
        if match == I and votes and all(vote in {S, C} for vote in votes):
            match = C if C in votes else S
        rows[key] = {
            "arms": {V7: old.label, V8: v8.label, EXACT: structural.label, HYBRID: adaptive.label,
                     MATCHED: match, "semantic-first-anchored": anchored.research_verdict,
                     "legacy-source-gate": analyze(requests[key]).legacy_direction or I},
            "planner": proof.status, "decision": adaptive.reason,
            "baseline_state": proof.baseline.state,
            "complete_functional_binding": bool(proof.atoms),
            "invoked_adaptive_alignment": bool(proof.alignment_pairs),
            "learned_votes": [nli_label(scores(pair), minimum=MINIMUM, margin=MARGIN)
                              for pair in proof.alignment_pairs],
            "technical_failure": any((old.technical_failure, v8.technical_failure, adaptive.technical_failure,
                                      None in votes)),
            "eligibility_change": adaptive.operational_fact_eligible != old.operational_fact_eligible,
            "missing_proof": adaptive.label in {S, C} and not (
                adaptive.reason in {"LEARNED_REPORTING_ALIGNMENT", "COMPLETE_EXACT_PROOF"} and proof.atoms
                or old.label == adaptive.label and (
                    proof.baseline.rules_verdict == old.label or proof.baseline.local_direction == old.label)),
            "receipts": [{"view_sha256": digest(pair), **receipts[pair]} for pair in dict.fromkeys(used[key])],
        }
    return rows, {"forwards": sum(r["model_called"] for r in receipts.values()), "requested": len(pairs),
                  "over_budget": sum(r["over_budget_abstained"] for r in receipts.values()),
                  "max_tokens": max(r["input_tokens"] for r in receipts.values())}


def summarize(rows, refs):
    arms = next(iter(rows.values()))["arms"]
    return {
        "metrics": metrics_for(rows, refs),
        "paired_to_adaptive": {arm: transition(rows, refs, arm, HYBRID) for arm in arms if arm != HYBRID},
        "s_c_abstentions": {arm: sum(r["arms"][arm] == I and refs[k]["label"] != I for k, r in rows.items())
                            for arm in arms},
        "prediction_distribution": {arm: dict(Counter(r["arms"][arm] for r in rows.values())) for arm in arms},
        "planner_reasons": dict(Counter(r["planner"] for r in rows.values())),
        "decision_reasons": dict(Counter(r["decision"] for r in rows.values())),
        "baseline_parser_unresolved": sum(r["baseline_state"] == PARSER_UNRESOLVED for r in rows.values()),
        "complete_functional_bindings": sum(r["complete_functional_binding"] for r in rows.values()),
        "learned_invocations": sum(r["invoked_adaptive_alignment"] for r in rows.values()),
        "technical_failures": sum(r["technical_failure"] for r in rows.values()),
        "missing_proof": sum(r["missing_proof"] for r in rows.values()),
        "eligibility_changes": sum(r["eligibility_change"] for r in rows.values()),
    }


def checks(report, stats, rows, refs):
    metrics = report["metrics"][HYBRID]
    classes = metrics["per_class"]
    comparison = report["paired_to_adaptive"]
    return {
        "accuracy_90_and_macro_f1_90": (metrics["accuracy"] >= .90
                                         and metrics["full_class_macro_f1"] >= .90),
        "supported_precision_95": (classes[S]["precision"]["value"] or 0) >= .95,
        "each_recall_90": all(classes[label]["recall"]["value"] >= .90 for label in (S, C, I)),
        "fsr_and_fcr_below_5": all(metrics[key]["value"] < .05 for key in (
            "false_support", "false_contradiction")),
        "no_missing_proof_failures_or_eligibility_changes": not any(
            (report["missing_proof"], report["technical_failures"], stats["over_budget"],
             report["eligibility_changes"])),
        "positive_net_vs_exact_v7_and_matched": all(comparison[arm]["net_correct"] > 0
                                                    for arm in (EXACT, V7, MATCHED)),
        "learned_correct_s_and_c": all(any(r["decision"] == "LEARNED_REPORTING_ALIGNMENT"
            and r["arms"][EXACT] != label and r["arms"][HYBRID] == refs[k]["label"] == label
            for k, r in rows.items()) for label in (S, C)),
        "no_new_false_s_c_vs_rules_or_v7": not any(comparison[arm][k]
            for arm in (EXACT, V7) for k in ("false_supports_introduced", "false_contradictions_introduced")),
        "no_lost_correct_vs_v7": not comparison[V7]["correct_to_wrong"],
    }


def parity(requests, model, recorded):
    measurements = []
    for width in (1, 4):
        keys = tuple(requests)[:width]
        for iteration in range(4):
            selected = keys if iteration % 2 == 0 else keys[::-1]
            tick = perf_counter()
            rows, stats = infer({key: requests[key] for key in selected}, model, batch_size=(1, 6)[iteration % 2])
            changes = []
            for key, row in rows.items():
                old = recorded[key]
                if (row["arms"], row["decision"]) != (old["arms"], old["decision"]):
                    raise ValueError("prediction_parity_failed")
                for a, b in zip(row["receipts"], old["receipts"], strict=True):
                    if (a["view_sha256"], a["input_tokens"]) != (b["view_sha256"], b["input_tokens"]):
                        raise ValueError("feature_parity_failed")
                    changes.extend(abs(a["scores"][label] - b["scores"][label]) for label in (S, C, I))
            delta = max(changes)
            if delta > 1e-4:
                raise ValueError("score_parity_failed")
            measurements.append({"claims": width, "iteration": iteration + 1,
                                 "wall_seconds": perf_counter() - tick, "max_score_delta": delta, **stats})
    return measurements


def run(phase, out, optimization):
    requests, refs = cohorts()[phase]
    checkpoint = ROOT / "experiments/phase4_v5_candidate_lock_20261203.json"
    modern = read(checkpoint)["models"]["modernbert"]
    pinned(LOCK, LOCK_PIN)
    for name, pin in modern["file_sha256"].items():
        pinned(Path(modern["path"]) / name, pin)
    opt_pin = None
    if phase == "selection":
        if optimization is None:
            raise ValueError("optimization_manifest_required")
        manifest = read(optimization)
        pinned(optimization.parent / "results.json", manifest["files_sha256"]["results.json"])
        if read(optimization.parent / "results.json")["phase"] != "optimization":
            raise ValueError("optimization_receipt_required")
        opt_pin = sha(optimization)
    source_paths = (*sorted((ROOT / "src").rglob("*.py")), *sorted((ROOT / "scripts").glob("course_*.py")))
    write_new(out / "design.json", {
        "scope": "D052_AUTHORED_DEVELOPMENT_ONLY_NOT_GOLD", "phase": phase, "cases": len(requests),
        "request_sha256": digest({k: request_digest(r) for k, r in requests.items()}),
        "reference_sha256": digest(refs), "fixture_sha256": sha(FIXTURES),
        "proposal_sha256": sha(DESIGN), "optimization_manifest_sha256": opt_pin,
        "source_sha256": {p.relative_to(ROOT).as_posix(): sha(p) for p in source_paths},
        "model_weights_and_tokenizer_sha256": modern["file_sha256"], "model_lock_sha256": model_digest(),
        "local_thresholds": (MINIMUM, MARGIN), "max_forward_pairs": MAX_FORWARDS,
    })
    with MemoryProbe() as memory:
        tick = perf_counter()
        model = Model()
        cold = perf_counter() - tick
        tick = perf_counter()
        rows, stats = infer(requests, model)
        wall = perf_counter() - tick
    write_new(out / "predictions.json", rows)
    write_new(out / "prediction-seal.json", {"sha256": sha(out / "predictions.json")})
    report = summarize(rows, refs)
    guards = checks(report, stats, rows, refs)
    guards["cohort_wall_budget"] = wall <= MAX_COHORT_SECONDS
    measurements = parity(requests, model, rows) if phase == "selection" else []
    pinned(LOCK, LOCK_PIN)
    write_new(out / "results.json", {"phase": phase, "report": report, "compute": stats,
                                     "guards": guards, "screen_pass": all(guards.values()),
                                     "cold_seconds": cold, "cohort_wall_seconds": wall,
                                     "runtime_parity": measurements, "memory": memory.record,
                                     "prediction_seal_sha256": sha(out / "prediction-seal.json")})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print(phase, len(rows), stats, guards, flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--optimization-manifest", type=Path)
    args = parser.parse_args()
    run(args.phase, private_folder(args.output), args.optimization_manifest)
