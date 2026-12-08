"""Opt-in W8 synthetic model diagnostic; never a gold or confirmatory run."""

from __future__ import annotations

import json
import re
import shutil
import time
from dataclasses import replace
from pathlib import Path

from egis_soc.development.contract import RuleTrace, VerifierInput, VerifierOutput
from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.development.rules import SyntheticV0Rules
from egis_soc.development_v2 import (
    MODEL_ID, MODEL_REVISION, NLI_LABELS, DevelopmentV2, NLIPair,
    TransformersNLIBackend,
)
from egis_soc.integrity import canonical_bytes
from egis_soc.summarization.atomization import (
    AtomizationFailure, _one_claim, _sentence_spans, extract_generated_candidates,
)
from egis_soc.summarization.contract import SyntheticDraft, retrieve_synthetic_incident
from egis_soc.summarization.final_report import build_final_report
from egis_soc.summarization.generation import (
    GeneratedDraft, GenerationConfig, LocalDraftBackend, OllamaLocalBackend,
    generate_and_archive, verify_archive,
)
from egis_soc.summarization.omission import (
    build_operational_inventory, check_operational_omissions,
)
from egis_soc.summarization.s1 import CitationAudit, render_s1
from egis_soc.summarization.s2 import ReviewBatch, ReviewedCandidate, run_s2
from egis_soc.summarization.s3 import RepairAction, RepairPlan, RepairRound, run_s3
from egis_soc.w8_demo import FIXTURES, ROOT, _sha, _source, load_fixture as _load_w8_fixture


VERSION = "w8-02e-actual-model-natural-grounding-1"
ATOMIZATION_VERSION = "w8-02d-citation-aware-1"
NATURAL_GROUNDING_VERSION = "w8-synthetic-natural-logon-1"
_MARKER = re.compile(r"\[[^\[\]]+\]")
_CLEAR_JOIN = re.compile(r"\s+and\s+\S", re.IGNORECASE)
_TEMPORAL = re.compile(r"\b(?:after|before|subsequently|then|later|earlier)\b",
                       re.IGNORECASE)
_NATURAL_LOGON = re.compile(
    r"Record (?P<record>[A-Za-z0-9_.:-]+) shows a "
    r"(?P<outcome>successful|failed) logon by "
    r"(?P<actor>[A-Za-z0-9_.:-]+) on "
    r"(?P<host>[A-Za-z0-9_.:-]+) at "
    r"(?P<time>[0-9T:+.Z-]+)", re.ASCII)
ACTUAL_FIXTURES = {**FIXTURES,
                   "natural": ROOT / "tests/fixtures/w8_natural_train_v1.json"}


def load_fixture(case: str) -> tuple[dict, bytes]:
    """Keep W8 historical fixtures and admit one new answer-free train case."""
    if case != "natural":
        return _load_w8_fixture(case)
    path = ACTUAL_FIXTURES[case]
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing_synthetic_fixture")
    raw = path.read_bytes()
    fixture = json.loads(raw)
    if (type(fixture) is not dict or set(fixture) != {
            "version", "case", "bundle", "query", "events", "draft_text",
            "reviews", "repair"}
            or fixture["version"] != "w8-00-offline-demo-1"
            or fixture["case"] != "natural"
            or fixture["reviews"] != [] or fixture["repair"] != "none"
            or type(fixture["events"]) is not list or not fixture["events"]):
        raise ValueError("invalid_synthetic_fixture")
    return fixture, raw


