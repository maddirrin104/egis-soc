"""Regressions for evidence sufficiency on new research-only paths."""
import unittest

from course_evidence_grounding_witness_pilot_v3 import cases_from_fixture
from egis_soc.course_evidence_grounding_obligations_v4 import analyse
from egis_soc.course_evidence_grounding_v2 import AMBIGUOUS, MISSING, REFUTE, SUPPORT, UNRELATED
from egis_soc.course_semantic_first_v1 import I
from egis_soc.operational_runtime import make_request


class ObligationChallengerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = cases_from_fixture()[0]

    def inspect(self, group, claim, **arms):
        case = self.cases[f"pilot3-{group}-claim-1"]
        result = analyse(make_request(case.data, "role-test", claim, case.citation_ids), **arms)
        self.assertFalse(result.operational_fact_eligible)
        return result

    def test_role_paraphrase_with_suffix_locator_and_polarity(self):
        loc = " on host probe-terrace at 2026-04-17T10:00:00Z."
        result = self.inspect("terrace", "UDP was the transport protocol" + loc)
        self.assertEqual(result.state, SUPPORT)
        self.assertEqual(result.obligations[0].fields, ("Protocol",))
        self.assertEqual(self.inspect("terrace", "not UDP was the transport protocol" + loc).state, REFUTE)
        disabled = self.inspect("terrace", "UDP was the transport protocol" + loc, roles=False)
        self.assertEqual(disabled.rules_verdict, I)

    def test_unrelated_locator_cannot_refute(self):
        result = self.inspect("terrace",
                              "TCP was the transport protocol on host probe-terrace at 2026-04-17T10:00:01Z.")
        self.assertEqual(result.state, UNRELATED)
        self.assertEqual(result.rules_verdict, I)

    def test_compound_refutation_cannot_mask_a_missing_obligation(self):
        result = self.inspect("terrace", "On host probe-terrace at 2026-04-17T10:00:00Z, "
                              "the transport was TCP and the sender port was 443.")
        self.assertEqual(result.state, MISSING)
        self.assertEqual(result.rules_verdict, I)
        self.assertIsNone(result.local_input)

    def test_temporal_directions_are_source_bound_and_ablatable(self):
        left = "The startup of binder.exe"
        right = "the launch of indexer.exe."
        self.assertEqual(self.inspect("brook", f"{left} occurred before {right}").state, SUPPORT)
        self.assertEqual(self.inspect("brook", f"{left} was observed after {right}").state, REFUTE)
        self.assertEqual(self.inspect("brook", f"{left} occurred before {right}", temporal=False).rules_verdict, I)
        self.assertEqual(self.inspect("brook",
                                      f"{left} occurred before the launch of binder.exe.").state, AMBIGUOUS)
        self.assertEqual(self.inspect("brook", f"The startup of editor.exe occurred before {right}").state, MISSING)
