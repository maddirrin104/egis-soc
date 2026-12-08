"""Keep absent, tampered and wrong-candidate runtime data from passing gates."""
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from course_evidence_grounding_acceptance_v3 import (
    CONTROLLED_GATES, PASS, PROFILE_BATCHES, RUNTIME_GATES, WORKER, apply_runtime, dispositions,
    runtime_observations,
)
from course_socbed_v1 import sha
from egis_soc.homelab_worker_v1 import Limits

CANDIDATE = "a" * 64


def seal(folder, documents):
    folder.mkdir()
    files = {}
    for name, doc in documents.items():
        (folder / name).write_text(json.dumps(doc), encoding="utf-8")
        files[name] = sha(folder / name)
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps({"files_sha256": files}), encoding="utf-8")
    return folder, sha(manifest)


class RuntimeReceiptTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.limits = Limits()

    def smoke(self, path, *, worker_rss=4096, candidate=CANDIDATE):
        return seal(self.root / path, {
            "receipt.json": {"candidate_sha256": candidate, "status": PASS, "live_splunk": "NOT_RUN",
                             "mode": "fixture", "api_auth_scope_stop": "PASS", "streamlit_apptest": "PASS",
                             "generation": {"model_called": True}},
            "analyst-report.json": {"semantic_policy_sha256": candidate, "mode": "fixture",
                                    "generation": {"model_called": True}, "actual_semantic_forwards": 2,
                                    "automatic_admission": False, "confirmed_incident_outcomes": [],
                                    "review_status": "PENDING_ANALYST_REVIEW"},
            "job-status.json": {"status": "REPORT_READY"},
            "supervision.json": {"candidate_sha256": candidate, "status": "SUPERVISED_COMPLETE",
                                 "worker_sha256": sha(WORKER), "violation": None, "limits": asdict(self.limits),
                                 "phase_seconds": dict.fromkeys(self.limits.phases, 1),
                                 "elapsed_seconds": 10, "peak_worker_tree_rss_bytes": worker_rss,
                                 "output_bytes": 1024},
        })

    def profile(self, path, *, n=12):
        return seal(self.root / path, {
            "runtime-profile.json": {"candidate_sha256": CANDIDATE, "scope": "AUTHORED_LOCAL_NLI_ONLY_NOT_SLA",
                                     "cold_load_seconds": 1, "memory": {"peak_combined_rss_bytes": 4096},
                                     "measurements": [
                                         {"batch": b, "iteration": i, "wall_seconds": 1, "cpu_seconds": 1,
                                          "actual_model_pairs": b} for b, i in sorted(PROFILE_BATCHES)[:n]]},
        })

    def test_verified_receipts_reach_all_three_runtime_gates(self):
        outcome = runtime_observations(CANDIDATE, smoke=self.smoke("smoke"), profile=self.profile("profile"))
        self.assertEqual(outcome, dict(zip(RUNTIME_GATES, (PASS, PASS, 12), strict=True)))
        matrix = {name: {"status": "PASS", "group": "engineering"} for name in range(50)}
        matrix.update({key: {"status": "NOT RUN", "target": outcome[key], "operator": "=", "group": "engineering"}
                       for key in RUNTIME_GATES})
        controlled = {key: {"status": "PASS"} for key in CONTROLLED_GATES}
        apply_runtime(matrix, controlled, outcome)
        self.assertTrue(all(gate["status"] == "PASS" for gate in matrix.values()))

    def test_cross_candidate_stale_manifest_and_worker_overrun_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "candidate_mismatch"):
            runtime_observations(CANDIDATE, smoke=self.smoke("other", candidate="b" * 64))
        with self.assertRaisesRegex(ValueError, "worker_limit_not_verified"):
            runtime_observations(CANDIDATE, smoke=self.smoke("overrun", worker_rss=self.limits.rss_bytes + 1))
        folder, pin = self.profile("stale")
        (folder / "runtime-profile.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            runtime_observations(CANDIDATE, profile=(folder, pin))

    def test_absence_is_not_run_and_partial_profile_is_not_a_pass(self):
        self.assertEqual(runtime_observations(None), dict.fromkeys(RUNTIME_GATES))
        result = runtime_observations(CANDIDATE, profile=self.profile("partial", n=11))
        self.assertEqual(result["runtime_profile_measured_batches"], 11)
        self.assertIsNone(result["actual_offline_smoke"])

    def test_matched_gain_quality_and_selection_cannot_be_bypassed(self):
        matrix = {"h1": {"status": "NOT ESTABLISHED", "group": "descriptive-h1"},
                  "offline": {"status": "PASS", "group": "engineering"}}
        self.assertEqual(dispositions(matrix, {}, 1, selection_passed=True)["model_disposition"],
                         "MODEL_QUALITY_TARGET_NOT_MET")
        matrix["h1"]["status"] = "PASS"
        self.assertEqual(dispositions(matrix, {}, 0, selection_passed=True)["model_disposition"],
                         "MODEL_QUALITY_TARGET_NOT_MET")
        self.assertEqual(dispositions(matrix, {}, 2, selection_passed=False)["model_disposition"],
                         "MODEL_QUALITY_TARGET_NOT_MET")
