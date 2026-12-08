"""Gate/arithmetic unit tests, not a research benchmark or owner annotation."""
import csv
import tempfile
import unittest
from pathlib import Path

from d043_review_metrics import (CASES, CITATION, CLAIM_LABEL, COVERAGE,
                                describe, private_path, validate_copy)


def population():
    claims, facts = [], []
    for index, case in enumerate(sorted(CASES)):
        for n in range(5):
            claims.append({"case": case, "claim_id": f"{case}-{n}",
                           "stage_origin": "S2_retained" if n < 3 else "S3_repair",
                           "citation_ids": "SYNTHETIC_E1", CLAIM_LABEL: "", CITATION: ""})
        for n in range(1 if index == 0 else 2):
            for stage in ("S2", "S3"):
                facts.append({"case": case, "fact_id": f"{case}-F{n}", "stage": stage, COVERAGE: ""})
    return claims, facts


class ReviewMetricsTests(unittest.TestCase):
    def test_blank_is_blocked_not_zero_errors(self):
        report = describe(*population())
        self.assertEqual(report["status"], "BLOCKED_REVIEW")
        for stage, denominator in (("S2", 30), ("S3", 50)):
            for name in ("UCR", "CSA"):
                self.assertIsNone(report["stages"][stage][name]["value"])
                self.assertEqual(report["stages"][stage][name]["denominator"], denominator)
            self.assertEqual(report["stages"][stage]["CFR"]["denominator"], 19)

    def test_negative_results_and_fixed_denominators(self):
        claims, facts = population()
        for r in claims:
            r[CLAIM_LABEL], r[CITATION] = "insufficient", "no"
        for r in facts:
            r[COVERAGE] = "no"
        result = describe(claims, facts)
        self.assertEqual(result["status"], "PASS_DESCRIPTIVE")
        self.assertEqual(result["stages"]["S3"]["UCR"]["value"], 1)
        self.assertEqual(result["stages"]["S2"]["CFR"]["value"], 0)
        self.assertFalse(result["heldout_execution_authorized"])
        self.assertFalse(result["confirmatory_eligible"])
        self.assertEqual(result["descriptive_S3_minus_S2"]["UCR"], 0)
        self.assertEqual(len(result["per_case"]), 10)
        self.assertEqual(result["per_case"]["S01"]["S2"]["UCR"]["denominator"], 3)
        self.assertEqual(result["per_case"]["S01"]["S3"]["UCR"]["denominator"], 5)

    def test_corresponding_gate_can_complete_alone(self):
        claims, facts = population()
        for r in facts:
            r[COVERAGE] = "yes"
        result = describe(claims, facts)
        self.assertEqual(result["stages"]["S3"]["CFR"]["value"], 1)
        self.assertIsNone(result["stages"]["S3"]["UCR"]["value"])
        facts[0][COVERAGE] = "uncertain"
        self.assertIsNone(describe(claims, facts)["stages"]["S2"]["CFR"]["value"])

    def test_row_loss_never_changes_denominator(self):
        claims, facts = population()
        with self.assertRaises(ValueError):
            describe(claims[:-1], facts)

    def test_private_path_rejects_repo_or_external_target(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                private_path(root / "outside.json", root / "private")

    def _validate(self, change):
        original = {"case": "SYN", "claim_id": "C1", "claim_text": "synthetic field",
                    CLAIM_LABEL: "", CITATION: "", "owner_notes": "", "reviewer": "", "reviewed_at_utc": ""}
        actual = dict(original)
        change(actual)
        with tempfile.TemporaryDirectory() as temp:
            paths = [Path(temp) / name for name in ("original.tsv", "complete.tsv")]
            for path, row in zip(paths, (original, actual)):
                with path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(original), delimiter="\t")
                    writer.writeheader()
                    writer.writerow(row)
            return validate_copy(*paths, ("case", "claim_id"))

    def test_text_rewrite_rejected(self):
        with self.assertRaisesRegex(ValueError, "immutable"):
            self._validate(lambda r: r.update(claim_text="changed"))

    def test_missing_reviewer_rejected(self):
        with self.assertRaisesRegex(ValueError, "reviewer"):
            self._validate(lambda r: r.update({CLAIM_LABEL: "supported", "reviewed_at_utc": "2026-01-01T00:00:00Z"}))

    def test_future_timestamp_rejected(self):
        with self.assertRaisesRegex(ValueError, "utc"):
            self._validate(lambda r: r.update({CLAIM_LABEL: "supported", "reviewer": "unit-test-only", "reviewed_at_utc": "2999-01-01T00:00:00Z"}))

    def test_adverse_judgment_requires_reason(self):
        with self.assertRaisesRegex(ValueError, "reason"):
            self._validate(lambda r: r.update({CLAIM_LABEL: "contradicted", "reviewer": "unit-test-only", "reviewed_at_utc": "2026-01-01T00:00:00Z"}))

    def test_citation_validity_does_not_create_support(self):
        self._validate(lambda r: r.update({CLAIM_LABEL: "insufficient", CITATION: "no", "owner_notes": "Partial field only", "reviewer": "unit-test-only", "reviewed_at_utc": "2026-01-01T00:00:00Z"}))


if __name__ == "__main__":
    unittest.main()
