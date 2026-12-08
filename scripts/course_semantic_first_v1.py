
"""Immutable, fixture-only development runs for semantic-first verification."""
from argparse import ArgumentParser
from dataclasses import asdict
from collections import Counter
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
from time import perf_counter

from course_semantic_bench_v1 import metrics_for
from course_socbed_v1 import pinned, read, sha
from fasttrack_verifier import models
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from egis_soc.course_proof_compatibility_v3 import analyze
from egis_soc.course_semantic_first_v1 import adjudicate, combined_label, nli_label, prepare, sound_direction
from egis_soc.course_semantic_verifier_v1 import LABELS, NliScorer, render
from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.operational_runtime import ROOT, digest, make_request
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON

FIXTURES = ROOT / "experiments/course-semantic-development-fixtures-v1.json"
DEPLOYMENT = ROOT / "experiments/course-natural-homelab-lock-v2.json"
LOCK_PIN = "0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4"
REVISION = "de4ab7e77845098b7fab7f6ab9d370ddff27b19c"
ANNOTATION = "AI_ASSISTED_REFERENCE_NOT_GOLD"
PARTITIONS = ("tuning", "selection")
I = "insufficient"
MODES = ("proof_override", "graph_override", "graph_agreement", "anchored")
EVENT_TYPES = {
    "logon": (SECURITY, "Security", 4624),
    "load": (SYSMON, "Operational", 7),
    "create": (SYSMON, "Operational", 1),
    "connect": (SYSMON, "Operational", 3),
    "file": (SYSMON, "Operational", 11),
    "alert": ("Suricata", "Alerts", 1),
}
# Declared before first model forward. Selection stays read-only until a
# challenger improves tuning and the set of contenders is frozen.
SELECTION_POLICY = {
    "partition": "selection",
    "contenders_frozen_before_selection": True,
    "require_positive_correctness_delta_vs_exact_rules_and_matched_ml": True,
    "require_supported_and_contradicted_on_rules_unresolved": True,
    "require_no_added_false_supports_or_false_contradictions_vs_matched_ml": True,
    "rank": ["macro_f1", "contradicted_recall", "lower_false_supports"],
    "ties": "retain pretrained control; no retrospective selection",
}


def event_for(family, index, record):
    kind, fields, offset = record
    provider, channel, code = EVENT_TYPES[kind]
    time = datetime(2026, 1, 8, 16, 0, tzinfo=timezone.utc) + timedelta(seconds=offset)
    event = {
        "evidence_id": f"diag-{family}-e{index}", "incident_id": f"diag-{family}",
        "tenant_id": "synthetic-semantic-dev", "source_ref": f"synthetic://semantic-dev-v1/{family}/{index}",
        "host": f"fixture-{family}", "provider": provider, "channel": channel,
        "event_id": code, "timestamp_utc": time.isoformat(), "event_data": fields,
    }
    return event | {"raw_sha256": digest(event)}


def suite(path=FIXTURES):
    fixture = read(path)
    if (fixture["schema"] != "egis-semantic-development-fixtures-v1"
            or fixture["annotation"] != ANNOTATION):
        raise ValueError("unexpected_diagnostic_contract")
    requests = {partition: {} for partition in PARTITIONS}
    references = {partition: {} for partition in PARTITIONS}
    groups, claims = set(), set()
    for group in fixture["groups"]:
        family, partition = group["family"], group["partition"]
        if family in groups or partition not in requests or set(group["claims"]) != set(LABELS):
            raise ValueError("invalid_or_cross_partition_fixture_lineage")
        groups.add(family)
        events = tuple(event_for(family, index, row) for index, row in enumerate(group["records"], 1))
        spans = [
            {"evidence_id": event["evidence_id"], "field": field,
             "value": event.get(field, event["event_data"].get(field)), "owner": event["host"]}
            for field in group["spans"] for event in events if field in event or field in event["event_data"]
        ]
        if {span["field"] for span in spans} != set(group["spans"]):
            raise ValueError("unbound_diagnostic_reference_span")
        if not events or not spans or not group["rationale"].strip():
            raise ValueError("missing_diagnostic_provenance")
        # The adapter requires this synthetic admission tag. The diagnostic
        # partition is recorded separately and never enters the training data.
        data = DevelopmentData(events[0]["incident_id"], events[0]["tenant_id"], "train",
                               "SYNTHETIC", "synthetic", None, tuple(map(_freeze, events)))
        ids = tuple(event["evidence_id"] for event in events)
        for label, claim in group["claims"].items():
            if not claim.strip() or claim.casefold() in claims:
                raise ValueError("duplicate_or_empty_diagnostic_claim")
            claims.add(claim.casefold())
            key = f"diag-{family}-{len(requests[partition]):02d}"
            requests[partition][key] = make_request(data, key, claim, ids)
            references[partition][key] = {
                "label": label, "claim": claim, "required_obligations": [claim],
                "permitted_evidence_ids": ids, "source_spans": spans, "rationale": group["rationale"],
                "lineage": family, "relation_family": family, "partition": partition,
                "annotation": ANNOTATION, "construction": "independently authored software fixture",
                "ambiguity": "unresolved referent supports abstention" if family == "conflict" and label == I else None,
                "source_pins": {event["evidence_id"]: event["raw_sha256"] for event in events},
                "source_provenance": {event["evidence_id"]: event["source_ref"] for event in events},
            }
    return requests, references, fixture["rejected"]


