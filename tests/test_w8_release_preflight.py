"""Exact allowlist copy and independent snapshot integrity checks."""

import tempfile
import unittest
from pathlib import Path

from scripts.w8_release_preflight import check, prepare


class W8ReleasePreflightTests(unittest.TestCase):
    def test_allowlisted_snapshot_is_create_only_and_detects_tamper(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "copy"
            manifest = prepare(output)
            self.assertEqual(check(output), manifest)
            self.assertEqual(len(manifest["file_sha256"]), 67)
            self.assertFalse((output / ".git").exists())
            self.assertFalse((output / "data").exists())
            with self.assertRaises(FileExistsError):
                prepare(output)
            with (output / "README.md").open("ab") as stream:
                stream.write(b" ")
            with self.assertRaisesRegex(ValueError, "clean_input_manifest_drift"):
                check(output)


if __name__ == "__main__":
    unittest.main()
