"""Synthetic repeated-run QA checks; no model download or private data."""

import unittest

from egis_soc.development import DevelopmentData, DevelopmentV2, NLIPair
from egis_soc.development_v2_qa import run_repeated_batch
from w3_v2_batch_qa import _qa_bytes


def sample():
    data = DevelopmentData("INC", "TENANT", "train", "SYNTHETIC",
                           "synthetic", None, ({
                               "evidence_id": "E1", "incident_id": "INC",
                               "tenant_id": "TENANT", "source_ref": "synthetic:1",
                               "timestamp_utc": "2026-01-01T00:00:00+00:00",
                               "event_data": {"message": "alpha observed"}},))
    return data, NLIPair("P1", "INC", "TENANT", "alpha observed", ("E1",))


class Backend:
    def __init__(self, logits):
        self.logits = logits

    def score(self, premise, hypothesis):
        return self.logits, False


class RepeatedBatchTests(unittest.TestCase):
    def test_two_fresh_models_and_stable_three_class_results(self):
        created = []

        def factory():
            model = DevelopmentV2(Backend((0.0, 3.0, 1.0)))
            created.append(model)
            return model

        data, pair = sample()
        empty = NLIPair("P2", "INC", "TENANT", "unknown claim", ())
        result = run_repeated_batch(((data, pair), (data, empty)), factory)
        self.assertEqual(len(created), 2)
        self.assertIsNot(created[0], created[1])
        self.assertEqual(result["prediction_counts"],
                         {"insufficient": 1, "supported": 1})
        self.assertEqual(result["model_called_count"], 1)
        self.assertEqual(result["max_probability_delta"], 0.0)
        self.assertEqual(result["real_f1"], "NOT_RUN_NO_HUMAN_REVIEWED_GOLD")
        self.assertEqual(result["cases"][1]["scores_first"], None)

    def test_rejects_prediction_and_probability_drift(self):
        data, pair = sample()
        for scores in (((0.0, 3.0, 1.0), (3.0, 0.0, 1.0)),
                       ((0.0, 3.0, 1.0), (0.0, 3.01, 1.0))):
            queue = iter(scores)
            with self.subTest(scores=scores), self.assertRaises(ValueError):
                run_repeated_batch(((data, pair),),
                                   lambda: DevelopmentV2(Backend(next(queue))))

    def test_rejects_duplicate_gold_and_foreign_scope(self):
        data, pair = sample()
        factory = lambda: DevelopmentV2(Backend((0.0, 3.0, 1.0)))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            run_repeated_batch(((data, pair), (data, pair)), factory)
        with self.assertRaisesRegex(ValueError, "gold"):
            run_repeated_batch(((data, NLIPair(
                "P2", "INC", "TENANT", "claim", ("E1",), "GOLD")),), factory)
        with self.assertRaises(ValueError):
            run_repeated_batch(((data, NLIPair(
                "P2", "FOREIGN", "TENANT", "claim", ("E1",))),), factory)

    def test_rejects_invalid_tolerance(self):
        data, pair = sample()
        with self.assertRaisesRegex(ValueError, "tolerance"):
            run_repeated_batch(((data, pair),), lambda: None, score_tolerance=float("nan"))

    def test_qa_record_serializes_finite_probabilities_only(self):
        self.assertEqual(_qa_bytes({"score": 0.25}), b'{"score":0.25}')
        with self.assertRaises(ValueError):
            _qa_bytes({"score": float("nan")})


if __name__ == "__main__":
    unittest.main()
