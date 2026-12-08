"""Create-only W4-05 synthetic matched archive and replay checks."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import w4_synthetic_matched as archive


class W4SyntheticMatchedArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "archive"

    def test_create_check_replay_and_input_answer_separation(self):
        manifest = archive.create(self.root)
        self.assertEqual(archive.check(self.root), manifest)
        self.assertEqual({path.name for path in self.root.iterdir()}, archive.OUTPUT_NAMES)
        inputs = json.loads((self.root / "input-manifest.json").read_bytes())
        config = json.loads((self.root / "config.json").read_bytes())
        report = json.loads((self.root / "result.json").read_bytes())
        self.assertEqual(manifest["case_count"], len(inputs["ordered_cases"]))
        self.assertEqual(report["evaluation"]["case_count"], manifest["case_count"])
        self.assertEqual(
            {row["pair_id"]: row["input_sha256"] for row in inputs["ordered_cases"]},
            report["evaluation"]["input_sha256_by_pair"])
        self.assertTrue(all("expected" not in row for row in inputs["ordered_cases"]))
        self.assertEqual(inputs["dataset_kind"], "authored_synthetic_train")
        self.assertEqual(inputs["gold_status"], "NOT_GOLD")
        self.assertFalse(config["model_executed_in_this_run"])
        self.assertFalse(config["rng_used"])
        self.assertIsNone(config["seed"])
        self.assertEqual(report["evaluation"]["status"],
                         "DESCRIPTIVE_NOT_CONFIRMATORY")
        self.assertFalse(report["evaluation"]["confirmatory_eligible"])
        self.assertIn("DESCRIPTIVE_NOT_CONFIRMATORY",
                      (self.root / "report.md").read_text(encoding="utf-8"))

    def test_changed_output_or_self_consistent_forgery_fails_replay(self):
        archive.create(self.root)
        result_path = self.root / "result.json"
        manifest_path = self.root / "manifest.json"
        original_result = result_path.read_bytes()
        original_manifest = manifest_path.read_bytes()
        result = json.loads(original_result)
        result["evaluation"]["case_count"] += 1
        changed_result = archive._json_bytes(result)
        result_path.write_bytes(changed_result)
        with self.assertRaisesRegex(ValueError, "archive_or_replay_changed"):
            archive.check(self.root)
        manifest = json.loads(original_manifest)
        manifest["output_sha256"]["result.json"] = hashlib.sha256(
            changed_result).hexdigest()
        manifest_path.write_bytes(archive._json_bytes(manifest))
        with self.assertRaisesRegex(ValueError, "archive_or_replay_changed"):
            archive.check(self.root)
        result_path.write_bytes(original_result)
        manifest_path.write_bytes(original_manifest)
        (self.root / "extra.json").write_text("{}", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "file_set_changed"):
            archive.check(self.root)

    def test_create_is_exclusive_and_bad_source_or_scope_never_writes(self):
        archive.create(self.root)
        with self.assertRaises(FileExistsError):
            archive.create(self.root)
        with tempfile.TemporaryDirectory() as temporary:
            changed_fixture = Path(temporary) / "fixture.json"
            fixture = json.loads(archive.FIXTURE.read_bytes())
            fixture["partition"] = "test"
            changed_fixture.write_text(json.dumps(fixture), encoding="utf-8")
            output = Path(temporary) / "invalid-archive"
            with patch.object(archive, "FIXTURE", changed_fixture), self.assertRaises(
                    ValueError):
                archive.create(output)
            self.assertFalse(output.exists())
            with patch.object(archive, "SOURCE_RESULT_SHA256", "0" * 64), self.assertRaisesRegex(
                    ValueError, "source_pin_changed"):
                archive.create(output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
