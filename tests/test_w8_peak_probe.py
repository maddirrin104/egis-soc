"""Windows synthetic high-water measurement and archive integrity."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from scripts.w8_peak_probe import check, create


@unittest.skipUnless(os.name == "nt", "Windows peak_wset only")
class PeakProbeTests(unittest.TestCase):
    def test_fresh_worker_measurement_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "probe"
            summary = create(output, 1)
            self.assertEqual(check(output), summary)
            receipt_path = output / "run-01-memory.json"
            receipt = json.loads(receipt_path.read_bytes())
            self.assertEqual(receipt["model_inference"], "NOT_RUN")
            self.assertEqual(receipt["live_splunk"], "NOT_RUN")
            self.assertGreater(receipt["peak_worker_working_set_bytes"], 0)
            self.assertGreaterEqual(receipt["peak_worker_working_set_bytes"],
                                    receipt["working_set_after_create_bytes"])
            with self.assertRaises(ValueError):
                create(output, 1)
            receipt["peak_worker_working_set_bytes"] += 1
            receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
            with self.assertRaises(ValueError):
                check(output)


if __name__ == "__main__":
    unittest.main()
