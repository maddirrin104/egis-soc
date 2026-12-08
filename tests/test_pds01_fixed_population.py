"""Pinned development population tests; production owner audit is read only."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from egis_soc.pds01 import pds01_fixed_population as population
from egis_soc.pds01.pds01_review_acceptance import _pilot_admitted
from egis_soc.pds01.pds01_review_workflow import ReviewWorkflow


WORKSPACE = Path(__file__).resolve().parents[1]
PACKAGE = Path(
    "D:/ml-for-cs/egis-w2-backup/pds01/review/"
    "owner-assisted-development-v4-fixed-set-proposal/manifest.json")


@unittest.skipUnless(PACKAGE.is_file(), "private owner package unavailable")
class ApprovedPopulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = ReviewWorkflow(WORKSPACE, fixed_population_version="v1")

    def activate(self):
        w = self.original
        return population.activate_fixed_population(
            w.private_root, w.review_root, w.template, w.fact_rows,
            w.source_first_facts, w.source_package)

    def test_approved_population_and_historical_audit(self):
        before = self.original.state()
        template, raw, rows, excluded = self.activate()
        active = ReviewWorkflow(WORKSPACE, fixed_population_version="v2")
        self.assertEqual(template["version"], active.template["version"])
        self.assertEqual(template["critical_fact_decisions"][0]["fact_id"],
                         active.template["critical_fact_decisions"][0]["fact_id"])
        self.assertEqual(len(raw), len(population.canonical_bytes(template)))
        self.assertEqual(len(rows), 20)
        self.assertEqual(len(excluded), 5)
        self.assertEqual(len({(r["scenario"], r["candidate_fact"])
                              for r in rows}), 20)
        self.assertEqual(len({r["fact_id"] for r in rows}), 20)
        active_state = active.state()
        self.assertEqual(before["audit_sequence"], active_state["audit_sequence"])
        self.assertEqual(before["decisions"], active_state["decisions"])
        self.assertEqual(
            {key: value for key, value in before["counts"].items()
             if key != "facts_acted"},
            {key: value for key, value in active_state["counts"].items()
             if key != "facts_acted"})
        for workflow, state in ((self.original, before), (active, active_state)):
            self.assertEqual(
                state["counts"]["facts_acted"],
                sum(f"fact:{fact_id}" in state["decisions"]
                    for fact_id in workflow.facts))
        self.assertEqual(
            set(self.original.facts) - set(active.facts),
            {entry[0] for entry in population.REPLACEMENTS.values()})
        self.assertEqual(
            set(active.facts) - set(self.original.facts),
            {entry[2] for entry in population.REPLACEMENTS.values()})
        self.assertEqual(set(self.original.pairs), set(active.pairs))
        self.assertEqual(set(self.original.source_first_facts),
                         set(active.source_first_facts))
        self.assertEqual({r["original_fact_id"] for r in excluded},
                         {entry[0] for entry in population.REPLACEMENTS.values()})
        self.assertEqual(active.template["fixed_population_manifest_sha256"],
                         population.MANIFEST_SHA256)
        self.assertEqual(active.template["fixed_population_sha256"],
                         population.FIXED_SHA256)

    def test_tampered_and_unapproved_manifest_rejected(self):
        with mock.patch.object(population, "MANIFEST_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "hash_mismatch"):
                self.activate()
        with mock.patch.object(population, "PACKAGE_VERSION", "unapproved"):
            with self.assertRaisesRegex(ValueError, "unapproved_fixed_population"):
                self.activate()

    def test_wrong_fact_id_evidence_and_cross_scenario_rejected(self):
        original_read = population._read

        def changed(field, value):
            def intercept(path, digest):
                raw = original_read(path, digest)
                if path.name != "fixed-set-v2-proposed.jsonl":
                    return raw
                rows = [json.loads(line) for line in raw.splitlines()]
                row = next(row for row in rows if row["item_id"]
                           == "PDS01-S01-FACT-V2-02")
                row[field] = value
                return b"".join(population.canonical_bytes(row) + b"\n"
                                for row in rows)
            return intercept

        cases = (("item_id", "PDS01-S01-FACT-V2-99"),
                 ("raw_sha256", "0" * 64),
                 ("scenario", "S02"))
        for field, value in cases:
            with self.subTest(field=field):
                with mock.patch.object(population, "_read", side_effect=changed(field, value)):
                    with self.assertRaisesRegex(ValueError,
                                                "replacement|cross_scenario"):
                        self.activate()

    def test_s11_correction_same_atomic_event_and_no_double_count(self):
        active = ReviewWorkflow(WORKSPACE, fixed_population_version="v2")
        fact = active.facts["PDS01-S11-FACT-V2-01"]
        self.assertEqual(fact["origin_source_first_id"], "PDS01-S11-SF-02")
        self.assertIn(fact["origin_source_first_id"],
                      active.source_first_facts)
        self.assertEqual(sum(row["scenario"] == "S11" for row in active.facts.values()), 2)
        self.assertTrue(_pilot_admitted(5, 2))
        for counts in ((4, 2), (5, 1), (5, 3), (6, 2)):
            self.assertFalse(_pilot_admitted(*counts))


class IsolatedWorkflowGuards(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        w = ReviewWorkflow.__new__(ReviewWorkflow)
        w.fixed_population_version = "v2"
        w.root = root
        w.events_root = root / "events"
        w.events_root.mkdir()
        w.completed_root = root / "completed"
        w.completed_root.mkdir()
        w.sources = {f"S{i:02d}": {"scenario": f"S{i:02d}"}
                     for i in range(1, 11)}
        w.pairs = {"PAIR-1": {"scenario": "S01"}}
        w.facts = {"FACT-1": {"scenario": "S01"}}
        w.source_first_facts = {"SF-1": {"scenario": "S01",
                                              "source_ref": "LOC-1",
                                              "evidence_id": "EV-1",
                                              "raw_sha256": "a" * 64}}
        w.history = []
        self.workflow = w
        w.confirm_identity("Minh An", True)
        for scenario in w.sources:
            w._append("source", scenario, "ACCEPT",
                      {"rationale": "isolated synthetic fixture"})

    def test_missing_attestation_or_fact_support_cannot_write(self):
        w = self.workflow
        before = w.state()["audit_sequence"]
        with self.assertRaisesRegex(ValueError, "evidence_view_attestation"):
            w.record("fact", "FACT-1", "ACCEPT", {
                "rationale": "synthetic", "criticality": "medium",
                "observability": "observable", "support_status": "supported",
                "evidence_viewed": False})
        with self.assertRaisesRegex(ValueError, "fact_support_attestation"):
            w.record("fact", "FACT-1", "ACCEPT", {
                "rationale": "synthetic", "criticality": "medium",
                "observability": "observable", "evidence_viewed": True})
        self.assertEqual(before, w.state()["audit_sequence"])

    def test_incomplete_response_and_supplementary_pending(self):
        w = self.workflow
        w.record("source_first_fact", "SF-1", "PENDING", {})
        with self.assertRaisesRegex(ValueError, "active_population_owner_review_incomplete"):
            w.finalize(object())
        self.assertEqual(w.state()["counts"]["source_first_reviewed"], 0)
        self.assertEqual(w.state()["counts"]["source_first_acted"], 1)
        self.assertIsNone(w.completed_response())


if __name__ == "__main__":
    unittest.main()
