"""Profile one create-only, approved PDS-01 actual-model development run."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import remediation_actual_v3 as runner
from egis_soc.w6_profiling import profile_stages

ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create(dataset_root: Path, case: str, archive: Path, receipt: Path) -> None:
    private = (dataset_root / "development-experiments-v1").resolve()
    if (case not in {"S01", "S02", "S03", "S05", "S06", "S07", "S08", "S10", "S11", "S12"}
            or not private.is_dir() or private.is_symlink()
            or archive.parent.resolve() != private or receipt.parent.resolve() != private
            or archive.exists() or receipt.exists() or archive.is_symlink() or receipt.is_symlink()
            or private.is_relative_to(ROOT.resolve())):
        raise ValueError("new_private_approved_development_paths_required")

    def run() -> dict[str, int]:
        runner.create(dataset_root, archive, "pds01", case)
        result = json.loads((archive / "result.json").read_text(encoding="utf-8"))
        return {
            "input_tokens": sum(item["prompt_tokens"] for item in result["generation"].values()),
            "output_tokens": sum(item["output_tokens"] for item in result["generation"].values()),
        }

    profile = profile_stages([("end_to_end_actual_model", run)],
        workload_ref=f"D043_PDS01_{case}_DEVELOPMENT_NOT_GOLD", repetitions=1,
        context_config={"source": "pds01", "case": case, "archive": str(archive)},
        model={"llm": runner.MODEL_NAME, "nli": runner.MODEL_ID,
               "ollama_process_included_in_rss": False})
    archive_manifest = runner.check(archive)
    if profile["summary"]["success"] != 1 or archive_manifest.get("source_kind") != "pds01":
        raise RuntimeError("profiled_development_run_failed")
    result = json.loads((archive / "result.json").read_text(encoding="utf-8"))
    payload = {"scope": "D043_ACTUAL_MODEL_DEVELOPMENT_NOT_GOLD",
               "profile": profile,
               "archive_manifest_sha256": sha(archive / "manifest.json"),
               "runner_source_sha256": sha(ROOT / "scripts/remediation_actual_v3.py"),
               "profiler_source_sha256": sha(ROOT / "src/egis_soc/w6_profiling.py"),
               "stage_observations": {
                   "total_ns_in_runner": result["total_ns"],
                   "retrieval_latency_ns": result["retrieval_latency_ns"],
                   "cold_nli_load_ns": result["cold_nli_load_ns"],
                   "llm_s0_latency_ns": result["generation"]["S0"]["latency_ns"],
                   "llm_s1_latency_ns": result["generation"]["S1"]["latency_ns"],
                   "s2_verification_claim_ns_sum": sum(x.get("latency_ns", 0) for x in result["s2_claims"]),
                   "repair_verification_claim_ns_sum": sum(x.get("latency_ns", 0) for x in result["s3"]["repair_actions"]),
                   "runner_point_observed_tree_rss_bytes": result["observed_process_tree_rss_bytes"],
                   "ollama_process_peak_rss_bytes": None,
                   "ollama_gpu_usage": None,
                   "cold_ollama_load_ns": None,
               },
               "limits": "5 ms sampled Python process tree; separate pre-existing Ollama service excluded. One run, no cold/warm Ollama comparison or system-wide peak."}
    with receipt.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    create(args.dataset_root, args.case, args.archive, args.receipt)
    print("D-043 actual-model development profile: PASS; private receipt created")
