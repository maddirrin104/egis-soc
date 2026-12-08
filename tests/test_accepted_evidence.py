"""W2-03 accepted identity/index/replay tests; generated synthetic bytes only."""

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from egis_soc.accepted_evidence import SyntheticAcceptedEvidenceIndex
from egis_soc.annotation_store import (
    AnnotationGrant, AnnotationStore, AnnotationTask, incident_snapshot_sha256,
    source_manifest_set_sha256,
)
from egis_soc.canonical_ingestion import (
    CanonicalHandoff, PacketHandoff, ScopedSourceRecord, SourceLineLocator,
    normalize_bound_o5_record, normalize_registered_line,
)
from egis_soc.evidence_identity import IdentityInputs, SyntheticIdentityPolicy
from egis_soc.evidence_store import SyntheticEvidenceStore
from egis_soc.incident_scope import (
    ScopeReview, SourceAccess, SyntheticIncidentScopeValidator,
    UnverifiedIncidentCandidate, review_scope,
)
from egis_soc.ingestion import RecordContext
from egis_soc.integrity import canonical_bytes
from egis_soc.o5_adapter import stage_o5_archive
from egis_soc.o5_binding import SyntheticO5BindingBridge
from egis_soc.schemas import EvidenceEvent
from egis_soc.source_authorization import (
    SourceAuthorizationDecision, save_authorization_decision,
)
from egis_soc.source_registry import CandidateSpec, SourceRegistry, save_private_manifest
from test_canonical_ingestion import (o5_line, pcap_member, splunk_line,
                                      windows_line, zip_member)


NOW = datetime(2020, 1, 1, tzinfo=timezone.utc)


class AcceptedEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.private = self.root / "source-private"
        self.private.mkdir()
        (self.private / "rights").mkdir()
        self.raw_root = self.root / "source-raw"
        self.raw_root.mkdir()
        self.store = SyntheticEvidenceStore(raw_root=self.root / "snapshot-raw",
                                            private_root=self.root / "index-private")
        self.addCleanup(self.store.close)
        self.bridge = SyntheticO5BindingBridge(self.store)
        self.index: SyntheticAcceptedEvidenceIndex = self.store.synthetic_accepted_index()
        self.policy = SyntheticIdentityPolicy()

    def source(self, artifact, *, candidate="SYN-A", filename="source.jsonl",
               authorize=True):
        (self.raw_root / filename).write_bytes(artifact)
        uri = f"homelab://synthetic/{candidate}"
        spec = CandidateSpec(
            candidate_id=candidate, source_kind="homelab",
            source_reference=uri, artifact_reference=uri + "/artifact",
            upstream_revision="synthetic-revision", license_status="identified",
            license_name="synthetic-license",
            license_evidence_refs=("https://example.invalid/synthetic/license",),
            parent_dataset_id="SYN-DATASET", collection_id="SYN-COLLECTION",
            scenario_family="synthetic", environment_candidate="A",
            provisional_role="a_candidate",
        )
        registry = SourceRegistry().register(spec, actor="SYN-CUSTODIAN", at_utc=NOW)
        save_private_manifest(registry, self.private)
        registry = registry.begin_rights_review(candidate, actor="SYN-CUSTODIAN", at_utc=NOW)
        save_private_manifest(registry, self.private)
        (self.private / "rights" / "acquisition.txt").write_bytes(b"SYNTHETIC ACQUISITION")
        registry = registry.approve_acquisition(
            candidate, private_root=self.private, evidence_ref="rights/acquisition.txt",
            reviewer="SYN-CUSTODIAN", permission_scope="synthetic acquisition only",
            reviewed_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.private)
        registry = registry.register_artifact(
            candidate, raw_root=self.raw_root, private_root=self.private,
            raw_ref=filename, custodian="SYN-CUSTODIAN",
            method="synthetic_fixture", acquired_at_utc=NOW,
            recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.private)
        head = "0" * 64
        if authorize:
            evidence = {
                "approval": b"SYNTHETIC A APPROVAL",
                "a-rights": b"SYNTHETIC A RIGHTS",
                "lineage": b"SYNTHETIC SOURCE LINEAGE",
                "custody": b"SYNTHETIC CUSTODY",
            }
            for name, content in evidence.items():
                (self.private / "rights" / f"{name}.txt").write_bytes(content)
            record = registry.get(candidate)
            decision = SourceAuthorizationDecision(
                decision_id="SYN-DECISION", version=1, state="approved",
                candidate_id=candidate, source_manifest_sha256=registry.sha256,
                artifact_reference=record.artifact_reference,
                artifact_sha256=record.persisted_sha256,
                authorized_use="a_development_export", rights_scope="a_development",
                owner_id="SYN-OWNER", reviewer_id="SYN-REVIEWER",
                approval_reference="rights/approval.txt",
                approval_sha256=hashlib.sha256(evidence["approval"]).hexdigest(),
                rights_reference="rights/a-rights.txt",
                rights_sha256=hashlib.sha256(evidence["a-rights"]).hexdigest(),
                lineage_disposition="reviewed_for_a_pilot",
                lineage_reference="rights/lineage.txt",
                lineage_sha256=hashlib.sha256(evidence["lineage"]).hexdigest(),
                privacy_custody_reference="rights/custody.txt",
                privacy_custody_sha256=hashlib.sha256(evidence["custody"]).hexdigest(),
                privacy_custody_status="approved",
                decided_at_utc=NOW + timedelta(seconds=1),
            )
            save_authorization_decision(decision, self.private)
            head = decision.sha256
        return registry, head

    def scope(self, registry, *, raw_sha, locator_ref, evidence_id,
              incident="SYN-INC", tenant="SYN-TENANT", name="scope.json"):
        source = registry.get("SYN-A")
        reviewed = NOW + timedelta(seconds=2)
        data = {
            "candidate_id": "SYN-A", "source_manifest_sha256": registry.sha256,
            "artifact_sha256": source.persisted_sha256, "raw_sha256": raw_sha,
            "locator_ref": locator_ref, "evidence_id": evidence_id,
            "incident_id": incident, "tenant_id": tenant,
            "collection_id": "SYN-COLLECTION",
            "reviewer_id": "SYN-SCOPE-REVIEWER",
            "reviewed_at_utc": reviewed.isoformat(),
        }
        content = canonical_bytes(data)
        (self.private / "rights" / name).write_bytes(content)
        scope = ScopedSourceRecord(
            "SYN-A", registry.sha256, source.persisted_sha256,
            raw_sha, locator_ref, evidence_id, incident, tenant,
            "SYN-COLLECTION", "SYN-SCOPE-REVIEWER", f"rights/{name}",
            hashlib.sha256(content).hexdigest(), reviewed,
        )
        context = RecordContext(
            candidate_id="SYN-A", evidence_id=evidence_id,
            incident_id=incident, tenant_id=tenant,
            raw_message_ref=locator_ref, sha256=raw_sha,
            acquisition_method="synthetic_fixture",
        )
        return scope, context

    def identity(self, registry, *, member_name=None, member_sha=None,
                 ordinal=1, offset=0, length=1, raw_sha=None,
                 incident="SYN-INC", tenant="SYN-TENANT"):
        source = registry.get("SYN-A")
        inputs = IdentityInputs(
            candidate_id="SYN-A", artifact_reference=source.artifact_reference,
            artifact_sha256=source.persisted_sha256,
            member_name=member_name, member_sha256=member_sha,
            ordinal=ordinal, byte_offset=offset, byte_length=length,
            raw_sha256=raw_sha, incident_id=incident, tenant_id=tenant,
        )
        return self.policy.allocate(inputs)

    def direct(self, raw=None, *, source_format="windows_jsonl", authorize=True,
               incident="SYN-INC", tenant="SYN-TENANT", ordinal=1,
               source_bytes=None, evidence_id_override=None, scope_name="scope.json"):
        raw = windows_line() if raw is None else raw
        source_bytes = raw if source_bytes is None else source_bytes
        registry, head = self.source(source_bytes, authorize=authorize)
        lines = source_bytes.splitlines(keepends=True)
        record = lines[ordinal - 1]
        locator = SourceLineLocator(
            ordinal, sum(map(len, lines[:ordinal - 1])), len(record),
            hashlib.sha256(record).hexdigest(),
        )
        identity = self.identity(
            registry, ordinal=ordinal, offset=locator.byte_offset,
            length=locator.byte_length, raw_sha=locator.raw_sha256,
            incident=incident, tenant=tenant,
        )
        evidence_id = evidence_id_override or identity.evidence_id
        ref = locator.snapshot_ref("SYN-A", registry.get("SYN-A").persisted_sha256)
        scope, context = self.scope(
            registry, raw_sha=locator.raw_sha256, locator_ref=ref,
            evidence_id=evidence_id, incident=incident, tenant=tenant,
            name=scope_name,
        )
        handoff = normalize_registered_line(
            registry=registry, candidate_id="SYN-A", locator=locator,
            scope=scope, context=context, source_format=source_format,
            source_private_root=self.private, source_raw_root=self.raw_root,
            trusted_authorization_sha256=head,
        ) if authorize else None
        return registry, head, locator, scope, context, handoff, identity

    def o5(self, *, member=None, kind="syslog_jsonl"):
        member = o5_line() if member is None else member
        name = "fixture.jsonl" if kind == "syslog_jsonl" else "fixture.pcap"
        archive = zip_member(member, name)
        registry, head = self.source(archive, filename="source.zip")
        batch = stage_o5_archive(archive, registry=registry,
                                 candidate_id="SYN-A", member_name=name, kind=kind)
        self.assertEqual(self.bridge.bind(
            batch, 0, binding_key="SYN-STAGE-1",
            source_private_root=self.private,
            source_raw_root=self.raw_root,
        ).status, "bound")
        bound = self.bridge.verify("SYN-STAGE-1", source_private_root=self.private,
                                   source_raw_root=self.raw_root)
        identity = self.identity(
            registry, member_name=bound.member_name, member_sha=bound.member_sha256,
            ordinal=bound.ordinal, offset=bound.member_offset,
            length=bound.record_length, raw_sha=bound.record_sha256,
        )
        scope, context = self.scope(
            registry, raw_sha=bound.record_sha256,
            locator_ref=bound.snapshot_ref, evidence_id=identity.evidence_id,
        )
        handoff = normalize_bound_o5_record(
            registry=registry, candidate_id="SYN-A", staged=batch.records[0],
            binding_key="SYN-STAGE-1", bridge=self.bridge,
            scope=scope, context=context,
            source_private_root=self.private, source_raw_root=self.raw_root,
            trusted_authorization_sha256=head,
        )
        return registry, head, scope, context, handoff, identity

    def accept(self, prepared, *, source_format="windows_jsonl", bridge=None):
        registry, head, locator, scope, context, handoff, _identity = prepared
        return self.index.register_handoff(
            handoff, policy=self.policy, source_format=source_format,
            registry=registry, scope=scope, context=context,
            locator=locator, bridge=bridge,
            source_private_root=self.private, source_raw_root=self.raw_root,
            trusted_authorization_sha256=head,
        )

    def verify(self, evidence_id, registry, head, *, incident="SYN-INC",
               tenant="SYN-TENANT", bridge=None):
        return self.index.verify(
            evidence_id, tenant_id=tenant, incident_id=incident,
            registry=registry, source_private_root=self.private,
            source_raw_root=self.raw_root,
            trusted_authorization_sha256=head, bridge=bridge,
        )

    def reviewed_access(self, evidence_id, registry, head, *, incident="SYN-INC",
                        tenant="SYN-TENANT"):
        reviewed = review_scope(
            UnverifiedIncidentCandidate(
                incident, tenant, "A", "SYN-DATASET", "synthetic",
                (), (evidence_id,), NOW, NOW + timedelta(minutes=5),
            ),
            ScopeReview("SYN-REVIEWER", NOW + timedelta(seconds=3),
                        "synthetic scope review", ("synthetic review reference",)),
        )
        access = {"SYN-A": SourceAccess("SYN-A", registry.sha256,
                                         self.private, self.raw_root, head)}
        return reviewed, access

    def annotation_task(self, validated, access, registry):
        root = self.root / "annotation-private"
        root.mkdir()
        (root / "audit").mkdir()
        blinding = b"SYNTHETIC BLINDING ONLY"
        grant_bytes = b"SYNTHETIC CUSTODIAN GRANT ONLY"
        (root / "audit" / "blinding.txt").write_bytes(blinding)
        (root / "audit" / "grant.txt").write_bytes(grant_bytes)
        snapshot = incident_snapshot_sha256(validated)
        manifest_set = source_manifest_set_sha256(access)
        evidence_id = validated.bundle.evidence_ids[0]
        task = AnnotationTask(
            task_id="SYN-TASK-ACCEPTED", kind="pair", item_id="SYN-PAIR-ACCEPTED",
            tenant_id="SYN-TENANT", incident_id="SYN-INC", partition="train",
            source_manifest_sha256=manifest_set,
            snapshot_id=f"SNAP-{snapshot[:24]}", snapshot_sha256=snapshot,
            incident_evidence_ids=(evidence_id,), evidence_ids=(evidence_id,),
            source_candidate_ids=("SYN-A",),
            claim="A synthetic login was recorded", claim_type="observed_event",
            claim_source="source_diagnostic",
            source_reference=registry.get("SYN-A").source_reference,
            lineage_reference="SYN-COLLECTION",
            blinding_reference="audit/blinding.txt",
            blinding_sha256=hashlib.sha256(blinding).hexdigest(),
            double_annotation_required=False,
            created_at_utc=NOW + timedelta(minutes=10),
        )
        grant = AnnotationGrant(
            role="custodian", principal_id="SYN-CUSTODIAN",
            tenant_id="SYN-TENANT", incident_id="SYN-INC", partition="train",
            snapshot_sha256=snapshot, source_manifest_sha256=manifest_set,
            grant_reference="audit/grant.txt",
            grant_sha256=hashlib.sha256(grant_bytes).hexdigest(),
        )
        repo = AnnotationStore(annotation_root=root, evidence_store=self.store)
        self.addCleanup(repo.close)
        return repo, task, grant

    def test_windows_end_to_end_identity_acceptance_replay_and_idempotence(self):
        prepared = self.direct()
        registry, head, _locator, _scope, _context, handoff, identity = prepared
        self.assertIsInstance(handoff, CanonicalHandoff)
        self.assertEqual(handoff.event.evidence_id, identity.evidence_id)
        self.assertTrue(identity.evidence_id.startswith("SYN-EV1-"))
        self.assertEqual(self.accept(prepared).status, "accepted")
        self.assertEqual(self.accept(prepared).status, "already_registered")
        checked = self.verify(identity.evidence_id, registry, head)
        self.assertEqual(checked.status, "verified")
        self.assertEqual(checked.event, handoff.event)
        self.assertEqual(EvidenceEvent.model_validate_json(
            checked.event.model_dump_json()), checked.event)
        self.assertEqual(self.index.lookup(
            identity.evidence_id, tenant_id="SYN-TENANT", incident_id="SYN-INC",
            registry=registry, source_private_root=self.private,
            source_raw_root=self.raw_root,
            trusted_authorization_sha256=head,
        ).status, "verified")

    def test_policy_bound_event_reaches_reviewed_incident(self):
        prepared = self.direct()
        registry, head, _locator, _scope, _context, handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        reviewed, access = self.reviewed_access(identity.evidence_id, registry, head)
        validated = SyntheticIncidentScopeValidator(self.store).validate(
            reviewed, source_access=access,
        )
        self.assertEqual(validated.bundle.evidence_ids, (identity.evidence_id,))
        self.assertEqual(validated.timeline, (handoff.event,))
        self.assertEqual(self.accept(prepared).status, "already_registered")
        self.assertEqual(self.verify(identity.evidence_id, registry, head).event.evidence_id,
                         identity.evidence_id)
        self.assertIsNone(self.store._db.execute(
            "SELECT 1 FROM evidence WHERE evidence_id = ?", (identity.evidence_id,),
        ).fetchone())

    def test_policy_bound_incident_creates_annotation_task_without_gold_exposure(self):
        prepared = self.direct()
        registry, head, _locator, _scope, _context, handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        reviewed, access = self.reviewed_access(identity.evidence_id, registry, head)
        validated = SyntheticIncidentScopeValidator(self.store).validate(
            reviewed, source_access=access,
        )
        repo, task, grant = self.annotation_task(validated, access, registry)
        snapshot = self.store.raw_root / handoff.locator_ref
        original = snapshot.read_bytes()
        snapshot.write_bytes(b"tampered synthetic snapshot")
        with self.assertRaisesRegex(ValueError, "accepted_snapshot_corrupt"):
            repo.create_task(task, validated=validated, source_access=access, grant=grant)
        self.assertEqual(repo._db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 0)
        self.assertEqual(repo._db.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0], 0)
        snapshot.write_bytes(original)
        repo.create_task(task, validated=validated, source_access=access, grant=grant)
        self.assertEqual(repo.read_task(task.task_id, grant=grant), task)
        self.assertNotIn("gold_facts", validated.bundle.model_dump())
        self.assertEqual(repo._db.execute("SELECT COUNT(*) FROM approved_gold").fetchone()[0], 0)
        self.assertEqual(repo._db.execute("SELECT COUNT(*) FROM approved_pairs").fetchone()[0], 0)

    def test_policy_bound_unknown_and_cross_scope_fail_without_reservation(self):
        prepared = self.direct()
        registry, head, _locator, _scope, _context, _handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        validator = SyntheticIncidentScopeValidator(self.store)
        unknown = "SYN-EV1-" + "0" * 64
        reviewed, access = self.reviewed_access(unknown, registry, head)
        with self.assertRaisesRegex(ValueError, "unknown_evidence_id"):
            validator.validate(reviewed, source_access=access)
        for changes, reason in (({"incident": "SYN-OTHER"}, "incident_scope_mismatch"),
                                ({"tenant": "SYN-OTHER"}, "tenant_scope_mismatch")):
            reviewed, access = self.reviewed_access(identity.evidence_id, registry, head,
                                                    **changes)
            with self.assertRaisesRegex(ValueError, reason):
                validator.validate(reviewed, source_access=access)
        self.assertEqual(validator._validated_ids, set())
        reviewed, access = self.reviewed_access(identity.evidence_id, registry, head)
        self.assertEqual(validator.validate(reviewed, source_access=access).bundle.evidence_ids,
                         (identity.evidence_id,))

    def test_policy_bound_snapshot_and_authorization_fail_closed(self):
        prepared = self.direct()
        registry, head, _locator, _scope, _context, handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        reviewed, access = self.reviewed_access(identity.evidence_id, registry, head)
        validator = SyntheticIncidentScopeValidator(self.store)
        with self.assertRaisesRegex(ValueError, "source_authorization_missing"):
            validator.validate(reviewed, source_access={"SYN-A": replace(
                access["SYN-A"], trusted_authorization_sha256=None)})
        snapshot = self.store.raw_root / handoff.locator_ref
        original = snapshot.read_bytes()
        snapshot.write_bytes(b"tampered synthetic snapshot")
        with self.assertRaisesRegex(ValueError, "accepted_snapshot_corrupt"):
            validator.validate(reviewed, source_access=access)
        snapshot.write_bytes(original)
        from egis_soc.source_authorization import load_authorization_head
        approved = load_authorization_head(self.private, "SYN-A", head)
        revocation = b"SYNTHETIC REVOKED"
        (self.private / "rights" / "revocation.txt").write_bytes(revocation)
        revoked = approved.model_copy(update={
            "version": 2, "predecessor_sha256": approved.sha256,
            "state": "revoked", "decided_at_utc": NOW + timedelta(seconds=4),
            "revoked_by": "SYN-OWNER", "revocation_reference": "rights/revocation.txt",
            "revocation_sha256": hashlib.sha256(revocation).hexdigest(),
        })
        save_authorization_decision(revoked, self.private)
        with self.assertRaisesRegex(ValueError, "accepted_source_or_snapshot_invalid"):
            validator.validate(reviewed, source_access=access)
        self.assertEqual(validator._validated_ids, set())

    def test_policy_bound_index_checksum_is_checked_before_source_routing(self):
        prepared = self.direct()
        registry, head, _locator, _scope, _context, _handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        reviewed, access = self.reviewed_access(identity.evidence_id, registry, head)
        self.store._db.execute(
            "UPDATE synthetic_accepted_events SET payload_sha256 = ? WHERE evidence_id = ?",
            ("0" * 64, identity.evidence_id),
        )
        validator = SyntheticIncidentScopeValidator(self.store)
        with self.assertRaisesRegex(ValueError, "accepted_index_invalid"):
            validator.validate(reviewed, source_access=access)
        self.assertEqual(validator._validated_ids, set())

    def test_splunk_export_handoff_enters_synthetic_index_and_replays(self):
        prepared = self.direct(splunk_line(), source_format="splunk_export_jsonl")
        registry, head, _loc, _scope, _context, handoff, identity = prepared
        self.assertEqual(self.accept(prepared, source_format="splunk_export_jsonl").status,
                         "accepted")
        checked = self.verify(identity.evidence_id, registry, head)
        self.assertEqual(checked.status, "verified")
        self.assertEqual(checked.event.normalized_fields["source_format"],
                         "splunk_export_jsonl_v1")
        self.assertEqual(checked.event.provenance.raw_message, handoff.raw_bytes.decode())

    def test_o5_syslog_handoff_enters_synthetic_index_and_replays_member(self):
        registry, head, scope, context, handoff, identity = self.o5()
        self.assertIsInstance(handoff, CanonicalHandoff)
        outcome = self.index.register_handoff(
            handoff, policy=self.policy, source_format="o5_syslog_xml",
            registry=registry, scope=scope, context=context, bridge=self.bridge,
            binding_key="SYN-STAGE-1", source_private_root=self.private,
            source_raw_root=self.raw_root, trusted_authorization_sha256=head,
        )
        self.assertEqual(outcome.status, "accepted")
        checked = self.verify(identity.evidence_id, registry, head, bridge=self.bridge)
        self.assertEqual(checked.status, "verified")
        self.assertEqual(checked.event, handoff.event)
        self.assertEqual(checked.event.normalized_fields["event_provider"], "Linux-Sysmon")
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_policy_bound_o5_event_reaches_incident_without_staging_promotion(self):
        registry, head, scope, context, handoff, identity = self.o5()
        outcome = self.index.register_handoff(
            handoff, policy=self.policy, source_format="o5_syslog_xml",
            registry=registry, scope=scope, context=context, bridge=self.bridge,
            binding_key="SYN-STAGE-1", source_private_root=self.private,
            source_raw_root=self.raw_root, trusted_authorization_sha256=head,
        )
        self.assertEqual(outcome.status, "accepted")
        reviewed, access = self.reviewed_access(identity.evidence_id, registry, head)
        validated = SyntheticIncidentScopeValidator(self.store).validate(
            reviewed, source_access=access,
        )
        self.assertEqual(validated.timeline, (handoff.event,))
        self.assertEqual(validated.bundle.evidence_ids, (identity.evidence_id,))
        self.assertEqual(self.store._db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_parser_revision_not_part_of_source_identity_and_old_replay_unavailable(self):
        prepared = self.direct()
        registry, head, _locator, _scope, _context, handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        self.assertEqual(self.policy.allocate(IdentityInputs(
            candidate_id=handoff.candidate_id,
            artifact_reference=handoff.source_artifact_reference,
            artifact_sha256=handoff.source_artifact_sha256,
            member_name=None, member_sha256=None, ordinal=handoff.ordinal,
            byte_offset=handoff.byte_offset, byte_length=handoff.byte_length,
            raw_sha256=handoff.raw_sha256, tenant_id="SYN-TENANT",
            incident_id="SYN-INC",
        )).evidence_id, identity.evidence_id)
        row = self.store._db.execute(
            "SELECT payload FROM synthetic_accepted_events WHERE evidence_id = ?",
            (identity.evidence_id,),
        ).fetchone()
        payload = json.loads(row[0])
        payload["parser_revision"] = "synthetic-windows-jsonl-v1"
        encoded = canonical_bytes(payload)
        self.store._db.execute(
            "UPDATE synthetic_accepted_events SET payload = ?, payload_sha256 = ? "
            "WHERE evidence_id = ?",
            (encoded, hashlib.sha256(encoded).hexdigest(), identity.evidence_id),
        )
        checked = self.verify(identity.evidence_id, registry, head)
        self.assertEqual((checked.status, checked.reason_code),
                         ("unavailable", "parser_unavailable"))

    def test_arbitrary_caller_id_and_different_record_collision_rejected(self):
        first = windows_line()
        second = windows_line(event_id=4625)
        registry, head, locator, scope, context, handoff, identity = self.direct(
            source_bytes=first + second)
        self.assertEqual(self.accept((registry, head, locator, scope, context, handoff, identity)).status,
                         "accepted")
        second_loc = SourceLineLocator(2, len(first), len(second), hashlib.sha256(second).hexdigest())
        second_ref = second_loc.snapshot_ref("SYN-A", registry.get("SYN-A").persisted_sha256)
        second_scope, second_context = self.scope(
            registry, raw_sha=second_loc.raw_sha256, locator_ref=second_ref,
            evidence_id=identity.evidence_id, name="scope-second.json",
        )
        second_handoff = normalize_registered_line(
            registry=registry, candidate_id="SYN-A", locator=second_loc,
            scope=second_scope, context=second_context,
            source_format="windows_jsonl", source_private_root=self.private,
            source_raw_root=self.raw_root, trusted_authorization_sha256=head,
        )
        rejected = self.index.register_handoff(
            second_handoff, policy=self.policy, source_format="windows_jsonl",
            registry=registry, scope=second_scope, context=second_context,
            locator=second_loc, source_private_root=self.private,
            source_raw_root=self.raw_root, trusted_authorization_sha256=head,
        )
        self.assertEqual((rejected.status, rejected.reason_code),
                         ("quarantined", "identity_mismatch"))
        self.assertEqual(self.verify(identity.evidence_id, registry, head).status, "verified")

    def test_same_source_event_cannot_silently_move_incident_or_tenant(self):
        prepared = self.direct()
        registry, head, locator, _scope, _context, _handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        moved = self.identity(
            registry, ordinal=locator.ordinal, offset=locator.byte_offset,
            length=locator.byte_length, raw_sha=locator.raw_sha256,
            incident="OTHER-INC", tenant="OTHER-TENANT",
        )
        ref = locator.snapshot_ref("SYN-A", registry.get("SYN-A").persisted_sha256)
        scope, context = self.scope(
            registry, raw_sha=locator.raw_sha256, locator_ref=ref,
            evidence_id=moved.evidence_id, incident="OTHER-INC",
            tenant="OTHER-TENANT", name="scope-moved.json",
        )
        handoff = normalize_registered_line(
            registry=registry, candidate_id="SYN-A", locator=locator,
            scope=scope, context=context, source_format="windows_jsonl",
            source_private_root=self.private, source_raw_root=self.raw_root,
            trusted_authorization_sha256=head,
        )
        denied = self.index.register_handoff(
            handoff, policy=self.policy, source_format="windows_jsonl",
            registry=registry, scope=scope, context=context, locator=locator,
            source_private_root=self.private, source_raw_root=self.raw_root,
            trusted_authorization_sha256=head,
        )
        self.assertEqual((denied.status, denied.reason_code),
                         ("quarantined", "source_scope_or_legacy_collision"))
        self.assertNotEqual(moved.evidence_id, identity.evidence_id)
        self.assertEqual(self.verify(identity.evidence_id, registry, head,
                                     incident="OTHER-INC", tenant="OTHER-TENANT").reason_code,
                         "scope_mismatch")

    def test_tampered_index_and_snapshot_fail_without_repair(self):
        prepared = self.direct()
        registry, head, _loc, _scope, _context, handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        snapshot = self.store.raw_root / handoff.locator_ref
        original = snapshot.read_bytes()
        snapshot.write_bytes(b"tampered synthetic snapshot")
        self.assertEqual(self.verify(identity.evidence_id, registry, head).status, "failed")
        self.assertEqual(snapshot.read_bytes(), b"tampered synthetic snapshot")
        snapshot.write_bytes(original)
        self.store._db.execute(
            "UPDATE synthetic_accepted_events SET event_sha256 = ? WHERE evidence_id = ?",
            ("0" * 64, identity.evidence_id),
        )
        checked = self.verify(identity.evidence_id, registry, head)
        self.assertEqual((checked.status, checked.reason_code), ("failed", "index_corrupt"))

    def test_rehashed_but_changed_event_index_fails_source_replay(self):
        prepared = self.direct()
        registry, head, _loc, _scope, _context, _handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        row = self.store._db.execute(
            "SELECT event_json FROM synthetic_accepted_events WHERE evidence_id = ?",
            (identity.evidence_id,),
        ).fetchone()
        changed = json.loads(row[0])
        changed["normalized_fields"]["host"] = "FORGED-HOST"
        encoded = canonical_bytes(changed)
        self.store._db.execute(
            "UPDATE synthetic_accepted_events SET event_json = ?, event_sha256 = ? "
            "WHERE evidence_id = ?",
            (encoded, hashlib.sha256(encoded).hexdigest(), identity.evidence_id),
        )
        checked = self.verify(identity.evidence_id, registry, head)
        self.assertEqual((checked.status, checked.reason_code), ("failed", "replay_mismatch"))

    def test_forged_direct_byte_range_cannot_enter_accepted_index(self):
        prepared = self.direct()
        registry, head, locator, scope, context, handoff, _identity = prepared
        forged_locator = replace(locator, byte_offset=locator.byte_offset + 1)
        outcome = self.index.register_handoff(
            handoff, policy=self.policy, source_format="windows_jsonl",
            registry=registry, scope=scope, context=context, locator=forged_locator,
            source_private_root=self.private, source_raw_root=self.raw_root,
            trusted_authorization_sha256=head,
        )
        self.assertEqual((outcome.status, outcome.reason_code),
                         ("quarantined", "authorization_or_scope_denied"))

    def test_wrong_o5_binding_key_cannot_enter_accepted_index(self):
        registry, head, scope, context, handoff, _identity = self.o5()
        outcome = self.index.register_handoff(
            handoff, policy=self.policy, source_format="o5_syslog_xml",
            registry=registry, scope=scope, context=context, bridge=self.bridge,
            binding_key="UNKNOWN-STAGE", source_private_root=self.private,
            source_raw_root=self.raw_root, trusted_authorization_sha256=head,
        )
        self.assertEqual((outcome.status, outcome.reason_code),
                         ("quarantined", "source_replay_invalid"))

    def test_o5_member_identity_substitution_is_rejected(self):
        registry, head, scope, context, handoff, _identity = self.o5()
        forged = replace(handoff, member_sha256="0" * 64)
        outcome = self.index.register_handoff(
            forged, policy=self.policy, source_format="o5_syslog_xml",
            registry=registry, scope=scope, context=context, bridge=self.bridge,
            binding_key="SYN-STAGE-1", source_private_root=self.private,
            source_raw_root=self.raw_root, trusted_authorization_sha256=head,
        )
        self.assertEqual((outcome.status, outcome.reason_code),
                         ("quarantined", "identity_mismatch"))

    def test_o5_binding_must_share_accepted_store_custody(self):
        registry, head, scope, context, handoff, _identity = self.o5()
        other_store = SyntheticEvidenceStore(
            raw_root=self.root / "other-snapshot-raw",
            private_root=self.root / "other-index-private",
        )
        self.addCleanup(other_store.close)
        other_bridge = SyntheticO5BindingBridge(other_store)
        outcome = self.index.register_handoff(
            handoff, policy=self.policy, source_format="o5_syslog_xml",
            registry=registry, scope=scope, context=context, bridge=other_bridge,
            binding_key="SYN-STAGE-1", source_private_root=self.private,
            source_raw_root=self.raw_root, trusted_authorization_sha256=head,
        )
        self.assertEqual((outcome.status, outcome.reason_code),
                         ("quarantined", "binding_store_mismatch"))

    def test_changed_source_artifact_and_manifest_are_rejected(self):
        prepared = self.direct()
        registry, head, _loc, _scope, _context, _handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        (self.raw_root / "source.jsonl").write_bytes(b"changed source")
        self.assertEqual(self.verify(identity.evidence_id, registry, head).status, "failed")
        (self.raw_root / "source.jsonl").write_bytes(windows_line())
        later = registry.quarantine("SYN-A", actor="SYN-CUSTODIAN",
                                    at_utc=NOW + timedelta(seconds=3),
                                    reason="synthetic source review failed")
        save_private_manifest(later, self.private)
        checked = self.verify(identity.evidence_id, later, head)
        self.assertEqual((checked.status, checked.reason_code),
                         ("failed", "source_manifest_changed"))

    def test_missing_or_revoked_authorization_denies_replay(self):
        prepared = self.direct()
        registry, head, _loc, _scope, _context, _handoff, identity = prepared
        self.assertEqual(self.accept(prepared).status, "accepted")
        checked = self.verify(identity.evidence_id, registry, "0" * 64)
        self.assertEqual((checked.status, checked.reason_code),
                         ("failed", "authorization_changed"))
        from egis_soc.source_authorization import load_authorization_head
        approved = load_authorization_head(self.private, "SYN-A", head)
        revocation = b"SYNTHETIC REVOKED"
        (self.private / "rights" / "revocation.txt").write_bytes(revocation)
        revoked = approved.model_copy(update={
            "version": 2, "predecessor_sha256": approved.sha256,
            "state": "revoked", "decided_at_utc": NOW + timedelta(seconds=4),
            "revoked_by": "SYN-OWNER", "revocation_reference": "rights/revocation.txt",
            "revocation_sha256": hashlib.sha256(revocation).hexdigest(),
        })
        save_authorization_decision(revoked, self.private)
        self.assertEqual(self.verify(identity.evidence_id, registry, revoked.sha256).reason_code,
                         "authorization_changed")
        self.assertEqual(self.verify(identity.evidence_id, registry, head).status, "failed")

    def test_missing_authorization_head_denies_acceptance(self):
        prepared = self.direct()
        registry, _head, locator, scope, context, handoff, identity = prepared
        denied = self.index.register_handoff(
            handoff, policy=self.policy, source_format="windows_jsonl",
            registry=registry, scope=scope, context=context, locator=locator,
            source_private_root=self.private, source_raw_root=self.raw_root,
            trusted_authorization_sha256="0" * 64,
        )
        self.assertEqual((denied.status, denied.reason_code),
                         ("quarantined", "manifest_or_authorization_mismatch"))
        self.assertEqual(self.verify(identity.evidence_id, registry, "0" * 64).reason_code,
                         "unknown_evidence_id")

    def test_unknown_source_and_unsupported_input_are_rejected(self):
        prepared = self.direct()
        registry, head, locator, scope, context, handoff, identity = prepared
        wrong = self.index.register_handoff(
            handoff, policy=self.policy, source_format="windows_jsonl",
            registry=SourceRegistry(), scope=scope, context=context,
            locator=locator, source_private_root=self.private,
            source_raw_root=self.raw_root, trusted_authorization_sha256=head,
        )
        self.assertEqual((wrong.status, wrong.reason_code),
                         ("quarantined", "source_unknown"))
        self.assertEqual(self.verify(identity.evidence_id, registry, head).reason_code,
                         "unknown_evidence_id")

    def test_pcap_cannot_enter_accepted_event_index(self):
        registry2, head2, scope2, context2, packet, _ident = self.o5(
            member=pcap_member(), kind="pcap")
        self.assertIsInstance(packet, PacketHandoff)
        rejected = self.index.register_handoff(
            packet, policy=self.policy, source_format="o5_syslog_xml",
            registry=registry2, scope=scope2, context=context2,
            source_private_root=self.private, source_raw_root=self.raw_root,
            trusted_authorization_sha256=head2, bridge=self.bridge,
            binding_key="SYN-STAGE-1",
        )
        self.assertEqual((rejected.status, rejected.reason_code),
                         ("quarantined", "unsupported_input"))

    def test_unapproved_real_policy_interface_is_blocked(self):
        prepared = self.direct()
        registry, head, locator, scope, context, handoff, _identity = prepared
        class FakeRealPolicy:
            def allocate(self, inputs):
                return SyntheticIdentityPolicy().allocate(inputs)
        with self.assertRaises(PermissionError):
            self.index.register_handoff(
                handoff, policy=FakeRealPolicy(), source_format="windows_jsonl",
                registry=registry, scope=scope, context=context,
                locator=locator, source_private_root=self.private,
                source_raw_root=self.raw_root,
                trusted_authorization_sha256=head,
            )


if __name__ == "__main__":
    unittest.main()
