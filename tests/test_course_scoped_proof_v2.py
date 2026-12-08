"""Independent authored software probes; never training rows or empirical references."""
from dataclasses import replace
import unittest

from egis_soc.course_final_rq1_verifier_v1 import DecisionPolicy
from egis_soc.course_scoped_proof_v2 import analyze, decide
from egis_soc.operational_runtime import make_request, smoke_data
from egis_soc.pds01.semantic_rules_v6 import SYSMON

GUID = "{77aad024-a9f0-4b0e-a9fd-55820aaf417d}"
ZERO = "{00000000-0000-0000-0000-000000000000}"
T0 = "2026-07-01T00:00:00.000000100Z"
T1 = "2026-06-30T19:00:00.000000101-05:00"


class ScopedProofTests(unittest.TestCase):
    def setUp(self):
        self.base = smoke_data()
        self.first = dict(self.base.events[0]) | {
            "timestamp_utc": T0, "provider": SYSMON, "event_id": 1, "channel": "Operational",
            "event_data": {"Image": r"C:\tools\runner.exe", "ParentImage": "main.exe",
                           "ProcessGuid": GUID},
        }
        self.second = self.first | {"timestamp_utc": T1, "source_ref": "synthetic://graph/second",
                                    "evidence_id": "fixture-second"}
        self.policy = DecisionPolicy(.60, .15, "fixture")

    def analyze(self, claim, *events):
        data = replace(self.base, events=events)
        return analyze(make_request(data, "software-probe", claim, [event["evidence_id"] for event in events]))

    def test_word_set_match_is_not_a_proof_or_fallback_permission(self):
        claim = rf"The process image recorded on NODE7 at {T0} was C:\runner.exe\tools."
        finding = self.analyze(claim, self.first)
        out = decide(finding, {"scores": {"supported": .96, "contradicted": .02, "insufficient": .02},
                               "model_called": True}, self.policy)
        self.assertEqual(out["arms"], {"V2": "supported", "V3": "contradicted",
                                       "proof-first-rules": "contradicted", "strong-rules": "contradicted",
                                       "legacy-source-gate": "supported", "anchor-without-model": "contradicted"})
        self.assertIsNotNone(out["disagreement"])
        self.assertFalse(out["operational_fact_eligible"])

    def test_role_binding_active_passive_and_explicit_owner(self):
        variants = [
            f'Telemetry recorded the parent process image as main.exe on "NODE7" at {T0}.',
            f"The parent process image was recorded as main.exe at {T0} on NODE7.",
            f"ON NODE7 AT {T0},  THE PARENT PROCESS IMAGE WAS MAIN.EXE.",
        ]
        for claim in variants:
            with self.subTest(claim=claim):
                finding = self.analyze(claim, self.first)
                self.assertEqual(finding.analysis.proof.label, "supported")
                self.assertEqual(finding.proposition.attribute, "ParentImage")
                self.assertEqual(finding.graph.nodes[0].source_ref, self.first["source_ref"])
        swapped = variants[0].replace("main.exe", "runner.exe")
        self.assertEqual(self.analyze(swapped, self.first).analysis.proof.label, "contradicted")
        self.assertEqual(self.analyze(swapped, self.first | {"event_data": {}}).analysis.proof.label,
                         "insufficient")

    def test_full_path_cannot_be_refuted_from_basename_only(self):
        evidence = self.first | {"event_data": {"Image": "runner.exe"}}
        claim = rf"On NODE7 at {T0}, the process image was C:\tools\runner.exe."
        self.assertEqual(self.analyze(claim, evidence).analysis.proof.label, "insufficient")

    def test_explicit_negation_needs_a_functional_observed_value(self):
        claim = f"On NODE7 at {T0}, the parent process image was not {{}}."
        for asserted, label in (("main.exe", "contradicted"), ("other.exe", "supported")):
            result = self.analyze(claim.format(asserted), self.first).analysis
            self.assertEqual(result.proof.label, label)
            self.assertFalse(result.operational_fact_eligible)
            self.assertFalse(result.proof.fact_keys)
        missing = self.first | {"event_data": {}}
        self.assertEqual(self.analyze(claim.format("other.exe"), missing).analysis.proof.label, "insufficient")

    def test_temporal_computes_from_bound_event_clocks_and_can_refute(self):
        claim = "On NODE7, the first cited observation preceded the second cited observation."
        self.assertEqual(self.analyze(claim, self.first, self.second).analysis.proof.label, "supported")
        finding = self.analyze(claim, self.second, self.first)
        self.assertEqual(finding.analysis.proof.label, "contradicted")
        self.assertEqual(finding.analysis.relations[-2:], (self.second["evidence_id"], self.first["evidence_id"]))
        foreign_clock = self.second | {"channel": "other"}
        self.assertEqual(self.analyze(claim, self.first, foreign_clock).analysis.proof.label, "insufficient")
        duplicate = self.second | {"source_ref": self.first["source_ref"]}
        self.assertEqual(self.analyze(claim, self.first, duplicate).analysis.proof.reason,
                         "TEMPORAL_EVENT_IDENTITY_NOT_UNIQUE")

    def test_existing_named_record_clock_proof_is_not_lost_to_ordinal_parser(self):
        claim = f"Record {self.first['evidence_id']} occurred before record {self.second['evidence_id']}."
        for ordered in ((self.first, self.second), (self.second, self.first)):
            self.assertEqual(self.analyze(claim, *ordered).analysis.proof.label, "supported")

    def test_false_identity_join_abstains_but_valid_guid_proof_is_retained(self):
        claim = "The process referenced by both cited records has image runner.exe."
        self.assertEqual(self.analyze(claim, self.first, self.second).analysis.proof.label, "supported")
        zero = [event | {"event_data": dict(event["event_data"]) | {"ProcessGuid": ZERO}}
                for event in (self.first, self.second)]
        self.assertEqual(self.analyze(claim, *zero).analysis.proof.reason,
                         "PROCESS_JOIN_REQUIRES_NONZERO_SHARED_IDENTITY")
        other_image = self.second | {"event_data": {"ProcessGuid": GUID, "Image": "other.exe"}}
        self.assertEqual(self.analyze(claim, self.first, other_image).analysis.proof.reason,
                         "JOINED_PROCESS_ATTRIBUTE_CONFLICT")
        basename = self.first | {"event_data": {"ProcessGuid": GUID, "Image": "runner.exe"}}
        alternate = self.second | {"evidence_id": "third", "source_ref": "synthetic://graph/third",
                                   "event_data": {"ProcessGuid": GUID, "Image": r"C:\other\runner.exe"}}
        self.assertEqual(self.analyze(claim, basename, self.second, alternate).analysis.proof.reason,
                         "JOINED_PROCESS_ATTRIBUTE_CONFLICT")

    def test_same_slot_ambiguity_rejected_regardless_of_citation_order(self):
        second = self.second | {"timestamp_utc": T0}
        claim = f"On NODE7 at {T0}, the parent process image was main.exe."
        for ordered in ((self.first, second), (second, self.first)):
            self.assertEqual(self.analyze(claim, *ordered).analysis.proof.reason, "RECORD_OR_OWNER_NOT_UNIQUE")

    def test_incomplete_or_speculative_assertion_is_not_promoted(self):
        for prefix in ("Possibly", "Not", "We infer that"):
            claim = f"{prefix} the process image on NODE7 at {T0} was runner.exe."
            self.assertEqual(self.analyze(claim, self.first).analysis.proof.label, "insufficient")

    def test_existing_canonical_operational_projection_is_preserved(self):
        claim = f'Event 1 on host "NODE7" recorded Image as "main.exe" at {T0}.'
        event = self.first | {"event_data": {"Image": "main.exe"}}
        finding = self.analyze(claim, event)
        self.assertTrue(finding.analysis.operational_fact_eligible)
        self.assertEqual(finding.analysis.proof.evidence_ids, (event["evidence_id"],))

    def test_foreign_tenant_is_rejected_before_proof(self):
        foreign = self.first | {"tenant_id": "another-tenant"}
        with self.assertRaises((PermissionError, ValueError)):
            self.analyze(f"On NODE7 at {T0}, the parent process image was main.exe.", foreign)

    def test_semantic_direction_needs_observed_slot_and_stays_review_only(self):
        claim = f"Telemetry identifies the parent process image as {{}} on NODE7 at {T0}."
        for value, expected in (("main.exe", "supported"), ("runner.exe", "contradicted")):
            with self.subTest(expected=expected):
                finding = self.analyze(claim.format(value), self.first)
                scores = dict.fromkeys(("supported", "contradicted", "insufficient"), .02)
                scores[expected] = .96
                semantic = {"scores": scores, "model_called": True}
                out = decide(finding, semantic, self.policy)
                self.assertEqual(out["arms"]["V3"], expected)
                self.assertEqual(out["arms"]["strong-rules"], "insufficient")
                self.assertEqual(out["semantic_witness"]["evidence_ids"], (self.first["evidence_id"],))
                self.assertFalse(out["operational_fact_eligible"])
                missing = self.first | {"event_data": {}}
                out = decide(self.analyze(claim.format(value), missing), semantic, self.policy)
                self.assertEqual(out["arms"]["V3"], "insufficient")

