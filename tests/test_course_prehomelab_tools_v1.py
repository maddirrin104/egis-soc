"""Resumability and metric reporting regressions for the opt-in sprint tools."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from course_prehomelab_evaluate_v1 import selective_risk
from course_prehomelab_train_v1 import WIDTH, atomic_npz, load_chunk, vector_hash


class PrehomelabToolsTests(unittest.TestCase):
    def test_chunk_is_create_only_and_bound_to_order_and_plan(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "features-0000.npz"
            data = np.zeros((2, 2 * WIDTH + 3), dtype=np.float32)
            fields = {"indices": [3, 7], "plan_sha256": "plan", "vectors": data,
                      "vector_sha256": vector_hash(data)}
            atomic_npz(path, **fields)
            with self.assertRaises(FileExistsError):
                atomic_npz(path, **(fields | {"plan_sha256": "alternate"}))
            self.assertTrue(np.array_equal(load_chunk(path, "plan", [3, 7]), data))
            for pin, order in (("alternate", [3, 7]), ("plan", [7, 3])):
                with self.assertRaisesRegex(ValueError, "unverified_training_feature_chunk"):
                    load_chunk(path, pin, order)
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_bad_vector_digest_fails_closed(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "features.npz"
            vectors = np.ones((1, 2 * WIDTH + 3), dtype=np.float32)
            atomic_npz(path, indices=[0], plan_sha256="plan", vectors=vectors, vector_sha256="invalid")
            with self.assertRaisesRegex(ValueError, "unverified_training_feature_chunk"):
                load_chunk(path, "plan", [0])

    def test_selective_risk_does_not_discard_unscored_denominator(self):
        values = {
            "a": {"logits": [6, 0, 0], "labels": ["supported", "contradicted", "insufficient"]},
            "b": {"logits": None, "labels": ["supported", "contradicted", "insufficient"]},
        }
        refs = {"a": {"label": "contradicted"}, "b": {"label": "supported"}}
        for row in selective_risk(values, refs, {"a": 1., "b": 1.}):
            self.assertEqual((row["covered"], row["denominator"], row["coverage"], row["risk"]),
                             (1, 2, .5, 1.))
            self.assertEqual(row["false_supports"], 1)

