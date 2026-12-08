"""Create-only retrieval and generation experiments on the preregistered cohorts."""
from argparse import ArgumentParser
from collections import defaultdict
import csv
from pathlib import Path
from time import perf_counter

import psutil

from course_natural_generate_v1 import ArchivedGenerator, DATASET_PIN
from course_natural_score_v1 import FROZEN_FACTS_PIN
from course_rq12_v1 import CourseRetriever, QUERY, jsonl, load_cases
from course_socbed_v1 import digest, pinned, read, sha
from egis_soc.course_optimization_v1 import (
    EVIDENCE_BYTES, RECORD_LIMIT, ObservationGenerator, category, duplicate_key, pack, rank,
)
from egis_soc.homelab_runtime_v1 import OllamaIdentity, loopback_pid, readiness
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.summarization.generation import GenerationFailure
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

BASE = Path("D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1")
BASELINE = BASE / "course-opt-baseline-v1-20261206-01" / "baseline-lock.json"
BASELINE_PIN = "d574fbbb1b90f7af93bd310f540980097788f968ede08716406cf9cc195e4a91"
OLLAMA_PIN = "9eaec399fd941073f8ddfbd56e0447f77fca5c006b26b8b1874a7fb12719b2a0"
SOURCE = Path("src/egis_soc/course_optimization_v1.py")
CONFIGS = {
    "RET0": ("bm25", 3, False), "RET1": ("source_time", 3, False),
    "RET2": ("bm25", 5, False), "RET3": ("bm25", 10, False),
    "RET4": ("bm25", 20, False), "RET5": ("event_family_anchors", 20, False),
    "RET6": ("lexical_then_anchors", 20, True), "RET7": ("anchors_then_lexical", 10, True),
    "RET8": ("anchors_then_lexical", 20, True),
}
DATASET = BASE / "course-project-v1-20261206-04"


def checked_lock():
    return read(pinned(BASELINE, BASELINE_PIN))


def references():
    data = BASE / "course-eval-freeze-v1-20261206-02"
    files = read(pinned(data / "freeze.json", FROZEN_FACTS_PIN))["files_sha256"]
    return jsonl(pinned(data / "critical-facts.jsonl", files["critical-facts.jsonl"]))


def cohort(group):
    cases = load_cases(DATASET, DATASET_PIN)
    for entry in checked_lock()["cohort"][group]:
        run, data = cases[entry["incident_id"]]
        if run != entry["run"] or len(data.events) != entry["records"]:
            raise ValueError("preallocated_course_case_changed")
        yield run, data


def variants(data):
    start = perf_counter()
    sources = rank(CourseRetriever(data), QUERY, incident_id=data.incident_id, tenant_id=data.tenant_id)
    rank_seconds = perf_counter() - start
    chronology, lexical, anchors, hybrid = sources
    orders = {"source_time": chronology, "bm25": lexical, "event_family_anchors": anchors,
              "lexical_then_anchors": lexical + anchors, "anchors_then_lexical": hybrid}
    for name, (selector, cap, dedup) in CONFIGS.items():
        start = perf_counter()
        events, diagnostics = pack(orders[selector], limit=cap, dedup=dedup)
        yield name, events, diagnostics, rank_seconds + perf_counter() - start


def csv_rows(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)


