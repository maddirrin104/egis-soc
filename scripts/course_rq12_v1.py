"""Same-evidence RQ1 and matched repair replay on course-development SOCBED.

This is a source-authored diagnostic, not an untouched or natural-draft test.
Ground truth is sealed separately from requests; RQ2 uses a separate,
source-first coverage proxy that the repair path does not consume.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from dataclasses import dataclass, replace
import json
from pathlib import Path
import re
from time import perf_counter, perf_counter_ns

from course_socbed_v1 import DATASET, LINEAGE, PROVENANCE, ROLE, digest, pinned, read, sha, write_jsonl
from egis_soc.development.contract import OrderedEvidence, VerifierInput, _snapshot
from egis_soc.development_data import DevelopmentData
from egis_soc.development_retrieval import DevelopmentRetriever, _passage
from egis_soc.development_v2 import DevelopmentV2, LABEL_MAP, MODEL_ID, MODEL_REVISION, NLIPair, NLI_LABELS, _probabilities
from egis_soc.offline_v6 import V6Config
from egis_soc.pds01.d03_review_runtime import BASE_CONFIG, LEXICAL, ReviewVerifier, pinned_estimator
from egis_soc.pds01.development_candidate_v6 import structured_representation
from egis_soc.pds01.remediation_candidate_v3 import RemediatedFieldRules, Verifier
from egis_soc.pds01.semantic_verifier_v1 import representation
from egis_soc.schemas import EvidenceEvent, IncidentBundle
from egis_soc.w8_actual import LocalOnlyNLIBackend
from fasttrack_verifier import text_input
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from v6_r1_reliability import metrics

QUERY = "process parent image loaded network protocol priority logon initiated"
FIELDS = ("Image", "ParentImage", "ImageLoaded", "Protocol", "Initiated", "LogonType",
          "Priority", "SignatureId", "SignatureRevision")
VALUE = re.compile(r"[A-Za-z0-9_ .-]{1,84}")
CLAIM = re.compile(
    r'The cited record on (?P<host>[A-Z0-9-]+) at (?P<time>\S+) '
    r'with event code (?P<code>\d+) recorded (?P<field>[A-Za-z]+) as "(?P<value>[^"\r\n]+)"\.'
)
REPLACEMENTS = {"Protocol": ("tcp", "udp"), "Initiated": ("true", "false"),
                "LogonType": ("2", "3"), "Priority": ("1", "2", "3"),
                "SignatureRevision": ("1", "2"), "SignatureId": ("100001", "100002")}
MODE = "COURSE_DEVELOPMENT_SELECTION_NOT_GOLD_NO_UNTOUCHED_TEST"


def jsonl(path):
    with path.open("rb") as stream:
        return [json.loads(row) for row in stream]


def load_cases(directory, pin):
    manifest = read(pinned(directory / "incident-expansion-manifest.json", pin))
    roster = read(pinned(directory / "dataset-split-manifest.json",
                         manifest["files_sha256"]["dataset-split-manifest.json"]))
    cases = {}
    for row in jsonl(pinned(directory / "admitted-incidents.jsonl",
                            manifest["files_sha256"]["admitted-incidents.jsonl"])):
        if (row["admission_status"], row["dataset_role"], row["lineage_component_id"]) != (
                "ADMITTED", ROLE, LINEAGE):
            raise ValueError("course admission/role not established")
        bundle = IncidentBundle.model_validate(row["bundle"])
        if bundle.source_dataset != DATASET or row["evidence_snapshot_sha256"] != digest(row["evidence_members"]):
            raise ValueError("course snapshot mismatch")
        events = []
        for item in row["evidence_members"]:
            event = EvidenceEvent.model_validate(item["canonical"])
            bundle.check_scope(event)
            events.append(_snapshot({
                "evidence_id": event.evidence_id, "tenant_id": event.tenant_id,
                "incident_id": event.incident_id, **event.model_dump()["normalized_fields"],
                "source_ref": event.provenance.raw_message_ref, "raw_sha256": event.provenance.sha256,
                "timestamp_utc": event.provenance.timestamp_utc.isoformat(),
            }))
        if (tuple(event["evidence_id"] for event in events) != bundle.evidence_ids
                or bundle.incident_id in cases):
            raise ValueError("course roster mismatch or duplicate")
        cases[bundle.incident_id] = (row["run_id"], DevelopmentData(
            bundle.incident_id, bundle.tenant_id, ROLE, LINEAGE, DATASET, pin, tuple(events)))
    if list(cases) != roster["validation"][LINEAGE]:
        raise ValueError("course split differs from admitted roster")
    return cases


class CourseRetriever(DevelopmentRetriever):
    def __init__(self, data):
        if (data.source_dataset, data.partition, data.lineage_group) != (DATASET, ROLE, LINEAGE):
            raise PermissionError("course retrieval profile required")
        if (not data.manifest_sha256 or not data.events or
                len({event["evidence_id"] for event in data.events}) != len(data.events)):
            raise ValueError("course retrieval source is absent or duplicated")
        if any((event["incident_id"], event["tenant_id"]) != (data.incident_id, data.tenant_id)
               or not re.fullmatch(r"[0-9a-f]{64}", event["raw_sha256"])
               or not event["source_ref"] or set(event["event_data"]) - set(FIELDS)
               for event in data.events):
            raise PermissionError("course evidence binding failed")
        self._data = data


@dataclass(frozen=True)
class CourseRequest(VerifierInput):
    def __post_init__(self):
        CourseRetriever(self.data)
        ids = self.pair.evidence_ids
        if (type(ids) is not tuple or not ids or len(set(ids)) != len(ids)
                or self.citation_ids != ids or not self.pair.claim.strip()
                or self.pair.gold_status != "NOT_GOLD" or
                (self.pair.incident_id, self.pair.tenant_id) != (self.data.incident_id, self.data.tenant_id)):
            raise ValueError("course pair scope failed")
        snapshot = replace(self.data, events=tuple(_snapshot(event) for event in self.data.events))
        object.__setattr__(self, "data", snapshot)
        events = tuple(snapshot.resolve(i, incident_id=snapshot.incident_id, tenant_id=snapshot.tenant_id)
                       for i in ids)
        ordered = tuple(OrderedEvidence(event["evidence_id"], _passage(event), snapshot.incident_id,
                                        snapshot.tenant_id) for event in events)
        if self.evidence and self.evidence != ordered:
            raise PermissionError("course passed a forged evidence passage")
        object.__setattr__(self, "evidence", ordered)


class CourseNLI(DevelopmentV2):
    """Unchanged released passage, argmax and backend, with the course scope gate."""
    def predict(self, data, pair):
        request = CourseRequest(data, pair, (), pair.evidence_ids)
        logits, truncated = self.backend.score("\n---\n".join(item.text for item in request.evidence), pair.claim)
        index = max(range(3), key=logits.__getitem__)
        return {"prediction": LABEL_MAP[NLI_LABELS[index]], "scores": _probabilities(logits),
                "reason": "PINNED_NLI_ARGMAX", "truncated": truncated,
                "model_id": MODEL_ID, "model_revision": MODEL_REVISION}


def event_at(data, evidence_id):
    return data.resolve(evidence_id, incident_id=data.incident_id, tenant_id=data.tenant_id)


def claim_text(event, field, value):
    if field not in FIELDS or not VALUE.fullmatch(value):
        raise ValueError("unsupported course field syntax")
    return (f'The cited record on {event["host"]} at {event["timestamp_utc"]} '
            f'with event code {event["event_id"]} recorded {field} as "{value}".')


def claim_row(data, event, field, value, role):
    claim = claim_text(event, field, value)
    evidence_id = event["evidence_id"]
    return {"pair_id": "COURSE-CLAIM-" + digest([data.incident_id, evidence_id, claim, role])[:24],
            "incident_id": data.incident_id, "claim": claim, "citation_ids": [evidence_id],
            "evidence_sha256": event["raw_sha256"], "role": role}


def make_request(data, row):
    ids = tuple(row["citation_ids"])
    if row["incident_id"] != data.incident_id or event_at(data, ids[0])["raw_sha256"] != row["evidence_sha256"]:
        raise PermissionError("course input evidence pin mismatch")
    return CourseRequest(data, NLIPair(row["pair_id"], data.incident_id, data.tenant_id,
                                     row["claim"], ids), (), ids)


def connection_typed_check(request, *, entity=True, time=True, typed=True, abstain=True, fallback="insufficient"):
    """Bound field proof for a finite grammar only; never infer unrecorded facts."""
    match = CLAIM.fullmatch(request.pair.claim)
    if not match or len(request.pair.evidence_ids) != 1 or match["field"] not in FIELDS:
        return ("insufficient" if abstain else fallback), "UNPARSED_OR_AMBIGUOUS_CLAIM"
    row = event_at(request.data, request.pair.evidence_ids[0])
    if (int(match["code"]) != row["event_id"] or (entity and match["host"] != row["host"])
            or (time and match["time"] != row["timestamp_utc"])):
        return ("insufficient" if abstain else fallback), "CITED_RECORD_NOT_BOUND"
    actual = row["event_data"].get(match["field"])
    if not typed or actual is None:
        return ("insufficient" if abstain else fallback), "FIELD_NOT_ESTABLISHED"
    if actual.casefold() == match["value"].casefold():
        return "supported", "EXACT_BOUND_FIELD"
    return "contradicted", "OPPOSITE_VALUE_IN_SAME_BOUND_FIELD"


def validation_population(cases):
    for group, (run, data) in enumerate(cases.values()):
        events = sorted(data.events, key=lambda event: event["evidence_id"])
        support = next((e for e in events if e["event_data"]), None)
        if support is None:
            continue
        fields = [field for field in FIELDS if field in support["event_data"]]
        field = fields[group % len(fields)]
        real = support["event_data"][field]
        alternate = next(v for v in REPLACEMENTS.get(field, ("services.exe", "winlogon.exe"))
                         if v.casefold() != real.casefold())
        absent = next(field for field in FIELDS if field not in support["event_data"])
        triplet = [
            (field, real, "supported", "Exact value carried by the cited source record."),
            (field, alternate, "contradicted", "A different explicit value on the same bound field."),
            (absent, "tcp" if absent == "Protocol" else "services.exe", "insufficient",
             "The cited record has no such field; no direct refutation."),
        ]
        for key, value, label, rationale in triplet:
            row = claim_row(data, support, key, value, "RQA_AUTHORED_CONTROLLED")
            yield row, {"pair_id": row["pair_id"], "incident_id": data.incident_id, "run": run,
                        "reference_label": label, "reference_provenance": PROVENANCE,
                        "confidence": "DIRECT_BOUND_FIELD", "annotation_rationale": rationale,
                        "field": key, "citation_ids": row["citation_ids"]}
        # Wrong scope qualifiers change the identity of the mentioned record, not a field value.
        for key, value, why in (("host", "LABHOST-UNSEEN", "host"), ("timestamp_utc", "2000-01-01T00:00:00+00:00", "time")):
            changed = {**support, key: value}
            row = claim_row(data, changed, field, real, "RQA_AUTHORED_BINDING")
            yield row, {"pair_id": row["pair_id"], "incident_id": data.incident_id, "run": run,
                        "reference_label": "insufficient", "reference_provenance": PROVENANCE,
                        "confidence": "UNBOUND_LOCATOR", "annotation_rationale": f"No observed {why} binds the assertion to its citation.",
                        "field": field, "citation_ids": row["citation_ids"]}


def key_for(event, field):
    return event["evidence_id"], field, event["event_data"][field].casefold()


def reference_facts(cases):
    # Source-first: represent up to four distinct observed event categories in
    # source time order. The repair planner is not given this roster.
    for run, data in cases.values():
        categories = set()
        for event in sorted(data.events, key=lambda e: (e["timestamp_utc"], e["evidence_id"])):
            field = next((k for k in ("ImageLoaded", "ParentImage", "Image", "Priority", "Initiated",
                                      "Protocol", "LogonType") if k in event["event_data"]), None)
            category = event["provider"], event["event_id"]
            if field is None or category in categories:
                continue
            categories.add(category)
            key = key_for(event, field)
            yield {"fact_id": "COURSE-FACT-" + digest(key)[:24], "incident_id": data.incident_id,
                   "run": run, "claim": claim_text(event, field, event["event_data"][field]),
                   "key": key, "required_attributes": ["exact record", field, "recorded value"],
                   "supporting_evidence_ids": [event["evidence_id"]], "observability": "OBSERVABLE",
                   "criticality": "COURSE_SOURCE_COVERAGE_PROXY_NOT_ADJUDICATED",
                   "reference_provenance": PROVENANCE,
                   "annotation_rationale": "Earliest eligible observation for this distinct source event category."}
            if len(categories) >= 4:
                break


def prepare(directory, pin, out):
    cases = load_cases(directory, pin)
    inputs, references = map(list, zip(*validation_population(cases), strict=True))
    facts = list(reference_facts(cases))
    write_jsonl(out / "rq1-inputs.jsonl", inputs)
    write_jsonl(out / "validation-pairs.jsonl", references)
    write_jsonl(out / "evaluation-pairs.jsonl", [])
    write_jsonl(out / "critical-facts.jsonl", facts)
    # Every roster uses a predeclared fixed budget, not score-based filtering.
    replay_ids = [i for i, (run, _) in cases.items() if run.endswith(("/02", "/04", "/06"))]
    write_new(out / "rq1-evaluation-manifest.json", {
        "mode": MODE, "dataset_sha256": pin, "runner_sha256": sha(Path(__file__)),
        "incidents": len(cases), "pairs": len(inputs), "role": ROLE, "heldout_test_pairs": 0,
        "primary": "released V2/V3 decision logic adapted to versioned course scope; one shared NLI forward",
        "inputs_sha256": sha(out / "rq1-inputs.jsonl"),
        "reference_sha256": sha(out / "validation-pairs.jsonl"),
        "classes": Counter(row["reference_label"] for row in references),
    })
    write_new(out / "rq2-evaluation-manifest.json", {
        "mode": MODE, "incident_ids": replay_ids, "facts_sha256": sha(out / "critical-facts.jsonl"),
        "S0": "first 2 fieldable records, deterministic source-draft proxy, NOT Qwen",
        "S1": "BM25 first 2 distinct fieldable records, same source-draft proxy",
        "S2": "S1 plus exact record proof and actual pretrained verifier recheck",
        "S3": "unchanged S2 then up to 2 supplemental field checks, same verifier and whole scoped bundle",
        "Qwen_calls": 0, "independent_lineage_components": 0,
    })
    write_new(out / "freeze.json", {"files_sha256": file_pins(out)})
    print(f"Frozen protocol: {len(inputs)} authored RQ1 pairs; {len(replay_ids)} RQ2 replay incidents", flush=True)


def prediction(label, review, reason, start, *, truncated=False, abstained=False):
    return {"prediction": label, "review_required": review, "abstained": abstained,
            "reason": reason, "truncated": truncated, "latency_ns": perf_counter_ns() - start}


def score_row(row, data, comparison, modern, lexical, new_head, new_lexical):
    request = make_request(data, row)
    start = perf_counter_ns()
    v2, v3 = comparison.compare(request)
    if dict(v2.nli_scores) != dict(v3.nli_scores):
        raise ValueError("primary compare did not share NLI scores")
    arms = {}
    for name, result in (("V2", v2), ("V3", v3)):
        arms[name] = prediction(result.prediction, result.review_required, result.decision_reason,
                                start, truncated=result.truncated,
                                abstained=result.prediction == "insufficient" and result.review_required)
    compact = representation(request, "compact")
    structured = structured_representation(request)
    for name, head in (("D03-TFIDF-LR", lexical), ("Expanded-TFIDF-LR", new_lexical)):
        start = perf_counter_ns()
        label = str(head.predict([text_input({"claim": row["claim"], "premise": compact.premise})])[0])
        arms[name] = prediction(label, True, "LEXICAL_UNCALIBRATED", start)
    start = perf_counter_ns()
    typed, reason = connection_typed_check(request)
    arms["Typed-rules"] = prediction(typed, True, reason, start, abstained=typed == "insufficient")
    start = perf_counter_ns()
    semantic = modern.backend.predict(request, structured)
    arms["Structured-NLI"] = prediction(semantic.verdict, True, semantic.reason, start,
                                        abstained=semantic.abstained)
    trace = modern.fuse(request, structured, semantic, "r2")
    arms["Structured-R2"] = prediction(trace.prediction, True, trace.disposition, start,
                                       abstained=trace.disposition == "ABSTAINED")
    start = perf_counter_ns()
    vector, elapsed, diagnostics = modern.d03.encode(request, compact)
    if vector is None:
        label = "insufficient"
        arms["Expanded-CLS"] = prediction(label, True, "OVER_BUDGET", start, abstained=True)
    else:
        old_semantic = modern.d03.verdict(vector, elapsed, diagnostics)
        arms["D03-CLS"] = prediction(old_semantic.verdict, True, old_semantic.reason, start)
        trace = modern.fuse(request, compact, old_semantic, "r2")
        arms["D03-R2"] = prediction(trace.prediction, True, trace.disposition, start,
                                    abstained=trace.disposition == "ABSTAINED")
        label = str(new_head.predict(vector)[0])
        arms["Expanded-CLS"] = prediction(label, True, "EXPANDED_FROZEN_CLS_UNCALIBRATED", start)
    arms["Expanded-typed-hybrid"] = prediction(typed, True, reason, start, abstained=typed == "insufficient")
    expanded_label = label
    for name, kwargs in (("without-entity", {"entity": False}),
                         ("without-time", {"time": False}),
                         ("without-typed", {"typed": False}),
                         ("without-abstention", {"abstain": False})):
        st = perf_counter_ns()
        label, why = connection_typed_check(request, fallback=expanded_label, **kwargs)
        arms[name] = prediction(label, True, why, st, abstained=label == "insufficient")
    return {"pair_id": row["pair_id"], "incident_id": data.incident_id, "arms": arms,
            "shared_primary_nli_scores": dict(v2.nli_scores)}


def draft_for(data, events, maximum):
    result, categories = [], set()
    for event in events:
        field = next((key for key in FIELDS if key in event["event_data"]), None)
        category = event["provider"], event["event_id"]
        if field is None or category in categories:
            continue
        categories.add(category)
        value = event["event_data"][field]
        result.append(claim_row(data, event, field, value, "COURSE_BASE_DRAFT"))
        if len(result) >= maximum:
            break
    return result


def structured_recheck(data, claim, modern):
    request = make_request(data, claim)
    rep = structured_representation(request)
    started = perf_counter_ns()
    semantic = modern.backend.predict(request, rep)
    trace = modern.fuse(request, rep, semantic, "r2")
    proof, why = connection_typed_check(request)
    return {"proposal": claim, "proof": proof, "reason": why,
            "verifier_trace": trace.record, "latency_ns": perf_counter_ns() - started,
            "retained": proof == "supported" and trace.prediction != "contradicted",
            "analyst_review_required": True}


def repair_replay(data, modern):
    retriever = CourseRetriever(data)
    ranked = [event_at(data, hit.evidence_id) for hit in retriever.search(
        QUERY, tenant_id=data.tenant_id, incident_id=data.incident_id, limit=len(data.events))]
    s0 = draft_for(data, data.events, 2)
    s1 = draft_for(data, ranked[:3], 2)
    pass_s2 = [structured_recheck(data, proposal, modern) for proposal in s1]
    s2 = [row["proposal"] for row in pass_s2 if row["retained"]]
    fork = digest(s2)
    s2_ids = {row["citation_ids"][0] for row in s2}
    seen_features = {event_at(data, id_)["event_id"] for id_ in s2_ids}
    unseen = sorted((event for event in ranked if event["evidence_id"] not in s2_ids),
                    key=lambda e: (e["event_id"] in seen_features, e["timestamp_utc"], e["evidence_id"]))
    repairs = [structured_recheck(data, proposal, modern) for proposal in draft_for(data, unseen, 2)]
    s3 = s2 + [row["proposal"] for row in repairs if row["retained"]]
    if digest(s3[:len(s2)]) != fork:
        raise ValueError("common S2 changed")
    return {"incident_id": data.incident_id, "common_s2_sha256": fork,
            "reports": {"S0": s0, "S1": s1, "S2": s2, "S3": s3},
            "verification": pass_s2, "repairs": repairs}


def evaluate_replay(replays, references, cases):
    result = {arm: Counter() for arm in ("S0", "S1", "S2", "S3")}
    details = []
    for replay in replays:
        case = replay["incident_id"]
        _, data = cases[case]
        facts = {tuple(row["key"]) for row in references if row["incident_id"] == case}
        report_rows = {}
        for arm, claims in replay["reports"].items():
            assertions = set()
            valids = supported = 0
            for claim in claims:
                ids = claim["citation_ids"]
                valid = len(ids) == 1 and any(event["evidence_id"] == ids[0] for event in data.events)
                valids += bool(valid)
                syntax = CLAIM.fullmatch(claim["claim"])
                if not valid or syntax is None:
                    continue
                event = event_at(data, ids[0])
                value = event["event_data"].get(syntax["field"])
                if (str(event["event_id"]) == syntax["code"] and event["timestamp_utc"] == syntax["time"]
                        and event["host"] == syntax["host"] and value is not None
                        and syntax["value"].casefold() == value.casefold()):
                    supported += 1
                    assertions.add((ids[0], syntax["field"], value.casefold()))
            report_rows[arm] = {"covered": len(assertions & facts), "facts": len(facts),
                                "claims": len(claims), "supported": supported,
                                "valid_citations": valids, "unsupported": len(claims) - supported}
            result[arm].update(report_rows[arm])
        original = {row["pair_id"] for row in replay["reports"]["S2"]}
        assert original <= {row["pair_id"] for row in replay["reports"]["S3"]}
        details.append({"incident_id": case, "rows": report_rows,
                        "introduced_unsupported": sum(row["proof"] != "supported" and row["retained"]
                                                      for row in replay["repairs"])})
    for counts in result.values():
        counts["omissions"] = counts["facts"] - counts["covered"]
    return dict(result), details


def write_table(path, rows):
    with path.open("x", encoding="utf8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def infer(directory, dataset_pin, prepared, freeze_pin, training, training_pin, out):
    import joblib
    import torch

    torch.set_num_threads(5)
    cases = load_cases(directory, dataset_pin)
    lock = read(pinned(prepared / "freeze.json", freeze_pin))["files_sha256"]
    locked = read(pinned(prepared / "rq1-evaluation-manifest.json", lock["rq1-evaluation-manifest.json"]))
    if (locked["dataset_sha256"], locked["runner_sha256"]) != (dataset_pin, sha(Path(__file__))):
        raise ValueError("evaluation was prepared with a different dataset or runner")
    rq2_plan = read(pinned(prepared / "rq2-evaluation-manifest.json", lock["rq2-evaluation-manifest.json"]))
    rows = jsonl(pinned(prepared / "rq1-inputs.jsonl", locked["inputs_sha256"]))
    training_manifest = read(pinned(training / "manifest.json", training_pin))["files_sha256"]
    modern_config = V6Config.load(BASE_CONFIG)
    predictions, replays, started = [], [], perf_counter()
    with MemoryProbe() as memory:
        comparison = Verifier(CourseNLI(LocalOnlyNLIBackend()), rules=RemediatedFieldRules({}))
        modern = ReviewVerifier(modern_config, "d03-r2", matched=True)
        lexical = pinned_estimator("tfidf-lr.joblib", LEXICAL)
        estimators = [joblib.load(pinned(training / file, training_manifest[file]))
                      for file in ("course-cls-lr.joblib", "course-tfidf-lr.joblib")]
        for index, row in enumerate(rows, 1):
            try:
                result = score_row(row, cases[row["incident_id"]][1], comparison, modern, lexical, *estimators)
            except (OSError, RuntimeError, ValueError, TypeError, PermissionError) as error:
                result = {"pair_id": row["pair_id"], "incident_id": row["incident_id"],
                          "error_type": type(error).__name__, "error": str(error)}
                if not predictions or len([p for p in predictions if "error" in p]) < 3:
                    print(f"Pair failed: {type(error).__name__} {error}", flush=True)
            predictions.append(result)
            if index % 20 == 0:
                print(f"RQ1 attempted: {index}/{len(rows)}", flush=True)
        write_jsonl(out / "rq1-predictions.jsonl", predictions)
        assert len({row["pair_id"] for row in predictions}) == len(rows)
        for case in rq2_plan["incident_ids"]:
            replays.append(repair_replay(cases[case][1], modern))
        write_jsonl(out / "rq2-repair-traces.jsonl", replays)
        for arm in ("S0", "S1", "S2", "S3"):
            write_jsonl(out / f"rq2-{arm.lower()}-reports.jsonl",
                        [{"incident_id": r["incident_id"], "report": r["reports"][arm],
                          "common_s2_sha256": r["common_s2_sha256"]} for r in replays])
    write_new(out / "prediction-seal.json", {"rq1": sha(out / "rq1-predictions.jsonl"),
              "rq2": sha(out / "rq2-repair-traces.jsonl"), "freeze_sha256": freeze_pin})
    # References are read only after predictions and repair decisions are sealed.
    refs = jsonl(pinned(prepared / "validation-pairs.jsonl", locked["reference_sha256"]))
    if [row["pair_id"] for row in refs] != [row["pair_id"] for row in predictions]:
        raise ValueError("reference roster differs from predictions")
    arm_names = next(row["arms"] for row in predictions if "arms" in row)
    tables, errors = {}, []
    for arm in arm_names:
        outcomes = []
        for result, ref in zip(predictions, refs, strict=True):
            pred = result.get("arms", {}).get(arm, {"prediction": "FAILED", "review_required": True,
                                          "abstained": False, "reason": result.get("error_type")})
            outcomes.append(pred)
            if pred["prediction"] != ref["reference_label"]:
                errors.append({**ref, "arm": arm, "prediction": pred["prediction"], "reason": pred["reason"]})
        labels = [r["reference_label"] for r in refs]
        table = metrics(labels, outcomes)
        table["accuracy"] = sum(p["prediction"] == y for p, y in zip(outcomes, labels, strict=True)) / len(labels)
        tables[arm] = table

    scopes = {}
    for run_group in sorted({run.rsplit("/", 1)[0] for run, _ in cases.values()}):
        indices = [i for i, ref in enumerate(refs) if ref["run"].rsplit("/", 1)[0] == run_group]
        labels = [refs[i]["reference_label"] for i in indices]
        scopes[run_group] = {
            arm: metrics(labels, [predictions[i].get("arms", {}).get(arm,
                {"prediction": "FAILED", "review_required": True, "abstained": False}) for i in indices])
            for arm in arm_names}
    write_new(out / "rq1-metrics-by-source-configuration.json", scopes)
    per_incident = []
    for incident in cases:
        indices = [i for i, ref in enumerate(refs) if ref["incident_id"] == incident]
        labels = [refs[i]["reference_label"] for i in indices]
        per_incident.append({"incident_id": incident, "metrics": {
            arm: metrics(labels, [predictions[i].get("arms", {}).get(arm,
                {"prediction": "FAILED", "review_required": True, "abstained": False}) for i in indices])
            for arm in arm_names}})
    write_jsonl(out / "rq1-metrics-by-incident.jsonl", per_incident)
    write_new(out / "rq1-metrics.json", tables)
    write_jsonl(out / "rq1-error-analysis.jsonl", errors)
    write_new(out / "rq1-confusion-matrices.json", {arm: row["confusion_matrix"] for arm, row in tables.items()})
    csv_rows = [{"arm": arm, "accuracy": row["accuracy"], "macro_f1": row["macro_f1"],
                 "supported_precision": row["per_class"]["supported"]["precision"]["value"],
                 "supported_recall": row["per_class"]["supported"]["recall"]["value"],
                 "fsr": row["false_support"]["value"], "c_to_s": row["contradicted_to_supported"], "i_to_s": row["insufficient_to_supported"],
                 "p50_ms": row["latency_p50_ms"], "p95_ms": row["latency_p95_ms"]}
                for arm, row in tables.items()]
    write_table(out / "rq1-metrics.csv", csv_rows)
    write_table(out / "rq1-ablation-results.csv", [row for row in csv_rows if
                                                   row["arm"].startswith("without-") or row["arm"] == "Typed-rules"])
    criticals = jsonl(pinned(prepared / "critical-facts.jsonl", rq2_plan["facts_sha256"]))
    matrix, detail = evaluate_replay(replays, criticals, cases)
    write_table(out / "rq2-metrics.csv", [{"arm": arm, **values} for arm, values in matrix.items()])
    write_jsonl(out / "rq2-error-analysis.jsonl", detail)
    write_new(out / "rq2-metrics.json", matrix)
    write_new(out / "execution-receipt.json", {"mode": MODE, "rq1_attempted": len(predictions),
              "rq1_primary_shared_successful_forwards": sum("arms" in row for row in predictions),
              "rq2_incidents": len(replays), "rq2_actual_rechecks": sum(
                  len(row["repairs"]) + len(row["verification"]) for row in replays),
              "qwen_calls": 0, "seconds": perf_counter() - started, "memory": memory.record,
              "training_manifest_sha256": training_pin, "model_promoted": False})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print(json.dumps(read(out / "execution-receipt.json"), indent=2), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dataset", required=True, type=Path)
    cli.add_argument("--dataset-pin", required=True)
    cli.add_argument("--output", required=True, type=Path)
    cli.add_argument("--prepared", type=Path)
    cli.add_argument("--freeze-pin")
    cli.add_argument("--training", type=Path)
    cli.add_argument("--training-pin")
    args = cli.parse_args()
    if args.prepared:
        infer(args.dataset, args.dataset_pin, args.prepared, args.freeze_pin, args.training,
              args.training_pin, private_folder(args.output))
    else:
        prepare(args.dataset, args.dataset_pin, private_folder(args.output))
