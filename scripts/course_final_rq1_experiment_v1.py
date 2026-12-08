"""Development-only selection, frozen retrospective RQ1, and archive-based RQ2 replay."""
from argparse import ArgumentParser
from collections import Counter
import math
from pathlib import Path
from time import perf_counter

from course_natural_score_v1 import request_for
from course_opt_generate_v1 import BASE, DATASET, DATASET_PIN, references
from course_opt_score_v1 import claim_rows, data_for, rq2_metrics
from course_rq12_v1 import jsonl, load_cases
from course_semantic_bench_v1 import file_from, immutable_requests, metrics_for
from course_semantic_evaluate_v1 import OLD_GEN, OLD_GEN_PIN, OLD_REF, OLD_REF_PIN, exact_replays, load_new, load_old
from course_semantic_gate_audit_v1 import audit
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_final_rq1_model_v1 import CONTRACT, LinearHead, PairFeatures, probabilities
from egis_soc.course_final_rq1_verifier_v1 import (
    DecisionPolicy, ProofOptions, analyze, decide, relation_premise,
)
from egis_soc.operational_runtime import PRIVATE
from egis_soc.pds01.accepted_development import (
    ACCEPTANCE_SHA256, ACCEPTED_FILE_HASHES, load_accepted_development_bundle,
)
from egis_soc.course_semantic_verifier_v1 import LABELS, NliScorer, fusion, proof_for
from egis_soc.course_optimization_verifier_v1 import rank_facts
from egis_soc.pds01.semantic_verifier_v1 import representation
from fasttrack_verifier import models
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from course_final_rq1_train_v1 import training_data

SPLIT = BASE / "course-semantic-dataset-v1-20261207-02"
SPLIT_PIN = "78f98157a5b45955e871b1b2d345b5a9bfe138b1aad92a9a6310f564d2c6392b"
DEV_BASE = BASE / "course-semantic-bench-v1-20261207-01"
DEV_BASE_PIN = "812b7a90a49626b6bae130958966db9672cfaec7fc82fd49ff260ab5012477cb"
OLD_EVAL = BASE / "course-semantic-evaluation-v1-20261207-01"
OLD_EVAL_PIN = "0820a34f5b818f680deb716c7416116920c4742d8a0ee44abda8c6d85c76843c"
NEW_GEN = BASE / "course-semantic-generation-v1-20261207-01"
NEW_GEN_PIN = "d6de7b2e3d7f95fa316d05f0f1e6033b34b403da804990acb51df2045f9a7431"
NEW_REF = BASE / "course-semantic-natural-references-v1-20261207-01/natural-reference-seal.json"
NEW_REF_PIN = "89c6a5727ce19b084b0f27bc9d31102203badb7f3dc37d4b656654e057a7adec"
LOCK = Path("experiments/course-natural-homelab-lock-v2.json")
LOCK_PIN = "0c4a440177173b6e8e7e1b0c643a0f7115b80faf384b36f1d3e196f5fce76ba4"
SOURCE = tuple(map(Path, (
    "src/egis_soc/course_final_rq1_verifier_v1.py",
    "src/egis_soc/course_final_rq1_model_v1.py",
    "src/egis_soc/course_semantic_verifier_v1.py",
    "src/egis_soc/pds01/course_natural_v1.py",
    "src/egis_soc/pds01/course_natural_observation_v2.py",
    "src/egis_soc/pds01/semantic_rules_v6.py",
    "src/egis_soc/course_optimization_verifier_v1.py",
    "scripts/course_final_rq1_train_v1.py",
    "scripts/course_semantic_evaluate_v1.py",
    "scripts/course_opt_score_v1.py",
    "experiments/phase4_v5_candidate_lock_20261203.json",
    "scripts/course_final_rq1_experiment_v1.py",
    "scripts/course_final_rq1_smoke_v1.py",
)))
THRESHOLDS = ((.60, .15), (.70, .15), (.80, .20))
TEMPERATURES = (.50, .75, 1., 1.25, 1.5, 2., 3., 4.)
ABLATIONS = {"no-temporal": ProofOptions(temporal=False), "no-ownership": ProofOptions(ownership=False),
             "no-multi-evidence": ProofOptions(multi_evidence=False)}
