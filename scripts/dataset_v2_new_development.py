"""New source-proven TRAIN diagnostics, not the exposed60 or human validation."""
from collections import defaultdict,Counter
from dataclasses import replace
from datetime import datetime
import json,ntpath
from pathlib import Path

from egis_soc.dataset_v2 import sha,json_bytes,TARGET_CODES
from egis_soc.operational_runtime import load_source,make_request
from egis_soc.pds01.accepted_development import ACCEPTED_FILE_HASHES
from egis_soc.pds01.semantic_verifier_v1 import representation
from egis_soc.pds01.hybrid_nca_candidate_v1 import NCARules
from egis_soc.temporal_grounding_v3 import witness,utc_nanoseconds
from operational_component_validation import verify_files
from operational_readiness import private_folder,write_new,file_pins

BASE=Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
FIELDS=('ProcessGuid','ParentProcessGuid','User','Image','ParentImage','TargetFilename','TargetObject','QueryName','DestinationIp','DestinationPort','SourceIp','SourcePort')


def usable(v):return type(v) in (str,int) and 0<len(str(v))<120 and not any(c in str(v) for c in ('\n','\r'))
def equivalent(a,b):return ntpath.normcase(ntpath.normpath(str(a).strip()))==ntpath.normcase(ntpath.normpath(str(b).strip()))