class W8NaturalLogonRules(SyntheticV0Rules):
    """Map one complete, cited synthetic logon sentence to existing V0 fields.

    All six asserted fields stay in the claim. V0 checks the cited record and
    V2 still scores the original natural text on the same VerifierInput.
    Other wording remains unresolved under the existing V0 grammar.
    """

    def evaluate(self, request: VerifierInput) -> VerifierOutput:
        if not isinstance(request, VerifierInput):
            raise TypeError("verifier_input_required")
        match = _NATURAL_LOGON.fullmatch(request.pair.claim)
        if (match is None or len(request.citation_ids) != 1
                or not all(check.valid for check in request.citation_checks)):
            return super().evaluate(request)
        fields = match.groupdict()
        outcome = "success" if fields["outcome"] == "successful" else "failure"
        canonical = (f'record={fields["record"]}; event=logon; '
                     f'actor={fields["actor"]}; host={fields["host"]}; '
                     f'time={fields["time"]}; outcome={outcome}')
        mapped_pair = replace(request.pair, claim=canonical)
        mapped = VerifierInput.from_synthetic_data(
            request.data, mapped_pair, citation_ids=request.citation_ids)
        checked = super().evaluate(mapped)
        mapping_trace = RuleTrace(
            NATURAL_GROUNDING_VERSION + ":full_pattern", "pass",
            request.citation_ids, "COMPLETE_NATURAL_LOGON_PROPOSITION")
        return VerifierOutput(
            request=request, arm="V0", prediction=checked.prediction,
            review_required=checked.review_required,
            decision_reason=checked.decision_reason,
            rule_trace=(mapping_trace, *checked.rule_trace),
            citation_checks=request.citation_checks)


class LocalOnlyNLIBackend(TransformersNLIBackend):
    """Reuse W3 scoring with an explicit no-download checkpoint load."""

    def __init__(self) -> None:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_ID, revision=MODEL_REVISION, trust_remote_code=False,
            local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            MODEL_ID, revision=MODEL_REVISION, trust_remote_code=False,
            local_files_only=True)
        id2label = {int(key): value.casefold()
                    for key, value in self.model.config.id2label.items()}
        if tuple(id2label.get(index) for index in range(3)) != NLI_LABELS:
            raise ValueError("pinned_nli_label_mapping_changed")
        self.model.eval()


def _split_cited_sentence(text: str, start: int, end: int,
                          evidence_ids: tuple[str, ...], draft_id: str) -> tuple:
    """Split only clause-final citations joined by explicit `and`.

    Keep every claim as an exact source substring. Elliptical subjects and
    temporal links remain review warnings, never inferred content or support.
    """
    markers = tuple(_MARKER.finditer(text, start, end))
    groups: list[tuple[int, int]] = []
    for marker in markers:
        if groups and not text[groups[-1][1]:marker.start()].strip():
            groups[-1] = (groups[-1][0], marker.end())
        else:
            groups.append((marker.start(), marker.end()))
    if len(groups) < 2 or text[groups[-1][1]:end] not in {"", ".", "!", "?"}:
        raise AtomizationFailure("CITATION_POSITION_UNRESOLVED")
    claims = []
    claim_start = start
    for index, (_, marker_end) in enumerate(groups):
        if index + 1 < len(groups):
            gap = text[marker_end:groups[index + 1][0]]
            if _CLEAR_JOIN.match(gap) is None:
                raise AtomizationFailure("CITATION_POSITION_UNRESOLVED")
            claim_end = marker_end
        else:
            claim_end = end
        claim = _one_claim(text, claim_start, claim_end, evidence_ids, draft_id)
        reasons = [*claim.review_reasons, "INLINE_CITATION_CLAUSE_SPLIT_REVIEW"]
        if index:
            reasons.append("ELLIPTICAL_COORDINATION_REVIEW")
        if _TEMPORAL.search(claim.text):
            reasons.append("TEMPORAL_LINK_REVIEW")
        claims.append(replace(claim, review_reasons=tuple(dict.fromkeys(reasons))))
        if index + 1 < len(groups):
            claim_start = marker_end + len(gap) - len(gap.lstrip())
    return tuple(claims)


