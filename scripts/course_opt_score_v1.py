"""Independent reference sealing, paired inference, and RQ1/RQ2 accounting."""
from argparse import ArgumentParser
from collections import Counter
from itertools import chain
from pathlib import Path
import csv
from statistics import mean, median
from time import perf_counter

from course_natural_score_v1 import (
    LABELS, REPAIR_OBSERVATION, TRAINING_PIN, engineering, request_for,
)
from course_opt_generate_v1 import BASE, BASELINE_PIN, csv_rows, references
from course_socbed_v1 import digest, pinned, read, sha
from egis_soc.course_optimization_v1 import observation
from egis_soc.course_optimization_verifier_v1 import rank_facts, verify
from egis_soc.development_data import DevelopmentData
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION
from egis_soc.offline_v6 import V6Config
from egis_soc.operational_quality import classification
from egis_soc.operational_runtime import parse_claims
from egis_soc.pds01.course_natural_v1 import FIELDS, canonical_key, inventory, select_repairs
from egis_soc.pds01.d03_review_runtime import BASE_CONFIG, LEXICAL, ReviewVerifier, pinned_estimator
from egis_soc.pds01.semantic_rules_v6 import SemanticRules
from egis_soc.w8_actual import LocalOnlyNLIBackend
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new


def load_generation(root, pin):
    files = read(pinned(root / "manifest.json", pin))["files_sha256"]
    for relative, expected in files.items():
        pinned(root / relative, expected)
    design = read(root / "design-lock.json")
    if design["baseline_sha256"] != BASELINE_PIN:
        raise ValueError("generation_uses_different_baseline")
    attempts = read(root / "generation-summary.json")["attempts"]
    expected = {"development": 4, "refine": 2, "locked": 8}[design["population"]]
    if len(attempts) != expected or len({row["stem"] for row in attempts}) != expected:
        raise ValueError("incomplete_predeclared_generation_denominator")
    for row in attempts:
        stem = row["stem"]
        snapshot = read(root / f"{stem}-input.json")
        events = snapshot["events"]
        ids = [event["evidence_id"] for event in events]
        if digest(events) != row["evidence_sha256"] or len(ids) != row["event_count"]:
            raise ValueError("generation_evidence_changed")
        if row["status"] == "PARSED":
            if (not row["diagnostics"]["model_called"]
                    or not all(f"{stem}-{item}.json" in files for item in ("request", "response", "draft"))):
                raise ValueError("missing_actual_transport_archive")
            draft = parse_claims(read(root / f"{stem}-draft.json"), ids)
            if len(draft["claims"]) != row["claim_count"]:
                raise ValueError("draft_claim_denominator_drift")
        else:
            draft = {"claims": [], "uncertainties": []}
        yield row, snapshot, draft


def claim_rows(stem, draft):
    return {f"{stem}-{i}": row for i, row in enumerate(draft["claims"], 1)}


def review_view(inputs):
    for receipt, snapshot, draft in inputs:
        events = {e["evidence_id"]: e for e in snapshot["events"]}
        for claim_id, row in claim_rows(receipt["stem"], draft).items():
            print(claim_id, row["text"])
            print(" cites:", [observation(events[eid], str(i)) for i, eid in enumerate(row["citation_ids"], 1)])


def seal(inputs, path, pin, output):
    reviewed = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for cid, label, anchors, rationale in csv.reader(stream, delimiter="\t"):
            if cid in reviewed or label not in LABELS or not rationale.strip():
                raise ValueError("missing_or_duplicate_source_review")
            reviewed[cid] = (LABELS[label], anchors, rationale)
    result = {}
    for receipt, snapshot, draft in inputs:
        events = {e["evidence_id"]: e for e in snapshot["events"]}
        for cid, claim in claim_rows(receipt["stem"], draft).items():
            label, anchors, rationale = reviewed.pop(cid)
            keys = []
            for anchor in anchors.split(",") if anchors != "-" else ():
                index, field = anchor.split(":")
                if (label != "supported" or field not in FIELDS
                        or not 1 <= int(index) <= len(claim["citation_ids"])):
                    raise ValueError("invalid_reference_coverage_anchor")
                keys.append(canonical_key(events[claim["citation_ids"][int(index) - 1]], field))
            result[cid] = {"label": label, "coverage_keys": keys, "rationale": rationale,
                           "claim_text": claim["text"], "cited_members": claim["citation_ids"],
                           "incident_id": snapshot["incident_id"],
                           "provenance": ["AI_AGENT", "OWNER_DELEGATED", "AI_ASSISTED_REFERENCE", "NOT_GOLD"]}
    if reviewed:
        raise ValueError("unknown_reference_claim")
    write_new(output / "references.json", {"generation_sha256": pin, "review_sha256": sha(path),
                                           "candidate_predictions_seen": False, "rows": result})
    print("Frozen source-only claims:", len(result), sha(output / "references.json"), flush=True)


