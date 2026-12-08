"""Regression checks for temporal binding without prospective inputs."""
from dataclasses import replace
import unittest

from course_temporal_development import population
from course_verifier_recovery_v8_development import compile_views
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.course_temporal_composition import prove, representation, window
from egis_soc.operational_runtime import make_request


class TemporalCompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests, _, _ = population("optimization")
        cls.plans, _ = compile_views(cls.requests)

    def proof(self, case):
        key = "temporal-c1-" + case
        return prove(self.requests[key], self.plans[key].baseline)

    def test_active_passive_and_negated_order(self):
        for family in ("wetland", "boardwalk", "shelf", "stair", "atrium", "shore"):
            with self.subTest(family=family):
                self.assertEqual(self.proof(family + "-1").label, S)
                self.assertEqual(self.proof(family + "-2").label, C)
                self.assertEqual(len(set(self.proof(family + "-1").witnesses)), 2)

    def test_incomplete_clock_scope_and_compound_stay_insufficient(self):
        for case, reason in (("wetland-3", "MISSING_OPERAND"),
                             ("shelf-3", "AMBIGUOUS_OPERAND"),
                             ("stair-3", "NONCOMPARABLE_CLOCK_OR_IDENTITY"),
                             ("atrium-3", "UNBOUND_COMPOUND_WITNESS"),
                             ("shore-3", "INDETERMINATE_CLOCK_PRECISION")):
            with self.subTest(case=case):
                result = self.proof(case)
                self.assertEqual((result.label, result.reason, result.witnesses), (I, reason, ()))
        self.assertIsNone(self.proof("boardwalk-3"))

    def test_evidence_list_order_does_not_affect_time(self):
        key = "temporal-c1-wetland-1"
        original = self.requests[key]
        reversed_request = make_request(original.data, key, original.pair.claim,
                                        tuple(reversed(original.citation_ids)))
        self.assertEqual(self.proof("wetland-1"), prove(reversed_request, self.plans[key].baseline))

    def test_precision_is_source_resolution_and_nanoseconds_are_distinct(self):
        self.assertEqual(window("2026-03-15T13:20:05+00:00")[1], 10**9)
        first, q = window("2026-03-15T13:20:05.000000001+00:00")
        second, _ = window("2026-03-15T13:20:05.000000003+00:00")
        self.assertEqual((q, second - first), (1, 2))

    def test_shared_clock_does_not_silently_override_local_locator(self):
        with self.assertRaisesRegex(ValueError, "conflicting_locator"):
            representation("on host alpha at 2026-03-15T13:20:05Z, "
                           "the launch of x.exe on host alpha at 2026-03-15T13:20:06Z "
                           "was before the launch of y.exe")

    def test_legacy_unlocated_and_explicit_shared_scope_use_separate_routes(self):
        requests, _, _ = population("optimization", cycle=2)
        plans, _ = compile_views(requests)
        for suffix, expected in (("garden-bed-1", S), ("garden-bed-2", C),
                                 ("stonework-1", S), ("stonework-2", C)):
            key = "temporal-c2-" + suffix
            self.assertIsNone(prove(requests[key], plans[key].baseline))
            self.assertEqual(plans[key].baseline.rules_verdict, expected)
        for suffix, expected in (("snowmelt-1", S), ("snowmelt-2", C)):
            key = "temporal-c2-" + suffix
            self.assertEqual(prove(requests[key], plans[key].baseline).label, expected)

    def test_foreign_request_is_rejected(self):
        key = "temporal-c1-wetland-1"
        request = self.requests[key]
        for field in ("tenant_id", "incident_id"):
            with self.subTest(field=field), self.assertRaises((PermissionError, ValueError)):
                invalid = replace(request, pair=replace(request.pair, **{field: "foreign"}))
                prove(invalid, self.plans[key].baseline)
