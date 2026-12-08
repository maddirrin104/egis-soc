"""Replay a saved private PDS-01 draft through the existing explicit-and splitter."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION, NLIPair
from egis_soc.integrity import canonical_bytes
from egis_soc.pds01.accepted_development import (
    ACCEPTANCE_SHA256, load_accepted_development_events,
    select_accepted_evidence,
)
from egis_soc.pds01.development_runtime import (
    AcceptedDevelopmentV2 as DevelopmentV2,
    AcceptedVerifierInput as VerifierInput,
)
from egis_soc.summarization.atomization import _sentence_spans
from egis_soc.w8_actual import LocalOnlyNLIBackend, _split_cited_sentence
from egis_soc.w6_profiling import _tree_rss


VERSION = "pds01-explicit-and-replay-2"
SOURCE_FILES = (
    "scripts/pds01_citation_replay.py",
    "src/egis_soc/w8_actual.py",
    "src/egis_soc/summarization/atomization.py",
    "src/egis_soc/pds01/accepted_development.py",
    "src/egis_soc/development/contract.py",
    "src/egis_soc/development/fusion.py",
    "src/egis_soc/development_v2.py",
    "src/egis_soc/pds01/development_runtime.py",
)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _write_new(path: Path, value: object) -> None:
    raw = canonical_bytes(value)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _source(archive: Path) -> tuple[dict, str]:
    manifest_raw = (archive / "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    result_raw = (archive / "result.json").read_bytes()
    result = json.loads(result_raw)
    if (manifest_raw != canonical_bytes(manifest)
            or manifest.get("status") != "PASS_EXECUTION_QUALITY_UNRESOLVED"
            or manifest.get("file_sha256") != {"result.json": _sha(result_raw)}
            or result.get("status") != manifest["status"]
            or result.get("group") != manifest.get("group")
            or result.get("population") != "AI_ASSISTED_SOLO_DEVELOPMENT_NOT_GOLD"):
        raise ValueError("source_actual_archive_invalid")
    return result, _sha(manifest_raw)


def run(root: Path, archive: Path) -> dict:
    if (os.environ.get("HF_HUB_OFFLINE") != "1"
            or os.environ.get("TRANSFORMERS_OFFLINE") != "1"):
        raise PermissionError("offline_nli_required")
    source, source_manifest_sha = _source(archive)
    if source.get("atomization_failure") != "CITATION_POSITION_UNRESOLVED":
        raise ValueError("source_does_not_need_citation_replay")
    group = source["group"]
    text = source["generation"]["S1"]["draft_text"]
    fixed_ids = tuple(source["retrieved_evidence_ids"])
    spans = _sentence_spans(text)
    if len(spans) != 1:
        raise ValueError("replay_requires_one_explicit_join_sentence")
    claims = _split_cited_sentence(text, *spans[0], fixed_ids,
                                   "PDS01-DEV-S1-REPLAY")
    if len(claims) < 2:
        raise ValueError("no_explicit_citation_clause_split")
    data = load_accepted_development_events(
        root / "reviewed-development-v1", root / "development-provisional-v1", group)
    t = time.perf_counter_ns()
    verifier = SyntheticV3Verifier(DevelopmentV2(LocalOnlyNLIBackend()))
    cold_ns = time.perf_counter_ns() - t
    rows = []
    for claim in claims:
        ids = tuple(claim.citation_ids)
        pair = NLIPair(claim.claim_id, data.incident_id, data.tenant_id,
                       claim.text, ids)
        request = VerifierInput.from_accepted_development(
            select_accepted_evidence(data, ids), pair, citation_ids=ids)
        t = time.perf_counter_ns()
        v0 = verifier.rules.evaluate(request)
        v2, v3 = verifier.compare(request)
        rows.append({
            "claim_id": claim.claim_id, "text": claim.text,
            "citation_ids": list(ids),
            "source_span": [claim.span_start, claim.span_end],
            "review_reasons": [*claim.review_reasons,
                               "EMITTED_CLAIM_SEMANTIC_REVIEW_PENDING"],
            "v0": v0.prediction, "v2": v2.prediction, "v3": v3.prediction,
            "v3_reason": v3.decision_reason,
            "nli_truncated": v2.truncated,
            "nli_scores": {name: format(value, ".17g")
                           for name, value in v2.nli_scores.items()},
            "latency_ns": time.perf_counter_ns() - t,
            "s2_action": "abstain",
        })
    return {
        "version": VERSION, "status": "PASS_REPLAY_REVIEW_PENDING",
        "population": "AI_ASSISTED_SOLO_DEVELOPMENT_NOT_GOLD",
        "source_manifest_sha256": source_manifest_sha,
        "source_draft_sha256": _sha(text.encode("utf-8")),
        "group": group, "incident_id": data.incident_id,
        "retrieved_evidence_ids": list(fixed_ids),
        "atomized_claims": rows, "s2_final_claims": [],
        "s3_repair_actions": [], "s3_final_claims": [],
        "reason": "NO_INDEPENDENT_SEMANTIC_REVIEW_OR_VERIFIED_REPAIR",
        "profiling": {"cold_nli_load_ns": cold_ns,
                      "observed_process_tree_rss_bytes": _tree_rss()},
    }


def create(root: Path, source: Path, output: Path) -> dict:
    root, output = Path(root), Path(output)
    if (not output.parent.is_dir()
            or output.parent.resolve() != (root / "development-experiments-v1").resolve()
            or output.exists() or output.is_symlink()):
        raise ValueError("unsafe_or_existing_replay_output")
    output.mkdir()
    try:
        result = run(root, source)
    except Exception as exc:
        result = {"version": VERSION, "status": "FAIL",
                  "failure_type": type(exc).__name__}
    _write_new(output / "result.json", result)
    workspace = Path(__file__).resolve().parents[1]
    manifest = {
        "version": VERSION, "status": result["status"],
        "source_archive_manifest_sha256": _sha((source / "manifest.json").read_bytes()),
        "acceptance_sha256": ACCEPTANCE_SHA256,
        "nli_model": MODEL_ID, "nli_revision": MODEL_REVISION,
        "source_sha256": {name: _sha((workspace / name).read_bytes())
                          for name in SOURCE_FILES},
        "file_sha256": {"result.json": _sha((output / "result.json").read_bytes())},
    }
    _write_new(output / "manifest.json", manifest)
    return manifest


def check(source: Path, output: Path) -> dict:
    manifest_raw = (output / "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    workspace = Path(__file__).resolve().parents[1]
    if (manifest_raw != canonical_bytes(manifest)
            or manifest.get("version") != VERSION
            or manifest.get("source_archive_manifest_sha256")
            != _sha((source / "manifest.json").read_bytes())
            or manifest.get("source_sha256") != {
                name: _sha((workspace / name).read_bytes()) for name in SOURCE_FILES}
            or manifest.get("file_sha256") != {
                "result.json": _sha((output / "result.json").read_bytes())}
            or {path.name for path in output.iterdir()} != {
                "manifest.json", "result.json"}
            or any(path.is_symlink() for path in output.iterdir())):
        raise ValueError("citation_replay_archive_drift")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        manifest = check(args.source, args.output)
    else:
        if args.root is None:
            parser.error("--root is required for a replay")
        manifest = create(args.root, args.source, args.output)
    print(json.dumps({"status": manifest["status"], "check": args.check},
                     sort_keys=True))
    return 0 if manifest["status"] == "PASS_REPLAY_REVIEW_PENDING" else 2


if __name__ == "__main__":
    raise SystemExit(main())
