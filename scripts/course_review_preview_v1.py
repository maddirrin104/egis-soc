"""Verify an actual archived course replay can render in the analyst report UI.

No new operational API route or authentication override is installed.
"""
import argparse
from pathlib import Path
from time import perf_counter

from api.homelab_pilot_v1 import build_app
from course_rq12_v1 import event_at, jsonl, load_cases
from course_socbed_v1 import pinned, read, sha
from egis_soc.homelab_runtime_v1 import loopback_pid
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from fastapi.testclient import TestClient
from operational_readiness import private_folder, write_new
from streamlit.testing.v1 import AppTest


def preview(data, data_pin, result, result_pin, out):
    started = perf_counter()
    cases = load_cases(data, data_pin)
    manifest = read(pinned(result / "manifest.json", result_pin))["files_sha256"]
    replay = jsonl(pinned(result / "rq2-repair-traces.jsonl", manifest["rq2-repair-traces.jsonl"]))[0]
    _, scope = cases[replay["incident_id"]]
    traces = {item["proposal"]["pair_id"]: item for item in replay["verification"] + replay["repairs"]}
    claims = replay["reports"]["S3"]
    if not claims:
        raise ValueError("expected actual retained claims in replay")
    retrieved = sorted({eid for claim in claims for eid in claim["citation_ids"]})
    # Analyst preview includes only model-visible normalized fields; private
    # member/ordinal hashes are retained by the source loader, not echoed here.
    evidence = []
    for evidence_id in retrieved:
        event = event_at(scope, evidence_id)
        whitelist = ("evidence_id", "host", "timestamp_utc", "event_id", "provider", "channel", "event_data")
        evidence.append({**{key: plain(event[key]) for key in whitelist},
                         "event_record_id": "see exact course source locator in private bundle"})
    report = {
        "incident_id": scope.incident_id, "tenant_id": scope.tenant_id,
        "mode": "COURSE_REPLAY_STRUCTURED_PRETRAINED_R2_AND_BOUND_FIELDS",
        "config_sha256": result_pin, "calibration": "uncalibrated, NOT_GOLD",
        "total_seconds": sum(t["latency_ns"] for t in traces.values()) / 1e9,
        "admitted_evidence_count": len(scope.events), "evidence": evidence,
        "claims_for_review": [
            {"claim_id": claim["pair_id"], "text": claim["claim"],
             "state": "EVIDENCE_PROVEN_PENDING_ANALYST_REVIEW", "citation_ids": claim["citation_ids"],
             "trace": traces[claim["pair_id"]]["verifier_trace"], "semantic": "actual course replay"}
            for claim in claims if traces[claim["pair_id"]]["proof"] == "supported"
        ],
        "omissions_after": None, "timings": {"verifier_rechecks_only": True},
        "repairs": [{"claim_id": r["proposal"]["pair_id"], "retained": r["retained"]}
                    for r in replay["repairs"]],
        "uncertainties": ["Source-authored diagnostic draft, not Qwen.",
                          "No conclusion about compromise, remediation, or outcomes."],
    }
    path = out / "offline-course-analyst-preview.json"
    write_new(path, report)
    code = ("import json\nfrom pathlib import Path\n"
            "from dashboard.homelab_pilot_v1 import show_report\n"
            f"show_report(json.loads(Path({str(path)!r}).read_bytes()))")
    view = AppTest.from_string(code).run()
    assert not view.exception and view.subheader[1].value == "Claims for analyst review"
    with TestClient(build_app(), base_url="http://localhost", client=("127.0.0.1", 123)) as client:
        assert client.get("/health").json()["enabled"] is False
        assert client.get("/operational/scope").status_code == 404
    try:
        loopback_pid()
    except PermissionError as exc:
        readiness = str(exc)
    else:
        readiness = "LOOPBACK_LISTENER_PRESENT_IDENTITY_AND_MODEL_NOT_VERIFIED"
    write_new(out / "course-analyst-smoke.json", {
        "ui": "PASS_EXISTING_DASHBOARD_VIEW_WITH_ACTUAL_COURSE_REPLAY",
        "api": "PASS_OPERATIONAL_DISABLED_BY_DEFAULT_ASGI",
        "report_sha256": sha(path), "qwen_calls": 0,
        "actual_course_verifier_rechecks": len(traces), "claims_rendered": len(report["claims_for_review"]),
        "readiness": readiness, "operational_activation": False, "seconds": perf_counter() - started,
    })
    print(read(out / "course-analyst-smoke.json"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "result", "output"):
        cli.add_argument(f"--{name}", required=True, type=Path)
    for name in ("data-pin", "result-pin"):
        cli.add_argument(f"--{name}", required=True)
    args = cli.parse_args()
    preview(args.data, args.data_pin, args.result, args.result_pin, private_folder(args.output))
