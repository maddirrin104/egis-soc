"""Actual generation on a preallocated exposed-lineage cohort; no scoring or model selection."""
from argparse import ArgumentParser
from dataclasses import replace
import json
from pathlib import Path
from time import perf_counter

from course_opt_generate_v1 import BASE, DATASET, DATASET_PIN, ArchivedObservation, local_readiness
from course_natural_generate_v1 import ArchivedGenerator
from course_rq12_v1 import CourseRetriever, QUERY, load_cases
from course_socbed_v1 import digest, minimized_fields, pinned, read, sha
from egis_soc.course_optimization_v1 import pack, rank
from egis_soc.operational_runtime import load_source
from egis_soc.pds01.development_runtime import AcceptedDevelopmentRetriever
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.summarization.generation import GenerationFailure
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

START = BASE / "course-semantic-start-v1-20261207-01" / "checkpoint.json"
SOURCE = Path("src/egis_soc/course_optimization_v1.py")
S0_SCOPE = ("host1_bestpractice/07", "host1_default/07", "S10")


def cohorts(plan):
    roles = plan["allocation"]
    rows = [(run, data) for run, data in load_cases(DATASET, DATASET_PIN).values()
            if run.rsplit("/", 1)[1] in roles["locked_natural_SOCBED_runs"]]
    if len(rows) != 8:
        raise ValueError("fixed_socbed_roster_changed")
    yield from rows
    for group in roles["locked_natural_PDS"]:
        base = load_source(group)
        events = tuple(dict(event, event_data=fields) for event in base.events
                       if (fields := minimized_fields(event)))
        if not events:
            raise ValueError("empty_minimized_pds_scope")
        yield group, replace(base, events=events)


def prepare(output, start_pin):
    plan = read(pinned(START, start_pin))
    pinned(SOURCE, plan["generator_code_sha256"])
    cases = []
    for run, data in cohorts(plan):
        retriever = (AcceptedDevelopmentRetriever(data) if data.source_dataset == "PDS-01"
                     else CourseRetriever(data))
        before = perf_counter()
        chronology, _, anchors, _ = rank(retriever, QUERY, incident_id=data.incident_id,
                                          tenant_id=data.tenant_id)
        events, packing = pack(anchors)
        if not events:
            raise ValueError("empty_ret5_scope")
        case = {"run": run, "incident_id": data.incident_id, "tenant_id": data.tenant_id,
                "dataset": data.source_dataset, "partition": data.partition, "lineage": data.lineage_group,
                "source_manifest_sha256": data.manifest_sha256, "events": plain(events),
                "packing": packing, "retrieval_seconds": perf_counter() - before}
        cases.append((f"{len(cases)+1:02d}", case))
        if run in S0_SCOPE:
            case["s0_events"] = plain(chronology[:3])
    write_new(output / "roster.json", dict(cases=cases, s0_scope=S0_SCOPE, start_sha256=start_pin))
    return cases


def run(plan, output, roster_pin):
    roster = read(pinned(plan / "roster.json", roster_pin))
    source_plan = read(pinned(START, roster["start_sha256"]))
    pinned(SOURCE, source_plan["generator_code_sha256"])
    config, guard = local_readiness()
    attempts = []
    write_new(output / "design-lock.json", {
        "mode": "LOCKED_NEW_DRAFTS_EXPOSED_LINEAGE_NOT_GOLD",
        "roster_sha256": roster_pin, "runner_sha256": sha(Path(__file__)),
        "generator_source_sha256": sha(SOURCE), "config_sha256": config.sha256,
        "retrieval": "RET5", "generator": config.generation.model_name,
        "generator_digest": config.generation.model_digest, "no_retries": True,
    })
    jobs = [(i, case, "s1") for i, case in roster["cases"]]
    jobs.extend((i, case, "s0") for i, case in roster["cases"] if case["run"] in roster["s0_scope"])
    with MemoryProbe() as memory:
        for index, case, arm in jobs:
            stem = f"{index}-{arm}"
            events = case["events" if arm == "s1" else "s0_events"]
            snapshot = {k: v for k, v in case.items() if k not in {"events", "s0_events"}}
            write_new(output / f"{stem}-input.json", {**snapshot, "events": events})
            generator = (ArchivedObservation if arm == "s1" else ArchivedGenerator)(guard, output, stem)
            before = perf_counter()
            try:
                draft = generator.claims(events, config)
                write_new(output / f"{stem}-draft.json", draft)
                status, count, error = "PARSED", len(draft["claims"]), None
            except (GenerationFailure, ValueError, OSError, TimeoutError) as exc:
                status, count, error = "FAILED", 0, type(exc).__name__
            receipt = {"stem": stem, "arm": arm, "run": case["run"], "status": status,
                       "claim_count": count, "error": error, "generation_seconds": perf_counter() - before,
                       "retrieval_seconds": case["retrieval_seconds"], "event_count": len(events),
                       "evidence_sha256": digest(events), "diagnostics": generator.last_diagnostics}
            write_new(output / f"{stem}-receipt.json", receipt)
            attempts.append(receipt)
            print(stem, case["run"], status, count, round(receipt["generation_seconds"], 2), flush=True)
    write_new(output / "generation-summary.json", {"attempts": attempts, "memory": memory.record})
    write_new(output / "manifest.json", {"files_sha256": file_pins(output)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "generate"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--plan", type=Path)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(private_folder(args.output), args.pin)
    else:
        run(args.plan, private_folder(args.output), args.pin)
