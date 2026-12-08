"""Derived private review display safety on synthetic strings only."""

import importlib.util
from pathlib import Path
import unittest


def _compiler():
    path = Path(__file__).resolve().parents[1] / "scripts" / "w2_pds01_compile_owner_review.py"
    spec = importlib.util.spec_from_file_location("w2_pds01_compile_owner_review_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PrivateDisplayTests(unittest.TestCase):
    def test_credential_like_argument_masked_in_derived_view(self):
        compiler = _compiler()
        preview = compiler._redact_preview('fixture.exe -p "synthetic-secret" --password another')
        self.assertNotIn("synthetic-secret", preview)
        self.assertNotIn("another", preview)
        self.assertEqual(preview.count("[REDACTED_CREDENTIAL]"), 2)

    def test_spreadsheet_formula_is_plain_text(self):
        compiler = _compiler()
        self.assertEqual(compiler._tsv("=synthetic-formula"), "'=synthetic-formula")
        self.assertEqual(compiler._tsv("ordinary"), "ordinary")


if __name__ == "__main__":
    unittest.main()
