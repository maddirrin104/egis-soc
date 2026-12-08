"""Explicit bounded Splunk export to private quarantine; never an admission."""
import argparse
import json
import os
from pathlib import Path
from uuid import uuid4

from egis_soc.homelab_splunk_v1 import SearchPolicy, SearchScope, PilotSearch
from egis_soc.homelab_worker_v1 import Limits, WorkerFailure, supervised
from egis_soc.prospective_lab_v2 import ROOT, decode, local_path, read, sha256


def export(argument, phase):
    policy, tenant, incident = argument
    return {"rows": PilotSearch(policy).search(tenant_id=tenant, incident_id=incident)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--incident", required=True)
    parser.add_argument("--private-root", type=Path, required=True)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    try:
        root = local_path(args.private_root)
        if not root.is_dir() or root.is_relative_to(ROOT):
            raise ValueError("private_quarantine_root_required")
        raw = read(args.policy, 65_536)
        options = decode(raw)
        scopes = tuple(SearchScope(**value) for value in options.pop("scopes"))
        forbidden = set(options) - {"endpoint", "ca_path", "ca_sha256"}
        if forbidden:
            raise ValueError("unsupported_policy_fields")
        policy = SearchPolicy(**options, scopes=scopes,
            token="validation-only" if args.validate_only else os.environ["EGIS_SPLUNK_READ_TOKEN"],
            enabled=not args.validate_only and os.environ.get("EGIS_SPLUNK_PILOT_ENABLED") == "1")
        if not any((scope.tenant_id, scope.incident_id) == (args.tenant, args.incident)
                   for scope in scopes):
            raise PermissionError("unknown_pilot_scope")
        from egis_soc.homelab_splunk_v1 import tls_opener

        tls_opener(policy)  # CA file parse/hash only; no socket opened.
        if args.validate_only:
            print("policy and CA validated offline; no Splunk connection")
            return
        # Fixed one-writer hold, even if another standalone export is invoked.
        lock = root / "ACTIVE"
        if not policy.enabled or (root / "STOP").exists() or (root / "STOP").is_symlink():
            raise PermissionError("pilot_export_disabled")
        with local_path(lock).open("xb"):
            pass
        try:
            result = supervised(export, (policy, args.tenant, args.incident), private_root=root,
                cancelled=lambda: (root / "STOP").exists() or (root / "STOP").is_symlink(),
                limits=Limits(seconds=15, rss_bytes=256 * 1024**2))
            if (root / "STOP").exists() or (root / "STOP").is_symlink():
                raise PermissionError("pilot_export_stopped")
            output = root / (uuid4().hex + ".json")
            pending = output.with_suffix(".pending")
            try:
                with local_path(pending).open("x", encoding="utf-8") as stream:
                    json.dump({**result, "policy_sha256": sha256(raw), "status": "QUARANTINE_NOT_ADMITTED",
                        "tenant_id": args.tenant, "incident_id": args.incident}, stream,
                        ensure_ascii=False, allow_nan=False)
                if (root / "STOP").exists() or (root / "STOP").is_symlink():
                    raise PermissionError("pilot_export_stopped")
                os.replace(pending, output)
            finally:
                pending.unlink(missing_ok=True)
            print("private quarantine receipt written; not authorized for report generation")
        finally:
            lock.unlink()
    except (ValueError, TypeError, KeyError, AttributeError, OSError, WorkerFailure):
        parser.exit(1, "export refused or failed; no admission\n")


if __name__ == "__main__":
    main()
