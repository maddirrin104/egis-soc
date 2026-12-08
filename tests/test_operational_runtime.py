"""Scope, actual-vs-double disclosure, frozen backend and repair contract tests."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from egis_soc.operational_runtime import (
    RuntimeConfig, ActualVerifier, ActualGenerator, parse_claims, run_pipeline, smoke_data, make_request,
    inventory, omissions, digest,
)


class Generator:
    def claims(self, events, config):
        return {"claims": [{"text": "User mira logged on successfully to host NODE7",
            "citation_ids": ["OPS-SYN-E1"]}], "uncertainties": []}


class Verifier:
    def __init__(self, prediction="supported"):
        self.requests = []
        self.prediction = prediction

    def evaluate(self, request):
        self.requests.append(request)
        return {"prediction": self.prediction}


class OperationalTests(unittest.TestCase):
    def setUp(self):
        self.config = RuntimeConfig.load()

    def test_foreign_empty_duplicate_and_compound_citation_rejected(self):
        for ids in (["foreign"], [], ["OPS-SYN-E1", "OPS-SYN-E1"]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                parse_claims({"claims": [{"text": "one", "citation_ids": ids}],
                    "uncertainties": []}, ["OPS-SYN-E1"])

    def test_no_cross_incident_request(self):
        with self.assertRaises(KeyError):
            make_request(smoke_data(), "C1", "claim", ["foreign"])

    def test_repair_reverified_at_most_two_and_never_auto_admitted(self):
        verifier = Verifier()
        report = run_pipeline(smoke_data(), self.config, generator=Generator(), verifier=verifier)
        self.assertEqual(report["execution"], "INJECTED_TEST_DOUBLES")
        self.assertFalse(report["automatic_admission"])
        self.assertGreater(len(report["repair_history"]), 0)
        self.assertLessEqual(len(report["repair_history"]), 2)
        self.assertEqual(len(verifier.requests), 1 + len(report["repair_history"]))
        self.assertTrue(all(x is None for x in report["human_reference_metrics"].values()))
        self.assertEqual(report["evidence_sha256"], digest(smoke_data().events))

    def test_refuted_repairs_not_retained(self):
        report = run_pipeline(smoke_data(), self.config, generator=Generator(), verifier=Verifier("contradicted"))
        self.assertEqual(report["s2_claims"], [])
        self.assertEqual(report["s3_claims"], [])
        self.assertTrue(all(not h["included_in_draft"] for h in report["repair_history"]))

    def test_failure_does_not_fall_back(self):
        with patch("egis_soc.operational_runtime.ActualGenerator.claims", side_effect=RuntimeError("offline")):
            with self.assertRaisesRegex(RuntimeError, "offline"):
                run_pipeline(smoke_data(), self.config)

    def test_inventory_not_gold_and_exact_source_projection(self):
        facts = inventory(smoke_data().events)
        self.assertEqual(len(facts), 2)
        self.assertTrue(all(f["gold_status"] == "NOT_GOLD" for f in facts))
        self.assertEqual(len(omissions(facts, [facts[0]])), 1)

    def test_config_immutable_and_rollback_explicit(self):
        with self.assertRaises(TypeError):
            self.config.record["verifier"] = "mock"
        rollback = RuntimeConfig.load(verifier="historical-v3")
        self.assertNotEqual(rollback.sha256, self.config.sha256)
        with self.assertRaises(ValueError):
            RuntimeConfig.load(verifier="mock")

    def test_api_health_does_not_claim_model_readiness_and_rejects_paths(self):
        from fastapi.testclient import TestClient
        from api.operational_v1 import build_app
        with tempfile.TemporaryDirectory() as folder:
            client = TestClient(build_app(self.config, Path(folder)))
            health = client.get("/api/runtime/health").json()
            self.assertEqual(health["verifier"], "v5-seh")
            self.assertFalse(health["mock_fallback"])
            self.assertIn("NOT_HEALTH_PROBED", health["model_execution"])
            self.assertEqual(client.post("/api/runtime/runs", json={"path": "C:/private"}).status_code, 422)
            self.assertEqual(client.get("/api/runtime/runs/not-a-run").status_code, 404)

    def test_api_actual_failure_returns_no_demo_or_partial_report(self):
        from fastapi.testclient import TestClient
        from api.operational_v1 import build_app
        with tempfile.TemporaryDirectory() as folder:
            client = TestClient(build_app(self.config, Path(folder)))
            with patch("scripts.phase4_development_replay.check_development_custody"), \
                    patch("api.operational_v1.run_pipeline", side_effect=RuntimeError("MODEL_NOT_AVAILABLE")):
                response = client.post("/api/runtime/runs", json={"source": "synthetic"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(list(Path(folder).iterdir()), [])
            self.assertNotIn("report", response.json())

    def test_conservative_generation_budget_stops_before_inference(self):
        generator = ActualGenerator()
        calls = []
        def request(endpoint, **kwargs):
            calls.append(endpoint)
            if endpoint == "/api/show":
                return {"model_info": {"general.architecture": "qwen35",
                    "tokenizer.ggml.model": "gpt2", "qwen35.context_length": 262144},
                    "template": "x" * 5000}
            if endpoint == "/api/tags":
                return {"models": [{"name": self.config.generation.model_name,
                    "digest": self.config.generation.model_digest}]}
            self.fail("over-budget evidence must never be sent for generation")
        with patch.object(generator, "_request", side_effect=request):
            with self.assertRaisesRegex(ValueError, "CONSERVATIVE_GENERATION_BUDGET_EXCEEDED"):
                generator.claims(smoke_data().events, self.config)
        self.assertNotIn("/api/generate", calls)

    def test_modified_archive_cannot_be_reviewed_or_returned(self):
        from fastapi.testclient import TestClient
        from api.operational_v1 import build_app
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / ("a" * 32)
            folder.mkdir()
            (folder / "report.json").write_text('{"tampered":true}')
            (folder / "manifest.json").write_text(json.dumps({"report_sha256": "0" * 64}))
            client = TestClient(build_app(self.config, Path(directory)))
            self.assertEqual(client.get("/api/runtime/runs/" + "a" * 32).status_code, 409)

    def test_generation_v3_matches_compact_factual_view_without_provenance_claim_input(self):
        generator = ActualGenerator()
        config = RuntimeConfig.load(Path(__file__).resolve().parents[1] / "configs/operational-runtime-v3.json")
        captured = {}
        def request(endpoint, **kwargs):
            if endpoint == "/api/tags":
                return {"models": [{"name": config.generation.model_name, "digest": config.generation.model_digest}]}
            if endpoint == "/api/show":
                return {"model_info": {"general.architecture": "qwen35", "tokenizer.ggml.model": "gpt2",
                    "qwen35.context_length": 262144}, "template": ""}
            captured.update(kwargs["payload"])
            return {"model": config.generation.model_name, "done": True, "done_reason": "stop",
                "prompt_eval_count": 100, "eval_count": 10,
                "response": '{"claims":[],"uncertainties":[]}'}
        with patch.object(generator, "_request", side_effect=request):
            generator.claims(smoke_data().events, config)
        visible = json.loads(captured["prompt"])[0]
        self.assertNotIn("tenant_id", visible["record"])
        self.assertNotIn("source_ref", visible["record"])
        self.assertEqual(visible["record"]["event_data"], dict(smoke_data().events[0]["event_data"]))
        self.assertEqual(visible["evidence_id"], "OPS-SYN-E1")

    def test_authenticated_assessment_is_bound_versioned_and_never_auto_approval(self):
        import hashlib
        from fastapi.testclient import TestClient
        from api.operational_v1 import build_app
        from egis_soc.w8_auth import ReviewIdentity, make_password_hash
        identity = ReviewIdentity("SYNTHETIC-TEST-REVIEWER", make_password_hash("synthetic-test-only-password"))
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / ("a" * 32)
            folder.mkdir()
            raw = b'{"synthetic_test_only":true}'
            (folder / "report.json").write_bytes(raw)
            (folder / "manifest.json").write_text(json.dumps({"report_sha256": hashlib.sha256(raw).hexdigest()}))
            with patch("api.operational_v1.ReviewIdentity.from_environment", return_value=identity):
                client = TestClient(build_app(self.config, Path(directory)))
            path = "/api/runtime/runs/" + "a" * 32 + "/review"
            action = {"token": "bad", "reason": "Synthetic test only", "disposition": "needs_changes", "expected_version": 0}
            self.assertEqual(client.post(path, json=action).status_code, 401)
            action["token"] = client.post("/api/runtime/login", json={"password": "synthetic-test-only-password"}).json()["token"]
            response = client.post(path, json=action)
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.json()["automatic_admission"])
            self.assertEqual(client.post(path, json=action).status_code, 409)


if __name__ == "__main__":
    unittest.main()
