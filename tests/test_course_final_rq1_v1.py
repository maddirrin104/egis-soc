"""Proof invariants; no fixture in any empirical population."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from egis_soc.course_final_rq1_model_v1 import CONTRACT, LinearHead, validate_backend
from egis_soc.course_final_rq1_verifier_v1 import DecisionPolicy, analyze, clock, decide, relation_premise
from egis_soc.operational_runtime import make_request, smoke_data
from egis_soc.pds01.semantic_rules_v6 import SYSMON


class ProofFirstTests(unittest.TestCase):
    def setUp(self):
        self.base = smoke_data()
        self.event = {**self.base.events[0], "provider": SYSMON, "event_id": 3, "channel": "Operational",
                      "timestamp_utc": "2026-02-10T01:03:00.000000100+00:00",
                      "event_data": {"Image": "worker.exe", "Protocol": "tcp", "Initiated": "true"}}
        self.host = self.event["host"]

    def request(self, claim, events=None):
        events = (self.event,) if events is None else events
        return make_request(replace(self.base, events=events), "claim", claim, [e["evidence_id"] for e in events])

    def outcome(self, request, label="supported", certainty=.96):
        scores = dict.fromkeys(("supported", "contradicted", "insufficient"), (1 - certainty) / 2)
        scores[label] = certainty
        return decide(analyze(request), {"scores": scores, "model_called": True}, DecisionPolicy(.7, .15, "fixture"))

    def test_complete_proof_cannot_be_vetoed_and_operational_allowlist_preserved(self):
        claim = f'Event 3 on host "{self.host}" recorded Protocol as "tcp" at {self.event["timestamp_utc"]}.'
        row = self.outcome(self.request(claim), "contradicted")
        self.assertEqual(row["arms"]["V3"], "supported")
        self.assertTrue(row["operational_fact_eligible"])
        self.assertFalse(row["automatically_confirmed"])
        self.assertIsNotNone(row["disagreement"])

    def test_complete_refutation_cannot_be_vetoed(self):
        claim = f"On {self.host} at {self.event['timestamp_utc']}, telemetry logged a UDP connection."
        row = self.outcome(self.request(claim))
        self.assertEqual(row["arms"]["V3"], "contradicted")
        self.assertFalse(row["operational_fact_eligible"])

    def test_semantic_review_only_confidence_and_missing_evidence(self):
        claim = f"Telemetry observed a TCP connection on {self.host} at {self.event['timestamp_utc']}."
        # A permitted natural ordering not covered by the complete frame parser.
        claim = claim.replace("Telemetry observed a TCP connection", "Telemetry recorded connection protocol TCP")
        request = self.request(claim)
        row = self.outcome(request)
        self.assertEqual(row["origin"], "semantic_hypothesis")
        self.assertFalse(row["operational_fact_eligible"])
        self.assertEqual(self.outcome(request, certainty=.6)["arms"]["V3"], "insufficient")
        missing = self.event | {"event_data": {}}
        self.assertEqual(self.outcome(self.request(claim, (missing,)))["arms"]["V3"], "insufficient")
        self.assertEqual(self.outcome(self.request(claim.replace("TCP", "TCP and compromise")))["arms"]["V3"],
                         "insufficient")

    def test_temporal_timezone_precision_equal_between_reverse(self):
        later = self.event | {"evidence_id": "later", "timestamp_utc": "2026-02-09T20:03:00.000000101-05:00"}
        last = self.event | {"evidence_id": "last", "timestamp_utc": "2026-02-10T01:03:00.000000102Z"}
        first = f"The first cited record on {self.host} was recorded earlier than the second cited record."
        self.assertEqual(self.outcome(self.request(first, (self.event, later)))["arms"]["V3"], "supported")
        self.assertEqual(self.outcome(self.request(first, (later, self.event)))["arms"]["V3"], "contradicted")
        equivalent = later | {"timestamp_utc": "2026-02-09T20:03:00.000000100-05:00"}
        equal = first.replace("earlier than", "at the same timestamp as")
        self.assertEqual(self.outcome(self.request(equal, (self.event, equivalent)))["arms"]["V3"], "supported")
        between = "The second record occurred between the first record and the third record."
        self.assertEqual(self.outcome(self.request(between, (self.event, later, last)))["arms"]["V3"], "supported")
        self.assertEqual(clock(later["timestamp_utc"]) - clock(self.event["timestamp_utc"]), 1)
        self.assertIn("before record 2", relation_premise(self.request(first, (self.event, later))))
        foreign_clock = later | {"channel": "different"}
        self.assertEqual(self.outcome(self.request(first, (self.event, foreign_clock)))["arms"]["V3"], "insufficient")

    def test_missing_event_clock_does_not_borrow_process_start(self):
        e = self.event | {"timestamp_utc": "", "event_data": {"UtcTime": "2026-02-10T01:04:00Z"}}
        other = self.event | {"evidence_id": "other"}
        claim = "The first record occurred before the second record."
        from egis_soc.course_final_rq1_verifier_v1 import temporal
        proof, _ = temporal(claim.removesuffix(".").casefold(), (e, other))
        self.assertEqual(proof.label, "insufficient")

    def test_parent_and_module_never_inherit_actor_value(self):
        ts = self.event["timestamp_utc"]
        proc = self.event | {"event_id": 1, "event_data": {"Image": "worker.exe", "ParentImage": "parent.exe"}}
        module = self.event | {"event_id": 7, "event_data": {"Image": "worker.exe", "ImageLoaded": "module.dll"}}
        parent = f"The parent program at {ts} on {self.host} was worker.exe."
        loaded = f"The loaded module at {ts} on {self.host} was worker.exe."
        self.assertEqual(self.outcome(self.request(parent, (proc,)))["arms"]["V3"], "contradicted")
        self.assertEqual(self.outcome(self.request(loaded, (module,)))["arms"]["V3"], "contradicted")
        self.assertEqual(self.outcome(self.request(parent, (module,)))["arms"]["V3"], "insufficient")

    def test_join_requires_shared_process_id_and_no_conflicting_observations(self):
        guid = "{9a2b201c-1b24-4672-b387-68bd38cc258c}"
        left = self.event | {"event_data": {"ProcessGuid": guid, "Image": "worker.exe"}}
        right = self.event | {"evidence_id": "right", "event_id": 7, "event_data": {"ProcessGuid": guid}}
        claim = f"The process recorded by both cited records on {self.host} has image worker.exe."
        self.assertEqual(self.outcome(self.request(claim, (left, right)))["arms"]["V3"], "supported")
        other = right | {"event_data": {"Image": "worker.exe"}}
        self.assertEqual(self.outcome(self.request(claim, (left, other)))["arms"]["V3"], "insufficient")
        conflict = right | {"event_data": {"ProcessGuid": guid, "Image": "other.exe"}}
        self.assertEqual(self.outcome(self.request(claim, (left, conflict)))["arms"]["V3"], "insufficient")

    def test_invalid_citations_and_scope_fail_before_semantic_scoring(self):
        request = self.request("A claim.")
        for bad in (replace(request, citation_ids=("foreign",)), replace(request, citation_ids=())):
            with self.assertRaises(PermissionError):
                analyze(bad)
        for field in ("tenant_id", "incident_id"):
            with self.assertRaises(ValueError):
                replace(request, pair=replace(request.pair, **{field: "foreign"}))

    def test_partial_conjunction_cannot_be_upgraded_by_semantic_score(self):
        claim = (f"On {self.host} at {self.event['timestamp_utc']}, telemetry logged a TCP "
                 "connection and confirmed a compromise.")
        row = self.outcome(self.request(claim))
        self.assertEqual(row["arms"]["V3"], "insufficient")
        self.assertFalse(row["semantic_eligible"])

    def test_explicit_three_operand_sequence_is_not_citation_order_assumption(self):
        later = self.event | {"evidence_id": "later", "timestamp_utc": "2026-02-10T01:03:01Z"}
        last = self.event | {"evidence_id": "last", "timestamp_utc": "2026-02-10T01:03:02Z"}
        text = "The cited events were logged in order second, then first, then third."
        self.assertEqual(self.outcome(self.request(text, (later, self.event, last)))["arms"]["V3"], "supported")
        self.assertEqual(self.outcome(self.request(text, (self.event, later, last)))["arms"]["V3"], "contradicted")

    def test_wrong_model_revision_is_rejected(self):
        backend = SimpleNamespace(spec=SimpleNamespace(model_id="tasksource/ModernBERT-base-nli",
                                                        revision="wrong", context_cap=2048))
        with self.assertRaisesRegex(ValueError, "encoder_identity_mismatch"):
            validate_backend(backend)

    def test_development_pretrained_arm_does_not_need_a_selected_backend(self):
        from course_final_rq1_experiment_v1 import CandidateModel

        candidate = object.__new__(CandidateModel)
        candidate.config = {}
        candidate.heads = {}
        candidate.scorer = Mock()
        candidate.scorer.scores.return_value = iter([{"scores": {"supported": .7, "contradicted": .1,
                                                                  "insufficient": .2}, "model_called": True}])
        forecast = candidate.logits({"one": self.request("A claim.")}, all_heads=True)
        self.assertTrue(forecast["pretrained"]["one"]["model_called"])
        candidate.scorer.scores.assert_called_once()

    def test_malformed_scores_and_feature_contract_are_technical_errors(self):
        fields = {"scores": {"supported": 1.}, "model_called": True}
        with self.assertRaises(ValueError):
            decide(analyze(self.request("A claim.")), fields, DecisionPolicy(.7, .15, "fixture"))
        import numpy as np
        with TemporaryDirectory() as directory:
            path = Path(directory) / "head.npz"
            np.savez(path, contract=CONTRACT, features="paired")
            with self.assertRaisesRegex(ValueError, "feature_contract_mismatch"):
                LinearHead.load(path, "cls")
