"""Synthetic D-021 proposal vectors; no real identity allocator or source use."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import struct
import tempfile
import unicodedata
import unittest
import zipfile
from pathlib import Path

from egis_soc.integrity import canonical_bytes
from egis_soc.o5_adapter import O5AdapterError, _member_bytes, _pcap_records


_SOURCE_KEYS = frozenset({
    "policy_version", "candidate_id", "repository", "artifact_path",
    "upstream_revision", "artifact_sha256", "member_name", "member_sha256",
    "record_kind", "ordinal", "byte_offset", "byte_length", "raw_sha256",
})
_SCOPED_KEYS = frozenset({
    "policy_version", "source_event_key", "tenant_id", "incident_id",
})
_HASH = re.compile(r"[0-9a-f]{64}\Z")


def _path(value: str) -> str:
    """Test-only interpretation of the proposed path rule."""

    if type(value) is not str:
        raise ValueError("path must be text")
    value = unicodedata.normalize("NFC", value)
    if (not value or value.startswith("/") or "\\" in value or "%" in value
            or ":" in value or "?" in value or "#" in value
            or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value)
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ValueError("unsafe or ambiguous path")
    return value


def _identity_bytes(payload: dict[str, object], *, source: bool) -> bytes:
    """Test-only strict preimage validation before existing canonical_bytes."""

    expected = _SOURCE_KEYS if source else _SCOPED_KEYS
    if type(payload) is not dict or set(payload) != expected:
        raise ValueError("identity fields differ from the fixed schema")
    normalized: dict[str, object] = {}
    for key, value in payload.items():
        if type(value) is str:
            value = unicodedata.normalize("NFC", value)
            if not value or value != value.strip() or any(
                    0xD800 <= ord(char) <= 0xDFFF for char in value):
                raise ValueError("invalid identity text")
        elif type(value) is int:
            if value < 0:
                raise ValueError("negative identity integer")
        elif value is not None or key not in {"member_name", "member_sha256"}:
            raise ValueError("identity allows only text, exact integers and member nulls")
        normalized[key] = value
    if normalized["policy_version"] != "real-evidence-identity-v1":
        raise ValueError("unknown identity version")
    if source:
        if (normalized["repository"] != "github.com/otrf/security-datasets"
                or type(normalized["upstream_revision"]) is not str
                or not re.fullmatch(r"[0-9a-f]{40}", normalized["upstream_revision"])
                or normalized["record_kind"] not in {"jsonl_line", "xml_record", "pcap_packet"}
                or (normalized["member_name"] is None) != (normalized["member_sha256"] is None)
                or type(normalized["ordinal"]) is not int or normalized["ordinal"] < 1
                or type(normalized["byte_offset"]) is not int
                or type(normalized["byte_length"]) is not int or normalized["byte_length"] < 1):
            raise ValueError("source identity scope or locator is invalid")
        normalized["artifact_path"] = _path(normalized["artifact_path"])  # type: ignore[arg-type]
        if normalized["member_name"] is not None:
            normalized["member_name"] = _path(normalized["member_name"])  # type: ignore[arg-type]
        for key in ("artifact_sha256", "raw_sha256", "member_sha256"):
            value = normalized[key]
            if value is not None and (type(value) is not str or not _HASH.fullmatch(value)):
                raise ValueError("source digest must be lowercase full SHA-256")
    return canonical_bytes(normalized)


def _test_vector_id(prefix: str, content: bytes) -> str:
    digest = hashlib.sha256(content).digest()
    return prefix + base64.b32encode(digest).decode("ascii").rstrip("=")


def _jsonl_slices(blob: bytes) -> tuple[tuple[int, int, bytes], ...]:
    """Return one-based ordinal, zero-based offset, exact bytes, without text IO."""

    result = []
    offset = 0
    while offset < len(blob):
        next_lf = blob.find(b"\n", offset)
        end = len(blob) if next_lf < 0 else next_lf + 1
        result.append((len(result) + 1, offset, blob[offset:end]))
        offset = end
    return tuple(result)


def _framed_xml_slices(blob: bytes, boundaries: tuple[int, ...] | None) -> tuple[tuple[int, int, bytes], ...]:
    """Test-only standalone XML slicing; never infer boundaries from tags."""

    if not boundaries:
        raise ValueError("standalone XML requires explicit byte boundaries")
    result = []
    offset = 0
    for end in boundaries:
        if type(end) is not int or end <= offset or end > len(blob):
            raise ValueError("invalid XML boundary")
        result.append((len(result) + 1, offset, blob[offset:end]))
        offset = end
    if offset != len(blob):
        raise ValueError("XML boundaries do not cover the exact source")
    return tuple(result)


def _verify_synthetic_chain(directory: Path, separately_pinned_head: str) -> None:
    previous = None
    paths = sorted(directory.iterdir())
    if not paths:
        raise ValueError("audit chain is empty")
    for sequence, path in enumerate(paths, 1):
        content = path.read_bytes()
        event = json.loads(content)
        digest = hashlib.sha256(content).hexdigest()
        if (content != canonical_bytes(event) or path.name != f"{sequence:06d}-{digest}.json"
                or event["sequence"] != sequence or event["predecessor_sha256"] != previous):
            raise ValueError("audit event changed, forked or lost its predecessor")
        previous = digest
    if previous != separately_pinned_head:
        raise ValueError("audit head is stale or changed")


class D021SyntheticSpecVectors(unittest.TestCase):
    def test_canonical_json_utf8_nfc_null_integer_and_rejected_ambiguity(self):
        content = canonical_bytes({"e\u0301": "Cafe\u0301", "z": None, "a": 7})
        self.assertEqual(content, b'{"a":7,"z":null,"\xc3\xa9":"Caf\xc3\xa9"}')
        self.assertEqual(hashlib.sha256(content).hexdigest(),
                         "5e1df8d1de99c945990b7af198a239afd93899b38df3650ffc5abd599ad08613")
        with self.assertRaises(ValueError):
            canonical_bytes({"e\u0301": 1, "\u00e9": 2})
        for value in (1.0, float("nan"), True, [], {"nested": 1}):
            payload = self._source_payload(b"row\n") | {"ordinal": value}
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                _identity_bytes(payload, source=True)
        with self.assertRaises(ValueError):
            _identity_bytes(self._source_payload(b"row\n") | {"extra": "x"}, source=True)
        with self.assertRaises(ValueError):
            _identity_bytes(self._source_payload(b"row\n") | {"candidate_id": "\ud800"}, source=True)
        missing_optional = self._source_payload(b"row\n")
        missing_optional.pop("member_name")
        with self.assertRaises(ValueError):
            _identity_bytes(missing_optional, source=True)
        with self.assertRaises(ValueError):
            _identity_bytes(self._source_payload(b"row\n") | {"record_kind": "pcapng"}, source=True)
        with self.assertRaises(ValueError):
            _identity_bytes(self._source_payload(b"row\n") | {"raw_sha256": "A" * 64}, source=True)

    @staticmethod
    def _source_payload(raw: bytes, *, ordinal: int = 1, offset: int = 0) -> dict[str, object]:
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
            "ordinal": ordinal,
            "byte_offset": offset,
            "byte_length": len(raw),
            "raw_sha256": hashlib.sha256(raw).hexdigest(),
        }

    def test_jsonl_lf_crlf_final_line_and_repeated_bytes(self):
        blob = b'{"x":1}\n{"x":1}\r\n{"x":1}'
        records = _jsonl_slices(blob)
        self.assertEqual(records, (
            (1, 0, b'{"x":1}\n'),
            (2, 8, b'{"x":1}\r\n'),
            (3, 17, b'{"x":1}'),
        ))
        self.assertEqual(_jsonl_slices(blob), records)
        self.assertEqual(_jsonl_slices(b"a\n"), ((1, 0, b"a\n"),))
        self.assertEqual(_jsonl_slices(b""), ())
        first = self._source_payload(records[0][2])
        self.assertEqual(_identity_bytes(first, source=True), _identity_bytes(dict(first), source=True))
        first_id = _test_vector_id("REAL-SRC1-", _identity_bytes(first, source=True))
        self.assertEqual(first_id, _test_vector_id("REAL-SRC1-", _identity_bytes(first, source=True)))
        self.assertEqual(len(first_id), 62)
        second = self._source_payload(records[1][2], ordinal=2, offset=8)
        self.assertNotEqual(first_id, _test_vector_id("REAL-SRC1-", _identity_bytes(second, source=True)))
        duplicates = _jsonl_slices(b"same\nsame\n")
        self.assertEqual(hashlib.sha256(duplicates[0][2]).digest(),
                         hashlib.sha256(duplicates[1][2]).digest())
        duplicate_ids = [
            _test_vector_id("REAL-SRC1-", _identity_bytes(
                self._source_payload(raw, ordinal=ordinal, offset=offset), source=True))
            for ordinal, offset, raw in duplicates
        ]
        self.assertNotEqual(*duplicate_ids)

    def test_scoped_id_binds_one_tenant_and_incident(self):
        source_bytes = _identity_bytes(self._source_payload(b"synthetic\n"), source=True)
        source_key = _test_vector_id("REAL-SRC1-", source_bytes)
        self.assertEqual(hashlib.sha256(source_bytes).hexdigest(),
                         "417bb7cc7c0115e7e0c16a7bff665eacb4dac47e472c7e4d2424ea1247b8988e")
        self.assertEqual(source_key,
                         "REAL-SRC1-IF53PTD4AEK6PYGBNJ576ZS6VS2NVRD6I4WH4TJEETVBER5YTCHA")
        payload = dict(policy_version="real-evidence-identity-v1",
                       source_event_key=source_key, tenant_id="SYN-TENANT",
                       incident_id="SYN-INCIDENT")
        evidence_id = _test_vector_id("REAL-EV1-", _identity_bytes(payload, source=False))
        self.assertEqual(evidence_id,
                         "REAL-EV1-OUVI33N7XXCZ4SV6AW64E6TFIQMUJ7USCWN75LYPJCHE4OYH332Q")
        self.assertEqual(len(evidence_id), 61)
        self.assertEqual(evidence_id, _test_vector_id("REAL-EV1-", _identity_bytes(dict(payload), source=False)))
        self.assertNotEqual(evidence_id, _test_vector_id("REAL-EV1-", _identity_bytes(
            payload | {"tenant_id": "OTHER-TENANT"}, source=False)))
        self.assertNotEqual(evidence_id, _test_vector_id("REAL-EV1-", _identity_bytes(
            payload | {"incident_id": "OTHER-INCIDENT"}, source=False)))

    def test_path_rules_xml_outer_line_and_zip_member_bytes(self):
        self.assertEqual(_path("datasets/Cafe\u0301/sample.jsonl"), "datasets/Caf\u00e9/sample.jsonl")
        for path in ("/absolute", "a\\b", "a//b", "a/../b", "a/./b", "a%2Fb", "a?b", "a\x00b"):
            with self.subTest(path=repr(path)), self.assertRaises(ValueError):
                _path(path)
        raw = b'{"SyslogMessage":"<Event>A&B</Event>"}\r\n'
        self.assertEqual(_jsonl_slices(raw), ((1, 0, raw),))
        self.assertNotEqual(hashlib.sha256(raw).digest(),
                            hashlib.sha256(raw.replace(b"&", b"&amp;")).digest())
        # The XML view may be repaired for diagnosis, while source identity stays on raw.
        malformed_xml = b"<Event><bad"
        with self.assertRaises(ValueError):
            _framed_xml_slices(malformed_xml, None)
        self.assertEqual(_framed_xml_slices(malformed_xml, (len(malformed_xml),)),
                         ((1, 0, malformed_xml),))
        with self.assertRaises(ValueError):
            _framed_xml_slices(malformed_xml, (3,))
        buffer = io.BytesIO()
        info = zipfile.ZipInfo("synthetic.jsonl", date_time=(2020, 1, 1, 0, 0, 0))
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(info, raw)
        self.assertEqual(_member_bytes(buffer.getvalue(), "synthetic.jsonl"), raw)
        self.assertEqual(_jsonl_slices(_member_bytes(buffer.getvalue(), "synthetic.jsonl")),
                         ((1, 0, raw),))
        with self.assertRaises(O5AdapterError):
            _member_bytes(buffer.getvalue(), "../synthetic.jsonl")

    def test_classic_pcap_packet_slice_includes_record_header(self):
        global_header = b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 65535, 1)
        frame = b"\x00" * 12 + b"\x08\x06"  # synthetic non-IP Ethernet frame
        record = struct.pack("<IIII", 1, 2, len(frame), len(frame)) + frame
        blob = global_header + record + record
        args = dict(candidate_id="SYN-TEST-A", manifest_sha="a" * 64,
                    archive_sha="b" * 64, member_name="synthetic.pcap", member_sha="c" * 64)
        packet_rows = _pcap_records(blob, **args)
        self.assertEqual([(item.locator.ordinal, item.locator.byte_offset,
                           item.locator.byte_length, item.raw_bytes) for item in packet_rows],
                         [(1, 24, 30, record), (2, 54, 30, record)])
        self.assertEqual(packet_rows[0].locator.raw_sha256, packet_rows[1].locator.raw_sha256)
        self.assertTrue(all(item.accepted for item in packet_rows))
        with self.assertRaises(O5AdapterError):
            _pcap_records(b"\x0a\x0d\x0d\x0a" + blob[4:], **args)  # PCAPNG unsupported
        self.assertEqual(_pcap_records(global_header + record[:-1], **args)[0].quarantine_reason,
                         "truncated_packet_record")

    def test_owner_head_is_separate_and_detects_tamper_or_staleness(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            events = root / "events"
            anchor = root / "owner-heads"
            events.mkdir()
            anchor.mkdir()
            predecessor = None
            for sequence in (1, 2):
                event = {"schema_version": "d021-synthetic-audit-1", "sequence": sequence,
                         "predecessor_sha256": predecessor, "actor_id": "SYN-OWNER",
                         "action": "review" if sequence == 1 else "correct"}
                content = canonical_bytes(event)
                predecessor = hashlib.sha256(content).hexdigest()
                with (events / f"{sequence:06d}-{predecessor}.json").open("xb") as stream:
                    stream.write(content)
            with (anchor / "head.txt").open("xb") as stream:
                stream.write(predecessor.encode("ascii"))
            _verify_synthetic_chain(events, (anchor / "head.txt").read_text("ascii"))
            with self.assertRaises(ValueError):
                _verify_synthetic_chain(events, "0" * 64)
            fork = {"schema_version": "d021-synthetic-audit-1", "sequence": 2,
                    "predecessor_sha256": "0" * 64, "actor_id": "SYN-OWNER", "action": "fork"}
            fork_bytes = canonical_bytes(fork)
            fork_hash = hashlib.sha256(fork_bytes).hexdigest()
            with (events / f"000002-{fork_hash}.json").open("xb") as stream:
                stream.write(fork_bytes)
            with self.assertRaises(ValueError):
                _verify_synthetic_chain(events, (anchor / "head.txt").read_text("ascii"))
            (events / f"000002-{fork_hash}.json").unlink()
            first = sorted(events.iterdir())[0]
            first.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                _verify_synthetic_chain(events, (anchor / "head.txt").read_text("ascii"))


if __name__ == "__main__":
    unittest.main()
