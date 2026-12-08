"""Seal source-only review, then run actual matched course RQ1/RQ2."""
import argparse
from collections import Counter
import csv
from dataclasses import asdict
from pathlib import Path
import re
from statistics import mean, median, quantiles
from time import perf_counter_ns

from course_rq12_v1 import CourseNLI, CourseRequest, jsonl
from course_socbed_v1 import digest, pinned, read, sha
from egis_soc.development_data import DevelopmentData
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION, NLIPair
from egis_soc.offline_v6 import V6Config
from egis_soc.operational_quality import classification
from egis_soc.operational_runtime import parse_claims
from egis_soc.pds01.course_natural_observation_v2 import extend_proof
from egis_soc.pds01.course_natural_v1 import FIELDS, canonical_key, fuse, inventory, select_repairs, typed_proof
from egis_soc.pds01.d03_review_runtime import BASE_CONFIG, LEXICAL, ReviewVerifier, pinned_estimator
from egis_soc.pds01.development_candidate_v6 import structured_representation
from egis_soc.pds01.development_runtime import AcceptedDevelopmentV2, AcceptedVerifierInput
from egis_soc.pds01.remediation_candidate_v3 import RemediatedFieldRules, Verifier
from egis_soc.pds01.semantic_rules_v6 import SemanticRules
from egis_soc.pds01.semantic_verifier_v1 import representation
from egis_soc.w8_actual import LocalOnlyNLIBackend
from fasttrack_verifier import text_input
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

CANDIDATE = Path("src/egis_soc/pds01/course_natural_v1.py")
EXTENSION = Path("src/egis_soc/pds01/course_natural_observation_v2.py")
FROZEN_FACTS_PIN = "5609b6c849faabb13da6b02498db0b1ca92485fe8b10592f7e0d3514885e1c3f"
TRAINING_PIN = "29f0767665d7501e025ac609ea69d8f765d00fa3989e24ec818934e7446ff56a"
LABELS = {"S": "supported", "C": "contradicted", "I": "insufficient"}
ARMS = ("V0", "V1", "V2", "V3", "V3-Initial", "V3-Released", "D03-R2", "Structured-R2", "Expanded-CLS")
REPAIR_OBSERVATION = re.compile(
    r'Event (?P<code>\d+) on host "(?P<host>[A-Za-z0-9_.-]+)" recorded (?P<field>[A-Za-z]+) as '
    r'"(?P<value>[A-Za-z0-9_. -]+)" at (?P<time>\S+)\.'
)


def load_generation(root, pin):
    files = read(pinned(root / "manifest.json", pin))["files_sha256"]
    summary = read(pinned(root / "generation-summary.json", files["generation-summary.json"]))
    design = read(pinned(root / "design-lock.json", files["design-lock.json"]))
    cases = read(pinned(root / "inputs.json", design["input_sha256"]))
    if len(summary["attempts"]) != len(cases) * 2:
        raise ValueError("incomplete generation denominator")
    seen = set()
    attempts = {}
    for attempt in summary["attempts"]:
        case = cases[attempt["case"] - 1]
        stem, arm = attempt["stem"], attempt["baseline_arm"]
        key = (case["incident_id"], arm)
        if (key in seen or attempt["incident_id"] != key[0] or arm not in {"S0*", "S1"}
                or digest(case[arm]) != attempt["evidence_sha256"]):
            raise ValueError("generation roster or evidence differs")
        seen.add(key)
        exists = attempt["status"] == "PARSED"
        if exists:
            if not attempt["response_archived"] or not attempt["diagnostics"]["model_called"]:
                raise ValueError("not actual parsed generation")
            draft_file = f"{stem}-draft.json"
            draft = read(pinned(root / draft_file, files[draft_file]))
            parse_claims(draft, [event["evidence_id"] for event in case[arm]])
            if len(draft["claims"]) != attempt["claims"]:
                raise ValueError("draft changed")
        else:
            draft = {"claims": [], "uncertainties": []}
        attempts[stem] = (attempt, case, draft)
    return attempts, design


def source_snapshot(case, arm):
    return DevelopmentData(case["incident_id"], case["tenant_id"], case["partition"], case["lineage"],
                           case["dataset"], case["source_manifest_sha256"], tuple(case[arm]))


def claims_for(stem, draft):
    return [(f"{stem}-{i}", row) for i, row in enumerate(draft["claims"], 1)]