EXPECTED = {"challenge": 168, "order_probe": 32, "new_natural": 48, "natural_s0": 9,
            "natural18": 18, "controlled200": 200, "draft20": 20, "natural36": 36, "weak150": 150}


def refs_from(name):
    return {r["pair_id"]: r for r in jsonl(file_from(SPLIT, SPLIT_PIN, f"{name}-references.jsonl"))}


def corpus_contract(rows, dev_rows):
    data = load_cases(DATASET, DATASET_PIN)
    pds_members = [load_accepted_development_bundle(PRIVATE / "reviewed-development-v1", group).bundle.evidence_ids
                   for group in ACCEPTED_FILE_HASHES]
    socbed_count = sum(len(case.events) for _, case in data.values())
    pds_count = sum(map(len, pds_members))
    evidence = socbed_count + pds_count
    if (len(data), socbed_count, len(pds_members), pds_count) != (40, 2986, 10, 162320):
        raise ValueError("sealed_admitted_population_changed")
    train_ids = {row["pair_id"] for row in rows}
    dev_ids = {row["pair_id"] for row in dev_rows}
    train_members = {eid for row in rows for eid in row["evidence_ids"]}
    dev_members = {eid for row in dev_rows for eid in row["evidence_ids"]}
    normal = lambda text: " ".join(text.casefold().split())
    text_overlap = len({normal(r["claim"]) for r in rows} & {normal(r["claim"]) for r in dev_rows})
    if train_ids & dev_ids or train_members & dev_members or text_overlap:
        raise ValueError("training_development_overlap")
    return {"corpus_manifest_sha256": DATASET_PIN, "pds_membership_acceptance_sha256": ACCEPTANCE_SHA256,
            "bundles": len(data) + len(pds_members), "evidence_members": evidence,
            "socbed_members": socbed_count, "pds_members": pds_count,
            "exact_training_development_overlap": {"pair_ids": 0, "evidence_ids": 0, "claim_texts": 0},
            "independent_test": False, "protected_test_or_environment_b_accessed": False}


class CandidateModel:
    def __init__(self, config, training, training_pin, *, all_heads=False, backend=None):
        import torch

        self.config = config
        self.backend = models().backend if backend is None else backend
        torch.set_num_threads(6)
        self.scorer = NliScorer.modern(self.backend)
        self.extractor = PairFeatures(self.backend)
        names = (list(read(file_from(training, training_pin, "training-receipt.json"))["actual_heads_fitted"])
                 if all_heads else [config["backend"]])
        self.heads = {}
        for name in names:
            if name not in {"pretrained", "pretrained-legacy"}:
                path = file_from(training, training_pin, f"{name}.npz")
                if not all_heads and sha(path) != config["head_sha256"]:
                    raise ValueError("selected_head_sha256_drift")
                self.heads[name] = LinearHead.load(path, name)

    def logits(self, requests, *, backend_name=None, all_heads=False):
        import numpy as np

        name = backend_name or ("pretrained" if all_heads else self.config["backend"])
        output = {}
        for profile in (("pretrained",) if all_heads else (name,)):
            if profile not in {"pretrained", "pretrained-legacy"}:
                continue
            from egis_soc.course_semantic_verifier_v1 import render
            serialized = [(relation_premise(r) if profile == "pretrained" else render(r, "relation"),
                           r.pair.claim) for r in requests.values()]
            output[profile] = {cid: {**row, "logits": tuple(
                math.log(max(row["scores"][k], 1e-35)) for k in LABELS) if row["scores"] else None,
                "labels": LABELS, "representation": profile}
                for cid, row in zip(requests, self.scorer.scores(serialized), strict=True)}
        used = self.heads if all_heads else {name: self.heads[name]} if name in self.heads else {}
        if used:
            pairs = [(representation(r, "compact").premise, r.pair.claim) for r in requests.values()]
            tick = perf_counter()
            vectors, lengths = self.extractor.extract(pairs, cls_only=set(used) <= {"cls", "cls-shrunk"})
            elapsed = (perf_counter() - tick) / max(1, len(pairs))
            valid = np.isfinite(vectors).all(axis=1)
            for key, head in used.items():
                logits = head.scores(vectors)
                output[key] = {cid: {"logits": tuple(logits[i].tolist()) if valid[i] else None,
                                      "labels": head.labels, "model_called": bool(valid[i]),
                                      "input_tokens": lengths[i], "over_budget_abstained": not bool(valid[i]),
                                      "forward_seconds_batched_share": elapsed,
                                      "representation": CONTRACT}
                               for i, cid in enumerate(requests)}
        return output

    def infer(self, requests, *, ablations=False):
        if not requests:
            return {}
        raw = self.logits(requests)[self.config["backend"]]
        selected = self.config
        policy = DecisionPolicy(selected["minimum"], selected["margin"], selected["candidate_id"])
        result = apply(requests, raw, selected["temperature"], policy)
        if ablations:
            raw_proof = {cid: analyze(req) for cid, req in requests.items()}
            for cid, request in requests.items():
                result[cid]["arms"].update({
                    key: decide(analyze(request, options=options), scored(raw[cid], selected["temperature"]),
                                policy)["arms"]["V3"] for key, options in ABLATIONS.items()})
                result[cid]["arms"]["no-calibration"] = decide(raw_proof[cid], scored(raw[cid], 1.), policy)["arms"]["V3"]
                row = result[cid]
                row["arms"]["require-ml-agreement"] = (row["arms"]["V3"]
                    if row["arms"]["V2"] == row["arms"]["V3"] else "insufficient")
        return result


