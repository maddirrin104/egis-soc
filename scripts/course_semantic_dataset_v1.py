"""Independent source-first construction of a bounded, exposed-lineage challenge."""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from pathlib import Path
import re

from course_opt_generate_v1 import BASE, DATASET, DATASET_PIN
from course_rq12_v1 import jsonl, load_cases
from course_semantic_generate_v1 import START
from course_socbed_v1 import digest, pinned, read, sha
from egis_soc.course_optimization_v1 import instant
from egis_soc.pds01.evidence_nli_compact_v1 import plain
from operational_readiness import file_pins, private_folder, write_new

SAFE = re.compile(r"[A-Za-z0-9_. -]{1,84}")
TRAINING = BASE / "course-training-v1-20261206-03"
TRAINING_PIN = "29f0767665d7501e025ac609ea69d8f765d00fa3989e24ec818934e7446ff56a"
PROVENANCE = ["AI_AGENT", "DETERMINISTIC_QA", "OWNER_DELEGATED",
              "AI_ASSISTED_REFERENCE", "NOT_GOLD", "COURSE_PROJECT_DEVELOPMENT"]
LABELS = ("supported", "contradicted", "insufficient")
# Separate sentence families per role; source topology and predicate families
# still overlap across SOCBED runs and preclude an independent-test claim.
TEMPLATES = {
    "development": {
        "network": "On {host} at {time}, telemetry logged a {value} connection.",
        "start": "At {time} on {host}, the launched program was {value}.",
        "parent": "The parent program at {time} on {host} was {value}.",
        "registry": "The record at {time} on {host} names {value} as the process associated with a registry event.",
        "sensor": "The Suricata alert on {host} at {time} listed alert priority {value}.",
        "revision": "An alert on {host} at {time} listed signature revision {value}.",
        "relation": "The first cited event on {host} was logged {value} the second cited event.",
    },
    "challenge": {
        "network": "A connection using {value} was recorded on host {host} at {time}.",
        "start": "The sensor observed {value} start on host {host} at {time}.",
        "parent": "At {time}, the parent image in the process record from host {host} was {value}.",
        "registry": "At {time} on host {host}, {value} was the process recorded in the registry event.",
        "sensor": "At {time} on host {host}, the cited Suricata alert had priority {value}.",
        "revision": "The signature revision in the {time} alert from {host} was {value}.",
        "relation": "Of the two event records from {host}, the earlier observation is the {value} one cited.",
    },
}
ABSENT = {
    "network": ("The cited connection on {host} at {time} had source port 49152.",
                "The connection observed at {time} on {host} reached destination port 8443."),
    "start": ("The process created at {time} on {host} ran with arguments.",
              "At {time} the process created on {host} had numeric process ID 880."),
    "parent": ("The process record on {host} at {time} names the parent's user account.",
               "The parent on {host} at {time} had numeric process ID 880."),
    "registry": ("The registry event at {time} on {host} occurred under an administrator account.",
                 "The actor account in the registry event on {host} at {time} was an administrator."),
    "sensor": ("The alert at {time} on {host} contained a destination port of 443.",
               "The cited alert proves compromise of the host {host} at {time}."),
    "revision": ("The alert at {time} on {host} indicated its traffic direction.",
                 "The alert on {host} at {time} contains the affected process identity."),
}
SLOTS = {
    "network": ("Protocol", ("tcp", "udp"), "SourcePort", "DestinationPort"),
    "start": ("Image", ("svchost.exe", "services.exe"), "CommandLine", "ProcessId"),
    "parent": ("ParentImage", ("explorer.exe", "winlogon.exe"), "User", "ParentProcessId"),
    "registry": ("Image", ("reg.exe", "conhost.exe"), "User", "User"),
    "sensor": ("Priority", ("1", "2"), "DestinationPort", "ConfirmedOutcome"),
    "revision": ("SignatureRevision", ("1", "2"), "Direction", "ProcessId"),
}


def source_examples(events):
    ordered = sorted(events, key=instant)
    if ordered[0]["provider"].casefold() == "suricata":
        unique = {}
        for event in ordered:
            unique.setdefault(event["event_id"], event)
        for i, event in enumerate(list(unique.values())[:5]):
            yield ("sensor" if i % 2 == 0 else "revision"), event
    else:
        groups = {code: [e for e in ordered if e["event_id"] == code] for code in (1, 3, 13)}
        yield from zip(("network", "network", "start", "parent", "registry"),
                       [*groups[3][:2], *groups[1][:2], *groups[13][:1]], strict=True)


