"""Boundary regressions for V8, using only source-backed authored fixtures."""
from dataclasses import replace
import unittest

from course_verifier_recovery_v8_development import authored
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.course_verifier_recovery_v8 import decide, make_plan


SUPPORT = {S: .96, C: .02, I: .02}
REFUTE = {S: .02, C: .96, I: .02}


class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests, cls.refs = authored()

    def test_new_alignment_resolves_assertion_not_fact_direction(self):
        for family, expected in (
            ("flow-amber-active", S), ("flow-amber-passive", C),
            ("address-azure-role-swap", C), ("process-cedar-negation-refutes", C),
        ):
            with self.subTest(family=family):
                item = make_plan(self.requests[f"recovery-{family}"])
                self.assertEqual(item.status, "BOUND_AWAITING_ALIGNMENT")
                self.assertEqual(item.baseline.rules_verdict, I)
                self.assertEqual(len(item.alignment_pairs), 1)
                self.assertEqual(decide(item, SUPPORT, SUPPORT, None, [SUPPORT]).label, expected)
                self.assertEqual(decide(item, SUPPORT, SUPPORT, None, [REFUTE]).label, I)
                technical = decide(item, SUPPORT, SUPPORT, None, [None])
                self.assertEqual(technical.label, I)
                self.assertTrue(technical.technical_failure)

    def test_compound_requires_single_complete_same_record(self):
        for key, expected in (("flow-amber-compound", S), ("flow-amber-compound-refutation", C)):
            item = make_plan(self.requests[f"recovery-{key}"])
            self.assertEqual(len(item.atoms), 2)
            self.assertEqual(len({a.evidence_id for a in item.atoms}), 1)
            self.assertEqual(len(item.alignment_pairs), 1)
            self.assertEqual(decide(item, SUPPORT, SUPPORT, None, [SUPPORT]).label, expected)
        for family in ("flow-amber-uncovered-conjunct", "compound-coral-split-records",
                       "compound-coral-order-invariance", "alert-citrine-unobserved-event-class"):
            with self.subTest(family=family):
                item = make_plan(self.requests[f"recovery-{family}"])
                self.assertFalse(item.atoms)
                self.assertEqual(decide(item, SUPPORT, SUPPORT, None, ()).label, I)

    def test_missing_foreign_conflicting_and_unobserved_never_get_an_alignment(self):
        for family in ("ambiguous-silver-conflicting-records", "ambiguous-silver-conflicting-order",
                       "module-topaz-unsupported-outcome", "authentication-orchid-missing-field",
                       "authentication-orchid-extra-qualifier", "address-azure-wrong-locator",
                       "process-cedar-modality", "time-saffron-missing-clock"):
            with self.subTest(family=family):
                item = make_plan(self.requests[f"recovery-{family}"])
                self.assertFalse(item.alignment_pairs)
                self.assertEqual(decide(item, SUPPORT, SUPPORT, None, ()).label, I)
        request = self.requests["recovery-flow-amber-active"]
        for change in ({"incident_id": "wrong-incident"}, {"tenant_id": "wrong-tenant"}):
            with self.assertRaises((ValueError, PermissionError)):
                make_plan(replace(request, pair=replace(request.pair, **change)))

    def test_preserves_complete_deterministic_proofs(self):
        for case in ("module-topaz-neutral-exact", "time-saffron-positive-clock", "time-saffron-explicit-clock-refute"):
            key = f"recovery-{case}"
            item = make_plan(self.requests[key])
            self.assertEqual(item.status, "BASELINE")
            self.assertEqual(decide(item, REFUTE, REFUTE, None, ()).label, self.refs[key]["label"])
