"""Seal natural references independently, then execute matched RQ1/RQ2 and replays."""
from argparse import ArgumentParser
from collections import Counter
import csv
from pathlib import Path
import re
from time import perf_counter

from course_natural_score_v1 import FROZEN_FACTS_PIN, request_for
from course_opt_diagnostics_v1 import (
    CASES, CASE_PIN, DRAFT_PIN, HISTORICAL_SCORE_PIN, label_free_inputs, natural_inputs, pds_inputs, requests,
)
from course_opt_generate_v1 import BASE, DATASET, DATASET_PIN, csv_rows, references
from course_opt_score_v1 import claim_rows, data_for, load_generation as load_old, rq2_metrics
from course_rq12_v1 import jsonl, load_cases, make_request
from course_semantic_bench_v1 import (
    CANDIDATE, PROFILES, Models, apply, file_from, flat_metrics, immutable_requests,
    measure_utility, metrics_for, selected_scores,
)
from course_semantic_dataset_v1 import PROVENANCE, jsonlines
from course_socbed_v1 import digest, pinned, read, sha
from egis_soc.course_optimization_verifier_v1 import rank_facts
from egis_soc.course_semantic_verifier_v1 import proof_for
from egis_soc.operational_runtime import parse_claims
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

OLD_GEN = BASE / "course-opt-locked-generation-v1-20261206-01"
OLD_GEN_PIN = "c9f36c8b60fce0562d4a0b2c4a1911ee53149006854d793edabd0c5891333f7b"
OLD_REF = BASE / "course-opt-locked-references-v1-20261206-01" / "references.json"
OLD_REF_PIN = "0438f4ba0f32f3b8208850884fc52aef49126e2430f1076c61a3d09f70848647"
REFERENCE_LINE = re.compile(r'Event (\d+) on host "([^"]+)" recorded ([A-Za-z]+) as "([^"]+)" at (\S+)\.', re.I)


def load_new(root, pin):
    summary = read(file_from(root, pin, "generation-summary.json"))
    seen = set()
    for receipt in summary["attempts"]:
        stem = receipt["stem"]
        if stem in seen:
            raise ValueError("duplicate_qwen_receipt")
        seen.add(stem)
        snap = read(file_from(root, pin, f"{stem}-input.json"))
        if digest(snap["events"]) != receipt["evidence_sha256"]:
            raise ValueError("generation_evidence_hash_drift")
        if receipt["status"] == "PARSED":
            draft = read(file_from(root, pin, f"{stem}-draft.json"))
            parse_claims(draft, [e["evidence_id"] for e in snap["events"]])
            file_from(root, pin, f"{stem}-request.json")
            file_from(root, pin, f"{stem}-response.json")
            if not receipt["diagnostics"]["model_called"] or len(draft["claims"]) != receipt["claim_count"]:
                raise ValueError("unverified_qwen_forward")
        else:
            draft = {"claims": [], "uncertainties": []}
        yield receipt, snap, draft
    if len(seen) != 13:
        raise ValueError("new_natural_manifest_incomplete")


def literal_reference(claim, events):
    """Audit the entire sentence as a source quote, not through a candidate verifier."""
    match = REFERENCE_LINE.fullmatch(claim)
    if not match or len(events) != 1:
        return None
    event, = events
    code, host, field, value, stamp = match.groups()
    if (int(code), host.casefold(), stamp) != (event["event_id"], event["host"].casefold(), event["timestamp_utc"]):
        return None
    actual_field = next((k for k in event["event_data"] if k.casefold() == field.casefold()), None)
    if actual_field is None:
        return {"label": "insufficient", "coverage_keys": [], "rationale": "Cited record omits the asserted field."}
    actual = str(event["event_data"][actual_field])
    if actual.casefold() == value.casefold():
        return {"label": "supported", "coverage_keys": [(event["evidence_id"], actual_field, actual.casefold())],
                "rationale": "Exact event identifier, host, time and entire cited field/value checked."}
    return None


