import gzip
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from phase5_kypo_qualification import MEMBER, NAMESPACE, ROOT, qualify, scan

XML = (
    f'<Event xmlns="{NAMESPACE[1:-1]}"><System>'
    '<Provider Name="Microsoft-Windows-Security-Auditing"/><Channel>Security</Channel>'
    '<EventID>4625</EventID><EventRecordID>1</EventRecordID><Computer>private-host</Computer>'
    '<TimeCreated SystemTime="2019-03-19T10:00:02.0000000Z"/>'
    '</System><RenderingInfo/></Event>'
)


def json_line(xml=XML):
    return (json.dumps({
        "timestamp": 1552989600000,
        "orig_timestamp": "2019-03-19T11:00:00+01:00",
        "host": {"name": "private-host"},
        "exercise_segment": "private-segment",
        "host_ip": "192.0.2.1",
        "xml": xml,
    }) + "\n").encode()


def fixture(path, extra_symlink=False):
    with tarfile.open(path, "w:gz") as archive:
        directory = tarfile.TarInfo(ROOT)
        directory.type = tarfile.DIRTYPE
        archive.addfile(directory)
        for name in ("dictionary.yml", "schema.ddl", "schema.jsch", "data.json.gz"):
            data = gzip.compress(json_line()) if name == "data.json.gz" else b"{}"
            info = tarfile.TarInfo(f"{ROOT}/{name}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
        if extra_symlink:
            info = tarfile.TarInfo("unexpected")
            info.type = tarfile.SYMTYPE
            info.linkname = "../escape"
            archive.addfile(info)
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Phase5KypoQualificationTest(unittest.TestCase):
    def test_prefix_does_not_count_partial_or_later_rows(self):
        raw = json_line()
        with patch("phase5_kypo_qualification.MAX_INSPECTED_BYTES", len(raw) * 2 - 1):
            result = scan(io.BytesIO(raw * 3))
        self.assertFalse(result["decoded_member_fully_inspected"])
        self.assertEqual(result["counts"]["framed_records"], 1)
        self.assertEqual(result["counts"]["decompressed_bytes"], len(raw))
        self.assertEqual(result["inspected_prefix_sha256"], hashlib.sha256(raw).hexdigest())

    def test_records_clock_difference_and_duplicate_locator_without_exporting_identifiers(self):
        raw = json_line()
        audit = scan(io.BytesIO(raw + raw + json_line("<!DOCTYPE Event>" + XML)))
        self.assertEqual(audit["counts"]["parsed_envelopes"], 3)
        self.assertEqual(audit["counts"]["parsed_xml_system"], 2)
        self.assertEqual(audit["counts"]["unparsed_xml_system"], 1)
        self.assertEqual(audit["counts"]["source_time_after_receipt_ms"], 2)
        self.assertEqual(audit["counts"]["exact_duplicate_line_occurrences"], 1)
        self.assertEqual(audit["counts"]["repeated_source_coordinate_occurrences"], 1)
        self.assertEqual(audit["central_receipt_windows"], {"day_1": 3})
        self.assertEqual(audit["review_only_source_fact_locators"]["LOGON_FAILURE_RECORDED"]["jsonl_line"], 1)
        self.assertNotIn("private-", repr(audit))

    def test_exact_archive_profile_and_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "export.tgz"
            sha = fixture(path)
            receipt = qualify(path, sha)
            self.assertEqual(receipt["member"], MEMBER)
            self.assertEqual(receipt["admission"], "HOLD")
            self.assertEqual(receipt["normalized_events"], 0)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                qualify(path, "0" * 64)
            sha = fixture(path, extra_symlink=True)
            with self.assertRaisesRegex(ValueError, "unexpected or non-regular"):
                qualify(path, sha)
