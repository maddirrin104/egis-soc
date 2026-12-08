"""Regression checks for bound course claims and independent repair ranking."""
import unittest

from course_rq12_v1 import CourseRequest
from course_socbed_v1 import DATASET, LINEAGE, ROLE
from egis_soc.development_data import DevelopmentData
from egis_soc.development_v2 import NLIPair
from egis_soc.pds01.course_natural_observation_v2 import extend_proof
from egis_soc.pds01.course_natural_v1 import inventory, select_repairs, typed_proof
from egis_soc.pds01.semantic_rules_v6 import SYSMON, SemanticRules


class CourseNaturalTests(unittest.TestCase):
    def setUp(self):
        self.event = {"evidence_id": "one", "incident_id": "incident", "tenant_id": "tenant",
                      "source_ref": "fixture/1", "raw_sha256": "a" * 64, "host": "node",
                      "timestamp_utc": "2026-12-06T00:00:00+00:00", "event_id": 3,
                      "provider": SYSMON, "channel": "sysmon",
                      "event_data": {"Image": "agent.exe", "Protocol": "tcp", "Initiated": "false"}}
        self.rules = SemanticRules()

    def prove(self, claim, *events):
        rows = tuple(events) or (self.event,)
        data = DevelopmentData("incident", "tenant", ROLE, LINEAGE, DATASET, "a" * 64, rows)
        ids = tuple(event["evidence_id"] for event in rows)
        pair = NLIPair("case", "incident", "tenant", claim, ids)
        request = CourseRequest(data, pair, (), ids)
        return extend_proof(request, typed_proof(request, self.rules))

    def test_bound_value_and_bad_locator_have_different_labels(self):
        claim = 'Event 3 on host "node" recorded Protocol as "tcp" at 2026-12-06T00:00:00Z.'
        self.assertEqual(self.prove(claim).fact_keys, (("one", "Protocol", "tcp"),))
        self.assertEqual(self.prove(claim.replace("tcp", "udp")).label, "contradicted")
        self.assertEqual(self.prove(claim.replace("node", "other")).label, "insufficient")
        self.assertEqual(self.prove(claim.replace("00:00:00Z", "00:01:00Z")).label, "insufficient")
        self.assertEqual(self.prove(claim.replace("Protocol", "Priority").replace("tcp", "1")).label,
                         "insufficient")
        self.assertEqual(self.prove(claim[:-1] + " and proves compromise.").label, "insufficient")

    def test_initiation_is_not_process_execution_or_generic_direction(self):
        claim = "A TCP connection was initiated by agent.exe on host node at 2026-12-06T00:00:00Z."
        self.assertEqual(self.prove(claim).label, "contradicted")
        self.assertEqual(self.prove(claim.replace("agent.exe", "other.exe")).label, "insufficient")
        self.assertEqual(self.prove("Process agent.exe was started on host node.").label, "insufficient")

    def test_module_and_parent_are_not_substitutes(self):
        module = dict(self.event, event_id=7,
                      event_data={"Image": "agent.exe", "ImageLoaded": "library.dll"})
        claim = 'Event 7 on host node recorded ParentImage as "library.dll".'
        self.assertEqual(self.prove(claim, module).label, "insufficient")
        self.assertEqual(self.prove(claim.replace("ParentImage", "ImageLoaded"), module).label, "supported")

    def test_conflicting_witnesses_and_cross_host_clock_order_abstain(self):
        second = dict(self.event, evidence_id="two", host="other",
                      timestamp_utc="2026-12-06T00:01:00+00:00")
        self.assertEqual(self.prove("Record one occurred before record two.", self.event, second).label,
                         "insufficient")
        conflict = dict(second, host="node", event_data={"Protocol": "udp"})
        self.assertEqual(self.prove("Event 3 on host node recorded Protocol as tcp.",
                                    self.event, conflict).label, "insufficient")

    def test_ranker_prefers_alert_priority_and_new_category_without_reference(self):
        alert = dict(self.event, evidence_id="two", event_id=123, provider="Suricata",
                     event_data={"Priority": "1", "Protocol": "tcp", "SignatureId": "123"})
        candidates = inventory((self.event, alert))
        selected, _ = select_repairs(candidates, {("one", "Image", "agent.exe")})
        self.assertEqual(selected[0].key, ("two", "Priority", "1"))
        self.assertTrue(all(fact.incident_id == "incident" for fact in selected))
        with self.assertRaises(ValueError):
            select_repairs(candidates, (), budget=3)

    def test_alert_signature_revision_requires_the_right_channel_and_timestamp(self):
        alert = dict(self.event, provider="Suricata", channel="syslog", event_id=123,
                     event_data={"Protocol": "tcp", "SignatureId": "123", "SignatureRevision": "4"})
        claim = ("A Suricata event with SignatureId 123 and Revision 4 was recorded on host node "
                 "via syslog at 2026-12-06T00:00:00Z UTC.")
        self.assertEqual(self.prove(claim, alert).label, "supported")
        self.assertEqual(self.prove(claim.replace("Revision 4", "Revision 5"), alert).label, "contradicted")
        self.assertEqual(self.prove(claim, dict(alert, channel="application")).label, "insufficient")
        self.assertEqual(self.prove(claim.replace("00:00:00Z", "00:00:00+01:00"), alert).label,
                         "insufficient")

    def test_universal_claim_requires_the_entire_cited_set(self):
        missing = dict(self.event, evidence_id="two", event_data={"Image": "agent.exe"})
        opposed = dict(missing, event_data={"Protocol": "udp"})
        same = dict(self.event, evidence_id="two")
        claim = "All two cited records used the TCP protocol."
        self.assertEqual(self.prove(claim, self.event).label, "insufficient")
        self.assertEqual(self.prove(claim, self.event, missing).label, "insufficient")
        self.assertEqual(self.prove(claim, self.event, opposed).label, "contradicted")
        self.assertEqual(len(self.prove(claim, self.event, same).fact_keys), 2)


if __name__ == "__main__":
    unittest.main()
