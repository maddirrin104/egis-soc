"""Synthetic, offline W2-01 source registry and integrity checks."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

from egis_soc.source_registry import (
    CandidateSpec,
    SourceRegistry,
    SourceRecord,
    load_private_manifest,
    safe_private_file,
    save_private_manifest,
)
from egis_soc.source_authorization import (
    SourceAuthorizationDecision,
    load_authorization_head,
    save_authorization_decision,
    verify_source_authorization,
)
from egis_soc.integrity import canonical_bytes


NOW = datetime(2026, 10, 19, 10, 0, tzinfo=timezone.utc)
SYNTHETIC_BYTES = b"synthetic-source-bytes\x00\xff\n"


def candidate(candidate_id="O2", role="a_candidate", **changes):
    values = dict(
        candidate_id=candidate_id,
        source_kind="public",
        source_reference="https://example.invalid/synthetic/source",
        artifact_reference="https://example.invalid/synthetic/artifact",
        upstream_revision="synthetic-pinned-revision",
        license_status="identified",
        license_name="synthetic-test-license",
        license_evidence_refs=("https://example.invalid/synthetic/license",),
        sensors=None,
        log_sources=None,
        collection_operator=None,
        collection_id=None,
        run_id=None,
        template_id=None,
        scenario_family="synthetic-family",
        environment_candidate={"a_candidate": "A", "b_reserved": "B",
                               "metadata_reserved": "unknown", "unassigned": "unknown"}[role],
        provisional_role=role,
    )
    return CandidateSpec(**(values | changes))


class SourceRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.private = self.root / "private"
        self.private.mkdir()
        self.raw = self.root / "raw"
        self.raw.mkdir()
        (self.private / "rights").mkdir()
        (self.private / "rights" / "review.txt").write_text(
            "SYNTHETIC TEST REVIEW ONLY: private acquisition approved.", encoding="utf-8"
        )
        (self.raw / "sample.bin").write_bytes(SYNTHETIC_BYTES)

    def registered(self, spec=None):
        return SourceRegistry().register(spec or candidate(), actor="synthetic-registrar", at_utc=NOW)

    def approved(self, spec=None):
        registry = self.registered(spec).begin_rights_review(
            (spec or candidate()).candidate_id, actor="synthetic-reviewer", at_utc=NOW
        )
        return registry.approve_acquisition(
            (spec or candidate()).candidate_id, private_root=self.private,
            evidence_ref="rights/review.txt", reviewer="synthetic-reviewer",
            permission_scope="synthetic private test only", reviewed_at_utc=NOW,
            recorded_at_utc=NOW,
        )

    def acquired(self, spec=None):
        return self.approved(spec).register_artifact(
            (spec or candidate()).candidate_id, raw_root=self.raw, private_root=self.private,
            raw_ref="sample.bin", custodian="synthetic-custodian",
            method="synthetic local fixture", acquired_at_utc=NOW, recorded_at_utc=NOW,
        )

    def acquired_persisted(self, spec=None):
        spec = spec or candidate()
        registry = SourceRegistry().register(spec, actor="synthetic-registrar", at_utc=NOW)
        save_private_manifest(registry, self.private)
        registry = registry.begin_rights_review(spec.candidate_id,
                                                actor="synthetic-reviewer", at_utc=NOW)
        save_private_manifest(registry, self.private)
        registry = registry.approve_acquisition(
            spec.candidate_id, private_root=self.private, evidence_ref="rights/review.txt",
            reviewer="synthetic-reviewer", permission_scope="synthetic private test only",
            reviewed_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.private)
        registry = registry.register_artifact(
            spec.candidate_id, raw_root=self.raw, private_root=self.private,
            raw_ref="sample.bin", custodian="synthetic-custodian",
            method="synthetic local fixture", acquired_at_utc=NOW, recorded_at_utc=NOW,
        )
        save_private_manifest(registry, self.private)
        return registry

    def authorization(self, registry, **changes):
        """A fabricated decision for synthetic gate tests only."""

        evidence = {
            "approval": b"SYNTHETIC owner approval for fixture A use",
            "a-rights": b"SYNTHETIC rights review: A development only",
            "lineage": b"SYNTHETIC reviewed pilot scope and source lineage",
            "custody": b"SYNTHETIC private custody and retention policy",
        }
        for name, content in evidence.items():
            (self.private / "rights" / f"{name}.txt").write_bytes(content)
        record = registry.get("O2")
        fields = dict(
            decision_id="SYN-A-DECISION", version=1, state="approved",
            candidate_id="O2", source_manifest_sha256=registry.sha256,
            artifact_reference=record.artifact_reference,
            artifact_sha256=record.persisted_sha256,
            authorized_use="a_development_export", rights_scope="a_development",
            owner_id="synthetic-owner", reviewer_id="synthetic-independent-reviewer",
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
            decided_at_utc=NOW,
        )
        return SourceAuthorizationDecision(**(fields | changes))

    def authorized_export(self, registry, decision):
        return registry.export_a_development(
            candidate_id=decision.candidate_id, private_root=self.private,
            raw_root=self.raw, trusted_authorization_sha256=decision.sha256,
        )

    def test_candidate_registration_keeps_unknown_facts_and_rights(self):
        record = self.registered().get("O2")
        self.assertEqual(record.lifecycle, "candidate")
        self.assertEqual(record.permission_status, "unknown")
        self.assertIsNone(record.collection_operator)
        self.assertIsNone(record.run_id)
        self.assertIsNone(record.acquired_at_utc)
        self.assertIsNone(record.persisted_sha256)
        self.assertEqual(record.record_version, 1)

    def test_missing_malformed_and_fabricated_acquisition_fields_fail(self):
        with self.assertRaises(ValidationError):
            CandidateSpec.model_validate({"candidate_id": "bad"})
        with self.assertRaises(ValidationError):
            candidate(candidate_id="../unsafe")
        with self.assertRaises(ValidationError):
            candidate(source_reference="https://user:secret@example.invalid/source")
        with self.assertRaises(ValidationError):
            candidate(environment_candidate="B")
        with self.assertRaises(ValidationError):
            candidate(license_status="identified", license_evidence_refs=())
        record = self.registered().get("O2")
        payload = record.model_dump(mode="json")
        payload["acquired_at_utc"] = NOW.isoformat()
        with self.assertRaises(ValidationError):
            type(record).model_validate(payload)
        payload = record.model_dump(mode="json")
        payload["audit_history"] = []
        with self.assertRaises(ValidationError):
            type(record).model_validate(payload)
        payload = record.model_dump(mode="json")
        payload["audit_history"][0]["action"] = "approve_acquisition"
        with self.assertRaises(ValidationError):
            type(record).model_validate(payload)

    def test_acquired_record_needs_exact_artifact_reference(self):
        spec = candidate(artifact_reference=None)
        with self.assertRaises(ValidationError):
            self.acquired(spec)

    def test_unknown_rights_cannot_approve_without_evidence(self):
        registry = self.registered()
        with self.assertRaises(ValueError):
            registry.register_artifact(
                "O2", raw_root=self.raw, private_root=self.private, raw_ref="sample.bin",
                custodian="synthetic", method="fixture", acquired_at_utc=NOW,
                recorded_at_utc=NOW,
            )
        pending = registry.begin_rights_review("O2", actor="reviewer", at_utc=NOW)
        with self.assertRaises(FileNotFoundError):
            pending.approve_acquisition(
                "O2", private_root=self.private, evidence_ref="rights/missing.txt",
                reviewer="reviewer", permission_scope="synthetic",
                reviewed_at_utc=NOW, recorded_at_utc=NOW,
            )
        self.assertEqual(pending.get("O2").permission_status, "unknown")
        (self.private / "rights" / "review.txt").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "must not be empty"):
            pending.approve_acquisition(
                "O2", private_root=self.private, evidence_ref="rights/review.txt",
                reviewer="reviewer", permission_scope="synthetic",
                reviewed_at_utc=NOW, recorded_at_utc=NOW,
            )

    def test_conflicting_duplicate_and_idempotent_registration(self):
        original = self.registered()
        self.assertIs(original.register(candidate(), actor="other", at_utc=NOW), original)
        with self.assertRaises(ValueError):
            original.register(candidate(scenario_family="different"), actor="other", at_utc=NOW)
        approved = self.approved()
        self.assertIs(approved.register(candidate(), actor="other", at_utc=NOW), approved)

    def test_exact_byte_hash_and_modified_or_missing_artifact(self):
        registry = self.acquired()
        record = registry.get("O2")
        self.assertEqual(record.persisted_size, len(SYNTHETIC_BYTES))
        self.assertEqual(record.persisted_sha256, hashlib.sha256(SYNTHETIC_BYTES).hexdigest())
        registry.verify_artifact("O2", raw_root=self.raw, private_root=self.private)
        (self.raw / "sample.bin").write_bytes(SYNTHETIC_BYTES + b"tampered")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            registry.verify_artifact("O2", raw_root=self.raw, private_root=self.private)
        (self.raw / "sample.bin").unlink()
        with self.assertRaises(FileNotFoundError):
            registry.verify_artifact("O2", raw_root=self.raw, private_root=self.private)

    def test_changed_rights_evidence_blocks_registration_and_verification(self):
        approved = self.approved()
        evidence = self.private / "rights" / "review.txt"
        evidence.write_text("changed synthetic review", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "rights evidence SHA-256 mismatch"):
            approved.register_artifact(
                "O2", raw_root=self.raw, private_root=self.private, raw_ref="sample.bin",
                custodian="synthetic", method="fixture", acquired_at_utc=NOW,
                recorded_at_utc=NOW,
            )
        evidence.write_text("SYNTHETIC TEST REVIEW ONLY: private acquisition approved.", encoding="utf-8")
        acquired = self.acquired()
        evidence.unlink()
        with self.assertRaises(FileNotFoundError):
            acquired.verify_artifact("O2", raw_root=self.raw, private_root=self.private)

    def test_unsafe_paths_and_symlinks_are_rejected(self):
        approved = self.approved()
        for value in ("../outside", "/absolute", "C:/outside", "a\\b", "a//b", "./sample.bin"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                approved.register_artifact(
                    "O2", raw_root=self.raw, private_root=self.private, raw_ref=value,
                    custodian="synthetic", method="fixture", acquired_at_utc=NOW,
                    recorded_at_utc=NOW,
                )
        self.assertEqual(safe_private_file(self.raw, "sample.bin"), self.raw / "sample.bin")
        link = self.raw / "linked.bin"
        try:
            link.symlink_to(self.raw / "sample.bin")
        except (OSError, NotImplementedError):
            pass  # Windows may forbid unprivileged symlink creation.
        else:
            with self.assertRaisesRegex(ValueError, "link or junction"):
                safe_private_file(self.raw, "linked.bin")

    def test_acquisition_must_follow_documented_rights_review(self):
        approved = self.approved()
        earlier = datetime(2026, 10, 18, tzinfo=timezone.utc)
        with self.assertRaises(ValidationError):
            approved.register_artifact(
                "O2", raw_root=self.raw, private_root=self.private, raw_ref="sample.bin",
                custodian="synthetic", method="fixture", acquired_at_utc=earlier,
                recorded_at_utc=NOW,
            )

    def test_reserved_b_and_o1_never_enter_a_export(self):
        b = candidate("B1", "b_reserved")
        b_registry = self.acquired(b)
        self.assertEqual(json.loads(b_registry.export_a_development())["a_artifacts"], [])
        with self.assertRaises(ValidationError):
            candidate("B2", "a_candidate")
        with self.assertRaises(ValidationError):
            candidate("H1", "b_reserved")
        with self.assertRaises(ValidationError):
            candidate("H1", "a_candidate", source_kind="public")
        with self.assertRaises(ValidationError):
            candidate("O1", "a_candidate")
        with self.assertRaises(ValidationError):
            candidate("ALIAS", "a_candidate",
                      source_reference="https://github.com/splunk/attack_data/tree/synthetic")
        with self.assertRaises(ValidationError):
            candidate("ALIAS", "a_candidate",
                      artifact_reference="https://github.com/OTRF/Security-Datasets/GoldenSAMLADFSMailAccess")
        o1 = candidate("O1", "metadata_reserved")
        o1_registry = self.registered(o1).begin_rights_review("O1", actor="synthetic", at_utc=NOW)
        with self.assertRaises(ValueError):
            o1_registry.approve_acquisition(
                "O1", private_root=self.private, evidence_ref="rights/review.txt",
                reviewer="synthetic", permission_scope="synthetic",
                reviewed_at_utc=NOW, recorded_at_utc=NOW,
            )
        self.assertEqual(json.loads(o1_registry.export_a_development())["a_artifacts"], [])
        self.assertEqual(len(json.loads(self.acquired().export_a_development())["pending_a_lineage_review"]), 1)
        self.assertNotIn(b"raw_artifact_ref", self.acquired().export_a_development())

    def test_deterministic_manifest_round_trip_and_history(self):
        one = self.registered()
        two = self.registered()
        self.assertEqual(one.serialize(), two.serialize())
        self.assertEqual(SourceRegistry.deserialize(one.serialize()), one)
        approved = self.approved()
        self.assertEqual(approved.revision, 3)
        self.assertEqual(approved.get("O2").record_version, 3)
        self.assertEqual([e.version for e in approved.get("O2").audit_history], [1, 2, 3])
        self.assertEqual(approved.predecessor_sha256, self.registered().begin_rights_review(
            "O2", actor="synthetic-reviewer", at_utc=NOW
        ).sha256)
        path = save_private_manifest(one, self.private)
        self.assertEqual(path, save_private_manifest(one, self.private))
        self.assertEqual(load_private_manifest(self.private, one.sha256), one)

    def test_corrupt_manifest_or_collision_fails_closed(self):
        registry = self.registered()
        path = save_private_manifest(registry, self.private)
        path.write_bytes(path.read_bytes().replace(b"synthetic-family", b"changed-family"))
        with self.assertRaisesRegex(ValueError, "mismatch"):
            load_private_manifest(self.private, registry.sha256)
        with self.assertRaisesRegex(ValueError, "different or unsafe"):
            save_private_manifest(registry, self.private)
        with self.assertRaises(ValueError):
            load_private_manifest(self.private, "../unsafe")

    def test_manifest_predecessor_chain_is_required(self):
        first = self.registered()
        second = first.begin_rights_review("O2", actor="synthetic-reviewer", at_utc=NOW)
        with self.assertRaises(FileNotFoundError):
            save_private_manifest(second, self.private)
        first_path = save_private_manifest(first, self.private)
        save_private_manifest(second, self.private)
        self.assertEqual(load_private_manifest(self.private, second.sha256), second)
        first_path.unlink()
        with self.assertRaises(FileNotFoundError):
            load_private_manifest(self.private, second.sha256)

    def test_cli_register_review_acquire_verify_offline(self):
        project = Path(__file__).resolve().parents[1]
        input_file = self.root / "candidate.json"
        input_file.write_text(json.dumps(candidate().model_dump(mode="json")), encoding="utf-8")
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(project / "src")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        base = [sys.executable, str(project / "scripts" / "register_source.py"),
                "--private-root", str(self.private), "--raw-root", str(self.raw)]

        def invoke(digest, *arguments):
            command = [*base]
            if digest is not None:
                command.extend(("--manifest", digest))
            result = subprocess.run(command + list(arguments), capture_output=True, text=True,
                                    env=environment, cwd=project, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

        def manifest_id(output):
            return output.split("source manifest SHA-256: ", 1)[1].split(";", 1)[0]

        first = manifest_id(invoke(None, "register-candidate", "--spec", str(input_file),
                                   "--actor", "synthetic-registrar"))
        self.assertEqual(first, manifest_id(invoke(first, "register-candidate", "--spec",
                                                    str(input_file), "--actor", "synthetic-registrar")))
        fork = subprocess.run(base + ["register-candidate", "--spec", str(input_file),
                                      "--actor", "synthetic-registrar"],
                              capture_output=True, text=True, env=environment, cwd=project, check=False)
        self.assertEqual(fork.returncode, 2)
        self.assertIn("explicit --manifest", fork.stderr)
        duplicate_file = self.root / "duplicate.json"
        duplicate_file.write_text(input_file.read_text(encoding="utf-8").replace(
            '"candidate_id": "O2",', '"candidate_id": "O2", "candidate_id": "O2",'
        ), encoding="utf-8")
        duplicate = subprocess.run(base + ["--manifest", first, "register-candidate", "--spec",
                                          str(duplicate_file), "--actor", "synthetic-registrar"],
                                   capture_output=True, text=True, env=environment, cwd=project, check=False)
        self.assertEqual(duplicate.returncode, 2)
        self.assertIn("duplicate candidate JSON field", duplicate.stderr)
        second = manifest_id(invoke(first, "begin-rights-review", "--id", "O2",
                                    "--actor", "synthetic-reviewer"))
        historical = "2020-01-01T00:00:00+00:00"
        third = manifest_id(invoke(second, "approve-acquisition", "--id", "O2",
                                   "--reviewer", "synthetic-reviewer",
                                   "--permission-scope", "synthetic test only",
                                   "--evidence-ref", "rights/review.txt",
                                   "--reviewed-at-utc", historical))
        fourth = manifest_id(invoke(third, "register-artifact", "--id", "O2",
                                    "--raw-ref", "sample.bin", "--custodian", "synthetic-custodian",
                                    "--method", "synthetic local fixture", "--acquired-at-utc", historical))
        self.assertIn("verified", invoke(fourth, "verify", "--id", "O2"))
        exported = json.loads(invoke(fourth, "export-a"))
        self.assertEqual(exported["a_artifacts"], [])
        self.assertEqual(exported["pending_a_lineage_review"][0]["candidate_id"], "O2")
        self.assertNotIn("raw_artifact_ref", json.dumps(exported))

    def test_quarantine_and_rejection_record_history(self):
        registry = self.registered().quarantine("O2", actor="synthetic-reviewer", at_utc=NOW,
                                                 reason="unknown source collection")
        self.assertEqual(registry.get("O2").lifecycle, "quarantined")
        self.assertEqual(registry.get("O2").audit_history[-1].reason, "unknown source collection")
        rejected = self.registered().reject("O2", actor="synthetic-reviewer", at_utc=NOW,
                                            reason="rights blocked")
        self.assertEqual(rejected.get("O2").permission_status, "blocked")
        with self.assertRaises(ValueError):
            rejected.reject("O2", actor="synthetic-reviewer", at_utc=NOW, reason="again")

    def test_unprotected_enrichment_preserves_original_and_unknown_facts(self):
        original = self.registered(candidate(scenario_family=None))
        original_bytes = original.serialize()
        first_path = save_private_manifest(original, self.private)
        enriched = original.enrich_metadata(
            "O2", updates={"sensors": ["synthetic-sensor"]}, reviewer="synthetic-reviewer",
            reviewed_at_utc=NOW, reason="verified synthetic sensor inventory",
            evidence_refs=("https://example.invalid/synthetic/sensors",), private_root=self.private,
        )
        record = enriched.get("O2")
        self.assertEqual(record.sensors, ("synthetic-sensor",))
        self.assertIsNone(record.collection_id)
        self.assertIsNone(record.scenario_family)
        self.assertEqual(record.metadata_history[0].before, original.get("O2").candidate_spec())
        self.assertEqual(record.metadata_history[0].after, record.candidate_spec())
        self.assertEqual(record.audit_history[-1].action, "enrich_metadata")
        self.assertEqual(enriched.predecessor_sha256, original.sha256)
        save_private_manifest(enriched, self.private)
        self.assertEqual(first_path.read_bytes(), original_bytes)
        self.assertEqual(load_private_manifest(self.private, enriched.sha256), enriched)
        self.assertNotIn("metadata_history", original.get("O2").model_dump(mode="json"))
        self.assertIs(enriched.enrich_metadata(
            "O2", updates={"sensors": ["synthetic-sensor"]}, reviewer="synthetic-reviewer",
            reviewed_at_utc=NOW, reason="same verified fact",
            evidence_refs=("https://example.invalid/synthetic/sensors",), private_root=self.private,
        ), enriched)

    def test_protected_lineage_fill_requires_private_authorization(self):
        original = self.registered(candidate(scenario_family=None))
        args = dict(
            candidate_id="O2", updates={"collection_id": "synthetic-collection",
                                        "scenario_family": "synthetic-family"},
            reviewer="synthetic-reviewer", reviewed_at_utc=NOW,
            reason="verified synthetic lineage", evidence_refs=("https://example.invalid/lineage",),
            private_root=self.private,
        )
        with self.assertRaisesRegex(ValueError, "authorization"):
            original.enrich_metadata(**args)
        approval = self.private / "rights" / "lineage-approval.txt"
        approval.write_text("SYNTHETIC owner authorization for collection_id and scenario_family", encoding="utf-8")
        enriched = original.enrich_metadata(
            **args, authorization_ref="rights/lineage-approval.txt",
            authorizer="synthetic-owner", authorized_at_utc=NOW,
        )
        entry = enriched.get("O2").metadata_history[0]
        self.assertEqual(entry.authorization.fields, ("collection_id", "scenario_family"))
        self.assertEqual(entry.reviewer, "synthetic-reviewer")
        self.assertEqual(entry.reason, "verified synthetic lineage")
        self.assertEqual(entry.evidence_refs, ("https://example.invalid/lineage",))
        enriched.verify_metadata_authorizations("O2", private_root=self.private)
        approval.write_text("changed synthetic approval", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "authorization SHA-256 mismatch"):
            enriched.verify_metadata_authorizations("O2", private_root=self.private)
        pending = enriched.begin_rights_review("O2", actor="synthetic-reviewer", at_utc=NOW)
        with self.assertRaisesRegex(ValueError, "authorization SHA-256 mismatch"):
            pending.approve_acquisition(
                "O2", private_root=self.private, evidence_ref="rights/review.txt",
                reviewer="synthetic-reviewer", permission_scope="synthetic only",
                reviewed_at_utc=NOW, recorded_at_utc=NOW,
            )

    def test_enrichment_rejects_identity_rights_conflicts_and_late_updates(self):
        registry = self.registered()
        args = dict(
            reviewer="synthetic-reviewer", reviewed_at_utc=NOW,
            reason="synthetic evidence", evidence_refs=("https://example.invalid/evidence",),
            private_root=self.private,
        )
        for updates in (
            {"source_reference": "https://example.invalid/other"},
            {"upstream_revision": "other"}, {"candidate_id": "O5"},
            {"environment_candidate": "B"}, {"provisional_role": "b_reserved"},
            {"license_status": "unknown"}, {"scenario_family": "different"},
            {"sensors": None},
        ):
            with self.subTest(updates=updates), self.assertRaises((ValueError, ValidationError)):
                registry.enrich_metadata("O2", updates=updates, **args)
        with self.assertRaises((ValueError, ValidationError)):
            registry.enrich_metadata("O2", updates={"sensors": ["one"]},
                                     evidence_refs=(), **{key: value for key, value in args.items()
                                                        if key != "evidence_refs"})
        with self.assertRaisesRegex(ValueError, "pre-approval"):
            self.acquired().enrich_metadata("O2", updates={"sensors": ["one"]}, **args)

    def test_metadata_revision_chain_and_tampering_are_detected(self):
        original = self.registered(candidate(scenario_family=None))
        first = original.enrich_metadata(
            "O2", updates={"sensors": ["one"]}, reviewer="reviewer", reviewed_at_utc=NOW,
            reason="sensor evidence", evidence_refs=("https://example.invalid/sensor",),
            private_root=self.private,
        )
        second = first.enrich_metadata(
            "O2", updates={"log_sources": ["sysmon"]}, reviewer="reviewer", reviewed_at_utc=NOW,
            reason="log evidence", evidence_refs=("https://example.invalid/log",),
            private_root=self.private,
        )
        save_private_manifest(original, self.private)
        save_private_manifest(first, self.private)
        save_private_manifest(second, self.private)
        self.assertEqual(second.get("O2").metadata_history[1].before,
                         first.get("O2").candidate_spec())
        self.assertEqual(load_private_manifest(self.private, second.sha256), second)
        envelope = json.loads(second.serialize())
        envelope["payload"]["records"][0]["metadata_history"][1]["before"]["sensors"] = None
        envelope["sha256"] = hashlib.sha256(canonical_bytes(envelope["payload"])).hexdigest()
        with self.assertRaises((ValueError, ValidationError)):
            SourceRegistry.deserialize(canonical_bytes(envelope))

    def test_partial_stage_and_interrupted_publication_recover_without_reuse(self):
        registry = self.registered()
        manifest_dir = self.private / "source-manifests"
        manifest_dir.mkdir()
        abandoned = manifest_dir / ".pending-abandoned.tmp"
        abandoned.write_bytes(b"partial synthetic write")
        with mock.patch("egis_soc.source_registry.os.link", side_effect=OSError("interrupted publish")):
            with self.assertRaisesRegex(OSError, "interrupted publish"):
                save_private_manifest(registry, self.private)
        self.assertFalse((manifest_dir / f"{registry.sha256}.json").exists())
        self.assertEqual(list(manifest_dir.glob(".pending-*.tmp")), [abandoned])
        path = save_private_manifest(registry, self.private)
        self.assertEqual(path.read_bytes(), registry.serialize())
        self.assertEqual(abandoned.read_bytes(), b"partial synthetic write")
        self.assertEqual(save_private_manifest(registry, self.private), path)

    def test_partial_digest_path_fails_closed_and_existing_bytes_are_unchanged(self):
        registry = self.registered()
        manifest_dir = self.private / "source-manifests"
        manifest_dir.mkdir()
        path = manifest_dir / f"{registry.sha256}.json"
        path.write_bytes(b"truncated")
        with self.assertRaisesRegex(ValueError, "different or unsafe"):
            save_private_manifest(registry, self.private)
        self.assertEqual(path.read_bytes(), b"truncated")
        with self.assertRaises(ValueError):
            load_private_manifest(self.private, registry.sha256)

    def test_cli_enrichment_adds_only_verified_offline_metadata(self):
        project = Path(__file__).resolve().parents[1]
        spec_file = self.root / "candidate.json"
        spec_file.write_text(json.dumps(candidate().model_dump(mode="json")), encoding="utf-8")
        updates_file = self.root / "updates.json"
        updates_file.write_text('{"sensors": ["synthetic-sensor"]}', encoding="utf-8")
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(project / "src")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        base = [sys.executable, str(project / "scripts" / "register_source.py"),
                "--private-root", str(self.private)]
        registered = subprocess.run(base + ["register-candidate", "--spec", str(spec_file),
                                            "--actor", "synthetic-registrar"],
                                    capture_output=True, text=True, env=environment, cwd=project)
        self.assertEqual(registered.returncode, 0, registered.stderr)
        digest = registered.stdout.split("source manifest SHA-256: ", 1)[1].split(";", 1)[0]
        reviewed_at = datetime.now(timezone.utc).isoformat()
        enriched = subprocess.run(base + ["--manifest", digest, "enrich-metadata", "--id", "O2",
                                          "--updates", str(updates_file), "--reviewer", "synthetic-reviewer",
                                          "--reviewed-at-utc", reviewed_at, "--reason", "synthetic inventory",
                                          "--evidence-ref", "https://example.invalid/sensors"],
                                  capture_output=True, text=True, env=environment, cwd=project)
        self.assertEqual(enriched.returncode, 0, enriched.stderr)
        updated_digest = enriched.stdout.split("source manifest SHA-256: ", 1)[1].split(";", 1)[0]
        self.assertEqual(load_private_manifest(self.private, updated_digest).get("O2").sensors,
                         ("synthetic-sensor",))


    def test_a_export_needs_separate_authorization_after_acquisition(self):
        registry = self.acquired_persisted()
        self.assertEqual(registry.get("O2").rights_review.intended_use, "acquisition_only")
        self.assertEqual(json.loads(registry.export_a_development())["a_artifacts"], [])
        with self.assertRaises(PermissionError):
            registry.export_a_development(candidate_id="O2")
        with self.assertRaises(ValueError):
            registry.export_a_development(
                candidate_id="O2", private_root=self.private, raw_root=self.raw,
                trusted_authorization_sha256="0" * 64,
            )

    def test_private_diagnostic_decision_does_not_release_a(self):
        registry = self.acquired_persisted()
        decision = self.authorization(
            registry, authorized_use="private_diagnostic",
            rights_scope="private_research_only", lineage_disposition="unknown",
        )
        save_authorization_decision(decision, self.private)
        self.assertEqual(verify_source_authorization(
            registry, "O2", required_use="private_diagnostic",
            private_root=self.private, raw_root=self.raw,
            trusted_head_sha256=decision.sha256,
        ), decision)
        with self.assertRaises(PermissionError):
            self.authorized_export(registry, decision)

    def test_complete_synthetic_decision_releases_only_bound_metadata(self):
        registry = self.acquired_persisted()
        original_manifest = registry.serialize()
        decision = self.authorization(registry)
        save_authorization_decision(decision, self.private)
        self.assertEqual(load_authorization_head(self.private, "O2", decision.sha256), decision)
        released = json.loads(self.authorized_export(registry, decision))
        self.assertEqual(released["a_artifacts"], [{
            "candidate_id": "O2",
            "artifact_reference": registry.get("O2").artifact_reference,
            "artifact_sha256": registry.get("O2").persisted_sha256,
            "authorization_decision_id": decision.decision_id,
            "authorization_sha256": decision.sha256,
        }])
        self.assertNotIn(b"raw_artifact_ref", self.authorized_export(registry, decision))
        self.assertEqual(registry.serialize(), original_manifest)
        self.assertEqual(registry.get("O2").record_version, 4)

    def test_authorization_fails_on_artifact_hash_substitution(self):
        registry = self.acquired_persisted()
        wrong_hash = self.authorization(registry, artifact_sha256="0" * 64)
        save_authorization_decision(wrong_hash, self.private)
        with self.assertRaises(PermissionError):
            self.authorized_export(registry, wrong_hash)

    def test_authorization_fails_on_artifact_reference_substitution(self):
        registry = self.acquired_persisted()
        other_ref = self.authorization(
            registry, artifact_reference="https://example.invalid/synthetic/other-artifact",
        )
        save_authorization_decision(other_ref, self.private)
        with self.assertRaises(PermissionError):
            self.authorized_export(registry, other_ref)

    def test_a_export_rejects_changed_or_stale_source_manifest(self):
        registry = self.acquired_persisted()
        decision = self.authorization(registry)
        save_authorization_decision(decision, self.private)
        later = registry.quarantine("O2", actor="synthetic-custodian", at_utc=NOW,
                                    reason="synthetic source review failed")
        save_private_manifest(later, self.private)
        with self.assertRaises(ValueError):
            self.authorized_export(registry, decision)

    def test_authorization_rechecks_actual_artifact_and_rights_bytes(self):
        registry = self.acquired_persisted()
        decision = self.authorization(registry)
        save_authorization_decision(decision, self.private)
        (self.raw / "sample.bin").write_bytes(b"altered synthetic source")
        with self.assertRaises(ValueError):
            self.authorized_export(registry, decision)
        (self.raw / "sample.bin").write_bytes(SYNTHETIC_BYTES)
        (self.private / "rights" / "a-rights.txt").unlink()
        with self.assertRaises((OSError, ValueError)):
            self.authorized_export(registry, decision)

    def test_missing_approval_lineage_and_privacy_evidence_deny_export(self):
        for missing in ("approval", "lineage", "custody"):
            with self.subTest(missing=missing):
                with tempfile.TemporaryDirectory() as temp:
                    original_private = self.private
                    self.private = Path(temp) / "private"
                    self.private.mkdir()
                    (self.private / "rights").mkdir()
                    (self.private / "rights" / "review.txt").write_text(
                        "SYNTHETIC PRIVATE ACQUISITION", encoding="utf-8")
                    try:
                        registry = self.acquired_persisted()
                        decision = self.authorization(registry)
                        save_authorization_decision(decision, self.private)
                        (self.private / "rights" / f"{missing}.txt").unlink()
                        with self.assertRaises((OSError, ValueError)):
                            self.authorized_export(registry, decision)
                    finally:
                        self.private = original_private

    def test_incomplete_reviewer_approval_privacy_and_lineage_fail_closed(self):
        registry = self.acquired_persisted()
        for changes in (
            {"reviewer_id": None}, {"approval_reference": None},
            {"approval_sha256": None}, {"privacy_custody_reference": None},
            {"privacy_custody_sha256": None},
            {"privacy_custody_status": "unknown"},
            {"lineage_disposition": "unknown"}, {"rights_scope": "unknown"},
            {"rights_scope": "private_research_only"},
            {"reviewer_id": "synthetic-owner"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                self.authorization(registry, **changes)
        decision = self.authorization(registry)
        save_authorization_decision(decision, self.private)
        (self.private / "rights" / "custody.txt").write_bytes(b"changed")
        with self.assertRaises(PermissionError):
            self.authorized_export(registry, decision)

    def test_revocation_and_stale_head_prevent_subsequent_export(self):
        registry = self.acquired_persisted()
        approved = self.authorization(registry)
        save_authorization_decision(approved, self.private)
        self.assertEqual(len(json.loads(self.authorized_export(registry, approved))["a_artifacts"]), 1)
        revocation_bytes = b"SYNTHETIC owner revocation of fixture A access"
        (self.private / "rights" / "revocation.txt").write_bytes(revocation_bytes)
        revoked = approved.model_copy(update={
            "version": 2, "predecessor_sha256": approved.sha256, "state": "revoked",
            "decided_at_utc": NOW + timedelta(seconds=1), "revoked_by": "synthetic-owner",
            "revocation_reference": "rights/revocation.txt",
            "revocation_sha256": hashlib.sha256(revocation_bytes).hexdigest(),
        })
        save_authorization_decision(revoked, self.private)
        with self.assertRaises(ValueError):
            self.authorized_export(registry, approved)
        with self.assertRaises(PermissionError):
            self.authorized_export(registry, revoked)
        self.assertTrue((self.private / "authorization-decisions" / "O2" /
                         f"{approved.sha256}.json").is_file())

    def test_reserved_unknown_and_unsafe_authorizations_are_denied(self):
        registry = self.acquired_persisted()
        decision = self.authorization(registry)
        save_authorization_decision(decision, self.private)
        with self.assertRaises(KeyError):
            registry.export_a_development(
                candidate_id="UNKNOWN", private_root=self.private, raw_root=self.raw,
                trusted_authorization_sha256=decision.sha256,
            )
        for spec in (candidate("O1", "metadata_reserved"), candidate("B1", "b_reserved")):
            reserved = self.registered(spec)
            with self.assertRaises(PermissionError):
                reserved.export_a_development(
                    candidate_id=spec.candidate_id, private_root=self.private,
                    raw_root=self.raw, trusted_authorization_sha256=decision.sha256,
                )
        with self.assertRaises(ValidationError):
            self.authorization(registry, approval_reference="../escape.txt")
        with self.assertRaises(ValidationError):
            SourceAuthorizationDecision.model_validate(
                self.authorization(registry).model_dump(mode="python") |
                {"artifact_reference": "file:///outside"}
            )

    def test_authorization_chain_rejects_tampering_and_fork(self):
        registry = self.acquired_persisted()
        pending = self.authorization(registry, state="pending", rights_scope="unknown")
        path = save_authorization_decision(pending, self.private)
        path.write_bytes(path.read_bytes().replace(b"pending", b"rejected"))
        with self.assertRaises(ValueError):
            load_authorization_head(self.private, "O2", pending.sha256)

    def test_unapproved_synthetic_o5_identity_is_denied(self):
        registry = self.acquired_persisted(candidate("O5-JNDI-SYSMON"))
        with self.assertRaises(ValueError):
            registry.export_a_development(
                candidate_id="O5-JNDI-SYSMON", private_root=self.private,
                raw_root=self.raw, trusted_authorization_sha256="0" * 64,
            )

    def test_legacy_acquisition_use_remains_deserializable(self):
        registry = self.acquired()
        original = registry.get("O2").model_dump(mode="json")
        original["rights_review"]["intended_use"] = "internal_a_development"
        legacy = SourceRecord.model_validate(original)
        saved = SourceRegistry((legacy,), registry.revision, registry.predecessor_sha256)
        self.assertEqual(SourceRegistry.deserialize(saved.serialize()), saved)
        self.assertEqual(json.loads(saved.export_a_development())["a_artifacts"], [])


if __name__ == "__main__":
    unittest.main()