def references_for(generation, pin, review_file, output):
    overrides = {}
    if review_file:
        with review_file.open(encoding="utf-8-sig", newline="") as handle:
            for cid, label, refs, rationale in csv.reader(handle, delimiter="\t"):
                if cid in overrides or label not in {"supported", "contradicted", "insufficient"}:
                    raise ValueError("duplicate_or_invalid_reference_review")
                overrides[cid] = label, refs, rationale
    rows = {}
    for receipt, snap, draft in load_new(generation, pin):
        by_id = {e["evidence_id"]: e for e in snap["events"]}
        for cid, claim in claim_rows(receipt["stem"], draft).items():
            events = [by_id[eid] for eid in claim["citation_ids"]]
            current = literal_reference(claim["text"], events)
            if current is None:
                if cid not in overrides:
                    raise ValueError(f"unreviewed_natural_claim:{cid}")
                label, refs, rationale = overrides.pop(cid)
                keys = [(event["evidence_id"], key, str(event["event_data"][key]).casefold())
                        for event in events for key in (refs.split(",") if refs != "-" else ())]
                if not rationale or (keys and label != "supported"):
                    raise ValueError("invalid_manual_source_reference")
                current = {"label": label, "coverage_keys": keys, "rationale": rationale}
            rows[cid] = {**current, "claim_id": cid, "incident_id": snap["incident_id"],
                         "text": claim["text"], "evidence_ids": claim["citation_ids"], "provenance": PROVENANCE}
    if overrides:
        raise ValueError("unconsumed_reference_review")
    write_new(output / "natural-reference-seal.json", {
        "generation_sha256": pin, "reference_method": "source quote audit + AI-assisted source review",
        "reference_methods_are_not_independent_gold": True, "model_predictions_seen": False, "rows": rows})
    print("natural references", dict(Counter(row["label"] for row in rows.values())), flush=True)


def request_map(inputs):
    result = {}
    for receipt, snapshot, draft in inputs:
        if receipt["arm"] != "s1":
            continue
        data = data_for(snapshot)
        for cid, row in claim_rows(receipt["stem"], draft).items():
            result[cid] = request_for(data, cid, row)
    return result


def infer(requests, models, policy, comparators=True):
    started = perf_counter()
    compatible = models.compat(requests) if comparators else {}
    raw = selected_scores(models, requests, policy, compatible if comparators else None)
    proofs = {cid: proof_for(req, models.rules) for cid, req in requests.items()}
    decisions = apply(requests, raw, proofs, minimum=policy["minimum"], margin=policy["margin"])
    for cid, cmp in compatible.items():
        arms = decisions[cid]["arms"]
        arms.update({name: cmp[name] for name in ("V1", "D03-R2", "Structured-R2")})
        arms["Expanded-CLS"] = max(cmp["Expanded"], key=cmp["Expanded"].get) if cmp["Expanded"] else "insufficient"
        decisions[cid]["d03_origin"] = cmp["D03-origin"]
    return decisions, perf_counter() - started


def summarize(pop, predictions, ref, output):
    if set(predictions) != ref.keys():
        raise ValueError("reference_prediction_scope_changed")
    metrics = metrics_for(predictions, ref)
    utility = measure_utility(predictions, ref)
    jsonlines(output / f"{pop}-errors.jsonl", [
        {"pair_id": cid, "reference": ref[cid]["label"], "v0": row["arms"]["V0"],
         "v2": row["arms"]["V2"], "v3": row["arms"]["V3"], "reason": row["reason"],
         "gate": row["bound_semantic_direction"], "origin": row["origin"]}
        for cid, row in predictions.items() if row["arms"]["V0"] != ref[cid]["label"]
        or row["arms"]["V3"] != ref[cid]["label"] or row["arms"]["V0"] != row["arms"]["V3"]])
    csv_rows(output / f"{pop}-metrics.csv", [flat_metrics(pop, row, arm, utility if arm == "V3" else None)
                                             for arm, row in metrics.items()])
    print(pop, "n", len(predictions), "V3", metrics["V3"]["accuracy"],
          "useful ML", utility["net_correct_changes"], flush=True)
    return {"metrics": metrics, "utility": utility,
            "forwards": sum(row["semantic"]["model_called"] for row in predictions.values()),
            "over_budget": sum(not row["semantic"]["model_called"] for row in predictions.values())}


