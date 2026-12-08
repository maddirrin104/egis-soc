"""Use only admitted PDS data to prepare unlabeled v2 candidates, not weak labels."""
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path

from egis_soc.dataset_v2 import VERSION, sha, json_bytes
from egis_soc.operational_runtime import PRIVATE, make_request
from egis_soc.pds01.accepted_development import (
    ACCEPTANCE_SHA256, ACCEPTED_FILE_HASHES, load_accepted_development_events,
    load_reviewed_development_rows,
)
from egis_soc.pds01.semantic_verifier_v1 import representation
from scripts.pds01_accepted_inventory import inventory
from operational_readiness import private_folder, write_new, file_pins

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("Image", "ParentImage", "User", "TargetUserName", "TargetFilename",
    "TargetObject", "QueryName", "DestinationIp", "SourceIp", "ProcessGuid", "ProcessId")


def historical_inventory():
    result = inventory(PRIVATE / "reviewed-development-v1")
    provisional = json.loads((PRIVATE / "development-provisional-v1/manifest.json").read_bytes())
    result["provisional_manifest_sha256"] = sha((PRIVATE / "development-provisional-v1/manifest.json").read_bytes())
    result["source_records_in_12_file_admitted_cohort"] = provisional["counts"]["source_records_replayed"]
    result["all_15_historical_raw_record_total"] = None
    result["historical_raw_file_count_not_reacquired"] = 15
    result["qualified_independent_lineages"] = 0
    result["provisional_admitted_lineage_components"] = 1
    result["eligible_validation_test_calibration_incidents"] = 0
    cohorts = []
    seen = set()
    for name in ("v4-aah-fresh-20261203-01", "v4-compact-fresh-20261203-01",
                 "v4-compact-fallback-fresh-20261203-01", "phase3-fresh-20261203-01"):
        path = PRIVATE / "development-experiments-v1" / name / "cases.json"
        rows = json.loads(path.read_bytes())
        new = 0
        for row in rows:
            fingerprint = sha(json_bytes([row["claim"], sorted(row["parent_record_ids"])]))
            if fingerprint not in seen:
                seen.add(fingerprint); new += 1
        cohorts.append({"cohort": name, "n": len(rows), "new_exact_claim_evidence_fingerprints": new,
            "labels": dict(Counter(r["reference"] for r in rows)), "sha256": sha(path.read_bytes())})
    result["ai_authored_pds_reference_cohorts"] = cohorts
    result["unique_ai_authored_pds_reference_pairs_in_enumerated_cohorts"] = len(seen)
    result["replay_model_variants_counted_as_new_pairs"] = False
    result["synthetic_nca72_separate_not_telemetry_expansion"] = 72
    result["independent_gold_pairs"] = 0
    result["independent_gold_facts"] = 0
    return result


