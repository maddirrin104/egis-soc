"""V6 integration, security boundaries and fail-closed fresh validation contracts."""
import copy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from egis_soc.offline_v6 import (
    FREEZE, V6Config, source_inventory, covered_rows, run_pipeline, verify_freeze, digest,
)
from egis_soc.operational_runtime import smoke_data, make_request
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, SemanticVerdict
from egis_soc.fresh_validation import (
    SOURCE_FIELDS, source_blockers, validate_population, annotation_packet,
    validate_human_review, matched_predictions, ARMS,
)


class Generator:
    def claims(self, events, config):
        return {"claims": [{"text": "User mira logged on successfully to host NODE7",
                            "citation_ids": ["OPS-SYN-E1"]}], "uncertainties": []}


class Verifier:
    def __init__(self, verdict="supported"):
        self.calls = []
        self.verdict = verdict

    def evaluate(self, request):
        self.calls.append(request)
        return {"prediction": self.verdict}


class OfflineTests(unittest.TestCase):
    @unittest.skipUnless(
        FREEZE.with_name("phase4_v5_candidate_lock_20261203.json").is_file(),
        "Exact V5 lock is retained in the internal checkout, not published",
    )
    def test_frozen_sources(self):
        self.assertEqual(verify_freeze()["status"], "FROZEN_DEVELOPMENT_NOT_SELECTED")

    def test_explicit_opt_in(self):
        config = V6Config.load()
        with self.assertRaises(TypeError):
            config.record["verifier"] = "v5-seh"
        with self.assertRaises(ValueError):
            V6Config({**plain(config.record), "verifier": "v5-seh"})
        with self.assertRaises(ValueError):
            V6Config({**plain(config.record), "max_repair_iterations": 3})

    def test_json_paths_decode_once_and_source_exact_coverage(self):
        data = plain(smoke_data().events[0])
        data["event_data"]["Image"] = 'C:\\Program Files\\demo"quoted.exe'
        facts = source_inventory([data])
        fact = next(f for f in facts if f.field == "Image")
        claim = {"claim_id": "TEST-C", "text": fact.text, "citation_ids": list(fact.evidence_ids)}
        covered = covered_rows([claim], facts)
        self.assertEqual(covered[0]["value"], fact.value)
        self.assertEqual(covered_rows([{**claim, "citation_ids": ["FOREIGN"]}], facts), [])

    def test_full_pipeline_reverifies_every_repair_and_labels_remain_null(self):
        verifier = Verifier()
        report = run_pipeline(smoke_data(), V6Config.load(), generator=Generator(), verifier=verifier)
        self.assertEqual(len(verifier.calls), 1 + len(report["repair_history"]))
        self.assertLessEqual(len(report["repair_history"]), 2)
        self.assertTrue(all(r["included_in_draft"] for r in report["repair_history"]))
        self.assertEqual(report["execution"], "INJECTED_TEST_DOUBLES")
        self.assertEqual(report["omissions_after"], [])
        self.assertFalse(report["automatic_admission"])
        self.assertTrue(all(v is None for v in report["human_reference_metrics"].values()))

    def test_negative_repairs_are_never_retained(self):
        report = run_pipeline(smoke_data(), V6Config.load(), generator=Generator(), verifier=Verifier("contradicted"))
        self.assertEqual(report["s3_claims"], [])
        self.assertTrue(all(not r["included_in_draft"] for r in report["repair_history"]))

    def test_backend_failures_are_not_mocked(self):
        with patch("egis_soc.offline_v6.ActualGenerator.claims", side_effect=RuntimeError("offline")):
            with self.assertRaises(RuntimeError):
                run_pipeline(smoke_data(), V6Config.load())

    def test_foreign_citations_and_bad_predictions_fail_closed(self):
        class Foreign(Generator):
            def claims(self, events, config):
                return {"claims": [{"text": "untrusted", "citation_ids": ["FOREIGN"]}], "uncertainties": []}
        with self.assertRaises(ValueError):
            run_pipeline(smoke_data(), V6Config.load(), generator=Foreign(), verifier=Verifier())
        with self.assertRaises(ValueError):
            run_pipeline(smoke_data(), V6Config.load(), generator=Generator(), verifier=Verifier("approved"))


