
"""Focused regressions for research-only evidence grounding and safe comparisons."""
from dataclasses import replace
import unittest

from course_evidence_grounding_v2 import suite
from egis_soc.course_evidence_grounding_v2 import (
    AMBIGUOUS, MISSING, PARTIAL, REFUTE, SUPPORT, TECHNICAL, UNKNOWN, UNRELATED,
    adjudicate, assess, split_claim, temporal_obligation,
)
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.operational_runtime import make_request


class GroundingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tuning = suite()[0]["tuning"]

    def check(self, key):
        return assess(self.tuning["egv2-" + key])

    def test_bound_functional_value_refutes_only_its_own_observation(self):
        self.assertEqual(self.check("quartz-claim-2").rules_verdict, C)
        unrelated = self.check("citrine-claim-3")
        self.assertEqual(unrelated.state, UNRELATED)
        self.assertEqual(adjudicate(unrelated, C, None), (I, UNRELATED))

    def test_no_field_is_not_false(self):
        absent = self.check("quartz-claim-3")
        self.assertEqual(absent.state, MISSING)
        self.assertEqual(adjudicate(absent, C, None), (I, MISSING))

    def test_conjunction_has_two_independent_obligations(self):
        incomplete = self.check("quartz-claim-4")
        self.assertEqual([o.state for o in incomplete.obligations], [SUPPORT, MISSING])
        self.assertEqual(adjudicate(incomplete, S, None)[0], I)
        supported = self.check("opal-claim-4")
        self.assertEqual([o.state for o in supported.obligations], [SUPPORT, SUPPORT])
        self.assertEqual(adjudicate(supported, C, None)[0], S)

    def test_roles_do_not_transfer(self):
        result = self.check("basalt-claim-2")
        self.assertEqual(result.state, REFUTE)
        self.assertEqual(result.obligations[0].fields, ("ParentImage",))
        self.assertFalse(result.operational_fact_eligible)

    def test_conclusion_always_follows_bound_time_not_storage_order(self):
        req = self.tuning["egv2-alloy-claim-2"]
        self.assertEqual(assess(req).rules_verdict, C)
        reverse = tuple(reversed(req.data.events))
        data = replace(req.data, events=reverse)
        request = make_request(data, "reverse", req.pair.claim, tuple(e["evidence_id"] for e in reverse))
        self.assertEqual(assess(request).state, REFUTE)

    def test_timestamp_equality_is_not_occurrence_simultaneity(self):
        self.assertEqual(self.check("iridium-claim-1").rules_verdict, S)
        self.assertEqual(self.check("iridium-claim-2").state, AMBIGUOUS)

    def test_empty_timestamp_is_distinct_from_complete_refutation(self):
        req = self.tuning["egv2-alloy-claim-1"]
        first, other = req.data.events
        events = [dict(first) | {"timestamp_utc": ""}, other]
        self.assertEqual(temporal_obligation(req.pair.claim.removesuffix("."), events).state, MISSING)

    def test_partial_and_unknown_are_not_technical_failure(self):
        req = self.tuning["egv2-slate-claim-3"]
        result = assess(req)
        self.assertEqual(result.state, PARTIAL)
        self.assertEqual(adjudicate(result, None, None), (I, TECHNICAL))
        self.assertEqual(adjudicate(result, S, None), (I, PARTIAL))

    def test_quoted_path_does_not_split_into_conjunction(self):
        self.assertEqual(split_claim('the file was "a and b.txt" and the system was idle'),
                         ('the file was "a and b.txt"', "the system was idle"))

    def test_scope_fails_before_inference(self):
        req = self.tuning["egv2-quartz-claim-1"]
        with self.assertRaises((PermissionError, ValueError)):
            assess(replace(req, pair=replace(req.pair, incident_id="different-incident")))

    def test_local_semantic_can_add_support_without_releasing_fact(self):
        result = self.check("ruby-claim-4")
        self.assertIsNotNone(result.local_input)
        self.assertEqual(result.rules_verdict, I)
        self.assertEqual(adjudicate(result, S, {S: .95, C: .01, I: .04})[0], S)
        self.assertFalse(result.operational_fact_eligible)

    def test_bound_semantic_mismatch_needs_the_matching_direction(self):
        result = self.check("alum-claim-2")
        self.assertEqual(result.local_direction, C)
        self.assertEqual(result.rules_verdict, I)
        self.assertEqual(adjudicate(result, S, {S: .01, C: .97, I: .02})[0], C)
        self.assertEqual(adjudicate(result, S, {S: .97, C: .01, I: .02})[0], I)
        self.assertFalse(result.operational_fact_eligible)

    def test_single_module_load_does_not_resolve_a_count_claim(self):
        req = self.tuning["egv2-chalk-claim-1"]
        changed = make_request(req.data, "repeated-load", "Planner.exe loaded library.dll twice.", req.citation_ids)
        result = assess(changed)
        self.assertEqual(result.rules_verdict, I)
        self.assertIsNone(result.local_input)

    def test_source_text_placeholders_do_not_bind(self):
        req = self.tuning["egv2-quartz-claim-1"]
        changed = make_request(req.data, "claimed-placeholder", "The observed protocol was @host.", req.citation_ids)
        result = assess(changed)
        self.assertEqual(result.state, UNKNOWN)
        self.assertIsNone(result.local_input)
        self.assertEqual(adjudicate(result, S, {S: .99, C: .005, I: .005})[0], I)
