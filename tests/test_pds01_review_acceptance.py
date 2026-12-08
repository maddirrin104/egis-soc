"""Metadata-only custody ancestry tests for post-review activation."""

import json
import tempfile
import unittest
from pathlib import Path

from egis_soc.pds01_review_acceptance import _verify_activation_chain
from egis_soc.pds01_review_workflow import verify_review_head_ancestry


class FakeStore:
    def __init__(self, root: Path, count: int = 3):
        self.heads = root / "heads"
        self.audit = root / "audit"
        self.local_backup_root = root / "backup"
        for path in (self.heads, self.audit, self.local_backup_root):
            path.mkdir()
        self.head_values = [f"{n:064x}" for n in range(1, count + 1)]
        self.actions = ["xml_inventory_read"] * count
        for n, (head, action) in enumerate(zip(self.head_values, self.actions), 1):
            (self.heads / f"{n:06d}-{head}.head").write_bytes((head + "\n").encode("ascii"))
            (self.audit / f"{n:06d}-{head}.json").write_text(json.dumps({"action": action}))
        (self.local_backup_root / f"pds01-local-seq{count:06d}.json").write_text("fixture")

    def metadata_status(self):
        return {"head_sha256": self.head_values[-1]}

    def verify_external_pin(self, _path):
        return self.head_values[-1]


class CustodyAncestryTests(unittest.TestCase):
    def test_review_snapshot_allows_only_provisional_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FakeStore(Path(directory))
            self.assertEqual(verify_review_head_ancestry(
                store, sequence=1, review_head=store.head_values[0]), store.head_values[-1])
            store.actions[1] = "acquired"
            (store.audit / f"000002-{store.head_values[1]}.json").write_text(
                json.dumps({"action": "acquired"}))
            with self.assertRaisesRegex(PermissionError, "nonreview_action"):
                verify_review_head_ancestry(store, sequence=1,
                                            review_head=store.head_values[0])

    def test_activation_head_allows_only_later_v3_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FakeStore(Path(directory), count=76)
            receipt = {"activation_sequence": 75,
                       "activation_head_sha256": store.head_values[74]}
            (store.audit / f"000076-{store.head_values[75]}.json").write_text(
                json.dumps({"action": "v3_replay_read"}))
            self.assertEqual(_verify_activation_chain(store, receipt), store.head_values[-1])
            (store.audit / f"000076-{store.head_values[75]}.json").write_text(
                json.dumps({"action": "xml_inventory_read"}))
            with self.assertRaisesRegex(PermissionError, "unrelated_source_action"):
                _verify_activation_chain(store, receipt)


if __name__ == "__main__":
    unittest.main()