def make_rows(run, data, role):
    role_index = int(role == "challenge")
    for kind, event in source_examples(data.events):
        field, alt, *absent = SLOTS[kind]
        raw = event["event_data"].get(field)
        if raw is None or not SAFE.fullmatch(str(raw)) or absent[role_index] in event["event_data"]:
            continue
        other = next(value for value in alt if str(raw).casefold() != value.casefold())
        info = {"host": event["host"], "time": event["timestamp_utc"]}
        normalized = (str(raw).upper(), other.upper()) if field == "Protocol" else (str(raw), other)
        s, c = [TEMPLATES[role][kind].format(**info, value=value) for value in normalized]
        i = ABSENT[kind][role_index].format(**info)
        reasons = (f"The single cited record explicitly carries {field} with the asserted value.",
                   f"The single bound record explicitly carries a different {field} value.",
                   f"The cited record does not expose {absent[role_index]}; missing is not refutation.")
        yield from family(run, data, role, kind, [event], [
            (s, "supported", reasons[0], field), (c, "contradicted", reasons[1], field),
            (i, "insufficient", reasons[2], absent[role_index]),
        ])
    # Two-record comparisons are scoped to a single host and source clock;
    # no use of hostname alone as process identity or inference of causation.
    timeline = sorted(data.events, key=instant)
    pairs = [(a, b) for a, b in combinations(timeline[:8], 2)
             if a["host"] == b["host"] and instant(a)[0] < instant(b)[0]]
    for left, right in pairs[:2]:
        base = TEMPLATES[role]["relation"]
        variants = ("before", "after") if role == "development" else ("first", "second")
        host = left["host"]
        label_reason = (
            (base.format(host=host, value=variants[0]), "supported",
             "Both cited timestamps have the same admitted host clock and the first is strictly earlier."),
            (base.format(host=host, value=variants[1]), "contradicted",
             "Both cited clocks explicitly oppose the reversed temporal ordering."),
            (f"The two cited events on {host} demonstrate the same authenticated account.",
             "insufficient", "Neither minimized record includes an account binding."),
        )
        yield from family(run, data, role, "relation", [left, right],
                          [(text, label, reason, "timestamp_or_account_binding")
                           for text, label, reason in label_reason])


def family(run, data, role, kind, events, claims):
    ids = [event["evidence_id"] for event in events]
    fingerprint = digest([data.incident_id, kind, ids])
    for text, label, rationale, field in claims:
        pair = digest([fingerprint, text])
        yield ({"pair_id": pair, "claim_id": pair, "incident_id": data.incident_id,
                "run": run, "tenant_id": data.tenant_id, "evidence_ids": ids,
                "event_sha256": [event["raw_sha256"] for event in events], "claim": text,
                "source_family": data.source_dataset, "lineage": data.lineage_group,
                "template_family": f"{role}:{kind}", "mutation_family": fingerprint,
                "semantic_hard": True, "kind": kind, "provenance": PROVENANCE},
               {"pair_id": pair, "label": label, "rationale": rationale, "decisive_field": field,
                "evidence_ids": ids, "incident_id": data.incident_id, "claim_id": pair,
                "constraint": "one scoped citation or two same-host ordered records",
                "ambiguous": False, "reference_method": "source-field audit; no candidate predictions",
                "annotation_provenance": PROVENANCE})


def jsonlines(path, rows):
    import json
    with path.open("x", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + "\n")


def ids(rows, key):
    return {row[key] for row in rows}


