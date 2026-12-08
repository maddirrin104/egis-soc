"""Private worklist checks on generated XML only."""

import hashlib
import json
import unittest

from egis_soc.integrity import canonical_bytes
from egis_soc.scenario_review_packet import (
    build_artifact_review_packet, validate_artifact_review_packet,
)


def fixture():
    rows = []
    for number in range(1, 6):
        rows.append((
            '<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
            '<EventID>1</EventID>'
            f'<TimeCreated SystemTime="2026-01-01T00:00:0{number}Z"/>'
            '<Computer>SYN-HOST</Computer>'
            '<Channel>Microsoft-Windows-Sysmon/Operational</Channel>'
            f'<EventRecordID>{number}</EventRecordID></System></Event>\n'
        ).encode())
    raw = b"".join(rows)
    raw_sha = hashlib.sha256(raw).hexdigest()
    packet = build_artifact_review_packet(
        raw, artifact_key="S05-01", group_key="S05",
        repository_path="datasets/malware/dcrat/dcrat_explorer_url/sysmon.log",
        artifact_sha256=raw_sha, audit_head_sha256="a" * 64)
    return raw_sha, canonical_bytes(packet) + b"\n"


class ReviewPacketTests(unittest.TestCase):
    def test_valid_proposals_are_still_not_gold(self):
        raw_sha, content = fixture()
        summary = validate_artifact_review_packet(
            content, trusted_sha256=hashlib.sha256(content).hexdigest(),
            artifact_key="S05-01", group_key="S05", artifact_sha256=raw_sha)
        self.assertEqual(summary["candidate_proposal_count"], 5)
        self.assertEqual(summary["gold_status"], "NOT_GOLD")

    def test_wrong_hash_cross_source_and_forged_review_fail(self):
        raw_sha, content = fixture()
        digest = hashlib.sha256(content).hexdigest()
        for change in ({"trusted_sha256": "0" * 64},
                       {"artifact_key": "S01-01"},
                       {"group_key": "S01"}):
            args = dict(trusted_sha256=digest, artifact_key="S05-01",
                        group_key="S05", artifact_sha256=raw_sha)
            args.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_artifact_review_packet(content, **args)
        altered = json.loads(content)
        altered["owner_review_status"] = "APPROVED"
        changed = canonical_bytes(altered) + b"\n"
        with self.assertRaisesRegex(ValueError, "invalid_review_packet_status"):
            validate_artifact_review_packet(
                changed, trusted_sha256=hashlib.sha256(changed).hexdigest(),
                artifact_key="S05-01", group_key="S05", artifact_sha256=raw_sha)

    def test_changed_locator_and_duplicate_proposal_fail(self):
        raw_sha, content = fixture()
        for mode in ("locator", "duplicate"):
            altered = json.loads(content)
            if mode == "locator":
                altered["candidate_proposals"][0]["exact_locator"]["ordinal"] = 99
            else:
                altered["candidate_proposals"][1] = altered["candidate_proposals"][0]
            changed = canonical_bytes(altered) + b"\n"
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                validate_artifact_review_packet(
                    changed, trusted_sha256=hashlib.sha256(changed).hexdigest(),
                    artifact_key="S05-01", group_key="S05", artifact_sha256=raw_sha)


if __name__ == "__main__":
    unittest.main()
