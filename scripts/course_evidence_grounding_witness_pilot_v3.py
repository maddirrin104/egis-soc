
"""Independently authored pilot of wider observation alignment; no retrospective fit."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from time import perf_counter

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, TYPE, design, suite
from course_semantic_bench_v1 import metrics_for
from course_semantic_first_v1 import ANNOTATION, transition
from course_socbed_v1 import pinned, read, sha
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from egis_soc.course_evidence_grounding_v2 import adjudicate
from egis_soc.course_evidence_grounding_witness_v3 import analyse, decide
from egis_soc.course_semantic_first_v1 import C, I, S, combined_label, nli_label
from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.operational_runtime import ROOT, digest, make_request

FIXTURE = ROOT / "experiments/course-evidence-witness-pilot-v3.json"


def cases_from_fixture():
    doc = read(FIXTURE)
    if doc["annotation"] != ANNOTATION or doc["schema"] != "course-grounding-witness-pilot-v3":
        raise ValueError("unexpected_witness_pilot_fixture")
    previous, _ = suite()
    old_claims = {case.pair.claim.casefold() for split in previous.values() for case in split.values()}
    cases, refs = {}, {}
    for row in doc["groups"]:
        lineage = row["id"]
        host = "probe-" + lineage
        scope = "pilot3-" + lineage
        events = []
        for index, (kind, fields, second) in enumerate(row["events"], 1):
            provider, channel, code = TYPE[kind]
            event = {"evidence_id": f"{scope}-{index}", "incident_id": scope, "tenant_id": "witness-pilot-v3",
                     "event_id": code, "host": host, "source_ref": f"synthetic://witness-pilot-v3/{lineage}/{index}",
                     "provider": provider, "channel": channel, "event_data": fields,
                     "timestamp_utc": f"2026-04-17T10:00:{second:02d}Z"}
            events.append(_freeze(event | {"raw_sha256": digest(event)}))
        case = DevelopmentData(scope, "witness-pilot-v3", "train", "SYNTHETIC", "synthetic", None, tuple(events))
        ids = tuple(event["evidence_id"] for event in events)
        for index, item in enumerate(row["cases"], 1):
            key = f"{scope}-claim-{index}"
            if item["claim"].casefold() in old_claims or key in cases:
                raise ValueError("pilot_fixture_overlap")
            old_claims.add(item["claim"].casefold())
            cases[key] = make_request(case, key, item["claim"], ids)
            refs[key] = item | {"lineage": lineage, "annotation": ANNOTATION, "citations": ids,
                                "source_pins": {e["evidence_id"]: e["raw_sha256"] for e in events}}
    return cases, refs


def run(out):
    pinned(LOCK, LOCK_PIN)
    cases, refs = cases_from_fixture()
    base, legacy, graph, local = design(cases)
    broad = {key: analyse(req) for key, req in cases.items()}
    span_pairs = list(dict.fromkeys((*local.values(), *(g.local_input for g in broad.values() if g.local_input))))
    tick = perf_counter()
    with MemoryProbe() as memory:
        model = Model()
        load_seconds = perf_counter() - tick
        scores = list(model.scorer.scores(legacy + graph + span_pairs, batch_size=6))
    width = len(cases)
    by_span = dict(zip(span_pairs, scores[2 * width:], strict=True))
    rows = {}
    for idx, key in enumerate(cases):
        raw = scores[idx]["scores"]
        alt = scores[width + idx]["scores"]
        common = combined_label(raw, alt)
        old_local = by_span.get(base[key].local_input, {}).get("scores")
        new_local = by_span.get(broad[key].local_input, {}).get("scores")
        vote = nli_label(new_local, minimum=.80, margin=.20)
        matched = vote if common == I and vote in {S, C} else common
        old, prev_origin = adjudicate(base[key], common, old_local)
        new, origin = decide(broad[key], matched, new_local)
        rows[key] = {
            "arms": {"v2": old, "matched-ml": matched or I, "exact-rules": broad[key].rules_verdict, "witness-v3": new},
            "old_origin": prev_origin, "origin": origin, "old_state": base[key].state, "new_state": broad[key].state,
            "operational_eligible": broad[key].operational_fact_eligible,
            "eligibility_changed": broad[key].operational_fact_eligible != base[key].operational_fact_eligible,
            "witness_evidence": [ob.evidence_ids for ob in broad[key].obligations],
        }
    write_new(out / "predictions.json", rows)
    write_new(out / "reference.json", refs)
    transitions = {control: transition(rows, refs, control, "witness-v3")
                   for control in ("v2", "matched-ml", "exact-rules")}
    write_new(out / "results.json", {
        "scope": "DEVELOPMENT_PILOT_ONLY_NO_FROZEN_EVALUATION_OR_SELECTION",
        "fixture_sha256": sha(FIXTURE), "runner_sha256": sha(Path(__file__)),
        "verifier_sha256": sha(ROOT / "src/egis_soc/course_evidence_grounding_witness_v3.py"),
        "metrics": metrics_for(rows, refs), "transitions": transitions,
        "direction_sources": dict(Counter(row["origin"] for row in rows.values())),
        "fresh_model_views": sum(score["model_called"] for score in scores),
        "local_pairs": len(by_span), "operational_eligibility_changes": sum(r["eligibility_changed"] for r in rows.values()),
        "cold_load_seconds": load_seconds, "wall_seconds": perf_counter() - tick, "memory": memory.record,
        "retained_only_if_no_new_false_s_c": not any(
            transitions["v2"][name] for name in ("false_supports_introduced", "false_contradictions_introduced")),
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
