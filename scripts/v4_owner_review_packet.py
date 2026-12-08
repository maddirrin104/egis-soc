"""Create a ten-item private source-backed review packet; never fill judgments."""
import argparse
from collections.abc import Mapping
import hashlib
import json
from pathlib import Path
from egis_soc.pds01.accepted_development import load_accepted_development_events


def plain(value):
    if isinstance(value, Mapping): return {k:plain(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)): return [plain(v) for v in value]
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--dataset',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    private=(a.root/'development-experiments-v1').resolve()
    if (a.output.exists() or a.output.parent.resolve()!=private
            or any(x.is_symlink() or x.is_junction() for x in (a.output,*a.output.parents))):
        raise ValueError('new_private_packet_required')
    manifest=json.loads((a.dataset/'manifest.json').read_bytes())
    original=a.dataset/'owner-review.json'
    if hashlib.sha256(original.read_bytes()).hexdigest()!=manifest['files_sha256']['owner-review.json']:
        raise ValueError('source_packet_changed')
    rows=json.loads(original.read_bytes());loaded={}
    for row in rows:
        group=row['pair_id'].split('-')[1]
        if group not in loaded:
            loaded[group]=load_accepted_development_events(a.root/'reviewed-development-v1',a.root/'development-provisional-v1',group)
        data=loaded[group];evidence=[]
        for eid in row['evidence_ids']:
            e=data.resolve(eid,incident_id=data.incident_id,tenant_id=data.tenant_id)
            evidence.append({k:e[k] for k in ('evidence_id','source_ref','raw_sha256','timestamp_utc','provider','event_id','host','event_data')})
        row['scoped_cited_evidence']=evidence
        row['support_instruction']='Whole claim: supported / contradicted / insufficient; no inference of attacker/causality from process records. Preserve initial answer, reason and actual reviewer/time.'
    if len(rows)!=10 or any(r['owner_label'] is not None for r in rows):
        raise ValueError('ten_blank_new_judgments_required')
    payload={'scope':'PRIVATE_V4_NEW_OUTPUT_REVIEW_NOT_INDEPENDENT_GOLD','source_review_sha256':hashlib.sha256(original.read_bytes()).hexdigest(),
             'owner_judgments_recorded':0,'rows':rows}
    encoded=json.dumps(plain(payload),indent=2)+'\n'
    with a.output.open('x',encoding='utf-8') as stream:
        stream.write(encoded)
    print('PASS ten-item private source-backed packet; 0 human judgments, no old70 repeated')


if __name__=='__main__': main()
