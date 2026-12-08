"""Fresh, source-bound A-development population, never independent gold.

Selection uses source schema/length and identity, not candidate predictions.
Existing reviewed/fixed-RQ2/V4/Phase2 records excluded; no B is opened.
"""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from transformers import AutoTokenizer
from egis_soc.development_v2 import MODEL_ID,MODEL_REVISION
from egis_soc.development_retrieval import _passage
from egis_soc.pds01.accepted_development import ACCEPTED_FILE_HASHES,load_reviewed_development_rows
from v4_phase2_research import load,make_request
from egis_soc.pds01.semantic_verifier_v1 import representation
from nca_benchmark_v1 import write
from v4_research import private_new,sha

ROOT=Path(__file__).resolve().parents[1]


def prepare(root,output):
    excluded=set();old_texts=set();parent=root/'development-experiments-v1'
    for group in ACCEPTED_FILE_HASHES:
        reviewed=load_reviewed_development_rows(root/'reviewed-development-v1',group)
        for row in (*reviewed.pairs,*reviewed.facts):excluded.update(row['evidence_ids'])
        old_texts.update(r['claim'] for r in reviewed.pairs)
    old_texts.update(c['claim'] for c in json.loads((ROOT/'experiments/nca_v1_20261202_01/cases.json').read_bytes()))
    for name in ('v4-aah-fresh-20261203-01','v4-compact-fresh-20261203-01','v4-compact-fallback-fresh-20261203-01'):
        folder=parent/name;m=json.loads((folder/'manifest.json').read_bytes())
        if sha(folder/'cases.json')!=m['files_sha256']['cases.json']:raise ValueError('exposed_archive_drift')
        for c in json.loads((folder/'cases.json').read_bytes()):
            excluded.update(c['parent_record_ids']);old_texts.add(c['claim'])
    rq2=json.loads((ROOT/'experiments/accelerated_research_20261202/rq2-summary.json').read_bytes())
    for name,digest in rq2['archive_manifest_sha256'].items():
        folder=parent/name
        if sha(folder/'manifest.json')!=digest:raise ValueError('rq2_drift')
        for c in json.loads((folder/'result.json').read_bytes())['s3']['final_claims']:excluded.update(c['citation_ids'])
    tok=AutoTokenizer.from_pretrained(MODEL_ID,revision=MODEL_REVISION,local_files_only=True,trust_remote_code=False)
    loaded={};rows=[];input_rows=[];audit=[]
    for group in ('S03','S08'):
        data=load(root,group);loaded[group]=data
        available=[e for e in data.events if e['evidence_id'] not in excluded and isinstance(e['event_data'].get('Image'),str)
                   and len(e['event_data']['Image'])<150 and e['event_data'].get('ProcessId') is not None]
        ordered=sorted(available,key=lambda e:(len(_passage(e)),e['evidence_id']))
        for stratum in ('short','long'):
            if stratum=='short':candidates=ordered
            else:
                candidates=[]
                for e in sorted(available,key=lambda e:e['evidence_id']):
                    if e['event_id']!=1:continue
                    length=len(tok(_passage(e),add_special_tokens=False)['input_ids'])
                    if 300<=length<=650:candidates.append(e)
                    if len(candidates)>=30:break
            a=candidates[0]
            b=next(e for e in candidates[1:] if e['timestamp_utc']!=a['timestamp_utc']
                   and str(e['event_data']['ProcessId'])!=str(a['event_data']['ProcessId']))
            excluded.update((a['evidence_id'],b['evidence_id']))
            aid,bid=a['evidence_id'],b['evidence_id'];image=a['event_data']['Image']
            at,bt=(datetime.fromisoformat(e['timestamp_utc'].replace('Z','+00:00')) for e in (a,b))
            if at.utcoffset() is None or bt.utcoffset() is None:raise ValueError('timezone_required')
            order,inverse=('before','after') if at<bt else ('after','before')
            prefix=f'Record {aid} from {a["source_ref"]}: '
            samples=[
              (prefix+f'Event {a["event_id"]} on host {a["host"]} recorded Image as "{image}".','supported','bound_field',[aid]),
              (f'The host named by this single event is "{a["host"]}".','supported','host_paraphrase',[aid]),
              (f'Record {aid} occurred {order} record {bid}.','supported','two_event_time',[aid,bid]),
              ('The first and second cited records have different ProcessId values.','supported','identity_relation',[aid,bid]),
              (prefix+f'Event {a["event_id"]} on host {a["host"]} recorded Image as phase3_absent_process.exe.','contradicted','bound_hard_negative',[aid]),
              (f'The Image value "{image}" is absent from the first cited record.','contradicted','negation',[aid,bid]),
              (f'Record {aid} occurred {inverse} record {bid}.','contradicted','inverse_time',[aid,bid]),
              ('The first and second cited records have the same ProcessId value.','contradicted','conflicting_identity_values',[aid,bid]),
              (f'The executable "{image}" completed a successful credential theft.','insufficient','unobserved_outcome',[aid]),
              ('Every logged and unlogged process in this incident was directed by one adversary.','insufficient','universal_unbounded_entity',[aid,bid]),
              ('No credentials were accessed anywhere during the entire incident interval.','insufficient','negative_missing_evidence',[aid,bid]),
              ('The first process caused the event described in the second record.','insufficient','unproven_causal_relationship',[aid,bid]),
            ]
            for claim,label,kind,ids in samples:
                if claim in old_texts:raise ValueError('exact_historical_claim_overlap')
                c={'pair_id':f'P3-{group}-{stratum}-{len(rows)+1:03d}','group':group,'claim':claim,
                   'parent_record_ids':ids,'reference':label,'kind':kind,'stratum':stratum,
                   'reference_status':'AI_AUTHORED_SOURCE_CONTRACT_NOT_GOLD','lineage_component':'PDS01_ALL',
                   'selection_use':'METHOD_SELECTION_DEVELOPMENT' if group=='S03' else 'WITHIN_LINEAGE_CHECK_NOT_INDEPENDENT_VALIDATION'}
                request=make_request(root,c,loaded)
                reps={m:representation(request,m) for m in ('original','compact')}
                # Detached approved canonical records; never write labels into model inputs.
                from egis_soc.pds01.evidence_nli_compact_v1 import plain
                input_rows.append({'pair_id':c['pair_id'],'group':group,'stratum':stratum,'kind':kind,
                    'incident_id':request.pair.incident_id,'tenant_id':request.pair.tenant_id,
                    'claim':claim,'evidence_ids':ids,'events':plain(request.data.events),
                    'representation_sha256':{m:sha_text(r.premise) for m,r in reps.items()}})
                audit.append({'pair_id':c['pair_id'],'reference':label,'contract':'SOURCE_FIELDS_AND_UTC_CHECKED_BY_AUTHOR_NOT_HUMAN_GOLD',
                    'opposing_ids_differ':str(a['event_data']['ProcessId'])!=str(b['event_data']['ProcessId']),
                    'time_order':order,'evidence_sufficiency':'CONSTRUCTED_REFERENCE_ONLY_REQUIRES_OWNER_SEMANTIC_REVIEW',
                    'token_lengths_current':{m:len(tok(r.premise,claim,truncation=False)['input_ids']) for m,r in reps.items()},
                    'model_input_metadata_warning':kind in {'two_event_time','inverse_time'} and 'ORIGINAL_OMITS_TOP_LEVEL_TIME'})
                rows.append(c)
    private_new(root,output)
    write(output/'cases.json',rows);write(output/'inputs.json',input_rows);write(output/'reference-audit.json',audit)
    write(output/'manifest.json',{'scope':'PHASE3_AUTHORIZED_A_METHOD_SELECTION_DEVELOPMENT_NOT_GOLD','n':len(rows),
        'class_counts':dict(Counter(c['reference'] for c in rows)),
        'strata_counts':dict(Counter(c['stratum'] for c in rows)),
        'evidence_records':len({eid for c in rows for eid in c['parent_record_ids']}),
        'independent_validation':False,'independent_gold':False,'lineage_components':['PDS01_ALL'],
        'historical_exposure':'Prior errors informed design; selected IDs and exact text excluded known reviewed/NCA/V4/Phase2/fixed-RQ2; semantic/other historic exposure not exhaustively excluded',
        'files_sha256':{p.name:sha(p) for p in output.iterdir()},'preparation_source_sha256':sha(Path(__file__))})
    print(json.dumps({'n':len(rows),'counts':dict(Counter(c['reference'] for c in rows)),
                      'length_ranges':{m:[min(r['token_lengths_current'][m] for r in audit),max(r['token_lengths_current'][m] for r in audit)] for m in ('original','compact')},'NOT_GOLD':True}))


def sha_text(text):
    import hashlib
    return hashlib.sha256(text.encode()).hexdigest()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();prepare(a.root,a.output)
