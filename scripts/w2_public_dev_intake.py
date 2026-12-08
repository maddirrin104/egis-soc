"""PDS-01 private acquisition CLI; no Environment A or REAL allocation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from egis_soc.public_dev_intake import PublicDevIntake
from egis_soc.public_pilot_intake import PublicPilotIntakeError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "pin", "acquire", "verify-key",
                                           "inspect-xml", "probe", "diagnose-xml",
                                           "review-worklist", "owner-inventory"))
    parser.add_argument("--key")
    parser.add_argument("--custody-pin-path", "--external-pin-path",
                        dest="custody_pin_path", type=Path)
    parser.add_argument("--observed-head-sha256")
    args = parser.parse_args()
    if args.action in {"acquire", "verify-key", "inspect-xml", "probe",
                       "diagnose-xml", "review-worklist", "owner-inventory"} and (
            not args.key or not args.custody_pin_path):
        parser.error(f"{args.action} requires --key and --custody-pin-path")
    if args.action == "pin" and not args.observed_head_sha256:
        parser.error("pin requires --observed-head-sha256")
    workspace = Path(__file__).resolve().parents[1]
    try:
        store = PublicDevIntake(workspace)
        if args.action == "status":
            result = store.metadata_status()
        elif args.action == "pin":
            result = store.pin_current_head(observed_head_sha256=args.observed_head_sha256)
        elif args.action == "acquire":
            result = store.acquire_https(args.key, external_pin_path=args.custody_pin_path)
        elif args.action == "verify-key":
            result = store.verify_one(args.key, external_pin_path=args.custody_pin_path)
        elif args.action == "probe":
            result = store.probe_format(args.key, external_pin_path=args.custody_pin_path)
        elif args.action == "diagnose-xml":
            result = store.diagnose_xml_prefix(
                args.key, external_pin_path=args.custody_pin_path)
        elif args.action == "review-worklist":
            result = store.create_review_worklist(
                args.key, external_pin_path=args.custody_pin_path)
        elif args.action == "owner-inventory":
            result = store.screen_source_for_owner(
                args.key, external_pin_path=args.custody_pin_path)
        else:
            result = store.inspect_xml_structure(
                args.key, external_pin_path=args.custody_pin_path)
    except PublicPilotIntakeError as exc:
        parser.exit(2, f"PUBLIC_DEV_INTAKE=BLOCKED reason={exc}\n")
    except Exception as exc:
        parser.exit(2, f"PUBLIC_DEV_INTAKE=FAILED type={type(exc).__name__}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
