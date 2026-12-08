"""Synthetic train archive checks for the narrow natural-claim path."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.w8_natural_train_demo import check, create


class NaturalTrainArchiveTests(unittest.TestCase):
    def test_create_check_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "run"
            manifest = create(output)
            self.assertEqual(manifest["status"], "PASS")
            self.assertEqual(check(output), manifest)
            report = json.loads((output / "report.json").read_bytes())
            diagnostics = json.loads((output / "diagnostics.json").read_bytes())
            self.assertEqual(report["w8_demo"]["mode"], "INJECTED_TEST_BACKENDS")
            self.assertEqual(report["gold_status"], "NOT_GOLD")
            self.assertEqual(len(report["final_claims"]), 1)
            self.assertEqual(diagnostics["authored_review_matches"], 0)
            self.assertEqual(diagnostics["deterministic_groundings"], 1)
            with self.assertRaises(FileExistsError):
                create(output)
            with (output / "report.json").open("ab") as stream:
                stream.write(b" ")
            with self.assertRaisesRegex(ValueError, "w8_actual_archive_drift"):
                check(output)


if __name__ == "__main__":
    unittest.main()