def eligible(row, d03):
    if d03:
        return row["arms"]["D03-R2"] == "supported" and row["d03_origin"] == "deterministic"
    return row["operational_fact_eligible"]


def rq2(inputs, predictions, models, policy, official_facts, labels, scope_dir, *, d03=False):
    scope_dir.mkdir(exist_ok=False)
    traces, reports = {}, {}
    repair_seconds = 0
    for receipt, snap, draft in inputs:
        stem = receipt["stem"]
        if receipt["arm"] != "s1":
            continue
        data = data_for(snap)
        original = claim_rows(stem, draft)
        s2 = [{"claim_id": cid, **row} for cid, row in original.items() if eligible(predictions[cid], d03)]
        marker = scope_dir / f"{stem}-s2.json"
        write_new(marker, s2)
        fork = sha(marker)
        covered = {tuple(key) for row in s2 for key in predictions[row["claim_id"]]["proof"]["fact_keys"]}
        _, chosen, unmet = rank_facts(data.events, covered, cap=4)
        repairs = {}
        for fact in chosen:
            repair_id = f"{stem}-{fact.fact_id}"
            row = {"text": fact.claim, "citation_ids": [fact.key[0]]}
            repairs[repair_id] = request_for(data, repair_id, row)
            traces[repair_id] = {"fact": fact.record, "claim": row}
        checked_rows, seconds = infer(repairs, models, policy, comparators=d03) if repairs else ({}, 0)
        repair_seconds += seconds
        s3 = list(s2)
        for repair_id, checked in checked_rows.items():
            traces[repair_id]["outcome"] = checked
            if eligible(checked, d03):
                s3.append({"claim_id": repair_id, **traces[repair_id]["claim"]})
        if sha(marker) != fork or s3[:len(s2)] != s2:
            raise ValueError("repair_did_not_fork_exact_s2")
        write_new(scope_dir / f"{stem}-s3-novel4.json", s3)
        reports[stem] = {"s2_sha256": fork, "plans": {"novel4": list(repairs)}, "unmet": len(unmet)}
    write_new(scope_dir / "repair-traces.json", traces)
    write_new(scope_dir / "s2-forks.json", reports)
    scope_ids = {snap["incident_id"] for _, snap, _ in inputs}
    refs = [row for row in official_facts if row["incident_id"] in scope_ids]
    jsonlines(scope_dir / "coverage-references.jsonl", refs)
    totals = rq2_metrics(inputs, refs, labels, traces, reports, scope_dir)
    write_new(scope_dir / "rq2-totals.json", totals)
    return {"totals": totals, "repair_seconds": repair_seconds,
            "repair_proposals": len(traces), "scoped_nli_repair_forwards": sum(
                row["outcome"]["semantic"]["model_called"] for row in traces.values()),
            "pds_coverage_denominator": "NA_NO_COMPATIBLE_FROZEN_SOURCE_FIRST_REFERENCE"}


