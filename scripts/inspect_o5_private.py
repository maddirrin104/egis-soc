"""Run the narrow D-017 O5 private format check; print aggregates only."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from egis_soc.o5_private_diagnostic import (
    correlate_directional_flows, inspect_d017_o5, save_private_diagnostic,
)


def main() -> int:
    project = Path(__file__).resolve().parents[1]
    private_root, raw_root = project / "data" / "private", project / "data" / "raw"
    try:
        reports = inspect_d017_o5(private_root, raw_root)
        if reports != inspect_d017_o5(private_root, raw_root):
            raise ValueError("diagnostic replay differs")
        _path, receipt_sha256 = save_private_diagnostic(reports, private_root)
    except (KeyError, OSError, PermissionError, ValueError) as exc:
        print(f"o5_private_diagnostic_failed:{type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps({
        "purpose": "private_research_diagnostic_only",
        "a_development_release": False,
        "receipt_sha256": receipt_sha256,
        "flow_correlation": correlate_directional_flows(reports),
        "reports": [report.public_summary() for report in reports],
    }, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
