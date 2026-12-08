"""Score the archived contextual generations without calling or changing a model."""
import argparse
from collections import Counter
import json
from pathlib import Path

from egis_soc.offline_v6 import sha
from operational_readiness import file_pins, private_folder, write_new
from rq12_development_v1 import BASE, MODE, read
from rq2_ai_assess import check_proposition, fraction
from rq2_repair_replay_v1 import BRIDGE, BRIDGE_PIN, FACTS, FACTS_PIN
from egis_soc.pds01.remediation_candidate_v3 import parse_model_output
from v6_r1_reliability import verified

PREFIX = "Choose up to three source-exact observed_field claims. Use only these incident-scoped records: "


def assess(out):
    cases = read(verified(BRIDGE, BRIDGE_PIN, "RQ2-source-only.json"))["sources"]
    refs = read(verified(FACTS, FACTS_PIN, "source-first-facts.json"))["facts"]
    observations = []
    for case in cases:
        name = case["case"]
        folder = BASE / case["archive"]
        if sha(folder / "manifest.json") != case["archive_manifest_sha256"]:
            raise ValueError("archived_context_manifest_drift")
        path = folder / "result.json"
        if sha(path) != read(folder / "manifest.json")["file_sha256"][path.name]:
            raise ValueError("archived_context_result_drift")
        actual = read(path)
        scope = {e["evidence_id"]: e for e in case["events"]}
        eligible = [f for f in refs if f["case"] == name and f["criticality"] == "medium"]
        for arm in ("S0", "S1"):
            generation = actual["generation"][arm]
            if not generation["prompt"].startswith(PREFIX):
                raise ValueError("unrecognized_archived_context")
            prompt = json.loads(generation["prompt"][len(PREFIX):])
            ids = tuple(e["evidence_id"] for e in prompt)
            if arm == "S1" and ids != tuple(case["retrieved_evidence_ids"]):
                raise ValueError("archived_context_evidence_order_changed")
            frame = {e["evidence_id"]: {"event_id": e["event_code"], "host": e["host"],
                "timestamp_utc": e["timestamp_utc"], "event_data": e["fields"],
                "raw_sha256": scope.get(e["evidence_id"], {}).get("raw_sha256")} for e in prompt}
            coverage = [False] * len(eligible)
            judged = []
            try:
                claims, _ = parse_model_output(generation["raw_response"], ids)
            except (ValueError, KeyError, TypeError):
                claims = None
            if claims is not None:
                for p in claims:
                    row = {"claim_text": p.text, "field": p.field, "value": p.value, "host": p.host,
                           "event_code": p.event_code, "time_utc": p.time_utc, "citation_ids": p.evidence_ids}
                    label, reason, spans = check_proposition(row, frame)
                    judged.append({"label": label, "reason": reason, "spans": spans, **row})
                    if label == "supported":
                        for i, f in enumerate(eligible):
                            coverage[i] |= (f["evidence_id"] in p.evidence_ids and
                                            f["field"] == p.field and str(f["value"]) == p.value)
            observations.append({"case": name, "arm": arm, "context_ids": ids,
                "valid_report": claims is not None, "judged": judged,
                "covered": sum(coverage), "eligible": len(eligible),
                "actual_archived_generation_ns": generation["latency_ns"],
                "arrived_attempted": 1})
    tables = {}
    for arm in ("S0", "S1"):
        records = [o for o in observations if o["arm"] == arm]
        labels = Counter(r["label"] for o in records for r in o["judged"])
        n = sum(labels.values())
        valid = sum(o["valid_report"] for o in records)
        total = sum(o["eligible"] for o in records)
        covered = sum(o["covered"] for o in records)
        tables[arm] = {"attempted": len(records), "valid": valid, "parsed_claims": n,
            "CFR_proxy": fraction(covered, total) if valid == len(records) else None,
            "UCR_proxy": fraction(n - labels["supported"], n) if valid == len(records) else None,
            "CSA_proxy": fraction(labels["supported"], n) if valid == len(records) else None,
            "citation_validity_on_parsed_generations": fraction(n, n),
            "generation_seconds_sum": sum(o["actual_archived_generation_ns"] for o in records) / 1e9}
    write_new(out / "rq2-context-claims.json", observations)
    write_new(out / "rq2-context-metrics.json", {"scope": MODE, "arms": tables,
        "S0_definition": "historical first-three source context plus citation schema, not a context-free LLM baseline",
        "S1_definition": "historical BM25 top three plus same generation schema",
        "assessment": "finite field check against exact archived prompt frame, not whole incident",
        "new_model_calls": 0, "source_sha256": sha(__file__)})
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    assess(private_folder(cli.parse_args().output))
