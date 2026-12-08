"""Create-only V6 offline smoke/preparation/check CLI. No training or acquisition."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from egis_soc.offline_v6 import (
    ROOT, VERSION, V6Config, run_pipeline, verify_freeze, sha, FREEZE_SHA256,
)
from egis_soc.operational_runtime import PRIVATE, load_source
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.fresh_validation import SOURCE_FIELDS, source_blockers, predict, validate_population, annotation_packet
from operational_readiness import private_folder, write_new, MemoryProbe

BASE = PRIVATE / "development-experiments-v1"


def read(path):
    return json.loads(Path(path).read_bytes())


def seal(folder):
    files = {p.name: sha(p) for p in folder.iterdir() if p.is_file() and p.name != "manifest.json"}
    write_new(folder / "manifest.json", {"schema": VERSION, "files_sha256": files,
        "candidate_freeze_sha256": FREEZE_SHA256})


def check(folder):
    manifest = read(folder / "manifest.json")
    for name, expected in manifest["files_sha256"].items():
        path = folder / name
        if (not path.resolve().is_relative_to(folder.resolve()) or path.is_symlink() or sha(path) != expected):
            raise ValueError("ARCHIVE_DRIFT")
    return {"status": "PASSED", "files": len(manifest["files_sha256"])}


def smoke(output, source, config, *, authored_synthetic=False):
    if authored_synthetic and source != "synthetic":
        raise ValueError("AUTHORED_SMOKE_ONLY_PERMITTED_ON_SYNTHETIC")
    verify_freeze()
    data = load_source(source)
    folder = private_folder(output)
    write_new(folder / "run-plan.json", {"source": source, "config": plain(config.record),
        "role": "E2E_ENGINEERING_SMOKE_NOT_FRESH_SELECTION", "candidate_freeze_sha256": FREEZE_SHA256,
        "integration_source_sha256": {name: sha(ROOT / name) for name in (
            "src/egis_soc/offline_v6.py", "scripts/offline_v6_release.py")},
        "observed_utc": datetime.now(timezone.utc).isoformat()})
    try:
        with MemoryProbe() as probe:
            if authored_synthetic:
                class AuthoredDraft:
                    def claims(self, events, config):
                        return {"claims": [{"text": "User mira logged on successfully to host NODE7",
                            "citation_ids": ["OPS-SYN-E1"]}], "uncertainties": []}
                # Explicit experimental mode, NEVER a fallback for the failed generator.
                report = run_pipeline(data, config, generator=AuthoredDraft())
                report["execution"] = "AUTHORED_SYNTHETIC_DRAFT_ACTUAL_NLI"
            else:
                report = run_pipeline(data, config)
        write_new(folder / "report.json", report)
        calls = sum(int(r.get("semantic", {}).get("token_diagnostics", {}).get("model_called", False))
                    for r in [*report["claims"], *(h["reverification"] for h in report["repair_history"])])
        summary = {"status": "PASSED", "execution": report["execution"], "source": source,
            "claims": len(report["claims"]), "s2_claims": len(report["s2_claims"]),
            "s3_claims": len(report["s3_claims"]), "repairs": len(report["repair_history"]),
            "retained_repairs": sum(h["included_in_draft"] for h in report["repair_history"]),
            "actual_semantic_calls": calls, "generation_diagnostics": report["generation_diagnostics"],
            "total_seconds": report["total_seconds"], "stage_seconds": report["stage_seconds"],
            "resource": probe.record, "human_reference_metrics": report["human_reference_metrics"],
            "acceptance": "NOT_GRANTED", "review_required": True}
        write_new(folder / "summary.json", summary)
    except Exception as error:
        # No raw backend errors or partial telemetry in public stdout.
        write_new(folder / "failure.json", {"status": "FAILED", "exception_type": type(error).__name__})
        seal(folder)
        raise
    seal(folder)
    return summary


def prepare(output):
    verify_freeze()
    folder = private_folder(output)
    # Consume the completed audit, NEVER rerun its 422649-event scan.
    previous = BASE / "v6-dev-remediation-20261205-01"
    check(previous)
    qualification = read(previous / "socbed-qualification-extension.json")
    metadata = {name: None for name in SOURCE_FIELDS}
    from eval_public_acquire import AUTH, AUTH_SHA
    authority = AUTH / "owner-decision.json"
    if sha(authority) != AUTH_SHA:
        raise ValueError("EXISTING_SOURCE_AUTHORITY_DRIFT")
    metadata["source_use_authority"] = {"path": str(authority), "sha256": AUTH_SHA,
        "status": "EXISTING_OWNER_GRANT_REUSED_NO_REAPPROVAL_REQUEST"}
    metadata.update(status="HOLD", collection="SOCBED", role="fresh_development_not_test_not_OOD",
        reserved=False, reviewer=None, reviewed_utc=None, development_components=[], allowed_event_sha256=[])
    write_new(folder / "source-qualification-request.json", metadata)
    write_new(folder / "fresh-population-status.json", {
        "status": "NOT_CREATED_SOURCE_QUALIFICATION_PENDING", "eligible_incidents": 0,
        "eligible_claims": 0, "qualified_components": 0, "claims": [],
        "source_blockers": source_blockers(metadata), "matched_fresh_validation": "NOT_RUN",
        "human_judgments_created": 0, "selected_candidate": None,
        "qualification_artifact_sha256": sha(previous / "socbed-qualification-extension.json"),
        "existing_qualified_incidents": qualification["qualified_incidents"],
        "existing_review_packet": str(BASE / "final-quality-diagnosis-20261205-01/AI-review-packet.json"),
        "mechanical_audit_repeated": False})
    seal(folder)
    return {"status": "PREPARED_GATED_NOT_EVALUATED", "qualified_incidents": 0,
            "missing_source_fields": [name for name in SOURCE_FIELDS if not metadata.get(name)],
            "existing_source_authority_reused": True, "actual_new_human_reviews": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["smoke", "prepare", "check", "freeze-population", "predict"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", default="synthetic")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--authored-synthetic", action="store_true")
    parser.add_argument("--cohort", type=Path)
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--exposure", type=Path)
    parser.add_argument("--population-lock", type=Path)
    parser.add_argument("--human-review", type=Path)
    parser.add_argument("--ai-suggestions", type=Path)
    args = parser.parse_args()
    if args.action == "smoke":
        result = smoke(args.output, args.source, V6Config.load(args.config), authored_synthetic=args.authored_synthetic)
    elif args.action == "prepare":
        result = prepare(args.output)
    elif args.action == "freeze-population":
        if not all([args.cohort, args.metadata, args.exposure]):
            parser.error("freeze-population requires cohort, metadata and exposure")
        cohort, metadata, exposure = read(args.cohort), read(args.metadata), read(args.exposure)
        lock = validate_population(cohort, metadata, exposure)
        folder = private_folder(args.output)
        write_new(folder / "cohort-label-free.json", cohort)
        write_new(folder / "population-lock.json", lock)
        write_new(folder / "annotation-packet.json", annotation_packet(cohort, lock,
            read(args.ai_suggestions) if args.ai_suggestions else None))
        seal(folder)
        result = {"status": "FROZEN_DEVELOPMENT_PENDING_GENUINE_HUMAN_REVIEW", "counts": lock,
                  "actual_human_judgments_created": 0}
    elif args.action == "predict":
        if not all([args.cohort, args.metadata, args.exposure, args.population_lock, args.human_review]):
            parser.error("predict requires cohort, metadata, exposure, population-lock and human-review")
        result = predict(read(args.cohort), read(args.metadata), read(args.exposure),
                         read(args.population_lock), read(args.human_review), args.output)
    else:
        result = check(args.output)
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
