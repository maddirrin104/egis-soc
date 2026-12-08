"""Actual optimized worker via the existing authenticated fixture transport."""
from argparse import ArgumentParser
from pathlib import Path
from time import monotonic, sleep

import psutil
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from api.homelab_pilot_v1 import build_app
from course_opt_generate_v1 import OLLAMA_PIN
from egis_soc.homelab_course_optimization_v1 import MODE, run_optimized
from egis_soc.homelab_runtime_v1 import OllamaIdentity, loopback_pid
from egis_soc.w8_auth import ReviewIdentity, make_password_hash
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from test_homelab_operational_v1 import OperationalPilotTests
from test_homelab_pilot_v1 import PASSWORD


def smoke(output):
    fixture = OperationalPilotTests()
    try:
        fixture.setUp()
        proc = psutil.Process(loopback_pid())
        approved = OllamaIdentity(proc.exe(), OLLAMA_PIN, psutil.Process().username())
        app = build_app(enabled=True, archive_root=fixture.archive, admission=fixture.admission,
                        approved=approved, operational_runner=run_optimized,
                        identity=ReviewIdentity("fixture-analyst", make_password_hash(PASSWORD)))
        start = monotonic()
        with MemoryProbe() as memory, TestClient(
                app, base_url="http://localhost", client=("127.0.0.1", 123)) as client:
            if client.get("/operational/scope").status_code != 401:
                raise PermissionError("missing_fixture_auth_gate")
            auth = fixture.authorized(client)
            forbidden = client.post("/operational/jobs", headers=auth,
                                    json=fixture.scope | {"tenant_id": "foreign"})
            if forbidden.status_code != 403:
                raise PermissionError("foreign_fixture_scope_not_rejected")
            response = client.post("/operational/jobs", headers=auth, json=fixture.scope)
            response.raise_for_status()
            path = "/operational/jobs/" + response.json()["job_id"]
            deadline = monotonic() + 315
            while monotonic() < deadline:
                status = client.get(path, headers=auth).json()
                if status["status"] not in {"RUNNING", "CANCELLING"}:
                    break
                sleep(.5)
            write_new(output / "job-status.json", status)
            if status["status"] != "REPORT_READY":
                raise RuntimeError("optimized_fixture_" + status["status"])
            response = client.get(path + "/report", headers=auth)
            response.raise_for_status()
            report = response.json()["report"]
            if (report["mode"] != MODE or not report["generation"]["model_called"]
                    or report["automatic_admission"] or report["confirmed_incident_outcomes"]
                    or report["review_status"] != "PENDING_ANALYST_REVIEW"):
                raise ValueError("worker_did_not_use_explicit_review_only_pipeline")
            event, = report["evidence"]
            if (client.get(path + "/evidence/" + event["evidence_id"], headers=auth).json() != event
                    or client.get(path + "/evidence/foreign", headers=auth).status_code != 404
                    or "exported_xml" in event):
                raise PermissionError("optimized_evidence_containment_failure")
            (fixture.quarantine / "STOP").touch()
            if client.get(path + "/report", headers=auth).status_code != 503:
                raise PermissionError("optimized_stop_ignored")
        report_path = output / "analyst-report.json"
        write_new(report_path, report)
        view = AppTest.from_string(
            "import json\nfrom pathlib import Path\nfrom dashboard.homelab_pilot_v1 import show_report\n"
            f"show_report(json.loads(Path({str(report_path)!r}).read_bytes()))").run()
        if view.exception or view.subheader[1].value != "Claims for analyst review":
            raise RuntimeError("optimized_fixture_dashboard_render_failed")
        receipt = {"status": "PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE", "mode": MODE,
                   "live_splunk": "NOT_RUN", "elapsed_seconds": monotonic() - start,
                   "timings": report["timings"], "generation": report["generation"], "memory": memory.record,
                   "claim_rows_rendered": len(report["claims_for_review"]), "repair_rechecks": len(report["repairs"]),
                   "api_auth_scope_stop": "PASS", "streamlit_apptest": "PASS"}
        write_new(output / "receipt.json", receipt)
        write_new(output / "manifest.json", {"files_sha256": file_pins(output)})
        print(receipt)
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    smoke(private_folder(args.output))
