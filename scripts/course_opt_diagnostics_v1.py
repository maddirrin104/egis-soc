"""Replay four already-exposed diagnostic populations with the frozen candidate."""
from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path

from course_natural_score_v1 import FROZEN_FACTS_PIN, claims_for, load_generation, source_snapshot
from course_opt_generate_v1 import BASE, DATASET, DATASET_PIN
from course_opt_score_v1 import request_for, rq1_metrics
from course_rq12_v1 import jsonl, load_cases, make_request
from course_socbed_v1 import pinned, read, sha
from dataset_sprint_diagnostic import CASE_PIN, CASES, label_free_inputs, requests
from egis_soc.course_optimization_verifier_v1 import verify
from egis_soc.operational_runtime import load_source
from egis_soc.pds01.semantic_rules_v6 import SemanticRules
from egis_soc.w8_actual import LocalOnlyNLIBackend
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

GENERATION_PIN = "b9ce478130cfb9ad5183efe93be558593b6179646e81006eb6c0eec3e8c9341c"
DRAFT_PIN = "3d007587f1ba314cc7d84cc83421511914e9d8ab56346f5803f81f09c2e876d3"
HISTORICAL_SCORE_PIN = "5a2fabf1d9c51f1f293f301b819b83ea6c598052adb214ace956985edb834d76"


def source_file(root, manifest, pin, child):
    pins = read(pinned(root / manifest, pin))["files_sha256"]
    return pinned(root / child, pins[child])


def pds_inputs(rows):
    current, data = None, None
    for row in rows:
        if row["case"] != current:
            current, data = row["case"], load_source(row["case"])
        ids = row["citation_ids"]
        events = tuple(data.resolve(eid, incident_id=data.incident_id, tenant_id=data.tenant_id) for eid in ids)
        from egis_soc.offline_v6 import digest
        if [digest(event) for event in events] != row["evidence_sha256"]:
            raise ValueError("historical_draft_source_continuity_failed")
        yield request_for(replace(data, events=events), row["pair_id"], {"text": row["claim"], "citation_ids": ids})


def natural_inputs():
    root = BASE / "course-natural-generation-v1-20261206-01"
    attempts, _ = load_generation(root, GENERATION_PIN)
    for stem, (receipt, snapshot, draft) in attempts.items():
        if receipt["baseline_arm"] == "S1":
            data = source_snapshot(snapshot, "S1")
            for cid, row in claims_for(stem, draft):
                yield request_for(data, cid, row)


def measure(pop, incoming, references, model, rules, folder):
    predictions = {}
    for item in incoming:
        cid = item.pair.pair_id
        if cid in predictions:
            raise ValueError("historical_regression_duplicate_pair")
        predictions[cid] = verify(item, model, rules)
    write_new(folder / f"{pop}-predictions.json", predictions)
    label_map = references()
    if predictions.keys() != label_map.keys():
        raise ValueError("historical_denominator_changed")
    stats = rq1_metrics(predictions, label_map)
    ml_delta = [key for key, row in predictions.items() if row["arms"]["V0"] != row["arms"]["V3"]]
    print(pop, "forwards", len(predictions), "ML verdict changes", len(ml_delta), flush=True)
    return {"forwards": len(predictions), "metrics": stats, "ml_changes": len(ml_delta),
            "correct_ml_changes": sum(predictions[c]["arms"]["V3"] == label_map[c]["label"] for c in ml_delta)}


def run(folder, lock):
    import torch

    specification = read(lock)
    for relative, pin in specification["code_sha256"].items():
        pinned(Path(relative), pin)
    torch.set_num_threads(4)
    draft = BASE / "rq12-draft-evaluation-20261206-01"
    course = BASE / "course-eval-freeze-v1-20261206-02"
    scoring = BASE / "course-natural-scoring-v1-20261206-01"
    result = {}
    with MemoryProbe() as memory:
        model, rules = LocalOnlyNLIBackend(), SemanticRules()
        rows = jsonl(source_file(course, "freeze.json", FROZEN_FACTS_PIN, "rq1-inputs.jsonl"))
        cases = load_cases(DATASET, DATASET_PIN)
        result["SOCBED-controlled-200"] = measure("socbed200",
            (make_request(cases[row["incident_id"]][1], row) for row in rows),
            lambda: {row["pair_id"]: {"label": row["reference_label"]} for row in jsonl(
                source_file(course, "freeze.json", FROZEN_FACTS_PIN, "validation-pairs.jsonl"))},
            model, rules, folder)
        rows = read(source_file(draft, "manifest.json", DRAFT_PIN, "rq1-inputs.json"))
        result["PDS-exposed-20"] = measure("pds20", pds_inputs(rows),
            lambda: {row["pair_id"]: {"label": row["label"]} for row in read(
                source_file(draft, "manifest.json", DRAFT_PIN, "rq1-references.json"))},
            model, rules, folder)
        score_lock = read(source_file(scoring, "manifest.json", HISTORICAL_SCORE_PIN, "score-lock.json"))
        result["natural-exposed-36"] = measure("natural36", natural_inputs(),
            lambda: {cid: {"label": ref["reference_label"]} for cid, ref in read(pinned(
                BASE / "course-natural-references-v1-20261206-01" / "references.json",
                score_lock["references_sha256"]))["rows"].items() if "-s1-" in cid},
            model, rules, folder)
        result["PDS-weak-exposed-150"] = measure("pds150",
            (request for request, _ in requests(label_free_inputs())),
            lambda: {row["pair_id"]: {"label": row["label"]} for row in read(
                source_file(CASES, "manifest.json", CASE_PIN, "cases-with-weak-references.json"))},
            model, rules, folder)
    write_new(folder / "regression-diagnostics.json", {"scope": "EXPOSED_NOT_GOLD_REGRESSION",
              "locked_candidate_sha256": sha(lock), "memory": memory.record, "populations": result})
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--lock", required=True, type=Path)
    args = parser.parse_args()
    run(private_folder(args.output), args.lock)