def scored(row, temperature):
    vector = row["logits"]
    return {**{k: v for k, v in row.items() if k not in {"logits", "labels", "scores"}},
            "scores": dict(zip(row["labels"], probabilities(vector, temperature), strict=True))
            if vector is not None else None}


def apply(requests, raw, temperature, policy, analyses=None):
    return {cid: decide(analyze(request) if analyses is None else analyses[cid],
                        scored(raw[cid], temperature[cid] if isinstance(temperature, dict) else temperature), policy)
            for cid, request in requests.items()}


def utility(rows, refs, before="proof-first-rules", after="V3"):
    counts = Counter()
    for cid, row in rows.items():
        old, new, actual = row["arms"][before], row["arms"][after], refs[cid]["label"]
        counts["changed"] += old != new
        counts["wrong_to_correct"] += old != actual == new
        counts["correct_to_wrong"] += old == actual != new
        counts["wrong_to_different_wrong"] += old != new and actual not in (old, new)
        counts["false_supports_introduced"] += old != "supported" == new and actual != "supported"
        counts["false_contradictions_introduced"] += old != "contradicted" == new and actual != "contradicted"
        counts["correct_proofs_retained"] += old == actual == new == "supported"
        counts["correct_refutations_retained"] += old == actual == new == "contradicted"
    return {**counts, "net_correct": counts["wrong_to_correct"] - counts["correct_to_wrong"]}


def calibration(raw, refs, ids, temp):
    observations = [(scored(raw[cid], temp[cid] if isinstance(temp, dict) else temp)["scores"],
                     refs[cid]["label"]) for cid in ids if raw[cid]["logits"] is not None]
    if not observations:
        raise ValueError("no_eligible_calibration_predictions")
    bins = [[] for _ in range(5)]
    per_label = {label: [] for label in LABELS}
    brier = loss = 0.
    for scores, actual in observations:
        best = max(scores, key=scores.get)
        confidence = scores[best]
        correct = best == actual
        bins[min(int(confidence * len(bins)), len(bins) - 1)].append((confidence, correct))
        per_label[best].append((confidence, correct))
        loss -= math.log(max(scores[actual], 1e-35))
        brier += sum((p - (label == actual))**2 for label, p in scores.items())
    n = len(observations)

    def reliability(bucket):
        size = len(bucket)
        return {"n": size, "mean_confidence": sum(c for c, _ in bucket) / size if size else None,
                "accuracy": sum(ok for _, ok in bucket) / size if size else None}

    ece = sum(abs(sum(c - ok for c, ok in bucket)) for bucket in bins) / n
    return {"n": n, "log_loss": loss / n, "brier_multiclass": brier / n, "ece_5": ece,
            "top_label_reliability": {label: reliability(bucket) for label, bucket in per_label.items()},
            "confidence_bins": [reliability(bucket) for bucket in bins]}


