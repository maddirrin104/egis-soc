"""Fixed synthetic W3 report tests; no private data or NLI download."""

import copy
import json
import unittest
from pathlib import Path

from egis_soc.development_benchmark_run import (
    run_fixture, validate_fixture, verify_result,
)
from w3_development_benchmark import _result_bytes


FIXTURE = Path(__file__).parent / "fixtures/w3_development_benchmark_v1.json"


def fixture():
    return json.loads(FIXTURE.read_bytes())


class FakeV2:
    def predict(self, data, pair):
        target = {"EV-P1": "supported", "EV-P2": "contradicted",
                  "EV-P3": "contradicted", "EV-P4": "supported",
                  "EV-P5": "insufficient", "EV-P6": "contradicted"}[pair.pair_id]
        nli_to_project = {"contradiction": "contradicted",
                          "entailment": "supported", "neutral": "insufficient"}
        scores = {label: (0.8 if mapped == target else 0.1)
                  for label, mapped in nli_to_project.items()}
        return {"pair_id": pair.pair_id, "prediction": target,
                "scores": scores, "truncated": False}


class BenchmarkRunTests(unittest.TestCase):
    def test_actual_retrieval_v1_fit_and_fake_v2_per_case_reconciliation(self):
        source = fixture()
        result = run_fixture(source, v2_factory=FakeV2)
        verify_result(source, result)
        self.assertEqual(result["evaluation_pair_count"], 6)
        self.assertEqual(len(result["retrieval"]["cases"]), 4)
        self.assertEqual(result["classification"]["v2"]["error_counts"],
                         {"FALSE_SUPPORTED": 1, "MISSED_SUPPORTED": 1,
                          "CONTRADICTED_INSUFFICIENT_CONFUSION": 1})
        self.assertEqual(result["real_pilot_recall_f1"],
                         "NOT_RUN_NO_HUMAN_REVIEWED_GOLD")
        self.assertIn("macro_f1", result["classification"]["v1"]["metrics"])

    def test_fixture_rejects_weak_truth_foreign_evidence_and_overlap(self):
        source = fixture()
        variants = []
        weak = copy.deepcopy(source)
        weak["label_provenance"] = "AI_REVIEWED_DEV"
        variants.append(weak)
        foreign = copy.deepcopy(source)
        foreign["evaluation"]["pairs"][0]["evidence_ids"] = ["TR-E1"]
        variants.append(foreign)
        overlap = copy.deepcopy(source)
        overlap["evaluation"]["incident_id"] = source["train"]["incident_id"]
        variants.append(overlap)
        missing_class = copy.deepcopy(source)
        for row in missing_class["evaluation"]["pairs"]:
            if row["expected"] == "insufficient":
                row["expected"] = "supported"
        variants.append(missing_class)
        duplicate = copy.deepcopy(source)
        duplicate["evaluation"]["queries"][1]["id"] = "Q1"
        variants.append(duplicate)
        for variant in variants:
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                validate_fixture(variant)

    def test_saved_result_detects_case_and_metric_tampering(self):
        source = fixture()
        good = run_fixture(source, v2_factory=FakeV2)
        for mutate in (
            lambda row: row["classification"]["v2"]["cases"][0].update(
                expected="insufficient"),
            lambda row: row["classification"]["v2"]["cases"][0].update(
                error_kind="FALSE_SUPPORTED"),
            lambda row: row["classification"]["v2"]["metrics"].update(macro_f1=1.0),
            lambda row: row["retrieval"]["cases"][0].update(missed_at_5=["EV-E1"]),
        ):
            tampered = copy.deepcopy(good)
            mutate(tampered)
            with self.assertRaises(ValueError):
                verify_result(source, tampered)

    def test_result_serialization_rejects_nonfinite_scores(self):
        self.assertEqual(_result_bytes({"score": 0.5}), b'{"score":0.5}')
        with self.assertRaises(ValueError):
            _result_bytes({"score": float("nan")})


if __name__ == "__main__":
    unittest.main()
