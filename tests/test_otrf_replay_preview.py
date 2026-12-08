"""Synthetic ZIP/JSONL replay checks; no OTRF raw bytes or real allocation."""

from __future__ import annotations

import hashlib
import io
import unittest
import zipfile
from dataclasses import replace

from egis_soc.otrf_replay_preview import (
    PreparedOccurrence,
    QuarantinedOccurrence,
    ReplayError,
    SyntheticScopeBindings,
    replay_jsonl_occurrence,
    validate_zip_member,
)
from egis_soc.real_identity_preview import preview_source_id


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def archive_of(files: dict[str, bytes], *, compression: int = zipfile.ZIP_STORED) -> bytes:
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content, compress_type=compression)
    return memory.getvalue()


def verified_member(content: bytes = b'{"event":1}\n{"event":2}\r\n'):
    archive = archive_of({"host.jsonl": content, "zeek.log": b"#separator \x09\n"})
    return validate_zip_member(
        archive, artifact_path="datasets/compound/SYNTHETIC/host.zip",
        upstream_revision="a" * 40, expected_artifact_sha256=digest(archive),
        member_name="host.jsonl", expected_member_sha256=digest(content),
    )


def replay(member, *, ordinal: int = 1, offset: int = 0, raw: bytes = b'{"event":1}\n',
           candidate_id: str = "SYN-HOST"):
    return replay_jsonl_occurrence(
        member, candidate_id=candidate_id, ordinal=ordinal, byte_offset=offset,
        byte_length=len(raw), expected_raw_sha256=digest(raw),
    )