def prepare(output):
    output = private_folder(output)
    before = historical_inventory()
    write_new(output / "inventory-before.json", before)
    fresh = PRIVATE / "development-experiments-v1/operational-blind-development-20261203-01"
    references = json.loads((fresh / "02-blind-claims.json").read_bytes())
    exclude = {e["evidence_id"] for row in references for e in row["evidence"]}
    for group in ACCEPTED_FILE_HASHES:
        reviewed = load_reviewed_development_rows(PRIVATE / "reviewed-development-v1", group)
        exclude.update(e for row in (*reviewed.pairs,*reviewed.facts) for e in row["evidence_ids"])
    pairs, facts, reviewed_train = [], [], []
    coverage = Counter()
    for group in sorted(ACCEPTED_FILE_HASHES):
        data = load_accepted_development_events(PRIVATE / "reviewed-development-v1",
            PRIVATE / "development-provisional-v1", group)
        old = load_reviewed_development_rows(PRIVATE / "reviewed-development-v1", group)
        for row in old.pairs:
            events = tuple(data.resolve(e,incident_id=data.incident_id,tenant_id=data.tenant_id) for e in row["evidence_ids"])
            request = make_request(replace(data,events=events),row["pair_id"],row["claim"],tuple(row["evidence_ids"]))
            reviewed_train.append({"pair_id":row["pair_id"],"incident_id":data.incident_id,
                "source_collection":"PDS-01","lineage_component":"PDS01_ALL","partition":data.partition,
                "parent_partition":data.partition,"candidate_role":"PROPOSED_TRAIN_ONLY_NOT_NEW_SPLIT",
                "claim":row["claim"],"evidence_ids":list(row["evidence_ids"]),
                "premise":representation(request,"compact").premise,"representation":"frozen_compact_v1",
                "label":row["label"],"annotation_source":"HUMAN_REVIEWED_DEV_AI_ASSISTED",
                "review_status":"EXISTING_REVIEW_NOT_NEW_TRAINING_MANIFEST_APPROVAL",
                "source_manifest_sha256":ACCEPTANCE_SHA256,"evaluation_gold":False})
        count = 0
        selected = sorted((e for e in data.events if e["evidence_id"] not in exclude),
            key=lambda e:sha(("dataset-v2-seed31:"+e["evidence_id"]).encode()))
        for event in selected:
            options=[(f,event["event_data"].get(f)) for f in FIELDS]
            options=[(f,str(v)) for f,v in options if type(v) in (str,int) and 0<len(str(v))<=256 and not any(c in str(v) for c in ('\r','\n'))]
            if not options:
                continue
            event_facts = 0
            for field,value in options[:2]:
                if count>=30:
                    break
                text=(f'At {event["timestamp_utc"]}, event {event["event_id"]} on host '
                    f'{json.dumps(event["host"])} recorded {field}={json.dumps(value)}.')
                pid="DEV2-P-"+sha(json_bytes([event["evidence_id"],text]))[:24]
                request=make_request(replace(data,events=(event,)),pid,text,(event["evidence_id"],))
                rep=representation(request,"compact")
                row={"pair_id":pid,"incident_id":data.incident_id,"source_collection":"PDS-01",
                    "lineage_component":"PDS01_ALL","partition":data.partition,"parent_partition":data.partition,
                    "candidate_role":"PROPOSED_TRAIN_ONLY_NOT_NEW_SPLIT",
                    "claim":text,"evidence_ids":[event["evidence_id"]],"premise":rep.premise,
                    "evidence_representation":"frozen_compact_v1","label":None,
                    "claim_type":"direct_observation","annotation_source":"RULE_DERIVED_CANDIDATE",
                    "label_generation_method":"NONE_UNTIL_T_APPROVAL_OR_HUMAN_REVIEW",
                    "review_status":"UNLABELED_NOT_AUTHORIZED_FOR_TRAINING","evaluation_gold":False,
                    "source_manifest_sha256":ACCEPTANCE_SHA256,
                    "provenance":{"source_ref":event["source_ref"],"raw_sha256":event["raw_sha256"],
                        "field":field,"source_value":value,"source_event_id":event["evidence_id"]},
                    "same_lineage_as_existing48":True}
                pairs.append(row);count+=1
                coverage[f'{event["provider"]}:{event["event_id"]}']+=1
                if event_facts==0 and sum(f["incident_id"]==data.incident_id for f in facts)<15:
                    facts.append({"fact_id":"DEV2-F-"+sha(json_bytes([event["evidence_id"],field,value]))[:24],
                        "incident_id":data.incident_id,"evidence_ids":[event["evidence_id"]],"statement":text,
                        "criticality":"NOT_ADJUDICATED","annotation_source":"SOURCE_FIELD_CANDIDATE",
                        "support_status":"NOT_HUMAN_REVIEWED","evaluation_gold":False,
                        "lineage_component":"PDS01_ALL","source_manifest_sha256":ACCEPTANCE_SHA256})
                    event_facts+=1
            if count>=30:
                break
        print(json.dumps({"group":group,"unlabeled_training_candidates":count}),flush=True)
    for name, rows in (("unlabeled-training-candidates.jsonl",pairs),("source-first-fact-candidates.jsonl",facts),
                        ("existing-reviewed-train-candidates.jsonl",reviewed_train)):
        with (output/name).open("x",encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
    assert len({p["pair_id"] for p in pairs})==len(pairs)
    assert not ({e for p in pairs for e in p["evidence_ids"]}&exclude)
    write_new(output/"preparation.json",{"status":"PARTIAL_TRAINING_PREPARATION_NOT_TRAINING_OR_EXPANSION_ACCEPTANCE",
        "schema_revision":"PARENT_PARTITION_LITERAL_INHERITANCE_2",
        "new_source_payloads":0,"new_admitted_bundles":0,"unlabeled_pairs":len(pairs),
        "new_human_labels":0,"weak_labels_assigned":0,"existing_reviewed_pair_candidates":len(reviewed_train),
        "candidate_critical_facts_not_gold":len(facts),"lineage_components":1,
        "qualified_independent_lineages":0,"validation_pairs":0,"test_pairs":0,
        "current48_role":"EXPOSED_SAME_LINEAGE_DEVELOPMENT_DIAGNOSTIC_NOT_FINAL_ACCEPTANCE",
        "telemetry_candidates_by_provider_event":dict(coverage),
        "approved_protocol_required_for_weak_label_assignment":True,
        "separate_human_development_validation_required":True})
    write_new(output/"manifest.json",{"version":VERSION,"files_sha256":file_pins(output),
        "created_utc":datetime.now(timezone.utc).isoformat(),"split_status":"NO_NEW_SPLIT_ASSIGNED",
        "new_human_judgments":0,"evaluation_gold":False,
        "source_sha256":{n:sha((ROOT/n).read_bytes()) for n in ('scripts/dataset_v2_prepare.py','src/egis_soc/dataset_v2.py')}})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    prepare(parser.parse_args().output)
