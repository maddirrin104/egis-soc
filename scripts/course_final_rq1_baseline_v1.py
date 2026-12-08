"""Verify the previous predictions from their seals; output aggregates only."""
from argparse import ArgumentParser
from pathlib import Path

from course_final_rq1_experiment_v1 import (
    BASE, LOCK, LOCK_PIN, OLD_EVAL, OLD_EVAL_PIN, SPLIT, SPLIT_PIN, corpus_contract, refs_from,
)
from course_final_rq1_train_v1 import training_data
from course_rq12_v1 import jsonl
from course_semantic_bench_v1 import file_from, metrics_for
from course_semantic_evaluate_v1 import exact_replays
from course_semantic_gate_audit_v1 import audit
from course_socbed_v1 import pinned, read, sha
from operational_readiness import file_pins, private_folder, write_new

AGGREGATE = Path("experiments/course-semantic-verification-results-v2-20261207.json")
AGGREGATE_PIN = "18b2012aca4c282b438e96ca2f47c255b217826c2b83cef5aab8ba781b306795"
CLOSEOUT = BASE / "course-semantic-acceptance-v2-20261207-01"
CLOSEOUT_PIN = "7974e4a5089139c609b3a56543d61c55f268e66960c559452641c46665097077"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = private_folder(args.output)
    previous = read(pinned(AGGREGATE, AGGREGATE_PIN))
    closure = read(pinned(CLOSEOUT / "manifest.json", CLOSEOUT_PIN))
    if closure["aggregate_v2_sha256"] != AGGREGATE_PIN or previous["source_artifact_sha256"]["evaluation"] != OLD_EVAL_PIN:
        raise ValueError("historical_aggregate_seal_mismatch")
    pinned(LOCK, LOCK_PIN)
    eval_files = read(pinned(OLD_EVAL / "manifest.json", OLD_EVAL_PIN))["files_sha256"]
    for name, checksum in eval_files.items():
        pinned(OLD_EVAL / name, checksum)
    historic = read(OLD_EVAL / "challenge-predictions.json")
    refs = refs_from("challenge")
    previous_gate = audit(historic, refs)
    for key in ("V2", "V3"):
        actual = previous_gate["scores"][key]
        archived = previous["populations"]["challenge"]["metrics"][key]
        if actual["confusion_matrix"] != archived["confusion_matrix"] or actual["n"] != 168:
            raise ValueError("historical_predictions_do_not_match_aggregate")
    subset = {r["pair_id"] for r in jsonl(file_from(SPLIT, SPLIT_PIN, "challenge-inputs.jsonl"))
              if r["kind"] in {"relation", "parent"}}
    hard = metrics_for({cid: historic[cid] for cid in subset}, refs)
    order = {r["pair_id"]: {"label": r["reference"]} for r in jsonl(OLD_EVAL / "citation-order-probe-references.jsonl")}
    order_scores = metrics_for(read(OLD_EVAL / "order_probe-predictions.json"), order)
    historical = {}
    for name, requests, read_refs in exact_replays():
        forecast = read(OLD_EVAL / f"{name}-predictions.json")
        if forecast.keys() != requests.keys():
            raise ValueError("historical_replay_roster_changed")
        historical[name] = metrics_for(forecast, read_refs())
    train, contract = training_data()
    data = jsonl(file_from(SPLIT, SPLIT_PIN, "development-inputs.jsonl"))
    contract.update(corpus_contract(train, data))
    write_new(out / "baseline.json", {"authoritative_aggregate_sha256": AGGREGATE_PIN, "evaluation_sha256": OLD_EVAL_PIN,
              "challenge": previous_gate, "semantic_hard": hard, "order_probe": order_scores, "historical": historical,
              "development_custody": contract, "deployment_lock_sha256": sha(LOCK),
              "scope": "aggregate replay only; no benchmark-indexed tuning or input joins"})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("Historical archived baseline verified", previous_gate["model_filter_changes_vs_gate_alone"], flush=True)


if __name__ == "__main__":
    main()
