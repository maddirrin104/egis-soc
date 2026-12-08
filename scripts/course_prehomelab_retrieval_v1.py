"""Measure citation-witness coverage on admitted development only; never alter frozen RET5."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from time import perf_counter

from course_final_rq1_experiment_v1 import BASE, LOCK, LOCK_PIN, SPLIT, SPLIT_PIN
from course_rq12_v1 import CourseRetriever, QUERY
from course_semantic_bench_v1 import immutable_requests
from course_socbed_v1 import pinned, sha
from egis_soc.course_optimization_v1 import EVIDENCE_BYTES, category, pack, rank
from operational_readiness import file_pins, private_folder, write_new

PACK_BUDGETS = ((3, EVIDENCE_BYTES), (5, EVIDENCE_BYTES), (20, EVIDENCE_BYTES), (20, 500))


def measure(out):
    requests, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
    by_incident = defaultdict(list)
    for request in requests.values():
        by_incident[request.pair.incident_id].append(request)
    measurements = {}
    for group in by_incident.values():
        data = group[0].data
        scope = {"incident_id": data.incident_id, "tenant_id": data.tenant_id}
        started = perf_counter()
        chronological, _, anchors, hybrid = rank(CourseRetriever(data), QUERY, **scope)
        rank_seconds = perf_counter() - started
        admitted = {event["evidence_id"] for event in chronological}
        reverse = replace(data, events=tuple(reversed(data.events)))
        _, _, reverse_anchors, reverse_hybrid = rank(CourseRetriever(reverse), QUERY, **scope)
        for mode, ordered, reversed_ordered in (("RET5", anchors, reverse_anchors),
                                                 ("anchors_plus_repeats", hybrid, reverse_hybrid)):
            for entries, byte_cap in PACK_BUDGETS:
                tick = perf_counter()
                selected, trace = pack(ordered, limit=entries, max_bytes=byte_cap, dedup=False)
                other, _ = pack(reversed_ordered, limit=entries, max_bytes=byte_cap, dedup=False)
                elapsed = perf_counter() - tick
                ids = tuple(event["evidence_id"] for event in selected)
                if (len(ids) != len(set(ids)) or not set(ids) <= admitted
                        or any((event["incident_id"], event["tenant_id"]) != tuple(scope.values())
                               for event in selected)):
                    raise PermissionError("development_retrieval_scope_changed")
                if ids != tuple(event["evidence_id"] for event in other):
                    raise ValueError("retrieval_changed_under_evidence_storage_permutation")
                retrieved = set(ids)
                totals = measurements.setdefault(f"{mode}:{entries}:{byte_cap}", Counter())
                totals.update({"incident_count": 1, "packed_evidence_count": len(ids),
                               "packed_evidence_bytes": trace["serialized_bytes"],
                               "excluded_by_budget": trace.get("budget_excluded", 0),
                               "rank_and_pack_seconds": rank_seconds + elapsed})
                earliest = {event["evidence_id"] for event in anchors}
                category_counts = Counter(category(event) for event in chronological)
                for request in group:
                    witnesses = set(request.pair.evidence_ids)
                    if not witnesses or not witnesses <= admitted:
                        raise ValueError("development_witness_not_in_admitted_scope")
                    totals.update({"pairs": 1, "complete_citation_sets": witnesses <= retrieved,
                                   "cited_evidence_occurrences": len(witnesses),
                                   "retained_cited_evidence_occurrences": len(witnesses & retrieved),
                                   "multi_witness_pairs": len(witnesses) > 1,
                                   "complete_multi_witness_sets": len(witnesses) > 1 and witnesses <= retrieved,
                                   "non_anchor_witness_occurrences": len(witnesses - earliest),
                                   "retained_non_anchor_witness_occurrences": len((witnesses - earliest) & retrieved)})
                totals["source_families_with_repeats"] += sum(count > 1 for count in category_counts.values())
    write_new(out / "retrieval-diagnostics.json", {
        "dataset_pin": SPLIT_PIN, "source_sha256": sha(Path(__file__)),
        "namespace": "DEVELOPMENT_CITATION_COVERAGE_NOT_CFR_OR_RQ3",
        "paired_witness_coverage": {key: dict(value) for key, value in measurements.items()},
        "scope_violations": 0, "fields_truncated": 0, "storage_order_invariant": True,
        "official_ret5_unchanged": True, "candidate_status": "research-only diagnostic; not selected for deployment",
        "caveat": "Cited member retention is neither factual support nor independent critical-fact recall.",
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("Measured", len(requests), "development citation sets across", len(measurements), "retrieval settings")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    pinned(LOCK, LOCK_PIN)
    if not args.output.resolve().is_relative_to(BASE.resolve()):
        parser.error("output must be private")
    measure(private_folder(args.output))