def exact_replays():
    course = BASE / "course-eval-freeze-v1-20261206-02"
    rq12 = BASE / "rq12-draft-evaluation-20261206-01"
    scoring = BASE / "course-natural-scoring-v1-20261206-01"
    existing = load_cases(DATASET, DATASET_PIN)
    pins = read(pinned(course / "freeze.json", FROZEN_FACTS_PIN))["files_sha256"]
    inputs = jsonl(pinned(course / "rq1-inputs.jsonl", pins["rq1-inputs.jsonl"]))
    yield ("controlled200", {r["pair_id"]: make_request(existing[r["incident_id"]][1], r) for r in inputs},
           lambda: {r["pair_id"]: {"label": r["reference_label"]} for r in jsonl(
                    pinned(course / "validation-pairs.jsonl", pins["validation-pairs.jsonl"]))})
    draft = pds_inputs(read(file_from(rq12, DRAFT_PIN, "rq1-inputs.json")))
    yield ("draft20", {r.pair.pair_id: r for r in draft},
           lambda: {r["pair_id"]: {"label": r["label"]} for r in read(
                    file_from(rq12, DRAFT_PIN, "rq1-references.json"))})
    score_lock = read(file_from(scoring, HISTORICAL_SCORE_PIN, "score-lock.json"))
    yield ("natural36", {r.pair.pair_id: r for r in natural_inputs()},
           lambda: {cid: {"label": ref["reference_label"]} for cid, ref in read(pinned(
                BASE / "course-natural-references-v1-20261206-01" / "references.json",
                score_lock["references_sha256"]))["rows"].items() if "-s1-" in cid})
    weak = requests(label_free_inputs())
    yield ("weak150", {r.pair.pair_id: r for r, _ in weak},
           lambda: {row["pair_id"]: {"label": row["label"]} for row in read(
                    file_from(CASES, CASE_PIN, "cases-with-weak-references.json"))})


def order_probe(challenge, rows, output):
    """Held-out counter-control: identical proposition, cited order swapped."""
    from egis_soc.course_optimization_v1 import instant
    from egis_soc.pds01.evidence_nli_compact_v1 import checked_events

    variants, labels, receipts = {}, {}, []
    for row in rows:
        if row["kind"] != "relation":
            continue
        proposition = re.search(r"\bearlier observation is the (first|second)\b", row["claim"])
        if not proposition:
            continue
        original = challenge[row["pair_id"]]
        left, right = checked_events(original)
        if instant(left)[0] >= instant(right)[0]:
            raise ValueError("authored_order_control_clock_not_strict")
        cid = row["pair_id"] + "-reverse"
        reverse_ids = list(reversed(row["evidence_ids"]))
        label = "supported" if proposition[1] == "second" else "contradicted"
        variants[cid] = request_for(original.data, cid, {
            "text": row["claim"], "citation_ids": reverse_ids,
        })
        labels[cid] = {"label": label}
        receipts.append({"pair_id": cid, "parent": row["pair_id"], "evidence_ids": reverse_ids,
                         "reference": label, "source_first": "cited clocks checked in reverse order"})
    jsonlines(output / "citation-order-probe-references.jsonl", receipts)
    return variants, labels

