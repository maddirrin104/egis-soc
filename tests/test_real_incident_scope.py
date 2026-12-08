"""Read-only W2-04 integration tests with disposable synthetic source fixtures."""

from __future__ import annotations

import unittest
from datetime import timedelta

from egis_soc.incident_scope import IncidentScopeError
from egis_soc.real_evidence_ledger import QuarantinedAllocation
from egis_soc.real_incident_scope import RealEvidenceReference, RealIncidentScopeResolver
from egis_soc.schemas import EvidenceEvent
import test_real_evidence_ledger as ledger_fixture


NOW = ledger_fixture.NOW


class RealIncidentScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        fixture = ledger_fixture.RealEvidenceLedgerTests(
            "test_durable_replay_idempotence_and_distinct_occurrences")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.resolver = RealIncidentScopeResolver(fixture.ledger)

    def _ref(self, args: dict[str, object]) -> RealEvidenceReference:
        return RealEvidenceReference(
            event=args["event"], member_name=args["member_name"],
            member_sha256=args["member_sha256"], ordinal=args["ordinal"],
            byte_offset=args["byte_offset"], byte_length=args["byte_length"],
            raw_sha256=args["raw_sha256"],
        )

    def _validate(self, head: str, *args: dict[str, object],
                  scope: dict[str, object] | None = None, **changes):
        fixture = self.fixture
        selected = scope or fixture.args()
        options = dict(
            registry=fixture.registry, candidate_id="SYN-A",
            source_private_root=fixture.private, raw_root=fixture.raw,
            trusted_solo_head_sha256=fixture.decision.sha256,
            partition="train",
            scope_review_reference=selected["scope_review_reference"],
            trusted_scope_sha256=selected["trusted_scope_sha256"],
            trusted_audit_head_sha256=head,
            references=tuple(self._ref(item) for item in args),
            actor_id="Minh An", at_utc=NOW + timedelta(minutes=5),
        )
        options.update(changes)
        return self.resolver.validate(**options)

    def test_existing_bindings_form_reviewed_bundle_without_ledger_write(self) -> None:
        fixture = self.fixture
        first_args = fixture.args()
        first = fixture.ledger.allocate_zip_jsonl(**first_args)
        fixture.head = first.audit_head_sha256
        second_args = fixture.args(ordinal=2)
        second = fixture.ledger.allocate_zip_jsonl(**second_args)
        before = tuple(sorted(path.name for path in (fixture.ledger_root / "events").iterdir()))
        result = self._validate(second.audit_head_sha256, first_args, second_args)
        self.assertEqual(result.bundle.incident_id, "SYN-INCIDENT")
        self.assertEqual(result.bundle.tenant_id, "SYN-TENANT")
        self.assertEqual(result.bundle.source_dataset, "SYN-DATASET")
        self.assertEqual(result.bundle.scenario_family, "synthetic")
        self.assertEqual(result.bundle.alert_ids, ("SYN-ALERT",))
        self.assertEqual(result.bundle.evidence_ids,
                         (first.evidence_id, second.evidence_id))
        self.assertEqual(result.timeline,
                         (first_args["event"], second_args["event"]))
        self.assertEqual(before, tuple(sorted(
            path.name for path in (fixture.ledger_root / "events").iterdir())))
        self.assertFalse((fixture.ledger_root / ".writer.lock").exists())
        with self.assertRaisesRegex(IncidentScopeError,
                                    "reviewed_evidence_membership_mismatch"):
            self._validate(second.audit_head_sha256, first_args)

    def test_unknown_duplicate_cross_scope_and_stale_head_fail_closed(self) -> None:
        fixture = self.fixture
        first_args = fixture.args()
        first = fixture.ledger.allocate_zip_jsonl(**first_args)
        second_args = fixture.args(ordinal=2)
        with self.assertRaises(IncidentScopeError):
            self._validate(first.audit_head_sha256, first_args, second_args)
        with self.assertRaises(IncidentScopeError):
            self._validate(first.audit_head_sha256, first_args, first_args)
        cross = fixture.corrected_args()
        with self.assertRaises(IncidentScopeError):
            self._validate(first.audit_head_sha256, cross, scope=cross)
        other_tenant = fixture.corrected_args(
            incident_id="SYN-INCIDENT", tenant_id="SYN-OTHER-TENANT")
        with self.assertRaises(IncidentScopeError):
            self._validate(first.audit_head_sha256, other_tenant,
                           scope=other_tenant)
        with self.assertRaises(IncidentScopeError):
            self._validate("0" * 64, first_args)
        with self.assertRaises(IncidentScopeError):
            self._validate(first.audit_head_sha256, first_args,
                           actor_id="unapproved")
        with self.assertRaises(IncidentScopeError):
            self._validate(first.audit_head_sha256, first_args,
                           trusted_solo_head_sha256="0" * 64)
        event_data = first_args["event"].model_dump(mode="json")
        event_data["provenance"]["source"] = "OTHER-SOURCE"
        foreign = dict(first_args)
        foreign["event"] = EvidenceEvent.model_validate(event_data)
        with self.assertRaises(IncidentScopeError):
            self._validate(first.audit_head_sha256, foreign)
        self.assertEqual(fixture.ledger.verify_head(first.audit_head_sha256), 1)

    def test_current_registered_bytes_are_rechecked_without_new_binding(self) -> None:
        fixture = self.fixture
        first_args = fixture.args()
        first = fixture.ledger.allocate_zip_jsonl(**first_args)
        fixture.head = first.audit_head_sha256
        second_args = fixture.args(ordinal=2)
        second = fixture.ledger.allocate_zip_jsonl(**second_args)
        (fixture.raw / "host.zip").write_bytes(b"changed after acceptance")
        with self.assertRaises(IncidentScopeError):
            self._validate(second.audit_head_sha256, first_args, second_args)
        self.assertEqual(fixture.ledger.verify_head(second.audit_head_sha256), 2)

    def test_corrected_and_revoked_evidence_never_resolves_old_scope(self) -> None:
        fixture = self.fixture
        original = fixture.args()
        first = fixture.ledger.allocate_zip_jsonl(**original)
        corrected_args = fixture.corrected_args()
        transition = fixture.transition_args(first, action="correct",
                                             target=corrected_args)
        corrected = fixture.ledger.allocate_zip_jsonl(**transition)
        with self.assertRaises(IncidentScopeError):
            self._validate(corrected.audit_head_sha256, original)
        result = self._validate(corrected.audit_head_sha256, corrected_args,
                                scope=corrected_args)
        self.assertEqual(result.bundle.evidence_ids, (corrected.evidence_id,))
        self.assertEqual(result.bundle.incident_id, "SYN-CORRECTED")

        revoked = fixture.ledger.allocate_zip_jsonl(**fixture.transition_args(
            corrected, action="revoke", target=corrected_args,
            reason_code="source_scope_revoked"))
        with self.assertRaises(IncidentScopeError):
            self._validate(revoked.audit_head_sha256, corrected_args,
                           scope=corrected_args)
        self.assertEqual(fixture.ledger.verify_head(revoked.audit_head_sha256), 3)

    def test_quarantined_cross_scope_attempt_cannot_enter_bundle(self) -> None:
        fixture = self.fixture
        first_args = fixture.args()
        first = fixture.ledger.allocate_zip_jsonl(**first_args)
        fixture.head = first.audit_head_sha256
        second_args = fixture.args(ordinal=2)
        second = fixture.ledger.allocate_zip_jsonl(**second_args)
        cross = fixture.corrected_args()
        cross["trusted_audit_head_sha256"] = second.audit_head_sha256
        with self.assertRaises(QuarantinedAllocation) as rejection:
            fixture.ledger.allocate_zip_jsonl(**cross)
        head = rejection.exception.audit_head_sha256
        self.assertEqual(fixture.ledger.verify_head(head), 3)
        self.assertEqual(self._validate(head, first_args, second_args).bundle.evidence_ids,
                         (first.evidence_id, second.evidence_id))
        with self.assertRaises(IncidentScopeError):
            self._validate(head, cross, scope=cross)


if __name__ == "__main__":
    unittest.main()
