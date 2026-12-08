"""HTTP boundary tests for the additive synthetic-only FastAPI adapter."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.w8_fastapi import build_app
from dashboard.w8_streamlit import local_api_url
from egis_soc.w8_auth import ReviewIdentity, ReviewSessions, make_password_hash


class W8FastApiTests(unittest.TestCase):
    def test_synthetic_reports_evidence_scope_and_no_review_writes(self):
        with TestClient(build_app()) as client:
            health = client.get("/api/health")
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.json()["review_mutations"], "DISABLED")
            incidents = client.get("/api/incidents").json()
            self.assertEqual({item["incident_id"] for item in incidents},
                             {"SYN-W8-POSITIVE", "SYN-W8-NEGATIVE"})
            report = client.get("/api/reports/SYN-W8-NEGATIVE")
            self.assertEqual(report.status_code, 200)
            self.assertEqual(report.json()["w8_demo"]["mode"], "SYNTHETIC_OFFLINE")
            self.assertEqual(report.json()["gold_status"], "NOT_GOLD")
            self.assertEqual(client.get("/api/evidence/SYN-W8-NEGATIVE/E-N1").status_code, 200)
            self.assertEqual(client.get("/api/evidence/SYN-W8-POSITIVE/E-N1").status_code, 404)
            self.assertEqual(client.get("/api/reports/private-case").status_code, 404)
            self.assertEqual(client.post("/api/run", json={"case": "../../private"}).status_code, 400)
            self.assertEqual(client.post("/api/reviews/SYN-W8-NEGATIVE/actions",
                                         json={}).status_code, 403)

    def test_authentication_review_version_and_audit_are_reused(self):
        password = "correct-horse-battery"
        identity = ReviewIdentity("synthetic-analyst",
                                  make_password_hash(password, salt=b"c" * 16), 900)
        with tempfile.TemporaryDirectory() as directory:
            with TestClient(build_app(sessions=ReviewSessions(identity),
                                      review_directory=Path(directory))) as client:
                incident = "SYN-W8-POSITIVE"
                self.assertEqual(client.get("/api/reviews/" + incident).status_code, 401)
                login = client.post("/api/login", json={"password": password})
                self.assertEqual(login.status_code, 200)
                headers = {"Authorization": "Bearer " + login.json()["token"]}
                first = client.get("/api/reviews/" + incident, headers=headers).json()
                self.assertEqual(first["report_version"], 1)
                action = {"action": "start_review", "claim_id": None,
                          "reason": "Review of synthetic evidence started",
                          "expected_version": 1}
                changed = client.post("/api/reviews/" + incident + "/actions",
                                      json=action, headers=headers)
                self.assertEqual(changed.status_code, 201)
                self.assertEqual(changed.json()["snapshot"]["report_version"], 2)
                self.assertEqual(len(client.get("/api/reviews/" + incident + "/audit",
                                                headers=headers).json()), 1)
                self.assertEqual(client.post("/api/reviews/" + incident + "/actions",
                                             json=action, headers=headers).status_code, 409)
                self.assertEqual(client.post("/api/logout", headers=headers).status_code, 200)
                self.assertEqual(client.get("/api/reviews/" + incident,
                                            headers=headers).status_code, 401)

    def test_review_configuration_and_streamlit_origin_fail_closed(self):
        with self.assertRaises(ValueError):
            build_app(review_directory=Path("review"))
        for origin in ("https://example.com", "http://localhost:8769",
                       "http://127.0.0.1:8769/path", "http://127.0.0.1:8769@evil.test",
                       "http://127.0.0.1:invalid"):
            with self.subTest(origin=origin), patch.dict("os.environ", {"EGIS_API_URL": origin}):
                with self.assertRaises(ValueError):
                    local_api_url()
        with patch.dict("os.environ", {"EGIS_API_URL": "http://127.0.0.1:8769"}):
            self.assertEqual(local_api_url(), "http://127.0.0.1:8769")


if __name__ == "__main__":
    unittest.main()