class APITests(unittest.TestCase):
    def client(self, directory, identity=None):
        from api.offline_v6 import build_app
        from fastapi.testclient import TestClient
        with patch("api.offline_v6.ReviewIdentity.from_environment", return_value=identity):
            return TestClient(build_app(archive_root=Path(directory)), base_url="http://127.0.0.1:8772")

    def test_health_no_inference_and_source_paths_forbidden(self):
        with tempfile.TemporaryDirectory() as directory, self.client(directory) as client:
            health = client.get("/api/runtime/health")
            self.assertEqual(health.status_code, 200)
            self.assertIn("NOT_HEALTH_PROBED", health.json()["model_execution"])
            self.assertEqual(health.headers["cache-control"], "no-store")
            self.assertEqual(client.post("/api/runtime/runs", json={"path": "C:/private"}).status_code, 422)
            self.assertEqual(client.post("/api/runtime/runs", json={"source": "SOCBED"}).status_code, 400)
            self.assertEqual(client.get("/api/runtime/runs/bad").status_code, 404)

    def test_dns_rebinding_cross_origin_body_size_and_type(self):
        with tempfile.TemporaryDirectory() as directory, self.client(directory) as client:
            self.assertEqual(client.get("/api/runtime/health", headers={"host": "evil.example"}).status_code, 403)
            self.assertEqual(client.post("/api/runtime/runs", json={}, headers={"origin": "https://evil.example"}).status_code, 403)
            self.assertEqual(client.post("/api/runtime/runs", content="x" * 32769, headers={"content-type": "application/json"}).status_code, 413)
            self.assertEqual(client.post("/api/runtime/runs", content="text").status_code, 415)

    def test_run_archive_read_integrity_and_no_mock_failure(self):
        with tempfile.TemporaryDirectory() as directory, self.client(directory) as client:
            report = run_pipeline(smoke_data(), V6Config.load(), generator=Generator(), verifier=Verifier())
            with patch("scripts.phase4_development_replay.check_development_custody"), patch("api.offline_v6.run_pipeline", return_value=report):
                response = client.post("/api/runtime/runs", json={"source": "synthetic"})
            self.assertEqual(response.status_code, 200)
            result = response.json()
            url = "/api/runtime/runs/" + result["run_id"]
            self.assertEqual(client.get(url).json()["report"], result["report"])
            (Path(directory) / result["run_id"] / "report.json").write_text("{}")
            self.assertEqual(client.get(url).status_code, 409)
            with patch("scripts.phase4_development_replay.check_development_custody"), patch("api.offline_v6.run_pipeline", side_effect=RuntimeError("sensitive raw exception")):
                failure = client.post("/api/runtime/runs", json={"source": "synthetic"})
            self.assertEqual(failure.status_code, 503)
            self.assertNotIn("sensitive", failure.text)

    def test_authenticated_versioned_review_and_logout(self):
        from egis_soc.w8_auth import ReviewIdentity, make_password_hash
        identity = ReviewIdentity("SYNTHETIC-TEST-ONLY", make_password_hash("synthetic-test-password"))
        with tempfile.TemporaryDirectory() as directory, self.client(directory, identity) as client:
            with patch("scripts.phase4_development_replay.check_development_custody"), patch("api.offline_v6.run_pipeline", return_value={"synthetic_test_only": True}):
                result = client.post("/api/runtime/runs", json={}).json()
            action = {"token": "bad", "expected_version": 0, "report_sha256": result["manifest"]["report_sha256"],
                      "disposition": "needs_changes", "reason": "Synthetic fixture only"}
            url = "/api/runtime/runs/" + result["run_id"] + "/review"
            self.assertEqual(client.post(url, json=action).status_code, 401)

            token = client.post("/api/runtime/login", json={"password": "synthetic-test-password"}).json()["token"]
            action["token"] = token
            self.assertEqual(client.post(url, json=action).status_code, 200)
            self.assertEqual(client.post(url, json=action).status_code, 409)
            self.assertEqual(client.get(url[:-7]).json()["review_version"], 1)
            self.assertEqual(client.post("/api/runtime/logout", json={"token": token}).status_code, 200)
            self.assertEqual(client.post(url, json=action).status_code, 401)

    def test_linked_report_file_is_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as directory, self.client(directory) as client:
            from api.offline_v6 import write_new
            folder = Path(directory) / ("a" * 32)
            folder.mkdir()
            write_new(folder / "manifest.json", {"report_sha256": "0" * 64})
            with patch.object(Path, "is_symlink", return_value=True):
                response = client.get("/api/runtime/runs/" + "a" * 32)
            self.assertEqual(response.status_code, 409)


