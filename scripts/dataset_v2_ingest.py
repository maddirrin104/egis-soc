"""Read only exact acquired public files; versioned source previews, not admission."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import base64
import os
import subprocess

from egis_soc.dataset_v2 import windows_xml, sha, json_bytes
from operational_readiness import private_folder, write_new, file_pins
from operational_component_validation import verify_files
from egis_soc.pds01.accepted_development import ACCEPTED_FILE_HASHES,load_accepted_development_events
from egis_soc.pds01.evidence_nli_compact_v1 import plain

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=Path('D:/ml-for-cs/egis-w2-backup/pds01')


def fingerprint(event,near=False):
    data=plain(event['event_data'])
    if near:
        # Candidate overlap only, never a statement of same true original run.
        data={k:str(v).strip().casefold() for k,v in data.items()
            if k.casefold() not in {'eventrecordid','recordnumber'}}
    return sha(json_bytes([event['provider'],event['channel'],event['host'].casefold() if near else event['host'],
        event['event_id'],event['timestamp_utc'],data]))


def xml_records(raw):
    """Exact byte slices, not physical-line splitting or XML rewriting."""
    starts=list(re.finditer(rb'<Event(?=[\s>])',raw))
    previous_end=0
    for ordinal,match in enumerate(starts,1):
        end=raw.find(b'</Event>',match.start())
        if end<0:
            yield ordinal,match.start(),raw[match.start():],False
            break
        end+=len(b'</Event>')
        if match.start()<previous_end:
            continue
        yield ordinal,match.start(),raw[match.start():end],True
        previous_end=end


def native_evtx_records(path):
    # Built-in .NET reader; no dependency install and no command from telemetry.
    # Base64 framing preserves newlines INSIDE event values, unlike line flattening.
    script=r'''
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$reader=[System.Diagnostics.Eventing.Reader.EventLogReader]::new($env:EGIS_V2_EVTX_INPUT,[System.Diagnostics.Eventing.Reader.PathType]::FilePath)
try {
  while ($null -ne ($record=$reader.ReadEvent())) {
    try { [Console]::WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($record.ToXml()))) }
    finally { $record.Dispose() }
  }
} finally { $reader.Dispose() }
'''
    result=subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',script],
        env={**os.environ,'EGIS_V2_EVTX_INPUT':str(path)},capture_output=True,timeout=60)
    if result.returncode:
        raise RuntimeError('NATIVE_EVTX_READ_FAILED')
    for ordinal,line in enumerate(result.stdout.splitlines(),1):
        yield ordinal,base64.b64decode(line,validate=True)


def run(acquired,output):
    acquired=Path(acquired);verify_files(acquired)
    out=private_folder(output)
    plan=json.loads((ROOT/'docs/proposals/egis-dataset-v2-source-selection-20261203.json').read_bytes())
    plan_by_id={r['candidate_id']:r for r in plan['source_candidates']}
    summary=json.loads((acquired/'acquisition-summary.json').read_bytes())
    source_rows=[];all_events=[];seen={};duplicate_records=0
    for receipt in summary['sources']:
        cid=receipt['candidate_id'];meta=plan_by_id[cid]
        if receipt['status']!='ACQUIRED_NOT_ADMITTED':
            continue
        path=acquired/cid/Path(meta['payload']).name
        if sha(path.read_bytes())!=receipt['sha256']:
            raise ValueError('acquired_source_changed')
        folder=out/cid;folder.mkdir();counts=Counter();failures=Counter();events=[];framing=[]
        if path.suffix.lower()=='.evtx':
            iterator=((n,None,raw,True) for n,raw in native_evtx_records(path))
            provenance_kind='NATIVE_EVTX_RENDERED_XML_NOT_BINARY_BYTE_OFFSET'
        else:
            iterator=xml_records(path.read_bytes());provenance_kind='EXACT_XML_SOURCE_BYTE_SLICE'
        rendered=[]
        for ordinal,offset,raw,complete in iterator:
            framing.append({'ordinal':ordinal,'byte_offset':offset,'byte_length':len(raw),
                'record_representation_sha256':sha(raw),'complete_event_frame':complete})
            if not complete:
                failures['INCOMPLETE_EVENT_FRAME']+=1;continue
            try:
                event=windows_xml(raw,source_sha256=receipt['sha256'],source_path=meta['payload'],
                    ordinal=ordinal,collection=meta['repository'],lineage=meta['proposed_lineage'])
                event.update(source_candidate_id=cid,byte_offset=offset,byte_length=len(raw),
                    raw_provenance_kind=provenance_kind,binary_source_sha256=receipt['sha256'] if offset is None else None,
                    source_ref=f'DEV2-SOURCE:{cid}:record:{ordinal}',
                    original_run_id='UNKNOWN',scope_status='ENTIRE_SOURCE_CANDIDATE_NOT_HUMAN_INCIDENT_BOUNDARY')
                if offset is None:
                    rendered.append({'ordinal':ordinal,'event_record_id':event['event_record_id'],
                        'xml_utf8':raw.decode(),'rendered_xml_sha256':sha(raw)})
                f=fingerprint(event)
                if f in seen:
                    duplicate_records+=1;event['exact_duplicate_of']=seen[f]
                else:seen[f]=event['evidence_id']
                events.append(event);counts[f'{event["provider"]}:{event["event_id"]}']+=1
            except (ValueError,UnicodeError) as error:
                failures[str(error) if str(error).isidentifier() else type(error).__name__]+=1
            except Exception as error:
                # Exposed data is retained; no automatic schema repair or promotion.
                failures[type(error).__name__]+=1
        with (folder/'events.jsonl').open('x',encoding='utf-8') as stream:
            for event in events:stream.write(json.dumps(event,ensure_ascii=False)+'\n')
        if rendered:
            write_new(folder/'evtx-rendered-records.json',rendered)
        write_new(folder/'framing.json',framing)
        stamps=[e['timestamp_utc'] for e in events]
        card={'candidate_id':cid,'source_sha256':receipt['sha256'],'source_revision':meta['revision'],
            'source_collection':meta['repository'],'original_run_id':'UNKNOWN','framed_records':len(framing),
            'normalized':len(events),'quarantined':sum(failures.values()),'quarantine_reasons':dict(failures),
            'provider_event_counts':dict(counts),'observed_min_utc':min(stamps) if stamps else None,
            'observed_max_utc':max(stamps) if stamps else None,'admitted_bundles':0,
            'status':'DIAGNOSTIC_SOURCE_PREVIEW_PENDING_ACTUAL_SOURCE_REVIEW','independent_component_qualified':False}
        write_new(folder/'source-card.json',card);source_rows.append(card);all_events.extend(events)
        print(json.dumps({'source':cid,'normalized':len(events),'quarantined':sum(failures.values())}),flush=True)
    exact={fingerprint(e) for e in all_events};near={fingerprint(e,True) for e in all_events}
    overlap=Counter();near_overlap=Counter();pds_counts=Counter();shared_process_guids=set()
    new_guids={str(e['event_data'].get('ProcessGuid','')) for e in all_events}-{'','{00000000-0000-0000-0000-000000000000}'}
    for group in sorted(ACCEPTED_FILE_HASHES):
        data=load_accepted_development_events(PRIVATE/'reviewed-development-v1',PRIVATE/'development-provisional-v1',group)
        for e in data.events:
            pds_counts[group]+=1
            if fingerprint(e) in exact:overlap[group]+=1
            if fingerprint(e,True) in near:near_overlap[group]+=1
            guid=str(e['event_data'].get('ProcessGuid',''))
            if guid and guid in new_guids:shared_process_guids.add(guid)
    result={'sources':source_rows,'normalized_occurrences':len(all_events),
        'unique_canonical_content_fingerprints':len(exact),'within_new_exact_duplicates':duplicate_records,
        'quarantined_records':sum(r['quarantined'] for r in source_rows),
        'pds_exact_overlap_occurrences':dict(overlap),'pds_normalized_near_overlap_occurrences':dict(near_overlap),
        'shared_nonzero_process_guids_with_pds':len(shared_process_guids),
        'pds_checked_evidence_ids':sum(pds_counts.values()),'admitted_bundles':0,
        'qualified_independent_components':0,'provisional_components':['SPLUNK_ATTACK_RANGE_INCLUDES_PDS01_ALL','EVTX_SAMPLES_UNKNOWN_SHARED_COLLECTION'],
        'partition_assignments':'NO_NEW_VAL_TEST_ASSIGNMENT_ALL_NEW_UNADMITTED',
        'platform':platform.platform(),'parser_version':'dataset-v2-framed-native-ingest-1',
        'created_utc':datetime.now(timezone.utc).isoformat()}
    write_new(out/'summary.json',result)
    write_new(out/'manifest.json',{'files_sha256':file_pins(out),'acquisition_manifest_sha256':sha((acquired/'manifest.json').read_bytes()),
        'source_sha256':{n:sha((ROOT/n).read_bytes()) for n in ['scripts/dataset_v2_ingest.py','src/egis_soc/dataset_v2.py']},
        'source_admission':False,'human_judgments_written':0})


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--acquired',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.acquired,a.output)