def fit_temperature(raw, refs, groups):
    def best(ids):
        return min(TEMPERATURES, key=lambda t: (calibration(raw, refs, ids, t)["log_loss"], abs(t - 1.)))
    by_group = {group: best([cid for cid in raw if groups[cid] != group]) for group in set(groups.values())}
    return best(raw), {cid: by_group[groups[cid]] for cid in raw}, by_group


def digest_sources():
    return {str(p.as_posix()): sha(p) for p in SOURCE}


def summary(rows, refs):
    if rows.keys() != refs.keys():
        raise ValueError("retrospective_reference_scope_drift")
    unresolved = {cid: row for cid, row in rows.items() if row["arms"]["proof-first-rules"] == "insufficient"}
    scoped = {cid: row for cid, row in unresolved.items() if row["semantic_eligible"]}
    metrics = metrics_for(rows, refs)
    return {"metrics": metrics, "utility": utility(rows, refs),
            "unresolved": {"n": len(unresolved), "eligible": len(scoped),
                           "metrics": metrics_for(unresolved, refs),
                           "utility": utility(unresolved, refs)},
            "review_routing": dict(Counter(r["origin"] for r in rows.values())),
            "failure_counts": {key: sum(bool(r[key]) for r in rows.values())
                               for key in ("scope_failure", "technical_failure")},
            "inference": {"forwards": sum(r["semantic"]["model_called"] for r in rows.values()),
                          "over_budget": sum(r["semantic"].get("over_budget_abstained", False)
                                             for r in rows.values())},
            "excessive_abstentions": sum(r["arms"]["V3"] == "insufficient" and refs[c]["label"] != "insufficient"
                                         for c, r in rows.items()),
            "error_categories": dict(Counter((r["semantic_state"] + ":" + r["reason"])
                for c, r in rows.items() if r["arms"]["V3"] != refs[c]["label"]))}


