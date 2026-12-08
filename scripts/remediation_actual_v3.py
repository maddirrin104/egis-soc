"""Run a versioned structured S0–S3 development candidate, never evaluation gold."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from dataclasses import replace
from pathlib import Path

from egis_soc.development.contract import VerifierInput
from egis_soc.development.fusion import FusionPolicy, SyntheticV3Verifier
from egis_soc.development_data import DevelopmentData
from egis_soc.development_retrieval import DevelopmentRetriever
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION, NLIPair
from egis_soc.integrity import canonical_bytes
from egis_soc.pds01.accepted_development import (
    ACCEPTANCE_SHA256, ACCEPTED_FILE_HASHES,
    load_accepted_development_events, select_accepted_evidence,
)
from egis_soc.pds01.development_runtime import (
    AcceptedDevelopmentRetriever, AcceptedVerifierInput,
)
from egis_soc.pds01.remediation_candidate_v3 import (
    FIELDS, VERSION as CANDIDATE_VERSION,
    CandidateVerbalizedV2, FieldProposition,
    StructuredOllamaBackend, parse_model_output, prompt_events,
)
from egis_soc.pds01.remediation_candidate_v3 import RemediatedFieldRules, Verifier as RemediatedVerifier, VERSION as REMEDIATION_VERSION
from egis_soc.pds01.remediation_candidate_v3 import natural_text
from egis_soc.summarization.generation import GenerationConfig, GenerationFailure
from egis_soc.w8_actual import LocalOnlyNLIBackend
from egis_soc.w6_profiling import _tree_rss


VERSION = "remediation-actual-development-3"
MODEL_NAME = "qwen3.5:4b-q4_K_M"
MODEL_DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"
FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/remediation_incidents_v3.json"
SOURCE_FILES = (
    "scripts/remediation_actual_v3.py",
    "src/egis_soc/pds01/structured_candidate.py",
    "src/egis_soc/pds01/remediation_candidate_v2.py",
    "src/egis_soc/pds01/remediation_candidate_v3.py",
    "src/egis_soc/pds01/development_runtime.py",
    "src/egis_soc/pds01/accepted_development.py",
    "src/egis_soc/development_v2.py",
    "src/egis_soc/development/fusion.py",
    "src/egis_soc/summarization/generation.py",
)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _write_new(path: Path, value: object) -> None:
    raw = canonical_bytes(value)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _synthetic_case(case: str) -> tuple[DevelopmentData, str]:
    fixture = json.loads(FIXTURE.read_bytes())
    if (fixture.get("version") != "remediation-answer-free-incidents-3"
            or fixture.get("classification") != "SYNTHETIC_TRAIN_NO_ANSWERS"):
        raise ValueError("invalid_answer_free_structured_fixture")
    matches = [item for item in fixture["cases"] if item["case"] == case]
    if len(matches) != 1:
        raise ValueError("unknown_structured_synthetic_case")
    item = matches[0]
    events = tuple({
        **row, "incident_id": item["incident_id"],
        "tenant_id": item["tenant_id"],
        "source_ref": "synthetic:" + row["evidence_id"],
    } for row in item["events"])
    return DevelopmentData(item["incident_id"], item["tenant_id"], "train",
                           "SYNTHETIC", "synthetic", None, events), item["query"]


def _input(data: DevelopmentData, proposition: FieldProposition, pair_id: str):
    ids = proposition.evidence_ids
    pair = NLIPair(pair_id, data.incident_id, data.tenant_id,
                   proposition.text, ids)
    if data.source_dataset == "PDS-01":
        return AcceptedVerifierInput.from_accepted_development(
            select_accepted_evidence(data, ids), pair, citation_ids=ids)
    subset = DevelopmentData(
        data.incident_id, data.tenant_id, data.partition, data.lineage_group,
        data.source_dataset, data.manifest_sha256,
        tuple(data.resolve(evidence_id, incident_id=data.incident_id,
                           tenant_id=data.tenant_id) for evidence_id in ids))
    return VerifierInput.from_synthetic_data(subset, pair, citation_ids=ids)


def _verify(data: DevelopmentData, proposition: FieldProposition,
            pair_id: str, backend: LocalOnlyNLIBackend,
            policy: FusionPolicy) -> dict:
    request = _input(data, proposition, pair_id)
    verifier = RemediatedVerifier(
        CandidateVerbalizedV2(backend, {pair_id: proposition}),
        rules=RemediatedFieldRules({pair_id: proposition}), policy=policy)
    started = time.perf_counter_ns()
    v0 = verifier.rules.evaluate(request)
    v2, v3 = verifier.compare(request)
    _, original = SyntheticV3Verifier(verifier.nli, policy=policy).compare(request)
    natural_request = replace(request, pair=replace(request.pair, claim=natural_text(proposition)))
    fallback = RemediatedVerifier(verifier.nli, rules=RemediatedFieldRules({}),
        policy=policy, certificates={pair_id: proposition}).predict(natural_request)
    return {
        "claim_id": pair_id, "claim_text": proposition.text,
        "field": proposition.field, "value": proposition.value,
        "host": proposition.host, "event_code": proposition.event_code,
        "time_utc": proposition.time_utc,
        "citation_ids": list(proposition.evidence_ids),
        "v0": v0.prediction, "v2": v2.prediction, "v3": v3.prediction,
        "original_v3_same_input": original.prediction,
        "original_v3_review": original.review_required,
        "certified_natural_fallback": fallback.prediction,
        "certified_natural_fallback_reason": fallback.decision_reason,
        "v3_reason": v3.decision_reason,
        "review_required": v3.review_required,
        "nli_truncated": v2.truncated,
        "nli_scores": {key: format(value, ".17g")
                       for key, value in v2.nli_scores.items()},
        "rule_trace": [{"rule_id": item.rule_id, "outcome": item.outcome,
                        "reason": item.reason} for item in v3.rule_trace],
        "latency_ns": time.perf_counter_ns() - started,
        "source_exact": v0.prediction == "supported",
        "action": ("keep" if v0.prediction == v3.prediction == "supported"
                   and not v3.review_required else
                   "remove" if v0.prediction == "contradicted" else "abstain"),
    }


def _operational_inventory(events: tuple[object, ...]) -> tuple[FieldProposition, ...]:
    """Source-only candidate facts; no reviewed fact or model output enters."""
    result = []
    for event in events:
        for field in sorted(FIELDS):
            value = event["event_data"].get(field)
            if (type(value) in (str, int) and 0 < len(str(value)) <= 160
                    and "\n" not in str(value) and "\r" not in str(value)):
                result.append(FieldProposition(
                    field, str(value), event["host"], event["event_id"],
                    None, (event["evidence_id"],)))
    return tuple(result)


def run(dataset_root: Path | None, source: str, case: str) -> dict:
    if (os.environ.get("HF_HUB_OFFLINE") != "1"
            or os.environ.get("TRANSFORMERS_OFFLINE") != "1"
            or not os.environ.get("HF_HUB_CACHE")):
        raise PermissionError("offline_local_models_required")
    if source == "synthetic":
        data, query = _synthetic_case(case)
    elif source == "pds01" and dataset_root is not None and case in ACCEPTED_FILE_HASHES:
        data = load_accepted_development_events(
            dataset_root / "reviewed-development-v1",
            dataset_root / "development-provisional-v1", case)
        query = "Image"  # Fixed without review facts or labels.
    else:
        raise ValueError("invalid_structured_development_source")
    scope = {"incident_id": data.incident_id, "tenant_id": data.tenant_id}
    started = time.perf_counter_ns()
    t = time.perf_counter_ns()
    retriever = (AcceptedDevelopmentRetriever(data) if source == "pds01"
                 else DevelopmentRetriever(data))
    hits = retriever.search(query, limit=3, **scope)
    retrieval_ns = time.perf_counter_ns() - t
    if not hits:
        raise ValueError("no_scoped_structured_evidence")
    retrieved = tuple(data.resolve(hit.evidence_id, **scope) for hit in hits)
    first = tuple(data.events[:3])
    config = GenerationConfig(
        MODEL_NAME, MODEL_DIGEST, num_ctx=4096, num_predict=768)
    generator = StructuredOllamaBackend()
    trace: dict[str, object] = {
        "version": VERSION, "candidate_version": REMEDIATION_VERSION,
        "status": "RUNNING", "source_kind": source, "case": case,
        "population": ("SYNTHETIC_TRAIN_NO_ANSWERS" if source == "synthetic"
                       else "AI_ASSISTED_SOLO_DEVELOPMENT_NOT_GOLD"),
        "incident_id": data.incident_id, "tenant_id": data.tenant_id,
        "retrieval_query": query, "retrieval_latency_ns": retrieval_ns,
        "retrieved_evidence_ids": [hit.evidence_id for hit in hits],
        "generation": {},
    }
    try:
        for mode, events in (("S0", first), ("S1", retrieved)):
            prompt = prompt_events(events)
            t = time.perf_counter_ns()
            reply = generator.generate_structured(prompt, config)
            trace["generation"][mode] = {
                "prompt": prompt, "raw_response": reply.response_text,
                "latency_ns": time.perf_counter_ns() - t,
                "prompt_tokens": reply.prompt_tokens,
                "output_tokens": reply.output_tokens,
                "done_reason": reply.done_reason,
            }
        raw = trace["generation"]["S1"]["raw_response"]
        propositions, uncertainties = parse_model_output(
            raw, tuple(hit.evidence_id for hit in hits))
        trace["uncertainties"] = list(uncertainties)
        trace["structured_claim_count"] = len(propositions)
        t = time.perf_counter_ns()
        backend = LocalOnlyNLIBackend()
        trace["cold_nli_load_ns"] = time.perf_counter_ns() - t
        policy = FusionPolicy()
        trace["policy_sha256"] = policy.sha256
        s2 = [_verify(data, proposition, f"{case}-C{index:03d}",
                      backend, policy)
              for index, proposition in enumerate(propositions, 1)]
        trace["s2_claims"] = s2
        kept = [row for row in s2 if row["action"] == "keep"]
        trace["s2_fork"] = {
            "incident_id": data.incident_id, "tenant_id": data.tenant_id,
            "retrieved_evidence_ids": trace["retrieved_evidence_ids"],
            "s1_response_sha256": _sha(raw.encode("utf-8")),
            "s2_kept_claim_ids": [row["claim_id"] for row in kept],
            "operational_inventory_status": "NOT_ACCESSED_S2",
        }
        fork_sha = _sha(canonical_bytes(trace["s2_fork"]))
        inventory = _operational_inventory(retrieved)
        covered = {(row["field"], row["value"], row["host"],
                    row["event_code"], tuple(row["citation_ids"]))
                   for row in kept}
        omissions = [item for item in inventory
                     if (item.field, item.value, item.host, item.event_code,
                         item.evidence_ids) not in covered]
        trace["operational_inventory"] = [
            {"field": item.field, "source_evidence_ids": list(item.evidence_ids),
             "criticality": "UNADJUDICATED", "observability": "SOURCE_EXACT_FIELD"}
            for item in inventory]
        trace["omission_candidate_count"] = len(omissions)
        repairs = []
        final = list(kept)
        for index, proposition in enumerate(omissions[:2], 1):
            checked = _verify(data, proposition, f"{case}-R{index:03d}",
                              backend, policy)
            checked["repair_round"] = index
            checked["result"] = ("reverified_supported"
                                 if checked["action"] == "keep"
                                 else "rejected_not_supported")
            repairs.append(checked)
            if checked["result"] == "reverified_supported":
                final.append(checked)
        trace["s3"] = {
            "s2_fork_sha256": fork_sha,
            "repair_actions": repairs,
            "final_claims": final,
            "max_rounds": 2,
            "cfr": None, "ucr": None, "csa": None,
            "metric_na_reason": "NO_INDEPENDENT_EMITTED_CLAIM_OR_FACT_JUDGMENTS",
        }
        trace["analyst_review_warnings"] = [
            "DEVELOPMENT_CANDIDATE_NOT_GOLD",
            "SOURCE_FIELD_EQUIVALENCE_DOES_NOT_PROVE_ATTACK_OUTCOME",
        ]
        trace["status"] = "PASS_EXECUTION_DEVELOPMENT_CANDIDATE"
    except Exception as exc:
        trace["status"] = "FAIL_REVIEW_REQUIRED"
        trace["failure_type"] = type(exc).__name__
        trace["failure_reason"] = str(exc) if isinstance(
            exc, GenerationFailure) and str(exc) in {
                "GENERATION_TRUNCATED", "GENERATION_TIMEOUT",
                "MODEL_NOT_AVAILABLE", "MODEL_DIGEST_CHANGED",
                "LOCAL_BACKEND_UNAVAILABLE"} else None
        trace["analyst_review_warnings"] = [
            "CANDIDATE_STAGE_FAILED_NO_PROMOTION"]
    trace["total_ns"] = time.perf_counter_ns() - started
    trace["observed_process_tree_rss_bytes"] = _tree_rss()
    trace["rss_note"] = "Point observation; separate Ollama service excluded"
    return trace


def create(dataset_root: Path | None, output: Path,
           source: str, case: str) -> dict:
    output = Path(output)
    workspace = Path(__file__).resolve().parents[1]
    expected_parent = (workspace / "experiments" if source == "synthetic"
                       else dataset_root / "development-experiments-v1"
                       if dataset_root is not None else None)
    if (expected_parent is None or output.exists() or output.is_symlink()
            or not output.parent.is_dir()
            or output.parent.resolve() != expected_parent.resolve()):
        raise ValueError("unsafe_or_existing_structured_output")
    output.mkdir()
    try:
        result = run(dataset_root, source, case)
    except Exception as exc:
        result = {"version": VERSION, "status": "FAIL_REVIEW_REQUIRED",
                  "failure_type": type(exc).__name__, "source_kind": source,
                  "case": case}
    _write_new(output / "result.json", result)
    claims = result.get("s2_claims", []) + result.get("s3", {}).get("repair_actions", [])
    _write_new(output / "review_packet.json", {
        "provenance": "DEVELOPMENT_MACHINE_VERDICTS_NOT_INDEPENDENT_JUDGMENTS",
        "claims": claims, "human_assessment": None,
    })
    lines = ["# Remediation development report", "", str(result["status"]), "",
             "NOT_GOLD. CFR/UCR/CSA: NA. Analyst review required before operational use.", ""]
    for row in result.get("s3", {}).get("final_claims", []):
        lines.append("- " + row["claim_text"] + " [" + ", ".join(row["citation_ids"]) + "]")
    if not result.get("s3", {}).get("final_claims"):
        lines.append("No retained claim; inspect the review packet.")
    with (output / "report.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")
    manifest = {
        "version": VERSION, "status": result["status"],
        "source_kind": source, "case": case,
        "fixture_sha256": _sha(FIXTURE.read_bytes()) if source == "synthetic" else None,
        "acceptance_sha256": ACCEPTANCE_SHA256 if source == "pds01" else None,
        "llm_model": MODEL_NAME, "llm_digest": MODEL_DIGEST,
        "nli_model": MODEL_ID, "nli_revision": MODEL_REVISION,
        "source_sha256": {name: _sha((workspace / name).read_bytes())
                          for name in SOURCE_FILES},
        "file_sha256": {name: _sha((output / name).read_bytes())
                        for name in ("result.json", "review_packet.json", "report.md")},
    }
    _write_new(output / "manifest.json", manifest)
    return manifest


def check(output: Path) -> dict:
    output = Path(output)
    raw = (output / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    workspace = Path(__file__).resolve().parents[1]
    if (raw != canonical_bytes(manifest)
            or manifest.get("version") != VERSION
            or manifest.get("source_sha256") != {
                name: _sha((workspace / name).read_bytes()) for name in SOURCE_FILES}
            or manifest.get("file_sha256") != {
                name: _sha((output / name).read_bytes())
                for name in ("result.json", "review_packet.json", "report.md")}
            or manifest.get("fixture_sha256") != (
                _sha(FIXTURE.read_bytes()) if manifest.get("source_kind") == "synthetic"
                else None)
            or {path.name for path in output.iterdir()} != {
                "manifest.json", "result.json", "review_packet.json", "report.md"}
            or any(path.is_symlink() for path in output.iterdir())):
        raise ValueError("structured_actual_archive_drift")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path)
    parser.add_argument("--source", choices=("synthetic", "pds01"))
    parser.add_argument("--case")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        manifest = check(args.output)
    else:
        if args.source is None or args.case is None:
            parser.error("--source and --case required for a new run")
        manifest = create(args.dataset_root, args.output, args.source, args.case)
    print(json.dumps({"status": manifest["status"], "case": manifest["case"],
                      "check": args.check}, sort_keys=True))
    return 0 if manifest["status"] == "PASS_EXECUTION_DEVELOPMENT_CANDIDATE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
