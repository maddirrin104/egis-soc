"""Source-first adjudication of the pinned Phase 5 development batch (offline)."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import tarfile
import zipfile

from fasttrack_verifier import BASE, read, sha
from operational_readiness import file_pins, private_folder, write_new
from phase5_kypo_observations import AUTH_RELATION, EVENT_TYPES, account_key, digest, read_xml
from phase5_kypo_qualification import MAX_RECORD_BYTES, MEMBER, bucket_time, timestamp_ms

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = BASE / "existing-data-reliability-20261206-01"
PREVIOUS_PIN = "1398176ff7b6b027c0675da3108e9523c9de015b32e859a5b2541e1900ff42c8"
CANDIDATE_PIN = "11d22f6400670b66b09afdc894adbcc0940a1f7d70cdf05dc218525132044be0"
AMENDMENT = "Phase5-Delegated-AI-Development-Review-v2"
V1_PIN = "a6ed08a98558bfadab0a7cbf62d049f2a2ed27ad8bc819ebb888875156fca903"
INDEX_PINS = {
    "final-quality-diagnosis-20261205-01": "ac708db407f650fcc19c1aff355dabc159c04ad030d3219ec0c76ad3a9c685b4",
    "socbed-run-boundary-metadata-20261204-01": "8a886d480db7f15d246d955476d90c4c94b7a0c4c7eac866d3f39683b66cc531",
    "dataset-d-admission-20261204-02": "36d0411ebb1540a6fa9ea811507d2f2ebae9cab02cfd9cc4380976e5ab66d83f",
    "dataset-v2-admission-batch-20261204-01": "9d57361fe432c0469a7aed3318a38ae0c88cc55f088b442ac9d32b60d9a19300",
    "dataset-v2-ingest-20261204-02": "824c7619d99bcbaae65e4e3de21910085af7769b0d1b60667a3606b86f5ae886",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def pinned(folder, name):
    manifest = folder / "manifest.json"
    expected = PREVIOUS_PIN if folder == PREVIOUS else INDEX_PINS[folder.name]
    require(sha(manifest) == expected, "MANIFEST_DRIFT")
    path = folder / name
    require(sha(path) == read(manifest)["files_sha256"][name], "RECEIPT_DRIFT")
    return path


def verify_kypo(candidates, receipt):
    archive = BASE / "phase5-kypo-acquisition-01/cz.muni.csirt.WinlogEntry.tgz"
    require(sha(archive) == receipt["archive_sha256"], "KYPO_ARCHIVE_DRIFT")
    locators = {row["decoded_offset"]: row for item in candidates for row in item["locators"]}
    facts = {}
    with tarfile.open(archive, "r:gz") as tar:
        entry = tar.getmember(MEMBER)
        require(entry.isfile(), "KYPO_MEMBER_NOT_REGULAR")
        with tar.extractfile(entry) as member, gzip.GzipFile(fileobj=member) as feed:
            # One forward decompression to the final anchor; only exact anchored
            # lines are parsed. No corpus recount, stage, or near-window inference.
            for offset, loc in sorted(locators.items()):
                feed.seek(offset)
                raw = feed.readline(MAX_RECORD_BYTES + 1)
                require(len(raw) == loc["byte_length"] and hashlib.sha256(raw).hexdigest()
                        == loc["raw_line_sha256"], "KYPO_LOCATOR_DRIFT")
                row = json.loads(raw)
                xml, provider, channel, code, record, computer, windows = read_xml(row["xml"])
                scope = digest([row["exercise_segment"], row["host_ip"], computer,
                                row["host"]["name"], row["beat"]["hostname"]])
                require((channel, code, windows, row["timestamp"], scope, digest([scope, channel, record]))
                        == (loc["channel"], loc["event_code"], loc["windows_event_ms"], loc["receipt_ms"],
                            loc["declared_scope_fingerprint_not_sensor_attestation"],
                            loc["source_coordinate_fingerprint"])
                        and timestamp_ms(row["orig_timestamp"]) == row["timestamp"],
                        "KYPO_SOURCE_FIELDS_DRIFT")
                facts[offset] = (EVENT_TYPES[provider, channel, code], windows, bucket_time(windows),
                                 scope, account_key(xml, scope))
    for item in candidates:
        observations = [facts[loc["decoded_offset"]] for loc in item["locators"]]
        require(all(row[2] == item["published_receipt_interval"] for row in observations),
                "KYPO_RECEIPT_INTERVAL_DRIFT")
        if item["observation"] == AUTH_RELATION:
            left, right = observations
            require(left[0] == "LOGON_FAILURE_RECORDED" and right[0] == "LOGON_SUCCESS_RECORDED"
                    and left[3:] == right[3:] and left[4] and 0 < right[1] - left[1] <= 600_000,
                    "KYPO_RELATION_UNVERIFIED")
        else:
            require(len(observations) == 1 and observations[0][0] == item["observation"],
                    "KYPO_EVENT_UNVERIFIED")
    return len(facts)


def selected_rows(archive, name, hashes):
    rows = {}
    with archive.open(name) as stream:
        last = max(hashes)
        for ordinal in range(1, last + 1):
            raw = stream.readline(MAX_RECORD_BYTES + 1)
            require(raw and len(raw) <= MAX_RECORD_BYTES, "INVALID_SOCBED_FRAME")
            if ordinal in hashes:
                require(hashlib.sha256(raw).hexdigest() == hashes[ordinal], "SOCBED_LOCATOR_DRIFT")
                rows[ordinal] = json.loads(raw)
    return rows


def verify_socbed(candidates, receipt):
    archive = BASE / "eval-public-acquisition-20261204-01/socbed/dataset.zip"
    require(sha(archive) == receipt["archive_sha256"], "SOCBED_ARCHIVE_DRIFT")
    prior = BASE / "final-quality-diagnosis-20261205-01"
    mechanical = read(pinned(prior, "SOCBED-full-mechanical-qualification.json"))
    runs = read(pinned(BASE / "socbed-run-boundary-metadata-20261204-01", "run-boundaries.json"))
    with pinned(prior, "SOCBED-quarantine-ledger.jsonl").open("rb") as stream:
        ledger = [json.loads(line) for line in stream]
    held = {(row["member"], row["ordinal"]) for row in ledger}
    conflicts = sum("MESSAGE_STRUCTURED_FIELD_CONFLICT" in row["reasons"] for row in ledger)
    require(conflicts == mechanical["normalization_quarantine"]["MESSAGE_STRUCTURED_FIELD_CONFLICT"],
            "SOCBED_CONFLICT_LEDGER_MISMATCH")
    reviewed_runs = {row["iteration_locator"]: row for row in receipt["runs"]}
    checked_members = {row["member"]: row for row in mechanical["member_checks"]}
    inventory = []
    joins = 0
    with zipfile.ZipFile(archive) as zipped:
        catalog = Counter(zipped.namelist())
        for meta in runs["metadata_records"]:
            group, console = meta["metadata_member"].rsplit("/", 1)
            iteration = Path(console).stem.rsplit("_", 1)[-1]
            names = [f"{group}/{kind}_{iteration}.jsonl" for kind in ("sigma", "winlogbeat")]
            inventory.append({
                "iteration": f"{group}/{iteration}", "indexed_members_unique": all(catalog[n] == 1 for n in names),
                "windows_mechanical_check_exists": names[1] in checked_members,
                "coordinate_quarantine_rows": sum(row["member"] == names[1] for row in ledger),
                "published_logger_span_is_not_triage": meta["timezone_explicit"],
                "same_run_replay": "TARGETED" if f"{group}/{iteration}" in reviewed_runs else "NOT_RUN",
                "status": "HOLD", "lineage": "SOCBED_SHARED_LAB_UNASSIGNED",
                "reason": "No adequate sensor/clock/tenant attestation and admitted privacy/use disposition",
            })
        for item in candidates:
            run = reviewed_runs[item["source_run"]]
            records = item["locators"]
            member = item["member"]
            require(run["windows_member_sha256"] == checked_members[member]["sha256"]
                    and all((member, r["ordinal_1based"]) not in held for r in records)
                    and records == run["reviewable_scopes"][0], "SOCBED_SCOPE_UNVERIFIED")
            events = selected_rows(zipped, member, {r["ordinal_1based"]: r["raw_line_sha256"] for r in records})
            alerts = {a["ordinal_1based"]: a["raw_line_sha256"] for r in records for a in r["sigma_alert_refs"]}
            seen = selected_rows(zipped, run["sigma_member"], alerts)
            start = datetime.fromisoformat(run["attackconsole"]["first_original_timestamp_string"])
            end = datetime.fromisoformat(run["attackconsole"]["last_original_timestamp_string"])
            identities = set()
            coordinates = set()
            clocks = []
            codes = []
            for loc in records:
                event = events[loc["ordinal_1based"]]
                sys = event["winlog"]
                clock = datetime.fromisoformat(event["@timestamp"])
                identities.add((event["agent"]["id"], sys["computer_name"], event["process"]["entity_id"]))
                coordinates.add((sys["channel"], sys["record_id"]))
                require(sys["channel"] == "Microsoft-Windows-Sysmon/Operational"
                        and sys["provider_name"] == "Microsoft-Windows-Sysmon"
                        and loc["clock_original"] == event["@timestamp"]
                        and loc["event_code"] == str(sys["event_id"]) and start <= clock <= end,
                        "SOCBED_RECORDED_CLOCK_OR_EVENT_UNVERIFIED")
                codes.append(str(sys["event_id"]))
                clocks.append(clock)
                projection = {k: v for k, v in event.items() if k != "pre_detection_id"}
                for ref in loc["sigma_alert_refs"]:
                    alert = seen[ref["ordinal_1based"]]["event"]
                    require({k: v for k, v in alert.items() if k != "pre_detection_id"} == projection,
                            "SOCBED_SIGMA_JOIN_DRIFT")
                    joins += 1
            require(len(identities) == 1 and all(next(iter(identities))) and len(coordinates) == 2
                    and codes == ["1", "13"] and clocks[0] < clocks[1] and alerts,
                    "SOCBED_PROCESS_ENTITY_OR_ORDER_UNVERIFIED")
    return inventory, len(ledger), conflicts, joins


def assess_v2():
    admission = pinned(BASE / "dataset-d-admission-20261204-02", "admission.json")
    result = []
    for row in read(admission)["rows"]:
        if row["admission"] != "ADMITTED_RESTRICTED_LOCAL_TRAIN_ONLY":
            continue
        cid = row["candidate_id"]
        path = pinned(BASE / "dataset-v2-admission-batch-20261204-01", f"{cid}-membership.json")
        card = read(pinned(BASE / "dataset-v2-ingest-20261204-02", f"{cid}/source-card.json"))
        membership = read(path)
        require(sha(path) == row["membership_sha256"] and membership["source_sha256"] == row["source_sha256"]
                and row["original_run_id"] == "UNKNOWN" and row["qualified_independent_component"] is False
                and len(set(membership["include_evidence_ids"])) == row["proposed_unique_members"],
                "V2_AUTHORITY_OR_MEMBERSHIP_DRIFT")
        result.append({"scope_id": cid, "membership_sha256": sha(path),
                       "source_card_sha256": sha(BASE / "dataset-v2-ingest-20261204-02" / cid / "source-card.json"),
                       "source_card_fields": sorted(card), "original_run_id": "UNKNOWN",
                       "scope_role": row["admission"], "canonical_incident_decision": "HOLD",
                       "remaining_uncertainty": "Original run, triaged incident scope/completeness and independent lineage are not established by source admission."})
    return result


def run(output, authority):
    require(sha(ROOT / "docs/phase5-owner-review-and-admission-amendment-v1.md") == V1_PIN, "V1_DRIFT")
    amendment_path = ROOT / "docs/phase5-delegated-ai-development-review-v2.md"
    mandate = authority.read_text(encoding="utf-8-sig")
    require(AMENDMENT in mandate and V1_PIN in mandate and "explicit owner authorization" in mandate,
            "OWNER_DIRECTIVE_MISMATCH")
    folder = private_folder(output)
    timestamp = datetime.now(timezone.utc).isoformat()
    amendment = {"id": AMENDMENT, "sha256": sha(amendment_path)}
    write_new(folder / "owner-authorization.json", {
        "reviewed_utc": timestamp, "authority": "OWNER_DELEGATED", "owner_directive_sha256": sha(authority),
        "owner_directive_sections": ["1", "4 A1–A3", "5–17"], "v1_approved_sha256": V1_PIN,
        "applied_policy": amendment, "scope": "Local development only; no override of factual predicates",
        "item_reviewer": "Codex", "item_reviewer_type": "AI_AGENT",
    })
    candidate_path = pinned(PREVIOUS, "incident-and-observation-candidates.json")
    packet = pinned(PREVIOUS, "owner-review.md")
    require(sha(candidate_path) == CANDIDATE_PIN and CANDIDATE_PIN in packet.read_text(encoding="utf-8"),
            "WRONG_REVIEW_BATCH")
    candidates = read(candidate_path)["candidates"]
    kypo = [c for c in candidates if c["stage"] == "SOURCE_OBSERVATION_CANDIDATE"]
    socbed = [c for c in candidates if c["stage"] == "INCIDENT_CANDIDATE"]
    require(len(kypo) == 11 and len(socbed) == 2, "INCOMPLETE_REVIEW_BATCH")
    kypo_replays = verify_kypo(kypo, read(pinned(PREVIOUS, "kypo-observations.json")))
    iterations, quarantined, conflicts, joins = verify_socbed(socbed, read(pinned(PREVIOUS, "socbed-targeted-qualification-v2.json")))
    v2 = assess_v2()
    decisions = []
    annotations = []
    for item in candidates:
        is_observation = item["stage"] == "SOURCE_OBSERVATION_CANDIDATE"
        cid = item["candidate_id"]
        common = {"candidate_id": cid, "reviewer_type": "AI_AGENT", "actual_actor": "Codex",
                  "authority": "OWNER_DELEGATED", "review_utc": timestamp, "amendment": amendment,
                  "reviewed_manifest_sha256": CANDIDATE_PIN, "not_gold": True}
        refs = [{"member": item["member"], "ordinal": loc.get("line", loc.get("ordinal_1based")),
                 "raw_sha256": loc["raw_line_sha256"]} for loc in item["locators"]]
        reason = ("Source observation verified; no exercise-to-incident boundary, trusted clock/sensor/tenant "
                  "mapping, or admitted privacy and role." if is_observation else
                  "Exact process group and run-local alert verified; no adequate sensor/tenant attestation, "
                  "cross-clock alignment, admitted privacy/use disposition, or cleared lineage role.")
        decisions.append({**common, "evidence_references": refs,
                          "proposed_decision": item["stage"],
                          "final_delegated_development_decision": "ACCEPT" if is_observation else "HOLD",
                          "canonical_admission": "HOLD", "rationale": reason, "remaining_uncertainty": reason})
        for proposal in item["proposed_claims"]:
            label = proposal["label"]
            explanation = {
                "supported": ("Exact source clocks/fields delimit the observation only; same account is not "
                              "session binding and order is not causality." if is_observation else
                              "Distinct Sysmon records 1 and 13 share the export agent, computer and process identity; "
                              "observed timestamp order only, not causality or cross-sensor alignment."),
                "contradicted": "Same uniquely selected registry record reports Event ID 13, not 1.",
                "insufficient": "Neither the registry record nor the linked alert establishes a compromise or a causal chain.",
            }[label]
            annotations.append({**common, "claim": proposal["claim"], "proposed_label": label, "label": label,
                                "reason_code": {"supported": "REPLAYED_OBSERVATION", "contradicted": "SAME_RECORD_FIELD",
                                                "insufficient": "NO_CAUSAL_OR_OUTCOME_EVIDENCE"}[label],
                                "evidence_references": refs[-1:] if label == "contradicted" else refs,
                                "final_delegated_development_decision": "ACCEPT",
                                "rationale": explanation, "remaining_uncertainty": reason,
                                "train_eligible": False, "validation_eligible": False})
    write_new(folder / "ai-review-ledger.json", decisions)
    write_new(folder / "source-first-annotations.json", annotations)
    write_new(folder / "socbed-index-qualification.json", {"iterations": iterations,
              "quarantine_ledger_rows_preserved": quarantined, "original_conflict_dispositions_preserved": conflicts,
              "targeted_sigma_joins_replayed": joins,
              "source_quarantine_receipt_pin": INDEX_PINS["final-quality-diagnosis-20261205-01"]})
    write_new(folder / "v2-scope-adjudication.json", v2)
    write_new(folder / "development-admission.json", {
        "new_incidents": [], "approved_observations": len(kypo), "held_incident_candidates": len(socbed),
        "unique_kypo_locators_replayed": kypo_replays, "new_evidence_ids": 0,
        "snapshot_sha256": sha(pinned(PREVIOUS, "admitted-dataset-snapshot.json")),
        "annotation_qa": {"unique_candidate_claims": len({(a["candidate_id"], a["claim"]) for a in annotations}),
                          "labels": dict(Counter(a["label"] for a in annotations)),
                          "eligibility": "OBSERVATION_QA_ONLY_NOT_TRAIN_OR_VALIDATION"},
        "training_delta": 0, "retained_dataset": "D03", "fresh_validation": "NOT_CREATED",
        "prior_source_findings_sha256": sha(pinned(PREVIOUS, "source-admission-qualification.json")),
        "remaining_source_disposition": {
            "SOCBED": "Selection-only rights/custody basis; unresolved sensor, clock, tenant, privacy and lineage roles.",
            "KYPO": "No attested incident membership/exclusions, sensor/tenant mapping or admitted privacy and role.",
            "D026": "Development activation conditional on unverified custody continuity and source scope; raw not opened.",
            "IOT23": "Exact standalone rights, original export/sensor/clock and scoped disposition unresolved.",
            "PDS_S04_S09": "Required artifact missing for S04; exact cross-file membership still unverified for S09.",
            "OTRF_O5": "Artifact-level license/custody and reserved-lineage disposition unresolved.",
            "BOTSV3": "No authenticated offline native export with scoped membership.",
            "AIT": "Protected; not accessed.",
        },
    })
    write_new(folder / "lineage-and-role-audit.json", {
        "prior_graph_sha256": sha(pinned(PREVIOUS, "lineage-graph.json")),
        "prior_split_sha256": sha(pinned(PREVIOUS, "development-split-manifest.json")),
        "new_roles": [], "independently_qualified_components": 0,
        "protected_overlap": "UNKNOWN_NO_PROTECTED_ACCESS",
        "known_relationships": {"D03": "inherits D02 and authorized V2 train-only ancestry",
                                "KYPO": "one unassigned exercise", "SOCBED": "one unassigned shared lab"},
    })
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--owner-directive", required=True, type=Path)
    args = parser.parse_args()
    run(args.output, args.owner_directive)