def develop(out, training, train_pin):
    pinned(LOCK, LOCK_PIN)
    request_map, incoming = immutable_requests(SPLIT, SPLIT_PIN, "development")
    train_rows, contract = training_data()
    contract.update(corpus_contract(train_rows, incoming))
    receipt = read(file_from(training, train_pin, "training-receipt.json"))
    if (receipt["pairs_sha256"] != contract["pairs_sha256"] or receipt["contract"] != CONTRACT
            or receipt["source_sha256"] != sha(Path("src/egis_soc/course_final_rq1_model_v1.py"))):
        raise ValueError("training_runtime_contract_changed")
    write_new(out / "data-contract.json", contract)
    write_new(out / "development-design.json", {"split_sha256": SPLIT_PIN, "training_sha256": train_pin,
              "planned_thresholds": THRESHOLDS, "planned_temperature_grid": TEMPERATURES,
              "source_sha256": digest_sources(), "fit_role": "pinned training only",
              "model_and_policy_selection_role": "existing development-168 only",
              "bounds": "five actual backends, three threshold settings plus calibration ablation",
              "selection_order": ["FSR<5%", "positive net ML", "hybrid Macro-F1",
                                  "higher matched ML-only Macro-F1", "fewer false contradictions",
                                  "stable tie order"],
              "calibration": "leave-one-development-incident-out for development diagnostics; shared lineage"})
    with MemoryProbe() as memory:
        model = CandidateModel({}, training, train_pin, all_heads=True)
        raw = model.logits(request_map, all_heads=True)
        legacy = read(file_from(DEV_BASE, DEV_BASE_PIN, "modern-relation-raw.json"))
        if legacy.keys() != request_map.keys():
            raise ValueError("development_baseline_is_not_matched")
        raw["pretrained-legacy"] = {cid: {**row, "logits": tuple(
            math.log(max(row["scores"][k], 1e-35)) for k in LABELS) if row["scores"] else None,
            "labels": LABELS, "representation": "legacy-relation", "reused_development_forward": True}
            for cid, row in legacy.items()}
        write_new(out / "development-raw-scores.json", raw)
    refs = refs_from("development")
    groups = {row["pair_id"]: row["incident_id"] for row in incoming}
    analyses = {cid: analyze(r) for cid, r in request_map.items()}
    compatibility = read(file_from(DEV_BASE, DEV_BASE_PIN, "existing-compatible-raw.json"))
    if compatibility.keys() != request_map.keys():
        raise ValueError("development_compatibility_baseline_is_not_matched")
    prior = {}
    for cid, request in request_map.items():
        previous = fusion(request, scored(raw["pretrained-legacy"][cid], 1.), minimum=.8, margin=.2)
        prior[cid] = {"arms": {"A0-legacy-rules": previous["arms"]["V0"], "A2-pretrained": previous["arms"]["V2"],
                               "A3-legacy-agreement": previous["arms"]["V3"],
                               "A1-strong-source-gate": previous["bound_semantic_direction"] or previous["arms"]["V0"]}}
        comparison = compatibility[cid]
        prior[cid]["arms"].update({key: comparison[key] for key in ("V1", "D03-R2", "Structured-R2")})
        prior[cid]["arms"]["Expanded-CLS"] = (max(comparison["Expanded"], key=comparison["Expanded"].get)
                                              if comparison["Expanded"] else "insufficient")
    candidates, profiles = {}, {}
    for name, values in raw.items():
        full_temp, held_out, group_temps = fit_temperature(values, refs, groups)
        profiles[name] = {"temperature_refit_dev": full_temp,
                          "temperature_leave_one_incident_out": group_temps,
                          "before": calibration(values, refs, values, 1.),
                          "after_grouped": calibration(values, refs, values, held_out)}
        for minimum, margin in THRESHOLDS:
            key = f"{name}-{minimum:.2f}-{margin:.2f}"
            policy = DecisionPolicy(minimum, margin, key)
            decisions = apply(request_map, values, held_out, policy, analyses)
            candidates[key] = {"backend": name, "minimum": minimum, "margin": margin, "temperature": full_temp,
                               "results": summary(decisions, refs)}
    def rank(item):
        _, row = item
        m, u = row["results"]["metrics"], row["results"]["utility"]
        v3 = m["V3"]
        return (v3["false_support"]["value"] < .05, u["net_correct"] > 0,
                v3["full_class_macro_f1"], m["V2"]["full_class_macro_f1"],
                -v3["false_contradiction"]["numerator"])
    key, selected = max(candidates.items(), key=rank)
    ranked = [key for key, _ in sorted(candidates.items(), key=rank, reverse=True)]
    selected_backend = selected["backend"]
    head_hash = (None if selected_backend.startswith("pretrained") else
                 sha(file_from(training, train_pin, f"{selected_backend}.npz")))
    config = {"candidate_id": key, **{k: selected[k] for k in ("backend", "minimum", "margin", "temperature")},
              "dataset_pin": SPLIT_PIN, "training_path": str(training.resolve()), "training_pin": train_pin,
              "head_sha256": head_hash, "feature_contract": CONTRACT,
              "source_sha256": digest_sources(), "deployment_lock_sha256": LOCK_PIN,
              "evaluation_archives": {"challenge": SPLIT_PIN, "previous_predictions": OLD_EVAL_PIN,
                                      "natural_generation": NEW_GEN_PIN, "natural_references": NEW_REF_PIN,
                                      "historical_generation": OLD_GEN_PIN, "historical_references": OLD_REF_PIN},
              "research_only": True, "independent_test": False, "deployment_activation": False}
    write_new(out / "development-results.json", {"legacy_baselines": metrics_for(prior, refs), "candidates": candidates,
              "calibration": profiles, "ranked_candidates": ranked, "selected": key, "measurement": memory.record,
              "domain_adaptation": "no encoder fine-tune: CPU-only, dependent development lineages; regularized heads fit"})
    write_new(out / "selected.json", config)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("SELECTED", key, sha(out / "selected.json"), "DEVELOPMENT", selected["results"]["utility"], flush=True)


def validate_selection(path, pin):
    selected = read(pinned(path, pin))
    if (selected["dataset_pin"] != SPLIT_PIN or selected["deployment_lock_sha256"] != LOCK_PIN
            or selected["feature_contract"] != CONTRACT or digest_sources() != selected["source_sha256"]
            or not selected["research_only"] or selected["deployment_activation"]):
        raise ValueError("candidate_freeze_contract_mismatch")
    pinned(LOCK, LOCK_PIN)
    pinned(Path(selected["training_path"]) / "manifest.json", selected["training_pin"])
    return selected


