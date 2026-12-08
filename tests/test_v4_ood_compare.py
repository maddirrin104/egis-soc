import copy
import unittest
from v4_ood_compare import LABELS, compare, validate


def export(environment):
    matrix = {truth:{pred: int(truth == pred) for pred in LABELS} for truth in LABELS}
    return {"environment": environment, "collection": environment+"-test-fixture",
            "components": [environment+"-fixture-component"], "population_contract_sha256": "a"*64,
            "method_sha256": "b"*64,"reference_provenance": "AI_AUTHORED_DEVELOPMENT",
            "arms": {arm: {"matrix": copy.deepcopy(matrix), "review_n": 0,"applicable_n": 0,"latency_ns": None} for arm in ("V2","V3")}}


class ExportTests(unittest.TestCase):
    def test_count_math_is_not_access_authority(self):
        result = compare(export("A"),export("B"))
        self.assertEqual(result["drops"]["V2"]["macro_f1_A_minus_B"],0)
        self.assertFalse(result["heldout_execution_authorized"])
        self.assertFalse(result["independence_verified_by_tool"])
        self.assertEqual(result["relative_robustness_advantage_over_V2"]["V3"],0)

    def test_overlap_rejected(self):
        a,b = export("A"),export("B")
        b["components"] = a["components"]
        with self.assertRaisesRegex(ValueError,"overlap"): compare(a,b)

    def test_reference_construction_must_match(self):
        a,b = export("A"),export("B")
        b["reference_provenance"] = "INDEPENDENT_HUMAN"
        with self.assertRaisesRegex(ValueError,"incompatible"): compare(a,b)

    def test_arm_population_mismatch_rejected(self):
        a = export("A")
        a["arms"]["V3"]["matrix"]["supported"]["supported"] += 1
        with self.assertRaisesRegex(ValueError,"same_reference_population"): validate(a)


if __name__ == "__main__": unittest.main()
