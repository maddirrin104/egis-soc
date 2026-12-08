"""Synthetic-only D-021 v2 direct-XML identity and replay checks."""

from __future__ import annotations

import hashlib
import unittest
from dataclasses import replace
from unittest import mock

from egis_soc.integrity import canonical_bytes
from egis_soc.public_xml_boundary_preview import preview_direct_xml_lines
from egis_soc.real_identity_preview import (
    V2_POLICY_VERSION, V2_REPOSITORY, V2_REVISION,
    canonical_source_preimage_v2, preview_scoped_id_v2, preview_source_id_v2,
)
from egis_soc.splunk_xml_replay import (
    SyntheticXmlReplayIndex, XmlReplayError, prepare_synthetic_xml_replay,
)


def _event(record_id: int) -> bytes:
    return (
        f'<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
        f'<EventID>1</EventID><TimeCreated SystemTime="2026-01-01T00:00:01Z"/>'
        f'<Computer>SYN-HOST</Computer><Channel>Microsoft-Windows-Sysmon/Operational'
        f'</Channel><EventRecordID>{record_id}</EventRecordID></System>'
        f'<EventData><Data Name="Image">synthetic.exe</Data></EventData></Event>'
    ).encode()


def _fixture(raw: bytes | None = None) -> tuple[bytes, bytes, dict[str, str]]:
    artifact = raw if raw is not None else _event(1) + b"\n" + _event(2) + b"\r\n"
    source = {
        "candidate_id": "A14", "repository": V2_REPOSITORY,
        "artifact_path": "datasets/malware/prestige_ransomware/sysmon.log",
        "upstream_revision": V2_REVISION,
        "artifact_sha256": hashlib.sha256(artifact).hexdigest(),
        "member_name": None, "member_sha256": None,
        "record_kind": "xml_record",
    }
    rows = [vars(row) if hasattr(row, "__dict__") else {
        name: getattr(row, name) for name in (
            "ordinal", "byte_offset", "byte_length", "raw_sha256",
            "event_record_id", "event_time_utc", "event_code", "channel")}
        for row in preview_direct_xml_lines(artifact)]
    manifest = canonical_bytes({"version": "d021-v2-xml-boundaries-1",
                                **source, "records": rows})
    return artifact, manifest, source


def _prepare(raw: bytes, manifest: bytes, source: dict[str, str]):
    return prepare_synthetic_xml_replay(
        raw, manifest, trusted_manifest_sha256=hashlib.sha256(manifest).hexdigest(),
        expected_candidate_id=source["candidate_id"],
        expected_artifact_path=source["artifact_path"],
        expected_artifact_sha256=source["artifact_sha256"])


