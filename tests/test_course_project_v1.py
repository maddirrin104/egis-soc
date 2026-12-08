"""Regression checks on the additive course scope; no telemetry or models loaded."""

from dataclasses import replace
import unittest

from course_rq12_v1 import (
    CourseNLI, CourseRequest, CourseRetriever, claim_row, connection_typed_check, make_request,
)
from course_socbed_v1 import DATASET, LINEAGE, ROLE, SURICATA, content_id, minimized_fields
from egis_soc.development_data import DevelopmentData


class CourseProjectTests(unittest.TestCase):
    def setUp(self):
        self.event = {"evidence_id": "member", "incident_id": "scope", "tenant_id": "tenant",
                      "source_ref": "exact:locator", "raw_sha256": "a" * 64, "host": "LABHOST-A",
                      "timestamp_utc": "2026-12-06T00:00:00+00:00", "event_id": 3,
                      "provider": "Sysmon", "channel": "Sysmon",
                      "event_data": {"Image": "agent.exe", "Initiated": "false"}}
        self.data = DevelopmentData("scope", "tenant", ROLE, LINEAGE, DATASET, "a" * 64, (self.event,))

    def test_join_excludes_only_publisher_detection_id(self):
        base = {"winlog": {"event_id": 3}}
        self.assertEqual(content_id(base), content_id(dict(base, pre_detection_id=42)))
        self.assertNotEqual(content_id(base), content_id({"winlog": {"event_id": 7}}))

    def test_projection_separates_parent_module_and_drops_sensitive_fields(self):
        projected = minimized_fields({"event_data": {"Image": r"C:\user\child.exe",
            "ParentImage": r"C:\user\parent.exe", "ImageLoaded": "module.dll",
            "CommandLine": "untrusted", "DestinationIp": "192.0.2.1", "Initiated": "FALSE"}})
        self.assertEqual(projected, {"Image": "child.exe", "ParentImage": "parent.exe",
                                     "ImageLoaded": "module.dll", "Initiated": "false"})
        self.assertIsNotNone(SURICATA.fullmatch(
            "[1:1234:1] publisher alert [Classification: example] [Priority: 1] {UDP} x -> y\n"))
        self.assertIsNone(SURICATA.fullmatch("free text"))

    def test_exact_binding_and_label_semantics(self):
        for event, field, value, expected in (
            (self.event, "Image", "agent.exe", "supported"),
            (self.event, "Image", "diff.exe", "contradicted"),
            (self.event, "ImageLoaded", "agent.exe", "insufficient"),
            (self.event, "Initiated", "true", "contradicted"),
            (dict(self.event, host="OTHER"), "Image", "agent.exe", "insufficient"),
            (dict(self.event, timestamp_utc="2000-01-01T00:00:00+00:00"),
             "Image", "agent.exe", "insufficient"),
        ):
            with self.subTest(field=field, value=value, expected=expected):
                claim = claim_row(self.data, event, field, value, "test")
                self.assertEqual(connection_typed_check(make_request(self.data, claim))[0], expected)

    def test_scope_and_snapshot_guards(self):
        row = claim_row(self.data, self.event, "Image", "agent.exe", "test")
        request = make_request(self.data, row)
        self.event["event_data"]["Image"] = "changed.exe"
        self.assertEqual(connection_typed_check(request)[0], "supported")
        with self.assertRaises(PermissionError):
            CourseRetriever(replace(self.data, tenant_id="other"))
        with self.assertRaises(KeyError):
            make_request(self.data, dict(row, citation_ids=["foreign-ref"]))
        with self.assertRaises(PermissionError):
            make_request(self.data, dict(row, evidence_sha256="b" * 64))
        with self.assertRaises(PermissionError):
            CourseRequest(self.data, request.pair, request.evidence, request.citation_ids)

    def test_backend_receives_only_factual_passage_and_claim(self):
        class Backend:
            def score(_, premise, hypothesis):
                self.assertIn("Image: agent.exe", premise)
                self.assertNotIn("exact:locator", premise)
                self.assertNotIn("supported", hypothesis)
                return (0.0, 1.0, 0.0), False
        row = claim_row(self.data, self.event, "Image", "agent.exe", "test")
        request = make_request(self.data, row)
        verdict = CourseNLI(Backend()).predict(request.data, request.pair)
        self.assertFalse(verdict["truncated"])
        self.assertIsNotNone(verdict["scores"])


if __name__ == "__main__":
    unittest.main()
