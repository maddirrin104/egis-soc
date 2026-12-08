"""Bounded role/temporal ablation on exposed SOCBED development evidence only."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from time import perf_counter
import ntpath
import re

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, decisions, design, model_digest
from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN
from course_natural_score_v1 import request_for
from course_rq12_v1 import jsonl
from course_semantic_bench_v1 import file_from, immutable_requests, metrics_for
from course_semantic_first_v1 import ANNOTATION, transition
from course_socbed_v1 import pinned, sha
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from egis_soc.course_evidence_grounding_obligations_v4 import VERSION, analyse
from egis_soc.course_evidence_grounding_v2 import aliases
from egis_soc.course_evidence_grounding_witness_v3 import analyse as witness_analysis, decide
from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_semantic_first_v1 import C, I, S, combined_label, nli_label
from egis_soc.course_semantic_verifier_v1 import observed_value, same_clock
from egis_soc.operational_runtime import ROOT, digest
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.semantic_rules_v6 import SYSMON

ARMS = ("witness-v3", "roles-v4", "temporal-v4", "joint-v4")
COMPARATORS = ("anchored-v1", "grounding-v2", "witness-v3", "matched-ml", "exact-rules-v4")
SAFE_NAME = re.compile(r"[a-z0-9_.-]{1,84}", re.I)


def source_diagnostics(cases):
    """Use only events already cited by the pinned development partition."""
    requests, references, seen = {}, {}, set()

    def add(parent, events, family, label, text, fields):
        key = f"{VERSION}-{len(requests) + 1:04d}"
        ids = tuple(e["evidence_id"] for e in events)
        requests[key] = request_for(parent.data, key, {"text": text, "citation_ids": ids})
        references[key] = {"annotation": ANNOTATION, "label": label, "family": family,
                           "lineage": parent.pair.incident_id, "fields": fields,
                           "source_pins": {e["evidence_id"]: e["raw_sha256"] for e in events}}

    for case in cases.values():
        events = checked_events(case)
        ids = tuple(sorted(e["evidence_id"] for e in events))
        if ids in seen:
            continue
        seen.add(ids)
        if len(events) == 1 and events[0]["provider"] == SYSMON and events[0]["event_id"] == 3:
            event, = events
            protocol = (observed_value(event, "Protocol") or "").lower()
            if protocol not in {"tcp", "udp"} or observed_value(event, "SourcePort") is not None:
                continue
            other = "udp" if protocol == "tcp" else "tcp"
            loc = f' on host {event["host"]} at {event["timestamp_utc"]}.'
            add(case, events, "role-paraphrase", S, f"{protocol} was the transport protocol" + loc, ("Protocol",))
            add(case, events, "role-polarity", C, f"The transport protocol was not {protocol}" + loc, ("Protocol",))
            add(case, events, "role-compound-missing", I,
                loc[1:-1] + f", the transport was {other} and the sender port was 49152.", ("Protocol", "SourcePort"))
        if (len(events) != 2 or not same_clock(events)
                or any((e["provider"], e["event_id"]) != (SYSMON, 1) for e in events)
                or len({e["source_ref"] for e in events}) != 2):
            continue
        left, right = sorted(events, key=lambda e: clock(e["timestamp_utc"]))
        images = tuple(observed_value(e, "Image") for e in (left, right))
        a, b = (ntpath.basename(value or "") for value in images)
        if (not SAFE_NAME.fullmatch(a) or not SAFE_NAME.fullmatch(b) or aliases(images[0]) & aliases(images[1])
                or clock(left["timestamp_utc"]) == clock(right["timestamp_utc"])):
            continue
        add(case, events, "temporal-paraphrase", S, f"The startup of {a} occurred before the launch of {b}.",
            ("Image", "timestamp_utc"))
        add(case, events, "temporal-reversal", C, f"The startup of {a} was observed after the launch of {b}.",
            ("Image", "timestamp_utc"))
    return requests, references


def evaluate(cases, model):
    base, legacy, graph, local = design(cases)
    views = {
        "witness-v3": {k: witness_analysis(req) for k, req in cases.items()},
        "roles-v4": {k: analyse(req, temporal=False) for k, req in cases.items()},
        "temporal-v4": {k: analyse(req, roles=False) for k, req in cases.items()},
        "joint-v4": {k: analyse(req) for k, req in cases.items()},
    }
    spans = tuple(dict.fromkeys((*local.values(), *(g.local_input for arm in views.values()
                                                    for g in arm.values() if g.local_input))))
    raw = list(model.scorer.scores((*legacy, *graph, *spans), batch_size=6))
    width = len(cases)
    whole_scores = raw[:2 * width]
    by_span = dict(zip(spans, raw[2 * width:], strict=True))
    baseline = decisions(cases, base, legacy, graph, local,
                         whole_scores + [by_span[pair] for pair in local.values()], "full")
    predictions = {}
    for index, k in enumerate(cases):
        whole = combined_label(raw[index]["scores"], raw[index + width]["scores"])
        pilot_span = views["witness-v3"][k].local_input
        span_score = by_span.get(pilot_span, {}).get("scores")
        local_vote = nli_label(span_score, minimum=.80, margin=.20)
        matched = local_vote if whole == I and local_vote in {S, C} else whole
        before = baseline[k]
        technical = before["technical_failure"] or (pilot_span is not None and local_vote is None)
        exact_rules = views["joint-v4"][k].rules_verdict
        arms = {**{a: before["arms"][a] for a in ("anchored-v1", "legacy-source-gate")},
                "grounding-v2": before["arms"]["full"], "matched-ml": matched,
                "exact-rules-v4": exact_rules}
        traces = {}
        for arm in ARMS:
            view = views[arm][k]
            label, reason = decide(view, matched, by_span.get(view.local_input, {}).get("scores"))
            arms[arm] = label
            traces[arm] = {"state": view.state, "reason": reason,
                           "bound": any(ob.evidence_ids for ob in view.obligations),
                           "temporal": any("CLOCK" in ob.reason for ob in view.obligations),
                           "eligibility_changed": view.operational_fact_eligible != base[k].operational_fact_eligible}
        predictions[k] = {"arms": {a: (None if technical else label) for a, label in arms.items()},
                          "technical_failure": technical, "traces": traces}
    return predictions, {"fresh_global_pairs": width, "fresh_global_forwards": sum(
        score["model_called"] for score in whole_scores), "fresh_unique_local_forwards": sum(
        score["model_called"] for score in by_span.values()), "reused_global_pairs": 0}


def summarize(rows, references):
    by_label = metrics_for(rows, references)
    return {
        "metrics": by_label, "technical_failures": sum(r["technical_failure"] for r in rows.values()),
        "transitions": {arm: {control: transition(rows, references, control, arm)
                              for control in COMPARATORS if arm != control} for arm in ARMS},
        "stages": {arm: {"states": dict(Counter(row["traces"][arm]["state"] for row in rows.values())),
                         "reasons": dict(Counter(row["traces"][arm]["reason"] for row in rows.values())),
                         **{field: sum(row["traces"][arm][field] for row in rows.values())
                            for field in ("bound", "eligibility_changed", "temporal")}} for arm in ARMS},
    }


def run(out):
    pinned(LOCK, LOCK_PIN)
    cases, inputs = immutable_requests(SPLIT, SPLIT_PIN, "development")
    ref_file = file_from(SPLIT, SPLIT_PIN, "development-references.jsonl")
    refs = {row["pair_id"]: row for row in jsonl(ref_file)}
    if cases.keys() != refs.keys():
        raise ValueError("development_reference_roster_drift")
    alternate, alt_refs = source_diagnostics(cases)
    if not alternate or cases.keys() & alternate.keys():
        raise ValueError("invalid_source_diagnostic_roster")
    # Pin the source and reference inventory independently, before any inference.
    split = file_from(SPLIT, SPLIT_PIN, "dataset-split-manifest.json")
    write_new(out / "source-diagnostic-references.json", alt_refs)
    write_new(out / "design.json", {
        "version": VERSION, "scope": "EXPOSED_DEVELOPMENT_ONLY_NOT_FRESH_SELECTION",
        "hypotheses": {"roles-v4": "source-bound paraphrases recover S/C without new false S/C",
                       "temporal-v4": "explicit named operands recover both directions without new false S/C"},
        "budget": "two isolated mechanism ablations and one joint arm, no training or retrospective tuning",
        "development_input_sha256": sha(file_from(SPLIT, SPLIT_PIN, "development-inputs.jsonl")),
        "development_reference_sha256": sha(ref_file), "split_contract_sha256": sha(split),
        "source_diagnostic_refs_sha256": sha(out / "source-diagnostic-references.json"),
        "source_diagnostic_request_sha256": digest({k: (req.pair.claim, req.citation_ids)
                                                     for k, req in alternate.items()}),
        "source_diagnostic_lineages": len({r["lineage"] for r in alt_refs.values()}),
        "development_lineages": len({row["lineage"] for row in inputs}),
        "source_sha256": {p: sha(ROOT / p) for p in (
            "scripts/course_evidence_grounding_development_v4.py",
            "src/egis_soc/course_evidence_grounding_obligations_v4.py",
            "scripts/course_evidence_grounding_v2.py", "src/egis_soc/course_evidence_grounding_v2.py",
            "src/egis_soc/course_evidence_grounding_witness_v3.py")},
        "model_lock_sha256": model_digest(), "new_training_rows": 0, "untouched_selection": False,
    })
    started = perf_counter()
    with MemoryProbe() as memory:
        model = Model()
        load_seconds = perf_counter() - started
        predictions, forwards = evaluate(cases | alternate, model)
    write_new(out / "predictions.json", predictions)
    write_new(out / "pre-scoring-seal.json", {"files_sha256": file_pins(out)})
    report = {name: summarize({k: predictions[k] for k in truth}, truth)
              for name, truth in (("authorized_development", refs), ("source_diagnostics", alt_refs))}
    write_new(out / "results.json", {"cohorts": report, "forwards": forwards, "cold_load_seconds": load_seconds,
                                     "wall_seconds": perf_counter() - started, "memory": memory.record})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
