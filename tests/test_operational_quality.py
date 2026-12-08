import unittest
from egis_soc.operational_quality import classification


class QualityTests(unittest.TestCase):
    def test_failures_remain_in_original_recall_and_error_denominators(self):
        result = classification(["supported", "supported", "contradicted", "insufficient"],
            ["supported", "FAILED", "supported", "contradicted"])
        self.assertEqual(result["n"], 4)
        self.assertEqual(result["per_class"]["supported"]["recall"]["value"], .5)
        self.assertEqual(result["false_support"]["numerator"], 1)
        self.assertEqual(result["false_support"]["denominator"], 2)
        self.assertEqual(result["false_contradiction"]["denominator"], 3)
        self.assertEqual(result["confusion_matrix"][0][3], 1)

    def test_unknown_class_metrics_are_na(self):
        result = classification(["supported"], ["supported"])
        self.assertIsNone(result["per_class"]["insufficient"]["recall"]["value"])
        self.assertIsNone(result["macro_f1"])
        self.assertIsNone(result["false_support"]["value"])

    def test_unreviewed_reference_or_missing_prediction_is_rejected(self):
        for labels, preds in (([None], ["supported"]), (["supported"], []), ([], [])):
            with self.assertRaises(ValueError):
                classification(labels, preds)
