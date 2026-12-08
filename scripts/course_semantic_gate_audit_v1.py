"""Post-lock attribution using sealed traces; neither predictions nor thresholds change."""
from argparse import ArgumentParser
from pathlib import Path

from course_rq12_v1 import jsonl
from course_semantic_bench_v1 import file_from, metrics_for
from course_socbed_v1 import read, sha
from operational_readiness import file_pins, private_folder, write_new


def audit(predictions, refs):
    if predictions.keys() != refs.keys():
        raise ValueError("ablation_reference_scope_changed")
    rows = {}
    for cid, decision in predictions.items():
        rule_only = decision["arms"]["V0"]
        bound = decision["bound_semantic_direction"] or rule_only
        rows[cid] = {"arms": {"V0": rule_only, "source_gate_without_model": bound,
                             "V2": decision["arms"]["V2"], "V3": decision["arms"]["V3"]}}
    metrics = metrics_for(rows, refs)
    benefit = count_changes(rows, refs)
    return {"scores": metrics, "model_filter_changes_vs_gate_alone": benefit}


def count_changes(rows, refs):
    result = dict.fromkeys(("net_correct", "helpful", "harmful", "changed"), 0)
    for cid, row in rows.items():
        arms = row["arms"]
        before, after = arms["source_gate_without_model"], arms["V3"]
        if before == after:
            continue
        result["changed"] += 1
        actual = refs[cid]["label"]
        result["helpful"] += after == actual and before != actual
        result["harmful"] += before == actual and after != actual
    result["net_correct"] = result["helpful"] - result["harmful"]
    return result


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for arg in ("evaluation", "dataset", "natural", "output"):
        p.add_argument("--" + arg, type=Path, required=True)
    args = p.parse_args()
    epin = sha(args.evaluation / "manifest.json")
    dpin = sha(args.dataset / "manifest.json")
    challenge = read(file_from(args.evaluation, epin, "challenge-predictions.json"))
    labels = {r["pair_id"]: r for r in jsonl(file_from(args.dataset, dpin, "challenge-references.jsonl"))}
    result = {"scope": "Post-lock attribution only, not model selection",
              "evaluation_sha256": epin, "dataset_sha256": dpin, "challenge": audit(challenge, labels)}
    natural = read(file_from(args.evaluation, epin, "new_natural-predictions.json"))
    source_path = args.natural / "natural-reference-seal.json"
    manifest = read(args.natural / "manifest.json")
    sealed = read(file_from(args.natural, sha(args.natural / "manifest.json"), source_path.name))
    nat = {k: v for k, v in sealed["rows"].items() if "-s1-" in k}
    result["natural"] = audit(natural, nat)
    result["natural_ref_pin"] = manifest["files_sha256"][source_path.name]
    out = private_folder(args.output)
    write_new(out / "gate-only-ablation.json", result)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("challenge gate-only vs actual V3", result["challenge"]["model_filter_changes_vs_gate_alone"])
