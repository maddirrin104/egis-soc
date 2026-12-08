"""Review only the ten sealed historic R1 S/C->I discrepancies; no relabeling."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from dataset_sprint_diagnostic import label_free_inputs, requests
from egis_soc.offline_v6 import sha
from egis_soc.operational_runtime import ROOT
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.reliability_candidate_v6_r1 import (
    field_proof, known_field, parse_field, parse_temporal, temporal_proof,
)
from final_reliability import HISTORICAL, HISTORICAL_PIN, references
from operational_readiness import file_pins, private_folder, write_new
from v6_r1_reliability import verified

AUTHORITY = "baeef4a85248e27b055e643d99ec37e801e624415eeb901dc9e336d997e71239"


def run(output):
    grant = ROOT / "docs/phase5-delegated-ai-development-review-v2.md"
    if sha(grant) != AUTHORITY:
        raise ValueError("OWNER_DELEGATION_DRIFT")
    predictions_path = verified(HISTORICAL, HISTORICAL_PIN, "predictions.json")
    import json
    old = json.loads(predictions_path.read_bytes())
    rows = label_free_inputs()
    ids = [r["pair_id"] for r in rows]
    refs = references(ids)
    if [r["pair_id"] for r in old] != ids:
        raise ValueError("HISTORICAL_POPULATION_DRIFT")
    selected = [(r, ref, saved) for r, ref, saved in zip(rows, refs, old, strict=True)
                if ref["label"] != "insufficient"
                and saved["arms"]["R1-combined"]["prediction"] == "insufficient"]
    from egis_soc.pds01.semantic_rules_v6 import SemanticRules
    rules = SemanticRules()
    adjudicated = []
    for (row, ref, saved), (req, _) in zip(selected, requests([a[0] for a in selected]), strict=True):
        rule = rules.evaluate(req).record
        events = checked_events(req)
        historical = saved["arms"]["R1-combined"]["reason"]
        if historical == "R1_SOURCE_SEMANTIC_CONFLICT_REVIEW":
            proof = temporal_proof(parse_temporal(req.pair.claim, rule), events, req.data.source_dataset)
            if proof.prediction != "supported" or saved["d03_semantic"]["verdict"] != "contradicted":
                raise ValueError("TEMPORAL_DISCREPANCY_DRIFT")
            record = {"source_check": "DISTINCT_BOUND_SAME_CLOCK_ORDER_AT_RECORDED_PRECISION",
                      "evidence_ids": proof.evidence_ids, "reference_rationale": "weak S consistent with typed order",
                      "disposition": "RETAIN_REVIEW_ON_SEMANTIC_CONFLICT"}
        elif historical == "R1_INVALID_SOURCE_FIELD_OR_RECORD":
            frame = parse_field(req.pair.claim, rule)
            if (frame is None or len(events) != 1 or frame[1] != "ProcessGuid"
                    or UUID(str(frame[2]).strip("{}")).int != 0
                    or not known_field(events[0], frame[1])
                    or UUID(str(events[0]["event_data"][frame[1]]).strip("{}")).int == 0
                    or field_proof(frame, events, req.data.source_dataset).reason != "INVALID_SOURCE_FIELD_OR_RECORD"):
                raise ValueError("FIELD_DISCREPANCY_DRIFT")
            record = {"source_check": "ASSERTED_NULL_GUID_SENTINEL_VERSUS_OBSERVED_NONZERO_GUID",
                      "evidence_ids": [events[0]["evidence_id"]],
                      "reference_rationale": "weak C plausible as literal mismatch; null GUID is not entity identity",
                      "disposition": ("EXPLICIT_BASELINE_REFUTATION_AVAILABLE" if rule["reason"] == "DIRECT_REFUTATION"
                                      else "KEEP_UNRESOLVED_WITHOUT_INDEPENDENT_EXACT_FIELD_REFUTATION")}
        else:
            raise ValueError("UNKNOWN_S_C_TO_I_MECHANISM")
        adjudicated.append({"pair_id": row["pair_id"], "source_group": row["source_group"],
                            "frozen_reference": ref["label"], "historical_reason": historical,
                            "baseline_reason": rule["reason"], **record})
    folder = private_folder(output)
    write_new(folder / "case-review.json", {
        "reviewer": "AI_AGENT", "actual_actor": "Codex", "authority": "OWNER_DELEGATED",
        "grant_sha256": AUTHORITY, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "annotation_status": "NOT_GOLD", "prediction_manifest_sha256": HISTORICAL_PIN,
        "references_changed": False, "sensitivity_relabeling_performed": False,
        "cases": adjudicated,
    })
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})
    print(f"Bound and reviewed {len(adjudicated)} exposed discrepancies without relabeling.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args().output)