def data_for(snapshot):
    return DevelopmentData(snapshot["incident_id"], snapshot["tenant_id"], snapshot["partition"],
                           snapshot["lineage"], snapshot["dataset"], snapshot["source_manifest_sha256"],
                           tuple(snapshot["events"]))


def adapters():
    import joblib
    import torch

    torch.set_num_threads(8)
    model = LocalOnlyNLIBackend()
    training = BASE / "course-training-v1-20261206-03"
    files = read(pinned(training / "manifest.json", TRAINING_PIN))["files_sha256"]
    expanded = joblib.load(pinned(training / "course-cls-lr.joblib", files["course-cls-lr.joblib"]))
    return model, SemanticRules(), ReviewVerifier(V6Config.load(BASE_CONFIG), "d03-r2", matched=True), (
        pinned_estimator("tfidf-lr.joblib", LEXICAL)), expanded


def assess(data, cid, claim, model, rules, comparators=None):
    row = request_for(data, cid, claim)
    result = verify(row, model, rules)
    if comparators:
        result["arms"].update(engineering(row, *comparators))
    return result


def repair_reference(row, event, key):
    """Check the rendered claim against the actual source, not candidate predictions."""
    match = REPAIR_OBSERVATION.fullmatch(row["text"])
    eid, field, value = key
    return bool(match and row["citation_ids"] == [eid] and match["code"] == str(event["event_id"])
                and match["host"] == event["host"] and match["time"] == event["timestamp_utc"]
                and match["field"] == field and match["value"].casefold() == value
                and canonical_key(event, field) == tuple(key))


def execute(inputs, output):
    model, rules, *comparators = adapters()
    predictions, traces, reports = {}, {}, {}
    nli_checks = Counter()
    for receipt, snapshot, draft in inputs:
        stem = receipt["stem"]
        if receipt["arm"] == "s0":
            continue
        data = data_for(snapshot)
        original = claim_rows(stem, draft)
        local = {}
        for cid, claim in original.items():
            try:
                result = assess(data, cid, claim, model, rules, comparators)
                nli_checks["natural_forwards"] += 1
            except (ValueError, TypeError, OSError, RuntimeError) as exc:
                result = {"arms": dict.fromkeys(
                    ("V0", "V2", "V2-argmax", "V3", "V1", "D03-R2", "Structured-R2", "Expanded-CLS"),
                    "FAILED"), "technical_failure": type(exc).__name__, "proof": {"fact_keys": []}}
            local[cid] = result
        predictions.update(local)
        s2 = [{"claim_id": cid, **row} for cid, row in original.items()
              if local[cid]["arms"]["V3"] == "supported"]
        s2_path = output / f"{stem}-s2.json"
        write_new(s2_path, s2)
        fork = sha(s2_path)
        # Review-only semantic observations remain unconfirmed and do not cover
        # operational obligations. Experimental UCR independently checks every row.
        covered = {tuple(key) for row in s2 for key in local[row["claim_id"]]["proof"]["fact_keys"]}
        facts, advanced, remaining = rank_facts(data.events, covered, cap=6)
        old, _ = select_repairs(facts, covered, budget=2, role_aware=False)
        role_aware, _ = select_repairs(facts, covered, budget=2, role_aware=True)
        menus = {"base2": old, "role2": role_aware, **{f"novel{n}": advanced[:n] for n in (2, 4, 6)}}
        write_new(output / f"{stem}-operational-facts.json", [f.record for f in facts])
        cache = {}
        for arm, list_of_facts in menus.items():
            s3 = list(s2)
            for fact in list_of_facts:
                if fact.key not in cache:
                    repair_id = stem + "-" + fact.fact_id
                    claim = {"text": fact.claim, "citation_ids": [fact.key[0]]}
                    try:
                        result = assess(data, repair_id, claim, model, rules)
                        nli_checks["repair_forwards"] += 1
                    except (ValueError, TypeError, OSError, RuntimeError) as exc:
                        result = {"arms": {"V3": "FAILED"}, "origin": "technical_failure",
                                  "technical_failure": type(exc).__name__}
                    cache[fact.key] = repair_id
                    traces[repair_id] = {"fact": fact.record, "outcome": result, "claim": claim}
                repair_id = cache[fact.key]
                trace = traces[repair_id]
                if trace["outcome"]["arms"]["V3"] == "supported" and trace["outcome"]["origin"] == "deterministic":
                    s3.append({"claim_id": repair_id, **trace["claim"]})
            if sha(s2_path) != fork or s3[:len(s2)] != s2:
                raise ValueError("repair_did_not_fork_sealed_s2")
            write_new(output / f"{stem}-s3-{arm}.json", s3)
        reports[stem] = {"s2_sha256": fork, "inventory": len(facts),
                         "remaining_after_rank6": len(remaining),
                         "plans": {arm: [cache[f.key] for f in rows] for arm, rows in menus.items()}}
        print(stem, "natural", len(local), "S2", len(s2), "repair forwards", len(cache), flush=True)
    write_new(output / "verifier-predictions.json", predictions)
    write_new(output / "rq2-repair-traces.json", traces)
    write_new(output / "rq2-common-s2-archives.json", reports)
    write_new(output / "execution-receipt.json", {**nli_checks, "model": MODEL_ID,
              "revision": MODEL_REVISION, "held_out_references_consumed_by_inference": False})
    return predictions, traces, reports


