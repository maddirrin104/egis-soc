"""Versioned compatibility regressions reproduced without retrospective rows."""
from dataclasses import replace
import unittest

from egis_soc.course_proof_compatibility_v3 import analyze
from egis_soc.course_scoped_proof_v2 import analyze as old
from egis_soc.operational_runtime import make_request, smoke_data
from egis_soc.pds01.semantic_rules_v6 import SYSMON


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.data = smoke_data()
        self.event = dict(self.data.events[0]) | {"provider": SYSMON, "event_id": 3, "channel": "Operational",
                                                "event_data": {"Protocol": "tcp"}}
        self.later = self.event | {"evidence_id": "other", "source_ref": "synthetic://compat/next",
                                   "timestamp_utc": "2026-02-10T01:02:04Z"}

    def request(self, claim, *events):
        return make_request(replace(self.data, events=events), "software", claim, [e["evidence_id"] for e in events])

    def test_bare_protocol_requires_complete_factual_binding(self):
        loc = f"on NODE7 at {self.event['timestamp_utc']}"
        for phrase in ("Telemetry recorded connection protocol TCP", "A TCP connection was observed"):
            req = self.request(f"{phrase} {loc}.", self.event)
            self.assertEqual(old(req).analysis.proof.label, "insufficient")
            improved = analyze(req)
            self.assertEqual(improved.analysis.proof.label, "supported")
            self.assertFalse(improved.analysis.operational_fact_eligible)
            unsafe = self.request(f"{phrase} {loc} and an account was compromised.", self.event)
            self.assertEqual(analyze(unsafe).analysis.proof.label, "insufficient")
        missing = self.event | {"event_data": {}}
        req = self.request(f"Telemetry recorded connection protocol UDP {loc}.", missing)
        self.assertEqual(analyze(req).analysis.proof.label, "insufficient")

    def test_relative_clock_recovers_both_directions_without_model_veto(self):
        phrase = "On NODE7, the earlier of the two cited records was the first one."
        for events, expected in (((self.event, self.later), "supported"), ((self.later, self.event), "contradicted")):
            req = self.request(phrase, *events)
            self.assertEqual(old(req).analysis.proof.label, "insufficient")
            improved = analyze(req)
            self.assertEqual(improved.analysis.proof.label, expected)
            self.assertEqual(improved.analysis.proof.evidence_ids, tuple(e["evidence_id"] for e in events))
        wrong_clock = self.later | {"channel": "different"}
        req = self.request(phrase, self.event, wrong_clock)
        self.assertEqual(analyze(req).analysis.proof.label, "insufficient")

    def test_explicit_wrong_type_and_scope_do_not_create_refutations(self):
        loc = f"on FOREIGN at {self.event['timestamp_utc']}"
        req = self.request(f"Telemetry recorded connection protocol UDP {loc}.", self.event)
        self.assertEqual(analyze(req).analysis.proof.label, "insufficient")

    def test_original_fact_eligibility_is_unchanged(self):
        req = self.request(
            f'Event 3 on host "NODE7" recorded Protocol as "tcp" at {self.event["timestamp_utc"]}.',
            self.event,
        )
        self.assertEqual(analyze(req), old(req))