def extract_w8_candidates(context, generated: GeneratedDraft) -> tuple[SyntheticDraft, dict]:
    """Reuse W5 extraction; resolve only auditable inline `and` boundaries."""
    try:
        draft = extract_generated_candidates(context, generated).draft
        status = "W5_STRICT"
    except AtomizationFailure as error:
        if str(error) != "CITATION_POSITION_UNRESOLVED":
            raise
        claims = []
        for start, end in _sentence_spans(generated.text):
            try:
                claims.append(_one_claim(generated.text, start, end,
                                         context.evidence_ids, generated.draft_id))
            except AtomizationFailure as sentence_error:
                if str(sentence_error) != "CITATION_POSITION_UNRESOLVED":
                    raise
                claims.extend(_split_cited_sentence(
                    generated.text, start, end, context.evidence_ids,
                    generated.draft_id))
        draft = SyntheticDraft(
            generated.draft_id, generated.incident_id, generated.tenant_id,
            generated.text, generated.evidence_ids, tuple(claims),
            generator_id=f"{generated.model_name}@{generated.model_digest}",
            source_kind="SYNTHETIC_LOCAL_GENERATED_NOT_GOLD")
        status = "W8_INLINE_CLAUSE_SPLIT_REVIEW_REQUIRED"
    trace = {
        "version": ATOMIZATION_VERSION, "status": status,
        "source_draft_id": generated.draft_id,
        "source_response_sha256": generated.response_sha256,
        "claims": [{"claim_id": claim.claim_id,
                    "span": [claim.span_start, claim.span_end],
                    "source_text": claim.text,
                    "citation_ids": list(claim.citation_ids),
                    "citation_marker_spans": [list(span) for span in
                                              claim.citation_marker_spans],
                    "review_reasons": list(claim.review_reasons),
                    "ambiguity_status": "REVIEW_REQUIRED"}
                   for claim in draft.claims],
    }
    return draft, trace