def seal_references(root, pin, reviews, output):
    attempts, _ = load_generation(root, pin)
    with reviews.open(encoding="utf-8-sig", newline="") as stream:
        manual = {}
        for claim_id, label, claim_type, fields, rationale in csv.reader(stream, delimiter="\t"):
            if claim_id in manual or label not in LABELS or not rationale.strip() or not claim_type.strip():
                raise ValueError(f"bad source review: {claim_id}")
            manual[claim_id] = (LABELS[label], claim_type, fields, rationale)
    result = {}
    for stem, (attempt, case, draft) in attempts.items():
        events = case[attempt["baseline_arm"]]
        for claim_id, row in claims_for(stem, draft):
            label, claim_type, fields, rationale = manual.pop(claim_id)
            keys = []
            for item in fields.split(",") if fields != "-" else ():
                ordinal, field = item.split(":")
                event = events[int(ordinal) - 1]
                if int(ordinal) < 1 or field not in FIELDS or event["evidence_id"] not in row["citation_ids"]:
                    raise ValueError("reference anchors outside the originally cited input")
                keys.append(canonical_key(event, field))
            if label != "supported" and keys:
                raise ValueError("non-supported claim cannot fill a coverage obligation")
            witnesses = [event for event in events if event["evidence_id"] in row["citation_ids"]]
            result[claim_id] = {"incident_id": case["incident_id"], "claim": row["text"],
                "permitted_evidence_ids": row["citation_ids"], "reference_label": label,
                "claim_type": claim_type, "annotation_rationale": rationale, "coverage_keys": keys,
                "entity_bindings": [{"evidence_id": event["evidence_id"], "host": event["host"],
                    "provider": event["provider"], "event_code": event["event_id"]} for event in witnesses],
                "cited_observed_times": [event["timestamp_utc"] for event in witnesses],
                "ambiguity_status": "UNRESOLVED_OR_UNOBSERVED" if label == "insufficient" else "ADJUDICATED",
                "provenance": ["AI_AGENT", "AI_ASSISTED_REFERENCE", "OWNER_DELEGATED", "NOT_GOLD"]}
    if manual:
        raise ValueError("unbound source-review rows")
    write_new(output / "references.json", {"generation_sha256": pin, "rows": result,
                                           "author_review_sha256": sha(reviews),
                                           "candidate_predictions_available_to_review": False})
    print(f"Frozen {len(result)} source-only references")


def request_for(data, claim_id, row):
    ids = tuple(row["citation_ids"])
    pair = NLIPair(claim_id, data.incident_id, data.tenant_id, row["text"], ids)
    if data.source_dataset == "PDS-01":
        return AcceptedVerifierInput.from_accepted_development(data, pair, citation_ids=ids)
    return CourseRequest(data, pair, (), ids)


def classify(request, comparison, rules):
    start = perf_counter_ns()
    v2, released = comparison.compare(request)
    nli_ns = perf_counter_ns() - start
    scores = dict(v2.nli_scores)
    if scores != dict(released.nli_scores):
        raise ValueError("paired RQ1 arms did not share a forward")
    start_rule = perf_counter_ns()
    initial = typed_proof(request, rules)
    proof = extend_proof(request, initial)
    initial_label, _ = fuse(initial, v2.prediction, scores, truncated=v2.truncated)
    label, reason = fuse(proof, v2.prediction, scores, truncated=v2.truncated)
    rule_ns = perf_counter_ns() - start_rule
    return {"proof": asdict(proof), "nli_scores": scores, "model_called": True,
            "truncated": v2.truncated, "latency_ns": nli_ns + rule_ns,
            "v3_reason": reason, "released_reason": released.decision_reason,
            "arms": {"V0": proof.label, "V2": v2.prediction, "V3": label, "V3-Initial": initial_label,
                     "V3-Released": released.prediction}}


def engineering(request, modern, lexical, expanded):
    compact = representation(request, "compact")
    structured = structured_representation(request)
    vector, elapsed, diagnostics = modern.d03.encode(request, compact)
    semantic = modern.backend.predict(request, structured)
    d03 = modern.d03.verdict(vector, elapsed, diagnostics)
    return {"V1": str(lexical.predict([text_input({"claim": request.pair.claim,
                                                  "premise": compact.premise})])[0]),
            "D03-R2": modern.fuse(request, compact, d03, "r2").prediction,
            "Structured-R2": modern.fuse(request, structured, semantic, "r2").prediction,
            "Expanded-CLS": str(expanded.predict(vector)[0]) if vector is not None else "insufficient"}


