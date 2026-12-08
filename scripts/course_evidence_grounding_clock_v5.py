"""Check two record locators when executable names do not identify occurrences."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from time import perf_counter

from course_evidence_grounding_development_v4 import evaluate
from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, model_digest
from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN
from course_natural_score_v1 import request_for
from course_semantic_bench_v1 import immutable_requests, metrics_for
from course_semantic_first_v1 import ANNOTATION, transition
from course_socbed_v1 import pinned, sha
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from egis_soc.course_evidence_grounding_clock_v5 import VERSION, analyse
from egis_soc.course_evidence_grounding_v2 import assess
from egis_soc.course_final_rq1_verifier_v1 import clock
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.course_semantic_verifier_v1 import same_clock
from egis_soc.operational_runtime import ROOT, digest
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events


def prepare():
    original, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    scoped = defaultdict(dict)
    parents = {}
    for request in original.values():
        scope = (request.pair.incident_id, request.pair.tenant_id)
        parents[scope] = request.data
        for event in checked_events(request):
            scoped[scope][event["evidence_id"]] = event
    cases, refs = {}, {}
    for scope, events in scoped.items():
        pairs = (tuple(sorted((a, b), key=lambda e: clock(e["timestamp_utc"])))
                 for a, b in combinations(events.values(), 2)
                 if same_clock((a, b)) and a["source_ref"] != b["source_ref"]
                 and clock(a["timestamp_utc"]) != clock(b["timestamp_utc"]))
        pair = next(pairs, None)
        if not pair:
            continue
        left, right = (f'event {e["event_id"]} on host "{e["host"]}" at {e["timestamp_utc"]}' for e in pair)
        for label, relation, citations in ((S, "was logged earlier than", pair),
                                            (C, "was logged later than", pair),
                                            (I, "was logged earlier than", pair[:1])):
            key = f"{VERSION}-{len(cases) + 1:03d}"
            cases[key] = request_for(parents[scope], key, {"text": f"The {left} {relation} the {right}.",
                                                          "citation_ids": [e["evidence_id"] for e in citations]})
            refs[key] = {"label": label, "annotation": ANNOTATION, "lineage": scope[0],
                         "source_pins": {e["evidence_id"]: e["raw_sha256"] for e in citations}}
    return cases, refs


def run(out):
    pinned(LOCK, LOCK_PIN)
    cases, refs = prepare()
    write_new(out / "references.json", refs)
    write_new(out / "design.json", {
        "scope": "EXPOSED_DEVELOPMENT_CLOCK_MECHANISM_ONLY", "split_sha256": SPLIT_PIN,
        "hypothesis": "two explicit, in-scope source record locators resolve temporal direction; removal does not refute",
        "request_sha256": digest({k: (r.pair.claim, r.citation_ids) for k, r in cases.items()}),
        "references_sha256": sha(out / "references.json"),
        "source_sha256": {name: sha(ROOT / name) for name in (
            "scripts/course_evidence_grounding_clock_v5.py", "src/egis_soc/course_evidence_grounding_clock_v5.py",
            "scripts/course_evidence_grounding_development_v4.py",
            "src/egis_soc/course_evidence_grounding_obligations_v4.py")},
        "model_lock_sha256": model_digest(), "lineages": len({ref["lineage"] for ref in refs.values()}),
        "new_training_rows": 0, "untouched_selection": False,
    })
    started = perf_counter()
    with MemoryProbe() as memory:
        model = Model()
        load_seconds = perf_counter() - started
        rows, forwards = evaluate(cases, model)
    for key, row in rows.items():
        assessed = analyse(cases[key])
        used = assessed.obligations[0].reason.startswith(("SOURCE_BOUND_LOCATOR_CLOCK", "CLOCK_"))
        clock_label = assessed.rules_verdict if used else row["arms"]["joint-v4"]
        row["arms"]["clock-v5"] = clock_label if not row["technical_failure"] else None
        row["arms"]["exact-rules-v5"] = assessed.rules_verdict if not row["technical_failure"] else None
        row["clock_v5_state"] = assessed.state
        row["clock_v5_bound"] = bool(assessed.obligations[0].evidence_ids)
        row["eligibility_changed"] = assessed.operational_fact_eligible != assess(cases[key]).operational_fact_eligible
    write_new(out / "predictions.json", rows)
    write_new(out / "pre-scoring-seal.json", {"files_sha256": file_pins(out)})
    write_new(out / "results.json", {
        "metrics": metrics_for(rows, refs),
        "transitions": {control: transition(rows, refs, control, "clock-v5") for control in (
            "anchored-v1", "grounding-v2", "witness-v3", "joint-v4", "matched-ml", "exact-rules-v5")},
        "states": dict(Counter(row["clock_v5_state"] for row in rows.values())),
        "bound": sum(row["clock_v5_bound"] for row in rows.values()),
        "eligibility_changes": sum(row["eligibility_changed"] for row in rows.values()),
        "technical_failures": sum(row["technical_failure"] for row in rows.values()),
        "forwards": forwards, "cold_load_seconds": load_seconds, "wall_seconds": perf_counter() - started,
        "memory": memory.record,
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(private_folder(parser.parse_args().output))
