"""Auth + watchdog + actual Ollama/NLI on the existing synthetic Splunk fixture."""
import argparse
import os
from pathlib import Path
from time import monotonic, sleep

from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from api.homelab_pilot_v1 import build_app
from egis_soc.homelab_runtime_v1 import OllamaIdentity
from egis_soc.w8_auth import ReviewIdentity, make_password_hash
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from test_homelab_operational_v1 import OperationalPilotTests
from test_homelab_pilot_v1 import PASSWORD


def smoke(output, approved):
    fixture = OperationalPilotTests()
    try:
        fixture.setUp()
        app = build_app(enabled=True, archive_root=fixture.archive, admission=fixture.admission,
                        approved=approved, identity=ReviewIdentity("fixture-analyst", make_password_hash(PASSWORD)))
        started = monotonic()
        with MemoryProbe() as memory, TestClient(
                app, base_url="http://localhost", client=("127.0.0.1", 123)) as client:
            if client.get("/operational/scope").status_code != 401:
                raise PermissionError("unauthenticated_operational_scope_open")
            auth = fixture.authorized(client)
            if client.post("/operational/jobs", headers=auth,
                           json=fixture.scope | {"tenant_id": "foreign"}).status_code != 403:
                raise PermissionError("cross_tenant_operational_scope_open")
            response = client.post("/operational/jobs", headers=auth, json=fixture.scope)
            response.raise_for_status()
            path = "/operational/jobs/" + response.json()["job_id"]
            deadline = monotonic() + 315
            while monotonic() < deadline:
                status = client.get(path, headers=auth).json()
                if status["status"] not in {"RUNNING", "CANCELLING"}:
                    break
                sleep(0.5)
            write_new(output / "job-status.json", status)
            if status["status"] != "REPORT_READY":
                raise RuntimeError(f"actual operational fixture: {status['status']}")
            response = client.get(path + "/report", headers=auth)
            response.raise_for_status()
            report = response.json()["report"]
            if (not report["generation"]["model_called"] or report["automatic_admission"]
                    or report["review_status"] != "PENDING_ANALYST_REVIEW"
                    or report["confirmed_incident_outcomes"]):
                raise ValueError("unexpected operational report state")
            event, = report["evidence"]
            if (client.get(path + "/evidence/" + event["evidence_id"], headers=auth).json() != event
                    or client.get(path + "/evidence/foreign", headers=auth).status_code != 404):
                raise PermissionError("operational evidence containment failed")
            if "exported_xml" in event:
                raise PermissionError("raw telemetry leaked to analyst report")
            (fixture.quarantine / "STOP").touch()
            if client.get(path + "/report", headers=auth).status_code != 503:
                raise PermissionError("operational STOP ignored")
        report_path = output / "analyst-report.json"
        write_new(report_path, report)
        code = ("import json\nfrom pathlib import Path\n"
                "from dashboard.homelab_pilot_v1 import show_report\n"
                f"show_report(json.loads(Path({str(report_path)!r}).read_bytes()))")
        view = AppTest.from_string(code).run()
        if view.exception or view.subheader[1].value != "Claims for analyst review":
            raise RuntimeError("actual generated report failed dashboard rendering")
        receipt = {"status": "PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE",
                   "live_splunk": False, "live_target_controls": "NOT_RUN",
                   "elapsed_seconds": monotonic() - started, "memory": memory.record,
                   "generation": report["generation"], "claim_rows_rendered": len(report["claims_for_review"]),
                   "repair_rechecks": len(report["repairs"]), "api_auth_scope_stop": "PASS",
                   "streamlit_apptest": "PASS", "fixture_is_not_source_approval": True}
        write_new(output / "receipt.json", receipt)
        write_new(output / "manifest.json", {"files_sha256": file_pins(output)})
        print(receipt)
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    approved = OllamaIdentity(*(os.environ["EGIS_PILOT_OLLAMA_" + field]
                               for field in ("EXE", "SHA256", "ACCOUNT")))
    smoke(private_folder(args.output), approved)
