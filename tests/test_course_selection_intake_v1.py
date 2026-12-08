"""Regression cases for fail-closed selection-only metadata preflight."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from course_selection_intake_v1 import SCHEMA, audit, read_pinned_metadata

EMPTY = {"schema": SCHEMA, "records": [], "links": []}


def key(value):
    return {"namespace": "fixture", "value": value}


def incident(name, **fields):
    return {"record": {
        "artifact_id": name, "kind": "incident", "incident_id": name,
        "tenant_id": "fixture", "environment": "A", "simulation_status": "simulated",
        "original_key": key(name), "run_key": key(name), "concrete_template_key": key(name),
        "collection_key": key(name), "source_family": "fixture",
        "operator_id": "fixture", "pipeline_id": "test",
        "parent_dataset_status": "none_attested", "rights_status": "cleared",
        "rights_basis": "independent", "rights_evidence_ref": "synthetic-receipt", **fields,
    }, "fingerprints": {}}


def event(root, seed, *, canonical=None, normalized=None):
    return {"record": {
        "artifact_id": f"{root}-event", "kind": "event", "incident_id": root,
        "tenant_id": "fixture", "environment": "A", "parent_ids": [root],
        "source_event_key": key(root), "event_hash": seed * 64, "rights_basis": "inherited",
        "rights_inherited_from": root, "rights_evidence_ref": "synthetic-receipt",
    }, "fingerprints": {
        "canonical_content_sha256": (canonical or seed) * 64,
        "normalized_text_sha256": (normalized or seed) * 64,
    }}


def manifest(*rows):
    return EMPTY | {"records": list(rows)}


class SelectionIntakeTests(unittest.TestCase):
    def test_exact_overlap_transitively_quarantines_whole_components(self):
        # a -> b by shared normalized text, b -> exposed by canonical content.
        new = manifest(incident("a"), event("a", "a"), incident("b"),
                       event("b", "b", canonical="c", normalized="a"))
        catalog = manifest(incident("old"), event("old", "c"))
        result = audit(new, catalog)
        row, = result["components"]
        self.assertEqual(row["incoming_artifacts"], 4)
        self.assertEqual(row["matched_catalog_artifacts"], 2)
        self.assertIn("connected_to_exposure_catalog", row["reasons"])
        self.assertEqual(row["status"], "HOLD")

    def test_shared_parent_collection_connects_descendants(self):
        new = manifest(incident("a", parent_collection_key=key("old")), event("a", "a"))
        result = audit(new, manifest(incident("old"), event("old", "b")))
        self.assertEqual(result["components"][0]["matched_catalog_artifacts"], 2)

    def test_disjoint_metadata_never_grants_admission_or_gate_credit(self):
        new = manifest(incident("a"), event("a", "a"))
        result = audit(new, manifest(incident("old"), event("old", "b")))
        self.assertEqual(result["status"], "REVIEW_PENDING")
        self.assertFalse(result["gate_a_credit"])
        self.assertIn("lexical_and_semantic_near_duplicate_review", result["pending_checks"])
        self.assertEqual(audit(new, EMPTY)["status"], "HOLD")
        self.assertEqual(audit(EMPTY, EMPTY)["status"], "HOLD")

    def test_unknown_ancestry_and_incomplete_exact_metadata_hold(self):
        root = incident("a", parent_dataset_status="unknown")
        entry = event("a", "a")
        entry["fingerprints"].pop("normalized_text_sha256")
        row, = audit(manifest(root, entry), manifest(incident("old")))["components"]
        self.assertEqual(row["status"], "HOLD")
        self.assertEqual(row["reasons"], [
            "unresolved_lineage_or_rights", "incomplete_exact_fingerprints",
        ])

    def test_exposed_and_reserved_ancestry_are_not_selection_metadata(self):
        for fields in ({"exposed_to_development": True},
                       {"environment": "B", "b_review": "reserved"}):
            with self.subTest(fields=fields):
                root = incident("a", **fields)
                entry = event("a", "a")
                entry["record"]["environment"] = root["record"]["environment"]
                self.assertEqual(audit(manifest(root, entry), manifest(incident("old")))["status"], "HOLD")

    def test_conflicting_same_id_is_not_overwritten(self):
        result = audit(manifest(incident("a")), manifest(incident("a")))
        self.assertEqual(result["reason"], "exact_catalog_id_overlap")
        self.assertEqual(result["overlapping_ids"], 1)

    def test_non_metadata_payload_and_duplicate_json_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "nonmetadata_field"):
            audit(manifest(incident("a", claim_text="no claim text permitted")), EMPTY)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "metadata.json"
            payload = b'{"schema": "v1", "schema": "v2"}'
            path.write_bytes(payload)
            with self.assertRaisesRegex(ValueError, "metadata_pin_mismatch"):
                read_pinned_metadata(path, "0" * 64)
            with self.assertRaisesRegex(ValueError, "duplicate_metadata_key"):
                read_pinned_metadata(path, sha256(payload).hexdigest())


if __name__ == "__main__":
    unittest.main()
