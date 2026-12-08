"""Freeze an approved engineering candidate, then infer once on exposed RQ1."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from subprocess import check_output
import sys
from time import perf_counter

from course_evidence_grounding_v2 import LOCK, LOCK_PIN, Model, design, model_digest
from course_final_rq1_experiment_v1 import EXPECTED
from course_prehomelab_evaluate_v1 import fixed_roster
from course_rq1_observation_development_v1 import V7
from course_semantic_bench_v1 import metrics_for
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_integrated_hybrid_verifier_v6 import adjudicate, plan
from egis_soc.course_integrated_hybrid_verifier_v7 import bind_observation, compact_attribute_input
from egis_soc.course_proof_compatibility_v3 import analyze as legacy_proof
from egis_soc.course_semantic_first_v1 import I, S, C, combined_label, nli_label
from egis_soc.operational_runtime import PRIVATE, ROOT, digest
from egis_soc.pds01.evidence_nli_compact_v1 import request_digest
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new


SCOPE = "APPROVED_PATH_C_EXPOSED_RETROSPECTIVE_NOT_GOLD"
PROPOSAL = ROOT / "docs/course-rq1-path-c-engineering-v1-proposal.md"
PROPOSAL_PIN = "b1f469480f3077ed94c5b87be5b4c185edbb4d971f9f7c701c0ca794c563afeb"
APPROVAL = ROOT / "experiments/course-rq1-path-c-v1-owner-approval.json"
AGGREGATE = ROOT / "experiments/course-rq1-observation-development-v1.json"
AGGREGATE_PIN = "f5b7975a2d20ec38f37cb58ca52db2cfaafb20a98ac2ee0ca5f56aaff005a73f"
BASE = PRIVATE / "development-experiments-v1"
DEVELOPMENT = BASE / "course-rq1-observation-development-v1-20261207-01"
HISTORICAL = BASE / "course-evidence-grounding-v2-20261207-01/replay-01"
HISTORY_PIN = "2149d2de0c0b4cad5c8f13be848e41a754deb9d36465d6b134aac80a667ea2b0"
MODEL_LOCK = ROOT / "experiments/phase4_v5_candidate_lock_20261203.json"
ARMS = ("v6-full", "v6-compact", V7)
STRONG, LEGACY, RULES, NLI, HYBRID = "strong-rules", "legacy-source-gate", "anchor-without-model", "V2", "V3"
COMPARATORS = (STRONG, LEGACY, RULES, NLI, "no-atomic-observation", "whole-nli-only", "no-global-dependency")


def get_approval():
    pinned(PROPOSAL, PROPOSAL_PIN)
    approval = read(APPROVAL)
    if (approval["disposition"], approval["proposal"], approval["proposal_sha256"], approval["scope"]) != (
        "OWNER_APPROVED_EXACT_DOCUMENT", PROPOSAL.relative_to(ROOT).as_posix(), PROPOSAL_PIN,
        "EXPOSED_ENGINEERING_SELECTION_AND_ONE_FROZEN_RQ1_RETROSPECTIVE",
    ) or any(approval[key] is not False for key in ("gate_a_waived", "confirmatory_h1_authorized",
                                                     "protected_evaluation_authorized",
                                                     "operational_promotion_authorized")):
        raise ValueError("approval_does_not_match_path_c")
    return sha(APPROVAL)


def checked_manifest(home, pin):
    files = read(pinned(home / "manifest.json", pin))["files_sha256"]
    for name, checksum in files.items():
        if Path(name).name != name:
            raise ValueError("receipt_member_not_local")
        pinned(home / name, checksum)
    return files


def correct(rows, refs, arm):
    return sum(row["arms"][arm] == refs[key]["label"] for key, row in rows.items())


def matched_label(row, local_name):
    receipt = row["score_receipts"]
    whole = combined_label(receipt["legacy"]["scores"], receipt["graph"]["scores"])
    local = receipt[local_name]
    vote = nli_label(local["scores"], minimum=.80, margin=.20) if local else None
    technical = whole is None or (local is not None and vote is None)
    return (vote if whole == I and vote in {S, C} else whole) or I, technical


def selection():
    aggregate = read(pinned(AGGREGATE, AGGREGATE_PIN))
    manifest_pin = aggregate["receipt_sha256"]["development_manifest"]
    files = checked_manifest(DEVELOPMENT, manifest_pin)
    design_record = read(DEVELOPMENT / "design.json")
    if (design_record["scope"] != "EXPOSED_DEVELOPMENT_NOT_GOLD_NO_SELECTION"
            or design_record["model_lock_sha256"] != model_digest()
            or design_record["deployment_lock_sha256"] != LOCK_PIN):
        raise ValueError("development_selection_evidence_drift")
    for name, checksum in design_record["code_sha256"].items():
        pinned(ROOT / name, checksum)
    rows, refs = (read(DEVELOPMENT / filename) for filename in ("predictions.json", "references.json"))
    cohorts = design_record["cohorts"]
    dev_ids = cohorts["development-168"]
    diag_ids = [key for name, ids in cohorts.items() if name != "development-168" for key in ids]
    if (len(diag_ids), len(dev_ids), len(set(diag_ids + dev_ids))) != (196, 168, 364):
        raise ValueError("selection_roster_drift")
    if set(rows) != set(refs) or set(rows) != set(diag_ids + dev_ids):
        raise ValueError("selection_rows_drift")
    for row in rows.values():
        for local in ("full_local", "compact_local"):
            label, technical = matched_label(row, local)
            row["arms"][f"matched-{local}"] = label
            row[f"technical-{local}"] = technical
        if row["arms"]["matched-compact_local"] != row["arms"]["matched-compact-ml"]:
            raise ValueError("selection_compact_control_drift")
    diag, dev = ({k: rows[k] for k in ids} for ids in (diag_ids, dev_ids))
    diag_metrics, dev_metrics = (metrics_for(data, refs) for data in (diag, dev))
    evaluations = {}
    for arm, exact, local, v6_reference in (
        ("v6-full", "exact-v6-rules", "full_local", "v6-full"),
        ("v6-compact", "exact-v6-rules", "compact_local", "v6-compact"),
        (V7, "exact-v7-rules", "compact_local", "v6-compact"),
    ):
        false_adds = lambda data, control: sum(
            row["arms"][arm] in {S, C} and row["arms"][arm] != refs[k]["label"]
            and row["arms"][arm] != row["arms"][control] for k, row in data.items()
        )
        gains = {control: correct(diag, refs, arm) - correct(diag, refs, control)
                 for control in (exact, f"matched-{local}")}
        checks = {
            "technical_scope_and_eligibility": not any(
                row[f"technical-{local}"] or row["eligibility_changed"] or row.get("scope_failure", False)
                for row in rows.values()),
            "no_added_false_s_c_vs_exact_rules": false_adds(rows, exact) == 0,
            "positive_net_vs_both_controls": all(gain > 0 for gain in gains.values()),
            "development_correctness_not_reduced": correct(dev, refs, arm) >= correct(dev, refs, v6_reference),
            "development_no_added_false_s_c": false_adds(dev, v6_reference) == 0,
        }
        evaluations[arm] = {"checks": checks, "diag_metrics": diag_metrics[arm],
                            "development_metrics": dev_metrics[arm], "diagnostic_net_gains": gains}

    def rank(arm):
        m = evaluations[arm]["diag_metrics"]
        return (-m["full_class_macro_f1"], m["false_support"]["numerator"],
                m["false_contradiction"]["numerator"], ARMS.index(arm))

    eligible = sorted((arm for arm in ARMS if all(evaluations[arm]["checks"].values())), key=rank)
    return {"selected": eligible[0] if eligible else None, "ranked_eligible": eligible,
            "evaluations": evaluations, "development_manifest_sha256": manifest_pin,
            "development_design_sha256": files["design.json"],
            "development_scope": "196 DIAGNOSTIC + 168 DEVELOPMENT, EXPOSED, NOT_GOLD, NOT INDEPENDENT"}


def source_pins():
    paths = set((ROOT / "src/egis_soc").rglob("*.py"))
    for module in tuple(sys.modules.values()):
        source = getattr(module, "__file__", None)
        if source:
            path = Path(source).resolve()
            if path.suffix == ".py" and path.is_relative_to(ROOT / "scripts"):
                paths.add(path)
    paths.add(ROOT / "configs/engineering-preview-structured-20261205.json")
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(paths)}


def verified_roster():
    roster, hard, _, _ = fixed_roster()
    counts = {name: len(requests) for name, requests, _ in roster}
    if counts != EXPECTED or len(roster) != 9 or sum(counts.values()) != 681 or len(hard) != 60:
        raise ValueError("historical_population_drift")
    return roster, hard


def request_pin(requests):
    return digest([(key, request_digest(req)) for key, req in requests.items()])


def label_refs(loader):
    return {key: {"label": row["label"]} for key, row in loader().items()}


def freeze(out):
    approval = get_approval()
    decision = selection()
    write_new(out / "selection.json", decision)
    if decision["selected"] is None:
        raise ValueError("no_eligible_engineering_arm")
    aggregate = read(pinned(AGGREGATE, AGGREGATE_PIN))
    model = read(pinned(MODEL_LOCK, model_digest()))["models"]["modernbert"]
    if {key: model[key] for key in aggregate["model"]} != aggregate["model"]:
        raise ValueError("model_checkpoint_drift")
    for name, pin in model["file_sha256"].items():
        pinned(Path(model["path"]) / name, pin)
    pinned(HISTORICAL / "manifest.json", HISTORY_PIN)
    roster, hard = verified_roster()
    populations = {}
    for name, requests, loader in roster:
        refs = label_refs(loader)
        if requests.keys() != refs.keys():
            raise ValueError(f"reference_identity_drift:{name}")
        populations[name] = {"count": len(requests), "requests_sha256": request_pin(requests),
                             "references_sha256": digest(refs),
                             "class_counts": dict(Counter(ref["label"] for ref in refs.values()))}
    write_new(out / "candidate.json", {
        "schema": "course-rq1-path-c-candidate-v1", "scope": SCOPE,
        "candidate": decision["selected"], "deployment_authorized": False, "independent": False,
        "approval_sha256": approval, "proposal_sha256": PROPOSAL_PIN, "selection_sha256": sha(out / "selection.json"),
        "git_head": check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
        "source_sha256": source_pins(), "model_lock_sha256": model_digest(),
        "model": {key: item for key, item in model.items() if key != "path"},
        "deployment_lock_sha256": sha(pinned(LOCK, LOCK_PIN)),
        "case_contract": "existing fixed_roster; cited incident/tenant evidence only, no retrieval expansion",
        "views": "typed relation + source graph + eligible same-record local; compact local for compact candidates",
        "policy": {"local_minimum": .80, "local_margin": .20, "global": "unchanged combined_label",
                   "batch_size": 6, "fit_or_calibration": False},
        "metric_source": "course_semantic_bench_v1.metrics_for; original 59-gate roster",
        "gate_matrix_source_sha256": aggregate["prior_input_pins"]["experiments/course-integrated-hybrid-final-results-v1.json"],
        "historical_baseline_manifest_sha256": HISTORY_PIN, "cohorts": populations,
        "semantic_hard_id_set_sha256": digest(sorted(hard)), "semantic_hard_count": len(hard),
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("Frozen", decision["selected"], "candidate SHA-256", sha(out / "candidate.json"), flush=True)


def validate_candidate(file, pin):
    candidate = read(pinned(file, pin))
    if (candidate["candidate"] not in ARMS or candidate["scope"] != SCOPE
            or candidate["proposal_sha256"] != PROPOSAL_PIN or candidate["approval_sha256"] != get_approval()
            or candidate["model_lock_sha256"] != model_digest() or candidate["deployment_lock_sha256"] != LOCK_PIN
            or candidate["historical_baseline_manifest_sha256"] != HISTORY_PIN):
        raise ValueError("candidate_lock_contract_drift")
    pinned(file.parent / "selection.json", candidate["selection_sha256"])
    pinned(LOCK, LOCK_PIN)
    for name, checksum in candidate["source_sha256"].items():
        pinned(ROOT / name, checksum)
    model = read(MODEL_LOCK)["models"]["modernbert"]
    for name, checksum in candidate["model"]["file_sha256"].items():
        pinned(Path(model["path"]) / name, checksum)
    return candidate


def infer(requests, model, arm, batch_size=6):
    grounded, legacy, graph, _ = design(requests)
    original = {key: plan(req) for key, req in requests.items()}
    plans = {key: bind_observation(req, original[key]) if arm == V7 else original[key]
             for key, req in requests.items()}
    views = {key: (view.local_input if arm == "v6-full" else compact_attribute_input(view))
             for key, view in plans.items()}
    local_inputs = tuple(dict.fromkeys(view for view in views.values() if view is not None))
    raw = list(model.scorer.scores((*legacy, *graph, *local_inputs), batch_size=batch_size))
    width = len(requests)
    local = dict(zip(local_inputs, raw[2 * width:], strict=True))
    rows = {}
    for index, (key, request) in enumerate(requests.items()):
        view = plans[key]
        left, right, span = raw[index], raw[width + index], local.get(views[key])
        scores = left["scores"], right["scores"], span["scores"] if span else None
        outcome = adjudicate(view, *scores)
        prior = adjudicate(original[key], *scores)
        direction = view.rules_verdict if view.rules_verdict != I else (
            outcome.local_vote if outcome.local_vote is not None and outcome.local_vote == view.local_direction else I)
        rows[key] = {
            "arms": {HYBRID: outcome.label, NLI: outcome.matched_ml or I, RULES: view.rules_verdict,
                     STRONG: grounded[key].rules_verdict, LEGACY: legacy_proof(request).legacy_direction or I,
                     "no-atomic-observation": prior.label, "whole-nli-only": combined_label(*scores[:2]) or I,
                     "no-global-dependency": direction},
            "reason": outcome.reason, "state": view.state, "technical_failure": outcome.technical_failure,
            "review_required": outcome.review_required, "scope_failure": False,
            "eligibility_changed": view.operational_fact_eligible != original[key].operational_fact_eligible,
            "evidence_ids": list(request.citation_ids),
            "witnesses": [w.evidence_id for atom in view.obligations for w in atom.witnesses],
            "obligation_reasons": [atom.reason for atom in view.obligations],
            "score_receipts": {"legacy": left, "graph": right, "local": span},
            "views_sha256": digest((legacy[index], graph[index], views[key])),
        }
    return rows, {"model_inputs": len(raw), "actual_forwards": sum(s["model_called"] for s in raw),
                  "over_budget": sum(s["over_budget_abstained"] for s in raw),
                  "max_pair_tokens": max(s["input_tokens"] for s in raw)}


def replay(out, candidate_file, pin):
    candidate = validate_candidate(candidate_file, pin)
    roster, hard = verified_roster()
    if digest(sorted(hard)) != candidate["semantic_hard_id_set_sha256"]:
        raise ValueError("subset_drift")
    for name, requests, _ in roster:
        if request_pin(requests) != candidate["cohorts"][name]["requests_sha256"]:
            raise ValueError(f"request_content_drift:{name}")
    write_new(out / "run-design.json", {"candidate_sha256": pin, "scope": SCOPE, "cohorts": EXPECTED,
                                        "references_in_inference": False})
    measurements = {}
    with MemoryProbe() as memory:
        start = perf_counter()
        model = Model()
        load_seconds = perf_counter() - start
        for name, requests, _ in roster:
            start = perf_counter()
            prediction, stats = infer(requests, model, candidate["candidate"])
            stats["wall_seconds"] = perf_counter() - start
            measurements[name] = stats
            write_new(out / f"{name}-predictions.json", prediction)
            print(name, len(prediction), "actual forwards", stats["actual_forwards"], flush=True)
    write_new(out / "runtime.json", {"cold_load_seconds": load_seconds, "memory": memory.record,
                                     "measurements": measurements})
    validate_candidate(candidate_file, pin)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "replay"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--pin")
    args = parser.parse_args()
    if args.stage == "freeze":
        freeze(private_folder(args.output))
    else:
        if args.candidate is None or args.pin is None:
            parser.error("replay requires --candidate and --pin")
        replay(private_folder(args.output), args.candidate, args.pin)