def rq1_metrics(predictions, ref):
    result = {}
    keys = list(predictions)
    if not keys:
        return result
    truth = [ref[c]["label"] for c in keys]
    observed = set(truth)
    for arm in predictions[keys[0]]["arms"]:
        predicted = [predictions[c]["arms"][arm] for c in keys]
        metrics = classification(truth, predicted)
        for cell in (metrics["false_support"], metrics["false_contradiction"], *(
                v[k] for v in metrics["per_class"].values() for k in ("recall", "precision"))):
            cell.pop("wilson95_pairwise_descriptive", None)
        metrics.update(accuracy=sum(a == b for a, b in zip(truth, predicted, strict=True)) / len(truth),
                       observed_class_macro_f1=mean(metrics["per_class"][label]["f1"] for label in observed),
                       full_three_class_quality_established=len(observed) == 3,
                       reference_class_counts=dict(Counter(truth)),
                       insufficient_to_contradicted=metrics["confusion_matrix"][2][1],
                       decisive_n=sum(p in {"supported", "contradicted"} for p in predicted))
        result[arm] = metrics
    return result


def reports_for(receipt, draft, reports, folder):
    stem, arm = receipt["stem"], receipt["arm"]
    yield arm, list({"claim_id": cid, **row} for cid, row in claim_rows(stem, draft).items())
    if stem not in reports:
        return
    stage = reports[stem]
    yield f"{arm}-S2", read(pinned(folder / f"{stem}-s2.json", stage["s2_sha256"]))
    for variant in stage["plans"]:
        yield f"{arm}-S3-{variant}", read(folder / f"{stem}-s3-{variant}.json")


def rq2_metrics(inputs, facts, ref, traces, reports, output):
    rows, funnel = [], []
    for receipt, snapshot, draft in inputs:
        stem = receipt["stem"]
        events = {e["evidence_id"]: e for e in snapshot["events"]}
        required = {tuple(fact["key"]): fact["fact_id"] for fact in facts
                    if fact["incident_id"] == snapshot["incident_id"]}
        extracted = {fact.key for fact in inventory(snapshot["events"])}
        earlier = set()
        for arm, claims in reports_for(receipt, draft, reports, output):
            valid, supported, covered, introduced = 0, 0, set(), 0
            for claim in claims:
                cid, ids = claim["claim_id"], claim["citation_ids"]
                if not ids or not set(ids) <= events.keys():
                    continue
                valid += 1
                if cid in ref:
                    if ref[cid]["label"] == "supported":
                        supported += 1
                        covered.update(map(tuple, ref[cid]["coverage_keys"]))
                elif cid in traces:
                    key = tuple(traces[cid]["fact"]["key"])
                    if repair_reference(claim, events[key[0]], key):
                        supported += 1
                        covered.add(key)
                    else:
                        introduced += 1
            hits = set(required) & covered
            variant = arm.split("-S3-", 1)[1] if "-S3-" in arm else None
            all_selected = reports[stem]["plans"][variant] if variant else []
            accepted = {row["claim_id"] for row in claims} & set(all_selected)
            selected_keys = {tuple(traces[cid]["fact"]["key"]): cid for cid in all_selected}
            if arm.endswith("-S2"):
                earlier = hits
            rows.append({"stem": stem, "run": receipt["run"], "arm": arm, "facts": len(required),
                         "covered": len(hits), "claims": len(claims), "supported": supported,
                         "unsupported": len(claims) - supported, "valid_citations": valid,
                         "introduced_unsupported": introduced, "new_facts": len(hits - earlier) if variant else 0,
                         "selected_repairs": len(all_selected), "accepted_repairs": len(accepted),
                         "accepted_nonreference_repairs": sum(tuple(traces[c]["fact"]["key"]) not in required
                                                              for c in accepted),
                         "generation_failed": int(receipt["status"] != "PARSED"),
                         "generation_seconds_shared": receipt["generation_seconds"]})
            for key, fact_id in required.items():
                selected = selected_keys.get(key)
                funnel.append({"stem": stem, "arm": arm, "fact_id": fact_id, "retrieved": key[0] in events,
                               "extractable": key in extracted, "selected": bool(selected),
                               "reverified": selected in accepted, "covered": key in hits,
                               "outcome": "COVERED" if key in hits else (
                                   "NOT_RETRIEVED" if key[0] not in events else "NOT_EXTRACTED" if key not in extracted
                                   else "REPAIR_REJECTED" if selected and selected not in accepted
                                   else "UNRESOLVED_UNSELECTED")})
    totals = {}
    for arm in dict.fromkeys(row["arm"] for row in rows):
        subset = [row for row in rows if row["arm"] == arm]
        totals[arm] = {k: sum(row[k] for row in subset) for k in subset[0] if k not in ("stem", "run", "arm")}
    csv_rows(output / "rq2-metrics.csv", rows)
    write_new(output / "rq2-coverage-funnel.json", funnel)
    return totals