def benchmark(folder):
    lock = checked_lock()
    history = read(BASE / "course-natural-generation-v1-20261206-01" / "inputs.json")
    cases = load_cases(DATASET, DATASET_PIN)
    facts = defaultdict(list)
    for fact in references():
        facts[fact["incident_id"]].append(fact)
    dev = {entry["incident_id"] for entry in lock["cohort"]["development"]}
    rows, audit = [], []
    with MemoryProbe() as mem:
        for old in history:
            case_id = old["incident_id"]
            if case_id not in cases:
                continue
            run, data = cases[case_id]
            eligible = {e["evidence_id"] for e in data.events}
            expected = {fact["key"][0] for fact in facts[case_id]}
            for name, events, diagnostics, elapsed in variants(data):
                ids = {event["evidence_id"] for event in events}
                if not ids <= eligible or (name == "RET0" and list(ids) and
                        [e["evidence_id"] for e in events] != [e["evidence_id"] for e in old["S1"]]):
                    raise ValueError("historical_retrieval_mismatch_or_scope_drift")
                hit = sum(f["key"][0] in ids for f in facts[case_id])
                rows.append({"profile": name, "run": run, "selection_development": case_id in dev,
                             "facts": len(facts[case_id]), "observable_facts": sum(
                                 f["key"][0] in eligible for f in facts[case_id]),
                             "covered": hit, "relevant_evidence": len(expected),
                             "recalled_evidence": len(ids & expected), "records": len(ids),
                             "categories": len({category(e) for e in events}),
                             "hosts": len({e["host"] for e in events}),
                             "duplicate_records": len(events) - len({duplicate_key(e) for e in events}),
                             "evidence_bytes": diagnostics["serialized_bytes"], "whole_field_truncations": 0,
                             "scope_violations": 0, "retrieval_seconds_shared_ranking_cost": elapsed})
                for fact in facts[case_id]:
                    eid = fact["key"][0]
                    audit.append({"run": run, "profile": name, "fact_id": fact["fact_id"],
                                  "state": "RETRIEVED" if eid in ids else (
                                      "NOT_RETRIEVED" if eid in eligible else "NOT_IN_ADMITTED_SCOPE")})
    csv_rows(folder / "retrieval-benchmark.csv", rows)
    with (folder / "retrieval-evidence-coverage.jsonl").open("x", encoding="utf-8") as output:
        import json
        for row in audit:
            output.write(json.dumps(row) + "\n")
    write_new(folder / "retrieval-error-analysis.json", [row for row in audit if row["state"] != "RETRIEVED"])
    write_new(folder / "retrieval-configurations.json", CONFIGS)
    totals = {}
    for name in CONFIGS:
        subset = [row for row in rows if row["profile"] == name and row["selection_development"]]
        totals[name] = {key: sum(row[key] for row in subset)
                        for key in ("covered", "facts", "categories", "records", "evidence_bytes")}
    # Deterministic tie break on breadth, then fewer bytes; no locked facts are read for selection.
    winner = max(totals, key=lambda name: (totals[name]["covered"], totals[name]["categories"],
                                          -totals[name]["evidence_bytes"]))
    write_new(folder / "selected-retrieval-config.json", {"profile": winner, "totals": totals,
              "max_records": RECORD_LIMIT, "evidence_bytes": EVIDENCE_BYTES, "memory": mem.record,
              "baseline_sha256": BASELINE_PIN, "retrieval_code_sha256": sha(SOURCE), "query": QUERY})
    print(winner, totals, flush=True)


class RecoverArchivedGenerator(ArchivedGenerator):
    """Recover a completed transport after receipt serialization failed, without a retry."""

    def _request(self, path, *args, **kwargs):
        if path != "/api/generate":
            return super()._request(path, *args, **kwargs)
        self.guard.check()
        payload = read(self.recovery / f"{self.stem}-request.json")
        if payload != kwargs["payload"]:
            raise ValueError("recovery_payload_changed")
        result = read(self.recovery / f"{self.stem}-response.json")
        write_new(self.output / f"{self.stem}-request.json", payload)
        write_new(self.output / f"{self.stem}-response.json", result)
        self.original_transport_seconds = result.get("total_duration", 0) / 1e9
        return result


class ArchivedObservation(ObservationGenerator):
    def __init__(self, guard, output, stem):
        super().__init__(guard)
        self.output, self.stem = output, stem

    def _request(self, path, *args, **kwargs):
        if path == "/api/generate":
            write_new(self.output / f"{self.stem}-request.json", kwargs["payload"])
        result = super()._request(path, *args, **kwargs)
        if path == "/api/generate":
            write_new(self.output / f"{self.stem}-response.json", result)
        return result


def local_readiness():
    # Same signed binary hash as the existing local readiness receipt. The
    # development process is required to be owned by this operator account.
    proc = psutil.Process(loopback_pid())
    return readiness(OllamaIdentity(proc.exe(), OLLAMA_PIN, psutil.Process().username()))


