"""Synthetic owner response validation; no project source is approved."""

import copy
import hashlib
import io
import csv
import json
import tempfile
import unittest
from pathlib import Path

from egis_soc.pds01_owner_response import validate_combined_owner_response
from egis_soc.pds01.pds01_fixed_population import FIXED_SHA256, MANIFEST_SHA256
from egis_soc.public_pilot_intake import Artifact, _canonical


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class OwnerResponseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.private = Path(temporary.name)
        (self.private / "rights.txt").write_bytes(b"synthetic owner review")
        self.ref = "PDS01-LOC3-" + "A" * 52
        self.path = "datasets/malware/dcrat/dcrat_explorer_url/sysmon.log"
        self.artifact = Artifact("S01-01", self.path, "c" * 64, 100)
        member = io.StringIO(newline="")
        writer = csv.writer(member, delimiter="\t", lineterminator="\n")
        writer.writerow(("source_key", "ordinal", "byte_offset", "byte_length",
                         "raw_sha256", "proposed_membership",
                         "provisional_source_ref"))
        writer.writerow(("S01-01", 1, 0, 100, "d" * 64,
                         "PROPOSED_INCLUDE", self.ref))
        self.membership = member.getvalue().encode("utf-8-sig")
        self.template = {
            "version": "pds01-combined-owner-response-1",
            "review_mode": "solo_owner", "owner_id": None,
            "completed_at_utc": None, "source_audit_sequence": 75,
            "source_audit_head_sha256": "e" * 64,
            "source_review_package_sha256": "a" * 64,
            "candidate_boundary_set_sha256": "b" * 64,
            "selected_pair_package_sha256": "f" * 64,
            "source_decisions": [], "pair_decisions": [],
            "critical_fact_decisions": [],
            "production_real_ids_allocated": False,
            "accepted_pilots": 0,
        }
        for number in range(1, 11):
            group = f"S{number:02d}"
            self.template["source_decisions"].append({
                "scenario": group, "decision": None,
                "reviewer_id": None, "reviewed_at_utc": None,
                "rights_evidence_ref": None, "rights_evidence_sha256": None,
                "rights_status": None, "privacy_status": None,
                "notices_status": None, "tenant_id": None,
                "incident_id": None, "triage_anchor_source_ref": None,
                "proposed_start_utc": "2026-01-01T00:00:00+00:00",
                "proposed_end_utc": "2026-01-01T00:00:02+00:00",
                "reviewed_start_utc": None, "reviewed_end_utc": None,
                "boundary_action": None, "membership_action": None,
                "membership_manifest_sha256": sha(self.membership),
                "missing_telemetry_disposition": None,
                "lineage_overlap_disposition": None,
                "original_run_id": "UNKNOWN",
                "lineage_component": "PDS01-ATTACK_RANGE-UNRESOLVED",
                "partition": "train", "rationale": None,
                "artifacts": ([{
                    "artifact_key": "S01-01", "artifact_path": self.path,
                    "artifact_sha256": self.artifact.sha256,
                    "artifact_size": self.artifact.size,
                    "candidate_boundary_manifest_sha256": "b" * 64,
                    "proposed_included_record_count": 1,
                }] if group == "S01" else []),
            })
            for index in range(1, 6):
                self.template["pair_decisions"].append({
                    "pair_id": f"{group}-PAIR-{index}", "scenario": group,
                    "fixed_source_ref": self.ref,
                    "ai_proposed_label": "supported", "decision": None,
                    "human_label": None, "criticality": None,
                    "observability": None, "rationale": None,
                    "reviewed_at_utc": None,
                })
            for index in range(1, 3):
                self.template["critical_fact_decisions"].append({
                    "fact_id": f"{group}-FACT-{index}", "scenario": group,
                    "fixed_source_ref": self.ref, "decision": None,
                    "criticality": None, "observability": None,
                    "rationale": None, "reviewed_at_utc": None,
                })
        self.response = copy.deepcopy(self.template)
        self.response["owner_id"] = "Minh An"
        self.response["completed_at_utc"] = "2026-01-03T00:00:00+00:00"
        for source in self.response["source_decisions"]:
            source["decision"] = "PENDING"
            source["reviewer_id"] = "Minh An"
            source["reviewed_at_utc"] = "2026-01-02T00:00:00+00:00"
            source["rationale"] = "synthetic fixture pending"
        first = self.response["source_decisions"][0]
        first.update({
            "decision": "APPROVE_D020",
            "rights_evidence_ref": "rights.txt",
            "rights_evidence_sha256": sha(b"synthetic owner review"),
            "rights_status": "A_DEVELOPMENT_LOCAL_VERIFIED",
            "privacy_status": "REVIEWED_LOCAL_ONLY",
            "notices_status": "RETAINED", "tenant_id": "SYN-TENANT",
            "incident_id": "SYN-INCIDENT",
            "triage_anchor_source_ref": self.ref,
            "reviewed_start_utc": first["proposed_start_utc"],
            "reviewed_end_utc": first["proposed_end_utc"],
            "boundary_action": "ACCEPT_PROPOSAL",
            "membership_action": "ACCEPT_PROPOSAL",
            "missing_telemetry_disposition": "synthetic missing evidence noted",
            "lineage_overlap_disposition": "one dev-only lineage component",
            "rationale": "synthetic fixture approved only",
        })
        for item in (*self.response["pair_decisions"],
                     *self.response["critical_fact_decisions"]):
            item["decision"] = "PENDING"
        pair = self.response["pair_decisions"][0]
        pair.update({"decision": "ACCEPT", "human_label": "supported",
                     "criticality": "medium", "observability": "source event",
                     "rationale": "synthetic direct observation",
                     "reviewed_at_utc": "2026-01-02T00:01:00+00:00"})
        fact = self.response["critical_fact_decisions"][0]
        fact.update({"decision": "ACCEPT", "criticality": "medium",
                     "observability": "source event",
                     "rationale": "synthetic observed field",
                     "reviewed_at_utc": "2026-01-02T00:01:00+00:00"})

    def validate(self, response):
        raw = _canonical(response)
        template = _canonical(self.template)
        return validate_combined_owner_response(
            raw, trusted_response_sha256=sha(raw),
            template_raw=template, trusted_template_sha256=sha(template),
            current_custody_head_sha256="e" * 64,
            private_root=self.private,
            source_artifacts={"S01-01": self.artifact},
            candidate_boundary_sha256={"S01-01": "b" * 64},
            membership_bytes_by_group={"S01": self.membership})

    def test_one_approved_source_derives_only_its_artifact_grant(self):
        result = self.validate(self.response)
        self.assertEqual(result.approved_sources, ("S01",))
        self.assertEqual(len(result.pending_sources), 9)
        self.assertEqual(result.approved_pair_count, 1)
        self.assertEqual(result.approved_fact_count, 1)
        self.assertEqual(set(result.derived_grants), {"S01-01"})
        pretty = json.dumps(self.response, indent=2).encode("utf-8")
        template = _canonical(self.template)
        formatted = validate_combined_owner_response(
            pretty, trusted_response_sha256=sha(pretty),
            template_raw=template, trusted_template_sha256=sha(template),
            current_custody_head_sha256="e" * 64,
            private_root=self.private,
            source_artifacts={"S01-01": self.artifact},
            candidate_boundary_sha256={"S01-01": "b" * 64},
            membership_bytes_by_group={"S01": self.membership})
        self.assertEqual(formatted.approved_sources, ("S01",))

    def test_blank_and_changed_evidence_fail(self):
        with self.assertRaises(PermissionError):
            self.validate(self.template)
        for change in ("artifact", "pair", "rights"):
            response = copy.deepcopy(self.response)
            if change == "artifact":
                response["source_decisions"][0]["artifacts"][0]["artifact_sha256"] = "0" * 64
            elif change == "pair":
                response["pair_decisions"][0]["fixed_source_ref"] = "PDS01-LOC3-" + "B" * 52
            else:
                response["source_decisions"][0]["rights_evidence_sha256"] = "0" * 64
            with self.subTest(change=change), self.assertRaises(PermissionError):
                self.validate(response)

    def test_historical_review_head_can_bind_grant_to_verified_current_head(self):
        response_raw = _canonical(self.response)
        template_raw = _canonical(self.template)
        result = validate_combined_owner_response(
            response_raw, trusted_response_sha256=sha(response_raw),
            template_raw=template_raw, trusted_template_sha256=sha(template_raw),
            current_custody_head_sha256="9" * 64,
            verified_review_head_sha256="e" * 64,
            private_root=self.private, source_artifacts={"S01-01": self.artifact},
            candidate_boundary_sha256={"S01-01": "b" * 64},
            membership_bytes_by_group={"S01": self.membership})
        self.assertEqual(json.loads(result.derived_grants["S01-01"])[
            "custody_head_sha256"], "9" * 64)

    def test_versioned_population_requires_exact_binding_and_actual_review_fields(self):
        template = copy.deepcopy(self.template)
        template["version"] = "pds01-combined-owner-response-2"
        template["fixed_population_manifest_sha256"] = MANIFEST_SHA256
        template["fixed_population_sha256"] = FIXED_SHA256
        for pair in template["pair_decisions"]:
            pair["evidence_viewed"] = None
        for fact in template["critical_fact_decisions"]:
            fact.update({"candidate_fact": "synthetic observed field",
                         "evidence_id": "SYN-EV-1", "raw_sha256": "d" * 64,
                         "origin_source_first_id": None,
                         "support_status": None, "evidence_viewed": None})
        response = copy.deepcopy(template)
        response["owner_id"] = "Minh An"
        response["completed_at_utc"] = "2026-01-03T00:00:00+00:00"
        for number, source in enumerate(response["source_decisions"], 1):
            source.update({"decision": "APPROVE_D020", "reviewer_id": "Minh An",
                           "reviewed_at_utc": "2026-01-02T00:00:00+00:00",
                           "rights_evidence_ref": "rights.txt",
                           "rights_evidence_sha256": sha(b"synthetic owner review"),
                           "rights_status": "A_DEVELOPMENT_LOCAL_VERIFIED",
                           "privacy_status": "REVIEWED_LOCAL_ONLY",
                           "notices_status": "RETAINED",
                           "tenant_id": "SYN-SCOPE", "incident_id": f"SYN-{number}",
                           "triage_anchor_source_ref": self.ref,
                           "reviewed_start_utc": source["proposed_start_utc"],
                           "reviewed_end_utc": source["proposed_end_utc"],
                           "boundary_action": "ACCEPT_PROPOSAL",
                           "membership_action": "ACCEPT_PROPOSAL",
                           "missing_telemetry_disposition": "synthetic fixture",
                           "lineage_overlap_disposition": "synthetic fixture",
                           "rationale": "synthetic fixture"})
        for pair in response["pair_decisions"]:
            pair.update({"decision": "ACCEPT", "human_label": "supported",
                         "criticality": "medium", "observability": "observable",
                         "rationale": "synthetic evidence inspected",
                         "reviewed_at_utc": "2026-01-02T00:01:00+00:00",
                         "evidence_viewed": True})
        for fact in response["critical_fact_decisions"]:
            fact.update({"decision": "ACCEPT", "criticality": "medium",
                         "observability": "observable", "support_status": "supported",
                         "rationale": "synthetic evidence inspected",
                         "reviewed_at_utc": "2026-01-02T00:01:00+00:00",
                         "evidence_viewed": True})

        def check(value):
            raw = _canonical(value)
            pinned = _canonical(template)
            return validate_combined_owner_response(
                raw, trusted_response_sha256=sha(raw),
                template_raw=pinned, trusted_template_sha256=sha(pinned),
                current_custody_head_sha256="e" * 64,
                private_root=self.private,
                source_artifacts={"S01-01": self.artifact},
                candidate_boundary_sha256={"S01-01": "b" * 64},
                membership_bytes_by_group={f"S{i:02d}": self.membership
                                           for i in range(1, 11)})

        result = check(response)
        self.assertEqual(result.approved_pair_count, 50)
        self.assertEqual(result.approved_fact_count, 20)
        for field, value in (("raw_sha256", "0" * 64),
                             ("evidence_id", "SYN-EV-OTHER"),
                             ("fact_id", "SYN-CHANGED")):
            changed = copy.deepcopy(response)
            changed["critical_fact_decisions"][0][field] = value
            with self.subTest(field=field), self.assertRaises(PermissionError):
                check(changed)
        for target, field, value in (("pair_decisions", "evidence_viewed", False),
                                     ("critical_fact_decisions", "evidence_viewed", False),
                                     ("critical_fact_decisions", "support_status", "insufficient")):
            changed = copy.deepcopy(response)
            changed[target][0][field] = value
            with self.subTest(target=target, field=field), self.assertRaises(PermissionError):
                check(changed)
        changed = copy.deepcopy(response)
        changed["pair_decisions"][0]["decision"] = "PENDING"
        with self.assertRaisesRegex(PermissionError,
                                    "active_population_owner_review_incomplete"):
            check(changed)


if __name__ == "__main__":
    unittest.main()
