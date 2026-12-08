
"""Freeze the development-selected challenger and replay immutable RQ1/RQ2 offline."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from course_final_rq1_experiment_v1 import rq2_replay
from course_prehomelab_evaluate_v1 import (
    EXPECTED, NEW_GEN_PIN, NEW_REF, NEW_REF_PIN, OLD_GEN_PIN, OLD_REF, OLD_REF_PIN,
    OLD_EVAL_PIN, SPLIT_PIN, fixed_roster, sources,
)
from course_semantic_bench_v1 import metrics_for
from course_semantic_first_v1 import LOCK_PIN, REVISION, require_selection_freeze, transition
from course_socbed_v1 import pinned, read, sha
from fasttrack_verifier import models
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from egis_soc.course_proof_compatibility_v3 import analyze
from egis_soc.course_semantic_first_v1 import adjudicate, combined_label, prepare, sound_direction
from egis_soc.course_semantic_verifier_v1 import NliScorer
from egis_soc.operational_runtime import ROOT, digest

I = "insufficient"


def sealed_result(folder, pin, member):
    files = read(pinned(folder / "manifest.json", pin))["files_sha256"]
    return read(pinned(folder / member, files[member]))


def selection_checks(selection):
    verdicts = selection["metrics"]["anchored"]
    contrasts = selection["challenger_transitions"]["anchored"]
    matched = contrasts["combined-ml"]
    rules = contrasts["rules-extended"]
    return {
        "positive_vs_exact_rules": rules["net_correct"] > 0,
        "positive_vs_matched_ml": matched["net_correct"] > 0,
        "matched_ml_no_added_false_supports": matched["false_supports_introduced"] == 0,
        "matched_ml_no_added_false_contradictions": matched["false_contradictions_introduced"] == 0,
        "semantic_S_and_C": all(verdicts["per_class"][label]["recall"]["numerator"] >
                                 selection["metrics"]["rules-extended"]["per_class"][label]["recall"]["numerator"]
                                 for label in ("supported", "contradicted")),
        "no_added_operational_permissions": selection["new_operational_permissions"] == 0,
        "all_forwards": selection["semantic_forwards"] == selection["graph_forwards"] == verdicts["n"],
    }


def freeze(out, selection_folder, selection_pin, dev_freeze, dev_pin):
    config = require_selection_freeze(dev_freeze, dev_pin)
    metadata = sealed_result(selection_folder, selection_pin, "suite-receipt.json")
    selection = sealed_result(selection_folder, selection_pin, "results.json")
    if (selection["partition"] != "selection" or metadata["selection_freeze_sha256"] != dev_pin
            or selection["resources"]["revision"] != REVISION):
        raise ValueError("sealed_development_selection_mismatch")
    checks = selection_checks(selection)
    if not all(checks.values()):
        raise ValueError(f"development_candidate_not_selected:{checks}")
    source_hashes = config["source_sha256"] | sources() | {
        Path(__file__).relative_to(ROOT).as_posix(): sha(Path(__file__)),
    }
    candidate = {
        "id": "course-semantic-first-anchored-v1", "source_sha256": source_hashes,
        "development_contender_freeze_sha256": dev_pin, "selection_sha256": selection_pin,
        "selection_checks": checks, "model_id": "tasksource/ModernBERT-base-nli", "revision": REVISION,
        "deployment_lock_sha256": LOCK_PIN, "default_activation": False, "research_only": True,
        "feature_contract": "identical legacy relation and graph pair consumed by V2 and V3; calibrated diagnostic not promoted",
        "frozen_rosters": {"split": SPLIT_PIN, "legacy": OLD_EVAL_PIN, "latest_generation": NEW_GEN_PIN,
                           "latest_references": NEW_REF_PIN, "historical_generation": OLD_GEN_PIN,
                           "historical_references": OLD_REF_PIN},
    }
    write_new(out / "candidate-freeze.json", candidate)


class Model:
    def __init__(self):
        import torch

        backend = models().backend
        if backend.spec.revision != REVISION:
            raise ValueError("model_revision_drift")
        torch.set_num_threads(6)
        self.scorer = NliScorer.modern(backend)

    def infer(self, cases):
        if not cases:
            return {}
        inputs = {key: prepare(req) for key, req in cases.items()}
        pairs = [(getattr(inputs[key], profile), req.pair.claim) for profile in ("legacy", "graph")
                 for key, req in cases.items()]
        scores = list(self.scorer.scores(pairs, batch_size=6))
        width = len(cases)
        result = {}
        for key, legacy, graph in zip(cases, scores[:width], scores[width:], strict=True):
            req = cases[key]
            finding = analyze(req)
            proof = finding.analysis.proof
            witness = sound_direction(req, finding)
            result[key] = {
                "legacy_input_sha256": digest((inputs[key].legacy, req.pair.claim)),
                "graph_input_sha256": digest((inputs[key].graph, req.pair.claim)),
                "proof": asdict(proof), "semantic": legacy, "graph_semantic": graph,
                "parser_path": finding.parsing_path, "evidence_ids": req.citation_ids,
                "arms": {"V0": proof.label if proof.label != I else witness.verdict if witness else I,
                         "V2": combined_label(legacy["scores"], graph["scores"]) or I,
                         "V3": I, "legacy-source-gate": finding.legacy_direction or I},
            }
            decision = asdict(adjudicate(req, legacy["scores"], graph["scores"], mode="anchored"))
            result[key].update(decision)
            result[key]["scope_failure"] = False
            result[key]["arms"]["V3"] = decision["research_verdict"]
        return result


def report(rows, refs):
    if rows.keys() != refs.keys():
        raise ValueError("retrospective_prediction_denominator_drift")
    unresolved = {key: row for key, row in rows.items() if row["arms"]["V0"] == I}
    return {
        "metrics": metrics_for(rows, refs),
        "attribution": {name: transition(rows, refs, arm, "V3") for name, arm in (
            ("strong-rules", "V0"), ("matched-ml", "V2"), ("legacy-source-gate", "legacy-source-gate"),
        )},
        "unresolved_metrics": metrics_for(unresolved, {key: refs[key] for key in unresolved}),
        "review_routing": dict(Counter(row["reason"] for row in rows.values())),
        "failure_counts": {key: sum(row[key] for row in rows.values()) for key in ("technical_failure", "scope_failure")},
        "rule_direction": dict(Counter(row["arms"]["V0"] for row in rows.values())),
        "parser_paths": dict(Counter(row["parser_path"] for row in rows.values())),
        "operational_eligible": sum(row["operational_fact_eligible"] for row in rows.values()),
        "legacy_forwards": sum(row["semantic"]["model_called"] for row in rows.values()),
        "graph_forwards": sum(row["graph_semantic"]["model_called"] for row in rows.values()),
    }


def replay(out, candidate, candidate_pin):
    config = read(pinned(candidate, candidate_pin))
    if (config["revision"] != REVISION or not config["research_only"] or config["default_activation"]
            or config["deployment_lock_sha256"] != LOCK_PIN or not all(config["selection_checks"].values())):
        raise ValueError("candidate_not_frozen")
    pinned(ROOT / "experiments/course-natural-homelab-lock-v2.json", LOCK_PIN)
    for member, checksum in config["source_sha256"].items():
        pinned(ROOT / member, checksum)
    write_new(out / "evaluation-design.json", {
        "freeze_sha256": candidate_pin, "scope": "EXPOSED_RETROSPECTIVE_ENGINEERING_ONLY",
        "expected_counts": EXPECTED, "frozen_rosters": config["frozen_rosters"],
        "no_reference_at_inference": True, "source_code_modified_after_development_selection": False,
        "rq3": "DEFERRED", "live": "NOT RUN",
    })
    predictions, timings = {}, {}
    with MemoryProbe() as memory:
        start = perf_counter()
        model = Model()
        load_seconds = perf_counter() - start
        roster, hard, new, old = fixed_roster()
        for name, requests, _ in roster:
            if len(requests) != EXPECTED[name]:
                raise ValueError(f"frozen_population_changed:{name}")
            start = perf_counter()
            predictions[name] = model.infer(requests)
            timings[name] = perf_counter() - start
            path = out / f"{name}-predictions.json"
            write_new(path, predictions[name])
            write_new(out / f"{name}-checkpoint.json", {"freeze_sha256": candidate_pin,
                      "prediction_sha256": sha(path), "count": len(predictions[name]), "seconds": timings[name]})
            print(name, len(requests), f"{timings[name]:.2f}s", flush=True)
        write_new(out / "rq1-prediction-seal.json", {"files_sha256": file_pins(out)})
        metrics = {name: report(predictions[name], refs()) for name, _, refs in roster}
        challenge_refs = roster[0][2]()
        if len(hard) != 60 or not hard <= set(challenge_refs):
            raise ValueError("semantic_hard_roster_drift")
        metrics["semantic_hard"] = report({k: predictions["challenge"][k] for k in hard},
                                          {k: challenge_refs[k] for k in hard})
        write_new(out / "rq1-results.json", {"populations": metrics, "seconds_by_population": timings})
        rq2 = {
            "latest": rq2_replay(new, predictions["new_natural"], model, out / "rq2-latest",
                                 NEW_REF, NEW_REF_PIN, NEW_GEN_PIN),
            "historical": rq2_replay(old, predictions["natural18"], model, out / "rq2-historical",
                                     OLD_REF, OLD_REF_PIN, OLD_GEN_PIN),
        }
    write_new(out / "retrospective-results.json", {
        "freeze_sha256": candidate_pin, "populations": metrics, "rq2": rq2, "seconds_by_population": timings,
        "model_load_seconds": load_seconds, "memory": memory.record, "deployment_lock_sha256": LOCK_PIN,
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "replay"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--dev-freeze", type=Path)
    parser.add_argument("--dev-pin")
    args = parser.parse_args()
    folder = private_folder(args.output)
    if args.phase == "freeze":
        freeze(folder, args.input, args.pin, args.dev_freeze, args.dev_pin)
    else:
        replay(folder, args.input, args.pin)
