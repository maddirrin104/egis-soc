"""D-026 owner-controlled, exact-allowlist acquisition CLI.

No Environment A export, evidence allocation, annotation or pilot acceptance.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from egis_soc.public_pilot_intake import PublicPilotIntake, PublicPilotIntakeError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "verify-key", "acquire", "probe", "pin",
                                           "inspect-xml"))
    parser.add_argument("--key", choices=tuple(f"A{n:02d}" for n in range(1, 19)))
    parser.add_argument("--trusted-head-sha256", default=None)
    parser.add_argument("--observed-head-sha256", default=None)
    args = parser.parse_args()
    if args.action in {"verify-key", "acquire", "probe", "inspect-xml"} and not args.key:
        parser.error(f"{args.action} requires --key")
    if args.action in {"verify-key", "probe", "inspect-xml"} and not args.trusted_head_sha256:
        parser.error(f"{args.action} requires --trusted-head-sha256")
    if args.action == "pin" and not args.observed_head_sha256:
        parser.error("pin requires --observed-head-sha256")
    workspace = Path(__file__).resolve().parents[1]
    try:
        store = PublicPilotIntake(workspace)
        if args.action == "pin":
            result = store.pin_current_head(
                observed_head_sha256=args.observed_head_sha256)
        elif args.action == "verify":
            result = store.verify(trusted_head_sha256=args.trusted_head_sha256)
        elif args.action == "verify-key":
            result = store.verify_one(
                args.key, trusted_head_sha256=args.trusted_head_sha256)
        elif args.action == "acquire":
            result = store.acquire_https(
                args.key, trusted_head_sha256=args.trusted_head_sha256)
        elif args.action == "probe":
            result = store.probe_format(
                args.key, trusted_head_sha256=args.trusted_head_sha256)
        else:
            result = store.inspect_xml_structure(
                args.key, trusted_head_sha256=args.trusted_head_sha256)
    except PublicPilotIntakeError as exc:
        parser.exit(2, f"PUBLIC_PILOT_INTAKE=BLOCKED reason={exc}\n")
    except Exception as exc:
        parser.exit(2, f"PUBLIC_PILOT_INTAKE=FAILED type={type(exc).__name__}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
