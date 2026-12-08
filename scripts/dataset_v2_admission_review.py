"""One concrete source admission packet; technical facts are not owner judgments."""
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
import re

from egis_soc.dataset_v2 import windows_xml,sha,json_bytes
from operational_component_validation import verify_files
from operational_readiness import private_folder,write_new,file_pins

ROOT=Path(__file__).resolve().parents[1]
BASE=Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
SENSITIVE=re.compile(r'user|account|sid|address|ip$|commandline|scriptblock|password|token|secret',re.I)
CREDENTIAL=re.compile(r'(?:password|passwd|pwd|api[_-]?key|token)\s*[=:]\s*\S+',re.I)


def run(output):
    acquisition=BASE/'dataset-v2-20261203-01';ingest=BASE/'dataset-v2-ingest-20261204-02'
    verify_files(acquisition);verify_files(ingest)
    notices=BASE/'dataset-v2-source-notices-20261204-01';verify_files(notices)
    plan_path=ROOT/'docs/proposals/egis-dataset-v2-source-selection-20261203.json'
    if sha(plan_path.read_bytes())!='81bc5b952bb5fe8121082e15122571dee6064a6e45fc13a80a3244d316325ab4':
        raise ValueError('approved_source_plan_drift')
    plan={r['candidate_id']:r for r in json.loads(plan_path.read_bytes())['source_candidates']}
    summary=json.loads((ingest/'summary.json').read_bytes())
    out=private_folder(output);rows=[];all_schema_errors=0;known=set()
    for card in summary['sources']:
        cid=card['candidate_id'];meta=plan[cid]
        raw_path=acquisition/cid/Path(meta['payload']).name;raw_file=raw_path.read_bytes()
        if sha(raw_file)!=card['source_sha256']:raise ValueError('immutable_raw_changed')
        records=[json.loads(x) for x in (ingest/cid/'events.jsonl').read_bytes().splitlines()]
        rendered_path=ingest/cid/'evtx-rendered-records.json'
        rendered={r['ordinal']:r['xml_utf8'].encode() for r in json.loads(rendered_path.read_bytes())} if rendered_path.exists() else {}
        errors=Counter();privacy=Counter();credential_occurrences=0;members=[];dups=[]
        for e in records:
            raw=(raw_file[e['byte_offset']:e['byte_offset']+e['byte_length']] if e['byte_offset'] is not None else rendered[e['ordinal']])
            if sha(raw)!=e['raw_sha256']:errors['RECORD_BYTE_REPLAY']+=1;continue
            check=windows_xml(raw,source_sha256=card['source_sha256'],source_path=meta['payload'],
                ordinal=e['ordinal'],collection=meta['repository'],lineage=meta['proposed_lineage'])
            if any(check[k]!=e[k] for k in ['evidence_id','timestamp_utc','timestamp_original','provider','channel','event_id','host','event_record_id','event_data']):
                errors['CANONICAL_REPLAY_DRIFT']+=1;continue
            fp=sha(json_bytes([e['provider'],e['channel'],e['host'],e['event_id'],e['timestamp_utc'],e['event_data']]))
            if fp in known:dups.append(e['evidence_id'])
            else:known.add(fp);members.append(e['evidence_id'])
            for field,value in e['event_data'].items():
                if SENSITIVE.search(field):privacy[field]+=1
                if isinstance(value,str) and CREDENTIAL.search(value):credential_occurrences+=1
        membership={'candidate_id':cid,'source_sha256':card['source_sha256'],'include_evidence_ids':sorted(members),
            'exclude_duplicate_evidence_ids':sorted(dups),'exclude_quarantine_count':card['quarantined'],
            'observed_min_utc':card['observed_min_utc'],'observed_max_utc':card['observed_max_utc'],
            'scope':'SOURCE_SCOPED_DEVELOPMENT_FRAGMENT_NOT_COMPLETE_ORIGINAL_INCIDENT',
            'partition':'train_only_unless_separately_reviewed_lineage_protocol','original_run_id':'UNKNOWN'}
        write_new(out/(cid+'-membership.json'),membership)
        flags=[]
        if card['quarantined']:flags.append('PARTIAL_SCHEMA_QUARANTINE')
        if credential_occurrences:flags.append('CREDENTIAL_LIKE_TEXT_REQUIRES_RESTRICTED_PRIVACY_REVIEW')
        if len({e['host'] for e in records})>1:flags.append('MULTI_HOST_SOURCE_SCOPE_REVIEW')
        if len(records)<5:flags.append('SMALL_FRAGMENT_NOT_INCIDENT')
        if errors:flags.append('TECHNICAL_REPLAY_FAILURE_HOLD')
        all_schema_errors+=sum(errors.values())
        row={'candidate_id':cid,'repository':meta['repository'],'revision':meta['revision'],'path':meta['payload'],
            'source_sha256':card['source_sha256'],'bytes':len(raw_file),'normalized_records':len(records),
            'proposed_unique_members':len(members),'duplicates_excluded':len(dups),'quarantine_excluded':card['quarantined'],
            'membership_sha256':sha((out/(cid+'-membership.json')).read_bytes()),'schema_replay_errors':dict(errors),
            'host_count':len({e['host'] for e in records}),'observed_min_utc':card['observed_min_utc'],'observed_max_utc':card['observed_max_utc'],
            'provider_event_counts':card['provider_event_counts'],'privacy_field_occurrence_counts':dict(privacy),
            'credential_like_occurrences_not_credential_values':credential_occurrences,'flags':flags,
            'root_license_basis':'Apache-2.0' if cid.startswith('V2-SP-') else 'GPL-3.0',
            'rights_limit':'PUBLIC_REPOSITORY_BASIS_NOT_PER_FILE_THIRD_PARTY_OWNERSHIP_CLEARANCE_NO_REDISTRIBUTION',
            'technical_disposition':'HOLD_TECHNICAL_FAILURE' if errors else ('AMBIGUOUS_PARTIAL_SCOPE_REVIEW' if card['quarantined'] else 'READY_FOR_SCOPED_DEVELOPMENT_OWNER_REVIEW'),
            'proposed_use':'LOCAL_ACADEMIC_TRAIN_DEVELOPMENT_ONLY_NOT_HELDOUT_CALIBRATION_OR_INDEPENDENT_RUN',
            'original_run_id':'UNKNOWN','qualified_independent_component':False,
            'actual_owner_rights_decision':None,'actual_owner_privacy_decision':None,'actual_owner_boundary_membership_decision':None,
            'actual_reviewer':None,'actual_reviewed_utc':None,'admission':'PENDING_ACTUAL_OWNER_ACTION'}
        rows.append(row)
    write_new(out/'batch-review.json',{'scope':'SOURCE_SPECIFIC_OWNER_ADMISSION_NOT_REPEAT_A_C_T','rows':rows,
        'human_actions_written':0,'technical_replay_errors':all_schema_errors,
        'proposed_rights_privacy_envelope':'RESTRICTED_LOCAL_ACADEMIC_USE_NO_RAW_OR_MODEL_UPLOAD_REDISTRIBUTION_RETENTION_THROUGH_2027_01_31',
        'original_run_unknown_development_only':True,'no_independent_lineage_or_full_incident_claim':True})
    lines=['# Dataset v2 — one batch source admission review','',
        'A/C/T is already approved. This worksheet asks ONLY actual source rights/privacy/boundary dispositions.',
        'Technical replay and proposed source membership are fixed by the per-source SHA256; no file is treated as an independent incident.',
        'Use is restricted local academic training/development, no upload/redistribution, retention through 2027-01-31; original run UNKNOWN, all train-only.',
        'Root licenses are a review basis, not third-party ownership clearance. Credential-like counts below are scanner flags, not extracted secrets.','',
        '| Source | Normalized / members | Host count | Exclusions | Privacy indicators | Technical disposition |',
        '|---|---|---:|---|---|---|']
    for r in rows:
        lines.append(f'| {r["candidate_id"]} | {r["normalized_records"]}/{r["proposed_unique_members"]} | {r["host_count"]} | dup{r["duplicates_excluded"]},quarantine{r["quarantine_excluded"]} | credential-like{r["credential_like_occurrences_not_credential_values"]} | {r["technical_disposition"]} |')
    lines+=['','## Actual owner response','',
        'For each listed source, supply ACCEPT / HOLD / REJECT for rights, privacy and the exact proposed boundary/membership. A compact batch reply may list source IDs sharing the same decision, with exceptions explicit.',
        'Reviewer must be real; receipt UTC is the actual response time. No independent human/source/run provenance is inferred from these decisions.',
        'For SP07, explicitly accept the normalized subset/exclusions or keep diagnostic-only; its 16 unsupported records remain immutable/quarantined.',
        'Inspect batch-review.json and the original source previews/raw evidence privately if necessary; do not paste logs or credentials into chat.']
    with (out/'batch-review.md').open('x',encoding='utf-8') as stream:stream.write('\n'.join(lines)+'\n')
    write_new(out/'manifest.json',{'files_sha256':file_pins(out),'created_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':sha(Path(__file__).read_bytes()),'actual_human_actions':0,'admission':False})
    print(json.dumps({'sources':len(rows),'technical_dispositions':dict(Counter(r['technical_disposition'] for r in rows)),
        'schema_replay_errors':all_schema_errors,'actual_admitted':0}))


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    run(p.parse_args().output)