class FreshGateTests(unittest.TestCase):
    """All source/reviewer claims below are authored synthetic unit-test metadata."""
    def setUp(self):
        event = plain(smoke_data().events[0])
        self.cohort = {"collection": "SYNTHETIC-UNIT-TEST-NOT-A-DATASET",
            "role": "fresh_development_not_test_not_OOD", "draft_origin": "ARM_INDEPENDENT_NATURAL_GENERATION",
            "generation_manifest_sha256": "a" * 64, "events": [event], "claims": [{
                "pair_id": "UNIT-ONLY-C1", "incident_id": event["incident_id"], "tenant_id": event["tenant_id"],
                "claim": "User mira logged on successfully to host NODE7", "evidence_ids": [event["evidence_id"]],
                "component": "UNIT-ONLY-COMPONENT", "categories": ["natural_language_semantic"], "pointer_bearing": False}]}
        self.metadata = {name: "SYNTHETIC-UNIT-TEST-EVIDENCE-ONLY" for name in SOURCE_FIELDS}
        self.metadata.update(status="HUMAN_QUALIFIED_DEVELOPMENT", reviewer="UNIT-TEST-NOT-A-HUMAN",
            reviewed_utc="2026-01-01T00:00:00+00:00", role=self.cohort["role"], reserved=False,
            collection=self.cohort["collection"], development_components=["UNIT-ONLY-COMPONENT"], allowed_event_sha256=[digest(event)])
        self.exposure = {"status": "COMPLETE_REVIEWED_EXPOSURE_LEDGER", "components": [], "pair_ids": [], "raw_sha256": [], "evidence_ids": []}

    def test_unknown_qualification_blocked_and_no_population_read(self):
        self.assertEqual(len([x for x in source_blockers({}) if x in SOURCE_FIELDS]), 8)
        with self.assertRaisesRegex(ValueError, "SOURCE_HOLD"):
            validate_population({}, {}, {})

    def test_component_raw_record_and_evidence_exposure_rejected(self):
        for field, item in [("components", "UNIT-ONLY-COMPONENT"), ("pair_ids", "UNIT-ONLY-C1"),
                            ("raw_sha256", self.cohort["events"][0]["raw_sha256"]), ("evidence_ids", "OPS-SYN-E1")]:
            with self.subTest(field=field):
                exposure = copy.deepcopy(self.exposure)
                exposure[field].append(item)
                with self.assertRaises(ValueError):
                    validate_population(self.cohort, self.metadata, exposure)

    def test_labels_foreign_scope_and_unqualified_roster_rejected(self):
        for change in ("label", "foreign", "roster"):
            cohort, metadata = copy.deepcopy(self.cohort), copy.deepcopy(self.metadata)
            if change == "label":
                cohort["claims"][0]["label"] = "supported"
            elif change == "foreign":
                cohort["claims"][0]["tenant_id"] = "FOREIGN"
            else:
                metadata["allowed_event_sha256"] = ["0" * 64]
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_population(cohort, metadata, self.exposure)

    def review(self):
        lock = validate_population(self.cohort, self.metadata, self.exposure)
        return annotation_packet(self.cohort, lock, [{"origin": "AI_ASSISTED_NOT_HUMAN", "suggestion": "supported"}])

    def test_packet_ai_proposals_never_fill_human_fields(self):
        packet = self.review()
        self.assertFalse(packet["ai_is_human"])
        self.assertIsNone(packet["claims"][0]["reference_label"])
        self.assertIsNone(packet["source_first"][0]["independent_critical_facts"])
        with self.assertRaises(ValueError):
            validate_human_review(self.cohort, packet)

    def test_same_incident_name_in_two_tenants_has_separate_source_review(self):
        cohort = copy.deepcopy(self.cohort)
        event = copy.deepcopy(cohort["events"][0])
        event.update(evidence_id="UNIT-OTHER-E1", tenant_id="UNIT-OTHER-TENANT", raw_sha256="b" * 64)
        cohort["events"].append(event)
        row = {**cohort["claims"][0], "pair_id": "UNIT-OTHER-C1", "tenant_id": event["tenant_id"],
               "evidence_ids": [event["evidence_id"]]}
        cohort["claims"].append(row)
        metadata = copy.deepcopy(self.metadata)
        metadata["allowed_event_sha256"].append(digest(event))
        lock = validate_population(cohort, metadata, self.exposure)
        self.assertEqual(lock["incidents"], 2)
        packet = annotation_packet(cohort, lock)
        self.assertEqual(len(packet["source_first"]), 2)
        for source in packet["source_first"]:
            source.update(reviewer="UNIT-TEST-ONLY", reviewed_utc="2026-01-01T00:00:00+00:00",
                          independent_critical_facts=[], no_critical_facts_reason="Synthetic test only")
        original_source = next(s for s in packet["source_first"] if s["tenant_id"] == "OPS-SYN-TENANT")
        original_source["independent_critical_facts"] = [{"statement": "Test-only foreign source",
            "origin": "HUMAN_SOURCE_FIRST_NOT_GENERATOR", "evidence_spans": [{"evidence_id": "UNIT-OTHER-E1",
                "json_pointer": "/event_data/TargetUserName", "exact_quote": "mira"}]}]
        with self.assertRaisesRegex(ValueError, "FOREIGN_REVIEW_EVIDENCE"):
            validate_human_review(cohort, packet)

    def test_review_input_binding_exact_quotes_and_source_first_order(self):
        packet = self.review()
        packet["source_first"][0].update(reviewer="SYNTHETIC-TEST-ONLY", reviewed_utc="2026-01-01T00:00:00+00:00",
            independent_critical_facts=[], no_critical_facts_reason="Synthetic validation fixture only")
        packet["claims"][0].update(reference_label="supported", atomicity="atomic", reason="Synthetic fixture only",
            reviewer="SYNTHETIC-TEST-ONLY", reviewed_utc="2026-01-01T00:01:00+00:00", review_source="HUMAN_DIRECT",
            evidence_spans=[{"evidence_id": "OPS-SYN-E1", "json_pointer": "/event_data/TargetUserName", "exact_quote": "mira"}])
        self.assertEqual(validate_human_review(self.cohort, packet), ["supported"])
        bad = copy.deepcopy(packet)
        bad["claims"][0]["evidence_spans"][0]["exact_quote"] = "invented"
        with self.assertRaises(ValueError):
            validate_human_review(self.cohort, bad)
        bad = copy.deepcopy(packet)
        bad["claims"][0]["review_source"] = "AI_ASSISTED"
        with self.assertRaises(ValueError):
            validate_human_review(self.cohort, bad)

    def test_matched_compact_arms_share_one_semantic_call(self):
        class Backend:
            spec = ModelSpec("tasksource/ModernBERT-base-nli", "de4ab7e77845098b7fab7f6ab9d370ddff27b19c", "UNIT-TEST-NO-MODEL", 2048)
            def __init__(self):
                self.calls = []
            def predict(self, request, rep):
                self.calls.append((request, rep))
                return SemanticVerdict("supported", "supported", .7, False, True, "SYNTHETIC_TEST_ONLY",
                    self.spec.model_id, self.spec.revision, 1, {"model_called": True, "truncated": False},
                    {"supported": .7, "contradicted": .1, "insufficient": .2})
        backend = Backend()
        req = make_request(smoke_data(), "UNIT-C1", self.cohort["claims"][0]["claim"], ["OPS-SYN-E1"])
        result = matched_predictions([req], backend)
        self.assertEqual(len(backend.calls), 2)
        self.assertIs(backend.calls[0][0], backend.calls[1][0])
        self.assertEqual(set(result[0]["arms"]), set(ARMS))


if __name__ == "__main__":
    unittest.main()
