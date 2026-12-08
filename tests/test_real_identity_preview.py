"""Offline D-021 preimage checks; no registered source or real ID allocation."""

from __future__ import annotations

import hashlib
import json
import unittest

from egis_soc.real_identity_preview import (
    canonical_scoped_preimage,
    canonical_source_preimage,
    parse_identity_json,
    preview_scoped_id,
    preview_source_id,
)


def source_payload() -> dict[str, object]:
    raw = b"synthetic\n"
    return {
        "policy_version": "real-evidence-identity-v1",
        "candidate_id": "SYN-TEST-A",
        "repository": "github.com/otrf/security-datasets",
        "artifact_path": "datasets/compound/SYNTHETIC/sample.jsonl",
        "upstream_revision": "a" * 40,
        "artifact_sha256": hashlib.sha256(b"synthetic archive").hexdigest(),
        "member_name": None,
        "member_sha256": None,
        "record_kind": "jsonl_line",
        "ordinal": 1,
        "byte_offset": 0,
        "byte_length": len(raw),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
    }


class RealIdentityPreviewTests(unittest.TestCase):
    def test_approved_source_and_scope_vectors(self) -> None:
        payload = source_payload()
        self.assertEqual(hashlib.sha256(canonical_source_preimage(payload)).hexdigest(),
                         "417bb7cc7c0115e7e0c16a7bff665eacb4dac47e472c7e4d2424ea1247b8988e")
        source_id = preview_source_id(payload)
        self.assertEqual(source_id,
                         "REAL-SRC1-IF53PTD4AEK6PYGBNJ576ZS6VS2NVRD6I4WH4TJEETVBER5YTCHA")
        scoped = {"policy_version": "real-evidence-identity-v1",
                  "source_event_key": source_id, "tenant_id": "SYN-TENANT",
                  "incident_id": "SYN-INCIDENT"}
        self.assertEqual(preview_scoped_id(scoped),
                         "REAL-EV1-OUVI33N7XXCZ4SV6AW64E6TFIQMUJ7USCWN75LYPJCHE4OYH332Q")
        self.assertEqual(len(source_id), 62)
        self.assertEqual(len(preview_scoped_id(scoped)), 61)

    def test_source_occurrence_and_scope_are_distinct(self) -> None:
        payload = source_payload()
        first = preview_source_id(payload)
        self.assertNotEqual(first, preview_source_id(payload | {
            "ordinal": 2, "byte_offset": 10}))
        scoped = {"policy_version": "real-evidence-identity-v1",
                  "source_event_key": first, "tenant_id": "SYN-TENANT",
                  "incident_id": "SYN-INCIDENT"}
        self.assertNotEqual(preview_scoped_id(scoped),
                            preview_scoped_id(scoped | {"incident_id": "OTHER"}))
        self.assertNotEqual(preview_scoped_id(scoped),
                            preview_scoped_id(scoped | {"tenant_id": "OTHER"}))

    def test_rejects_bad_types_shapes_and_hashes(self) -> None:
        baseline = source_payload()
        wrong = (
            {"ordinal": True}, {"ordinal": 0}, {"ordinal": 1.0},
            {"byte_offset": -1}, {"byte_length": 0},
            {"artifact_sha256": "A" * 64}, {"raw_sha256": "0" * 63},
            {"member_name": "file.jsonl"}, {"record_kind": "pcapng"},
            {"repository": "other.example"}, {"upstream_revision": "master"},
            {"candidate_id": " bad"}, {"candidate_id": "\ud800"},
            {"upstream_revision": 1}, {"candidate_id": 1},
            {"artifact_path": "a/../b"}, {"artifact_path": "a%2Fb"},
            {"artifact_path": "a\\b"}, {"artifact_path": "/absolute"},
            {"artifact_path": "a//b"},
        )
        for change in wrong:
            with self.subTest(change=repr(change)), self.assertRaises(ValueError):
                canonical_source_preimage(baseline | change)
        with self.assertRaises(ValueError):
            canonical_source_preimage(baseline | {"extra": "x"})
        with self.assertRaises(ValueError):
            canonical_source_preimage({key: value for key, value in baseline.items()
                                       if key != "member_name"})
        with self.assertRaises(ValueError):
            canonical_scoped_preimage({"policy_version": "real-evidence-identity-v1",
                                       "source_event_key": "SYN-SRC", "tenant_id": "T",
                                       "incident_id": "I"})
        with self.assertRaises(ValueError):
            canonical_scoped_preimage({"policy_version": "real-evidence-identity-v1",
                                       "source_event_key": 1, "tenant_id": "T",
                                       "incident_id": "I"})
        noncanonical = preview_source_id(baseline)[:-1] + "B"
        with self.assertRaises(ValueError):
            canonical_scoped_preimage({"policy_version": "real-evidence-identity-v1",
                                       "source_event_key": noncanonical, "tenant_id": "T",
                                       "incident_id": "I"})

    def test_json_parser_rejects_duplicate_nfc_float_and_invalid_utf8(self) -> None:
        payload = source_payload()
        self.assertEqual(parse_identity_json(json.dumps(payload).encode(), source=True), payload)
        duplicate = json.dumps(payload)[:-1] + ',"candidate_id":"SECOND"}'
        for raw in (duplicate.encode(), b'{"candidate_id":1,"candidate_\\u0069d":2}',
                    json.dumps(payload | {"ordinal": 1.0}).encode(), b"\xff"):
            with self.subTest(raw=raw[:40]), self.assertRaises(ValueError):
                parse_identity_json(raw, source=True)

    def test_nfc_normalization_and_canonical_bytes(self) -> None:
        payload = source_payload() | {"artifact_path": "datasets/Cafe\u0301/sample.jsonl"}
        content = canonical_source_preimage(payload)
        self.assertIn("Caf\u00e9".encode(), content)
        self.assertNotIn(b"\\u", content)
        self.assertEqual(content, canonical_source_preimage(payload | {
            "artifact_path": "datasets/Caf\u00e9/sample.jsonl"}))


if __name__ == "__main__":
    unittest.main()
