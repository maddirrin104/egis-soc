"""Opt-in natural-draft NCA S2/S3 pipeline, using actual Qwen archives or fresh generation.

Generation and retrieval are reused byte-for-byte by default. Fresh NLI and
claim-only local extraction run after the candidate lock. Repairs remain on the
unchanged structured path and never rewrite an original claim into support.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from types import SimpleNamespace

import pds01_actual_development as natural
from pds01_citation_replay import _source
from remediation_actual_v3 import _operational_inventory, _verify
from nca_benchmark_v1 import write,sha,verify_lock,RecordingNLI,evaluate,adapter_quality
from egis_soc.development.fusion import FusionPolicy
from egis_soc.development_v2 import NLIPair
from egis_soc.pds01.accepted_development import load_accepted_development_events,select_accepted_evidence
from egis_soc.pds01.development_runtime import AcceptedVerifierInput,AcceptedDevelopmentRetriever
from egis_soc.pds01.natural_claim_adapter_v1 import NaturalClaimAdapter,LocalExtractor
from egis_soc.summarization.generation import OllamaLocalBackend,GenerationConfig
from egis_soc.summarization.atomization import AtomizationFailure,_sentence_spans,_one_claim
from egis_soc.w8_actual import LocalOnlyNLIBackend,_split_cited_sentence


def atomize_draft(draft,ids,draft_id):
    """Reuse existing strict and inline-citation parsers; retain failed spans."""
    claims=[];failures=[]
    for start,end in _sentence_spans(draft):
        try:
            try:
                claims.append(_one_claim(draft,start,end,ids,draft_id))
            except AtomizationFailure as error:
                if str(error)!='CITATION_POSITION_UNRESOLVED': raise
                claims.extend(_split_cited_sentence(draft,start,end,ids,draft_id))
        except AtomizationFailure as error:
            # Preserve the WHOLE sentence as one compound candidate when its
            # inline citation boundaries cannot be atomized. Do not erase the
            # citations, split on guesses, or skip actual verification.
            markers=list(natural._MARKER.finditer(draft,start,end))
            cited=tuple(dict.fromkeys(item.strip() for marker in markers
                for item in marker.group()[1:-1].split(',')))
            if not cited or not set(cited)<=set(ids): cited=()
            failures.append({'pair_id':f'{draft_id}-UNPARSED-{start}',
                'text':draft[start:end],'span':[start,end], 'action':'abstain',
                'reason':str(error),'citation_ids':list(cited), 'interpretation':'UNPARSED_SENTENCE_NOT_ATOMIC_GOLD'})
    return tuple(claims),failures


def run(root,lock_path,archive,output,fresh=False):
    lock=json.loads(lock_path.read_bytes());verify_lock(lock)
    if output.parent.resolve()!=(root/'development-experiments-v1').resolve():
        raise ValueError('PRIVATE_CREATE_ONLY_OUTPUT_REQUIRED')
    source,archive_hash=_source(archive)
    output.mkdir(exist_ok=False)
    group=source['group']
    data=load_accepted_development_events(root/'reviewed-development-v1',root/'development-provisional-v1',group)
    scope={'incident_id':data.incident_id,'tenant_id':data.tenant_id}
    ids=tuple(source['retrieved_evidence_ids'])
    # Validate source retrieval remains the same; no extra NCA evidence advantage.
    hits=AcceptedDevelopmentRetriever(data).search(natural.QUERY,limit=5,**scope)
    if tuple(h.evidence_id for h in hits)!=ids: raise ValueError('RETRIEVAL_DRIFT')
    retrieved=tuple(data.resolve(eid,**scope) for eid in ids)
    generation=source['generation']
    if fresh:
        config=GenerationConfig(natural.MODEL_NAME,natural.MODEL_DIGEST,num_ctx=4096,num_predict=512)
        generator=OllamaLocalBackend();generation={}
        for mode,events in [('S0',tuple(data.events[:5])),('S1',retrieved)]:
            prompt=natural._prompt(events,mode=mode)
            reply=generator.generate(prompt,config)
            generation[mode]={'prompt':prompt,'draft_text':natural._draft(reply),
                'evidence_ids':[e['evidence_id'] for e in events],
                'prompt_tokens':reply.prompt_tokens,'output_tokens':reply.output_tokens}
    draft=generation['S1']['draft_text']
    write(output/'input.json',{'generation':generation,'source_manifest_sha256':archive_hash,
        'mode':'FRESH_QWEN' if fresh else 'ACTUAL_QWEN_ARCHIVE_REUSE',
        'candidate_lock_sha256':sha(lock_path.read_bytes())})
    backend=RecordingNLI(LocalOnlyNLIBackend());adapter=NaturalClaimAdapter(LocalExtractor())
    claims,failures=atomize_draft(draft,ids,'NCA-'+group)
    rows=[]
    candidates=list(claims)+[SimpleNamespace(claim_id=r['pair_id'],text=r['text'],
        citation_ids=tuple(r['citation_ids'])) for r in failures]
    for claim in candidates:
        cited=tuple(claim.citation_ids)
        if not cited:
            rows.append({'pair_id':claim.claim_id,'text':claim.text,'action':'abstain','reason':'UNCITED_CLAIM'})
            continue
        pair=NLIPair(claim.claim_id,data.incident_id,data.tenant_id,claim.text,cited)
        request=AcceptedVerifierInput.from_accepted_development(select_accepted_evidence(data,cited),pair,citation_ids=cited)
        row=evaluate(request,backend,adapter)
        out=row['arms']['nca_hybrid']
        row.update(text=claim.text,citation_ids=list(cited),action='keep' if out['prediction']=='supported' and not out['review_required'] else 'abstain')
        if claim.claim_id in {r['pair_id'] for r in failures}:
            row['atomization_status']='WHOLE_COMPOUND_SENTENCE_RETAINED_FOR_VERIFICATION'
        rows.append(row)
    kept=[r for r in rows if r['action']=='keep']
    fork={'draft_sha256':sha(draft.encode()),'retrieved_ids':list(ids),
        's2_kept_claim_ids':[r['pair_id'] for r in kept],'operational_inventory_status':'NOT_ACCESSED_S2'}
    write(output/'s2-fork.json',fork)
    inventory=_operational_inventory(retrieved)
    # Coverage from actually checked constraints, never from keyword occurrence.
    covered=set()
    for row in kept:
        for p in row['extraction']['propositions']:
            c=dict(p['constraints'])
            for fact in inventory:
                if c.get(fact.field)==fact.value and c.get('host')==fact.host and c.get('event_id')==str(fact.event_code):
                    if set(fact.evidence_ids)<=set(row['citation_ids']):
                        covered.add(fact)
    omissions=[p for p in inventory if p not in covered]
    repairs=[]
    # Existing bounded source-only repair; explicit separation from original drafts.
    for i,fact in enumerate(omissions[:2],1):
        checked=_verify(data,fact,f'NCA-{group}-REPAIR-{i}',backend,FusionPolicy())
        checked['repair_round']=i;repairs.append(checked)
    accepted=[r for r in repairs if r['action']=='keep']
    result={'group':group,'status':'PASS_EXECUTION_DEVELOPMENT_NOT_GOLD','original_claim_n':len(rows),
        'unparsed_sentence_n':len(failures),'original_claim_count_note':'Includes unresolved sentence candidates; no dropped text',
        's2_claims':rows,'s2_kept_n':len(kept),'omission_candidates_n':len(omissions),
        'repairs':repairs,'accepted_repairs_n':len(accepted),'final_claim_n':len(kept)+len(accepted),
        'final_original_claims':kept,'final_repair_claims':accepted,
        'common_s2_fork_sha256':sha((output/'s2-fork.json').read_bytes()),
        'adapter_quality':adapter_quality([r for r in rows if 'extraction' in r]),
        'prediction_counts':dict(Counter(r['arms']['nca_hybrid']['prediction'] for r in rows if 'arms' in r)),
        'review_n':sum(r['arms']['nca_hybrid']['review_required'] if 'arms' in r else True for r in rows),
        'nli':backend.records,'cfr':None,'ucr':None,'csa':None,
        'factual_gold':'NONE_VERDICTS_ARE_NOT_GOLD',
        'semantic_consistency':'Original kept text unchanged; finite grammar trace only, no independent emitted-claim judgment',
        'citation_validity_n':sum(set(r.get('citation_ids',()))<=set(ids) and bool(r.get('citation_ids')) for r in kept+accepted)}
    write(output/'result.json',result)
    with (output/'report.md').open('x',encoding='utf-8') as f:
        f.write('# NCA natural-draft development report\n\nNOT_GOLD; analyst review required.\n\n')
        for r in kept:f.write('- '+r['text']+'\n')
        for r in accepted:f.write('- '+r['claim_text']+' (source-only repair)\n')
        if not kept:f.write('\nNo original natural-language claim retained. Repairs do not demonstrate recovery of original semantics.\n')
    verify_lock(lock)
    write(output/'manifest.json',{'status':result['status'],
        'file_sha256':{p.name:sha(p.read_bytes()) for p in output.iterdir() if p.is_file()},
        'source_sha256':lock['source_sha256']})
    print(json.dumps({k:result[k] for k in ('group','original_claim_n','s2_kept_n','accepted_repairs_n','final_claim_n','review_n')}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','lock','archive','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--fresh',action='store_true')
    a=p.parse_args();run(a.root,a.lock,a.archive,a.output,a.fresh)