def run_corpus(attempts, output, training):
    import joblib
    import torch

    torch.set_num_threads(8)
    base = LocalOnlyNLIBackend()
    adapters = {pds: Verifier(cls(base), rules=RemediatedFieldRules({}))
                for pds, cls in ((False, CourseNLI), (True, AcceptedDevelopmentV2))}
    modern = ReviewVerifier(V6Config.load(BASE_CONFIG), "d03-r2", matched=True)
    lexical = pinned_estimator("tfidf-lr.joblib", LEXICAL)
    manifest = read(pinned(training / "manifest.json", TRAINING_PIN))["files_sha256"]
    expanded = joblib.load(pinned(training / "course-cls-lr.joblib", manifest["course-cls-lr.joblib"]))
    rules = SemanticRules()
    predictions, repairs, pairs = {}, {}, {}
    for stem, (attempt, case, draft) in attempts.items():
        if attempt["baseline_arm"] != "S1":
            continue
        data = source_snapshot(case, "S1")
        comparison = adapters[data.source_dataset == "PDS-01"]
        for claim_id, row in claims_for(stem, draft):
            try:
                request = request_for(data, claim_id, row)
                result = classify(request, comparison, rules)
            except (ValueError, RuntimeError, TypeError, OSError) as exc:
                predictions[claim_id] = {"arms": dict.fromkeys(ARMS, "FAILED"),
                                         "technical_failure": type(exc).__name__}
                continue
            try:
                result["arms"].update(engineering(request, modern, lexical, expanded))
            except (ValueError, RuntimeError, TypeError, OSError) as exc:
                result["engineering_failure"] = type(exc).__name__
                result["arms"].update(dict.fromkeys(("V1", "D03-R2", "Structured-R2", "Expanded-CLS"), "FAILED"))
            predictions[claim_id] = result
        s2 = [{**row, "claim_id": claim_id} for claim_id, row in claims_for(stem, draft)
              if predictions[claim_id]["arms"]["V3"] == "supported"]
        write_new(output / f"{stem}-s2.json", s2)
        fork = sha(output / f"{stem}-s2.json")
        pairs[stem] = {"s2_sha256": fork, "draft_status": attempt["status"], "selected": {}}
        if attempt["status"] != "PARSED":
            continue
        facts = inventory(data.events)
        covered = {key for row in s2 for key in predictions[row["claim_id"]]["proof"]["fact_keys"]}
        cache = {}
        for name, role_aware in (("baseline", False), ("role-aware", True)):
            selected, outstanding = select_repairs(facts, covered, role_aware=role_aware)
            pairs[stem]["selected"][name] = {"selected": [], "unselected": [fact.key for fact in outstanding]}
            s3 = list(s2)
            for fact in selected:
                if fact.key not in cache:
                    repair_id = fact.fact_id
                    row = {"text": fact.claim, "citation_ids": [fact.key[0]]}
                    try:
                        result = classify(request_for(data, repair_id, row), comparison, rules)
                    except (ValueError, RuntimeError, TypeError, OSError) as exc:
                        result = {"arms": {"V3": "FAILED"}, "technical_failure": type(exc).__name__}
                    cache[fact.key] = repair_id
                    repairs[repair_id] = {"fact": fact.record, "outcome": result, "claim": row}
                repair_id = cache[fact.key]
                pairs[stem]["selected"][name]["selected"].append(repair_id)
                if repairs[repair_id]["outcome"]["arms"]["V3"] == "supported":
                    s3.append({**repairs[repair_id]["claim"], "claim_id": repair_id})
            if sha(output / f"{stem}-s2.json") != fork or s3[:len(s2)] != s2:
                raise ValueError("matched S2 no longer identical")
            write_new(output / f"{stem}-s3-{name}.json", s3)
        print(f"{stem} verified {len(draft['claims'])} claims, {len(s2)} in S2, "
              f"{len(cache)} distinct actual repair rechecks", flush=True)
    return predictions, repairs, pairs


