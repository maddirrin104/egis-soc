"""Generate and archive the fixed course cohort through the existing Ollama guard."""
import argparse
from dataclasses import replace
import os
from pathlib import Path
from time import perf_counter
from urllib.request import ProxyHandler, build_opener

from course_rq12_v1 import CourseRetriever, QUERY, load_cases
from course_socbed_v1 import digest, minimized_fields, sha
from egis_soc.homelab_runtime_v1 import OllamaIdentity, readiness
from egis_soc.homelab_splunk_v1 import NoRedirect
from egis_soc.operational_runtime import ActualGenerator, load_source
from egis_soc.pds01.development_runtime import AcceptedDevelopmentRetriever
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.summarization.generation import GenerationFailure
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

DATASET_PIN = "ce1d38d0312eb54947c34c5f7e4b1583e9860ec434dc7954c5d873c7abedf946"
RUNS = {"03", "05"}
PDS_GROUPS = ("S03", "S12")
PLAN_PATH = Path("docs/course-natural-evaluation-plan-v1.md")


def inputs(data_root, limit):
    cohort = [(run, data) for run, data in load_cases(data_root, DATASET_PIN).values()
              if run.rsplit("/", 1)[1] in RUNS]
    if len(cohort) != 8:
        raise ValueError("fixed course cohort is incomplete")
    for group in PDS_GROUPS:
        original = load_source(group)
        # Only the minimized field view leaves the accepted-development loader.
        # Source locators/hashes stay in the private evidence snapshot.
        events = tuple(dict(event, event_data=fields) for event in original.events
                       if (fields := minimized_fields(event)))
        if not events:
            raise ValueError("no minimized PDS evidence for fixed course cohort")
        cohort.append((group, replace(original, events=events)))
    for run, data in cohort:
        retriever = AcceptedDevelopmentRetriever(data) if data.source_dataset == "PDS-01" else CourseRetriever(data)
        hits = retriever.search(QUERY, incident_id=data.incident_id, tenant_id=data.tenant_id, limit=limit)
        source_first = sorted(data.events, key=lambda e: (e["timestamp_utc"], e["evidence_id"]))[:limit]
        retrieved = [data.resolve(hit.evidence_id, incident_id=data.incident_id, tenant_id=data.tenant_id)
                     for hit in hits]
        if not retrieved:
            raise ValueError("fixed cohort has no retrieved evidence")
        yield {"run": run, "incident_id": data.incident_id, "tenant_id": data.tenant_id,
               "dataset": data.source_dataset, "partition": data.partition,
               "lineage": data.lineage_group, "source_manifest_sha256": data.manifest_sha256,
               "S0*": plain(source_first), "S1": plain(retrieved)}


class ArchivedGenerator(ActualGenerator):
    def __init__(self, guard, output, stem):
        super().__init__()
        self.guard = guard
        self.output = output
        self.stem = stem
        self.last_diagnostics = {}
        self._opener = build_opener(ProxyHandler({}), NoRedirect())

    def _request(self, path, *args, **kwargs):
        self.guard.check()
        if path == "/api/generate":
            write_new(self.output / f"{self.stem}-request.json", kwargs["payload"])
        result = super()._request(path, *args, **kwargs)
        self.guard.check()
        if path == "/api/generate":
            write_new(self.output / f"{self.stem}-response.json", result)
        return result


def generate(data_root, output, config, guard):
    cases = list(inputs(data_root, config.record["retrieval_limit"]))
    write_new(output / "inputs.json", cases)
    write_new(output / "design-lock.json", {
        "role": "COURSE_PROJECT_DEVELOPMENT_EXPOSED_LINEAGE_NOT_GOLD",
        "corpus_sha256": DATASET_PIN, "input_sha256": sha(output / "inputs.json"),
        "design_sha256": sha(PLAN_PATH), "config_sha256": config.sha256,
        "generator_code_sha256": sha(Path("src/egis_soc/operational_runtime.py")),
        "runner_sha256": sha(Path(__file__)), "seed": config.generation.seed,
        "temperature": config.generation.temperature, "max_output_tokens": config.generation.num_predict,
        "retrieval_limit": config.record["retrieval_limit"], "repair_budget": 2,
        "cohort": [[case["run"], case["incident_id"]] for case in cases],
    })
    attempts = []
    with MemoryProbe() as memory:
        for index, case in enumerate(cases, 1):
            for arm, token in (("S1", "s1"), ("S0*", "s0")):
                stem = f"{index:02d}-{token}"
                generator = ArchivedGenerator(guard, output, stem)
                started = perf_counter()
                try:
                    draft = generator.claims(case[arm], config)
                    write_new(output / f"{stem}-draft.json", draft)
                    status, error, claims = "PARSED", None, len(draft["claims"])
                except (GenerationFailure, PermissionError, TimeoutError) as exc:
                    status, error, claims = "FAILED", str(exc), 0
                receipt = {"baseline_arm": arm, "case": index, "run": case["run"], "stem": stem,
                           "incident_id": case["incident_id"], "status": status, "claims": claims,
                           "error": error, "seconds": perf_counter() - started,
                           "evidence_sha256": digest(case[arm]),
                           "request_sent_to_transport": (output / f"{stem}-request.json").exists(),
                           "response_archived": (output / f"{stem}-response.json").exists(),
                           "diagnostics": generator.last_diagnostics}
                write_new(output / f"{stem}-receipt.json", receipt)
                attempts.append(receipt)
                print(f"{stem} {status}: {claims} claims ({receipt['seconds']:.1f}s)", flush=True)
                if isinstance(error, str) and error.startswith("ollama_"):
                    raise PermissionError(error)
    write_new(output / "generation-summary.json", {"attempts": attempts, "memory": memory.record})
    write_new(output / "manifest.json", {"files_sha256": file_pins(output)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    approved = OllamaIdentity(*(os.environ["EGIS_PILOT_OLLAMA_" + field]
                               for field in ("EXE", "SHA256", "ACCOUNT")))
    config, guard = readiness(approved)
    generate(args.dataset, private_folder(args.output), config, guard)