def generate(folder, group, retrieval_file, final_plan=None, recovery=None):
    choice = read(retrieval_file)
    if (choice["retrieval_code_sha256"] != sha(SOURCE) or choice["baseline_sha256"] != BASELINE_PIN):
        raise ValueError("selected_retrieval_stale")
    if group == "locked":
        if final_plan is None:
            raise ValueError("locked_evaluation_requires_precommitted_candidate")
        final = read(final_plan)
        if final["retrieval_sha256"] != sha(retrieval_file) or any(
                sha(Path(path)) != pin for path, pin in final["code_sha256"].items()):
            raise ValueError("locked_pipeline_drift")
    config, guard = local_readiness()
    write_new(folder / "design-lock.json", {
        "population": group, "baseline_sha256": BASELINE_PIN, "retrieval_sha256": sha(retrieval_file),
        "retrieval_profile": choice["profile"], "generator_sha256": sha(SOURCE),
        "runner_sha256": sha(Path(__file__)), "baseline_config_sha256": config.sha256,
        "final_plan_sha256": sha(final_plan) if final_plan else None,
        "generator": config.generation.model_name, "generator_digest": config.generation.model_digest,
        "num_ctx": config.generation.num_ctx, "num_predict": config.generation.num_predict,
        "seed": config.generation.seed, "temperature": config.generation.temperature,
        "no_retries": True,
    })
    complete = []
    with MemoryProbe() as memory:
        for idx, (run, data) in enumerate(cohort("development" if group == "refine" else group), 1):
            if group in {"development", "refine"} and not run.startswith("host1_"):
                continue
            evidence = {name: (events, timing) for name, events, _, timing in variants(data)}
            jobs = (("p2", choice["profile"], ArchivedObservation),) if group == "refine" else (
                    ("p1", choice["profile"], ArchivedGenerator),
                    ("p2", choice["profile"], ArchivedObservation)) if group == "development" else (
                    ("s0", "RET1", ArchivedGenerator), ("s1", choice["profile"], ArchivedObservation))
            for arm, profile, factory in jobs:
                stem = f"{idx:02d}-{arm}"
                events, retrieval_seconds = evidence[profile]
                recover = recovery is not None and factory is ArchivedGenerator and (
                    recovery / f"{stem}-response.json").is_file()
                generator = (RecoverArchivedGenerator if recover else factory)(guard, folder, stem)
                if recover:
                    generator.recovery = recovery
                write_new(folder / f"{stem}-input.json", {"run": run, "incident_id": data.incident_id,
                          "tenant_id": data.tenant_id, "dataset": data.source_dataset,
                          "partition": data.partition, "lineage": data.lineage_group,
                          "source_manifest_sha256": data.manifest_sha256, "events": plain(events)})
                start = perf_counter()
                try:
                    draft = generator.claims(events, config)
                    write_new(folder / f"{stem}-draft.json", draft)
                    status, count, error = "PARSED", len(draft["claims"]), None
                except (GenerationFailure, ValueError, OSError, TimeoutError) as exc:
                    status, count, error = "FAILED", 0, type(exc).__name__
                receipt = {"stem": stem, "arm": arm, "run": run, "profile": profile, "status": status,
                           "claim_count": count, "error": error, "generation_seconds": (generator.original_transport_seconds if recover
                                                                 else perf_counter() - start),
                           "reused_identical_actual_response": recover,
                           "retrieval_seconds": retrieval_seconds, "event_count": len(events),
                           "evidence_sha256": digest(plain(events)), "diagnostics": generator.last_diagnostics}
                write_new(folder / f"{stem}-receipt.json", receipt)
                complete.append(receipt)
                print(stem, status, count, round(receipt["generation_seconds"], 2), flush=True)
    write_new(folder / "generation-summary.json", {"attempts": complete, "memory": memory.record})
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("benchmark", "development", "refine", "locked"))
    cli.add_argument("--output", required=True, type=Path)
    cli.add_argument("--retrieval", type=Path)
    cli.add_argument("--final-plan", type=Path)
    cli.add_argument("--recover-development", type=Path)
    args = cli.parse_args()
    if args.mode != "benchmark" and args.retrieval is None:
        cli.error("generation requires a selected retrieval configuration")
    if args.recover_development and args.mode != "development":
        cli.error("transport recovery is limited to development")
    target = private_folder(args.output)
    if args.mode == "benchmark":
        benchmark(target)
        write_new(target / "manifest.json", {"files_sha256": file_pins(target)})
    else:
        generate(target, args.mode, args.retrieval, args.final_plan, args.recover_development)
