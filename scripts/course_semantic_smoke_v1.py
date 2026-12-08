"""Real selected worker through existing synthetic transport, API and dashboard."""
from argparse import ArgumentParser
from functools import partial
from pathlib import Path
from unittest.mock import patch

import course_opt_operational_v1 as harness
from course_opt_logon_fixture_v1 import LogonFixture
from course_socbed_v1 import read
from egis_soc.homelab_course_semantic_v1 import MODE, run_selected
from operational_readiness import file_pins, private_folder, write_new


def smoke(path, pin, output):
    runner = partial(run_selected, policy_path=path, policy_pin=pin)
    # Only replace the transport fixture and the explicitly injected worker.
    # The app, actual model calls, supervisor and UI are the normal entry points.
    with patch.multiple(harness, MODE=MODE, run_optimized=runner, OperationalPilotTests=LogonFixture):
        harness.smoke(output)
    report = read(output / "analyst-report.json")
    if report["semantic_policy_sha256"] != pin or not report["actual_semantic_forwards"]:
        raise ValueError("selected_semantic_inference_not_observed")
    write_new(output / "selected-semantic-runtime-receipt.json", {
        "mode": MODE, "semantic_policy_sha256": pin, "backend": report["semantic_backend"],
        "representation": report["semantic_representation"], "actual_semantic_forwards": report["actual_semantic_forwards"],
        "operational_shell_smoke": "PASS", "live": "NOT_RUN",
        "files_sha256": file_pins(output),
    })


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--selection", required=True, type=Path)
    parser.add_argument("--selection-pin", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    smoke(args.selection, args.selection_pin, private_folder(args.output))
