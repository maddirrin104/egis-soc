"""Create-only, local course corpus from the publisher's recorded SOCBED runs.

Source scripts are never run. An incident is an alert-anchored slice of one
published simulation iteration, not a reconstruction of an intrusion.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from egis_soc.schemas import EvidenceEvent, EvidenceProvenance, IncidentBundle
from eval_socbed_prepare_v2 import CREDENTIAL, normalize, safe_member
from operational_readiness import file_pins, private_folder, write_new

DATASET = "EGIS-COURSE-DATASET-V1"
FAMILY = "SOCBED-ACSAC2021"
LINEAGE = "SOCBED-ACSAC2021-SHARED-SIMULATION-TEMPLATE"
ROLE = "DEVELOPMENT_VALIDATION_SELECTION_ONLY"
ARCHIVE_PIN = "7eda65f08bbe6f274c1feff178ae132cfd0e8edbdf0a10ef08321259b6facc54"
MECHANICAL_PIN = "c023ee3041dcae540c1e3d6809a45c7490c2b2c9d4c7c8a21642a9a82f50c831"
LEDGER_PIN = "33a6a1841ee134195441b172c26638044a13d60422b1eea2531b368ee0074066"
BOUNDARY_PIN = "2576572d80f3f5bdb6c681b6d6c138905bb019579b9b3640d26c7b0ed1ff7b19"
REVISION = "c264060f0e65ea69c2d891525ae835a543f851ca"
PROVENANCE = ["AI_AGENT", "DETERMINISTIC_QA", "OWNER_DELEGATED",
              "AI_ASSISTED_REFERENCE", "NOT_GOLD", "COURSE_PROJECT_DEVELOPMENT"]
SCENARIO = "publisher-simulation-alert-slice"
MAX_MEMBER = 40 * 1024 * 1024
MAX_LINE = 1024 * 1024
EVENT_FIELDS = ("Image", "ParentImage", "ImageLoaded", "Initiated", "Protocol", "LogonType")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned(path, expected):
    if path.is_symlink() or path.is_junction() or sha(path) != expected:
        raise ValueError(f"pinned source changed: {path.name}")
    return path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def content_id(event):
    return digest({key: value for key, value in event.items() if key != "pre_detection_id"})


def source_rows(archive, name, hasher):
    member = archive.getinfo(name)
    if member.file_size > MAX_MEMBER:
        raise ValueError("ZIP member exceeds limit")
    with archive.open(member) as stream:
        ordinal = 0
        while raw := stream.readline(MAX_LINE + 1):
            ordinal += 1
            if len(raw) > MAX_LINE:
                raise ValueError("JSONL line exceeds limit")
            hasher.update(raw)
            yield ordinal, raw, json.loads(raw)


def minimized_fields(event):
    source = event["event_data"]
    result = {}
    for key in EVENT_FIELDS[:3]:
        value = source.get(key)
        if isinstance(value, str):
            name = re.split(r"[/\\]", value)[-1]
            if re.fullmatch(r"[A-Za-z0-9_ .-]{1,80}\.(?i:exe|dll|sys|ocx|cpl|scr|com)", name):
                result[key] = name
    initiated = source.get("Initiated")
    if str(initiated).casefold() in ("true", "false"):
        result["Initiated"] = str(initiated).casefold()
    protocol = source.get("Protocol")
    if isinstance(protocol, str) and protocol.casefold() in {"tcp", "udp", "icmp", "icmpv6"}:
        result["Protocol"] = protocol.casefold()
    logon = str(source.get("LogonType"))
    if re.fullmatch(r"(?:[0-9]|1[0-3])", logon):
        result["LogonType"] = logon
    return result


def event_projection(event, incident, tenant, host, member, alert_refs):
    evidence_id = "COURSE-EV-" + digest([incident, member, event["ordinal"], event["raw_sha256"]])
    ref = f'{ARCHIVE_PIN}:{member}:{event["ordinal"]}'
    selected = minimized_fields(event)
    canonical = EvidenceEvent(
        evidence_id=evidence_id, incident_id=incident, tenant_id=tenant,
        normalized_fields={"host": host, "provider": event["provider"], "channel": event["channel"],
                           "event_id": event["event_id"], "event_data": selected},
        provenance=EvidenceProvenance(
            source=FAMILY, timestamp_utc=event["timestamp_utc"],
            raw_message="[private archive; resolve exact locator]",
            raw_message_ref=ref, sha256=event["raw_sha256"],
            acquisition_method="PUBLISHER_PINNED_ZIP_JSONL",
        ),
    )
    return {"canonical": canonical.model_dump(mode="json"), "source_locator": {
        "archive_member": member, "ordinal_1based": event["ordinal"],
        "raw_line_sha256": event["raw_sha256"], "archive_sha256": ARCHIVE_PIN,
        "source_timestamp_original": event["timestamp_original"],
        "winlogbeat_clock_semantics": "recorded timestamp; synchronization not attested"},
        "alert_refs": alert_refs}


def qualify_run(archive, member, expected, boundary, quarantined, seen):
    group, filename = member.split("/")
    iteration = filename.removeprefix("winlogbeat_").removesuffix(".jsonl")
    run_id = f"{group}/{iteration}"
    alert_member = f"{group}/sigma_{iteration}.jsonl"
    opened = datetime.fromisoformat(boundary["first_original_timestamp_string"])
    closed = datetime.fromisoformat(boundary["last_original_timestamp_string"])
    if opened.utcoffset() is None or closed.utcoffset() is None or closed <= opened:
        raise ValueError("invalid source run clock span")
    sigma_hash = hashlib.sha256()
    win_hash = hashlib.sha256()
    alerts = defaultdict(list)
    for ordinal, raw, alert in source_rows(archive, alert_member, sigma_hash):
        alerts[content_id(alert["event"])].append(
            {"member": alert_member, "ordinal": ordinal, "raw_sha256": hashlib.sha256(raw).hexdigest()})
    candidates = defaultdict(list)
    count = 0
    for ordinal, raw, source in source_rows(archive, member, win_hash):
        count += 1
        signature = content_id(source)
        if signature in alerts:
            candidates[signature].append((ordinal, raw, source))
    if count != expected["raw_records"] or win_hash.hexdigest() != expected["sha256"]:
        raise ValueError("Windows member differs from the prior receipt")
    incident = "COURSE-SOCBED-" + digest([ARCHIVE_PIN, run_id])[:20]
    tenant = f"{incident}-LOCAL"
    accepted = []
    excluded = Counter()
    for signature, refs in alerts.items():
        matches = candidates[signature]
        if len(matches) != 1:
            excluded["NO_UNIQUE_WINDOWS_MATCH"] += len(refs)
            continue
        ordinal, raw, source = matches[0]
        if ordinal in quarantined or CREDENTIAL.search(raw.decode("utf-8")):
            excluded["PREVIOUS_QUARANTINE_OR_CREDENTIAL_SCREEN"] += len(refs)
            continue
        event = normalize(raw, member, ordinal, ARCHIVE_PIN)
        # Two archives showing the same bytes or full event object do not
        # supply two independent occurrences.
        if signature in seen:
            excluded["EXACT_EVENT_REPEATED_ACROSS_RUNS"] += len(refs)
            continue
        if not opened <= datetime.fromisoformat(event["timestamp_utc"]) <= closed:
            excluded["OUTSIDE_RECORDED_CONSOLE_SPAN"] += len(refs)
            continue
        agent_id = source.get("agent", {}).get("id")
        if not isinstance(agent_id, str) or not agent_id:
            excluded["MISSING_RECORDER_ID"] += len(refs)
            continue
        accepted.append((signature, event, refs, agent_id))
    coordinates = Counter((agent, e["host"], e["channel"], e["event_record_id"])
                          for _, e, _, agent in accepted)
    evidence = []
    for signature, event, refs, agent in sorted(accepted, key=lambda item: item[1]["ordinal"]):
        if coordinates[(agent, event["host"], event["channel"], event["event_record_id"])] != 1:
            excluded["CONFLICTING_COORDINATE"] += len(refs)
            continue
        host = "LABHOST-" + digest([incident, event["host"]])[:12].upper()
        evidence.append(event_projection(event, incident, tenant, host, member, refs))
        seen.add(signature)
    decision = {
        "run_id": run_id, "source_family": FAMILY, "dataset_role": ROLE,
        "status": "ADMITTED" if evidence else "HOLD_FACTUAL_EVIDENCE_MISSING",
        "source_artifact_sha256": ARCHIVE_PIN, "source_member_sha256": win_hash.hexdigest(),
        "alert_member_sha256": sigma_hash.hexdigest(), "source_run_clock_start": opened.isoformat(),
        "source_run_clock_end": closed.isoformat(), "sigma_rows": sum(map(len, alerts.values())),
        "membership_size": len(evidence), "exclusions": dict(excluded),
        "incident_id": incident if evidence else None,
    }
    if not evidence:
        return decision, None
    return decision, build_incident(incident, tenant, run_id, evidence,
        "exact Sigma-to-Windows matches within one publisher simulation run",
        "socbed-course-minimized-v1")


def build_incident(incident, tenant, run_id, evidence, membership, normalization):
    records = [EvidenceEvent.model_validate(item["canonical"]) for item in evidence]
    alert_ids = ["COURSE-ALERT-" + digest(ref) for item in evidence for ref in item["alert_refs"]]
    bundle = IncidentBundle(
        incident_id=incident, tenant_id=tenant, environment_id="SOCBED-COURSE-LOCAL",
        source_dataset=DATASET, scenario_family=SCENARIO, alert_ids=tuple(alert_ids),
        evidence_ids=tuple(e.evidence_id for e in records),
    )
    for event in records:
        bundle.check_scope(event)
    canonical_times = [event.provenance.timestamp_utc for event in records]
    return {
        "bundle": bundle.model_dump(mode="json"), "run_id": run_id, "scenario_id": SCENARIO,
        "source_id": FAMILY, "incident_origin": "RESEARCH_DEFINED_COURSE_PROJECT_INCIDENT",
        "dataset_role": ROLE, "lineage_component_id": LINEAGE, "admission_status": "ADMITTED",
        "admission_scope": membership,
        "normalization_version": normalization, "review_provenance": PROVENANCE,
        "source_artifact_sha256": ARCHIVE_PIN, "source_revision": REVISION,
        "start_time": min(canonical_times).isoformat(), "end_time": max(canonical_times).isoformat(),
        "affected_entities": sorted({e.normalized_fields["host"] for e in records}),
        "evidence_snapshot_sha256": digest(evidence), "evidence_members": evidence,
        "known_limitations": ["Alert slice, not complete timeline or confirmed compromise.",
                              "Recorded clocks, not synchronized clock attestation.",
                              "Minimized private fields; local validation/selection only.",
                              "Repeated simulation template; not independent runs for inference."],
    }



# Hashes of the publisher's exact true_positive rule-name set, read as literals
# from count_tps_suricata.py at REVISION, never executed. Source SHA-256:
# e79cc810657cd6bb8b578e5cd802efd3b9372e838e69f6381bd0b59dfbf4efc5.
SURICATA_RULE_NAMES = frozenset("""
3e55bc1c45c3255c35c899470d809517c2aef196ca0051612b8839588dc9bdae
40a647c19543575c553f3cb1f9457572b3be5049c2329eb564ee8678acd07601
438419e46e4873c134116c8e3ede133341b99c9b3740186d50e831536af61cda
452dbb71f9f2c6c63beaf33e36b5cf89e8849e476df6ec23e2d55235c5936ac5
4f50af552dbcd2e2f109de1c20b826a6c02512f154ae234aa291985e01ad757a
5fa0ef40ccbf0eb5582992977ea3565623b82f9172acf1633c846b85d1b0bbe9
744f4bfd9af385140314604085410c65df6d0b560386220c25a53c49775208a7
7917b6873622f05285bca13e0b70637466970391cb26945229324cb17edb8e1a
87068b031f65bcd0524fa9ebcc77f09dff98258e6baa1622d15d251f871488ad
959e85b9a3900dcd4995b406171e92ee0a8c1d73cbb6a831e85147f17240672b
a141155f89b30f3e693dae98c2a55834651e1f61590287e4cadb3378f6ca6396
a6bab0c7b43f967d33902ddda96a7a7635f186a86022745d90b17e83a50392f4
ad07d1fc2cd4b17ff539504d5e9df6afced4a61e2463ac87525853b57b23e5c1
ae5521bcc479617898ba05036af65991616613324fdc7c07f4eaaddd29e5fb09
b7dea56c7a0dbbd6e498d087bc82a681f38e66a0430ae68cb355de9405021938
c0ff58ef4bb9b351df1f8872021b7165910ef893591d6020f483756a1193ada9
cd0a7d6ad3a50e8512d9763c7bc614cfe5362845c87fb2f1fd314f7f0f70f458
d0283ec2e09b3a2154893fef24dd6d3836b2f835a3e22148898dd2c2dfc594db
ee3c66b633ba495b18d32b465c40bfd66a21471df29d94ce053e9b78aeefe4ef
f1cf2fb26b12f0ebedf6c2136772f3eef85cd29e2c32815001cd5a8864e51266
""".split())
SURICATA = re.compile(
    r"^\[(?P<gid>\d+):(?P<sid>\d+):(?P<rev>\d+)\]\s+(?P<label>[^\[\]\r\n]+?)\s+"
    r"\[Classification: [^\r\n]*?\]\s+\[Priority:\s*(?P<priority>[1-4])\]\s+"
    r"\{(?P<proto>TCP|UDP|ICMP|ICMPV6)\}\s+[^ \r\n]+\s+->\s+[^ \r\n]+\s*$"
)


def qualify_suricata(archive, decision, seen):
    run_id = decision["run_id"]
    group, number = run_id.split("/")
    if not group.endswith("_default") or decision["sigma_rows"]:
        return decision, None
    name = f"{group}/syslog_{number}.jsonl"
    opened = datetime.fromisoformat(decision["source_run_clock_start"])
    closed = datetime.fromisoformat(decision["source_run_clock_end"])
    incident = "COURSE-SOCBED-" + digest([ARCHIVE_PIN, run_id])[:20]
    tenant = f"{incident}-LOCAL"
    hasher = hashlib.sha256()
    evidence, used = [], set()
    counts = Counter()
    for ordinal, raw, row in source_rows(archive, name, hasher):
        if row.get("program") != "suricata":
            continue
        counts["suricata_source_rows"] += 1
        alert = SURICATA.fullmatch(row["message"])
        if not alert or hashlib.sha256(alert["label"].encode()).hexdigest() not in SURICATA_RULE_NAMES:
            counts["OUTSIDE_PUBLISHER_RULE_SET_OR_UNPARSEABLE"] += 1
            continue
        stamp = datetime.fromisoformat(row["@timestamp"])
        if stamp.utcoffset() is None or not opened <= stamp <= closed:
            counts["OUTSIDE_RECORDED_CONSOLE_SPAN"] += 1
            continue
        if CREDENTIAL.search(raw.decode("utf-8")) or not isinstance(row.get("logsource"), str) or not row["logsource"]:
            counts["MISSING_RECORDER_OR_PRIVACY_EXCLUSION"] += 1
            continue
        signature = content_id(row)
        if signature in seen or signature in used:
            counts["EXACT_DUPLICATE_ALERT"] += 1
            continue
        raw_sha = hashlib.sha256(raw).hexdigest()
        evidence_id = "COURSE-EV-" + digest([incident, name, ordinal, raw_sha])
        ref = {"archive_member": name, "ordinal_1based": ordinal, "raw_line_sha256": raw_sha,
               "archive_sha256": ARCHIVE_PIN, "source_timestamp_original": row["@timestamp"],
               "clock_semantics": "recorded syslog timestamp; synchronization not attested"}
        recorder = "SENSOR-" + digest([incident, row["logsource"]])[:12].upper()
        event = EvidenceEvent(
            evidence_id=evidence_id, incident_id=incident, tenant_id=tenant,
            normalized_fields={
                "host": recorder, "provider": "Suricata", "channel": "syslog",
                "event_id": int(alert["sid"]), "event_data": {
                    "Protocol": alert["proto"].lower(), "Priority": alert["priority"],
                    "SignatureId": alert["sid"], "SignatureRevision": alert["rev"],
                }},
            provenance=EvidenceProvenance(
                source=FAMILY, timestamp_utc=stamp, raw_message="[private archive; resolve exact locator]",
                raw_message_ref=f"{ARCHIVE_PIN}:{name}:{ordinal}", sha256=raw_sha,
                acquisition_method="PUBLISHER_PINNED_ZIP_JSONL",
            ),
        )
        used.add(signature)
        evidence.append({"canonical": event.model_dump(mode="json"), "source_locator": ref,
                         "alert_refs": [ref]})
    updated = {**decision, "suricata_member": name, "suricata_member_sha256": hasher.hexdigest(),
               "suricata_dispositions": dict(counts)}
    if not evidence:
        return updated, None
    seen.update(used)
    updated.update(status="ADMITTED", incident_id=incident, membership_size=len(evidence))
    return updated, build_incident(incident, tenant, run_id, evidence,
        "publisher-classified Suricata alerts within one documented simulation run",
        "socbed-course-suricata-minimized-v1")


def write_jsonl(path, rows):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def run(base, out):
    source = pinned(base / "eval-public-acquisition-20261204-01/socbed/dataset.zip", ARCHIVE_PIN)
    prior = base / "final-quality-diagnosis-20261205-01"
    checks = read(pinned(prior / "SOCBED-full-mechanical-qualification.json", MECHANICAL_PIN))
    boundaries = read(pinned(base / "socbed-run-boundary-metadata-20261204-01/run-boundaries.json",
                             BOUNDARY_PIN))
    ledger = pinned(prior / "SOCBED-quarantine-ledger.jsonl", LEDGER_PIN)
    quarantine = defaultdict(set)
    with ledger.open("rb") as stream:
        for raw in stream:
            row = json.loads(raw)
            quarantine[row["member"]].add(row["ordinal"])
    by_console = {row["metadata_member"]: row for row in boundaries["metadata_records"]}
    by_windows = {row["member"]: row for row in checks["member_checks"]}
    admissions, incidents, used = [], [], set()
    with ZipFile(source) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or len(by_windows) != 40 or len(by_console) != 40:
            raise ValueError("ambiguous or incomplete publisher run roster")
        if set(by_windows) != {name for name in names if safe_member(name)}:
            raise ValueError("publisher run roster differs from the prior receipt")
        for member, expected in sorted(by_windows.items()):
            console = member.replace("winlogbeat_", "attackconsole_").removesuffix(".jsonl") + ".log"
            decision, incident = qualify_run(archive, member, expected, by_console[console],
                                             quarantine[member], used)
            if incident is None:
                decision, incident = qualify_suricata(archive, decision, used)
            admissions.append(decision)
            if incident is not None:
                incidents.append(incident)
    write_jsonl(out / "admitted-incidents.jsonl", incidents)
    write_jsonl(out / "incident-admission-results.jsonl", admissions)
    ids = [row["bundle"]["incident_id"] for row in incidents]
    write_new(out / "incident-lineage-manifest.json", {
        "dataset": DATASET, "retained_historical_component": "PDS01_ALL",
        "new_component": LINEAGE, "role": ROLE, "incident_ids": ids,
        "independent_units_claimed": 0, "source_clock_span_is_not_attack_ground_truth": True,
    })
    write_new(out / "dataset-split-manifest.json", {
        "dataset": DATASET, "train": ["PDS01_ALL"], "validation": {LINEAGE: ids},
        "test": [], "conflicts": [], "frozen_historical_splits_changed": False,
        "scope": "course selection only; previously inspected source, no untouched test",
    })
    write_new(out / "incident-expansion-manifest.json", {
        "dataset": DATASET, "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_pin": ARCHIVE_PIN, "source_revision": REVISION, "published_runs": len(admissions),
        "new_incidents": len(incidents), "new_evidence_members": len(used),
        "source_claim": "one bounded alert slice per qualifying publisher run",
        "failed_source_admissions": len(admissions) - len(incidents),
        "files_sha256": file_pins(out),
    })
    print(json.dumps(read(out / "incident-expansion-manifest.json"), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.base, private_folder(args.output))


if __name__ == "__main__":
    main()
