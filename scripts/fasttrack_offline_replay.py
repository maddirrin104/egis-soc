"""Run V6 Structured on one accepted PDS-01 development bundle, never live Splunk."""

import argparse
import json
from pathlib import Path
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

from egis_soc.offline_v6 import ROOT, V6Config, run_pipeline, verify_freeze
from egis_soc.operational_runtime import ActualGenerator, load_source
from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256, ACCEPTED_FILE_HASHES
from offline_v6_release import seal
from operational_readiness import MemoryProbe, private_folder, write_new

CONFIG = ROOT / "configs/engineering-preview-structured-20261205.json"


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def verify_report(report, data):
    events = report["evidence"]
    ids = {e["evidence_id"] for e in events}
    if (not ids or len(ids) != len(events)
            or (report["incident_id"], report["tenant_id"]) != (data.incident_id, data.tenant_id)
            or report["execution"] != "ACTUAL_LOCAL_MODELS"
            or report["review_status"] != "PENDING_ANALYST_REVIEW"
            or report["automatic_admission"] is not False):
        raise ValueError("REPLAY_BOUNDARY_FAILED")
    for event in events:
        stored = data.resolve(event["evidence_id"], incident_id=data.incident_id, tenant_id=data.tenant_id)
        for key in ("incident_id", "tenant_id", "raw_sha256", "raw_message_ref", "source_ref",
                    "artifact_sha256", "ordinal", "byte_offset", "byte_length", "timestamp_original"):
            if event[key] != stored[key]:
                raise ValueError("REPLAY_LOST_ORIGINAL_PROVENANCE")
    claims = report["claims"] + [r["reverification"] for r in report["repair_history"]]
    if any(not c["citation_ids"] or set(c["citation_ids"]) - ids or c["review_required"] is not True
           for c in claims + report["s2_claims"] + report["s3_claims"]):
        raise ValueError("REPLAY_CITATION_OR_REVIEW_FAILED")
    return sum(c["semantic"]["token_diagnostics"]["model_called"] for c in claims)


def replay(group, output):
    if group not in ACCEPTED_FILE_HASHES:
        raise ValueError("ACCEPTED_PDS01_GROUP_REQUIRED")
    folder = private_folder(output)
    try:
        config = V6Config.load(CONFIG)
        verify_freeze()
        with MemoryProbe() as probe:
            data = load_source(group)
            if data.source_dataset != "PDS-01" or data.manifest_sha256 != ACCEPTANCE_SHA256:
                raise PermissionError("PDS01_ACCEPTANCE_REQUIRED")
            write_new(folder / "run-plan.json", {
                "source_group": group, "role": "APPROVED_OFFLINE_DEVELOPMENT_NOT_GOLD",
                "acceptance_sha256": data.manifest_sha256, "config_sha256": config.sha256,
                "ollama": "LOOPBACK_ONLY_NO_PROXY_OR_REDIRECT",
                "splunk_live_contacted": False, "network_configuration_changed": False,
            })
            generator = ActualGenerator()
            generator._opener = build_opener(ProxyHandler({}), RejectRedirects())
            report = run_pipeline(data, config, generator=generator)
            calls = verify_report(report, data)
        write_new(folder / "report.json", report)
        result = {
            "status": "PASSED_ENGINEERING_REPLAY_NOT_OPERATIONAL_ACCEPTANCE",
            "source_group": group, "accepted_events": len(data.events),
            "retrieved_events": len(report["evidence"]), "citations_in_scope": True,
            "original_provenance_preserved": True, "actual_semantic_calls": calls,
            "qwen_model_called": report["generation_diagnostics"]["model_called"],
            "draft_claims": len(report["claims"]), "s2_claims": len(report["s2_claims"]),
            "s3_claims": len(report["s3_claims"]), "rechecked_repairs": len(report["repair_history"]),
            "omissions_before": len(report["omissions_before"]), "omissions_after": len(report["omissions_after"]),
            "review_status": report["review_status"], "human_reference_metrics": report["human_reference_metrics"],
            "total_seconds": report["total_seconds"], "stage_seconds": report["stage_seconds"],
            "resource": probe.record,
        }
        write_new(folder / "summary.json", result)
        return result
    except Exception as error:
        write_new(folder / "failure.json", {
            "status": "FAILED", "exception_type": type(error).__name__,
            "reason": str(error) if str(error).isidentifier() else None,
        })
        raise RuntimeError("OFFLINE_REPLAY_FAILED_SEE_PRIVATE_RECEIPT") from None
    finally:
        seal(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, choices=sorted(ACCEPTED_FILE_HASHES))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.source, args.output), allow_nan=False))


if __name__ == "__main__":
    main()
