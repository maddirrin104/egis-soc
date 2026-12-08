"""Validate owner-completed copies; describe D-043 development S2/S3 only.

No inference, raw access, annotation creation, authentication or final evaluation.
The original hash-pinned blank packet must remain unchanged. Names/times record
attribution, not independent-human authentication. Missing judgments yield NA.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKET_NAME = "d043-owner-semantic-review-20261203-01"
PACKET_SHA = "67697fb93e9f75273a8b737d7fd6e5b56304f6abf85e47ef8d3f17f8b916a22a"
CLAIM_LABEL = "owner_full_claim_label_S_C_I"
CITATION = "owner_citation_semantic_support_yes_no_uncertain"
COVERAGE = "owner_covered_yes_no_uncertain"
EDITABLE = {CLAIM_LABEL, CITATION, COVERAGE, "owner_notes", "reviewer", "reviewed_at_utc"}
CASES = {"S01", "S02", "S03", "S05", "S06", "S07", "S08", "S10", "S11", "S12"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_tsv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    if (not columns or len(set(columns)) != len(columns)
            or any(set(row) != set(columns) or any(v is None for v in row.values()) for row in rows)):
        raise ValueError("invalid_tsv_shape")
    return columns, rows


def validate_copy(template: Path, completed: Path, keys: tuple[str, ...]) -> list[dict[str, str]]:
    columns, original = read_tsv(template)
    actual_columns, actual = read_tsv(completed)
    if columns != actual_columns or len(original) != len(actual):
        raise ValueError("review_population_or_header_changed")
    def index(rows: list[dict[str, str]]) -> dict[tuple[str, ...], dict[str, str]]:
        result = {tuple(row[key] for key in keys): row for row in rows}
        if len(result) != len(rows):
            raise ValueError("duplicate_review_key")
        return result
    expected, observed = index(original), index(actual)
    if expected.keys() != observed.keys():
        raise ValueError("review_membership_changed")
    for key, row in observed.items():
        if any(row[name] != expected[key][name] for name in columns if name not in EDITABLE):
            raise ValueError("immutable_review_content_changed")
        for field, choices in ((CLAIM_LABEL, {"supported", "contradicted", "insufficient"}),
                               (CITATION, {"yes", "no", "uncertain"}),
                               (COVERAGE, {"yes", "no", "uncertain"})):
            if row.get(field, "") not in choices | {""}:
                raise ValueError("invalid_review_choice")
        answered = any(row.get(name, "") for name in (CLAIM_LABEL, CITATION, COVERAGE))
        if answered:
            stamp = row["reviewed_at_utc"]
            try:
                parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("review_utc_required") from exc
            if (not row["reviewer"].strip() or not stamp.endswith("Z")
                    or parsed.tzinfo is None or parsed > datetime.now(timezone.utc)):
                raise ValueError("actual_reviewer_and_utc_required")
            if (any(row.get(field) in {"no", "uncertain"} for field in (CITATION, COVERAGE))
                    or row.get(CLAIM_LABEL) in {"contradicted", "insufficient"}) and not row["owner_notes"].strip():
                raise ValueError("adverse_or_uncertain_judgment_needs_reason")
        if row.get(CITATION) == "yes" and row.get(CLAIM_LABEL) in {"contradicted", "insufficient"}:
            raise ValueError("citation_full_support_conflicts_with_whole_claim_label")
    return actual


def metric(rows: list[dict[str, str]], field: str, positive: set[str]) -> dict:
    unresolved = sum(row[field] in {"", "uncertain"} for row in rows)
    numerator = sum(row[field] in positive for row in rows) if not unresolved else None
    return {"value": numerator / len(rows) if rows and numerator is not None else None,
            "numerator": numerator, "denominator": len(rows), "unresolved": unresolved,
            "na_reason": "INCOMPLETE_OR_UNCERTAIN_OWNER_REVIEW" if unresolved else (
                "EMPTY_POPULATION" if not rows else None)}


def describe(claims: list[dict[str, str]], facts: list[dict[str, str]]) -> dict:
    if (len(claims) != 50 or len(facts) != 38 or {r["case"] for r in claims} != CASES
            or sum(r["stage_origin"] == "S2_retained" for r in claims) != 30
            or any(r["stage_origin"] not in {"S2_retained", "S3_repair"} for r in claims)
            or any(r["stage"] not in {"S2", "S3"} for r in facts)
            or any(not r["citation_ids"] for r in claims)
            or any(sum(r["case"] == case for r in claims) != 5 for case in CASES)
            or {r["fact_id"] for r in facts if r["stage"] == "S2"}
               != {r["fact_id"] for r in facts if r["stage"] == "S3"}):
        raise ValueError("unexpected_fixed_population")
    stages = {}
    for stage in ("S2", "S3"):
        selected = [r for r in claims if stage == "S3" or r["stage_origin"] == "S2_retained"]
        coverage = [r for r in facts if r["stage"] == stage]
        if len(coverage) != 19:
            raise ValueError("unexpected_fact_denominator")
        stages[stage] = {"UCR": metric(selected, CLAIM_LABEL, {"contradicted", "insufficient"}),
                         "CSA": metric(selected, CITATION, {"yes"}),
                         "CFR": metric(coverage, COVERAGE, {"yes"})}
    per_case = {}
    for case in sorted(CASES):
        per_case[case] = {}
        for stage in ("S2", "S3"):
            selected = [r for r in claims if r["case"] == case
                        and (stage == "S3" or r["stage_origin"] == "S2_retained")]
            coverage = [r for r in facts if r["case"] == case and r["stage"] == stage]
            per_case[case][stage] = {
                "UCR": metric(selected, CLAIM_LABEL, {"contradicted", "insufficient"}),
                "CSA": metric(selected, CITATION, {"yes"}),
                "CFR": metric(coverage, COVERAGE, {"yes"})}
    differences = {}
    for name in ("CFR", "UCR", "CSA"):
        a, b = stages["S2"][name]["value"], stages["S3"][name]["value"]
        differences[name] = b - a if a is not None and b is not None else None
    complete = all(m["value"] is not None for values in stages.values() for m in values.values())
    return {"scope": "D043_OWNER_RECORDED_DEVELOPMENT_NOT_GOLD", "status": "PASS_DESCRIPTIVE" if complete else "BLOCKED_REVIEW",
            "stages": stages, "conservative_lineage_components": 1,
            "verified_original_incidents": 0, "per_case": per_case,
            "descriptive_S3_minus_S2": differences,
            "heldout_execution_authorized": False, "confirmatory_eligible": False,
            "noninferiority_test": "NOT RUN", "rq3": "NOT RUN",
            "attribution": "Owner-entered judgments; checker does not authenticate reviewer identity or establish independent gold."}


def private_path(path: Path, private: Path) -> None:
    if (not path.resolve().is_relative_to(private.resolve())
            or path.resolve().is_relative_to(ROOT.resolve())
            or any(p.is_symlink() or p.is_junction() for p in (path, *path.parents))):
        raise ValueError("private_non_reparse_path_required")


def run(dataset_root: Path, claims_path: Path, facts_path: Path, output: Path | None) -> dict:
    private = dataset_root / "development-experiments-v1"
    packet = private / PACKET_NAME
    for path in (packet, claims_path, facts_path):
        private_path(path, private)
    manifest_path = packet / "manifest.json"
    if sha(manifest_path) != PACKET_SHA:
        raise ValueError("original_blank_packet_manifest_changed")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name, expected in manifest["files_sha256"].items():
        if sha(packet / name) != expected:
            raise ValueError("original_blank_packet_changed")
    if sha(ROOT / "experiments/accelerated_research_20261202/rq2-summary.json") != manifest["source_rq2_sha256"]:
        raise ValueError("rq2_source_changed")
    claims = validate_copy(packet / "claim-review.tsv", claims_path, ("case", "claim_id"))
    facts = validate_copy(packet / "fact-coverage.tsv", facts_path, ("case", "fact_id", "stage"))
    report = describe(claims, facts)
    report["pins"] = {"template_manifest": PACKET_SHA, "claims": sha(claims_path),
                      "coverage": sha(facts_path), "runner": sha(Path(__file__)),
                      "rq2_summary": manifest["source_rq2_sha256"]}
    if output is not None:
        private_path(output, private)
        if output.resolve().is_relative_to(packet.resolve()) or output.exists():
            raise ValueError("new_output_outside_original_packet_required")
        with output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--coverage", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = run(args.dataset_root, args.claims, args.coverage, args.output)
    except (ValueError, OSError, KeyError) as exc:
        print(json.dumps({"status": "INVALID_INPUT", "reason": str(exc)}))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS_DESCRIPTIVE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
