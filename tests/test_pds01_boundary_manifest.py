"""Synthetic PDS-01 candidate boundary construction and v3 replay."""

import hashlib
import unittest

from egis_soc.pds01_boundary_manifest import build_candidate_v3_boundary_manifest
from egis_soc.pds01_owner_review import build_artifact_inventory, load_inventory
from egis_soc.splunk_xml_replay import prepare_synthetic_pds01_xml_replay


PATH = "datasets/malware/dcrat/dcrat_explorer_url/sysmon.log"


def _event(number: int) -> bytes:
    return (
        '<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
        '<EventID>1</EventID><TimeCreated SystemTime="2026-01-01T00:00:01Z"/>'
        '<Computer>SYN-HOST</Computer>'
        '<Channel>Microsoft-Windows-Sysmon/Operational</Channel>'
        f'<EventRecordID>{number}</EventRecordID></System></Event>'
    ).encode()


def fixture():
    artifact = _event(1) + b"\n" + _event(2) + b"\r\n"
    digest = hashlib.sha256(artifact).hexdigest()
    _, inventory = build_artifact_inventory(
        artifact, artifact_key="S05-01", group_key="S05",
        repository_path=PATH, artifact_sha256=digest,
        audit_head_sha256="a" * 64)
    rows = load_inventory(inventory,
                          expected_sha256=hashlib.sha256(inventory).hexdigest(),
                          artifact_key="S05-01")
    return artifact, digest, rows


class Pds01BoundaryManifestTests(unittest.TestCase):
    def test_complete_manifest_replays_exact_lf_crlf_bytes(self):
        artifact, digest, rows = fixture()
        manifest = build_candidate_v3_boundary_manifest(
            rows, candidate_id="S05", artifact_key="S05-01",
            artifact_path=PATH, artifact_sha256=digest,
            artifact_size=len(artifact))
        occurrences = prepare_synthetic_pds01_xml_replay(
            artifact, manifest,
            trusted_manifest_sha256=hashlib.sha256(manifest).hexdigest(),
            expected_candidate_id="S05", expected_artifact_path=PATH,
            expected_artifact_sha256=digest)
        self.assertEqual([item.raw_bytes for item in occurrences],
                         [_event(1) + b"\n", _event(2) + b"\r\n"])
        self.assertEqual(len(occurrences), 2)

    def test_missing_or_changed_rows_fail_before_manifest_output(self):
        artifact, digest, rows = fixture()
        args = dict(candidate_id="S05", artifact_key="S05-01",
                    artifact_path=PATH, artifact_sha256=digest,
                    artifact_size=len(artifact))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            build_candidate_v3_boundary_manifest(rows[:1], **args)
        changed = [dict(item) for item in rows]
        changed[1] = changed[1] | {"locator": changed[1]["locator"] |
                      {"byte_offset": 1}}
        with self.assertRaisesRegex(ValueError, "noncontiguous"):
            build_candidate_v3_boundary_manifest(changed, **args)
        with self.assertRaisesRegex(ValueError, "invalid_pds01_boundary_source"):
            build_candidate_v3_boundary_manifest(rows, **(args | {"candidate_id": "S01"}))


if __name__ == "__main__":
    unittest.main()
