"""Replay training proofs against admitted source bytes; no human judgment synthesis."""
from collections import Counter,defaultdict
from dataclasses import replace
from datetime import datetime
import json
import ntpath
from pathlib import Path

from egis_soc.dataset_v2 import sha,json_bytes
from egis_soc.operational_runtime import load_source,make_request
from egis_soc.pds01.accepted_development import load_reviewed_development_rows
from egis_soc.pds01.semantic_verifier_v1 import representation
from operational_readiness import private_folder,write_new,file_pins
from operational_component_validation import verify_files

BASE=Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')


def run(output):
    data_folder=BASE/'dataset-v2-labeled-train-20261204-01';verify_files(data_folder)
    rows=[json.loads(x) for x in (data_folder/'pairs.jsonl').read_bytes().splitlines()]
    out=private_folder(output);cache={};old_labels={};errors=[];fingerprints=defaultdict(list);premises=set();evidence=set()
    for r in rows:
        group=r['incident_id'].split('-')[2]
        if group not in cache:
            cache[group]=load_source(group)
            old=load_reviewed_development_rows(BASE.parent/'reviewed-development-v1',group)
            old_labels.update({x['pair_id']:x['label'] for x in old.pairs})
        data=cache[group]
        try:
            events=tuple(data.resolve(e,incident_id=r['incident_id'],tenant_id=data.tenant_id) for e in r['evidence_ids'])
            if r.get('tenant_id',data.tenant_id)!=data.tenant_id:raise ValueError('TENANT_MISMATCH')
            request=make_request(replace(data,events=events),r['pair_id'],r['claim'],tuple(r['evidence_ids']))
            rep=representation(request,'compact')
            if rep.premise!=r['premise']:raise ValueError('SOURCE_PREMISE_DRIFT')
            if r['annotation_source']=='HUMAN_REVIEWED_DEV_AI_ASSISTED':
                if old_labels.get(r['pair_id'])!=r['label']:raise ValueError('PINNED_EXISTING_LABEL_DRIFT')
            else:
                p=r['label_proof']
                if p['type']=='BOUND_ENTITY_UTC_ORDER':
                    a,b=events
                    if a['host']!=b['host'] or a['event_data'].get('ProcessGuid')!=b['event_data'].get('ProcessGuid'):
                        raise ValueError('ENTITY_BINDING')
                    ta,tb=map(datetime.fromisoformat,[a['timestamp_utc'],b['timestamp_utc']])
                    if ta==tb:raise ValueError('AMBIGUOUS_EQUAL_TIMESTAMP')
                    relation='before' if ta<tb else 'after'
                    if p['actual_relation']!=relation:raise ValueError('TEMPORAL_PROOF_DRIFT')
                    if (r['label']=='supported')!=(relation==p['claimed_relation']):raise ValueError('TEMPORAL_LABEL')
                    expected=(f'On host {json.dumps(a["host"])}, event {a["event_id"]} at {a["timestamp_utc"]} '
                        f'was observed {p["claimed_relation"]} event {b["event_id"]} at {b["timestamp_utc"]}; '
                        f'both observations record ProcessGuid={json.dumps(str(a["event_data"]["ProcessGuid"]))}.')
                else:
                    e=events[0];field=p['field'];actual=e['event_data'].get(field);actual=None if actual is None else str(actual)
                    value=p['asserted_value']
                    if p['actual_field_value']!=actual:raise ValueError('OBSERVED_FIELD_PROOF_DRIFT')
                    if r['label']=='supported' and actual!=value:raise ValueError('SUPPORT_PROOF')
                    if r['label']=='contradicted':
                        if actual is None or actual==value:raise ValueError('NO_EXPLICIT_COUNTEREVIDENCE')
                        if ntpath.normcase(ntpath.normpath(actual.strip()))==ntpath.normcase(ntpath.normpath(value.strip())):
                            raise ValueError('CASE_PATH_EQUIVALENCE_HOLD')
                    if r['label']=='insufficient' and actual is not None:raise ValueError('MISSINGNESS_PROOF')
                    expected=(f'At {e["timestamp_utc"]}, event {e["event_id"]} on host '
                        f'{json.dumps(e["host"])} records {field}={json.dumps(str(value))}.')
                if expected!=r['claim']:raise ValueError('UNREVIEWED_CLAIM_QUALIFIER')
            if r['partition']!='train' or r['parent_partition']!='train':raise ValueError('PARENT_ROLE')
            fingerprints[sha(json_bytes([r['premise'],r['claim']]))].append(r)
            premises.add(sha(r['premise'].encode()));evidence.update(r['evidence_ids'])
        except Exception as error:
            errors.append({'pair_id':r['pair_id'],'reason':str(error) if str(error).isidentifier() else type(error).__name__})
    conflicts=[key for key,rs in fingerprints.items() if len({r['label'] for r in rs})>1]
    duplicates=sum(len(rs)-1 for rs in fingerprints.values())
    packet=BASE/'operational-blind-development-20261203-01';verify_files(packet)
    op=json.loads((packet/'02-blind-claims.json').read_bytes());op_inputs=set();op_premises=set();op_evidence=set()
    for r in op:
        group=r['incident_id'].split('-')[2];data=cache[group]
        ev=tuple(data.resolve(e,incident_id=r['incident_id'],tenant_id=data.tenant_id) for e in r['citation_ids'])
        request=make_request(replace(data,events=ev),r['pair_id'],r['text'],tuple(r['citation_ids']))
        rep=representation(request,'compact');op_inputs.add(sha(json_bytes([rep.premise,r['text']])))
        op_premises.add(sha(rep.premise.encode()));op_evidence.update(r['citation_ids'])
    overlap={'pair_id_overlap':len({r['pair_id'] for r in rows}&{r['pair_id'] for r in op}),
        'premise_claim_overlap':len(set(fingerprints)&op_inputs),'premise_only_overlap':len(premises&op_premises),
        'evidence_id_overlap':len(evidence&op_evidence),'lineage_overlap':['PDS01_ALL'],
        'packet_role':'EXPOSED_SAME_LINEAGE_DEVELOPMENT_ASSESSMENT_NOT_INDEPENDENT_ACCEPTANCE',
        'packet_regenerated':False,'predictions_or_new_human_labels_created':False}
    result={'scope':'AUTOMATED_REPLAY_AND_AI_PRELIMINARY_METHOD_REVIEW_NOT_HUMAN_SEMANTIC_QA',
        'rows':len(rows),'errors':errors,'duplicate_model_input_extra_rows':duplicates,'contradictory_labels_same_input':len(conflicts),
        'class_counts':dict(Counter(r['label'] for r in rows)),'annotation_counts':dict(Counter(r['annotation_source'] for r in rows)),
        'unique_evidence_ids':len(evidence),'human_QA_new':0,'independent_validation':False,
        'eligible_for_fixed_schedule_exploratory_training':not errors and not duplicates and not conflicts,
        'eligible_for_operational_acceptance':False,'operational48_overlap':overlap,
        'source_dataset_manifest_sha256':sha((data_folder/'manifest.json').read_bytes()),
        'training_manifest_sha256':sha((data_folder/'train-manifest.json').read_bytes())}
    write_new(out/'review.json',result)
    uncertain=json.loads((data_folder/'ambiguous-outcome-QA-not-training.json').read_bytes())
    qa=json.loads((data_folder/'stratified-QA.json').read_bytes())
    write_new(out/'human-review-priority.json',{'stratified_training_QA':qa,'ambiguous_outcomes_not_training':uncertain,
        'actual_human_judgments':0,'instructions':'Prioritize C/I, temporal/multi-evidence and entity-binding; no model predictions shown for operational48.'})
    write_new(out/'manifest.json',{'files_sha256':file_pins(out),'source_sha256':sha(Path(__file__).read_bytes()),'human_judgments':0})
    print(json.dumps({k:v for k,v in result.items() if k!='annotation_counts'}))


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);run(p.parse_args().output)