def build_requests(inputs, arm="s1"):
    result = {}
    for item, snapshot, draft in inputs:
        if item["arm"] != arm:
            continue
        data = data_for(snapshot)
        for cid, claim in claim_rows(item["stem"], draft).items():
            if cid in result:
                raise ValueError("duplicate_natural_claim")
            result[cid] = request_for(data, cid, claim)
    return result


def order_requests(challenge):
    control = jsonl(file_from(OLD_EVAL, OLD_EVAL_PIN, "citation-order-probe-references.jsonl"))
    return {r["pair_id"]: request_for(challenge[r["parent"]].data, r["pair_id"],
            {"text": challenge[r["parent"]].pair.claim, "citation_ids": r["evidence_ids"]}) for r in control}, control


def rq2_replay(archive, outcomes, model, folder, ref_path, ref_pin, generation_pin):
    folder.mkdir(exist_ok=False)
    reports, traces = {}, {}
    started = perf_counter()
    for receipt, snapshot, draft in archive:
        if receipt["arm"] != "s1":
            continue
        data = data_for(snapshot)
        stem = receipt["stem"]
        s2 = [{"claim_id": cid, **row} for cid, row in claim_rows(stem, draft).items()
              if outcomes[cid]["operational_fact_eligible"]]
        marker = folder / f"{stem}-s2.json"
        write_new(marker, s2)
        fork = sha(marker)
        covered = {tuple(key) for item in s2 for key in outcomes[item["claim_id"]]["proof"]["fact_keys"]}
        _, chosen, unmet = rank_facts(data.events, covered, cap=4)
        repairs = {}
        for fact in chosen:
            cid = f"{stem}-{fact.fact_id}"
            row = {"text": fact.claim, "citation_ids": [fact.key[0]]}
            repairs[cid] = request_for(data, cid, row)
            traces[cid] = {"fact": fact.record, "claim": row}
        s3 = list(s2)
        for cid, decision in model.infer(repairs).items():
            traces[cid]["outcome"] = decision
            if decision["operational_fact_eligible"]:
                s3.append({"claim_id": cid, **traces[cid]["claim"]})
        if sha(marker) != fork or s3[:len(s2)] != s2:
            raise ValueError("S2_exact_fork_drift")
        write_new(folder / f"{stem}-s3-novel4.json", s3)
        reports[stem] = {"s2_sha256": fork, "plans": {"novel4": list(repairs)}, "unmet": len(unmet)}
    write_new(folder / "repair-predictions.json", traces)
    write_new(folder / "exact-forks.json", reports)
    write_new(folder / "pre-scoring-seal.json", {"files_sha256": file_pins(folder)})
    sealed = read(pinned(ref_path, ref_pin))
    if sealed["generation_sha256"] != generation_pin:
        raise ValueError("RQ2_generation_reference_pin_mismatch")
    totals = rq2_metrics(archive, references(), sealed["rows"], traces, reports, folder)
    for key, total in totals.items():
        n = total["claims"]
        facts = total["facts"]
        if key != "s0":
            total["cfr"] = total["covered"] / facts if facts else None
            total["omission_rate"] = 1 - total["cfr"] if facts else None
            total["ucr"] = total["unsupported"] / n if n else None
            total["csa"] = total["supported"] / n if n else None
            total["citation_validity"] = total["valid_citations"] / n if n else None
    return {"totals": totals, "exact_forks": len(reports), "elapsed_seconds": perf_counter() - started,
            "actual_repair_forwards": sum(t["outcome"]["semantic"]["model_called"] for t in traces.values()),
            "repair_rejections": sum(not t["outcome"]["operational_fact_eligible"] for t in traces.values()),
            "pds_cfr": None}


