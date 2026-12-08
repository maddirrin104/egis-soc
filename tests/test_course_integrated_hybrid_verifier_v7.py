"""Atomic observation recovery without changing the V6 proof boundary."""
from dataclasses import replace
import unittest

from egis_soc.course_integrated_hybrid_verifier_v6 import adjudicate, plan
from egis_soc.course_integrated_hybrid_verifier_v7 import OBSERVED, observation_plan
from egis_soc.course_semantic_first_v1 import I, S
from test_course_integrated_hybrid_verifier_v6 import PROCESS, START, make_case


class AtomicObservationTests(unittest.TestCase):
    def test_supported_observations_bind_the_exact_typed_fields(self):
        connection = ("connect", {"SourceIp": "192.0.2.20", "DestinationIp": "192.0.2.21"}, START, None)
        load = ("load", {"Image": "leaf.exe", "ImageLoaded": "branch.dll"}, START, None)
        cases = (
            ("Leaf.exe got under way.", PROCESS, {"Image": "leaf.exe"}),
            ("An execution of leaf.exe began.", PROCESS, {"Image": "leaf.exe"}),
            ("A connection to 192.0.2.21 was recorded.", connection, {"DestinationIp": "192.0.2.21"}),
            ("The process leaf.exe brought branch.dll into memory.", load, load[1]),
        )
        for text, record, required in cases:
            with self.subTest(text=text):
                request = make_case(text, (record,))
                baseline = plan(request)
                result = observation_plan(request)
                self.assertEqual(baseline.rules_verdict, I)
                self.assertEqual(result.rules_verdict, S)
                proof, = result.obligations
                witness, = proof.supporting_witnesses
                self.assertEqual(proof.reason, OBSERVED)
                self.assertEqual(dict(witness.source_spans), required)
                self.assertEqual(witness.evidence_id, "fixture-event-0")
                self.assertEqual(result.operational_fact_eligible, baseline.operational_fact_eligible)
                self.assertIsNone(result.local_input)
                self.assertTrue(adjudicate(result, None, None).review_required)

    def test_does_not_substitute_a_role_or_join_records(self):
        connection = ("connect", {"SourceIp": "192.0.2.21"}, START, None)
        loader = ("load", {"Image": "leaf.exe", "ImageLoaded": "other.dll"}, START, None)
        module = ("load", {"Image": "other.exe", "ImageLoaded": "branch.dll"}, START, None)
        cases = (
            ("A connection to 192.0.2.21 was observed.", (connection,)),
            ("The process leaf.exe loaded branch.dll.", (loader, module)),
            ("Shell.exe got under way.", (PROCESS,)),
            ("Leaf.exe got under way.", (PROCESS, PROCESS)),
            ("Leaf.exe got under way.", ((*PROCESS[:3], "Other"),)),
            ("Leaf.exe got under way because of the incident.", (PROCESS,)),
            ("Leaf.exe got under way and branch.dll was loaded.", (PROCESS, loader)),
            ('"C:\\different\\leaf.exe" got under way.', (PROCESS,)),
        )
        for text, records in cases:
            with self.subTest(text=text):
                request = make_case(text, records)
                self.assertEqual(observation_plan(request).rules_verdict, I)

    def test_cited_scope_is_unchanged(self):
        unrelated = ("create", {"Image": "other.exe"}, START, None)
        request = make_case("Leaf.exe got under way.", (PROCESS, unrelated), cited=("fixture-event-1",))
        self.assertEqual(observation_plan(request).rules_verdict, I)
        with self.assertRaises((ValueError, PermissionError)):
            observation_plan(replace(request, pair=replace(request.pair, tenant_id="foreign-tenant")))