def model_score(pairs):
    import torch

    with MemoryProbe() as memory:
        start = perf_counter()
        backend = models().backend
        torch.set_num_threads(6)
        if backend.spec.revision != REVISION or backend.spec.model_id != "tasksource/ModernBERT-base-nli":
            raise ValueError("unexpected_pretrained_backend")
        loaded = perf_counter()
        result = list(NliScorer.modern(backend).scores(pairs, batch_size=4))
        forward_done = perf_counter()
    return result, {
        "model_id": backend.spec.model_id, "revision": backend.spec.revision,
        "threads": torch.get_num_threads(), "cuda_available": torch.cuda.is_available(),
        "device": str(next(backend.model.parameters()).device),
        "load_seconds": loaded - start, "forward_wall_seconds": forward_done - loaded,
        "memory": memory.record, "model_lock_sha256": sha(ROOT / "experiments/phase4_v5_candidate_lock_20261203.json"),
    }


def transition(rows, refs, before, after):
    counts = Counter()
    for key, row in rows.items():
        actual = refs[key]["label"]
        old, new = row["arms"][before], row["arms"][after]
        counts["wrong_to_correct"] += old != actual and new == actual
        counts["correct_to_wrong"] += old == actual and new != actual
        counts["wrong_to_different_wrong"] += old != actual and new != actual and old != new
        for label, issue in (("supported", "false_supports"), ("contradicted", "false_contradictions")):
            counts[f"{issue}_introduced"] += new == label and old != label and actual != label
            counts[f"{issue}_prevented"] += old == label and new != label and actual != label
    return dict(counts) | {"net_correct": counts["wrong_to_correct"] - counts["correct_to_wrong"]}


def calibration(rows, refs):
    """Scalar temperature diagnostic, leave-one-lineage-out on tuning only."""
    entries = [(key, row["semantic"]["scores"], refs[key]) for key, row in rows.items()
               if row["semantic"]["scores"] is not None]
    if not entries:
        return None
    grid = (.75, 1.0, 1.25, 1.5, 2.0)

    def probabilities(values, temp):
        scaled = {label: max(values[label], 1e-30) ** (1 / temp) for label in LABELS}
        total = sum(scaled.values())
        return {label: value / total for label, value in scaled.items()}

    def loss(values, ref, temp):
        return -math.log(probabilities(values, temp)[ref["label"]])

    def fit(group=None):
        return min(grid, key=lambda temp: (
            sum(loss(values, ref, temp) for _, values, ref in entries if ref["lineage"] != group),
            abs(temp - 1),
        ))

    fits = {group: fit(group) for group in {ref["lineage"] for _, _, ref in entries}}
    output = {"grid": list(grid), "pooled_temperature_for_future_study": fit(),
              "leave_one_lineage_out_temperatures": fits, "scored": len(entries),
              "n": len(rows), "production_calibration": False}
    for name, by_group in (("raw", dict.fromkeys(fits, 1.0)), ("held_lineage_out", fits)):
        values = [(probabilities(scores, by_group[ref["lineage"]]), ref["label"]) for _, scores, ref in entries]
        confidence = [(max(v.values()), max(v, key=v.get) == label) for v, label in values]
        buckets = [[(p, correct) for p, correct in confidence if min(4, int(p * 5)) == index]
                   for index in range(5)]
        output[name] = {
            "nll": -sum(math.log(v[label]) for v, label in values) / len(values),
            "brier": sum(sum((p - (key == label)) ** 2 for key, p in v.items())
                         for v, label in values) / len(values),
            "ece_5_bins": sum(abs(sum(p - correct for p, correct in bucket)) for bucket in buckets) / len(values),
            "risk_coverage": [{"cutoff": cutoff, "covered": len(covered), "population": len(rows),
                               "errors": sum(not correct for correct in covered)}
                              for cutoff in (0, .60, .80, .90)
                              for covered in [[correct for p, correct in confidence if p >= cutoff]]],
        }
    return output


