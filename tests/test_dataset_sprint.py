import unittest
from types import SimpleNamespace

from dataset_sprint_diagnostic import audit, proof_required
from dataset_sprint_fit import BUDGETS, fixed_subsets
from fasttrack_verifier import head_rows


class DatasetSprintTests(unittest.TestCase):
    def test_fixed_prefixes_are_nested_and_keep_the_historical_120(self):
        labels = ["supported"] * 399 + ["contradicted"] * 354 + ["insufficient"] * 355
        rows = [
            {"pair_id": f"toy-{index}", "label": label,
             "lineage_component": "DEVELOPMENT_UNRESOLVED_ALL"}
            for index, label in enumerate(labels)
        ]
        selected = fixed_subsets(rows)
        self.assertEqual(selected, fixed_subsets(list(reversed(rows))))
        self.assertEqual(head_rows(rows), selected[:120])
        self.assertEqual({row["pair_id"] for row in selected}, {row["pair_id"] for row in rows})
        for budget in BUDGETS[:-1]:
            for label in ("supported", "contradicted", "insufficient"):
                self.assertEqual(sum(row["label"] == label for row in selected[:budget]), budget // 3)

    def test_proof_required_only_downgrades_unproven_semantic_support(self):
        for pred, reason, expected, abstained in (
            ("supported", "UNPROVEN_SEMANTIC_HYPOTHESIS_REVIEW_ONLY", "insufficient", True),
            ("supported", "COMPLETE_TYPED_SOURCE_PROOF_NOT_CONFIDENCE_VOTE", "supported", False),
            ("contradicted", "TYPED_SOURCE_PROOF", "contradicted", False),
        ):
            with self.subTest(reason=reason):
                decision = SimpleNamespace(prediction=pred, reason=reason, semantic_abstained=False)
                result = proof_required(decision, 42)
                self.assertEqual((result["prediction"], result["abstained"]), (expected, abstained))
                self.assertTrue(result["review_required"])

    def test_overlap_audit_does_not_infer_independence_from_distinct_ids(self):
        train = {"pair_id": "train", "claim": "Recorded   field", "premise": "Field=1",
                 "evidence_ids": ["train_evidence"]}
        diagnostic = {**train, "pair_id": "diag", "claim": "recorded field",
                      "evidence_ids": ["diag_evidence"]}
        result = audit([train], [diagnostic])
        self.assertEqual(result["exact_normalized_input_overlap"], 1)
        self.assertEqual(result["near_duplicate_screen"]["diagnostic_rows_with_train_neighbor"], 1)
        self.assertEqual(result["lineage"]["independent_diagnostic_components"], 0)
        with self.assertRaisesRegex(ValueError, "TRACKED_TRAIN_DIAGNOSTIC_ID_OVERLAP"):
            audit([train], [{**diagnostic, "evidence_ids": ["train_evidence"]}])


if __name__ == "__main__":
    unittest.main()
