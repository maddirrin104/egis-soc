"""Synthetic V6-R1 correctness fixtures, not an empirical validation cohort."""

from dataclasses import replace
import unittest

from egis_soc.pds01.development_candidate_v6 import BoundSemantic
from egis_soc.pds01.reliability_candidate_v6_r1 import ReliabilityCandidate
from egis_soc.pds01.semantic_verifier_v1 import ModelSpec, SemanticVerdict, representation
from test_development_candidate_v6 import event, request

GUID = "{12345678-1234-1234-1234-123456789abc}"
OTHER_GUID = "{12345678-1234-1234-1234-123456789abd}"
A = "2026-01-01T00:00:00.123456001+00:00"
B = "2026-01-01T00:00:00.123456002+00:00"


def source(eid, code, stamp, domain="clock-a", *, guid=GUID, **fields):
    row = event(eid, code=code, ProcessGuid=guid, **fields)
    row.update(timestamp_utc=stamp, timestamp_original=stamp, source_clock_domain=domain)
    return row


def relation(left=A, right=B, relation="before"):
    return (f'For ProcessGuid="{GUID}" on host "NODE9", observation of event 1 at {left} '
            f'occurred {relation} observation of event 3 at {right}.')


class ReliabilityTests(unittest.TestCase):
    spec = ModelSpec("synthetic", "a" * 40, "unused", 2048)

    def setUp(self):
        self.candidate = ReliabilityCandidate(self.spec)
        self.first = source("SYN-A", 1, A, ProcessId="0x2a")
        self.second = source("SYN-B", 3, B, ProcessId="42")

    def evaluate(self, claim, *events, semantic="supported", arm="combined"):
        req = request(claim, *events)
        bound = BoundSemantic(req, representation(req, "compact"),
                              SemanticVerdict(semantic, semantic, .99, False, True,
                                              "SYNTHETIC", self.spec.model_id, self.spec.revision, 0,
                                              {"model_called": True, "truncated": False}))
        decision = self.candidate.evaluate(req, bound, arm=arm)
        self.assertTrue(decision.review_required)
        self.assertFalse(decision.automatic_admissible)
        return decision

    def test_both_directions_and_joint_evidence(self):
        for events in [(self.first, self.second), (self.second, self.first)]:
            with self.subTest(events=events):
                decision = self.evaluate(relation(), *events)
                self.assertEqual(decision.prediction, "supported")
                self.assertEqual(decision.evidence_ids, ("SYN-A", "SYN-B"))
                self.assertEqual(self.evaluate(relation(relation="after"), *events).prediction, "contradicted")

    def test_missing_or_ambiguous_endpoint_never_supported(self):
        self.assertIn("MISSING_OR_OUT_OF_SCOPE", self.evaluate(relation(), self.first).reason)
        clone = source("SYN-C", 3, B)
        decision = self.evaluate(relation(), self.first, self.second, clone)
        self.assertEqual(decision.prediction, "insufficient")
        self.assertIn("AMBIGUOUS", decision.reason)

    def test_equal_time_and_mixed_resolution(self):
        equal = source("SYN-B", 3, A)
        self.assertEqual(self.evaluate(relation(right=A), self.first, equal).prediction, "insufficient")
        coarse = "2026-01-01T00:00:00.123456+00:00"
        coarse_first = source("SYN-A", 1, coarse)
        self.assertEqual(self.evaluate(relation(left=coarse), coarse_first, self.second).prediction,
                         "insufficient")
        clearly_later = "2026-01-01T00:00:00.123457002+00:00"
        self.assertEqual(self.evaluate(relation(left=coarse, right=clearly_later), coarse_first,
                                       source("SYN-B", 3, clearly_later)).prediction, "supported")

    def test_explicit_equal_timestamp_legacy_rule_is_not_a_contradiction(self):
        decision = self.evaluate("Record SYN-A occurred before record SYN-B.",
                                 self.first, source("SYN-B", 3, A))
        self.assertEqual(decision.prediction, "insufficient")

    def test_clock_domain_and_entity_are_not_inferred_from_utc_or_pid(self):
        self.assertIn("CLOCK_DOMAINS", self.evaluate(relation(), self.first,
                                                     source("SYN-B", 3, B, "clock-b")).reason)
        other_entity = source("SYN-B", 3, B, guid=OTHER_GUID, ProcessId="42")
        self.assertIn("ENTITY_NOT_BOUND", self.evaluate(relation(), self.first, other_entity).reason)
        other_host = {**self.second, "host": "NODE8"}
        self.assertEqual(self.evaluate(relation(), self.first, other_host).prediction, "insufficient")

    def test_single_exact_field_and_equivalent_numeric_value(self):
        frame = f'At {A}, event 1 on host "NODE9" records ProcessId='
        self.assertEqual(self.evaluate(frame + "42.", self.first).prediction, "supported")
        self.assertEqual(self.evaluate(frame + "43.", self.first).prediction, "contradicted")
        unset = source("SYN-A", 1, A)
        self.assertEqual(self.evaluate(frame + "42.", unset, self.second).prediction, "insufficient")

    def test_explicit_record_cannot_borrow_value_from_another_record(self):
        remapped = {**self.second, "event_data": {"ProcessId": "77"}}
        frame = f'Record SYN-A from {self.first["source_ref"]}: At {A}, event 1 on host NODE9 records ProcessId=77.'
        decision = self.evaluate(frame, self.first, remapped)
        self.assertEqual(decision.prediction, "contradicted")
        self.assertEqual(decision.evidence_ids, ("SYN-A",))

    def test_unrelated_provider_never_used_for_typed_field(self):
        other = {**self.first, "channel": "Other"}
        claim = f"At {A}, event 1 on host NODE9 records ProcessId=42."
        self.assertEqual(self.evaluate(claim, other).prediction, "insufficient")

    def test_review_gate_matches_causality_not_quoted_data(self):
        self.assertEqual(self.evaluate("The record caused a compromise.", self.first).prediction, "insufficient")
        self.assertEqual(self.evaluate('The text was "caused a compromise".', self.first).prediction, "supported")

    def test_scope_and_binding(self):
        req = request(relation(), self.first, self.second)
        bad = replace(req, citation_ids=("SYN-A", "FOREIGN"))
        decision = self.candidate.evaluate(bad, None)
        self.assertEqual(decision.reason, "R1_EVIDENCE_SCOPE_REJECTED")
        self.assertEqual(decision.evidence_ids, ())
        for field in ("incident_id", "tenant_id"):
            with self.subTest(field=field), self.assertRaises((PermissionError, ValueError)):
                request(relation(), self.first, {**self.second, field: "OTHER"})
        self.assertEqual(self.evaluate('Record REAL-EV3-ABCDE occurred before record SYN-A.',
                                       self.first).prediction, "insufficient")
