"""Generated D-035 runtime boundary tests, without private source bytes."""

import unittest

from egis_soc.development_data import DevelopmentData
from egis_soc.development_v1 import DevelopmentPair
from egis_soc.development_v2 import NLIPair
from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256
from egis_soc.pds01.development_runtime import (
    AcceptedDevelopmentRetriever, AcceptedDevelopmentV1,
    AcceptedDevelopmentV2, AcceptedVerifierInput,
)


class FixedNLI:
    def score(self, premise, hypothesis):
        assert "synthetic event" in premise
        assert hypothesis
        return (0.0, 3.0, 1.0), False


def data_and_samples():
    rows = tuple({
        "evidence_id": f"REAL-EV3-SYN-{index}",
        "incident_id": "PDS01-DEV-S05-v1",
        "tenant_id": "PDS01-AR-eac2f8f675ec",
        "source_ref": f"SYN-REF-{index}",
        "timestamp_utc": f"2026-01-01T00:00:{index:02d}+00:00",
        "event_data": {"message": f"synthetic event {index}"},
    } for index in range(1, 7))
    data = DevelopmentData(
        "PDS01-DEV-S05-v1", "PDS01-AR-eac2f8f675ec",
        "train_designated_grouped", "PDS01_ALL", "PDS-01",
        ACCEPTANCE_SHA256, rows)
    labels = ("supported", "contradicted", "insufficient") * 2
    samples = tuple((data, DevelopmentPair(
        f"SYN-{index}", data.incident_id, data.tenant_id,
        f"synthetic claim {index}", (rows[index - 1]["evidence_id"],),
        label, "HUMAN_REVIEWED_DEV"))
        for index, label in enumerate(labels, 1))
    return data, samples


class AcceptedRuntimeTests(unittest.TestCase):
    def test_accepted_v1_and_v2_are_explicit_and_label_free_at_inference(self):
        data, samples = data_and_samples()
        self.assertEqual(len(AcceptedDevelopmentRetriever(data).search(
            "synthetic", incident_id=data.incident_id,
            tenant_id=data.tenant_id, limit=2)), 2)
        v1 = AcceptedDevelopmentV1().fit(samples)
        self.assertIs(type(v1.predict(*samples[0])["prediction"]), str)
        source_pair = samples[0][1]
        nli_pair = NLIPair(source_pair.pair_id, data.incident_id, data.tenant_id,
                           source_pair.claim, source_pair.evidence_ids)
        request = AcceptedVerifierInput.from_accepted_development(
            data, nli_pair, citation_ids=nli_pair.evidence_ids)
        self.assertTrue(request.citation_checks[0].valid)
        result = AcceptedDevelopmentV2(FixedNLI()).predict(data, nli_pair)
        self.assertEqual(result["prediction"], "supported")
        self.assertEqual(result["status"], "DEVELOPMENT_DIAGNOSTIC_NOT_GOLD")
        with self.assertRaises(ValueError):
            AcceptedDevelopmentRetriever(DevelopmentData(
                data.incident_id, data.tenant_id, data.partition,
                data.lineage_group, data.source_dataset, "wrong", data.events))


if __name__ == "__main__":
    unittest.main()
