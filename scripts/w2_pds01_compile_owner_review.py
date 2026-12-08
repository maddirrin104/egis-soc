"""Compile private PDS-01 source inventories into one owner review batch.

Reads only already-audited private inventories/worklists. Does not open raw
payloads, append an access event, activate Environment A, or issue REAL IDs.
All outputs are create-only under the D-029 protected local backup.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import os
import re
from collections import Counter
from pathlib import Path

from egis_soc.pds01_owner_review import load_inventory, proposed_membership
from egis_soc.public_dev_intake import PublicDevIntake
from egis_soc.public_pilot_intake import _assert_no_links, _canonical
from egis_soc.scenario_review_packet import validate_artifact_review_packet


REVISION = "eac2f8f675ec31a6618003399dcc53641524e673"
ORDER = ("S05", "S08", "S01", "S11", "S12", "S03", "S02", "S07", "S10", "S06")
SOURCE_META = {
    "S05": ("DCRat Explorer URL", "dcrat/dcrat_explorer_url/dcrat_explorer_url.yml", "Teoderick Contreras", "Generated datasets for dcrat explorer url in attack range."),
    "S08": ("Redline registry modification", "redline/modify_registry/modify_registry.yml", "Teoderick Contreras, Splunk", "Generated datasets for modify registry in attack range."),
    "S01": ("Agent Tesla FTP", "agent_tesla/agent_tesla_ftp/agent_tesla_ftp.yml", "Teoderick Contreras, Splunk", "Generated datasets for agent tesla ftp in attack range."),
    "S11": ("Winter Vivern scheduled task", "winter-vivern/scheduledtask/scheduledtask.yml", "Teoderick Contreras, Splunk", "Generated datasets for scheduledtask in attack range."),
    "S12": ("REvil msmpeng side-load", "revil/msmpeng_side/msmpeng_side.yml", "Teoderick Contreras", "side loading dll to load evil ransomware using msmpeng.exe application"),
    "S03": ("Brute Ratel ISO DLL", "brute_ratel/iso_version_dll_campaign/iso_version_dll_campaign.yml", "Teoderick Contreras, Splunk", "Generated datasets for iso version dll campaign in attack range."),
    "S02": ("Agent Tesla SMTP", "agent_tesla/agent_tesla_smtp/agent_tesla_smtp.yml", "Teoderick Contreras, Splunk", "Generated datasets for agent tesla smtp in attack range."),
    "S07": ("Olympic Destroyer", "olympic_destroyer/olympic_destroyer.yml", "Teoderick Contreras", "Generated datasets for olympic destroyer in attack range."),
    "S10": ("WinPEAS", "winpeas/winpeas.yml", "Teoderick Contreras, Splunk", "Generated datasets for winpeas in attack range."),
    "S06": ("FIN7 JS2", "fin7/fin7_js_2/fin7_js_2.yml", "Teoderick Contreras", "fin7 js implant data sets."),
}


def _sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _save_new(path: Path, content: bytes) -> str:
    _assert_no_links(path)
    with path.open("xb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    return _sha(content)


def _text(value: object, limit: int = 250) -> str:
    rendered = str(value).replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return rendered[:limit]


def _md(value: object, limit: int = 250) -> str:
    return html.escape(_text(value, limit)).replace("|", "&#124;")


def _redact_preview(value: object) -> str:
    """Mask likely credential arguments in derived display only, never source."""
    rendered = str(value)
    rendered = re.sub(
        r'(?i)(\s(?:-p|/p|--password)\s+)("[^"]*"|\S+)',
        r'\1[REDACTED_CREDENTIAL]', rendered)
    rendered = re.sub(
        r'(?i)(password\s*=\s*)("[^"]*"|\S+)',
        r'\1[REDACTED_CREDENTIAL]', rendered)
    return rendered


def _tsv(value: object) -> str:
    rendered = _text(_redact_preview(value), 3000)
    return "'" + rendered if rendered.lstrip().startswith(("=", "+", "-", "@")) else rendered


def _table(counter: Counter[str]) -> str:
    return ", ".join(f"{_md(key, 80)}: {count}" for key, count in counter.most_common())


def _receipt_hashes(workspace: Path) -> dict[str, tuple[str, int]]:
    content = (workspace / "docs/datasets/w2-pds01-acquisition-review-2026-10-26.md"
               ).read_text(encoding="utf-8")
    rows = re.findall(
        r"^\| (S\d\d-\d\d) \| `([0-9a-f]{64})` \| (\d+) \|$",
        content, re.M)
    if len(rows) != 12:
        raise ValueError("expected_12_pinned_worklist_receipts")
    return {key: (digest, int(count)) for key, digest, count in rows}


def _row_lookup(rows: list[dict[str, object]], selector: dict[str, object]
                ) -> dict[str, object]:
    matches = [row for row in rows if row["artifact_key"] == selector["artifact_key"]
               and row["locator"]["ordinal"] == selector["ordinal"]]
    if len(matches) != 1:
        raise ValueError("boundary_or_timeline_locator_missing")
    return matches[0]


def _group_sheet(group: str, rule: dict[str, object], *, rows: list[dict[str, object]],
                 summaries: list[dict[str, object]], worklists: list[dict[str, object]],
                 worklist_hashes: dict[str, str],
                 membership_counts: Counter[str], overlap: dict[str, int],
                 start: dict[str, object], end: dict[str, object]) -> str:
    title, yaml_path, author, description = SOURCE_META[group]
    yaml_url = (f"https://raw.githubusercontent.com/splunk/attack_data/{REVISION}/"
                f"datasets/malware/{yaml_path}")
    first = min(summary["observed_first_utc"] for summary in summaries)
    last = max(summary["observed_last_utc"] for summary in summaries)
    hosts: Counter[str] = Counter()
    codes: Counter[str] = Counter()
    providers: Counter[str] = Counter()
    channels: Counter[str] = Counter()
    fields: Counter[str] = Counter()
    for summary in summaries:
        hosts.update(summary["host_counts"])
        codes.update(summary["event_code_counts"])
        providers.update(summary["provider_counts"])
        channels.update(summary["channel_counts"])
        fields.update(summary["selected_field_presence"])
    timeline = [_row_lookup(rows, selector) for selector in rule["key_events"]]
    timeline.extend((start, end))
    timeline = list({item["source_ref"]: item for item in timeline}.values())
    timeline.sort(key=lambda item: (item["locator"]["event_time_utc"],
                                    item["artifact_key"], item["locator"]["ordinal"]))
    lines = [
        f"# {group} — {title} | PRIVATE OWNER REVIEW | v1", "",
        "**Status:** AI_PROPOSED / UNREVIEWED. No D-020 approval, gold, REAL ID or pilot admission.",
        f"Pinned YAML: {yaml_url}",
        f"YAML author: {_md(author)}. YAML environment: `attack_range`; upstream original-run ID: `UNKNOWN`.",
        f"YAML description (source assertion, not telemetry fact): {_md(description, 250)}",
        f"Pinned repository revision: `{REVISION}`. Repository LICENSE: Apache-2.0; per-payload rights/privacy: `UNKNOWN`.",
        "", "## Required source files and measured acquisition hashes", "",
        "| Key | Source path | Actual bytes | Measured SHA-256 |",
        "| --- | --- | ---: | --- |",
    ]
    for summary in summaries:
        lines.append(f"| {summary['artifact_key']} | `{_md(summary['repository_path'])}` | "
                     f"{summary['source_bytes']:,} | `{summary['artifact_sha256']}` |")
    lines.append("")
    lines.append("Existing private worklists, unchanged: " + ", ".join(
        f"`{key}` SHA-256 `{digest}`" for key, digest in sorted(worklist_hashes.items())))
    lines.extend(["", "## Observed inventory and boundary proposal", "",
                  f"- Entire declared collection span: `{first}` through `{last}` UTC. "
                  "This is telemetry coverage, not an incident boundary.",
                  f"- Proposed review window: `{start['locator']['event_time_utc']}` through "
                  f"`{end['locator']['event_time_utc']}` UTC, inclusive. "
                  f"Start evidence `{start['source_ref']}`; end evidence `{end['source_ref']}`.",
                  f"- Why these endpoints were proposed: {_md(rule['boundary_rationale'], 500)} "
                  "The owner must accept, narrow or reject them after inspecting exact source events.",
                  "- Inclusion rule: every physical XML record in every declared file whose parsed UTC "
                  "timestamp is inside that inclusive window and whose `Computer` is in the observed "
                  "host inventory. Exact duplicate source bytes across files are provisionally excluded. "
                  "The manifest below enumerates **all** records, including excluded time/host/duplicate rows.",
                  f"- Proposed counts: included **{membership_counts['PROPOSED_INCLUDE']:,}**, "
                  f"excluded by time **{membership_counts['PROPOSED_EXCLUDE_TIME']:,}**, "
                  f"host **{membership_counts['PROPOSED_EXCLUDE_HOST']:,}**, "
                  f"exact duplicate **{membership_counts['PROPOSED_EXCLUDE_DUPLICATE']:,}**. "
                  "No membership is owner-approved.",
                  "- The complete `.membership.tsv` is the mechanically generated proposal. "
                  "Record-level owner corrections and rationale are required before an incident bundle.",
                  f"- Host inventory (`Computer`, private): {_table(hosts)}. "
                  "These are source hosts, not an approved tenant or incident scope.",
                  f"- Provider counts: {_table(providers)}. Channel counts: {_table(channels)}.",
                  f"- Event ID counts: {_table(codes)}.",
                  f"- Relevant field presence: {_table(fields)}.",
                  "", "## Key source events for owner triage", "",
                  "Every row is an exact provisional source locator; values are truncated previews of "
                  "untrusted source text. Inspect the fixed XML slice before deciding a fact or label.", "",
                  "| UTC | Source / ordinal | Event ID | Host | Locator | Observed fields (preview) |",
                  "| --- | --- | ---: | --- | --- | --- |"])
    for item in timeline:
        locator = item["locator"]
        display_fields = {key: _redact_preview(value)
                          for key, value in item["event_fields"].items()
                          if key in {"Image", "ParentImage", "CommandLine", "TargetFilename",
                                     "TargetObject", "Details", "DestinationIp", "DestinationPort"}}
        lines.append(
            f"| {locator['event_time_utc']} | {item['artifact_key']} / {locator['ordinal']} | "
            f"{locator['event_code']} | {_md(item['host'], 90)} | `{item['source_ref']}` | "
            f"{_md(json.dumps(display_fields, ensure_ascii=False), 380)} |")
    lines.extend(["", "## Overlap, missing evidence and source rights", "",
                  f"- Exact raw-row hash reuse within this group: **{overlap['raw_duplicate_count']}**. "
                  f"Cross-file host/channel/EventRecordID collisions: **{overlap['record_key_collision_count']}**. "
                  "A collision is an investigation flag, not automatically a duplicate run.",
                  "- S01/S02 share family and date; their independently acquired paths do not establish "
                  "separate original runs. S06's three declared files are one collection and may overlap. "
                  "All PDS-01 ancestry remains one train/designated-pilot component.",
                  "- Only the listed Sysmon telemetry was declared. No independent alert, Security, EDR, "
                  "packet trace, endpoint outcome or complete attack history is established by this packet.",
                  "- Verified metadata: pinned YAML author/description/environment/source paths and "
                  "repository Apache-2.0 LICENSE. Owner judgment required: contributed-payload rights, "
                  "privacy/PII inspection, retained notices, permitted local development use and retention. "
                  "Additional per-artifact restrictions remain UNKNOWN.",
                  "", "### Rights/privacy checklist for this exact source", "",
                  "- [x] Pinned YAML path, named author and declared Sysmon files inspected; "
                  "repository LICENSE identifies Apache-2.0.",
                  "- [ ] Confirm that each listed contributed payload is covered by applicable "
                  "rights and any directory/file notices; record exact evidence or `UNKNOWN`.",
                  "- [ ] Inspect host/user/command/network fields for credentials or personal "
                  "data; record local-use and redaction/retention disposition.",
                  "- [ ] Authorize or deny `a_development` for these exact hashes only; "
                  "no raw redistribution, held-out use or Environment B claim.",
                  "", "## Required owner decisions", "",
                  "1. Verify all listed hashes/source files, actual host/tenant and a source-grounded triage anchor.",
                  "2. ACCEPT / CORRECT / REJECT the exact UTC endpoints and every inclusion/exclusion "
                  "rule; record corrections against the complete membership TSV.",
                  "3. Resolve material duplicate/lineage flags and all rights/privacy/notice questions. "
                  "Keep upstream run `UNKNOWN` if unverified.",
                  "4. Record `APPROVE_D020`, `PENDING` or `REJECT` with actual reviewer UTC and rationale "
                  "in the versioned decision template. D-020 is separate from annotation review.",
                  f"5. Inspect {sum(len(w['candidate_proposals']) for w in worklists)} existing AI proposals "
                  "for this group in `annotations.tsv`; decide each label/fact separately. "
                  "Do not bulk-promote proposals to gold.", ""])
    if group == "S06":
        lines.insert(lines.index("## Required owner decisions"),
                     "**S06 exact duplicate finding:** the nine rows from S06-01/S06-02 "
                     "also occur byte-for-byte in S06-03. The proposed membership keeps "
                     "the main S06-03 occurrence and excludes the nine repeated side-file "
                     "occurrences while retaining every row in the manifest. The owner must "
                     "approve this provenance choice.\n")
    if group == "S07":
        lines.insert(lines.index("## Required owner decisions"),
                     "**Privacy flag:** source command-line telemetry includes apparent credential "
                     "arguments. Treat these as sensitive even if simulated; do not redistribute "
                     "the inventory or unredacted command values. Owner must decide retention and "
                     "redaction before any use beyond protected local review.\n")
    return "\n".join(lines)


def compile_packet(workspace: Path, rules_path: Path) -> dict[str, object]:
    store = PublicDevIntake(workspace)
    status = store.metadata_status()
    backup = store.local_backup_root
    pins = sorted(backup.glob("pds01-local-seq*.json"))
    if not pins or store.verify_external_pin(pins[-1]) != status["head_sha256"]:
        raise ValueError("current_local_backup_pin_invalid")
    rules_raw = rules_path.read_bytes()
    rules = json.loads(rules_raw)
    if (type(rules) is not dict or rules.get("version") != "pds01-owner-boundary-proposals-1"
            or set(rules.get("sources", {})) != set(ORDER)
            or _canonical(rules) != rules_raw):
        raise ValueError("invalid_private_rules")
    receipts = _receipt_hashes(workspace)
    required_keys = tuple(key for group in ORDER for key in store.manifest
                          if store.groups[key] == group)
    if (len(required_keys) != 12 or any(status["states"].get(key) != "acquired"
                                      for key in required_keys)):
        raise ValueError("source_membership_not_acquired")
    private_root = backup / "review" / "source-grounded-v1"
    _assert_no_links(private_root)
    output = private_root / f"owner-batch-seq{status['sequence']:06d}-v1"
    if output.exists() or output.is_symlink():
        raise FileExistsError("owner_batch_already_exists")
    output.mkdir()
    produced: dict[str, str] = {}
    overview = ["# PDS-01 | private owner source review | v1", "",
                f"Audit sequence `{status['sequence']}`, head `{status['head_sha256']}`; "
                f"local pin `{pins[-1].name}`. Protected same-host backup, not independent custody.",
                "All boundaries and labels below are AI proposals. No D-020 approval or pilot admission.", "",
                "| Scenario | Proposed UTC window | Include | Exclude | Existing AI pairs | Owner status |",
                "| --- | --- | ---: | ---: | ---: | --- |"]
    annotations = io.StringIO(newline="")
    annotation_writer = csv.writer(annotations, delimiter="\t", lineterminator="\n")
    annotation_writer.writerow(("scenario", "origin", "source_key", "source_ref",
                                 "claim", "observed_fields", "expected_interpretation",
                                 "ai_proposed_label", "human_label", "reviewer_decision",
                                 "criticality", "observability", "human_rationale"))
    decisions = []
    cross: dict[str, dict[str, set[object]]] = {}
    all_inventory_hashes: dict[str, str] = {}
    all_summary_hashes: dict[str, str] = {}
    totals = Counter()
    for group in ORDER:
        source_rows: list[dict[str, object]] = []
        summaries: list[dict[str, object]] = []
        worklists: list[dict[str, object]] = []
        inventory_hashes: dict[str, str] = {}
        worklist_hashes: dict[str, str] = {}
        artifact_keys = [key for key in store.manifest if store.groups[key] == group]
        for key in artifact_keys:
            candidates = list(private_root.glob(f"{key}-*.summary.json"))
            if len(candidates) != 1:
                raise ValueError(f"expected_one_inventory_summary:{key}")
            summary_path = candidates[0]
            event_path = Path(str(summary_path).removesuffix(".summary.json")
                              + ".events.jsonl")
            _assert_no_links(summary_path)
            _assert_no_links(event_path)
            summary_raw = summary_path.read_bytes()
            summary = json.loads(summary_raw)
            if (_canonical(summary) != summary_raw or summary["artifact_key"] != key
                    or summary["artifact_sha256"] != store.manifest[key].sha256
                    or summary["repository_path"] != store.manifest[key].path
                    or summary["group_key"] != group):
                raise ValueError("inventory_summary_source_mismatch")
            content = event_path.read_bytes()
            digest = _sha(content)
            rows = load_inventory(content, expected_sha256=digest, artifact_key=key)
            if (len(rows) != summary["record_count"]
                    or rows[-1]["locator"]["byte_offset"]
                    + rows[-1]["locator"]["byte_length"] != store.manifest[key].size
                    or min(row["locator"]["event_time_utc"] for row in rows)
                    != summary["observed_first_utc"]
                    or max(row["locator"]["event_time_utc"] for row in rows)
                    != summary["observed_last_utc"]):
                raise ValueError("inventory_summary_count_or_span_mismatch")
            summary["source_bytes"] = store.manifest[key].size
            source_rows.extend(rows)
            summaries.append(summary)
            inventory_hashes[key] = digest
            all_inventory_hashes[key] = digest
            all_summary_hashes[key] = _sha(summary_raw)
            worklist_files = list((backup / "review").glob(f"{key}-*.review.json"))
            if len(worklist_files) != 1:
                raise ValueError("missing_or_ambiguous_original_worklist")
            worklist_raw = worklist_files[0].read_bytes()
            worklist_digest, expected_count = receipts[key]
            validate_artifact_review_packet(
                worklist_raw, trusted_sha256=worklist_digest, artifact_key=key,
                group_key=group, artifact_sha256=store.manifest[key].sha256)
            worklist = json.loads(worklist_raw)
            if len(worklist["candidate_proposals"]) != expected_count:
                raise ValueError("worklist_count_mismatch")
            worklists.append(worklist)
            worklist_hashes[key] = worklist_digest
        if group == "S06":
            # The side files are exact extracts of the comprehensive main log.
            # Keep main-file provenance canonical; retain side rows as reviewed
            # duplicate exclusions, never as extra event or pilot counts.
            source_rows.sort(key=lambda row: (
                row["artifact_key"] != "S06-03", row["artifact_key"],
                row["locator"]["ordinal"]))
        lookup = {(row["artifact_key"], row["locator"]["ordinal"]): row
                  for row in source_rows}
        if len(lookup) != len(source_rows):
            raise ValueError("duplicate_group_locator")
        group_refs = {row["source_ref"] for row in source_rows}
        rule = rules["sources"][group]
        if (set(rule) != {"start", "end", "key_events", "boundary_rationale", "diagnostics"}
                or type(rule["key_events"]) is not list
                or type(rule["diagnostics"]) is not list):
            raise ValueError("invalid_boundary_rule")
        start, end = _row_lookup(source_rows, rule["start"]), _row_lookup(source_rows, rule["end"])
        start_utc, end_utc = (start["locator"]["event_time_utc"],
                              end["locator"]["event_time_utc"])
        hosts = frozenset(row["host"] for row in source_rows)
        seen_raw: dict[str, str] = {}
        seen_record_keys: dict[tuple[str, str, str], str] = {}
        overlap = Counter()
        membership_counts: Counter[str] = Counter()
        member_text = io.StringIO(newline="")
        writer = csv.writer(member_text, delimiter="\t", lineterminator="\n")
        writer.writerow(("source_key", "ordinal", "byte_offset", "byte_length",
                         "raw_sha256", "event_time_utc", "host", "provider", "event_id",
                         "event_record_id", "provisional_source_ref", "proposed_membership",
                         "owner_decision", "owner_rationale"))
        raw_hashes: set[str] = set()
        record_keys: set[tuple[str, str, str]] = set()
        process_guids: set[str] = set()
        for row in source_rows:
            loc = row["locator"]
            member = proposed_membership(row, group_key=group, start_utc=start_utc,
                                         end_utc=end_utc, included_hosts=hosts)
            raw_hash = loc["raw_sha256"]
            record_key = (row["host"], loc["channel"], loc["event_record_id"])
            if raw_hash in seen_raw and seen_raw[raw_hash] != row["artifact_key"]:
                overlap["raw_duplicate_count"] += 1
                if member == "PROPOSED_INCLUDE":
                    member = "PROPOSED_EXCLUDE_DUPLICATE"
            else:
                seen_raw[raw_hash] = row["artifact_key"]
            if (record_key in seen_record_keys
                    and seen_record_keys[record_key] != row["artifact_key"]):
                overlap["record_key_collision_count"] += 1
            else:
                seen_record_keys[record_key] = row["artifact_key"]
            raw_hashes.add(raw_hash)
            record_keys.add(record_key)
            if row["event_fields"].get("ProcessGuid"):
                process_guids.add(row["event_fields"]["ProcessGuid"])
            membership_counts[member] += 1
            writer.writerow((row["artifact_key"], loc["ordinal"], loc["byte_offset"],
                             loc["byte_length"], raw_hash, loc["event_time_utc"],
                             _tsv(row["host"]), row["provider"], loc["event_code"],
                             loc["event_record_id"], row["source_ref"], member, "", ""))
        if sum(membership_counts.values()) != len(source_rows):
            raise ValueError("incomplete_membership_partition")
        cross[group] = {"raw": raw_hashes, "record": record_keys,
                        "guid": process_guids, "hosts": set(hosts)}
        member_name = f"{group}-membership.tsv"
        produced[member_name] = _save_new(output / member_name,
                                          member_text.getvalue().encode("utf-8-sig"))
        sheet_name = f"{group}-review.md"
        produced[sheet_name] = _save_new(
            output / sheet_name,
            _group_sheet(group, rule, rows=source_rows, summaries=summaries,
                         worklists=worklists, worklist_hashes=worklist_hashes,
                         membership_counts=membership_counts,
                         overlap=overlap, start=start, end=end).encode("utf-8"))
        for worklist in worklists:
            for proposal in worklist["candidate_proposals"]:
                source_ref = proposal["provisional_source_ref"]
                if source_ref not in group_refs:
                    raise ValueError("original_worklist_ref_not_in_inventory")
                pair = proposal["candidate_pair"]
                annotation_writer.writerow((
                    group, "EXISTING_92_AI_PROPOSED", worklist["artifact_key"], source_ref,
                    _tsv(pair["claim"]),
                    _tsv(json.dumps({key: _redact_preview(value) for key, value in
                                     proposal["observed_fields_for_private_review"].items()},
                                    ensure_ascii=False)),
                    "XML System event/time/host are directly observed; relevance and any "
                    "attack/outcome inference require human review",
                    pair["suggested_label"], "UNREVIEWED", "", "PENDING", "PENDING", ""))
                totals["existing_proposals"] += 1
        for diagnostic in rule["diagnostics"]:
            event = _row_lookup(source_rows, diagnostic["event"])
            if diagnostic["must_contain"].lower() not in json.dumps(
                    event["event_fields"], ensure_ascii=False).lower():
                raise ValueError("diagnostic_not_grounded_in_fixed_event")
            annotation_writer.writerow((
                group, "NEW_AI_DIAGNOSTIC_PROPOSAL", event["artifact_key"],
                event["source_ref"], _tsv(diagnostic["claim"]),
                _tsv(json.dumps({key: _redact_preview(value) for key, value in
                                 event["event_fields"].items()}, ensure_ascii=False)),
                _tsv(diagnostic["why_review"]), diagnostic["suggested_label"],
                "UNREVIEWED", "", "PENDING", "PENDING", ""))
            totals["new_diagnostics"] += 1
        decisions.append({
            "scenario": group, "decision": None, "reviewer_id": None,
            "reviewed_at_utc": None, "rights_privacy_evidence": None,
            "tenant_id": None, "triage_anchor_source_ref": None,
            "boundary_start_utc": start_utc, "boundary_end_utc": end_utc,
            "boundary_action": None, "membership_manifest_sha256": produced[member_name],
            "membership_action": None, "missing_telemetry_disposition": None,
            "lineage_overlap_disposition": None, "d020_rationale": None,
            "annotation_review_is_separate": True,
        })
        excluded = len(source_rows) - membership_counts["PROPOSED_INCLUDE"]
        overview.append(f"| {group} {SOURCE_META[group][0]} | `{start_utc}` – `{end_utc}` | "
                        f"{membership_counts['PROPOSED_INCLUDE']:,} | {excluded:,} | "
                        f"{sum(len(w['candidate_proposals']) for w in worklists)} | UNREVIEWED |")
        totals["source_records"] += len(source_rows)
        totals["proposed_include"] += membership_counts["PROPOSED_INCLUDE"]
        totals["proposed_exclude"] += excluded
    if totals["existing_proposals"] != 92:
        raise ValueError("original_92_worklist_count_mismatch")
    overlap_lines = ["", "## Conservative overlap checks", ""]
    for left, right in (("S01", "S02"),):
        a, b = cross[left], cross[right]
        overlap_lines.append(
            f"- {left}/{right}: exact row hashes {len(a['raw'] & b['raw'])}; "
            f"host/channel/EventRecordID keys {len(a['record'] & b['record'])}; "
            f"ProcessGuid values {len(a['guid'] & b['guid'])}; "
            f"host names {len(a['hosts'] & b['hosts'])}. Same family/day and shared "
            "host/template indicators require owner lineage review even if exact rows differ.")
    overview.extend(overlap_lines)
    overview.extend(["", "## How to review in one sitting", "",
                     "1. Open each `Sxx-review.md` and its matching `Sxx-membership.tsv` "
                     "in a local editor. TSV contains every declared XML line and its proposed "
                     "include/exclude reason; corrections need an actual owner record.",
                     "2. Open `annotations.tsv` locally. It contains all 92 original AI proposals "
                     "and separately marked new diagnostics. Human label remains UNREVIEWED; "
                     "blank reviewer fields are intentional.",
                     "3. Fill `owner-decision-template.json` per source only after inspecting "
                     "fixed evidence, rights/privacy, tenant and boundary. `APPROVE_D020`, "
                     "`PENDING` and `REJECT` are separate from annotation decisions.",
                     "4. Return the protected decision record and annotation corrections. "
                     "No source, REAL ID, development pilot or gold is approved by this packet.", ""])
    produced["overview.md"] = _save_new(output / "overview.md",
                                         "\n".join(overview).encode("utf-8"))
    produced["annotations.tsv"] = _save_new(
        output / "annotations.tsv", annotations.getvalue().encode("utf-8-sig"))
    produced["owner-decision-template.json"] = _save_new(
        output / "owner-decision-template.json",
        _canonical({"version": "pds01-owner-d020-batch-decision-1",
                    "audit_sequence": status["sequence"],
                    "audit_head_sha256": status["head_sha256"],
                    "review_mode": "solo_owner",
                    "sources": decisions,
                    "gold_annotations_approved": False,
                    "production_real_ids_allocated": False}))
    manifest = {
        "version": "pds01-private-owner-review-batch-1",
        "audit_sequence": status["sequence"],
        "audit_head_sha256": status["head_sha256"],
        "local_pin_path": str(pins[-1]),
        "classification": "LOCAL_SAME_HOST_DEV_BACKUP",
        "original_worklist_receipts": {key: receipts[key][0] for key in required_keys},
        "source_inventory_sha256": all_inventory_hashes,
        "source_summary_sha256": all_summary_hashes,
        "files_sha256": produced,
        "counts": dict(totals),
        "owner_review_status": "UNREVIEWED",
        "d020_approval_status": "PENDING",
        "pilot_accepted_count": 0,
    }
    manifest_hash = _save_new(output / "manifest.json", _canonical(manifest))
    store.custody_check(workspace)
    return {"output": str(output), "manifest_sha256": manifest_hash,
            "audit_sequence": status["sequence"], "counts": dict(totals),
            "file_count": len(produced) + 1}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules", type=Path, required=True)
    args = parser.parse_args()
    result = compile_packet(Path(__file__).resolve().parents[1], args.rules)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