class SplunkXmlReplayTests(unittest.TestCase):
    def test_exact_byte_identity_lf_crlf_and_stable_replay(self) -> None:
        raw, manifest, source = _fixture()
        rows = _prepare(raw, manifest, source)
        self.assertEqual(len(rows), 2)
        self.assertEqual([row.raw_bytes for row in rows], [_event(1) + b"\n", _event(2) + b"\r\n"])
        self.assertEqual([row.byte_offset for row in rows], [0, len(_event(1)) + 1])
        self.assertEqual([row.source_id for row in rows],
                         [row.source_id for row in _prepare(raw, manifest, source)])
        self.assertTrue(all(row.source_id.startswith("REAL-SRC2-") for row in rows))
        index = SyntheticXmlReplayIndex()
        scopes = {1: ("SYN-TENANT", "SYN-INCIDENT"),
                  2: ("SYN-TENANT", "SYN-INCIDENT")}
        first = index.bind_batch(rows, scopes)
        self.assertEqual(index.bind_batch(rows, scopes), first)
        self.assertEqual(len(index.snapshot()), 2)
        self.assertTrue(all(item.evidence_id.startswith("REAL-EV2-") for item in first))
        self.assertEqual(index.resolve(first[0].evidence_id, tenant_id="SYN-TENANT",
                                       incident_id="SYN-INCIDENT"), first[0])

    def test_missing_malformed_and_unpinned_manifest(self) -> None:
        raw, manifest, source = _fixture()
        for bad in (b"", b"{", manifest + b"\n", manifest.replace(b'"records":', b'"records":[],"records":')):
            with self.subTest(bad=bad[:20]), self.assertRaises(XmlReplayError):
                _prepare(raw, bad, source)
        with self.assertRaisesRegex(XmlReplayError, "manifest_hash_mismatch"):
            prepare_synthetic_xml_replay(
                raw, manifest, trusted_manifest_sha256="0" * 64,
                expected_candidate_id="A14", expected_artifact_path=source["artifact_path"],
                expected_artifact_sha256=source["artifact_sha256"])

    def test_incomplete_overlapping_and_ambiguous_boundaries(self) -> None:
        raw, manifest, source = _fixture()
        import json
        data = json.loads(manifest)
        changes = (
            data | {"records": data["records"][:1]},
            data | {"records": [data["records"][0],
                                   data["records"][1] | {"byte_offset": 1}]},
            data | {"records": [data["records"][1], data["records"][0]]},
        )
        for changed in changes:
            with self.subTest(changed=changed["records"]), self.assertRaises(XmlReplayError):
                _prepare(raw, canonical_bytes(changed), source)
        bad = _event(1) + _event(2) + b"\n"
        changed = data | {"artifact_sha256": hashlib.sha256(bad).hexdigest()}
        with self.assertRaisesRegex(XmlReplayError, "unsafe_or_ambiguous_xml_boundaries"):
            _prepare(bad, canonical_bytes(changed),
                     source | {"artifact_sha256": changed["artifact_sha256"]})

    def test_hash_source_and_malformed_xml_rejected(self) -> None:
        raw, manifest, source = _fixture()
        with self.assertRaisesRegex(XmlReplayError, "artifact_hash_mismatch"):
            _prepare(raw + b"x", manifest, source)
        with self.assertRaisesRegex(XmlReplayError, "manifest_source_mismatch"):
            _prepare(raw, manifest, source | {"artifact_path": "other.log"})
        import json
        data = json.loads(manifest)
        data["records"][0]["raw_sha256"] = "0" * 64
        with self.assertRaisesRegex(XmlReplayError, "boundary_manifest_mismatch"):
            _prepare(raw, canonical_bytes(data), source)
        for bad in (_event(1) + b"\n" + _event(1),
                    _event(1).replace(b"SYN-HOST", b"SYN-\xffHOST"),
                    b'<!DOCTYPE Event [<!ENTITY x "y">]>' + _event(1)):
            data = json.loads(manifest)
            data["artifact_sha256"] = hashlib.sha256(bad).hexdigest()
            with self.subTest(bad=bad[:20]), self.assertRaisesRegex(
                    XmlReplayError, "unsafe_or_ambiguous_xml_boundaries"):
                _prepare(bad, canonical_bytes(data),
                         source | {"artifact_sha256": data["artifact_sha256"]})

    def test_duplicate_collision_and_atomic_rejection(self) -> None:
        raw, manifest, source = _fixture()
        rows = _prepare(raw, manifest, source)
        scopes = {1: ("SYN-TENANT", "SYN-INCIDENT"),
                  2: ("SYN-TENANT", "SYN-INCIDENT")}
        index = SyntheticXmlReplayIndex()
        with self.assertRaisesRegex(XmlReplayError, "duplicate_batch_occurrence"):
            index.bind_batch((rows[0], rows[0]), {1: scopes[1]})
        self.assertEqual(index.snapshot(), ())
        with self.assertRaisesRegex(XmlReplayError, "invalid_synthetic_binding"):
            index.bind_batch((rows[0], replace(rows[1], raw_bytes=b"changed")), scopes)
        self.assertEqual(index.snapshot(), ())
        with mock.patch("egis_soc.splunk_xml_replay.preview_source_id_v2", return_value="REAL-SRC2-" + "A" * 52):
            with self.assertRaisesRegex(XmlReplayError, "source_digest_collision"):
                _prepare(raw, manifest, source)
        self.assertEqual(index.snapshot(), ())

    def test_interruption_replay_and_cross_scope_denial(self) -> None:
        raw, manifest, source = _fixture()
        prepared = _prepare(raw, manifest, source)
        # A preflight interrupted before bind has no durable or partial state.
        restarted = SyntheticXmlReplayIndex()
        self.assertEqual(restarted.snapshot(), ())
        binding = restarted.bind_batch(prepared, {1: ("SYN-T", "SYN-I"),
                                                   2: ("SYN-T", "SYN-I")})[0]
        for tenant, incident in (("OTHER", "SYN-I"), ("SYN-T", "OTHER")):
            with self.assertRaisesRegex(XmlReplayError, "unknown_or_cross_scope_evidence"):
                restarted.resolve(binding.evidence_id, tenant_id=tenant, incident_id=incident)
        before = restarted.snapshot()
        with self.assertRaisesRegex(XmlReplayError, "source_already_bound_or_collision"):
            restarted.bind_batch(prepared, {1: ("OTHER", "SYN-I"),
                                            2: ("SYN-T", "SYN-I")})
        self.assertEqual(restarted.snapshot(), before)

    def test_v1_contract_remains_separate(self) -> None:
        from egis_soc.real_identity_preview import preview_source_id, preview_scoped_id
        from test_real_identity_preview import source_payload
        v1 = source_payload()
        self.assertTrue(preview_source_id(v1).startswith("REAL-SRC1-"))
        v2 = {"policy_version": V2_POLICY_VERSION, **{
            "candidate_id": "A14", "repository": V2_REPOSITORY,
            "artifact_path": "datasets/malware/prestige_ransomware/sysmon.log",
            "upstream_revision": V2_REVISION,
            "artifact_sha256": "a" * 64, "member_name": None,
            "member_sha256": None, "record_kind": "xml_record", "ordinal": 1,
            "byte_offset": 0, "byte_length": 1, "raw_sha256": "b" * 64,
        }}
        source = preview_source_id_v2(v2)
        self.assertTrue(source.startswith("REAL-SRC2-"))
        with self.assertRaises(ValueError):
            preview_source_id(v2)
        with self.assertRaises(ValueError):
            canonical_source_preimage_v2(v1)
        with self.assertRaises(ValueError):
            preview_scoped_id({"policy_version": V2_POLICY_VERSION,
                               "source_event_key": source, "tenant_id": "SYN-T",
                               "incident_id": "SYN-I"})
        self.assertTrue(preview_scoped_id_v2({
            "policy_version": V2_POLICY_VERSION, "source_event_key": source,
            "tenant_id": "SYN-T", "incident_id": "SYN-I"}).startswith("REAL-EV2-"))


if __name__ == "__main__":
    unittest.main()
