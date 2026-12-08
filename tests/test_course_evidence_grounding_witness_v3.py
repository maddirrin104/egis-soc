
"""Development-only regressions for the wider locatable witness challenger."""
import unittest

from course_evidence_grounding_witness_pilot_v3 import cases_from_fixture
from egis_soc.course_evidence_grounding_v2 import MISSING, UNRELATED
from egis_soc.course_evidence_grounding_witness_v3 import analyse, decide
from egis_soc.course_semantic_first_v1 import C, I, S
from egis_soc.operational_runtime import make_request


class GroundingWitnessPilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = cases_from_fixture()[0]

    def review(self, key):
        return analyse(self.cases["pilot3-" + key])

    def test_explicit_location_opens_research_not_release(self):
        result = self.review("terrace-claim-1")
        self.assertEqual(result.obligations[0].reason, "SOURCE_EVENT_LOCATOR_NEEDS_RELATION_ALIGNMENT")
        self.assertEqual(decide(result, I, {S: .96, C: .02, I: .02})[0], S)
        self.assertFalse(result.operational_fact_eligible)

    def test_other_host_or_clock_never_supplies_local_alignment(self):
        case = self.cases["pilot3-terrace-claim-1"]
        for text in (case.pair.claim.replace("probe-terrace", "different-sensor"),
                     case.pair.claim.replace("10:00:00", "09:52:00")):
            other = make_request(case.data, "other", text, case.citation_ids)
            result = analyse(other)
            self.assertEqual(result.state, UNRELATED)
            self.assertIsNone(result.local_input)

    def test_typed_absence_is_not_a_negative_observation(self):
        result = self.review("glade-claim-3")
        self.assertEqual(result.state, MISSING)
        self.assertEqual(decide(result, C, {S: .02, C: .96, I: .02})[0], I)

    def test_named_noun_operand_relation_can_refute(self):
        self.assertEqual(self.review("tundra-claim-2").rules_verdict, C)
        self.assertEqual(self.review("tundra-claim-1").rules_verdict, S)
        self.assertEqual(self.review("tundra-claim-3").rules_verdict, I)
