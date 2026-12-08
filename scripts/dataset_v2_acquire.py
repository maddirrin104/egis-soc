"""Exact-source acquisition/private normalization after an actual owner decision.

Does not create/approve decisions, admit incidents, assign weak labels, change
historical custody, read reserved B, or execute any program found in telemetry.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from egis_soc.dataset_v2 import windows_xml, sha, json_bytes
from operational_readiness import private_folder, write_new, file_pins

PLAN_SHA='81bc5b952bb5fe8121082e15122571dee6064a6e45fc13a80a3244d316325ab4'
PROPOSAL_SHA='64fa230ade5a24713a15258639c46066580ee44981caa328a3761ad78c862a32'


def authorize(plan_raw, decision_raw, trusted_decision_sha):
    if sha(plan_raw)!=PLAN_SHA or sha(decision_raw)!=trusted_decision_sha:
        raise PermissionError('exact_plan_and_trusted_actual_decision_required')
    plan=json.loads(plan_raw);decision=json.loads(decision_raw)
    if (decision.get('status')!='OWNER_APPROVED_PROSPECTIVE'
            or decision.get('plan_sha256')!=PLAN_SHA or decision.get('proposal_sha256')!=PROPOSAL_SHA
            or decision.get('choice') not in {'SP20_C_T','SP20_EV8_C_T'}
            or not decision.get('actual_owner_id') or not decision.get('actual_received_utc')
            or decision.get('physical_backup_required') is not False
            or decision.get('custody_classification')!='RECONSTRUCTIBLE_PUBLIC_LOCAL_DEVELOPMENT'):
        raise PermissionError('actual_scoped_owner_decision_missing')
    when=datetime.fromisoformat(decision['actual_received_utc'])
    if when.utcoffset() is None:
        raise PermissionError('actual_owner_receipt_timezone_required')
    prefixes=('V2-SP-',) if decision['choice']=='SP20_C_T' else ('V2-SP-','V2-EV-')
    selected=[x for x in plan['source_candidates'] if x['candidate_id'].startswith(prefixes)]
    if len(selected)!=(20 if decision['choice']=='SP20_C_T' else 28):
        raise PermissionError('exact_candidate_population_required')
    return selected,decision


def acquire(plan_path,decision_path,decision_sha,output):
    selected,decision=authorize(Path(plan_path).read_bytes(),Path(decision_path).read_bytes(),decision_sha)
    out=private_folder(output)
    write_new(out/'actual-decision-binding.json',{'decision_sha256':decision_sha,
        'actual_owner_id':decision['actual_owner_id'],'actual_received_utc':decision['actual_received_utc'],
        'authority_note':'USER_SUPPLIED_DECISION_SCHEMA_AND_HASH_ARE_NOT_INDEPENDENT_AUTHENTICATION',
        'plan_sha256':PLAN_SHA,'source_admission':False})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    records=[]
    for row in selected:
        cid=row['candidate_id'];folder=out/cid;folder.mkdir()
        # Only fixed public URLs; no URL or command from source content executes.
        base='https://media.githubusercontent.com/media/' if row.get('lfs') else 'https://raw.githubusercontent.com/'
        url=base+row['repository']+'/'+row['revision']+'/'+urllib.parse.quote(row['payload'],safe='/')
        raw_path=folder/Path(row['payload']).name
        status={'candidate_id':cid,'url':url,'expected_bytes':row['bytes'],
            'started_utc':datetime.now(timezone.utc).isoformat(),'status':'FAILED_NOT_ADMITTED'}
        try:
            digest=hashlib.sha256();git=hashlib.sha1(('blob '+str(row['bytes'])+'\0').encode());size=0
            request=urllib.request.Request(url,headers={'User-Agent':'EGIS-SOC-public-dataset-v2'})
            with opener.open(request,timeout=60) as response,raw_path.open('xb') as stream:
                while block:=response.read(1024*1024):
                    size+=len(block)
                    if size>row['bytes']:
                        raise ValueError('source_size_exceeds_exact_plan')
                    stream.write(block);digest.update(block);git.update(block)
            if size!=row['bytes'] or (row.get('sha256') and digest.hexdigest()!=row['sha256']):
                raise ValueError('source_payload_integrity_failed')
            if not row.get('lfs') and git.hexdigest()!=row['git_blob_sha']:
                raise ValueError('source_git_blob_integrity_failed')
            status.update(status='ACQUIRED_NOT_ADMITTED',bytes=size,sha256=digest.hexdigest(),
                source_revision=row['revision'],original_run_id='UNKNOWN',independent_lineage=False)
            if raw_path.suffix.lower()=='.log':
                canonical=folder/'canonical-source-preview.jsonl'
                counts={};rejected=0;total=0;first=None;last=None;offset=0
                with raw_path.open('rb') as source,canonical.open('x',encoding='utf-8') as target:
                    for ordinal,line in enumerate(source,1):
                        total+=1
                        try:
                            event=windows_xml(line,source_sha256=digest.hexdigest(),source_path=row['payload'],
                                ordinal=ordinal,collection=row['repository'],lineage=row['proposed_lineage'])
                            event['byte_offset']=offset;event['byte_length']=len(line)
                            event['raw_message_ref']=f'{cid}/{raw_path.name}#bytes={offset}:{len(line)}'
                            target.write(json.dumps(event,ensure_ascii=False)+'\n')
                            key=event['provider']+':'+str(event['event_id']);counts[key]=counts.get(key,0)+1
                            first=min(first,event['timestamp_utc']) if first else event['timestamp_utc']
                            last=max(last,event['timestamp_utc']) if last else event['timestamp_utc']
                        except (ValueError,UnicodeError,ET.ParseError):
                            # Rejected source occurrences are retained in the raw file,
                            # not discarded from the original physical-record count.
                            rejected+=1
                        offset+=len(line)
                status['normalization']={'physical_lines':total,'normalized':total-rejected,
                    'quarantined_occurrences':rejected,'provider_event_counts':counts,
                    'observed_first_utc':first,'observed_last_utc':last,
                    'incident_boundary':'PENDING_ACTUAL_HUMAN_SOURCE_REVIEW',
                    'admitted_bundles':0}
            else:
                status['normalization']='NOT_RUN_BINARY_EVTX_DECODER_MISSING'
        except Exception as error:
            status['failure_type']=type(error).__name__
        status['finished_utc']=datetime.now(timezone.utc).isoformat()
        write_new(folder/'receipt.json',status);records.append(status)
        print(json.dumps({'candidate_id':cid,'status':status['status']}),flush=True)
    write_new(out/'acquisition-summary.json',{'sources':records,'admitted_bundles':0,
        'training_labels_assigned':0,'independent_validation':False})
    write_new(out/'manifest.json',{'files_sha256':file_pins(out),'actual_decision_sha256':decision_sha,
        'plan_sha256':PLAN_SHA,'source_sha256':{__file__:sha(Path(__file__).read_bytes())},
        'status':'ACQUISITION_AND_PREVIEW_NOT_ADMISSION_OR_TRAINING'})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--owner-decision',type=Path,required=True)
    p.add_argument('--trusted-decision-sha256',required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();acquire(a.plan,a.owner_decision,a.trusted_decision_sha256,a.output)
