"""Development-only backend/representation selection and blinded scoring utilities."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import mean
from time import perf_counter

from course_natural_score_v1 import request_for
from course_opt_generate_v1 import BASE, DATASET, DATASET_PIN, csv_rows
from course_opt_score_v1 import adapters, rq1_metrics
from course_rq12_v1 import jsonl, load_cases
from course_semantic_dataset_v1 import jsonlines
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_semantic_verifier_v1 import NliScorer, fusion, proof_for, render
from egis_soc.pds01.development_candidate_v6 import structured_representation
from egis_soc.pds01.semantic_verifier_v1 import representation
from fasttrack_verifier import text_input
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

PROFILES = (
    ("distil", "observation"), ("distil", "compact"), ("distil", "typed"), ("distil", "relation"),
    ("modern", "structured"), ("modern", "typed"), ("modern", "relation"),
)
POLICIES = ((.60, .15), (.80, .20))
CANDIDATE = Path("src/egis_soc/course_semantic_verifier_v1.py")


def file_from(root, pin, name):
    files = read(pinned(root / "manifest.json", pin))["files_sha256"]
    return pinned(root / name, files[name])


def immutable_requests(root, pin, role):
    d = load_cases(DATASET, DATASET_PIN)
    rows = jsonl(file_from(root, pin, f"{role}-inputs.jsonl"))
    result = {}
    for row in rows:
        run, data = d[row["incident_id"]]
        if run != row["run"] or data.tenant_id != row["tenant_id"]:
            raise ValueError("request_source_scope_mismatch")
        if [data.resolve(eid, incident_id=data.incident_id, tenant_id=data.tenant_id)["raw_sha256"]
                for eid in row["evidence_ids"]] != row["event_sha256"]:
            raise ValueError("request_evidence_hash_mismatch")
        result[row["pair_id"]] = request_for(data, row["pair_id"],
                                              {"text": row["claim"], "citation_ids": row["evidence_ids"]})
    if len(result) != len(rows):
        raise ValueError("duplicate_request_identity")
    return result, rows


def metrics_for(predictions, refs):
    scores = rq1_metrics(predictions, refs)
    for score in scores.values():
        classes = score["reference_class_counts"]
        p = [v["precision"]["value"] for v in score["per_class"].values()]
        r = [v["recall"]["value"] for v in score["per_class"].values()]
        score["full_class_macro_f1"] = score["macro_f1"] if len(classes) == 3 else None
        score["macro_precision"] = mean(p) if None not in p else None
        score["macro_recall"] = mean(r) if None not in r else None
        score["weighted_f1"] = sum(classes.get(k, 0) * (v["f1"] or 0)
                                   for k, v in score["per_class"].items()) / score["n"]
    return scores


def measure_utility(predictions, refs):
    changes = [row for cid, row in predictions.items() if row["arms"]["V0"] != row["arms"]["V3"]]
    correct = wrong = recovered = fs = fc = 0
    for cid, row in predictions.items():
        old, new = row["arms"]["V0"], row["arms"]["V3"]
        gold = refs[cid]["label"]
        if old == new:
            continue
        correct += int(new == gold)
        wrong += int(new != gold)
        recovered += int(new == gold == "supported")
        fs += int(new == "supported" and gold != "supported")
        fc += int(new == "contradicted" and gold != "contradicted")
    return {"pairs": len(predictions), "verdict_changes": len(changes), "correct_changes": correct,
            "incorrect_changes": wrong, "supported_recovered": recovered,
            "new_false_supports": fs, "new_false_contradictions": fc, "net_correct_changes": correct - wrong,
            "deterministic_overrides": sum(row["origin"] == "deterministic"
                                           and row["arms"]["V0"] != row["arms"]["V2"]
                                           for row in predictions.values()),
            "semantic_abstentions": sum(row["arms"]["V2"] == "insufficient" for row in predictions.values()),
            "final_insufficient": sum(row["arms"]["V3"] == "insufficient" for row in predictions.values()),
            "analyst_review_required": len(predictions)}


class Models:
    def __init__(self):
        import torch

        self.distil, self.rules, self.modern, self.lexical, self.expanded = adapters()
        torch.set_num_threads(4)
        self.scorers = {"distil": NliScorer.distil(self.distil), "modern": NliScorer.modern(self.modern.backend)}
        if (tuple(self.expanded.classes_) != tuple(self.modern.d03.head.classes_)
                or self.expanded.n_features_in_ != self.modern.d03.head.n_features_in_):
            raise ValueError("expanded_training_feature_contract_drift")

    def core(self, requests, backend, profile):
        if backend in self.scorers:
            inputs = [(render(r, profile), r.pair.claim) for r in requests.values()]
            return dict(zip(requests, self.scorers[backend].scores(inputs), strict=True))
        raise ValueError("unsupported_selected_backend")

    def compat(self, requests, *, include_structured=True):
        raw = {}
        for cid, req in requests.items():
            compact = representation(req, "compact")
            vector, latency, diag = self.modern.d03.encode(req, compact)
            d03 = self.modern.d03.verdict(vector, latency, diag)
            expanded = (dict(zip(self.expanded.classes_, self.expanded.predict_proba(vector)[0].tolist(), strict=True))
                        if vector is not None else None)
            lexical = str(self.lexical.predict([text_input({"claim": req.pair.claim, "premise": compact.premise})])[0])
            d03r2 = self.modern.fuse(req, compact, d03, "r2")
            raw[cid] = {"V1": lexical, "D03": d03.scores, "D03-R2": d03r2.prediction, "Expanded": expanded,
                        "diag": diag, "D03-origin": d03r2.origin}
            if include_structured:
                structured = structured_representation(req)
                nli = self.modern.backend.predict(req, structured)
                raw[cid]["Structured-R2"] = self.modern.fuse(req, structured, nli, "r2").prediction
        return raw


def apply(requests, scores, proofs, *, minimum, margin):
    return {cid: fusion(request, scores[cid], minimum=minimum, margin=margin, proof=proofs[cid])
            for cid, request in requests.items()}


def flat_metrics(key, report, arm, utility=None):
    return {"profile": key, "arm": arm, "n": report["n"], "accuracy": report["accuracy"],
            "macro_f1": report["full_class_macro_f1"], "fsr": report["false_support"]["value"],
            "false_supports": report["false_support"]["numerator"],
            "false_contradictions": report["false_contradiction"]["numerator"],
            "s_precision": report["per_class"]["supported"]["precision"]["value"],
            "s_recall": report["per_class"]["supported"]["recall"]["value"],
            "c_recall": report["per_class"]["contradicted"]["recall"]["value"],
            "i_recall": report["per_class"]["insufficient"]["recall"]["value"],
            "i_to_c": report["insufficient_to_contradicted"],
            "net_ml_correct": utility["net_correct_changes"] if utility else None}


def benchmark(source, source_pin, output):
    requests, _ = immutable_requests(source, source_pin, "development")
    ref_path = file_from(source, source_pin, "development-references.jsonl")
    report, table, errors, results = {}, [], [], []
    with MemoryProbe() as memory:
        model = Models()
        proofs = {cid: proof_for(req, model.rules) for cid, req in requests.items()}
        for backend, profile in PROFILES:
            tick = perf_counter()
            key = f"{backend}-{profile}"
            raw = model.core(requests, backend, profile)
            write_new(output / f"{key}-raw.json", raw)
            print(key, "actual forwards", sum(s["model_called"] for s in raw.values()),
                  "seconds", round(perf_counter() - tick, 2), flush=True)
        compat = model.compat(requests)
        write_new(output / "existing-compatible-raw.json", compat)
    refs = {row["pair_id"]: row for row in jsonl(ref_path)}
    for backend, profile in (*PROFILES, ("D03", "compact"), ("Expanded", "compact")):
        key = f"{backend}-{profile}"
        raw = (read(output / f"{key}-raw.json") if backend not in ("D03", "Expanded") else {
            cid: {"scores": value[backend], "model_called": value["diag"]["model_called"],
                  "input_tokens": value["diag"]["tokens_before"]} for cid, value in compat.items()})
        for minimum, margin in POLICIES:
            name = f"{key}@{minimum:.2f}/{margin:.2f}"
            predictions = apply(requests, raw, proofs, minimum=minimum, margin=margin)
            metrics = metrics_for(predictions, refs)
            utility = measure_utility(predictions, refs)
            report[name] = {"metrics": metrics, "utility": utility,
                            "over_budget": sum(not row["model_called"] for row in raw.values()),
                            "input_tokens_total": sum(row["input_tokens"] for row in raw.values())}
            for arm in ("V0", "V2", "V3"):
                table.append(flat_metrics(name, metrics[arm], arm, utility if arm == "V3" else None))
            errors.extend({"candidate": name, "pair_id": cid, "expected": refs[cid]["label"],
                           "predicted": result["arms"]["V3"], "reason": result["reason"]}
                          for cid, result in predictions.items() if result["arms"]["V3"] != refs[cid]["label"])
            results.append((backend, profile, minimum, margin, metrics["V3"], utility))
    # No training/calibration on locked data; prefer safe positive utility on
    # this development population, not a change to historical thresholds.
    def selection(x):
        backend, profile, minimum, margin, result, utility = x
        fsr = result["false_support"]["value"]
        return (fsr < .05, utility["net_correct_changes"] > 0, result["full_class_macro_f1"],
                -fsr, -result["false_contradiction"]["numerator"],
                backend == "distil", profile == "typed", minimum, margin)

    selected = max(results, key=selection)
    backend, profile, minimum, margin, result, utility = selected
    legacy = {cid: {"arms": {**{name: row[name] for name in ("V1", "D03-R2", "Structured-R2")},
               "D03-raw": max(row["D03"], key=row["D03"].get) if row["D03"] else "insufficient",
               "Expanded-raw": max(row["Expanded"], key=row["Expanded"].get) if row["Expanded"] else "insufficient"}}
              for cid, row in compat.items()}
    for arm, values in metrics_for(legacy, refs).items():
        table.append(flat_metrics("existing-compatible", values, arm))
    csv_rows(output / "semantic-backend-comparison.csv", table)
    jsonlines(output / "representation-error-analysis.jsonl", errors)
    write_new(output / "development-metrics.json", report)
    write_new(output / "selected-semantic-backend-config.json", {
        "backend": backend, "profile": profile, "minimum": minimum, "margin": margin,
        "development_label_hash": sha(ref_path), "dataset_sha256": source_pin,
        "candidate_source_sha256": sha(CANDIDATE), "benchmark_sha256": sha(Path(__file__)),
        "selection_criteria": "FSR<5%, positive net change, Macro-F1, FSR, false contradiction, stable ties",
        "fit": "NO_NEW_WEIGHTS_OR_HEAD; TWO_PRESPECIFIED_GATE_SETTINGS_COMPARED",
        "development_v3": result, "development_utility": utility, "memory": memory.record,
        "sealed_before_locked_labels_opened": True,
    })
    write_new(output / "manifest.json", {"files_sha256": file_pins(output)})
    print(selected[:4], "Macro-F1", result["full_class_macro_f1"], "ML changes", utility, flush=True)


def selected_scores(models, requests, policy, optional_compat=None):
    backend = policy["backend"]
    if backend in models.scorers:
        return models.core(requests, backend, policy["profile"])
    if backend not in {"D03", "Expanded"}:
        raise ValueError("locked_model_not_supported")
    compat = optional_compat if optional_compat is not None else models.compat(requests, include_structured=False)
    return {cid: {"scores": row[backend], "model_called": row["diag"]["model_called"],
                  "input_tokens": row["diag"]["tokens_before"]} for cid, row in compat.items()}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    benchmark(args.dataset, args.pin, private_folder(args.output))