def retrospective(out, path, pin):
    selected = validate_selection(path, pin)
    write_new(out / "evaluation-design.json", {"selection_sha256": pin, "selected": selected,
              "role": "exposed retrospective not independent or confirmatory",
              "reference_usage": "labels for scoring only; never entered model or RQ2 inventory"})
    with MemoryProbe() as memory:
        tick = perf_counter()
        model = CandidateModel(selected, Path(selected["training_path"]), selected["training_pin"])
        model_load_seconds = perf_counter() - tick
        challenge, controls = immutable_requests(SPLIT, SPLIT_PIN, "challenge")
        swapped, order_control = order_requests(challenge)
        new, old = list(load_new(NEW_GEN, NEW_GEN_PIN)), list(load_old(OLD_GEN, OLD_GEN_PIN))
        populations = [("challenge", challenge, lambda: refs_from("challenge")),
                       ("order_probe", swapped, lambda: {r["pair_id"]: {"label": r["reference"]} for r in order_control}),
                       ("new_natural", build_requests(new), lambda: {
                            k: r for k, r in read(pinned(NEW_REF, NEW_REF_PIN))["rows"].items() if "-s1-" in k}),
                       ("natural_s0", build_requests(new, "s0"), lambda: {
                            k: r for k, r in read(pinned(NEW_REF, NEW_REF_PIN))["rows"].items() if "-s0-" in k}),
                       ("natural18", build_requests(old), lambda: {
                            k: r for k, r in read(pinned(OLD_REF, OLD_REF_PIN))["rows"].items() if "-s1-" in k})]
        populations.extend(exact_replays())
        predictions, scores, durations = {}, {}, {}
        for name, requests, _ in populations:
            if len(requests) != EXPECTED[name]:
                raise ValueError(f"frozen_population_count_drift:{name}")
            tick = perf_counter()
            predictions[name] = model.infer(requests, ablations=name == "challenge")
            durations[name] = perf_counter() - tick
            write_new(out / f"{name}-predictions.json", predictions[name])
            print(name, "actual inference rows", len(requests), "seconds", round(durations[name], 2), flush=True)
        write_new(out / "rq1-prediction-seal.json", {"files_sha256": file_pins(out)})
        for name, _, get_refs in populations:
            scores[name] = summary(predictions[name], get_refs())
        hard = {r["pair_id"] for r in controls if r["kind"] in {"relation", "parent"}}
        if len(hard) != 60:
            raise ValueError("frozen_semantic_hard_count_drift")
        scores["semantic_hard"] = summary({c: p for c, p in predictions["challenge"].items() if c in hard},
                                         {c: r for c, r in refs_from("challenge").items() if c in hard})
        previous = {}
        for name, _, get_refs in populations:
            if name == "natural_s0":
                continue
            archived = read(file_from(OLD_EVAL, OLD_EVAL_PIN, f"{name}-predictions.json"))
            prior_refs = get_refs()
            if archived.keys() != prior_refs.keys():
                raise ValueError("historical_prediction_reference_scope_drift")
            previous[name] = metrics_for(archived, prior_refs)
        old_preds = read(file_from(OLD_EVAL, OLD_EVAL_PIN, "challenge-predictions.json"))
        challenge_refs = refs_from("challenge")
        previous["source-gate-audit"] = audit(old_preds, challenge_refs)
        previous["semantic_hard"] = metrics_for({c: p for c, p in old_preds.items() if c in hard},
                                               {c: r for c, r in challenge_refs.items() if c in hard})
        rq2 = {"latest": rq2_replay(new, predictions["new_natural"], model, out / "rq2-new",
                                   NEW_REF, NEW_REF_PIN, NEW_GEN_PIN),
               "historical": rq2_replay(old, predictions["natural18"], model, out / "rq2-historical",
                                        OLD_REF, OLD_REF_PIN, OLD_GEN_PIN)}
    write_new(out / "retrospective-results.json", {"populations": scores, "computations_from_prior_predictions": previous,
              "rq2": rq2, "per_population_inference_seconds": durations, "model_load_seconds": model_load_seconds,
              "memory": memory.record, "deployment_lock_unchanged": sha(pinned(LOCK, LOCK_PIN))})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("development", "retrospective"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    args = parser.parse_args()
    if args.phase == "development":
        develop(private_folder(args.output), args.artifact, args.pin)
    else:
        retrospective(private_folder(args.output), args.artifact, args.pin)


if __name__ == "__main__":
    main()
