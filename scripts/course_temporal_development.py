"""Run and seal one matched temporal development population, offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from time import perf_counter

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, model_digest
from course_proof_first_development import EXACT, HYBRID, checks, infer as prior_infer, parity, summarize
from course_semantic_first_v1 import ANNOTATION, event_for
from course_socbed_v1 import pinned, read, sha
from course_verifier_recovery_v8_development import compile_views
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.course_temporal_composition import prove
from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.operational_runtime import ROOT, digest, make_request
from egis_soc.pds01.evidence_nli_compact_v1 import request_digest
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new


DESIGN = ROOT / "docs/course-rq1-rq2-temporal-authorization-v2.md"
DESIGN_PIN = "7dae8853845390a4b7efe1db9a94284dffb294fca02df8be199681d58c4b8211"
FIXTURES = ROOT / "experiments/course-temporal-fixtures-v1.json"
PRIOR = "prior-adaptive"
PHASES = {"optimization": (8, 6), "selection": (24, 16)}


def population(phase, cycle=1):
    source = FIXTURES if cycle == 1 else FIXTURES.with_name("course-temporal-fixtures-cycle-2-v1.json")
    doc = read(source)
    if doc["schema"] != "course-temporal-fixtures-v1" or doc["annotation"] != ANNOTATION:
        raise ValueError("invalid_fixture_contract")
    all_families = [g["family"] for g in doc["groups"]]
    if len(all_families) != len(set(all_families)):
        raise ValueError("reused_fixture_lineage")
    grouped = [g for g in doc["groups"] if g["partition"] == phase]
    groups, temporal = PHASES[phase]
    if len(grouped) != groups or sum(g["dimension"].startswith("temporal-") for g in grouped) != temporal:
        raise ValueError("invalid_population_composition")
    requests, refs = {}, {}
    for group in grouped:
        family = f"temporal-c{cycle}-{group['family']}"
        events, positions = [], {}
        for position, row in enumerate(group["records"], 1):
            event = event_for(family, position, (row["kind"], row["fields"], 0))
            del event["raw_sha256"]
            event["timestamp_utc"] = "2026-03-15T13:20:" + row["at"] + "+00:00"
            if row.get("remote"):
                event["host"] += "-other"
            if "domain" in row:
                event["clock_domain"] = row["domain"]
            if "stampKind" in row:
                event["timestamp_kind"] = row["stampKind"]
            events.append(_freeze(event | {"raw_sha256": digest(event)}))
            positions[f"ts{position}"] = event["timestamp_utc"]
            positions[f"loc{position}"] = f"on host {event['host']} at {event['timestamp_utc']}"
        first = events[0]
        positions.update(h=first["host"], host=f"on host {first['host']}", sec5="2026-03-15T13:20:05+00:00")
        data = DevelopmentData(first["incident_id"], first["tenant_id"], "train", "SYNTHETIC",
                               "synthetic", None, tuple(events))
        if Counter(case["label"] for case in group["cases"]) != {"S": 1, "C": 1, "I": 1}:
            raise ValueError("unbalanced_fixture_family")
        for number, case in enumerate(group["cases"], 1):
            record_ids = case.get("cites", range(1, len(events) + 1))
            if any(not 1 <= position <= len(events) for position in record_ids) or not case["reason"].strip():
                raise ValueError("invalid_reference_provenance")
            cited = [events[position - 1] for position in record_ids]
            key = f"{family}-{number}"
            requests[key] = make_request(data, key, case["claim"].format(**positions),
                                         tuple(e["evidence_id"] for e in cited))
            refs[key] = {"label": {"S": S, "C": C, "I": I}[case["label"]],
                         "rationale": case["reason"], "dimension": group["dimension"],
                         "source_sha256": {e["evidence_id"]: e["raw_sha256"] for e in cited},
                         "lineage": family, "annotation": ANNOTATION}
    return requests, refs, source


def infer(requests, model, *, batch_size=6):
    # Run unchanged reference arms using their real, shared model inputs.
    rows, stats = prior_infer(requests, model, batch_size=batch_size)
    plans, _ = compile_views(requests)
    for key, request in requests.items():
        row = rows[key]
        row["arms"][PRIOR] = row["arms"][HYBRID]
        proof = prove(request, plans[key].baseline)
        row["temporal"] = None if proof is None else {
            "reason": proof.reason, "resolved_operands": proof.resolved, "witnesses": proof.witnesses,
        }
        if proof is None or row["technical_failure"]:
            continue
        row["arms"][HYBRID] = row["arms"][EXACT] = proof.label
        row["decision"] = proof.reason
        row["missing_proof"] = proof.label in {S, C} and (
            len(set(proof.witnesses)) != 2 or not set(proof.witnesses) <= set(request.citation_ids))
    return rows, stats


def score(rows, refs, stats):
    report = summarize(rows, refs)
    gates = checks(report, stats, rows, refs)
    paired = report["paired_to_adaptive"][PRIOR]
    gates["positive_net_vs_exact_v7_and_matched"] &= paired["net_correct"] > 0
    gates["no_lost_correct_vs_v7"] &= paired["correct_to_wrong"] == 0
    gates["no_new_false_s_c_vs_rules_or_v7"] &= not (
        paired["false_supports_introduced"] or paired["false_contradictions_introduced"])
    temporal = {k: r for k, r in rows.items() if refs[k]["dimension"].startswith("temporal-")}
    recognized = [r["temporal"] for r in temporal.values() if r["temporal"] is not None]
    report["temporal"] = {
        "cases": len(temporal), "recognized": len(recognized),
        "uniquely_resolved_operands": sum(p["resolved_operands"] for p in recognized),
        "operand_denominator": 2 * len(temporal),
        "complete": sum(bool(p["witnesses"]) for p in recognized),
        "reasons": dict(Counter(p["reason"] for p in recognized)),
        "correct_by_arm": {arm: sum(r["arms"][arm] == refs[k]["label"] for k, r in temporal.items())
                           for arm in next(iter(temporal.values()))["arms"]},
    }
    errors = Counter((refs[k]["dimension"], refs[k]["label"], r["arms"][HYBRID], r["decision"])
                     for k, r in rows.items() if r["arms"][HYBRID] != refs[k]["label"])
    report["errors"] = [{"dimension": k[0], "reference": k[1], "prediction": k[2],
                         "reason": k[3], "count": n} for k, n in errors.items()]
    return report, gates


def existing_regressions():
    """Check the added route against sealed same-input older development only."""
    from course_final_rq1_closeout_v1 import verify_folder
    from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN, refs_from
    from course_integrated_hybrid_diagnostic_v1 import diagnostic_roster
    from course_proof_first_closeout import BASE, OLD_V8_PIN, existing_development
    from course_semantic_bench_v1 import immutable_requests

    old = BASE / "course-verifier-recovery-v8-20261208-01"
    if verify_folder(old) != OLD_V8_PIN:
        raise ValueError("development_receipt_drift")
    existing_development(old)
    groups = diagnostic_roster()
    requests, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    groups["development-168"] = requests, refs_from("development")
    summary = {}
    for name, (requests, refs) in groups.items():
        previous = read(old / f"{name}-predictions.json")
        original, _ = compile_views(requests)
        counts = Counter(pairs=len(requests), recognized=0, correct_to_wrong=0, wrong_to_correct=0)
        for key, request in requests.items():
            proof = prove(request, original[key].baseline)
            if proof is not None:
                before = previous[key]["arms"]["v8-source-bound-hybrid"]
                expected = refs[key]["label"]
                counts["recognized"] += 1
                counts["correct_to_wrong"] += before == expected and proof.label != expected
                counts["wrong_to_correct"] += before != expected and proof.label == expected
        summary[name] = dict(counts)
    return summary


def run(phase, cycle, output, optimization):
    pinned(DESIGN, DESIGN_PIN)
    pinned(LOCK, LOCK_PIN)
    model_lock = ROOT / "experiments/phase4_v5_candidate_lock_20261203.json"
    modern = read(model_lock)["models"]["modernbert"]
    for name, pin in modern["file_sha256"].items():
        pinned(Path(modern["path"]) / name, pin)
    requests, refs, source = population(phase, cycle)
    paths = (*sorted((ROOT / "src").rglob("*.py")), *sorted((ROOT / "scripts").glob("course_*.py")))
    source_pins = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    if phase == "selection":
        if optimization is None:
            raise ValueError("optimization_manifest_required")
        manifest = read(optimization)
        previous = read(pinned(optimization.parent / "design.json", manifest["files_sha256"]["design.json"]))
        retained = read(pinned(optimization.parent / "results.json", manifest["files_sha256"]["results.json"]))
        if (retained["phase"] != "optimization" or retained["cycle"] != cycle
                or previous["source_sha256"] != source_pins or previous["fixture_sha256"] != sha(source)):
            raise ValueError("selection_snapshot_must_match_optimization")
    write_new(output / "design.json", {
        "phase": phase, "cycle": cycle, "fixture_sha256": sha(source), "proposal_sha256": DESIGN_PIN,
        "source_sha256": source_pins, "request_sha256": digest({k: request_digest(r) for k, r in requests.items()}),
        "reference_sha256": digest(refs), "model_lock_sha256": model_digest(),
        "model_and_tokenizer_sha256": modern["file_sha256"],
        "model_max_pairs": 320, "local_policy": [.80, .20],
        "optimization_manifest_sha256": sha(optimization) if optimization else None,
        "class_counts": dict(Counter(r["label"] for r in refs.values())),
        "case_dimensions": dict(Counter(r["dimension"] for r in refs.values())),
    })
    with MemoryProbe() as memory:
        tick = perf_counter()
        model = Model()
        cold = perf_counter() - tick
        tick = perf_counter()
        rows, stats = infer(requests, model)
        duration = perf_counter() - tick
    write_new(output / "predictions.json", rows)
    write_new(output / "prediction-seal.json", {"sha256": sha(output / "predictions.json")})
    report, gates = score(rows, refs, stats)
    gates["cohort_wall_budget"] = duration <= 480
    # Reuse the established parity routine with the new inference path.
    probes, temporal_parity = [], []
    if phase == "selection":
        probes = parity({k: r for k, r in requests.items() if rows[k]["temporal"] is None}, model, {
            key: (row | {"arms": {k: v for k, v in row["arms"].items() if k != PRIOR}})
            for key, row in rows.items() if row["temporal"] is None
        })
        for width in (1, 4):
            keys = tuple(k for k, r in rows.items() if r["temporal"] is not None)[:width]
            tick = perf_counter()
            observed, probe = infer({k: requests[k] for k in reversed(keys)}, model, batch_size=1)
            deltas = []
            for key in keys:
                before, after = rows[key], observed[key]
                if any(before[field] != after[field] for field in ("arms", "decision", "temporal")):
                    raise ValueError("temporal_proof_batch_parity_failed")
                for a, b in zip(before["receipts"], after["receipts"], strict=True):
                    if (a["view_sha256"], a["input_tokens"]) != (b["view_sha256"], b["input_tokens"]):
                        raise ValueError("temporal_feature_parity_failed")
                    deltas.extend(abs(a["scores"][label] - b["scores"][label]) for label in (S, C, I))
            difference = max(deltas)
            if difference > 1e-4:
                raise ValueError("temporal_score_parity_failed")
            temporal_parity.append({"claims": width, "wall_seconds": perf_counter() - tick,
                                    "max_score_delta": difference, **probe})
    older = existing_regressions()
    pinned(LOCK, LOCK_PIN)
    write_new(output / "results.json", {"phase": phase, "cycle": cycle, "report": report,
              "guards": gates, "screen_pass": all(gates.values()),
              "prohibited_older_regressions": sum(r["correct_to_wrong"] for r in older.values()),
              "older_development": older, "compute": stats, "parity": probes, "temporal_parity": temporal_parity,
              "cold_seconds": cold, "wall_seconds": duration, "memory": memory.record})
    write_new(output / "manifest.json", {"files_sha256": file_pins(output)})
    print(phase, cycle, report["metrics"][HYBRID]["confusion_matrix"], stats, gates, flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--cycle", type=int, choices=(1, 2), default=1)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--optimization-manifest", type=Path)
    args = parser.parse_args()
    run(args.phase, args.cycle, private_folder(args.output), args.optimization_manifest)
