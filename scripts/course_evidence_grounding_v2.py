
"""Scoped development ablations and frozen retrospective for grounding v2."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from course_final_rq1_experiment_v1 import rq2_replay
from course_prehomelab_evaluate_v1 import (
    EXPECTED, NEW_GEN_PIN, NEW_REF, NEW_REF_PIN, OLD_GEN_PIN, OLD_REF, OLD_REF_PIN,
    SPLIT_PIN, OLD_EVAL_PIN, fixed_roster, sources,
)
from course_semantic_bench_v1 import metrics_for
from course_semantic_first_replay_v1 import report as replay_metrics, sealed_result
from course_semantic_first_v1 import ANNOTATION, EVENT_TYPES, LOCK_PIN, REVISION, event_for, transition
from course_socbed_v1 import pinned, read, sha
from fasttrack_verifier import models
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from egis_soc.course_evidence_grounding_v2 import (
    AMBIGUOUS, CONFLICT, MISSING, PARTIAL, TECHNICAL, UNRELATED, VERSION, adjudicate, assess,
)
from egis_soc.course_proof_compatibility_v3 import analyze
from egis_soc.course_semantic_first_v1 import I, S, C, adjudicate as v1_decide, combined_label, nli_label, prepare
from egis_soc.course_semantic_verifier_v1 import NliScorer
from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.operational_runtime import ROOT, digest, make_request
from egis_soc.pds01.semantic_rules_v6 import SECURITY, SYSMON

FIXTURE = ROOT / "experiments/course-evidence-grounding-fixtures-v2.json"
LOCK = ROOT / "experiments/course-natural-homelab-lock-v2.json"
HISTORICAL = "legacy-source-gate"
BLOCKED = {MISSING, UNRELATED, AMBIGUOUS, CONFLICT, PARTIAL}
CALLER = Path(__file__).resolve().relative_to(ROOT).as_posix()
ARM_ORDER = ("sufficiency", "explicit-refutation", "temporal", "strict", "full")
GUARD = {
    "require_net_gain_vs_anchored": True,
    "require_matched_net_gain": True,
    "require_positive_ml_increment": True,
    "require_no_new_false_s_or_c_vs_anchored": True,
    "require_no_eligibility_change": True,
    "minimum_each_class_recall": .60,
    "no_reserved_partition_reuse": True,
}
TYPE = EVENT_TYPES | {"logon-fail": (SECURITY, "Security", 4625),
                      "registry": (SYSMON, "Operational", 13)}


def suite():
    fixture = read(FIXTURE)
    if fixture["annotation"] != ANNOTATION or fixture["schema"] != "course-evidence-grounding-development-v2":
        raise ValueError("unexpected_fixture_contract")
    inputs = {"tuning": {}, "selection": {}}
    refs = {"tuning": {}, "selection": {}}
    seen, claims = set(), set()
    for group in fixture["groups"]:
        name, partition = group["id"], group["partition"]
        if name in seen:
            raise ValueError("duplicate_fixture_lineage")
        seen.add(name)
        events = []
        for index, spec in enumerate(group["events"], 1):
            provider, channel, code = TYPE[spec["kind"]]
            event = event_for("v2-" + name, index, ("connect", spec["fields"], spec["sec"]))
            timestamp = spec.get("time", f'2026-03-05T08:00:{spec["sec"]:02d}Z')
            eid = f"egv2-{name}-{index}"
            observation = event | {
                "provider": provider, "channel": channel, "event_id": code,
                "evidence_id": eid, "tenant_id": "synthetic-grounding-dev-v2",
                "incident_id": f"egv2-{name}", "host": spec.get("host", f"lab-{name}"),
                "timestamp_utc": timestamp, "source_ref": f"synthetic://grounding-dev-v2/{name}/{index}",
            }
            observation.pop("raw_sha256")
            events.append(_freeze(observation | {"raw_sha256": digest(observation)}))
        ids = tuple(e["evidence_id"] for e in events)
        development = DevelopmentData(events[0]["incident_id"], events[0]["tenant_id"], "train",
                                      "SYNTHETIC", "synthetic", None, tuple(events))
        spans = [{"evidence_id": e["evidence_id"], "field": field,
                  "owner": "record" if field in e else field,
                  "digest": digest(e.get(field, e["event_data"].get(field)))}
                 for field in group["spans"] for e in events if field in e or field in e["event_data"]]
        if not spans:
            raise ValueError(f"fixture_without_witness:{name}")
        for index, row in enumerate(group["cases"], 1):
            text = row["claim"]
            if text.casefold() in claims or row["label"] not in {S, C, I} or not row["obligations"] or not row["reason"]:
                raise ValueError("unsealed_or_duplicate_fixture_reference")
            claims.add(text.casefold())
            key = f"egv2-{name}-claim-{index}"
            inputs[partition][key] = make_request(development, key, text, ids)
            refs[partition][key] = row | {
                "lineage": name, "family": group["family"], "permitted_evidence_ids": ids,
                "span_pins": spans, "event_source": {e["evidence_id"]: e["source_ref"] for e in events},
                "event_pins": {e["evidence_id"]: e["raw_sha256"] for e in events},
                "annotation": ANNOTATION, "construction": fixture["construction"],
                "ambiguity": row["reason"] if row["label"] == I else "resolved in the authored contract",
            }
    return inputs, refs


def design(cases):
    grounded = {key: assess(req) for key, req in cases.items()}
    original = {key: prepare(req) for key, req in cases.items()}
    legacy = [(original[k].legacy, req.pair.claim) for k, req in cases.items()]
    graph = [(original[k].graph, req.pair.claim) for k, req in cases.items()]
    local = {key: g.local_input for key, g in grounded.items() if g.local_input}
    return grounded, legacy, graph, local


class Model:
    def __init__(self, arm="full"):
        import torch
        backend = models().backend
        if (backend.spec.model_id, backend.spec.revision) != ("tasksource/ModernBERT-base-nli", REVISION):
            raise ValueError("pinned_model_drift")
        torch.set_num_threads(6)
        self.scorer = NliScorer.modern(backend)
        self.arm = arm

    def infer(self, cases, prior=None):
        if not cases:
            return {}
        grounded, legacy, graph, local = design(cases)
        if prior is None:
            raw = list(self.scorer.scores(legacy + graph + list(local.values()), batch_size=6))
        else:
            if prior.keys() != cases.keys():
                raise ValueError("reused_score_roster_drift")
            for key, legacy_pair, graph_pair in zip(cases, legacy, graph, strict=True):
                receipt = prior[key]
                if (receipt["legacy_input_sha256"] != digest(legacy_pair)
                        or receipt["graph_input_sha256"] != digest(graph_pair)):
                    raise ValueError(f"reused_score_input_drift:{key}")
            raw = [prior[key][view] for view in ("semantic", "graph_semantic") for key in cases]
            if local:
                raw.extend(self.scorer.scores(list(local.values()), batch_size=6))
        return decisions(cases, grounded, legacy, graph, local, raw, self.arm, reused=prior is not None)


def decisions(cases, grounded, legacy, graph, local, raw, selection, *, reused=False):
    width = len(cases)
    local_votes = dict(zip(local, raw[2 * width:], strict=True))
    output = {}
    for idx, (key, req) in enumerate(cases.items()):
        legacy_raw, graph_raw = raw[idx], raw[width + idx]
        local_raw = local_votes.get(key)
        ls, gs = legacy_raw["scores"], graph_raw["scores"]
        aligned = local_raw["scores"] if local_raw else None
        whole = combined_label(ls, gs)
        local_vote = nli_label(aligned, minimum=.80, margin=.20)
        # Exact matched ML-only sees all available model scores but does not
        # use a source-derived role, missingness state, or refutation direction
        # to choose the verdict. Keep the original whole-view arm separately.
        ml = local_vote if whole == I and local_vote in {S, C} else whole
        values = grounded[key]
        finding = analyze(req)
        previous = v1_decide(req, ls, gs, mode="anchored")
        final, origin = adjudicate(values, ml, aligned)
        if values.local_input and nli_label(aligned) is None:
            technical = True
        else:
            technical = ml is None
        is_time = any("TEMPORAL" in obligation.reason or "CLOCK" in obligation.reason
                      for obligation in values.obligations)
        old = previous.research_verdict
        arms = {
            "anchored-v1": old, "historical-rules-v1": values.legacy_rules,
            HISTORICAL: finding.legacy_direction or I, "matched-ml": ml or I, "whole-ml-ablation": whole or I,
            "sufficiency": I if values.state in BLOCKED else old,
            "explicit-refutation": C if values.rules_verdict == C and not is_time else old,
            "temporal": values.rules_verdict if is_time else old,
            "strict": values.rules_verdict,
            "full": final,
            "span-ml-ablation": nli_label(aligned) or ml or I,
        }
        arms.update(V0=values.rules_verdict, V2=ml or I, V3=arms[selection])
        output[key] = {
            "arms": arms, "reason": TECHNICAL if technical else origin,
            "research_verdict": arms["V3"], "review_disposition": previous.review_disposition,
            "operational_fact_eligible": values.operational_fact_eligible,
            "eligibility_changed": values.operational_fact_eligible != previous.operational_fact_eligible,
            "proof": asdict(values.proof), "semantic": legacy_raw, "graph_semantic": graph_raw,
            "local_semantic": local_raw, "local_evidence_id": values.local_evidence_id,
            "validated_local_direction": values.local_direction,
            "parser_path": finding.parsing_path, "technical_failure": technical, "scope_failure": False,
            "source_views_reused": reused, "input_contract": VERSION, "evidence_ids": req.citation_ids,
            "input_sha256": digest((legacy[idx], graph[idx], local.get(key))),
            "state": values.state, "obligations": [asdict(obligation) for obligation in values.obligations],
        }
    return output


def stage_metrics(rows, refs):
    out = replay_metrics(rows, refs)
    out["states"] = dict(Counter(row["state"] for row in rows.values()))
    out["reused_global_score_pairs"] = sum(row["source_views_reused"] for row in rows.values())
    out["fresh_global_score_pairs"] = len(rows) - out["reused_global_score_pairs"]
    out["local_forwards"] = sum(bool(row["local_semantic"] and row["local_semantic"]["model_called"])
                                for row in rows.values())
    out["event_bindings"] = sum(any(o["evidence_ids"] for o in row["obligations"]) for row in rows.values())
    out["semantic_only_supported"] = sum(row["reason"] == "SOURCE_SPAN_SEMANTIC_SUPPORT"
                                         for row in rows.values())
    out["semantic_alignment_decisions"] = sum(row["reason"] == "BOUND_ATTRIBUTE_SEMANTIC_ALIGNMENT"
                                              for row in rows.values())
    out["eligibility_changes"] = sum(row["eligibility_changed"] for row in rows.values())
    out["ablation"] = {arm: {before: transition(rows, refs, before, arm)
                             for before in ("anchored-v1", "matched-ml", "strict", HISTORICAL)}
                       for arm in ARM_ORDER}
    out["transition_counts"] = {arm: dict(Counter(f"{row['arms']['anchored-v1']}->{row['arms'][arm]}"
                                                  for row in rows.values()))
                                for arm in ARM_ORDER}
    out["by_family"] = {
        family: metrics_for({k: rows[k] for k, ref in refs.items() if ref["family"] == family}, refs)
        for family in sorted({ref["family"] for ref in refs.values() if "family" in ref})
    }
    return out


def guard(results, arm):
    comparisons = results["ablation"][arm]
    old, matched, rules = (comparisons[key] for key in ("anchored-v1", "matched-ml", "strict"))
    metrics = results["metrics"][arm]
    return {
        "positive_vs_anchored": old["net_correct"] > 0,
        "positive_vs_matched": matched["net_correct"] > 0,
        "positive_vs_sound_rules": rules["net_correct"] > 0,
        "no_new_false_s_or_c": old["false_supports_introduced"] == old["false_contradictions_introduced"] == 0,
        "operational_invariant": results["eligibility_changes"] == 0,
        "minimum_each_class_recall": all((metrics["per_class"][label]["recall"]["value"] or 0)
                                         >= GUARD["minimum_each_class_recall"] for label in (S, C, I)),
        "no_technical_failure": not any(results["failure_counts"].values()),
    }


def source_hashes():
    names = [CALLER, "src/egis_soc/course_evidence_grounding_v2.py",
             "src/egis_soc/course_semantic_first_v1.py", "src/egis_soc/course_semantic_relations_v1.py",
             "scripts/course_semantic_first_replay_v1.py", "scripts/course_semantic_first_v1.py",
             "experiments/phase4_v5_candidate_lock_20261203.json"]
    return sources() | {p: sha(ROOT / p) for p in names}


def verify_candidate(path, pin):
    config = read(pinned(path, pin))
    if (config["source_sha256"] != source_hashes() or config["fixture_sha256"] != sha(FIXTURE)
            or config["guard"] != GUARD or config["arm"] not in ARM_ORDER
            or config["deployment_sha256"] != LOCK_PIN or config["revision"] != REVISION):
        raise ValueError("candidate_contract_drift")
    return config


def develop(out, role, *, candidate=None, pin=None, cache=None, cache_pin=None):
    config = verify_candidate(candidate, pin) if role == "selection" else None
    requests, refs = suite()
    chosen = config["arm"] if config else "full"
    cases = requests[role]
    work = perf_counter()
    grounded, legacy, graph, local = design(cases)
    inputs_sha = digest((legacy, graph, local))
    memory_record = None
    raw_pin = None
    if cache:
        if role != "tuning":
            raise ValueError("selection_may_not_reuse_exposed_scores")
        previous = sealed_result(cache, cache_pin, "raw.json")
        if previous["inputs_sha256"] != inputs_sha or previous["model_sha256"] != model_digest():
            raise ValueError("cached_input_or_model_drift")
        raw, raw_pin = previous["scores"], cache_pin
    else:
        with MemoryProbe() as memory:
            model = Model(chosen)
            load_time = perf_counter() - work
            raw = list(model.scorer.scores(legacy + graph + list(local.values()), batch_size=6))
        memory_record = memory.record
    write_new(out / "raw.json", {"inputs_sha256": inputs_sha, "model_sha256": model_digest(), "scores": raw})
    rows = decisions(cases, grounded, legacy, graph, local, raw, chosen)
    write_new(out / "predictions.json", rows)
    write_new(out / "references.json", refs[role])
    result = stage_metrics(rows, refs[role])
    write_new(out / "results.json", result | {
        "role": role, "arm": chosen, "guard": {arm: guard(result, arm) for arm in ARM_ORDER},
        "model_legacy_forwards": result["legacy_forwards"], "model_graph_forwards": result["graph_forwards"],
        "raw_cache_manifest_sha256": raw_pin, "cold_load_seconds": load_time if not cache else None,
        "wall_seconds": perf_counter() - work, "memory": memory_record,
        "fixture_sha256": sha(FIXTURE), "source_sha256": source_hashes(),
        "candidate_freeze_sha256": pin if config else None,
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


def model_digest():
    return sha(ROOT / "experiments/phase4_v5_candidate_lock_20261203.json")


def freeze(out, tuning, pin):
    result = sealed_result(tuning, pin, "results.json")
    if (result["role"] != "tuning" or result["fixture_sha256"] != sha(FIXTURE)
            or result["source_sha256"] != source_hashes()):
        raise ValueError("tuning_receipt_contract_drift")
    # The only promotable arm must pair the same rules as V0 with the
    # evidence-gated semantic increment. Other arms are diagnostic ablations.
    arm = "full"
    if not all(result["guard"][arm].values()):
        raise ValueError(f"development_not_ready:{result['guard'][arm]}")
    write_new(out / "candidate.json", {
        "id": VERSION, "revision": REVISION, "arm": arm, "guard": GUARD,
        "tuning_sha256": pin, "fixture_sha256": sha(FIXTURE), "source_sha256": source_hashes(),
        "deployment_sha256": LOCK_PIN, "operational_contract": "unchanged-v1",
        "calibration": "no additional calibration",
        "retrospective_rosters": {
            "split": SPLIT_PIN, "legacy": OLD_EVAL_PIN, "latest_generation": NEW_GEN_PIN,
            "latest_refs": NEW_REF_PIN, "historical_generation": OLD_GEN_PIN, "historical_refs": OLD_REF_PIN,
        },
    })


def retrospective(out, candidate, pin, selection, selection_pin, prior=None, prior_pin=None):
    config = verify_candidate(candidate, pin)
    selected = sealed_result(selection, selection_pin, "results.json")
    if (selected["role"] != "selection" or selected["candidate_freeze_sha256"] != pin
            or not all(selected["guard"][config["arm"]].values())):
        raise ValueError(f"unpassed_selection_guard:{selected['guard'][config['arm']]}")
    if prior and prior_pin != "700283ec0e239efc3a179cbfc5808594fa89a81b2871ea5f77bd792bd44da462":
        raise ValueError("unverified_prior_anchored_receipt")
    write_new(out / "replay-design.json", {"candidate_sha256": pin, "selection_sha256": selection_pin,
              "shared_whole_view_score_manifest": prior_pin,
              "reference_scope": "EXPOSED_RETROSPECTIVE_ENGINEERING_ONLY", "expected_counts": EXPECTED})
    with MemoryProbe() as memory:
        start = perf_counter()
        model = Model(config["arm"])
        load_time = perf_counter() - start
        roster, hard, new, old = fixed_roster()
        predictions, timings = {}, {}
        for name, cases, _ in roster:
            if len(cases) != EXPECTED[name]:
                raise ValueError(f"frozen_roster_mismatch:{name}")
            start = perf_counter()
            archived = sealed_result(prior, prior_pin, f"{name}-predictions.json") if prior else None
            rows = model.infer(cases, archived)
            predictions[name] = rows
            timings[name] = perf_counter() - start
            write_new(out / f"{name}-predictions.json", rows)
            write_new(out / f"{name}-checkpoint.json", {"n": len(rows), "seconds": timings[name],
                      "prediction_sha256": sha(out / f"{name}-predictions.json"), "candidate_sha256": pin})
            print(name, len(rows), round(timings[name], 2), flush=True)
        write_new(out / "pre-scoring-seal.json", {"files_sha256": file_pins(out)})
        reports = {name: stage_metrics(predictions[name], refs()) for name, _, refs in roster}
        challenge_refs = roster[0][2]()
        reports["semantic_hard"] = stage_metrics({key: predictions["challenge"][key] for key in hard},
                                                  {key: challenge_refs[key] for key in hard})
        write_new(out / "rq1-results.json", reports)
        rq2 = {
            "latest": rq2_replay(new, predictions["new_natural"], model, out / "rq2-latest",
                                 NEW_REF, NEW_REF_PIN, NEW_GEN_PIN),
            "historical": rq2_replay(old, predictions["natural18"], model, out / "rq2-historical",
                                     OLD_REF, OLD_REF_PIN, OLD_GEN_PIN),
        }
    write_new(out / "results.json", {"populations": reports, "rq2": rq2, "cold_load_seconds": load_time,
              "cohort_seconds": timings, "memory": memory.record, "candidate_sha256": pin})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("tuning", "selection", "freeze", "replay"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--selection", type=Path)
    parser.add_argument("--selection-pin")
    parser.add_argument("--verified-whole-view-root", type=Path)
    parser.add_argument("--verified-whole-view-pin")
    args = parser.parse_args()
    pinned(LOCK, LOCK_PIN)
    out = private_folder(args.output)
    if args.phase == "freeze":
        freeze(out, args.input, args.pin)
    elif args.phase == "replay":
        retrospective(out, args.input, args.pin, args.selection, args.selection_pin,
                      args.verified_whole_view_root, args.verified_whole_view_pin)
    elif args.phase == "selection":
        develop(out, args.phase, candidate=args.input, pin=args.pin)
    else:
        develop(out, args.phase, cache=args.input, cache_pin=args.pin)
