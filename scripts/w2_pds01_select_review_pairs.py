"""Create one protected fifty-pair owner review batch from fixed PDS-01 evidence.

This never reads raw payloads or changes the prior 96-row worklist. Every row
remains AI_PROPOSED / NOT_GOLD pending an actual owner action.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
from collections import Counter
from pathlib import Path

from egis_soc.pds01_owner_review import load_inventory, propose_atomic_field_claim
from egis_soc.public_dev_intake import PublicDevIntake
from egis_soc.public_pilot_intake import _assert_no_links, _canonical


SOURCE_REVIEW_SHA256 = "51aeb24b560367cda8ac768e94fa543a686ece717d4b774e663c793604e5c367"
BOUNDARY_SET_SHA256 = "7e01da6c4eb4db420f285625edd1d0ee462d0e9c737f191e68855c2eeb0f6aa9"
SELECTION = {
    "S05": [("S05-01", 502, "CommandLine"), ("S05-01", 1302, "TargetFilename"),
            ("S05-01", 1699, "Image"), ("S05-01", 1762, "CommandLine"),
            ("S05-01", 1755, "ParentImage")],
    "S08": [("S08-01", 2818, "CommandLine"), ("S08-01", 2925, "CommandLine"),
            ("S08-01", 3738, "CommandLine"), ("S08-01", 3739, "TargetObject"),
            ("S08-01", 3757, "CommandLine")],
    "S01": [("S01-01", 1379, "Image"), ("S01-01", 1488, "Image"),
            ("S01-01", 1491, "TargetObject"), ("S01-01", 7070, "DestinationIp")],
    "S11": [("S11-01", 4166, "ProcessGuid"), ("S11-01", 4128, "TargetFilename"),
            ("S11-01", 7775, "Image"), ("S11-01", 7765, "ParentProcessGuid"),
            ("S11-01", 7788, "CommandLine")],
    "S12": [("S12-01", 10190, "TargetFilename"), ("S12-01", 10310, "CommandLine"),
            ("S12-01", 10325, "TargetFilename"), ("S12-01", 10326, "TargetFilename")],
    "S03": [("S03-01", 4930, "CommandLine"), ("S03-01", 8384, "CommandLine"),
            ("S03-01", 10584, "Image"), ("S03-01", 10657, "Image"),
            ("S03-01", 11743, "DestinationIp")],
    "S02": [("S02-01", 538, "Image"), ("S02-01", 874, "Image"),
            ("S02-01", 7799, "Image"), ("S02-01", 8273, "DestinationIp")],
    "S07": [("S07-01", 8111, "Image"), ("S07-01", 10202, "Image"),
            ("S07-01", 10262, "Image"), ("S07-01", 20757, "ParentImage")],
    "S10": [("S10-01", 8119, "Image"), ("S10-01", 9623, "CommandLine"),
            ("S10-01", 11210, "CommandLine"), ("S10-01", 15371, "CommandLine"),
            ("S10-01", 26781, "CommandLine")],
    "S06": [("S06-03", 4709, "Image"), ("S06-03", 15449, "Image"),
            ("S06-03", 15565, "DestinationIp"), ("S06-03", 57747, "Image"),
            ("S06-03", 79622, "DestinationIp")],
}


def _sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _cell(value: object) -> str:
    text = str(value).replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def _save_new(path: Path, content: bytes) -> str:
    _assert_no_links(path)
    with path.open("xb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    return _sha(content)


def main() -> int:
    workspace = Path(__file__).resolve().parents[1]
    store = PublicDevIntake(workspace)
    status = store.metadata_status()
    pins = sorted(store.local_backup_root.glob("pds01-local-seq*.json"))
    if status["sequence"] != 75 or not pins:
        raise ValueError("unexpected_pds01_head")
    store.verify_external_pin(pins[-1])
    root = store.local_backup_root / "review/source-grounded-v1"
    source_package = root / "owner-batch-seq000075-v1"
    boundary_package = root / "technical-preflight-seq000075-v1"
    source_raw = (source_package / "manifest.json").read_bytes()
    boundary_raw = (boundary_package / "manifest.json").read_bytes()
    if (_sha(source_raw) != SOURCE_REVIEW_SHA256
            or _sha(boundary_raw) != BOUNDARY_SET_SHA256):
        raise ValueError("untrusted_review_or_boundary_package")
    sources = json.loads(source_raw)
    boundaries = json.loads(boundary_raw)
    if (sources["audit_head_sha256"] != status["head_sha256"]
            or boundaries["source_audit_head_sha256"] != status["head_sha256"]):
        raise ValueError("package_audit_head_changed")
    membership: dict[tuple[str, int], tuple[str, str]] = {}
    selected: dict[tuple[str, int], dict[str, object]] = {}
    diagnostics: dict[str, dict[str, object]] = {}
    with (source_package / "annotations.tsv").open("r", encoding="utf-8-sig",
                                                     newline="") as stream:
        for item in csv.DictReader(stream, delimiter="\t"):
            if item["origin"] == "NEW_AI_DIAGNOSTIC_PROPOSAL":
                if item["scenario"] in diagnostics:
                    raise ValueError("more_than_one_diagnostic_per_source")
                diagnostics[item["scenario"]] = item
    if set(diagnostics) != {"S01", "S02", "S07", "S12"}:
        raise ValueError("expected_four_fixed_diagnostics")
    wanted = {(key, ordinal) for triples in SELECTION.values()
              for key, ordinal, _ in triples}
    for diagnostic in diagnostics.values():
        # Exact reference is resolved from the validated inventory below.
        wanted.add((diagnostic["source_key"], -1))
    for group in SELECTION:
        member_path = source_package / f"{group}-membership.tsv"
        if _sha(member_path.read_bytes()) != sources["files_sha256"][member_path.name]:
            raise ValueError("membership_sha256_changed")
        with member_path.open("r", encoding="utf-8-sig", newline="") as stream:
            for item in csv.DictReader(stream, delimiter="\t"):
                key = (item["source_key"], int(item["ordinal"]))
                if key in wanted or (group in diagnostics and
                                      item["provisional_source_ref"]
                                      == diagnostics[group]["source_ref"]):
                    membership[key] = (item["proposed_membership"],
                                       item["provisional_source_ref"])
        for key in {key for key, _, _ in SELECTION[group]} | (
                {diagnostics[group]["source_key"]} if group in diagnostics else set()):
            candidates = list(root.glob(f"{key}-*.events.jsonl"))
            if len(candidates) != 1:
                raise ValueError("inventory_missing")
            content = candidates[0].read_bytes()
            rows = load_inventory(content,
                                  expected_sha256=sources["source_inventory_sha256"][key],
                                  artifact_key=key)
            for row in rows:
                locator = row["locator"]
                if ((key, locator["ordinal"]) in wanted or
                        (group in diagnostics and row["source_ref"]
                         == diagnostics[group]["source_ref"])):
                    selected[(key, locator["ordinal"])] = row
    pair_rows: list[dict[str, object]] = []
    fact_rows: list[dict[str, object]] = []
    for group, triples in SELECTION.items():
        for number, (key, ordinal, field) in enumerate(triples, 1):
            row = selected.get((key, ordinal))
            if row is None or row["group_key"] != group:
                raise ValueError("selected_source_event_missing")
            approved_scope, reference = membership[(key, ordinal)]
            if approved_scope != "PROPOSED_INCLUDE" or reference != row["source_ref"]:
                raise ValueError("selected_event_outside_proposed_boundary")
            proposal = propose_atomic_field_claim(row, field=field)
            proposal["pair_id"] = f"PDS01-{group}-PAIR-{number:02d}"
            pair_rows.append(proposal)
            if number <= 2:
                fact_rows.append({
                    "fact_id": f"PDS01-{group}-FACT-{number:02d}",
                    "scenario": group, "candidate_fact": proposal["claim"],
                    "fixed_source_ref": proposal["source_ref"],
                    "relevant_evidence_field": field,
                    "observed_value": proposal["observed_value"],
                    "human_status": "UNREVIEWED", "gold_status": "NOT_GOLD",
                    "criticality": "PENDING_OWNER_REVIEW",
                    "observability": "PENDING_OWNER_REVIEW",
                    "owner_decision": None, "owner_rationale": None,
                })
        if group in diagnostics:
            old = diagnostics[group]
            matching = [row for row in selected.values()
                        if row["source_ref"] == old["source_ref"]
                        and row["group_key"] == group]
            if len(matching) != 1:
                raise ValueError("diagnostic_source_ref_missing")
            row = matching[0]
            key = (row["artifact_key"], row["locator"]["ordinal"])
            if membership[key] != ("PROPOSED_INCLUDE", row["source_ref"]):
                raise ValueError("diagnostic_outside_proposed_boundary")
            pair_rows.append({
                "pair_id": f"PDS01-{group}-PAIR-05",
                "group_key": group, "artifact_key": row["artifact_key"],
                "source_ref": row["source_ref"],
                "event_time_utc": row["locator"]["event_time_utc"],
                "event_code": row["locator"]["event_code"],
                "field": "FIXED_EVENT_DIAGNOSTIC",
                "observed_value": json.dumps(row["event_fields"], ensure_ascii=False),
                "claim": old["claim"],
                "proposed_label": old["ai_proposed_label"],
                "proposed_rationale": old["expected_interpretation"],
                "human_label": "UNREVIEWED", "human_decision": None,
                "criticality": "PENDING_OWNER_REVIEW",
                "observability": "PENDING_OWNER_REVIEW", "gold_status": "NOT_GOLD",
            })
    if (len(pair_rows) != 50 or len(fact_rows) != 20
            or Counter(row["group_key"] for row in pair_rows)
            != Counter({group: 5 for group in SELECTION})
            or Counter(row["proposed_label"] for row in pair_rows)
            != Counter({"supported": 46, "contradicted": 1, "insufficient": 3})):
        raise ValueError("selected_review_batch_count_or_label_mismatch")
    output = root / "final-review-seq000075-v1"
    _assert_no_links(output)
    output.mkdir()
    output_hashes: dict[str, str] = {}
    pair_buffer = io.StringIO(newline="")
    pair_writer = csv.writer(pair_buffer, delimiter="\t", lineterminator="\n")
    pair_writer.writerow(("pair_id", "scenario", "source_key", "source_ref",
                          "event_time_utc", "event_code", "claim",
                          "relevant_evidence_content", "ai_proposed_label",
                          "ai_proposed_rationale", "human_label", "human_decision",
                          "criticality", "observability", "human_rationale"))
    for proposal in pair_rows:
        pair_writer.writerow((proposal["pair_id"], proposal["group_key"],
                              proposal["artifact_key"], proposal["source_ref"],
                              proposal["event_time_utc"], proposal["event_code"],
                              _cell(proposal["claim"]), _cell(proposal["observed_value"]),
                              proposal["proposed_label"], _cell(proposal["proposed_rationale"]),
                              "UNREVIEWED", "", "PENDING", "PENDING", ""))
    output_hashes["selected-50.tsv"] = _save_new(
        output / "selected-50.tsv", pair_buffer.getvalue().encode("utf-8-sig"))
    fact_buffer = io.StringIO(newline="")
    fact_writer = csv.writer(fact_buffer, delimiter="\t", lineterminator="\n")
    fact_writer.writerow(("fact_id", "scenario", "candidate_fact", "fixed_source_ref",
                          "relevant_evidence_field", "observed_value", "human_status",
                          "gold_status", "criticality", "observability",
                          "owner_decision", "owner_rationale"))
    for fact in fact_rows:
        fact_writer.writerow((fact["fact_id"], fact["scenario"],
                              _cell(fact["candidate_fact"]), fact["fixed_source_ref"],
                              fact["relevant_evidence_field"], _cell(fact["observed_value"]),
                              "UNREVIEWED", "NOT_GOLD", "PENDING", "PENDING", "", ""))
    output_hashes["critical-facts-20.tsv"] = _save_new(
        output / "critical-facts-20.tsv", fact_buffer.getvalue().encode("utf-8-sig"))
    overview = "\n".join([
        "# PDS-01 final consolidated owner review — CANDIDATES ONLY", "",
        "Open the prior ten source sheets and membership TSVs under:",
        str(source_package), "",
        "Source-specific D-020 decisions go in the existing blank template:",
        str(source_package / "owner-decision-template.json"), "",
        "Review `selected-50.tsv`: exactly five evidence-grounded AI proposals per source,",
        "46 Supported, one Contradicted and three Insufficient suggestions.",
        "All human labels/decisions remain UNREVIEWED or blank; no gold is created.",
        "Review `critical-facts-20.tsv`: two source-derived candidates per source,",
        "with criticality and observability still pending owner judgment.", "",
        "Candidate complete byte manifests are in:", str(boundary_package),
        "Their hash set is proposed, not owner-reviewed or independently pinned.", "",
        "Decide ten source rights/privacy/tenant/triage/boundary/membership/lineage",
        "questions and the selected pairs/facts in one protected owner session.",
        "A D-020 source decision is separate from annotation adjudication.",
        "No REAL ID, W1 IncidentBundle or development pilot is accepted here.", "",
    ]).encode("utf-8")
    output_hashes["overview.md"] = _save_new(output / "overview.md", overview)
    receipt = {
        "version": "pds01-final-owner-review-1",
        "status": "AI_PROPOSED_NOT_GOLD",
        "source_review_package_sha256": SOURCE_REVIEW_SHA256,
        "candidate_boundary_set_sha256": BOUNDARY_SET_SHA256,
        "source_audit_sequence": 75,
        "source_audit_head_sha256": status["head_sha256"],
        "selected_pair_count": 50,
        "candidate_critical_fact_count": 20,
        "owner_approved_pair_count": 0,
        "d020_approved_source_count": 0,
        "pilot_accepted_count": 0,
        "output_sha256": output_hashes,
    }
    receipt_raw = _canonical(receipt)
    receipt_hash = _save_new(output / "manifest.json", receipt_raw)
    store.custody_check(workspace)
    print(json.dumps({"output": str(output), "manifest_sha256": receipt_hash,
                      "pairs": 50, "critical_facts": 20, "human_approved": 0},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
