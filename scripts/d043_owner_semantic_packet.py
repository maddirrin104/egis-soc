"""Create a private, blank owner review workbook for saved D-043 S2/S3 claims."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import remediation_actual_v3 as runner
from egis_soc.pds01.accepted_development import load_reviewed_development_rows

ROOT = Path(__file__).resolve().parents[1]
CASES = ("S01", "S02", "S03", "S05", "S06", "S07", "S08", "S10", "S11", "S12")
FILES = ("claim-review.tsv", "fact-coverage.tsv", "README.md")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create(dataset_root: Path, output: Path) -> None:
    private = dataset_root.resolve() / "development-experiments-v1"
    if (output.exists() or output.is_symlink() or output.parent.resolve() != private
            or private.is_symlink() or not private.is_dir()
            or private.is_relative_to(ROOT.resolve())):
        raise ValueError("new_private_output_required")
    summary = json.loads((ROOT / "experiments/accelerated_research_20261202/rq2-summary.json").read_text(encoding="utf-8"))
    if summary["scenarios_n"] != 10 or summary["completed_n"] != 10 or summary["missing_n"]:
        raise ValueError("unexpected_rq2_population")
    by_case = {row["case"]: row for row in summary["cases"]}
    if set(by_case) != set(CASES):
        raise ValueError("unexpected_case_set")
    output.mkdir()
    claims = facts = 0
    with (output / FILES[0]).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(("case", "claim_id", "stage_origin", "claim_text", "citation_ids",
                         "cited_evidence_excerpt_json", "machine_source_field_check",
                         "owner_full_claim_label_S_C_I", "owner_citation_semantic_support_yes_no_uncertain",
                         "owner_notes", "reviewer", "reviewed_at_utc"))
        for case in CASES:
            row = by_case[case]
            archive = private / next(name for name in summary["archive_manifest_sha256"]
                                     if name.startswith(f"remediation-{case}-v3-") )
            runner.check(archive)
            if sha(archive / "manifest.json") != summary["archive_manifest_sha256"][archive.name]:
                raise ValueError("archive_manifest_mismatch")
            result = json.loads((archive / "result.json").read_text(encoding="utf-8"))
            if result["case"] != case or result["s3"]["s2_fork_sha256"] != row["s2_fork_sha256"]:
                raise ValueError("case_or_fork_mismatch")
            data = runner.load_accepted_development_events(dataset_root / "reviewed-development-v1",
                dataset_root / "development-provisional-v1", case)
            scope = {"incident_id": data.incident_id, "tenant_id": data.tenant_id}
            for claim in result["s3"]["final_claims"]:
                excerpts = []
                for eid in claim["citation_ids"]:
                    event = data.resolve(eid, **scope)
                    excerpts.append({"evidence_id": eid, "source_ref": event["source_ref"],
                        "host": event["host"], "event_id": event["event_id"],
                        "timestamp_utc": event["timestamp_utc"],
                        "observed_field": {claim["field"]: event["event_data"].get(claim["field"])}})
                writer.writerow((case, claim["claim_id"],
                    "S3_repair" if "repair_round" in claim else "S2_retained", claim["claim_text"],
                    ",".join(claim["citation_ids"]), json.dumps(excerpts, ensure_ascii=False),
                    "MACHINE_ONLY_SOURCE_FIELD_MATCH", "", "", "", "", ""))
                claims += 1
    with (output / FILES[1]).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(("case", "fact_id", "stage", "reviewed_development_fact_text",
                         "fact_evidence_ids", "stage_claim_texts_json", "owner_covered_yes_no_uncertain",
                         "owner_notes", "reviewer", "reviewed_at_utc"))
        for case in CASES:
            archive = private / next(name for name in summary["archive_manifest_sha256"]
                                     if name.startswith(f"remediation-{case}-v3-"))
            result = json.loads((archive / "result.json").read_text(encoding="utf-8"))
            reviewed = load_reviewed_development_rows(dataset_root / "reviewed-development-v1", case)
            eligible = [fact for fact in reviewed.facts if fact["support_status"] == "supported"
                        and fact["criticality"] in {"high", "medium"} and fact["observability"]]
            for fact in eligible:
                for stage, rows in (("S2", result["s2_claims"]), ("S3", result["s3"]["final_claims"])):
                    kept = [claim["claim_text"] for claim in rows if claim.get("action") == "keep"] if stage == "S2" else [claim["claim_text"] for claim in rows]
                    writer.writerow((case, fact["fact_id"], stage, fact["statement"],
                        ",".join(fact["evidence_ids"]), json.dumps(kept, ensure_ascii=False),
                        "", "", "", ""))
                    facts += 1
    if claims != 50 or facts != 38:
        raise ValueError("review_population_mismatch")
    (output / FILES[2]).write_text(
        "# Private D-043 owner semantic review\n\n"
        "NOT_GOLD. These are blank new judgments, not the 70 accepted development decisions. "
        "Review all 50 final factual claims for full S/C/I support and citation semantic support; "
        "inspect the cited evidence excerpt and the saved source view before marking a row. "
        "Missing evidence means Insufficient, not Contradicted. For 19 eligible development facts, "
        "judge S2 and S3 coverage separately (38 rows). Partial/uncertain coverage is not Yes. "
        "Do not treat machine source-field match as a human label. Add reviewer and actual UTC; "
        "retain the original blank files and save completed copies separately under private custody. "
        "Every numerator/denominator remains NA until all applicable rows and method checks are complete.\n",
        encoding="utf-8")
    manifest = {"scope": "PRIVATE_D043_OWNER_REVIEW_BLANK_NOT_GOLD", "claims": claims,
                "coverage_rows": facts, "source_rq2_sha256": sha(ROOT / "experiments/accelerated_research_20261202/rq2-summary.json"),
                "files_sha256": {name: sha(output / name) for name in FILES}}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def check(output: Path) -> None:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["scope"] != "PRIVATE_D043_OWNER_REVIEW_BLANK_NOT_GOLD"
            or manifest["claims"] != 50 or manifest["coverage_rows"] != 38
            or manifest["source_rq2_sha256"] != sha(ROOT / "experiments/accelerated_research_20261202/rq2-summary.json")
            or {p.name for p in output.iterdir()} != set(FILES) | {"manifest.json"}):
        raise ValueError("review_packet_manifest_mismatch")
    for name in FILES:
        if sha(output / name) != manifest["files_sha256"][name]:
            raise ValueError("review_packet_hash_mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        create(args.dataset_root, args.output)
    check(args.output)
    print("D-043 private blank owner packet: PASS; 50 claims, 38 fact-stage rows, NOT_GOLD")
