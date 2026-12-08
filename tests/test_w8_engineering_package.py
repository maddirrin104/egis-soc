"""Read-only synthetic engineering package derivation and tamper checks."""

import json
import tempfile
import unittest
from pathlib import Path

from w8_engineering_package import check, create


class EngineeringPackageTests(unittest.TestCase):
    def test_create_replay_and_tamper(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "package"
            manifest = create(output)
            self.assertEqual(check(output), manifest)
            result = json.loads((output / "evaluation.json").read_bytes())
            self.assertFalse(result["confirmatory_eligible"])
            self.assertEqual(result["pairs"]["count"], 10)
            self.assertEqual(set(result["pairs"]["arms"]), {"V2", "V3"})
            self.assertEqual(result["summaries"]["natural"]["final_claims"], 1)
            self.assertEqual(result["summaries"]["actual"]["final_claims"], 0)
            self.assertEqual(result["actual_diagnostic"]["mode"],
                             "ACTUAL_LOCAL_MODELS")
            self.assertEqual(result["actual_diagnostic"]["v2"], ["supported"])
            self.assertEqual(result["actual_diagnostic"]["v3"], ["insufficient"])
            self.assertEqual(result["summaries"]["w8_negative"]["repair_results"],
                             {"reverified_supported": 1})
            self.assertEqual(result["robustness"]["r5_r6_relabel"],
                             "HUMAN_REVIEW_REQUIRED")
            self.assertEqual(result["not_scored"]["w8_cfr_ucr_csa"],
                             "NO_INDEPENDENT_CRITICAL_FACT_GOLD")
            self.assertTrue(all(row["nli_identical"]
                                for rows in result["ablation"]["variants"].values()
                                for row in rows))
            with self.assertRaises(FileExistsError):
                create(output)
            with (output / "evaluation.json").open("ab") as stream:
                stream.write(b" ")
            with self.assertRaisesRegex(ValueError, "engineering_package_drift"):
                check(output)


if __name__ == "__main__":
    unittest.main()
