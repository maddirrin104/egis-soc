"""Source inventory and pending-membership tests on synthetic XML only."""

import hashlib
import json
import unittest

from egis_soc.integrity import canonical_bytes
from egis_soc.pds01_owner_review import (
    build_artifact_inventory, load_inventory, proposed_membership,
    propose_atomic_field_claim,
)


def event(record_id: int, *, host: str = "SYN-HOST", code: int = 1) -> bytes:
    return (
        '<Event><System><Provider Name="Microsoft-Windows-Sysmon"/>'
        f'<EventID>{code}</EventID>'
        '<TimeCreated SystemTime="2026-01-01T00:00:01Z"/>'
        f'<Computer>{host}</Computer>'
        '<Channel>Microsoft-Windows-Sysmon/Operational</Channel>'
        f'<EventRecordID>{record_id}</EventRecordID></System>'
        '<EventData><Data Name="Image">C:\\Synthetic\\demo.exe</Data></EventData>'
        '</Event>'
    ).encode()


class Pds01OwnerInventoryTests(unittest.TestCase):
    def test_exhaustive_exact_byte_inventory_is_pending(self):
        raw = event(1) + b"\n" + event(2, host="SYN-OTHER", code=3) + b"\r\n"
        digest = hashlib.sha256(raw).hexdigest()
        summary, content = build_artifact_inventory(
            raw, artifact_key="S05-01", group_key="S05",
            repository_path="datasets/malware/dcrat/dcrat_explorer_url/sysmon.log",
            artifact_sha256=digest, audit_head_sha256="a" * 64)
        rows = load_inventory(content, expected_sha256=hashlib.sha256(content).hexdigest(),
                              artifact_key="S05-01")
        self.assertEqual(summary["record_count"], 2)
        self.assertEqual(summary["host_counts"], {"SYN-HOST": 1, "SYN-OTHER": 1})
        self.assertEqual(summary["event_code_counts"], {"1": 1, "3": 1})
        self.assertEqual([item["locator"]["byte_offset"] for item in rows],
                         [0, len(event(1) + b"\n")])
        self.assertEqual(sum(item["locator"]["byte_length"] for item in rows), len(raw))
        self.assertTrue(all(item["proposed_membership"] == "UNDECIDED" for item in rows))
        self.assertTrue(all(item["source_ref"].startswith("PDS01-LOC3-") for item in rows))

    def test_hash_and_locator_tampering_rejected(self):
        raw = event(1) + b"\n"
        digest = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError, "review_artifact_hash_mismatch"):
            build_artifact_inventory(raw, artifact_key="S05-01", group_key="S05",
                                     repository_path="fixture", artifact_sha256="0" * 64,
                                     audit_head_sha256="a" * 64)
        _, content = build_artifact_inventory(
            raw, artifact_key="S05-01", group_key="S05", repository_path="fixture",
            artifact_sha256=digest, audit_head_sha256="a" * 64)
        with self.assertRaisesRegex(ValueError, "inventory_hash_mismatch"):
            load_inventory(content, expected_sha256="0" * 64, artifact_key="S05-01")
        changed = json.loads(content)
        changed["locator"]["byte_offset"] = 7
        altered = canonical_bytes(changed) + b"\n"
        with self.assertRaisesRegex(ValueError, "inventory_locator_mismatch"):
            load_inventory(altered, expected_sha256=hashlib.sha256(altered).hexdigest(),
                           artifact_key="S05-01")

    def test_explicit_window_and_host_rule_keeps_every_row_accounted_for(self):
        raw = event(1) + b"\n" + event(2, host="SYN-OTHER") + b"\n"
        digest = hashlib.sha256(raw).hexdigest()
        _, content = build_artifact_inventory(
            raw, artifact_key="S05-01", group_key="S05", repository_path="fixture",
            artifact_sha256=digest, audit_head_sha256="a" * 64)
        rows = load_inventory(content, expected_sha256=hashlib.sha256(content).hexdigest(),
                              artifact_key="S05-01")
        rule = dict(group_key="S05", start_utc="2026-01-01T00:00:01+00:00",
                    end_utc="2026-01-01T00:00:01+00:00",
                    included_hosts=frozenset({"SYN-HOST"}))
        self.assertEqual([proposed_membership(row, **rule) for row in rows],
                         ["PROPOSED_INCLUDE", "PROPOSED_EXCLUDE_HOST"])
        with self.assertRaisesRegex(ValueError, "invalid_membership_rule"):
            proposed_membership(rows[0], **(rule | {"start_utc": "2026-01-02T00:00:00+00:00"}))

    def test_atomic_claim_is_only_an_unreviewed_direct_observation(self):
        raw = event(1) + b"\n"
        digest = hashlib.sha256(raw).hexdigest()
        _, content = build_artifact_inventory(
            raw, artifact_key="S05-01", group_key="S05", repository_path="fixture",
            artifact_sha256=digest, audit_head_sha256="a" * 64)
        row = load_inventory(content,
                             expected_sha256=hashlib.sha256(content).hexdigest(),
                             artifact_key="S05-01")[0]
        proposal = propose_atomic_field_claim(row, field="Image")
        self.assertEqual(proposal["proposed_label"], "supported")
        self.assertEqual(proposal["human_label"], "UNREVIEWED")
        self.assertEqual(proposal["gold_status"], "NOT_GOLD")
        self.assertEqual(proposal["source_ref"], row["source_ref"])
        with self.assertRaises(ValueError):
            propose_atomic_field_claim(row, field="DestinationIp")
        changed = row | {"event_fields": {"CommandLine": 'fixture -p "secret"'}}
        with self.assertRaisesRegex(ValueError, "unsafe_or_truncated"):
            propose_atomic_field_claim(changed, field="CommandLine")


if __name__ == "__main__":
    unittest.main()
