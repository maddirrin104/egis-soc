"""Synthetic-only boundary tests for the private D-035 actual runner."""

import unittest

from egis_soc.summarization.atomization import AtomizationFailure
from pds01_actual_development import _atomize, _prompt


class ActualDevelopmentBoundaryTests(unittest.TestCase):
    def test_prompt_serializes_only_allowlisted_source_fields(self):
        event = {
            "evidence_id": "REAL-EV3-SYN", "timestamp_utc": "2026-01-01T00:00:00+00:00",
            "provider": "synthetic", "channel": "synthetic",
            "event_id": 1, "event_record_id": "1", "host": "SYN-HOST",
            "event_data": {"Image": "synthetic.exe", "SecretField": "do not export",
                           "human_label": "supported"},
        }
        prompt = _prompt((event,), mode="S1")
        self.assertIn("synthetic.exe", prompt)
        self.assertNotIn("do not export", prompt)
        self.assertNotIn("human_label", prompt)
        self.assertNotIn("supported", prompt)
        with self.assertRaises(ValueError):
            _prompt((event,) * 6, mode="S1")

    def test_generated_foreign_citation_fails_before_verification(self):
        self.assertEqual(len(_atomize("Observed event [REAL-EV3-SYN].",
                                      ("REAL-EV3-SYN",), "SYN")), 1)
        with self.assertRaisesRegex(AtomizationFailure, "CITATION_OUTSIDE_FIXED_EVIDENCE"):
            _atomize("Observed event [REAL-EV3-FOREIGN].",
                     ("REAL-EV3-SYN",), "SYN")


if __name__ == "__main__":
    unittest.main()
