"""Validate completed copies of the existing blind10 packet; never author labels."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from v4_research import sha
from nca_benchmark_v1 import write

JUDGMENT={'owner_label','reviewer','actual_review_utc','owner_reason'}


def validate(packet,completed):
    if packet['scope']!='PRIVATE_V4_NEW_OUTPUT_REVIEW_NOT_INDEPENDENT_GOLD':raise ValueError('review_scope')
    if len(packet['rows'])!=10 or len(completed['rows'])!=10:raise ValueError('exact_ten_required')
    if {k:v for k,v in packet.items() if k!='rows'}!={k:v for k,v in completed.items() if k!='rows'}:
        raise ValueError('packet_metadata_changed')
    done=0
    for original,row in zip(packet['rows'],completed['rows']):
        if {k:v for k,v in original.items() if k not in JUDGMENT}!={k:v for k,v in row.items() if k not in JUDGMENT}:
            raise ValueError('immutable_claim_evidence_or_order_changed')
        if row.get('owner_label') is None:
            if any(row.get(k) for k in JUDGMENT-{'owner_label'}):raise ValueError('partial_unattributed_judgment')
            continue
        if row['owner_label'] not in {'supported','contradicted','insufficient'}:raise ValueError('three_class_only')
        if not all(isinstance(row.get(k),str) and row[k].strip() for k in ('reviewer','actual_review_utc','owner_reason')):
            raise ValueError('attributed_reason_and_actual_time_required')
        t=datetime.fromisoformat(row['actual_review_utc'].replace('Z','+00:00'))
        if t.utcoffset() is None:raise ValueError('review_timezone_required')
        done+=1
    return {'scope':'OWNER_REVIEWED_DEVELOPMENT_NOT_INDEPENDENT_GOLD','reviewed_n':done,'denominator':10,
            'all36_human_reviewed':False,'remaining_n':10-done,
            'identity_authenticated':False,'saved36_references_changed':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('packet','completed','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--packet-sha256',required=True);a=p.parse_args()
    if sha(a.packet)!=a.packet_sha256:raise ValueError('blind_packet_hash_mismatch')
    if a.completed.resolve()==a.packet.resolve() and a.output.exists():raise ValueError('never_overwrite_packet')
    root=Path(__file__).resolve().parents[1]
    if a.output.resolve().is_relative_to(root) or a.output.exists():raise ValueError('private_create_only_receipt_required')
    result=validate(json.loads(a.packet.read_bytes()),json.loads(a.completed.read_bytes()))
    result.update(packet_sha256=sha(a.packet),completed_copy_sha256=sha(a.completed))
    write(a.output,result);print(json.dumps(result))
    raise SystemExit(0 if result['reviewed_n']==10 else 2)