def require_selection_freeze(path, pin):
    if path is None or pin is None:
        raise ValueError("selection_requires_pinned_pre_scoring_freeze")
    selection = read(pinned(path, pin))
    if (selection["fixture_sha256"] != sha(FIXTURES) or selection["policy"] != SELECTION_POLICY
            or selection["contenders"] != ["anchored"] or selection["deployment_lock_sha256"] != LOCK_PIN):
        raise ValueError("selection_freeze_contract_mismatch")
    for member, checksum in selection["source_sha256"].items():
        pinned(ROOT / member, checksum)
    return selection


def run(out, partition, *, manifest_only=False, baseline=None, baseline_pin=None, challenger=False,
        freeze=None, freeze_pin=None):
    pinned(DEPLOYMENT, LOCK_PIN)
    if partition == "selection" and not manifest_only:
        require_selection_freeze(freeze, freeze_pin)
    requests, refs, rejected = suite()
    metadata = {
        "fixture_sha256": sha(FIXTURES), "selection_policy": SELECTION_POLICY,
        "selection_freeze_sha256": freeze_pin,
        "reference_counts": {role: dict(Counter(r["label"] for r in values.values())) for role, values in refs.items()},
        "lineage_counts": {role: len({r["lineage"] for r in values.values()}) for role, values in refs.items()},
        "rejected": rejected, "annotation": ANNOTATION, "training_rows_added": 0,
        "independent_test": False, "candidate_outputs_used_as_reference": False,
        "historical_data_inputs": [], "deployment_lock_sha256": LOCK_PIN,
    }
    write_new(out / "suite-receipt.json", metadata)
    for role in PARTITIONS:
        write_new(out / f"{role}-references.json", refs[role])
    if not manifest_only:
        cases, labels = requests[partition], refs[partition]
        findings = {k: analyze(request) for k, request in cases.items()}
        pairs = [(render(request, "relation"), request.pair.claim) for request in cases.values()]
        graph_scores = {}
        resources = {}
        if baseline:
            manifest = read(pinned(baseline / "manifest.json", baseline_pin))
            pinned(baseline / "suite-receipt.json", manifest["files_sha256"]["suite-receipt.json"])
            past_meta = read(baseline / "suite-receipt.json")
            past = read(pinned(baseline / "results.json", manifest["files_sha256"]["results.json"]))
            prior = read(pinned(baseline / "predictions.json", manifest["files_sha256"]["predictions.json"]))
            if (past_meta["fixture_sha256"] != metadata["fixture_sha256"] or past["partition"] != partition
                    or prior.keys() != cases.keys() or past["resources"]["revision"] != REVISION):
                raise ValueError("baseline_contract_mismatch")
            scores = [prior[key]["semantic"] for key in cases]
            resources["legacy_cached"] = baseline_pin
            if challenger and all(row["graph_semantic"] is not None for row in prior.values()):
                # Only the post-score adjudicator changed between these two
                # tuning passes; the pinned fixture, scorer and graph renderer did not.
                if past["resources"]["model_lock_sha256"] != sha(ROOT / "experiments/phase4_v5_candidate_lock_20261203.json"):
                    raise ValueError("graph_cache_model_identity_drift")
                graph_scores = {key: prior[key]["graph_semantic"] for key in cases}
                resources["graph_cached"] = baseline_pin
        if challenger:
            inputs = [prepare(req) for req in cases.values()]
            if [p.legacy for p in inputs] != [premise for premise, _ in pairs]:
                raise ValueError("matched_legacy_premise_drift")
            graph_pairs = [(item.graph, req.pair.claim) for item, req in zip(inputs, cases.values(), strict=True)]
            if not graph_scores:
                inference, profile = model_score(graph_pairs if baseline else pairs + graph_pairs)
                resources.update(profile)
                graph_scores = dict(zip(cases, inference[-len(cases):], strict=True))
                if not baseline:
                    scores = inference[:len(cases)]
            resources["graph_inputs_sha256"] = digest(graph_pairs)
        elif not baseline:
            scores, resources = model_score(pairs)
        rows = {}
        for (key, finding), score in zip(findings.items(), scores, strict=True):
            values = score["scores"]
            raw = max(values, key=values.get) if values else I
            arms = {"rules": finding.analysis.proof.label, "historical-gate": finding.legacy_direction or I,
                    "m0": raw, "m1": nli_label(values) or I}
            decisions = {}
            if challenger:
                graph = graph_scores[key]["scores"]
                arms["graph-ml"] = nli_label(graph) or I
                structured = sound_direction(cases[key], finding)
                arms["rules-extended"] = (finding.analysis.proof.label if finding.analysis.proof.label != I
                                          else structured.verdict if structured else I)
                arms["combined-ml"] = combined_label(values, graph) or I
                for mode in MODES:
                    decision = adjudicate(cases[key], values, graph, mode=mode)
                    arms[mode] = decision.research_verdict
                    decisions[mode] = asdict(decision)
            rows[key] = {
                "arms": arms, "semantic": score, "graph_semantic": graph_scores.get(key),
                "decisions": decisions, "parser_path": finding.parsing_path, "rule_reason": finding.analysis.proof.reason,
                "operational_fact_eligible": finding.analysis.operational_fact_eligible,
                "structured_witness": asdict(structured) if challenger and structured else None,
            }
        unresolved = {key: labels[key] for key, row in rows.items() if row["arms"]["rules"] == I}
        write_new(out / "predictions.json", rows)
        write_new(out / "results.json", {
            "partition": partition, "metrics": metrics_for(rows, labels), "resources": resources,
            "rules_unresolved_references": dict(Counter(r["label"] for r in unresolved.values())),
            "semantic_forwards": sum(row["semantic"]["model_called"] for row in rows.values()),
            "semantic_forwards_on_rules_unresolved": sum(rows[key]["semantic"]["model_called"] for key in unresolved),
            "matched_m1_vs_rules": transition(rows, labels, "rules", "m1"),
            "rules_unresolved_metrics": metrics_for({key: rows[key] for key in unresolved}, unresolved),
            "challenger_transitions": {
                arm: {control: transition(rows, labels, control, arm)
                      for control in ("rules", "rules-extended", "m0", "m1", "historical-gate", "graph-ml", "combined-ml")}
                for arm in MODES
            } if challenger else {},
            "calibration_tuning_only": calibration(rows, labels) if partition == "tuning" else None,
            "graph_forwards": sum(score["model_called"] for score in graph_scores.values()),
            "semantic_review_decisions": {
                mode: sum(row["decisions"][mode]["reason"] == "SEMANTIC_REVIEW_ONLY" for row in rows.values())
                for mode in MODES
            } if challenger else {},
            "new_operational_permissions": sum(
                decision["operational_fact_eligible"] and not row["operational_fact_eligible"]
                for row in rows.values() for decision in row["decisions"].values()),
        })
    write_new(out / "manifest.json", {"runner_sha256": sha(Path(__file__)), "files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--partition", choices=PARTITIONS, default="tuning")
    parser.add_argument("--manifest-only", action="store_true")
    parser.add_argument("--challenger", action="store_true")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--baseline-pin")
    parser.add_argument("--freeze", type=Path)
    parser.add_argument("--freeze-pin")
    args = parser.parse_args()
    if bool(args.baseline) != bool(args.baseline_pin):
        parser.error("--baseline and --baseline-pin must be supplied together")
    run(private_folder(args.output), args.partition, manifest_only=args.manifest_only,
        baseline=args.baseline, baseline_pin=args.baseline_pin, challenger=args.challenger,
        freeze=args.freeze, freeze_pin=args.freeze_pin)