def rq1_metrics(predictions, references):
    ordered = sorted(predictions)
    result = {}
    if not ordered:
        return result
    truth = [references[claim_id]["reference_label"] for claim_id in ordered]
    classes = Counter(truth)
    for arm in ARMS:
        labels = [predictions[claim_id]["arms"][arm] for claim_id in ordered]
        metrics = classification(truth, labels)
        for value in (metrics["false_support"], metrics["false_contradiction"],
                      *(cell for row in metrics["per_class"].values()
                        for cell in (row["precision"], row["recall"]))):
            value.pop("wilson95_pairwise_descriptive", None)
        metrics["accuracy"] = sum(a == b for a, b in zip(truth, labels, strict=True)) / len(truth)
        metrics["observed_class_macro_f1"] = mean(metrics["per_class"][label]["f1"]
                                                   for label in classes)
        metrics["insufficient_to_contradicted"] = metrics["confusion_matrix"][2][1]
        metrics["decisive_n"] = sum(label in {"supported", "contradicted"} for label in labels)
        metrics["insufficient_n"] = labels.count("insufficient")
        metrics["candidate_abstained_n"] = labels.count("insufficient") if arm in {"V3", "V3-Initial"} else None
        metrics["uncertainty_caveat"] = "EXPOSED TWO SOURCE LINEAGES; NO INFERENTIAL CI"
        result[arm] = metrics
    return result


def rq2_metrics(attempts, facts, references, repairs, pairs, output):
    cases = []
    totals = {arm: Counter() for arm in ("S0*", "S1", "S2", "S3-baseline", "S3-role-aware")}
    for stem, (attempt, case, draft) in attempts.items():
        if attempt["baseline_arm"] != "S1":
            continue
        paired = attempts[stem.replace("-s1", "-s0")]
        case_refs = [row for row in facts if row["incident_id"] == case["incident_id"]]
        required = {tuple(row["key"]) for row in case_refs}
        s2 = read(pinned(output / f"{stem}-s2.json", pairs[stem]["s2_sha256"]))
        reports = {"S0*": paired[2]["claims"], "S1": draft["claims"], "S2": s2}
        if attempt["status"] == "PARSED":
            reports.update({f"S3-{kind}": read(output / f"{stem}-s3-{kind}.json")
                            for kind in ("baseline", "role-aware")})
        else:
            reports.update({"S3-baseline": [], "S3-role-aware": []})
        keys_available = {event["evidence_id"] for event in case["S1"]}
        row = {"case": stem, "run": case["run"], "source": case["dataset"], "arm_counts": {},
               "reference_facts": len(required),
               "reference_evidence_recalled": sum(key[0] in keys_available for key in required),
               "reference_facts_extractable": len(required & {fact.key for fact in inventory(case["S1"])}),
               "generation_status": {"S0*": paired[0]["status"], "S1": attempt["status"]}}
        for arm, claims in reports.items():
            current = case["S0*" if arm == "S0*" else "S1"]
            event_map = {event["evidence_id"]: event for event in current}
            covered, supported, valid = set(), 0, 0
            for index, claim in enumerate(claims, 1):
                claim_id = claim.get("claim_id", f"{paired[0]['stem'] if arm == 'S0*' else stem}-{index}")
                ids = claim["citation_ids"]
                is_valid = bool(ids) and set(ids) <= event_map.keys()
                valid += is_valid
                if not is_valid:
                    continue
                if claim_id in references:
                    reference = references[claim_id]
                    if reference["reference_label"] == "supported":
                        supported += 1
                        covered.update(map(tuple, reference["coverage_keys"]))
                else:
                    fact = repairs[claim_id]["fact"]
                    eid, field, value = fact["key"]
                    event = event_map[eid]
                    parsed = REPAIR_OBSERVATION.fullmatch(claim["text"])
                    # Independent exact observation check, not a verifier verdict.
                    if (parsed and ids == [eid] and parsed["code"] == str(event["event_id"])
                            and parsed["host"] == event["host"] and parsed["time"] == event["timestamp_utc"]
                            and parsed["field"] == field and parsed["value"].casefold() == value
                            and canonical_key(event, field) == (eid, field, value)):
                        covered.add((eid, field, value))
                        supported += 1
            counts = {"facts": len(required), "covered": len(covered & required), "claims": len(claims),
                      "supported": supported, "unsupported": len(claims) - supported,
                      "valid_citations": valid,
                      "generation_failed": int(row["generation_status"]["S0*" if arm == "S0*" else "S1"] != "PARSED")}
            row["arm_counts"][arm] = counts
            totals[arm].update(counts)
        # Single-field repair bound, before acceptance. No estimated hit is a measured recovery.
        exact_s2 = {tuple(key) for claim in s2
                    for key in references[claim["claim_id"]]["coverage_keys"]}
        recallable_missing = sum(key not in exact_s2 and key[0] in keys_available for key in required)
        row["repair_coverage_upper_bounds"] = {str(cap): row["arm_counts"]["S2"]["covered"]
             + min(cap, recallable_missing) if attempt["status"] == "PARSED" else 0 for cap in (2, 4, 6)}
        cases.append(row)
    return {"totals": totals, "cases": cases}


