"""Authored synthetic D-035 candidate cases; no private PDS-01 judgments."""

import json
import unittest

from egis_soc.development.contract import VerifierInput
from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.development_data import DevelopmentData
from egis_soc.development_v2 import DevelopmentV2, NLIPair
from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256
from egis_soc.pds01.structured_candidate import (
    CandidateFieldRules, CandidateVerbalizedV2, FieldProposition,
    parse_model_output, prompt_events, verbalize_event,
)


class FixedNLI:
    def __init__(self):
        self.premises = []

    def score(self, premise, hypothesis):
        self.premises.append(premise)
        return (0.0, 4.0, 0.0), False


def event(evidence_id="EV-1", *, field="Image", value="synthetic.exe",
          host="NODE7", minute=1):
    return {
        "evidence_id": evidence_id, "incident_id": "SYN-TRAIN-1",
        "tenant_id": "SYN-TENANT", "source_ref": f"synthetic:{evidence_id}",
        "timestamp_utc": f"2026-02-01T00:{minute:02d}:00+00:00",
        "provider": "SyntheticProvider", "channel": "SyntheticChannel",
        "event_id": 1, "event_record_id": evidence_id, "host": host,
        "event_data": {field: value},
    }


def request(proposition, events, *, citation_ids=None):
    data = DevelopmentData("SYN-TRAIN-1", "SYN-TENANT", "train", "SYNTHETIC",
                           "synthetic", None, tuple(events))
    pair = NLIPair("SYN-PAIR", data.incident_id, data.tenant_id,
                   proposition.text, proposition.evidence_ids)
    return VerifierInput.from_synthetic_data(
        data, pair, citation_ids=proposition.evidence_ids
        if citation_ids is None else citation_ids)


class StructuredCandidateTests(unittest.TestCase):
    def test_structured_json_scope_and_atomic_shape(self):
        row = {"field": "Image", "value": "synthetic.exe", "host": "NODE7",
               "event_code": 1, "time_utc": None, "evidence_ids": ["EV-1"],
               "claim_type": "observed_field"}
        claims, uncertain = parse_model_output(
            json.dumps({"claims": [row], "uncertainties": []}), ("EV-1",))
        self.assertEqual(len(claims), 1)
        self.assertEqual(uncertain, ())
        self.assertNotIn("00:01", claims[0].text)  # No invented time in claim.
        with self.assertRaisesRegex(ValueError, "outside_retrieved_scope"):
            parse_model_output(json.dumps({
                "claims": [row | {"evidence_ids": ["EV-FOREIGN"]}],
                "uncertainties": []}), ("EV-1",))
        with self.assertRaises(ValueError):
            parse_model_output(json.dumps({"claims": [row | {
                "claim_type": "compromise"}], "uncertainties": []}), ("EV-1",))
        self.assertEqual(parse_model_output(
            '{"claims":[],"uncertainties":[]}', ("EV-1",)), ((), ()))

    def test_positive_negative_missing_time_and_foreign_citation(self):
        source = event()
        positive = FieldProposition("Image", "synthetic.exe", "NODE7", 1,
                                    None, ("EV-1",))
        verifier = SyntheticV3Verifier(
            DevelopmentV2(FixedNLI()),
            rules=CandidateFieldRules({"SYN-PAIR": positive}))
        req = request(positive, (source,))
        v2, v3 = verifier.compare(req)
        self.assertEqual((v2.prediction, v3.prediction),
                         ("supported", "supported"))
        self.assertFalse(v3.review_required)
        self.assertEqual(v3.rule_trace[-2].outcome, "not_applicable")

        refuted = FieldProposition("Image", "other.exe", "NODE7", 1,
                                   None, ("EV-1",))
        refuted_verifier = SyntheticV3Verifier(
            DevelopmentV2(FixedNLI()),
            rules=CandidateFieldRules({"SYN-PAIR": refuted}))
        v2, v3 = refuted_verifier.compare(request(refuted, (source,)))
        self.assertEqual((v2.prediction, v3.prediction),
                         ("supported", "contradicted"))
        self.assertEqual(v3.decision_reason, "DIRECT_RULE_REFUTATION")

        absent = event(field="User", value="mira")
        self.assertEqual(CandidateFieldRules({"SYN-PAIR": positive}).evaluate(
            request(positive, (absent,))).prediction, "insufficient")
        wrong_time = FieldProposition("Image", "synthetic.exe", "NODE7", 1,
                                      "2026-02-01T00:02:00+00:00", ("EV-1",))
        trace = CandidateFieldRules({"SYN-PAIR": wrong_time}).evaluate(
            request(wrong_time, (source,))).rule_trace
        self.assertEqual(next(item for item in trace
                              if item.rule_id.endswith(":temporal")).outcome,
                         "contradiction")
        foreign = CandidateFieldRules({"SYN-PAIR": positive}).evaluate(
            request(positive, (source,), citation_ids=("EV-FOREIGN",)))
        self.assertEqual(foreign.prediction, "insufficient")
        self.assertTrue(foreign.review_required)

    def test_multi_evidence_requires_every_citation_to_support(self):
        positive = FieldProposition("Image", "synthetic.exe", "NODE7", 1,
                                    None, ("EV-1", "EV-2"))
        rules = CandidateFieldRules({"SYN-PAIR": positive})
        self.assertEqual(rules.evaluate(request(
            positive, (event("EV-1"), event("EV-2", minute=2)))).prediction,
            "supported")
        self.assertEqual(rules.evaluate(request(
            positive, (event("EV-1"), event("EV-2", value="other.exe")))).prediction,
            "insufficient")

    def test_verbalization_copies_source_fields_without_outcome_inference(self):
        source = event()
        premise = verbalize_event(source, "Image")
        self.assertIn("synthetic.exe", premise)
        self.assertIn("NODE7", premise)
        self.assertNotIn("compromise", premise)
        self.assertNotIn("successful", premise)
        prompt = prompt_events((source,))
        self.assertNotIn("human_label", prompt)
        self.assertIn("EV-1", prompt)

        accepted = dict(source, incident_id="PDS01-DEV-S05-v1",
                        tenant_id="PDS01-AR-eac2f8f675ec")
        data = DevelopmentData("PDS01-DEV-S05-v1", accepted["tenant_id"],
                               "train_designated_grouped", "PDS01_ALL",
                               "PDS-01", ACCEPTANCE_SHA256, (accepted,))
        proposition = FieldProposition(
            "Image", "synthetic.exe", "NODE7", 1, None, ("EV-1",))
        pair = NLIPair("SYN-PAIR", data.incident_id, data.tenant_id,
                       proposition.text, proposition.evidence_ids)
        backend = FixedNLI()
        result = CandidateVerbalizedV2(
            backend, {"SYN-PAIR": proposition}).predict(data, pair)
        self.assertEqual(result["prediction"], "supported")
        self.assertIn("synthetic.exe", backend.premises[0])
        self.assertNotIn("compromise", backend.premises[0])


if __name__ == "__main__":
    unittest.main()
