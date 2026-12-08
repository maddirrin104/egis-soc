"""Offline W2-01 source registration; never downloads or parses telemetry."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from egis_soc.source_registry import (
    CandidateSpec,
    SourceRegistry,
    load_private_manifest,
    save_private_manifest,
)


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate candidate JSON field: {key}")
        result[key] = value
    return result


def _utc_argument(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("timestamp must be ISO 8601 with a UTC offset") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise argparse.ArgumentTypeError("timestamp must have an explicit UTC offset")
    return parsed


def _args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", type=Path, default=Path("data/private"))
    parser.add_argument("--raw-root", type=Path, default=Path("data/raw"))
    parser.add_argument("--manifest", help="Existing private manifest SHA-256 ID")
    commands = parser.add_subparsers(dest="command", required=True)

    candidate = commands.add_parser("register-candidate")
    candidate.add_argument("--spec", type=Path, required=True, help="Candidate JSON metadata file")
    candidate.add_argument("--actor", required=True)

    pending = commands.add_parser("begin-rights-review")
    pending.add_argument("--id", required=True)
    pending.add_argument("--actor", required=True)

    enrich = commands.add_parser("enrich-metadata")
    enrich.add_argument("--id", required=True)
    enrich.add_argument("--updates", type=Path, required=True, help="JSON object of fill-only metadata")
    enrich.add_argument("--reviewer", required=True)
    enrich.add_argument("--reviewed-at-utc", type=_utc_argument, required=True)
    enrich.add_argument("--reason", required=True)
    enrich.add_argument("--evidence-ref", action="append", required=True)
    enrich.add_argument("--authorization-ref", help="Private authorization file for protected fields")
    enrich.add_argument("--authorizer")
    enrich.add_argument("--authorized-at-utc", type=_utc_argument)

    approve = commands.add_parser("approve-acquisition")
    approve.add_argument("--id", required=True)
    approve.add_argument("--reviewer", required=True)
    approve.add_argument("--permission-scope", required=True)
    approve.add_argument("--evidence-ref", required=True, help="File relative to private root")
    approve.add_argument("--reviewed-at-utc", type=_utc_argument, required=True)

    artifact = commands.add_parser("register-artifact")
    artifact.add_argument("--id", required=True)
    artifact.add_argument("--raw-ref", required=True, help="Existing file relative to raw root")
    artifact.add_argument("--custodian", required=True)
    artifact.add_argument("--method", required=True)
    artifact.add_argument("--acquired-at-utc", type=_utc_argument, required=True)

    verify = commands.add_parser("verify")
    verify.add_argument("--id", required=True)

    for command in ("quarantine", "reject"):
        sub = commands.add_parser(command)
        sub.add_argument("--id", required=True)
        sub.add_argument("--actor", required=True)
        sub.add_argument("--reason", required=True)

    commands.add_parser("export-a")
    args = parser.parse_args()
    if args.command != "register-candidate" and args.manifest is None:
        parser.error("--manifest is required for this command")
    return args


def main() -> int:
    args = _args()
    try:
        if args.manifest is None and (args.private_root / "source-manifests").is_dir():
            if any((args.private_root / "source-manifests").glob("*.json")):
                raise ValueError("existing private manifest requires an explicit --manifest ID")
        registry = (
            load_private_manifest(args.private_root, args.manifest)
            if args.manifest else SourceRegistry()
        )
        now = datetime.now(timezone.utc)
        if args.command == "register-candidate":
            spec = CandidateSpec.model_validate(json.loads(
                args.spec.read_text(encoding="utf-8"), object_pairs_hook=_unique_json_object,
            ))
            registry = registry.register(spec, actor=args.actor, at_utc=now)
        elif args.command == "begin-rights-review":
            registry = registry.begin_rights_review(args.id, actor=args.actor, at_utc=now)
        elif args.command == "enrich-metadata":
            updates = json.loads(args.updates.read_text(encoding="utf-8"),
                                 object_pairs_hook=_unique_json_object)
            registry = registry.enrich_metadata(
                args.id, updates=updates, reviewer=args.reviewer,
                reviewed_at_utc=args.reviewed_at_utc, reason=args.reason,
                evidence_refs=tuple(args.evidence_ref), private_root=args.private_root,
                authorization_ref=args.authorization_ref, authorizer=args.authorizer,
                authorized_at_utc=args.authorized_at_utc,
            )
        elif args.command == "approve-acquisition":
            registry = registry.approve_acquisition(
                args.id, private_root=args.private_root, evidence_ref=args.evidence_ref,
                reviewer=args.reviewer, permission_scope=args.permission_scope,
                reviewed_at_utc=args.reviewed_at_utc, recorded_at_utc=now,
            )
        elif args.command == "register-artifact":
            registry = registry.register_artifact(
                args.id, raw_root=args.raw_root, private_root=args.private_root,
                raw_ref=args.raw_ref, custodian=args.custodian, method=args.method,
                acquired_at_utc=args.acquired_at_utc, recorded_at_utc=now,
            )
        elif args.command == "verify":
            registry.verify_artifact(args.id, raw_root=args.raw_root, private_root=args.private_root)
            print(f"{args.id}: artifact and rights evidence verified")
            return 0
        elif args.command == "quarantine":
            registry = registry.quarantine(args.id, actor=args.actor, at_utc=now, reason=args.reason)
        elif args.command == "reject":
            registry = registry.reject(args.id, actor=args.actor, at_utc=now, reason=args.reason)
        elif args.command == "export-a":
            sys.stdout.buffer.write(registry.export_a_development() + b"\n")
            return 0
        save_private_manifest(registry, args.private_root)
        print(f"source manifest SHA-256: {registry.sha256}; revision: {registry.revision}")
        return 0
    except (OSError, KeyError, ValueError, ValidationError, json.JSONDecodeError) as exc:
        print(f"source registration failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
