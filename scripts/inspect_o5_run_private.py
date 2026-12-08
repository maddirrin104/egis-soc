"""Print safe O5 run-relationship aggregates from the D-017 private artifacts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from egis_soc.o5_run_diagnostic import inspect_d017_o5_run, save_private_run_review


def main() -> int:
    project = Path(__file__).resolve().parents[1]
    private_root, raw_root = project / "data" / "private", project / "data" / "raw"
    try:
        review = inspect_d017_o5_run(private_root, raw_root)
        if review != inspect_d017_o5_run(private_root, raw_root):
            raise ValueError("O5 run diagnostic replay differs")
        _path, receipt_sha256 = save_private_run_review(review, private_root)
    except (KeyError, OSError, PermissionError, ValueError) as exc:
        print(f"o5_run_diagnostic_failed:{type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps({"receipt_sha256": receipt_sha256, **review.public_summary()},
                     sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
