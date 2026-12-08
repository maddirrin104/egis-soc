"""Development diagnostic arithmetic on synthetic result rows only."""

import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from pds01_development_experiment import (
    _canonical_metric_value, _metrics, check, create,
)
from egis_soc.integrity import canonical_bytes


class DevelopmentDiagnosticMetricTests(unittest.TestCase):
    def test_false_support_uses_non_supported_reference_denominator(self):
        def row(label, prediction, review, latency):
            return {"label": label, "arms": {"V2": {
                "prediction": prediction, "review_required": review,
                "failure_type": None, "latency_ns": latency}}}

        rows = [
            row("supported", "supported", False, 1),
            row("contradicted", "supported", False, 2),
            row("insufficient", "insufficient", True, 3),
        ]
        result = _metrics(rows, "V2")
        self.assertEqual(result["false_support_numerator"], 1)
        self.assertEqual(result["false_support_denominator"], 2)
        self.assertEqual(result["false_support_rate"], .5)
        self.assertEqual(result["confusion_matrix"]["contradicted"]["supported"], 1)
        self.assertAlmostEqual(result["review_rate"], 1 / 3)
        self.assertIn(b'"false_support_rate":"0.5"',
                      canonical_bytes(_canonical_metric_value(result)))

    def test_failed_run_keeps_create_only_checked_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            parent = root / "development-experiments-v1"
            parent.mkdir()
            target = parent / "failure"
            with patch("pds01_development_experiment.run", side_effect=ValueError("private")):
                manifest = create(root, target, ("S05",))
            self.assertEqual(manifest["status"], "FAIL")
            self.assertEqual(check(target), manifest)
            self.assertNotIn("private", (target / "result.json").read_text())
            with self.assertRaises(ValueError):
                create(root, target, ("S05",))


if __name__ == "__main__":
    unittest.main()
