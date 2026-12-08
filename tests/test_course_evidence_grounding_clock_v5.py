"""Clock admissibility must not depend on citation order or a shared name."""
import unittest

from course_evidence_grounding_witness_pilot_v3 import cases_from_fixture
from egis_soc.course_evidence_grounding_clock_v5 import analyse, clock_witness
from egis_soc.course_evidence_grounding_v2 import AMBIGUOUS, REFUTE, SUPPORT, UNRELATED
from egis_soc.operational_runtime import make_request
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events


class LocatedClockWitnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = cases_from_fixture()[0]["pilot3-brook-claim-1"]
        cls.left = 'event 1 on host "probe-brook" at 2026-04-17T10:00:03Z'
        cls.right = 'event 1 on host "probe-brook" at 2026-04-17T10:00:18Z'

    def test_located_reversal_and_citation_permutation(self):
        ids = tuple(reversed(self.case.citation_ids))
        for direction, wanted in (("earlier", SUPPORT), ("later", REFUTE)):
            request = make_request(self.case.data, "clock-test",
                                   f"The {self.left} was logged {direction} than the {self.right}.", ids)
            result = analyse(request)
            self.assertEqual(result.state, wanted)
            self.assertFalse(result.operational_fact_eligible)

    def test_absent_operand_is_not_refutation(self):
        request = make_request(self.case.data, "clock-test",
                               f"The {self.left} was logged later than the {self.right}.",
                               self.case.citation_ids[:1])
        self.assertEqual(analyse(request).state, UNRELATED)

    def test_cross_clock_and_identical_record_are_not_orderable(self):
        events = checked_events(self.case)
        self.assertEqual(clock_witness(f"{self.left} was logged earlier than {self.right}",
                                      (dict(events[0], channel="other"), events[1])).state, AMBIGUOUS)
        self.assertEqual(clock_witness(f"{self.left} was logged earlier than {self.left}", events).state, AMBIGUOUS)
