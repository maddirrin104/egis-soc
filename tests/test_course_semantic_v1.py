"""Scope/role, matched inference, and independent metrics regressions."""
from dataclasses import replace
import unittest

from course_semantic_bench_v1 import metrics_for, measure_utility
from course_semantic_evaluate_v1 import literal_reference
from egis_soc.course_semantic_verifier_v1 import frame_gate, fusion, typed_premise
from egis_soc.operational_runtime import make_request, smoke_data
from egis_soc.pds01.course_natural_v1 import Proof
from egis_soc.pds01.semantic_rules_v6 import SYSMON


class BoundSemanticTests(unittest.TestCase):
    def setUp(self):
        base = smoke_data()
        self.event = {**base.events[0], "event_id": 3, "provider": SYSMON, "channel": "Operational",
                      "event_data": {"Image": "worker.exe", "Protocol": "tcp", "Initiated": "true"}}
        self.data = replace(base, events=(self.event,))
        self.scope_text = f"on host {self.event['host']} at {self.event['timestamp_utc']}."
        self.unresolved = Proof("insufficient", "unparsed_observation")

    def request(self, text):
        return make_request(self.data, "test-claim", text, [self.event["evidence_id"]])

    def score(self, label):
        return {"scores": dict.fromkeys(("supported", "contradicted", "insufficient"), .02) | {label: .96},
                "model_called": True}

    def test_source_premise_separates_image_role_from_execution(self):
        premise = typed_premise([self.event])
        self.assertIn("network connection", premise)
        self.assertIn("process image was worker.exe", premise)
        self.assertNotIn("process creation", premise)
        self.assertNotIn("raw_sha256", premise)

    def test_support_requires_matching_scope_and_recorded_event_role(self):
        self.assertEqual(frame_gate("Telemetry recorded a TCP network connection " + self.scope_text,
                                    [self.event]), "supported")
        for body in ("Telemetry recorded successful compromise ", "The executable worker.exe started ",
                     "Telemetry did not record a TCP connection ", "Telemetry recorded a TCP connection and malware "):
            self.assertIsNone(frame_gate(body + self.scope_text, [self.event]))
        self.assertIsNone(frame_gate("Telemetry recorded a TCP connection " + self.scope_text,
                                     [self.event | {"host": "foreign"}]))

    def test_semantic_change_is_review_only(self):
        text = "Telemetry recorded a TCP connection " + self.scope_text
        result = fusion(self.request(text), self.score("supported"), proof=self.unresolved)
        self.assertEqual(result["arms"], {"V0": "insufficient", "V2": "supported",
                         "V3": "supported", "without_frame": "insufficient"})
        self.assertFalse(result["operational_fact_eligible"])
        self.assertTrue(result["analyst_review_required"])

    def test_c_needs_direct_conflict_not_missing_evidence(self):
        for evidence, verdict in (
                (self.data, "contradicted"),
                (replace(self.data, events=(self.event | {"event_data": {}},)), "insufficient")):
            text = "Telemetry recorded a UDP connection " + self.scope_text
            req = make_request(evidence, "c", text, [self.event["evidence_id"]])
            result = fusion(req, self.score("contradicted"), proof=self.unresolved)
            self.assertEqual(result["arms"]["V3"], verdict)
        result = fusion(self.request("Telemetry recorded a UDP connection " + self.scope_text),
                        self.score("supported"), proof=self.unresolved)
        self.assertEqual(result["arms"]["V3"], "insufficient")

    def test_direct_refutation_beats_confident_semantic_support(self):
        proof = Proof("contradicted", "EXPLICIT_SOURCE_REFUTATION", (self.event["evidence_id"],))
        result = fusion(self.request("Telemetry recorded a TCP connection " + self.scope_text),
                        self.score("supported"), proof=proof)
        self.assertEqual(result["arms"]["V3"], "contradicted")
        self.assertEqual(result["origin"], "deterministic")

    def test_two_record_order_rejects_cross_clock_linkage(self):
        later = {**self.event, "evidence_id": "later", "timestamp_utc": "2026-02-10T01:03:03+00:00"}
        claim = f"The first cited event on {self.event['host']} was logged before the second cited event."
        self.assertEqual(frame_gate(claim, [self.event, later]), "supported")
        self.assertEqual(frame_gate(claim, [later, self.event]), "contradicted")
        self.assertIsNone(frame_gate(claim, [self.event, later | {"channel": "other"}]))
        self.assertIsNone(frame_gate(claim, [self.event, self.event]))

    def test_over_budget_or_below_gate_never_creates_semantic_support(self):
        req = self.request("Telemetry recorded a TCP connection " + self.scope_text)
        for scores in (None, {"supported": .48, "contradicted": .27, "insufficient": .25}):
            result = fusion(req, {"scores": scores, "model_called": scores is not None}, proof=self.unresolved)
            self.assertEqual(result["arms"]["V3"], "insufficient")

    def test_source_review_uses_whole_exact_observation(self):
        e = self.event
        text = f'Event 3 on host "{e["host"]}" recorded Protocol as "tcp" at {e["timestamp_utc"]}.'
        self.assertEqual(literal_reference(text, [e])["label"], "supported")
        self.assertIsNone(literal_reference(text + " A compromise occurred.", [e]))

    def test_missing_reference_class_is_undefined_not_zero(self):
        row = {"one": {"arms": {"V0": "insufficient", "V2": "supported", "V3": "supported"},
                       "origin": "semantic_hypothesis"}}
        refs = {"one": {"label": "supported"}}
        scores = metrics_for(row, refs)["V3"]
        self.assertIsNone(scores["false_support"]["value"])
        self.assertIsNone(scores["full_class_macro_f1"])
        self.assertEqual(measure_utility(row, refs)["net_correct_changes"], 1)
