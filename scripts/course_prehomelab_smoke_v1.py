"""Actual frozen challenger smoke through local fixture admission, API and dashboard."""
from argparse import ArgumentParser
from functools import partial
from pathlib import Path
from unittest.mock import patch

import course_final_rq1_smoke_v1 as fixture_worker
import course_opt_operational_v1 as harness
from course_opt_logon_fixture_v1 import LogonFixture
from course_prehomelab_evaluate_v1 import BASE, CandidateModel, validate_selection
from course_socbed_v1 import read
from operational_readiness import file_pins, private_folder, write_new

MODE = "course-prehomelab-scoped-proof-v2-fixture-review-only"


def run_candidate(argument, phase, *, policy_path, policy_pin):
    # Dependency substitution is local to the spawned fixture worker. The
    # generator, NLI model, admission, retrieval, API and AppTest remain actual.
    with patch.multiple(fixture_worker, CandidateModel=CandidateModel,
                        validate_selection=validate_selection, MODE=MODE):
        report = fixture_worker.run_selected(argument, phase, policy_path=policy_path, policy_pin=policy_pin)
    for row in report["claims_for_review"]:
        if row["trace"]["origin"] == "semantic_hypothesis":
            row["state"] = "SEMANTIC_HYPOTHESIS_NOT_CONFIRMED"
    return report


def smoke(output, selection, pin):
    validate_selection(selection, pin)
    runner = partial(run_candidate, policy_path=selection, policy_pin=pin)
    with patch.multiple(harness, MODE=MODE, run_optimized=runner, OperationalPilotTests=LogonFixture):
        harness.smoke(output)
    report = read(output / "analyst-report.json")
    if (report["semantic_policy_sha256"] != pin or not report["actual_semantic_forwards"]
            or any(r["included_in_draft"] and r["reverification"]["state"] != "EVIDENCE_PROVEN"
                   for r in report["repairs"])):
        raise ValueError("frozen_candidate_smoke_contract_unverified")
    write_new(output / "candidate-smoke.json", {
        "status": "PASS_ACTUAL_MODELS_SYNTHETIC_SOURCE", "selection_sha256": pin,
        "mode": MODE, "actual_semantic_forwards": report["actual_semantic_forwards"],
        "live_splunk": "NOT_RUN", "files_sha256": file_pins(output),
    })


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    args = parser.parse_args()
    if not args.selection.resolve().is_relative_to(BASE.resolve()):
        parser.error("selection must be in the private development namespace")
    smoke(private_folder(args.output), args.selection, args.pin)

