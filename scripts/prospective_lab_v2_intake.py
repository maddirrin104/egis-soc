"""Validate one private guest run; zero model calls and no incident admission."""
import argparse
import json
from pathlib import Path

from egis_soc.prospective_lab_v2 import local_path, verify_run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--scope", type=Path, required=True)
    parser.add_argument("--receipt-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        output = local_path(args.output)
        if output.is_relative_to(local_path(args.run)) or output.is_relative_to(Path.cwd()):
            raise ValueError("output_must_be_private_outside_run_and_repository")
        observation = verify_run(args.run, args.scope, args.receipt_sha256.lower())
        stream = output.open("x", encoding="utf-8")
        try:
            with stream:
                json.dump(observation, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
        except (OSError, ValueError):
            output.unlink(missing_ok=True)
            raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        parser.exit(1, "intake rejected: receipt, scope, custody path or exact XML validation failed\n")
    print("verified observation scope; NOT_ADMITTED / NOT_GOLD")


if __name__ == "__main__":
    main()
