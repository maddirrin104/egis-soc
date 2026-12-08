import unittest

from egis_soc.train_negative_proposals import propose_train_mutation


class TrainMutationTests(unittest.TestCase):
    def setUp(self):
        self.bundle = {
            "status": "UNREVIEWED_DEVELOPMENT", "partition": "train_designated_grouped",
            "lineage_group": "PDS01_ALL", "incident_id": "PDS01-DEV-S05-v1",
            "tenant_id": "UNKNOWN", "evidence_ids": ["PDS01-DEV-EV1-EXAMPLE"],
        }
        self.pair = {
            "pair_id": "PDS01-S05-PAIR-01", "incident_id": "PDS01-DEV-S05-v1",
            "tenant_id": "UNKNOWN", "annotation_source": "AI_PROPOSED",
            "human_label": "UNREVIEWED", "gold_status": "NOT_GOLD",
            "evidence_ids": ["PDS01-DEV-EV1-EXAMPLE"],
            "claim": "The cited Sysmon event recorded Image as synthetic.exe.",
        }

    def test_repeatable_proposal_does_not_assign_sci(self):
        first = propose_train_mutation(self.bundle, self.pair, seed=7,
                                       replacement="other.exe")
        self.assertEqual(first, propose_train_mutation(
            self.bundle, self.pair, seed=7, replacement="other.exe"))
        self.assertEqual(first["proposed_label"], "UNJUDGED")
        self.assertEqual(first["human_label"], "UNREVIEWED")
        self.assertIn("other.exe", first["claim"])
        self.assertTrue(first["requires_fixed_evidence_sci_review"])

    def test_rejects_other_partition_gold_and_cross_incident(self):
        for partition in ("validation", "test", "OOD", "held_out"):
            with self.assertRaises(ValueError):
                propose_train_mutation(self.bundle | {"partition": partition},
                                       self.pair, seed=1, replacement="other.exe")
        with self.assertRaises(ValueError):
            propose_train_mutation(self.bundle, self.pair | {"gold_status": "GOLD"},
                                   seed=1, replacement="other.exe")
        with self.assertRaises(ValueError):
            propose_train_mutation(self.bundle, self.pair | {
                "evidence_ids": ["OTHER"]}, seed=1, replacement="other.exe")
