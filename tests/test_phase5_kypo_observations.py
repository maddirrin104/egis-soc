import gzip
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from phase5_kypo_observations import AUTH_RELATION, run
from test_phase5_kypo_qualification import XML
from phase5_kypo_qualification import ROOT
import tarfile


def record(code, seconds, number, segment="segment-redacted"):
    system = XML.replace("4625", str(code)).replace("RecordID>1", f"RecordID>{number}")
    system = system.replace("10:00:02", f"10:00:{seconds:02}")
    event_data = (
        '<EventData><Data Name="TargetUserName">account-redacted</Data>'
        '<Data Name="TargetDomainName">domain-redacted</Data></EventData>'
    )
    return (json.dumps({
        "timestamp": 1552989600000 + seconds * 1000,
        "orig_timestamp": f"2019-03-19T10:00:{seconds:02}+00:00",
        "host": {"name": "host-redacted"}, "host_ip": "192.0.2.1",
        "beat": {"hostname": "beat-redacted"}, "exercise_segment": segment,
        "xml": system.replace("<RenderingInfo/>", event_data),
    }) + "\n").encode()


def archive(path, records):
    decoded = b"".join(records)
    with tarfile.open(path, "w:gz") as tar:
        directory = tarfile.TarInfo(ROOT)
        directory.type = tarfile.DIRTYPE
        tar.addfile(directory)
        for name in ("data.json.gz", "dictionary.yml", "schema.ddl", "schema.jsch"):
            body = gzip.compress(decoded) if name.endswith(".gz") else b"{}"
            info = tarfile.TarInfo(f"{ROOT}/{name}")
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    return hashlib.sha256(path.read_bytes()).hexdigest(), decoded


class KypoObservationTests(unittest.TestCase):
    def test_resume_preserves_bound_auth_evidence_and_full_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.tgz"
            out = Path(tmp) / "out"
            rows = [record(4625, 2, 1), record(4624, 5, 2)]
            sha, decoded = archive(source, rows)
            with patch("phase5_kypo_observations.MAX_INSPECTED_BYTES", len(rows[0])):
                first = run(source, sha, out, len(decoded), 1)
                self.assertFalse(first["complete"])
                self.assertEqual(first["processed_bytes"], len(rows[0]))
                self.assertFalse((out / "kypo-observations.json").exists())
                result = run(source, sha, out, len(decoded), 3)
            self.assertTrue(result["complete"])
            receipt = json.loads((out / "kypo-observations.json").read_bytes())
            locators = receipt["observations"]["day_1"][AUTH_RELATION]
            self.assertEqual([row["decoded_offset"] for row in locators], [0, len(rows[0])])
            self.assertEqual([row["line"] for row in locators], [1, 2])
            self.assertEqual(receipt["decoded_member_sha256"], hashlib.sha256(decoded).hexdigest())
            self.assertNotIn("account-redacted", repr(receipt))
            self.assertEqual(receipt["admitted_bundles"], 0)
            with self.assertRaisesRegex(ValueError, "already exists"):
                run(source, sha, out, len(decoded), 1)

    def test_relation_never_combines_disjoint_declared_segments(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.tgz"
            out = Path(tmp) / "out"
            sha, decoded = archive(source, [record(4625, 2, 1), record(4624, 5, 2, "different")])
            run(source, sha, out, len(decoded), 4)
            receipt = json.loads((out / "kypo-observations.json").read_bytes())
            self.assertNotIn(AUTH_RELATION, receipt["observations"]["day_1"])
            self.assertEqual(len(receipt["observations"]["day_1"]), 2)

    def test_wrong_bound_or_checkpoint_prefix_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.tgz"
            out = Path(tmp) / "out"
            sha, decoded = archive(source, [record(4625, 2, 1), record(4624, 5, 2)])
            with self.assertRaisesRegex(ValueError, "exceeds acquisition-specific limit"):
                run(source, sha, out, len(decoded) - 1, 2)
            with patch("phase5_kypo_observations.MAX_INSPECTED_BYTES", len(decoded) // 2):
                run(source, sha, out, len(decoded), 1)
            checkpoint = out / "kypo-checkpoint.json"
            state = json.loads(checkpoint.read_bytes())
            state["prefix_sha256"] = "0" * 64
            checkpoint.write_text(json.dumps(state))
            with self.assertRaisesRegex(ValueError, "checkpoint prefix digest mismatch"):
                run(source, sha, out, len(decoded), 2)
            self.assertFalse((out / "kypo-observations.json").exists())