class OtrfReplayPreviewTests(unittest.TestCase):
    def test_deflated_member_replays_outer_jsonl_bytes_without_xml_repair(self) -> None:
        raw = b'{"SyslogMessage":"<Event>A&B</Event>"}\r\n'
        archive = archive_of({"host.jsonl": raw}, compression=zipfile.ZIP_DEFLATED)
        member = validate_zip_member(
            archive, artifact_path="datasets/compound/SYNTHETIC/host.zip",
            upstream_revision="a" * 40, expected_artifact_sha256=digest(archive),
            member_name="host.jsonl", expected_member_sha256=digest(raw),
        )
        record = replay(member, raw=raw)
        self.assertIsInstance(record, PreparedOccurrence)
        self.assertEqual(record.raw_bytes, raw)
        self.assertNotIn(b"&amp;", record.raw_bytes)

    def test_exact_replay_provenance_id_stability_and_occurrence_difference(self) -> None:
        member = verified_member()
        first = replay(member)
        second = replay(member, ordinal=2, offset=12, raw=b'{"event":2}\r\n')
        self.assertIsInstance(first, PreparedOccurrence)
        self.assertIsInstance(second, PreparedOccurrence)
        self.assertEqual(first, replay(member))
        self.assertEqual(first.raw_bytes, b'{"event":1}\n')
        self.assertEqual(first.locator.artifact_sha256, digest(member.archive_bytes))
        self.assertEqual(first.locator.member_sha256, digest(member.member_bytes))
        self.assertEqual(first.locator.raw_sha256, digest(first.raw_bytes))
        self.assertNotEqual(first.source_id_preview, second.source_id_preview)
        self.assertEqual((second.locator.ordinal, second.locator.byte_offset,
                          second.locator.byte_length), (2, 12, 13))

    def test_final_unterminated_line_and_repeated_bytes_have_distinct_occurrences(self) -> None:
        content = b'{"same":1}\n{"same":1}'
        member = verified_member(content)
        first = replay(member, raw=b'{"same":1}\n')
        second = replay(member, ordinal=2, offset=11, raw=b'{"same":1}')
        self.assertIsInstance(first, PreparedOccurrence)
        self.assertIsInstance(second, PreparedOccurrence)
        self.assertNotEqual(first.source_id_preview, second.source_id_preview)

    def test_artifact_member_record_and_locator_mismatch_fail_closed(self) -> None:
        member = verified_member()
        with self.assertRaisesRegex(ReplayError, "artifact_sha256_mismatch"):
            validate_zip_member(member.archive_bytes, artifact_path=member.artifact_path,
                                upstream_revision=member.upstream_revision,
                                expected_artifact_sha256="0" * 64,
                                member_name=member.member_name,
                                expected_member_sha256=member.member_sha256)
        with self.assertRaisesRegex(ReplayError, "member_sha256_mismatch"):
            validate_zip_member(member.archive_bytes, artifact_path=member.artifact_path,
                                upstream_revision=member.upstream_revision,
                                expected_artifact_sha256=member.artifact_sha256,
                                member_name=member.member_name,
                                expected_member_sha256="0" * 64)
        for changes in ({"byte_offset": 1}, {"byte_length": 10},
                        {"ordinal": 3}, {"expected_raw_sha256": "0" * 64}):
            arguments = dict(candidate_id="SYN-HOST", ordinal=1, byte_offset=0,
                             byte_length=12, expected_raw_sha256=digest(b'{"event":1}\n'))
            arguments.update(changes)
            with self.subTest(changes=changes), self.assertRaises(ReplayError):
                replay_jsonl_occurrence(member, **arguments)
        with self.assertRaisesRegex(ReplayError, "member_replay_mismatch"):
            replay(replace(member, member_bytes=b"changed"))

    def test_unsafe_duplicate_unsupported_and_crc_zip_fail_closed(self) -> None:
        for files in ({"../escape.jsonl": b"x"},
                      {"A.jsonl": b"x", "a.jsonl": b"y"}):
            archive = archive_of(files)
            with self.subTest(files=files), self.assertRaises(ReplayError):
                validate_zip_member(archive, artifact_path="datasets/synthetic.zip",
                                    upstream_revision="a" * 40,
                                    expected_artifact_sha256=digest(archive),
                                    member_name=next(iter(files)),
                                    expected_member_sha256=digest(next(iter(files.values()))))
        bzip = archive_of({"host.jsonl": b"{}\n"}, compression=zipfile.ZIP_BZIP2)
        with self.assertRaisesRegex(ReplayError, "unsafe_member_type_or_compression"):
            validate_zip_member(bzip, artifact_path="datasets/synthetic.zip",
                                upstream_revision="a" * 40,
                                expected_artifact_sha256=digest(bzip),
                                member_name="host.jsonl", expected_member_sha256=digest(b"{}\n"))
        original = archive_of({"host.jsonl": b'{"unique":1}\n'})
        corrupt = original.replace(b'{"unique":1}\n', b'{"unique":2}\n', 1)
        with self.assertRaisesRegex(ReplayError, "corrupt_zip_or_crc"):
            validate_zip_member(corrupt, artifact_path="datasets/synthetic.zip",
                                upstream_revision="a" * 40,
                                expected_artifact_sha256=digest(corrupt),
                                member_name="host.jsonl",
                                expected_member_sha256=digest(b'{"unique":2}\n'))
        two = archive_of({"host.jsonl": b"{}\n", "other.txt": b"unique-other-content"})
        other_corrupt = two.replace(b"unique-other-content", b"UNIQUE-other-content", 1)
        with self.assertRaisesRegex(ReplayError, "corrupt_zip_or_crc"):
            validate_zip_member(other_corrupt, artifact_path="datasets/synthetic.zip",
                                upstream_revision="a" * 40,
                                expected_artifact_sha256=digest(other_corrupt),
                                member_name="host.jsonl", expected_member_sha256=digest(b"{}\n"))

    def test_invalid_physical_lines_quarantine_without_scoped_id(self) -> None:
        cases = (
            (b"\n", "blank_jsonl_line"),
            (b"\xff\n", "invalid_utf8"),
            (b'{"a":1,"a":2}\n', "duplicate_json_key"),
            (b'{"\xc3\xa9":1,"e\xcc\x81":2}\n', "ambiguous_nfc_json_key"),
            (b"[1,2]\n", "json_not_object"),
            (b'{"a":NaN}\n', "invalid_json"),
            (b"#separator \x09\n", "invalid_json"),
            (b"x" * 65537 + b"\n", "record_byte_cap"),
        )
        for raw, reason in cases:
            with self.subTest(reason=reason):
                member = verified_member(raw)
                result = replay(member, raw=raw)
                self.assertIsInstance(result, QuarantinedOccurrence)
                self.assertEqual(result.reason_code, reason)
                self.assertEqual(result.locator.raw_sha256, digest(raw))
                self.assertFalse(hasattr(result, "evidence_id"))

    def test_scope_idempotence_and_cross_incident_tenant_denial(self) -> None:
        record = replay(verified_member())
        self.assertIsInstance(record, PreparedOccurrence)
        index = SyntheticScopeBindings()
        evidence_id = index.bind(record, tenant_id="SYN-TENANT", incident_id="SYN-I1")
        self.assertEqual(evidence_id, index.bind(record, tenant_id="SYN-TENANT",
                                                incident_id="SYN-I1"))
        self.assertEqual(index.get(evidence_id, tenant_id="SYN-TENANT",
                                   incident_id="SYN-I1"), record)
        for tenant, incident in (("SYN-OTHER", "SYN-I1"),
                                 ("SYN-TENANT", "SYN-I2")):
            with self.assertRaises(PermissionError):
                index.bind(record, tenant_id=tenant, incident_id=incident)
            with self.assertRaises(PermissionError):
                index.get(evidence_id, tenant_id=tenant, incident_id=incident)
        with self.assertRaises(PermissionError):
            index.bind(replay(verified_member(), candidate_id="O2-LSASS01-HOST"),
                       tenant_id="SYN-TENANT", incident_id="SYN-I1")
        with self.assertRaises(ReplayError):
            index.bind(replace(record, raw_bytes=b"tampered"),
                       tenant_id="SYN-TENANT", incident_id="SYN-I1")
        changed_raw = b'{"event":2}\n'
        changed_locator = replace(record.locator, raw_sha256=digest(changed_raw))
        changed = replace(record, locator=changed_locator, raw_bytes=changed_raw,
                          source_id_preview=preview_source_id(changed_locator.source_payload()))
        with self.assertRaisesRegex(ReplayError, "duplicate_locator_with_changed_source"):
            index.bind(changed, tenant_id="SYN-TENANT", incident_id="SYN-I1")


if __name__ == "__main__":
    unittest.main()
