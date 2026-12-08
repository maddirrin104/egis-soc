"""Scope, whole-record packing, factual gates and experimental repair budgets."""
import unittest

from egis_soc.course_optimization_v1 import (
    duplicate_key, expand, json_text, observation, pack, rank, scoped_events,
)
from egis_soc.course_optimization_verifier_v1 import evidence_gate, rank_facts, verify
from egis_soc.development_retrieval import DevelopmentRetriever
from egis_soc.operational_runtime import make_request, smoke_data


class FixedModel:
    def __init__(self, logits=(0., 0., 8.)):
        self.calls = []
        self.logits = logits

    def score(self, premise, claim):
        self.calls.append((premise, claim))
        return self.logits, False


class OptimizationTests(unittest.TestCase):
    def setUp(self):
        self.data = smoke_data()
        self.event = self.data.events[0]
        self.scope = {"incident_id": self.data.incident_id, "tenant_id": self.data.tenant_id}

    def test_rank_scope_is_checked_before_search(self):
        retriever = DevelopmentRetriever(self.data)
        with self.assertRaises(PermissionError):
            rank(retriever, "logon", **(self.scope | {"tenant_id": "foreign"}))
        with self.assertRaises(TypeError):
            scoped_events(object(), **self.scope)

    def test_duplicate_and_exact_utf8_packing_does_not_truncate(self):
        duplicates = [self.event, {**self.event, "evidence_id": "other"}]
        self.assertEqual(duplicate_key(duplicates[0]), duplicate_key(duplicates[1]))
        events, metadata = pack(duplicates)
        self.assertEqual(events, (self.event,))
        exact = len(json_text([observation(self.event, "E1")]))
        self.assertEqual(metadata["serialized_bytes"], exact)
        self.assertEqual(pack(duplicates, max_bytes=exact - 1)[0], ())
        self.assertEqual(metadata["fields_truncated"], 0)
        self.assertNotIn("TargetUserName", observation(self.event, "E1")["observed_fields"])

    def test_module_field_owners_keep_original_attributes(self):
        module = {**self.event, "provider": "Microsoft-Windows-Sysmon", "event_id": 7,
                  "event_data": {"Image": "proc.exe", "ImageLoaded": "module.dll",
                                 "Hashes": "not in the minimized profile"}}
        row = observation(module, "E1")
        self.assertEqual(row["attribute_owners"], {"Image": "process", "ImageLoaded": "loaded module"})
        self.assertIn("module.dll", row["observed_fields"].values())
        self.assertNotIn("source_ref", row)

    def test_bounded_expansion_cannot_use_foreign_or_unknown_anchor(self):
        retriever = DevelopmentRetriever(self.data)
        with self.assertRaises(PermissionError):
            expand(retriever, ["outsider"], **self.scope, anchor="outsider")
        self.assertEqual(expand(retriever, [self.event["evidence_id"]], **self.scope,
                                anchor=self.event["evidence_id"]), ())

    def test_semantic_gate_rejects_outcome_and_wrong_time(self):
        timestamp = self.event["timestamp_utc"]
        text = f'A successful logon was observed on host NODE7 at {timestamp}.'
        self.assertEqual(evidence_gate(text, [self.event]), "COMPLETE_FOR_CLAIM")
        self.assertEqual(evidence_gate(text.replace("NODE7", "NODE8"), [self.event]), "ENTITY_MISMATCH")
        self.assertEqual(evidence_gate(text.replace(timestamp, "2026-01-01T00:00:00Z"), [self.event]),
                         "TEMPORAL_MISMATCH")
        self.assertNotEqual(evidence_gate(text.replace("successful logon", "successful attack"),
                                          [self.event]), "COMPLETE_FOR_CLAIM")
        self.assertNotEqual(evidence_gate(text, [self.event | {"event_id": 4625}]), "COMPLETE_FOR_CLAIM")

    def test_matched_verifier_one_forward_proof_survives_nli(self):
        text = 'Event 4624 on host "NODE7" recorded LogonType as "3" at 2026-02-10T01:02:03+00:00.'
        request = make_request(self.data, "c", text, [self.event["evidence_id"]])
        backend = FixedModel((8., 0., 0.))
        result = verify(request, backend)
        self.assertEqual(len(backend.calls), 1)
        self.assertEqual(result["arms"]["V3"], "supported")
        self.assertEqual(result["origin"], "deterministic")
        self.assertFalse(result["automatically_confirmed"])

    def test_nli_cannot_confirm_an_attack_or_negate_missing_evidence(self):
        for text in ("The host was compromised.", "The logon came from another account."):
            request = make_request(self.data, "c", text, [self.event["evidence_id"]])
            result = verify(request, FixedModel())
            self.assertEqual(result["arms"]["V3"], "insufficient")

    def test_ranker_excludes_covered_and_rejects_cross_tenant(self):
        facts, selected, _ = rank_facts(self.data.events, (), cap=4)
        fact, = selected
        self.assertIn(fact, facts)
        self.assertEqual(rank_facts(self.data.events, (fact.key,), cap=2)[1], [])
        with self.assertRaises(PermissionError):
            rank_facts([self.event, self.event | {"tenant_id": "foreign"}], (), cap=2)
        with self.assertRaises(ValueError):
            rank_facts(self.data.events, (), cap=7)
