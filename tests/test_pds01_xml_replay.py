"""PDS-01 v3 identity/replay vectors on generated XML bytes only."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.public_xml_boundary_preview import preview_direct_xml_lines
from egis_soc.real_identity_preview import (
    V2_REPOSITORY, V2_REVISION, V3_POLICY_VERSION,
    canonical_source_preimage_v3, preview_scoped_id_v3, preview_source_id_v3,
)
from egis_soc.splunk_xml_replay import (
    SyntheticXmlReplayIndex, XmlReplayError,
    prepare_synthetic_pds01_xml_replay, prepare_synthetic_xml_replay,
)


def _event(record_id: int) -> bytes:
    return (
        f'<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
        f'<EventID>1</EventID><TimeCreated SystemTime="2026-01-01T00:00:01Z"/>'
        f'<Computer>SYN-HOST</Computer><Channel>Microsoft-Windows-Sysmon/Operational'
        f'</Channel><EventRecordID>{record_id}</EventRecordID></System></Event>'
    ).encode()


def _fixture():
    raw = _event(1) + b"\n" + _event(2) + b"\r\n"
    source = {
        "candidate_id": "S05", "repository": V2_REPOSITORY,
        "artifact_path": "datasets/malware/dcrat/dcrat_explorer_url/sysmon.log",
        "upstream_revision": V2_REVISION,
        "artifact_sha256": hashlib.sha256(raw).hexdigest(),
        "member_name": None, "member_sha256": None, "record_kind": "xml_record",
    }
    manifest = canonical_bytes({
        "version": "d021-v3-xml-boundaries-1", **source,
        "records": [asdict(item) for item in preview_direct_xml_lines(raw)],
    })
    return raw, manifest, source


def _prepare(raw, manifest, source):
    return prepare_synthetic_pds01_xml_replay(
        raw, manifest, trusted_manifest_sha256=hashlib.sha256(manifest).hexdigest(),
        expected_candidate_id=source["candidate_id"],
        expected_artifact_path=source["artifact_path"],
        expected_artifact_sha256=source["artifact_sha256"])


class Pds01XmlReplayTests(unittest.TestCase):
    def test_fixture_checkpoint_restart_and_tamper_rejection(self) -> None:
        raw, manifest, source = _fixture()
        rows = _prepare(raw, manifest, source)
        scopes = {1: ("SYN-TENANT", "SYN-INCIDENT"),
                  2: ("SYN-TENANT", "SYN-INCIDENT")}
        index = SyntheticXmlReplayIndex(policy_version=V3_POLICY_VERSION)
        first = index.bind_batch(rows, scopes)
        with tempfile.TemporaryDirectory() as root:
            checkpoint = Path(root) / "fixture-checkpoint.json"
            content = index.snapshot_bytes()
            checkpoint.write_bytes(content)
            trusted = hashlib.sha256(content).hexdigest()
            restarted = SyntheticXmlReplayIndex.from_snapshot_bytes(
                checkpoint.read_bytes(), trusted_sha256=trusted,
                policy_version=V3_POLICY_VERSION)
            self.assertEqual(restarted.bind_batch(rows, scopes), first)
            self.assertEqual(restarted.snapshot_bytes(), content)
            with self.assertRaisesRegex(XmlReplayError, "snapshot_hash_mismatch"):
                SyntheticXmlReplayIndex.from_snapshot_bytes(
                    content + b"x", trusted_sha256=trusted,
                    policy_version=V3_POLICY_VERSION)
            with self.assertRaisesRegex(XmlReplayError, "invalid_snapshot"):
                SyntheticXmlReplayIndex.from_snapshot_bytes(
                    content, trusted_sha256=trusted,
                    policy_version="real-evidence-identity-v2")
            altered = json.loads(content)
            altered["bindings"][0]["incident_id"] = "OTHER"
            changed = canonical_bytes(altered)
            with self.assertRaisesRegex(XmlReplayError, "invalid_snapshot_binding"):
                SyntheticXmlReplayIndex.from_snapshot_bytes(
                    changed, trusted_sha256=hashlib.sha256(changed).hexdigest(),
                    policy_version=V3_POLICY_VERSION)

    def test_exact_v3_identity_replay_and_scope(self) -> None:
        raw, manifest, source = _fixture()
        rows = _prepare(raw, manifest, source)
        self.assertEqual([row.raw_bytes for row in rows], [_event(1) + b"\n", _event(2) + b"\r\n"])
        self.assertEqual(rows, _prepare(raw, manifest, source))
        self.assertTrue(all(row.source_id.startswith("REAL-SRC3-") for row in rows))
        index = SyntheticXmlReplayIndex(policy_version=V3_POLICY_VERSION)
        scopes = {1: ("SYN-TENANT", "SYN-INCIDENT"),
                  2: ("SYN-TENANT", "SYN-INCIDENT")}
        first = index.bind_batch(rows, scopes)
        self.assertEqual(index.bind_batch(rows, scopes), first)
        self.assertTrue(all(item.evidence_id.startswith("REAL-EV3-") for item in first))
        self.assertEqual(index.resolve(first[0].evidence_id, tenant_id="SYN-TENANT",
                                       incident_id="SYN-INCIDENT"), first[0])
        with self.assertRaisesRegex(XmlReplayError, "cross_scope"):
            index.resolve(first[0].evidence_id, tenant_id="OTHER", incident_id="SYN-INCIDENT")
        before = index.snapshot()
        with self.assertRaisesRegex(XmlReplayError, "source_already_bound"):
            index.bind_batch(rows, {1: ("OTHER", "SYN-INCIDENT"), 2: scopes[2]})
        self.assertEqual(index.snapshot(), before)

    def test_malformed_manifest_bytes_and_no_v2_reinterpretation(self) -> None:
        raw, manifest, source = _fixture()
        with self.assertRaisesRegex(XmlReplayError, "manifest_hash_mismatch"):
            prepare_synthetic_pds01_xml_replay(
                raw, manifest, trusted_manifest_sha256="0" * 64,
                expected_candidate_id="S05", expected_artifact_path=source["artifact_path"],
                expected_artifact_sha256=source["artifact_sha256"])
        data = json.loads(manifest)
        data["records"][1]["byte_offset"] = 1
        with self.assertRaisesRegex(XmlReplayError, "boundary_manifest_mismatch"):
            _prepare(raw, canonical_bytes(data), source)
        with self.assertRaisesRegex(XmlReplayError, "manifest_source_mismatch"):
            prepare_synthetic_xml_replay(
                raw, manifest, trusted_manifest_sha256=hashlib.sha256(manifest).hexdigest(),
                expected_candidate_id="S05", expected_artifact_path=source["artifact_path"],
                expected_artifact_sha256=source["artifact_sha256"])
        with self.assertRaisesRegex(XmlReplayError, "artifact_hash_mismatch"):
            _prepare(raw + b"changed", manifest, source)

    def test_v3_rejects_foreign_path_and_source_namespace(self) -> None:
        raw, manifest, source = _fixture()
        row = _prepare(raw, manifest, source)[0]
        payload = json.loads(row.source_payload)
        self.assertEqual(preview_source_id_v3(payload), row.source_id)
        self.assertEqual(canonical_source_preimage_v3(payload), row.source_payload)
        with self.assertRaises(ValueError):
            canonical_source_preimage_v3(payload | {
                "artifact_path": "datasets/malware/ryuk/windows-sysmon.log"})
        with self.assertRaises(ValueError):
            canonical_source_preimage_v3(payload | {"candidate_id": "A14"})
        scoped = {"policy_version": V3_POLICY_VERSION, "source_event_key": row.source_id,
                  "tenant_id": "SYN-TENANT", "incident_id": "SYN-INCIDENT"}
        self.assertTrue(preview_scoped_id_v3(scoped).startswith("REAL-EV3-"))
        with self.assertRaises(ValueError):
            preview_scoped_id_v3(scoped | {"source_event_key": "REAL-SRC2-" + "A" * 52})
        with self.assertRaisesRegex(XmlReplayError, "invalid_synthetic_binding"):
            SyntheticXmlReplayIndex().bind_batch((row,), {1: ("SYN-TENANT", "SYN-INCIDENT")})

    def test_malformed_utf8_and_duplicate_source_record_rejected(self) -> None:
        raw, manifest, source = _fixture()
        for changed in (raw.replace(b"SYN-HOST", b"SYN-\xffHOST"),
                        _event(1) + b"\n" + _event(1) + b"\n"):
            data = json.loads(manifest)
            data["artifact_sha256"] = hashlib.sha256(changed).hexdigest()
            with self.subTest(changed=changed[:12]), self.assertRaisesRegex(
                    XmlReplayError, "unsafe_or_ambiguous_xml_boundaries"):
                _prepare(changed, canonical_bytes(data),
                         source | {"artifact_sha256": data["artifact_sha256"]})


if __name__ == "__main__":
    unittest.main()