def build(output, start_pin):
    roles = read(pinned(START, start_pin))["allocation"]
    cases = list(load_cases(DATASET, DATASET_PIN).values())
    scope = {"development": roles["development_SOCBED_runs"],
             "challenge": roles["locked_challenge_SOCBED_runs"]}
    made, duplicate_exclusions = {}, {}
    for role, runs in scope.items():
        selected = [(run, data) for run, data in cases if run.rsplit("/", 1)[1] in runs]
        if len(selected) != 8:
            raise ValueError("authored_roles_changed")
        found = list(dict.fromkeys(data.incident_id for _, data in selected))
        pairs = []
        unique = set()
        exclusions = 0
        for run, data in selected:
            for row, label in make_rows(run, data, role):
                key = (row["claim"], tuple(row["evidence_ids"]))
                if key in unique:
                    exclusions += 1
                    continue
                unique.add(key)
                pairs.append((row, label))
        inputs, refs = map(list, zip(*pairs, strict=True))
        if len(found) != len(ids(inputs, "incident_id")) or set(Counter(row["label"] for row in refs)) != set(LABELS):
            raise ValueError("authored_scope_or_label_population_incomplete")
        if ids(inputs, "pair_id") != ids(refs, "pair_id") or len(ids(inputs, "pair_id")) != len(inputs):
            raise ValueError("authored_pair_identity_collision")
        made[role], duplicate_exclusions[role] = (inputs, refs), exclusions

    dev, locked = (made[role][0] for role in scope)
    separation = {key: len(ids(dev, key) & ids(locked, key))
                  for key in ("incident_id", "claim", "pair_id", "mutation_family", "template_family")}
    for field in ("evidence_ids", "event_sha256"):
        separation[field] = len({v for row in dev for v in row[field]} & {v for row in locked for v in row[field]})
    if any(separation.values()):
        raise ValueError("authored_development_evaluation_overlap")
    all_natural_runs = {run for run, _ in cases if run.rsplit("/", 1)[1] in roles["locked_natural_SOCBED_runs"]}
    if (ids(dev, "run") | ids(locked, "run")) & all_natural_runs:
        raise ValueError("natural_generation_cross_role")
    training_files = read(pinned(TRAINING / "manifest.json", TRAINING_PIN))["files_sha256"]
    training = jsonl(pinned(TRAINING / "training-pairs.jsonl", training_files["training-pairs.jsonl"]))
    train_hashes = {row["pair_id"] for row in training}
    if train_hashes & (ids(dev, "pair_id") | ids(locked, "pair_id")):
        raise ValueError("training_pair_id_overlap")
    # Training is existing PDS, not SOCBED. Check actual typed incident and
    # evidence IDs if present in the retained training manifests.
    train_incidents = {row.get("incident_id") for row in training} - {None}
    train_evidence = {eid for row in training for eid in row.get("evidence_ids", [])}
    train_overlap = {
        "incident_ids": len(train_incidents & (ids(dev, "incident_id") | ids(locked, "incident_id"))),
        "evidence_ids": len(train_evidence & {eid for row in (*dev, *locked) for eid in row["evidence_ids"]}),
        "training_rows_with_incident_id": sum("incident_id" in row for row in training),
        "training_rows_with_evidence_ids": sum("evidence_ids" in row for row in training),
    }
    if train_overlap["incident_ids"] or train_overlap["evidence_ids"]:
        raise ValueError("training_scope_overlap")

    counts = {}
    for role, (inputs, refs) in made.items():
        jsonlines(output / f"{role}-inputs.jsonl", inputs)
        jsonlines(output / f"{role}-references.jsonl", refs)
        counts[role] = {"pairs": len(inputs), "classes": dict(Counter(r["label"] for r in refs)),
                        "categories": dict(Counter(r["kind"] for r in inputs)),
                        "multi_evidence": sum(len(r["evidence_ids"]) > 1 for r in inputs),
                        "semantic_hard_by_authored_rubric": sum(r["semantic_hard"] for r in inputs),
                        "incidents": len(ids(inputs, "incident_id")), "lineages": len(ids(inputs, "lineage")),
                        "duplicates_excluded": duplicate_exclusions[role], "ambiguity": 0}
    write_new(output / "dataset-split-manifest.json", {
        "start_sha256": start_pin, "author_code_sha256": sha(Path(__file__)),
        "counts": counts, "development_challenge_overlap": separation,
        "recorded_training_overlap": train_overlap, "historical_training_count": len(training),
        "independent_test": False, "historical_exposure": "Same SOCBED template; controlled-200 sampled all runs.",
        "construction_overlap": "Shared source predicate families; lexical families and evidence IDs partitioned.",
        "source_limitations": "Minimized SOCBED has no auth/module/destination/command fields; no fabricated examples.",
        "semantic_hard_rubric": "Paraphrased record predicates, absent unstated slots or two-record ordering; not V0-selected.",
        "role": "AI_ASSISTED_REFERENCE_NOT_GOLD_COURSE_PROJECT_DEVELOPMENT",
    })
    write_new(output / "manifest.json", {"files_sha256": file_pins(output)})
    print(counts, separation, train_overlap, flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--start-pin", required=True)
    args = parser.parse_args()
    build(private_folder(args.output), args.start_pin)