def score(args, out):
    attempts, plan = load_generation(args.generation, args.generation_pin)
    sealed = read(pinned(args.references, args.references_pin))
    if sealed["generation_sha256"] != args.generation_pin:
        raise ValueError("references not sealed for these drafts")
    references = sealed["rows"]
    expected = {claim_id for stem, (_, _, draft) in attempts.items() for claim_id, _ in claims_for(stem, draft)}
    if expected != set(references):
        raise ValueError("natural reference denominator changed")
    files = read(pinned(args.supplemental / "freeze.json", FROZEN_FACTS_PIN))["files_sha256"]
    facts = jsonl(pinned(args.supplemental / "critical-facts.jsonl", files["critical-facts.jsonl"]))
    write_new(out / "score-lock.json", {"generation_sha256": args.generation_pin,
        "references_sha256": args.references_pin, "candidate_sha256": sha(pinned(CANDIDATE, args.candidate_pin)),
        "extension_sha256": sha(pinned(EXTENSION, args.extension_pin)),
        "script_sha256": sha(Path(__file__)), "model_id": MODEL_ID, "revision": MODEL_REVISION,
        "rq2_reference_sha256": files["critical-facts.jsonl"], "training_sha256": TRAINING_PIN,
        "cohort": plan["cohort"], "pds_cfr": "NA_NO_COMPATIBLE_PREEXISTING_MINIMIZED_REFERENCE",
        "mandatory_review": True, "automatic_admission": False})
    with MemoryProbe() as memory:
        predictions, repairs, pairs = run_corpus(attempts, out, args.training)
    write_new(out / "predictions.json", predictions)
    write_new(out / "repair-rechecks.json", repairs)
    write_new(out / "s2-forks.json", pairs)
    write_new(out / "rq1-metrics.json", rq1_metrics(predictions, references))
    write_new(out / "rq1-errors.json", [
        {"claim_id": key, "reference": references[key]["reference_label"], "arm": arm,
         "prediction": label, "source_rationale": references[key]["annotation_rationale"]}
        for key, result in predictions.items() for arm, label in result["arms"].items()
        if label != references[key]["reference_label"]
    ])
    groups = {"PDS-01": lambda attempt, case: case["dataset"] == "PDS-01",
              "windows": lambda attempt, case: "bestpractice" in case["run"],
              "network": lambda attempt, case: "default" in case["run"],
              "claim-held-out": lambda attempt, case: attempt["case"] >= 6}
    for group, includes in groups.items():
        stems = {stem for stem, (attempt, case, _) in attempts.items()
                 if attempt["baseline_arm"] == "S1" and includes(attempt, case)}
        subset = {key: value for key, value in predictions.items() if key.rsplit("-", 1)[0] in stems}
        write_new(out / f"rq1-{group}-metrics.json", rq1_metrics(subset, references))
    write_new(out / "rq2-metrics.json", rq2_metrics(attempts, facts, references, repairs, pairs, out))
    latency = [row["latency_ns"] / 1e6 for row in predictions.values() if "latency_ns" in row]
    write_new(out / "execution-receipt.json", {
        "actual_shared_nli_forwards": sum(row.get("model_called", False) for row in predictions.values()),
        "actual_distinct_repair_rechecks": sum(row["outcome"].get("model_called", False) for row in repairs.values()),
        "nli_pair_latency_p50_ms": median(latency) if latency else None,
        "nli_pair_latency_p95_ms": quantiles(latency, n=100, method="inclusive")[94] if len(latency) > 1 else None,
        "nli_input_truncations": sum(row.get("truncated", False) for row in predictions.values()),
        "qwen_requests_reissued": 0,
    })
    write_new(out / "memory.json", memory.record)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--generation", type=Path, required=True)
    cli.add_argument("--generation-pin", required=True)
    cli.add_argument("--output", type=Path, required=True)
    modes = cli.add_subparsers(dest="mode", required=True)
    seal = modes.add_parser("seal-references")
    seal.add_argument("--reviews", type=Path, required=True)
    run = modes.add_parser("score")
    for name in ("references", "training", "supplemental"):
        run.add_argument(f"--{name}", type=Path, required=True)
    run.add_argument("--references-pin", required=True)
    run.add_argument("--candidate-pin", required=True)
    run.add_argument("--extension-pin", required=True)
    args = cli.parse_args()
    folder = private_folder(args.output)
    if args.mode == "seal-references":
        seal_references(args.generation, args.generation_pin, args.reviews, folder)
    else:
        score(args, folder)