def run(output):
    training=BASE/'dataset-v2-labeled-train-20261204-01';verify_files(training)
    old=[json.loads(x) for x in (training/'pairs.jsonl').read_bytes().splitlines()]
    excluded={e for r in old for e in r['evidence_ids']}
    exposed=BASE/'modernbert-v2-weak-diagnostic-20261204-01'
    excluded.update(e for r in json.loads((exposed/'inputs.json').read_bytes()) for e in r['evidence_ids'])
    packet=BASE/'operational-blind-development-20261203-01';verify_files(packet)
    excluded.update(e['evidence_id'] for r in json.loads((packet/'02-blind-claims.json').read_bytes()) for e in r['evidence'])
    out=private_folder(output)
    write_new(out/'population-plan.json',{'scope':'NEW_SAME_LINEAGE_RULE_DERIVED_TRAIN_DIAGNOSTICS_NOT_VALIDATION',
        'seed':73,'parent_partition':'train','lineage':'PDS01_ALL','final_test':False,
        'max_per_group':{'pointer_free_field':6,'pointer_free_temporal':6,'source_binding_capability':3},
        'old540_and_exposed60_record_ids_excluded':True,'operational48_records_excluded':True,
        'no_model_scores_for_selection':True,'no_hyperparameter_or_checkpoint_selection':True,
        'source_sha256':sha(Path(__file__).read_bytes()),'human_references':0})
    rows=[];rejections=Counter();formats=Counter();rule_reasons=Counter();rules=NCARules()
    def add(data,events,text,label,kind,pointer_free,variant,proof):
        if len(json.dumps([dict(e['event_data']) for e in events]))>6500:
            rejections['JOINT_SOURCE_TOO_LONG_FOR_PLANNED_NATIVE_DIAGNOSTIC']+=1;return False
        pid='DEV2-NEWDEV-'+sha(json_bytes([text,[e['evidence_id'] for e in events]]))[:24]
        req=make_request(replace(data,events=tuple(events)),pid,text,tuple(e['evidence_id'] for e in events))
        rep=representation(req,'compact')
        reason=rules.evaluate(req).decision_reason;rule_reasons[reason]+=1
        rows.append({'pair_id':pid,'incident_id':data.incident_id,'tenant_id':data.tenant_id,
            'source_group':data.incident_id.split('-')[2],'lineage_component':'PDS01_ALL','partition':'train',
            'parent_partition':'train','claim':text,'evidence_ids':[e['evidence_id'] for e in events],
            'premise':rep.premise,'label':label,'annotation_source':'RULE_DERIVED','human_review':False,
            'kind':kind,'pointer_free':pointer_free,'format':variant,'reference_proof':proof,
            'source_record_sha256':[e['raw_sha256'] for e in events],'legacy_rule_reason':reason})
        formats[variant]+=1;return True
    for group in sorted(ACCEPTED_FILE_HASHES):
        data=load_source(group)
        events=[e for e in data.events if e['evidence_id'] not in excluded and e['event_id'] in TARGET_CODES.get(e['provider'],set())]
        events.sort(key=lambda e:sha(('NEWDEV73:'+e['evidence_id']).encode()))
        pools=defaultdict(set)
        for e in events:
            for f in FIELDS:
                if usable(e['event_data'].get(f)):pools[f].add(str(e['event_data'][f]))
        field_anchors=[]
        for e in events:
            present=[f for f in FIELDS if usable(e['event_data'].get(f)) and any(not equivalent(v,e['event_data'][f]) for v in pools[f])]
            missing=[f for f in FIELDS if f.casefold() not in {k.casefold() for k in e['event_data']} and pools[f]]
            if not present or not missing:continue
            f=present[len(field_anchors)%len(present)];actual=str(e['event_data'][f]);wrong=next(v for v in sorted(pools[f]) if not equivalent(v,actual))
            mf=missing[len(field_anchors)%len(missing)];mv=sorted(pools[mf])[0]
            field_anchors.append(e)
            for label,field,value in [('supported',f,actual),('contradicted',f,wrong),('insufficient',mf,mv)]:
                if len(field_anchors)==1:
                    text=f'At {e["timestamp_utc"]}, event {e["event_id"]} on host {json.dumps(e["host"])} records {field}={json.dumps(value)}.'
                    variant='At_prefix_field'
                else:
                    text=f'Event {e["event_id"]} on host {json.dumps(e["host"])} recorded {field} as {json.dumps(value)} at {e["timestamp_utc"]}.'
                    variant='legacy_visible_field_frame'
                add(data,[e],text,label,'field_observation_or_counterevidence',True,variant,
                    {'field':field,'actual':str(e['event_data'][field]) if field in e['event_data'] else None,'asserted':value})
            if len(field_anchors)==2:break
        if field_anchors:
            e=field_anchors[0];fields=e['event_data'];f=next(f for f in FIELDS if usable(fields.get(f)) and any(not equivalent(v,fields[f]) for v in pools[f]))
            wrong=next(v for v in sorted(pools[f]) if not equivalent(v,fields[f]));missing=next(f for f in FIELDS if f.casefold() not in {k.casefold() for k in fields} and pools[f])
            for label,field,value in [('supported',f,str(fields[f])),('contradicted',f,wrong),('insufficient',missing,sorted(pools[missing])[0])]:
                text=(f'Record {e["evidence_id"]} from {e["source_ref"]}: Event {e["event_id"]} on host '
                    f'{json.dumps(e["host"])} recorded {field} as {json.dumps(value)} at {e["timestamp_utc"]}.')
                add(data,[e],text,label,'structured_source_binding',False,'opaque_source_binding_capability_only',
                    {'field':field,'actual':str(fields[field]) if field in fields else None,'asserted':value,'model_visibility_limitation':'OPAQUE_IDS_SIDECAR_NOT_IN_COMPACT_PREMISE'})
        by_guid=defaultdict(list)
        for e in events:
            guid=e['event_data'].get('ProcessGuid')
            if guid and '00000000-0000-0000-0000-000000000000' not in str(guid):by_guid[(e['host'],str(guid))].append(e)
        temporal=0
        for key,pool in sorted(by_guid.items(),key=lambda p:sha(json_bytes(p[0]))):
            pool.sort(key=lambda e:utc_nanoseconds(e['timestamp_utc']))
            if len(pool)<2:continue
            a=pool[0];b=next((e for e in pool[1:] if utc_nanoseconds(e['timestamp_utc'])!=utc_nanoseconds(a['timestamp_utc'])),None)
            if b is None:continue
            def frame(relation):
                if temporal==0:
                    return f'On host {json.dumps(a["host"])}, event {a["event_id"]} at {a["timestamp_utc"]} was observed {relation} event {b["event_id"]} at {b["timestamp_utc"]}; both observations record ProcessGuid={json.dumps(key[1])}.'
                return f'For ProcessGuid={json.dumps(key[1])} on host {json.dumps(a["host"])}, observation of event {a["event_id"]} at {a["timestamp_utc"]} occurred {relation} observation of event {b["event_id"]} at {b["timestamp_utc"]}.'
            group_rows=[]
            for label,relation,ev in [('supported','before',[a,b]),('contradicted','after',[a,b]),('insufficient','before',[a])]:
                text=frame(relation)
                req=make_request(replace(data,events=tuple(ev)),'NEWDEV-PROOF',text,tuple(e['evidence_id'] for e in ev))
                if witness(req).prediction!=label:raise ValueError('new_temporal_reference_inconsistent')
                group_rows.append((ev,text,label))
            if any(len(json.dumps([dict(e['event_data']) for e in ev]))>6500 for ev,_,_ in group_rows):continue
            for ev,text,label in group_rows:
                add(data,ev,text,label,'temporal_order_or_missing_endpoint',True,'temporal_frame_1' if temporal==0 else 'temporal_frame_2',
                    {'actual_utc_relation':'before','matching_process_guid':key[1],'required_endpoint_missing':label=='insufficient'})
            temporal+=1
            if temporal==2:break
        print(json.dumps({'group':group,'new_field_anchor_count':len(field_anchors),'new_temporal_parent_pairs':temporal}),flush=True)
    assert len({r['pair_id'] for r in rows})==len(rows)
    assert not ({e for r in rows for e in r['evidence_ids']}&excluded)
    write_new(out/'cases-with-weak-references.json',rows)
    write_new(out/'label-free-inputs.json',[{k:v for k,v in r.items() if k not in {'label','reference_proof'}} for r in rows])
    write_new(out/'preflight-summary.json',{'n':len(rows),'class_counts':dict(Counter(r['label'] for r in rows)),
        'pointer_free_counts':dict(Counter(r['label'] for r in rows if r['pointer_free'])),
        'source_binding_counts':dict(Counter(r['label'] for r in rows if not r['pointer_free'])),
        'formats':dict(formats),'legacy_rule_reason_counts':dict(rule_reasons),'candidate_rejections':dict(rejections),
        'unique_record_ids':len({e for r in rows for e in r['evidence_ids']}),'human_labels':0,
        'independent_validation':False,'not_optimized_cases':True,'no_exposed60_scores_used':True})
    write_new(out/'manifest.json',{'files_sha256':file_pins(out),'source_sha256':sha(Path(__file__).read_bytes()),
        'reference_provenance':'RULE_DERIVED_TRAIN_DIAGNOSTIC_NOT_GOLD','test_population':False})


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);run(p.parse_args().output)