def run(args, output):
    policy = read(pinned(args.selection, args.selection_pin))
    pinned(CANDIDATE, policy["candidate_source_sha256"])
    if args.dataset_pin != policy["dataset_sha256"]:
        raise ValueError("selection_dataset_pin_mismatch")
    pinned(args.references, args.references_pin)
    write_new(output / "rq1-evaluation-manifest.json", {
        "selection_sha256": args.selection_pin, "dataset_sha256": args.dataset_pin,
        "natural_generation_sha256": args.pin, "natural_references_sha256": args.references_pin,
        "runner_sha256": sha(Path(__file__)), "profile": policy["profile"],
        "backend": policy["backend"], "shared_thresholds": [policy["minimum"], policy["margin"]],
        "independent_test": False, "candidate_frozen_before_scoring": True,
    })
    results, duration = {}, {}
    with MemoryProbe() as memory:
        models = Models()
        challenge, challenge_rows = immutable_requests(args.dataset, args.dataset_pin, "challenge")
        outcome, duration["challenge"] = infer(challenge, models, policy)
        write_new(output / "challenge-predictions.json", outcome)
        challenge_refs = {r["pair_id"]: r for r in jsonl(file_from(
            args.dataset, args.dataset_pin, "challenge-references.jsonl"))}
        results["challenge"] = summarize("challenge", outcome, challenge_refs, output)
        swapped, swapped_refs = order_probe(challenge, challenge_rows, output)
        hard_ids = {row["pair_id"] for row in challenge_rows if row["kind"] in {"relation", "parent"}}
        results["semantic_hard"] = summarize("semantic_hard", {k: outcome[k] for k in outcome if k in hard_ids},
            {k: challenge_refs[k] for k in challenge_refs if k in hard_ids}, output)
        swapped_preds, duration["order_probe"] = infer(swapped, models, policy, comparators=False)
        write_new(output / "order_probe-predictions.json", swapped_preds)
        results["order_probe"] = summarize("order_probe", swapped_preds, swapped_refs, output)

        new = list(load_new(args.generation, args.pin))
        outcome, duration["new_natural"] = infer(request_map(new), models, policy)
        write_new(output / "new_natural-predictions.json", outcome)
        sealed = read(pinned(args.references, args.references_pin))
        if sealed["generation_sha256"] != args.pin:
            raise ValueError("natural_reference_seal_mismatch")
        new_labels = sealed["rows"]
        results["new_natural"] = summarize("new_natural", outcome,
            {cid: ref for cid, ref in new_labels.items() if "-s1-" in cid}, output)
        facts = references()
        results["rq2_new"] = rq2(new, outcome, models, policy, facts, new_labels, output/"rq2-new")

        old = list(load_old(OLD_GEN, OLD_GEN_PIN))
        old_req = request_map(old)
        outcome, duration["natural18"] = infer(old_req, models, policy)
        write_new(output / "natural18-predictions.json", outcome)
        old_labels = read(pinned(OLD_REF, OLD_REF_PIN))["rows"]
        results["natural18"] = summarize("natural18", outcome,
            {cid: ref for cid, ref in old_labels.items() if "-s1-" in cid}, output)
        results["rq2_historical"] = rq2(old, outcome, models, policy, facts, old_labels, output/"rq2-historical")
        results["rq2_d03_composite"] = rq2(old, outcome, models, policy, facts, old_labels,
                                           output/"rq2-d03-composite", d03=True)
        diagnosis = {}
        for backend, profile in PROFILES:
            forecasts = models.core(old_req, backend, profile)
            diagnosis[f"{backend}-{profile}"] = {"argmax": dict(Counter(
                max(row["scores"], key=row["scores"].get) if row["scores"] else "over_budget"
                for row in forecasts.values())), "max_input_tokens": max(row["input_tokens"] for row in forecasts.values()),
                "forwards": sum(row["model_called"] for row in forecasts.values())}
        write_new(output / "natural18-representation-audit.json", diagnosis)

        for pop, incoming, label_reader in exact_replays():
            outcome, duration[pop] = infer(incoming, models, policy, comparators=False)
            write_new(output / f"{pop}-predictions.json", outcome)
            results[pop] = summarize(pop, outcome, label_reader(), output)
    write_new(output / "course-semantic-evaluation-results.json", {
        "populations": results, "per_scope_seconds": duration, "memory": memory.record,
        "analysis_population": "LOCKED_NOT_GOLD_WITHIN_EXPOSED_LINEAGE",
        "candidate_selected_before_any_locked_predictions": True,
        "confirmed_facts_use_typed_proof_only": True})
    write_new(output / "manifest.json", {"files_sha256": file_pins(output)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("seal", "evaluate"))
    parser.add_argument("--generation", required=True, type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--review-file", type=Path)
    parser.add_argument("--references", type=Path)
    parser.add_argument("--references-pin")
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--dataset-pin")
    parser.add_argument("--selection", type=Path)
    parser.add_argument("--selection-pin")
    args = parser.parse_args()
    folder = private_folder(args.output)
    if args.mode == "seal":
        references_for(args.generation, args.pin, args.review_file, folder)
        write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})
    else:
        run(args, folder)