def run_actual_case(case: str, generation_directory: Path, config: GenerationConfig,
                    *, generation_backend: LocalDraftBackend | None = None,
                    nli_backend=None,
                    replay_generation: Path | None = None) -> tuple[dict, dict]:
    """Run actual adapters by default; injected adapters are marked test doubles.

    Exact authored fixture reviews may authorize only an exact text/citation
    match. Every other generated claim stays semantically unreviewed. V2/V3
    diagnostic predictions still run on all in-scope claims, without promotion.
    """
    if not isinstance(config, GenerationConfig):
        raise ValueError("actual_generation_config_required")
    if replay_generation is not None and generation_backend is not None:
        raise ValueError("replay_cannot_use_generation_backend")
    fixture, fixture_raw = load_fixture(case)
    started = time.perf_counter_ns()
    timings = {}
    t = time.perf_counter_ns()
    if nli_backend is None:
        try:
            nli_backend = LocalOnlyNLIBackend()
        except ValueError as error:
            if str(error) == "pinned_nli_label_mapping_changed":
                raise RuntimeError("PINNED_NLI_LABEL_MISMATCH") from error
            raise RuntimeError("PINNED_NLI_UNAVAILABLE_OR_MISMATCH") from error
        except (OSError, ImportError, RuntimeError) as error:
            raise RuntimeError("PINNED_NLI_UNAVAILABLE_OR_MISMATCH") from error
    verifier = SyntheticV3Verifier(
        DevelopmentV2(nli_backend), rules=W8NaturalLogonRules())
    timings["nli_model_load_ns"] = time.perf_counter_ns() - t
    t = time.perf_counter_ns()
    bundle, events = _source(fixture)
    context = retrieve_synthetic_incident(bundle, events, query=fixture["query"])
    if set(context.evidence_ids) != set(bundle.evidence_ids):
        raise ValueError("incomplete_demo_retrieval")
    timings["retrieval_ns"] = time.perf_counter_ns() - t
    t = time.perf_counter_ns()
    if replay_generation is not None:
        source = Path(replay_generation)
        original = verify_archive(context, config, source)
        shutil.copytree(source, generation_directory)
        generated = verify_archive(context, config, generation_directory)
        if generated != original:
            raise ValueError("replayed_generation_drift")
        timings["generation_replay_ns"] = time.perf_counter_ns() - t
    else:
        backend = generation_backend if generation_backend is not None else OllamaLocalBackend()
        generated = generate_and_archive(context, config, backend, generation_directory)
        timings["generation_ns"] = time.perf_counter_ns() - t
    response = json.loads((generation_directory / "response.json").read_bytes())
    t = time.perf_counter_ns()
    draft, atomization = extract_w8_candidates(context, generated)
    fixed_ids = set(context.evidence_ids)
    # W5 S2 refuses foreign citation IDs. Stop instead of silently editing text.
    if any(not set(claim.citation_ids) <= fixed_ids for claim in draft.claims):
        raise ValueError("generated_cross_incident_or_unknown_citation")
    authored = {(item["text"], tuple(item["citation_ids"])): item
                for item in fixture["reviews"]}
    audits = []
    reviews = []
    matched_ids = set()
    grounded_ids = set()
    for claim in draft.claims:
        source = (authored.get((claim.text, claim.citation_ids))
                  if "INLINE_CITATION_CLAUSE_SPLIT_REVIEW" not in claim.review_reasons
                  else None)
        matched = source is not None
        if matched:
            matched_ids.add(claim.claim_id)
        grounded = False
        if not matched and claim.review_reasons == ("AUTO_SEGMENTATION_UNVERIFIED",):
            pair = NLIPair(claim.claim_id, bundle.incident_id, bundle.tenant_id,
                           claim.text, context.evidence_ids)
            request = VerifierInput.from_synthetic_data(
                context.data, pair, citation_ids=claim.citation_ids)
            rule = verifier.rules.evaluate(request)
            grounded = (rule.prediction in {"supported", "contradicted"}
                        and not rule.review_required
                        and any(hit.rule_id == NATURAL_GROUNDING_VERSION + ":full_pattern"
                                for hit in rule.rule_trace))
            if grounded:
                grounded_ids.add(claim.claim_id)
        relevance = (tuple("relevant" for _ in claim.citation_ids) if matched or grounded
                     else tuple("not_assessed" for _ in claim.citation_ids))
        support = (source["cited_set_support"] if matched else
                   rule.prediction if grounded else "not_assessed")
        rationale = (source["rationale"] if matched else
                     "Synthetic closed grammar: all six logon fields checked against one cited source record"
                     if grounded else "Model claim requires independent semantic review")
        reviewer_id = ("authored-synthetic-demo-review" if matched else
                       "w8-synthetic-deterministic-field-check" if grounded else
                       "w8-diagnostic-unreviewed")
        reviews.append(ReviewedCandidate(
            claim.claim_id, claim.text, reviewer_id, rationale,
            "atomic_factual" if matched or grounded else "requires_review",
            relevance, support))
        if (matched or grounded) and claim.citation_ids:
            audits.append(CitationAudit(claim.claim_id, reviewer_id,
                                        rationale, relevance, support))
    s1 = render_s1(context, draft, citation_audits=tuple(audits))
    review = ReviewBatch(draft.sha256, _sha(canonical_bytes(s1.to_record())),
                         tuple(reviews))
    timings["atomization_and_review_binding_ns"] = time.perf_counter_ns() - t
    t = time.perf_counter_ns()
    diagnostics = []
    for claim in draft.claims:
        pair = NLIPair(claim.claim_id, bundle.incident_id, bundle.tenant_id,
                       claim.text, context.evidence_ids)
        request = VerifierInput.from_synthetic_data(
            context.data, pair, citation_ids=claim.citation_ids)
        rule = verifier.rules.evaluate(request)
        nli, hybrid = verifier.compare(request)
        diagnostics.append({
            "claim_id": claim.claim_id, "text": claim.text,
            "citation_ids": list(claim.citation_ids),
            "authored_review_match": claim.claim_id in matched_ids,
            "deterministic_grounding": claim.claim_id in grounded_ids,
            "rule_only": rule.prediction, "nli_only": nli.prediction,
            "hybrid": hybrid.prediction, "review_required": hybrid.review_required,
            "decision_reason": hybrid.decision_reason,
            "rule_trace": [{"rule_id": hit.rule_id, "outcome": hit.outcome,
                            "reason": hit.reason, "evidence_ids": list(hit.evidence_ids)}
                           for hit in hybrid.rule_trace],
            "nli_scores_decimal": {key: format(value, ".17g")
                                   for key, value in (nli.nli_scores or {}).items()},
            "nli_model_id": nli.model_id, "nli_model_revision": nli.model_revision,
            "truncated": nli.truncated,
        })
    timings["nli_and_hybrid_diagnostic_ns"] = time.perf_counter_ns() - t
    t = time.perf_counter_ns()
    s2 = run_s2(context, draft, s1, review, verifier)
    timings["s2_ns"] = time.perf_counter_ns() - t
    t = time.perf_counter_ns()
    inventory_before = build_operational_inventory(context)
    fork = canonical_bytes({
        "incident_id": bundle.incident_id, "tenant_id": bundle.tenant_id,
        "retrieval_sha256": inventory_before["retrieval_sha256"],
        "s2_report_sha256": _sha(canonical_bytes(s2)),
        "operational_inventory_status": "NOT_ACCESSED_S2",
    })
    inventory, omission = check_operational_omissions(context, s2, fork)
    timings["omission_ns"] = time.perf_counter_ns() - t
    t = time.perf_counter_ns()
    rounds = ()
    if fixture["repair"] == "add_first_unmentioned":
        candidates = [item for item in inventory["facts"]
                      if item["observability"] == "observable" and
                      any(finding["fact_id"] == item["fact_id"] and
                          finding["outcome"] == "candidate_unmentioned"
                          for finding in omission["findings"])]
        if candidates:
            fact = candidates[0]
            action = RepairAction(
                "add", None, fact["fact_id"], fact["statement"],
                tuple(fact["evidence_ids"]), "authored-synthetic-demo-review",
                "Explicit synthetic source-record add proposal",
                tuple("relevant" for _ in fact["evidence_ids"]), "supported")
            rounds = (RepairRound((action,)),)
    plan = RepairPlan(_sha(fork), _sha(canonical_bytes(omission)),
                      "authored-synthetic-demo-review",
                      "Fixed synthetic development proposal", rounds)
    s3 = run_s3(context, s2, fork, inventory, omission, plan,
                verifier if rounds else None)
    report = build_final_report(s1, review, s2, s3, inventory, omission, fork)
    timings["repair_and_report_ns"] = time.perf_counter_ns() - t
    timings["total_ns"] = time.perf_counter_ns() - started
    execution = ("ACTUAL_LOCAL_MODELS" if generation_backend is None and
                 type(nli_backend) is LocalOnlyNLIBackend else "INJECTED_TEST_BACKENDS")
    report["w8_demo"] = {
        "version": VERSION, "case": case, "mode": execution,
        "draft_adapter": ("VERIFIED_GENERATION_ARCHIVE_REPLAY" if replay_generation
                          is not None else "OLLAMA_LOCAL_GENERATION" if
                          generation_backend is None else "INJECTED_GENERATION_BACKEND"),
        "nli_adapter": "PINNED_PRETRAINED_NLI" if type(nli_backend) is LocalOnlyNLIBackend
        else "INJECTED_NLI_BACKEND",
        "model_trace_id_note": "Actual model execution is a synthetic development diagnostic",
        "natural_grounding_version": NATURAL_GROUNDING_VERSION,
        "model_name": config.model_name, "model_digest": config.model_digest,
        "prompt_version": config.prompt_version, "decoding": config.record,
        "prompt_tokens": response["prompt_tokens"],
        "output_tokens": response["output_tokens"],
        "done_reason": response["done_reason"],
        "source_generation_response_sha256": generated.response_sha256,
        "source_generation_manifest_sha256": _sha(
            (generation_directory / "manifest.json").read_bytes()),
        "nli_model_id": MODEL_ID, "nli_model_revision": MODEL_REVISION,
        "fixture_sha256": _sha(fixture_raw),
        "source_evidence_sha256": {event.evidence_id: event.provenance.sha256
                                   for event in events},
        "research_status": "NOT_RUN", "analyst_review_status": "PENDING_AUTHENTICATED_REVIEW",
        "splunk_status": "OFFLINE_SYNTHETIC_EXPORT_ONLY",
    }
    if not report["final_claims"]:
        report["warnings"].append("ACTUAL_MODEL_NO_PROMOTED_CLAIMS")
    return report, {"diagnostics": diagnostics, "atomization": atomization,
                    "timings_ns": timings,
                    "execution": execution, "generated_claims": len(draft.claims),
                    "verified_claims": len(diagnostics),
                    "authored_review_matches": sum(item["authored_review_match"]
                                                   for item in diagnostics),
                    "deterministic_groundings": len(grounded_ids)}