def score(inputs, ref_path, ref_pin, generation_pin, output):
    # Validate the reference file against the supplied seal without exposing
    # labels to the candidate inference path. Load labels only after sealing predictions.
    pinned(ref_path, ref_pin)
    write_new(output / "rq1-evaluation-manifest.json", {
        "generation_sha256": generation_pin, "references_sha256": ref_pin,
        "analysis_sha256": sha(Path(__file__)), "shared_model": MODEL_ID,
        "shared_revision": MODEL_REVISION, "provenance": "COURSE_PROJECT_DEVELOPMENT_NOT_GOLD"})
    with MemoryProbe() as memory:
        predictions, repairs, reports = execute(inputs, output)
    write_new(output / "prediction-seal.json", file_pins(output))
    seal = read(pinned(ref_path, ref_pin))
    if seal["generation_sha256"] != generation_pin:
        raise ValueError("reference_generation_pin_mismatch")
    refs = seal["rows"]
    expected = set(chain.from_iterable(claim_rows(row["stem"], draft) for row, _, draft in inputs))
    if expected != refs.keys():
        raise ValueError("source_review_denominator_changed")
    claim_only = {cid: result for cid, result in predictions.items() if "-p1-" not in cid}
    metrics = rq1_metrics(claim_only, refs)
    write_new(output / "rq1-metrics.json", metrics)
    contrasts = [{"claim_id": cid, "reference": refs[cid]["label"], "rules": row["arms"]["V0"],
                  "nli": row["arms"]["V2"], "hybrid": row["arms"]["V3"],
                  "reason": row.get("reason"), "origin": row.get("origin")}
                 for cid, row in claim_only.items()]
    write_new(output / "semantic-contribution-report.json", {
        "verdict_changes": sum(row["rules"] != row["hybrid"] for row in contrasts),
        "correct_ml_changes": sum(row["rules"] != row["hybrid"] == row["reference"] for row in contrasts),
        "incorrect_ml_changes": sum(row["rules"] != row["hybrid"] != row["reference"] for row in contrasts),
        "deterministic_overrides": sum(row["origin"] == "deterministic" and row["hybrid"] != row["nli"]
                                      for row in contrasts),
        "rows": contrasts})
    census = references()
    in_scope = {snapshot["incident_id"] for _, snapshot, _ in inputs}
    scoped_refs = [row for row in census if row["incident_id"] in in_scope]
    write_new(output / "rq2-reference-facts.json", scoped_refs)
    totals = rq2_metrics(inputs, scoped_refs, refs, repairs, reports, output)
    write_new(output / "rq2-metrics.json", totals)
    times = [row["latency_s"] for row in predictions.values() if "latency_s" in row]
    write_new(output / "resources.json", {"memory": memory.record, "nli_median_seconds": median(times) if times else None})
    print("reference classes:", Counter(refs[c]["label"] for c in claim_only), flush=True)
    print("rq2 totals:", totals, flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("review", "seal", "score"))
    cli.add_argument("--generation", type=Path, required=True)
    cli.add_argument("--generation-pin", required=True)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--review-file", type=Path)
    cli.add_argument("--references", type=Path)
    cli.add_argument("--references-pin")
    args = cli.parse_args()
    inputs = list(load_generation(args.generation, args.generation_pin))
    if args.mode == "review":
        review_view(inputs)
    else:
        folder = private_folder(args.output)
        if args.mode == "seal":
            seal(inputs, args.review_file, args.generation_pin, folder)
        else:
            score(inputs, args.references, args.references_pin, args.generation_pin, folder)
        write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})
