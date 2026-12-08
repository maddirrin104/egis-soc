"""Verify the fast-track inventory and capture a metadata-only quarantine snapshot."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path

from egis_soc.offline_v6 import sha
from egis_soc.operational_runtime import PRIVATE, ROOT
from fasttrack_verifier import ADMISSION, BASE, DATASET, D_PIN, admitted_rows, read, verify_archive
from operational_readiness import file_pins, private_folder, write_new
from pds01_accepted_inventory import inventory as pds_inventory

RAW = Path("D:/ml-for-cs/project/data")
V2 = BASE / "dataset-v2-20261203-01"
V2_PIN = "1d8cf488225c834e47f4bc0e0333754ca673adc4e465d568a2ba72f95530f38d"
BOTS = BASE / "botsv3-acquisition-20261205-01"
BOTS_ARCHIVE = BOTS / "botsv3_data_set.tgz"
BOTS_PIN = "734b7af174347a1c0bda8bec4ed5d2e073c6075d98ff07cafac55c75b5153df1"
SOCBED_ARCHIVE = BASE / "eval-public-acquisition-20261204-01/socbed/dataset.zip"
SOCBED_PIN = "7eda65f08bbe6f274c1feff178ae132cfd0e8edbdf0a10ef08321259b6facc54"
SOCBED_QUAL = BASE / "final-quality-diagnosis-20261205-01/SOCBED-full-mechanical-qualification.json"
SOCBED_CLOSURE = BASE / "closure-evidence-20261205-03"


def sizes(path, pattern):
    files = list(path.rglob(pattern))
    return {"raw_files": len(files), "bytes": sum(p.stat().st_size for p in files)}


def gather():
    verify_archive(V2, V2_PIN)
    verify_archive(SOCBED_CLOSURE, "029fce47d6cb4b9b7947215ccec75b14cb4494710024bf764a908f828dc2ae41")
    for path, expected in ((BOTS_ARCHIVE, BOTS_PIN), (SOCBED_ARCHIVE, SOCBED_PIN)):
        if path.is_symlink() or sha(path) != expected:
            raise ValueError("ACQUIRED_ARCHIVE_DRIFT")

    accepted = PRIVATE / "reviewed-development-v1"
    pds = pds_inventory(accepted)
    rows = admitted_rows()
    admission = read(ADMISSION / "admission.json")
    acquisition = read(V2 / "acquisition-summary.json")["sources"]
    bots = read(BOTS / "archive-inventory.json")
    native = read(BOTS / "execution-03/auth-and-native-status.json")
    socbed = read(SOCBED_QUAL)
    socbed_gate = read(SOCBED_CLOSURE / "socbed-final-targeted.json")
    qa = read(DATASET / "quality-review.json")
    hold = [
        {
            "source": "BOTSv3", "archive": str(BOTS_ARCHIVE), "sha256": BOTS_PIN,
            "status": "HOLD", "qualified_incidents": 0, "qualified_independent_components": 0,
            "native_records": native["native_record_count"], "archive_members": bots["member_count"],
            "blockers": ["authenticated existing guest route/compatible native binary",
                         "native export metadata and source-triaged membership",
                         "original run/sensor/tenant and clock proof", "record-level privacy and lineage"],
            "prior_native_receipt_sha256": sha(BOTS / "execution-03/auth-and-native-status.json"),
        },
        {
            "source": "SOCBED", "archive": str(SOCBED_ARCHIVE), "sha256": SOCBED_PIN,
            "status": "HOLD", "qualified_incidents": socbed["incident_count_qualified"],
            "qualified_independent_components": socbed["independent_lineage_components_qualified"],
            "normalization_counts": socbed["counts"], "blockers": socbed_gate["missing"],
            "prior_qualification_receipt_sha256": sha(SOCBED_QUAL),
        },
    ]
    snapshot = {
        "schema": "fasttrack-quarantine-20261206-01",
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "status": "METADATA_ONLY_NO_NEW_SOURCE_ADMISSION_OR_RAW_COPY",
        "new_eligible_bundles": 0, "new_human_labels": 0, "sources": hold,
    }
    result = {
        "schema": "fasttrack-dataset-inventory-20261206-01", "observed_utc": snapshot["observed_utc"],
        "original_independent_incidents_added": 0, "fresh_validation_incidents": 0,
        "protected_test_or_ood_population_inspected": False,
        "sources": [
            {"source": "Splunk Attack Data / PDS-01", "stage": "TRAIN_ELIGIBLE_DEVELOPMENT",
             "path": str(RAW / "public-dev-raw"), "accepted_path": str(accepted),
             "format": "XML in .log", **sizes(RAW / "public-dev-raw", "*.log"), **pds},
            {"source": "Splunk Attack Data / D-026 staging", "stage": "CANDIDATE_HOLD",
             "path": str(RAW / "public-pilot-raw"), "format": ".log",
             **sizes(RAW / "public-pilot-raw", "*.log"), "bundles": 0, "content_access": False},
            {"source": "V2 Splunk XML + public EVTX", "stage": "EXACT_MEMBERSHIP_TRAIN_ONLY",
             "path": str(V2), "format_counts": {"XML in .log": 20, ".evtx": 8},
             "raw_files": len(acquisition), "bytes": sum(r["bytes"] for r in acquisition),
             "admitted_sources": admission["admitted_source_count"],
             "admitted_events": admission["admitted_unique_members"],
             "original_run_ids": None, "bundles": 0},
            {"source": "OTRF Security-Datasets / O5", "stage": "RAW_ACQUIRED_HOLD",
             "path": str(RAW / "raw/otrf/o5"), "format": "ZIP (Syslog/XML and network capture)",
             **sizes(RAW / "raw/otrf/o5", "*.zip"), "bundles": 0, "content_access": False},
            {"source": "BOTSv3", "stage": "PARTIALLY_PARSED_HOLD", "path": str(BOTS_ARCHIVE),
             "format": "TGZ with native Splunk index buckets", "raw_files": 1,
             "bytes": BOTS_ARCHIVE.stat().st_size, "archive_members": bots["member_count"],
             "raw_events": None, "bundles": 0, "sha256": BOTS_PIN},
            {"source": "SOCBED", "stage": "NORMALIZED_HOLD", "path": str(SOCBED_ARCHIVE),
             "format": "ZIP with Windows JSONL and run metadata", "raw_files": 1,
             "bytes": SOCBED_ARCHIVE.stat().st_size, "source_counts": socbed["counts"],
             "bundles": 0, "sha256": SOCBED_PIN},
            {"source": "Repository fixtures", "stage": "ENGINEERING_TEST_ONLY",
             "path": "tests/fixtures", "fixture_files": len(list((ROOT / "tests/fixtures").glob("*.json"))),
             "bundles_added": 0},
        ],
        "train_snapshot": {
            "path": str(DATASET), "manifest_sha256": D_PIN, "pair_count": len(rows),
            "source_scopes": len({r["source_id"] for r in rows}),
            "labels": dict(Counter(r["label"] for r in rows)),
            "claim_family_counts": dict(Counter(r["claim_type"] for r in rows)),
            "annotation_source": "RULE_DERIVED", "qa_errors": len(qa["errors"]),
            "single_label_templates": len(qa["single_label_templates"]),
            "excluded_historical_exact_evidence_overlap": qa["excluded_historical_and_review_evidence_overlap"],
            "parent_role": "train", "conservative_lineage_groups": 1, "independent_groups": 0,
        },
        "before_after": {
            "accepted_development_bundles": [10, sum(bool(n) for n in pds["incident_counts"].values())],
            "reviewed_pds_facts": [20, pds["reviewed_development_facts"]],
            "reviewed_pds_pairs": [50, pds["reviewed_development_pairs"]],
            "eligible_d02_pairs": [1108, len(rows)], "new_qualified_independent_incidents": [0, 0],
            "fresh_validation_incidents": [0, 0], "new_human_judgments": [0, 0],
        },
    }
    return result, snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    folder = private_folder(args.output)
    record, quarantine = gather()
    write_new(folder / "inventory.json", record)
    write_new(folder / "quarantine.json", quarantine)
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})
    print(json.dumps(record, allow_nan=False))


if __name__ == "__main__":
    main()
