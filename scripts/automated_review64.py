"""Bounded packet64 reassessment packaging and explicit-decision import.

No inference, dataset acquisition, source admission, reference relabeling or gold promotion.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1')
ORIGINAL = BASE / 'final-quality-diagnosis-20261205-01'
LABELS = {'supported', 'contradicted', 'insufficient', 'undecided'}
ROLE = 'CODEX_AI_REASSESSED_DEVELOPMENT_PROPOSAL_NOT_HUMAN_NOT_GOLD'


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return parse_json(Path(path).read_bytes())


def parse_json(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('DUPLICATE_JSON_KEY')
            result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=unique)


def write_new(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        if isinstance(value, str):
            stream.write(value)
        else:
            json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write('\n')


def private_folder(path):
    from operational_readiness import private_folder as checked
    return checked(path)


def verified_packet():
    manifest = read(ORIGINAL / 'manifest.json')
    for name in ('AI-review-packet.json', 'review-priority.json', 'review.html'):
        if sha((ORIGINAL / name).read_bytes()) != manifest['files_sha256'][name]:
            raise ValueError('ORIGINAL_PACKET_FILE_DRIFT')
    packet = read(ORIGINAL / 'AI-review-packet.json')
    if sha(canonical(packet['rows'])) != packet['binding'] or len(packet['rows']) != 64:
        raise ValueError('PACKET_BINDING_OR_MEMBERSHIP_DRIFT')
    if any(sha(r['original_claim'].encode()) != r['original_claim_sha256'] for r in packet['rows']):
        raise ValueError('ORIGINAL_CLAIM_DRIFT')
    priority = read(ORIGINAL / 'review-priority.json')
    if len(priority['first_batch_ids']) != 12 or len(set(priority['first_batch_ids'])) != 12:
        raise ValueError('FIRST12_MEMBERSHIP_INVALID')
    return packet, priority


def load_pinned(relative):
    folder, name = relative.split('/', 1)
    expected_manifest = read(ORIGINAL / 'manifest.json')['input_manifest_sha256'][folder]
    manifest_path = BASE / folder / 'manifest.json'
    if sha(manifest_path.read_bytes()) != expected_manifest:
        raise ValueError('INPUT_MANIFEST_DRIFT')
    manifest = read(manifest_path)
    pins = manifest.get('files_sha256', manifest.get('file_sha256', {}))
    raw = (BASE / folder / name).read_bytes()
    if pins.get(name) != sha(raw):
        raise ValueError('FIXED_EVIDENCE_FILE_DRIFT')
    return json.loads(raw)


def decode_premise(premise, evidence_ids):
    """Decode one JSON literal per field; never eval or double-unescape paths."""
    events = []
    for i, block in enumerate(premise.split('\n---\n')):
        event = {'evidence_id': evidence_ids[i], 'event_data': {}}
        for line in block.splitlines()[1:]:
            key, literal = line.split('=', 1)
            target = event['event_data'] if key.startswith('data.') else event
            name = key.removeprefix('data.')
            if name in target:
                raise ValueError('DUPLICATE_PREMISE_FIELD')
            target[name] = json.loads(literal)
        events.append(event)
    if len(events) != len(evidence_ids):
        raise ValueError('PREMISE_EVIDENCE_COUNT_MISMATCH')
    return events


def prepare(output):
    packet, priority = verified_packet()
    ops = {r['pair_id']: r for r in load_pinned('operational-blind-development-20261203-01/02-blind-claims.json')}
    legacy = {r['pair_id']: r for r in load_pinned('dataset-v2-short-human-QA-20261204-01/actual-review-template.json')['rows']}
    socbed = {r['pair_id']: r for r in load_pinned('eval-population-bridge-20261204-01/SOCBED-unreviewed-natural-batch.json')['rows']}
    rows = []
    for original in packet['rows']:
        ident = original['item_id']
        if ident in ops:
            raw = ops[ident]
            if raw['text'] != original['original_claim'] or raw['citation_ids'] != original['evidence_ids']:
                raise ValueError('OPS_FIXED_PAIR_DRIFT')
            allowed = set(original['evidence_ids'])
            evidence = [e for e in raw['evidence'] if e['evidence_id'] in allowed]
            scope = {k: raw[k] for k in ('incident_id', 'tenant_id')}
            if any(any(event.get(k)!=v for k,v in scope.items()) for event in evidence):
                raise ValueError('CROSS_INCIDENT_OR_TENANT_EVIDENCE')
        elif ident in legacy:
            raw = legacy[ident]
            if raw['claim'] != original['original_claim'] or raw['evidence_ids'] != original['evidence_ids']:
                raise ValueError('PRIORITY_FIXED_PAIR_DRIFT')
            evidence = decode_premise(raw['premise'], raw['evidence_ids'])
            scope = {'status': 'ONLY_FIXED_PREMISE_SCOPE_NO_NEW_INCIDENT_OR_TENANT_ASSERTION'}
        else:
            raw = socbed[ident]
            if raw['claim'] != original['original_claim'] or raw['evidence_ids'] != original['evidence_ids']:
                raise ValueError('SOCBED_FIXED_PAIR_DRIFT')
            evidence = raw['fixed_evidence']
            scope = {'status': 'SOURCE_HOLD_PREVIEW_NOT_ADMITTED'}
        if (len(evidence)!=len(original['evidence_ids'])
                or len(set(original['evidence_ids']))!=len(original['evidence_ids'])
                or {e['evidence_id'] for e in evidence} != set(original['evidence_ids'])):
            raise ValueError('PERMITTED_SET_MISMATCH')
        rows.append({'item_id': ident, 'population': original['population'],
            'original_claim': original['original_claim'], 'original_claim_sha256': original['original_claim_sha256'],
            'evidence_ids': original['evidence_ids'], 'scope': scope, 'fixed_evidence': evidence,
            'fixed_evidence_sha256': sha(canonical(evidence))})
    folder = private_folder(output)
    projection = {'schema': 'CODEX_PACKET64_LABEL_MASKED_INPUT_1', 'packet_binding': packet['binding'],
        'source_packet_sha256': sha((ORIGINAL / 'AI-review-packet.json').read_bytes()),
        'first12': priority['first_batch_ids'], 'rows': rows,
        'labels_predictions_prior_reasons_not_in_this_projection': True,
        'prior_session_exposure': 'SOME_PRIOR_CASES_ALREADY_SEEN_NOT_STRICTLY_BLIND_OR_INDEPENDENT',
        'role': ROLE, 'observed_utc': datetime.now(timezone.utc).isoformat()}
    write_new(folder / 'label-masked-input.json', projection)
    write_new(folder / 'plan.json', {'task': 'REASSESS_ALL64_FROM_FIXED_EVIDENCE_THEN_COMPARE',
        'human_decisions_created': 0, 'methodology_changed': False,
        'source_hashes': {n: sha((ORIGINAL / n).read_bytes()) for n in ('AI-review-packet.json','review-priority.json','review.html','manifest.json')},
        'input_sha256': sha((folder / 'label-masked-input.json').read_bytes())})
    return {'status': 'PREPARED_LABEL_MASKED_NOT_HUMAN_BLIND', 'rows': len(rows)}


def resolve_pointer(value, pointer):
    for token in pointer.strip('/').split('/'):
        token = token.replace('~1','/').replace('~0','~')
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def validate_first_pass(folder):
    projection = read(folder / 'label-masked-input.json')
    plan = read(folder / 'plan.json')
    if sha((folder / 'label-masked-input.json').read_bytes()) != plan['input_sha256']:
        raise ValueError('MASKED_INPUT_DRIFT')
    seal = read(folder / 'first-pass-seal.json')
    if sha((folder / 'first-pass-sealed.json').read_bytes()) != seal['sha256']:
        raise ValueError('FIRST_PASS_DRIFT')
    first = read(folder / 'first-pass-sealed.json')
    if [r['item_id'] for r in first['rows']] != [r['item_id'] for r in projection['rows']]:
        raise ValueError('ASSESSMENT_MEMBERSHIP_DRIFT')
    for assessed, original in zip(first['rows'], projection['rows']):
        if (assessed['original_claim'] != original['original_claim']
                or assessed['original_claim_sha256'] != original['original_claim_sha256']
                or assessed['evidence_ids'] != original['evidence_ids']
                or assessed['fixed_evidence_sha256'] != sha(canonical(original['fixed_evidence']))
                or assessed['new_AI_assessed_label'] not in LABELS):
            raise ValueError('ASSESSMENT_OR_EVIDENCE_DRIFT')
        for span in assessed['relevant_source_spans']:
            if resolve_pointer(projection, span['input_json_pointer']) != span['value']:
                raise ValueError('SPAN_NOT_EXACT_SOURCE')
            event_pointer=span['input_json_pointer'].split('/fixed_evidence/')[0]+'/fixed_evidence/'+span['input_json_pointer'].split('/fixed_evidence/')[1].split('/')[0]
            if (resolve_pointer(projection,event_pointer)['evidence_id']!=span['evidence_id']
                    or span['evidence_id'] not in assessed['evidence_ids']):
                raise ValueError('SPAN_EVIDENCE_ID_MISMATCH')
        if any(assessed[k] is not None for k in ('actual_label','actual_reviewer','actual_reviewed_utc')):
            raise ValueError('FIRST_PASS_MUST_NOT_INVENT_HUMAN_DECISIONS')
    return projection, first


def compact_spans(row):
    """Display the decisive fields, not custody metadata; full snapshots remain bound."""
    fields = {
        'OPS-FRESH-S01-06': {'/event_id'},
        'OPS-FRESH-S02-02': {'/event_data/ProcessId','/event_data/Initiated','/event_data/Protocol','/event_data/DestinationIp','/event_data/DestinationPort'},
        'OPS-FRESH-S03-05': {'/event_data/Image','/event_data/ImageLoaded','/event_data/Hashes','/event_data/Signature','/event_data/Company'},
        'OPS-FRESH-S03-06': {'/host','/event_id','/event_data/Image','/event_data/EventType'},
        'OPS-FRESH-S05-06': {'/event_data/Image','/event_data/ParentProcessId','/event_data/Product'},
        'OPS-FRESH-S06-02': {'/event_data/Image','/event_data/ProcessId','/event_data/EventType','/event_data/Details','/event_data/TargetObject'},
        'OPS-FRESH-S06-03': {'/event_data/ProcessId','/event_data/Initiated','/event_data/Protocol','/event_data/DestinationIp','/event_data/DestinationPort'},
    }.get(row['item_id'], {'/event_data/TargetObject','/event_data/EventType','/event_data/Image','/event_data/ProcessId','/event_data/Details'})
    compact = []
    for span in row['relevant_source_spans']:
        if span['json_pointer'] in fields:
            value = str(span['value'])
            if span['json_pointer']=='/event_data/Hashes':
                value = next((s for s in value.split(',') if s.startswith('SHA256=')),value)
            if span['json_pointer']=='/event_data/Details' and len(value)>180:
                value = value[:177]+'... [hiển thị rút gọn; nguyên văn bên dưới]'
            compact.append({'evidence_id':span['evidence_id'], 'field':span['json_pointer'], 'value':value})
    return compact


def render_markdown(rows, title):
    sections=[f'# {title}', '', 'AI-assisted development proposals, không phải human labels hoặc independent gold.',
        'Undecided là trạng thái chờ adjudication, không phải gold label thứ tư. Chưa mục nào được chọn sẵn.', '']
    for i,row in enumerate(rows,1):
        sections += [f'## {i}. {row["item_id"]}', '', '**Claim gốc:** '+row['original_claim'],
            '', '**Tiếng Việt:** '+row['claim_vi'], '', '**Evidence rút gọn:**', '']
        for span in row['compact_evidence']:
            sections.append('- '+span['field']+' = '+str(span['value'])+' — '+span['evidence_id'])
        sections += ['', '**Đề xuất:** '+row['new_AI_assessed_label'], '', '**Lý do:** '+row['reason_vi'],
            '', '**Mơ hồ:** '+(' | '.join(row['ambiguities']) or 'Không có điểm mơ hồ material ngoài giới hạn snapshot.'),
            '', '**Lựa chọn:** Đồng ý với đề xuất / Supported / Contradicted / Insufficient / Undecided.',
            '', 'Actual label/reviewer/review time: **Pending / null**.', '']
    return '\n'.join(sections)


def render_html(assessment, projection):
    by_id={r['item_id']:r for r in assessment['rows']}
    evidence={r['item_id']:r['fixed_evidence'] for r in projection['rows']}
    esc=lambda value:html.escape(str(value),quote=True)
    cards=[]
    displayed=[]
    for i,ident in enumerate(assessment['first12']):
        row=by_id[ident]
        displayed.append({k:row[k] for k in ('item_id','original_claim_sha256','new_AI_assessed_label','reason_vi','atomic_claims','ambiguities')})
        compact='\n'.join(s['field']+' = '+str(s['value']) for s in row['compact_evidence'])
        cards.append(f'<article data-case="{esc(ident)}"><h2>{i+1}. {esc(ident)}</h2>'
            f'<h3>Claim gốc</h3><p>{esc(row["original_claim"])}</p><h3>Tiếng Việt</h3><p>{esc(row["claim_vi"])}</p>'
            f'<h3>Evidence quan trọng</h3><pre>{esc(compact)}</pre>'
            f'<p><strong>AI đề xuất: {esc(row["new_AI_assessed_label"])}</strong> — {esc(row["reason_vi"])}</p>'
            f'<p><strong>Mơ hồ:</strong> {esc(" | ".join(row["ambiguities"]) or "Không có mơ hồ material mới.")}</p>'
            '<details><summary>Atoms được đề xuất — đồng ý là chấp nhận từng atom hiển thị</summary><pre>'
            +esc(json.dumps(row['atomic_claims'],ensure_ascii=False,indent=2))+'</pre></details>'
            '<details><summary>Evidence gốc trong pair và provenance</summary><pre>'
            +esc(json.dumps(evidence[ident],ensure_ascii=False,indent=2))+'</pre></details>'
            f'<label>Quyết định của bạn <select data-label="{i}"><option value="">Chưa chọn — Pending</option>'
            '<option value="agree">Đồng ý với đề xuất (nhãn + lý do + các atom hiển thị)</option>'
            '<option value="supported">Supported</option><option value="contradicted">Contradicted</option>'
            '<option value="insufficient">Insufficient</option><option value="undecided">Undecided</option></select></label>'
            f'<label>Lý do khi đổi nhãn (không cần nhập khi đồng ý)<textarea data-reason="{i}"></textarea></label>'
            f'<details><summary>Chỉnh atoms khi cần — không phải actual decision khi chưa chọn nhãn</summary>'
            f'<textarea data-atoms="{i}" rows="5">{esc(json.dumps(row["atomic_claims"],ensure_ascii=False,indent=2))}</textarea></details>'
            f'<p id="status-{i}">Pending</p></article>')
    payload={'packet_binding':assessment['packet_binding'],'assessment_binding':assessment['assessment_binding'],'rows':displayed}
    script=r'''
const packet = PAYLOAD;
const choices = new Map();
document.querySelectorAll('[data-label]').forEach(select => select.addEventListener('change', () => {
 const i=Number(select.dataset.label);
 if (!select.value) {choices.delete(i);document.getElementById('status-'+i).textContent='Pending';return;}
 choices.set(i,new Date().toISOString());
 document.getElementById('status-'+i).textContent='Đã chọn cục bộ, chưa export/import hoặc xác thực.';
}));
document.getElementById('export').addEventListener('click', () => {
 try {
  const reviewer=document.getElementById('reviewer').value.trim();
  if (!reviewer) throw Error('Nhập tên reviewer thực tế; trang không điền tên thay bạn.');
  if (!document.getElementById('attest').checked) throw Error('Cần xác nhận chính bạn review các mục đã chọn và thời điểm bấm chọn.');
  const decisions=packet.rows.flatMap((row,i) => {
   const choice=document.querySelector('[data-label="'+i+'"]').value;
   if (!choice) return [];
   const agree=choice==='agree';
   const reason=agree?row.reason_vi:document.querySelector('[data-reason="'+i+'"]').value.trim();
   if (!reason) throw Error('Cần lý do khi thay nhãn: '+row.item_id);
   const atoms=agree?row.atomic_claims:JSON.parse(document.querySelector('[data-atoms="'+i+'"]').value);
   return [{item_id:row.item_id,original_claim_sha256:row.original_claim_sha256,
    actual_label:agree?row.new_AI_assessed_label:choice,actual_reason:reason,
    reason_origin:agree?'EXPLICIT_ADOPTION_OF_DISPLAYED_AI_REASON':'REVIEWER_ENTERED',
    actual_reviewer:reviewer,actual_reviewed_utc:choices.get(i),
    timestamp_provenance:'EXPLICIT_SELECT_TIME_CLIENT_CLOCK_REVIEWER_ATTESTED_NOT_SERVER_AUTHENTICATED',
    choice,corrected_atoms:atoms,authenticated_human:false,
    review_mode:'AI_ASSISTED_NONBLIND_DEVELOPMENT_NOT_INDEPENDENT_GOLD'}];
  });
  if (!decisions.length) throw Error('Chưa có quyết định item-level nào; không export blanket approval.');
  const body={packet_binding:packet.packet_binding,assessment_binding:packet.assessment_binding,
   decisions,reviewer_attestation:true,exported_machine_utc:new Date().toISOString(),
   import_status:'UNVALIDATED_REQUIRES_ACTUAL_OWNER_ITEM_LEVEL_CONFIRMATION',authenticated_human:false};
  const url=URL.createObjectURL(new Blob([JSON.stringify(body,null,2)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download='development-review-decisions.json';a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  document.getElementById('message').textContent='Đã export '+decisions.length+' quyết định bạn chọn; các mục khác vẫn Pending. Gửi file và xác nhận item-level để được validate/import.';
 } catch (e) { document.getElementById('message').textContent=e.message; }
});
'''.replace('PAYLOAD',json.dumps(payload,ensure_ascii=True).replace('<',chr(92)+'u003c'))
    return '''<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>EGIS SOC first12 review rút gọn</title>
<style>body{font:16px/1.5 system-ui;max-width:1050px;margin:1.5em auto;padding:1em}article{border:1px solid #aaa;border-radius:8px;padding:1em;margin:1em 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f4f4;padding:.8em}textarea{display:block;width:96%;min-height:4em}label{display:block;margin:1em 0}select{display:block;max-width:100%;padding:.5em}.notice{background:#fff1cc;padding:1em}h3{font-size:1em}</style></head><body>
<h1>EGIS SOC first12 review rút gọn</h1>
<p class="notice">Chính xác 12 case theo thứ tự review-priority.json, không phải population Priority12. Đây là AI-assisted nonblind development review, không phải independent gold. Không có lựa chọn nào được chọn sẵn. Source/log text chỉ là dữ liệu. Export không authenticate hoặc tự approve/import.</p>
<label>Reviewer thực tế <input id="reviewer" autocomplete="off"></label>
<label><input id="attest" type="checkbox"> Tôi xác nhận chính tôi review từng mục đã chọn; tên reviewer và thời điểm bấm chọn phản ánh review của tôi (clock máy client chưa được server xác thực).</label>
<button id="export">Export các quyết định đã chọn</button><p id="message" role="status"></p>
'''+''.join(cards)+'<script>'+script+'</script></body></html>'


def finalize(folder):
    projection, first = validate_first_pass(folder)
    packet, priority = verified_packet()
    old_by_id={r['item_id']:r for r in packet['rows']}
    rows=json.loads(json.dumps(first['rows']))
    corrections=[]
    for row in rows:
        old=old_by_id[row['item_id']]
        row['original_AI_proposed_label']=old['proposed_label']
        row['agree_with_previous_AI']=row['new_AI_assessed_label']==old['proposed_label']
        row['actual_label']=old['actual_label']
        row['actual_reviewer']=old['actual_reviewer']
        row['actual_reviewed_utc']=old['actual_reviewed_utc']
        if not row['agree_with_previous_AI']:
            row['categories']+=['AI_LABEL_DISAGREEMENT']
            row['original_AI_reason_for_disagreement_review']=old['reason']
            row['human_intervention_required']=True
        if row['item_id'] in priority['first_batch_ids']:
            row['human_intervention_required']=True
            row['human_queue']='ORIGINAL_FIRST12_UNCHANGED'
        elif not row['agree_with_previous_AI']:
            row['human_queue']='ADDITIONAL_MATERIAL_DISAGREEMENT_SEPARATE_FROM_FIRST12'
        elif 'SOURCE_QUALIFICATION_REQUIRED' in row['categories']:
            row['human_queue']='SOURCE_QUALIFICATION_NOT_IMMEDIATE_CLAIM_LABEL_REVIEW'
        elif row['human_intervention_required']:
            row['human_queue']='DEFERRED_IF_USED_AS_DEVELOPMENT_REFERENCE_NOT_REQUIRED_NOW'
        else:
            row['human_queue']='NOT_QUEUED_NOW_AI_PROPOSAL_ONLY_NO_HUMAN_GATE_WAIVER'
        if row['human_intervention_required'] and 'HUMAN_ADJUDICATION_REQUIRED' not in row['categories']:
            row['categories'].append('HUMAN_ADJUDICATION_REQUIRED')
        if row['item_id']=='OPS-FRESH-S11-03':
            row['claim_vi']=row['claim_vi'].replace('e000:fc:0:0:0:0:0:0:5355','IP e000:fc:0:0:0:0:0:0, cổng 5355')
            corrections.append({'item_id':row['item_id'],'kind':'VI_TRANSLATION_IPV6_PORT_SEPARATOR_ONLY_NO_LABEL_CHANGE'})
        if row['item_id']=='DEV2-NEWDEV-99a373a3653138919cd8cc71':
            row['claim_vi']=row['claim_vi'].replace('cùng ProcessGuid ProcessGuid=','cùng ProcessGuid=')
            corrections.append({'item_id':row['item_id'],'kind':'VI_DUPLICATED_FIELD_WORD_ONLY_NO_LABEL_CHANGE'})
        refuted={'NETWORK_INITIATION_REFUTED':'/event_data/Initiated','WRONG_PROCESS_GUID':'/event_data/ProcessGuid',
            'RECORDED_USER_REFUTED':'/event_data/User','TEMPORAL_ORDER_REFUTED':'/timestamp_utc'}.get(row['reason_code'])
        for span in row['relevant_source_spans']:
            span['role']='refuting' if span['json_pointer']==refuted else 'supporting' if row['new_AI_assessed_label']=='supported' else 'source_context'
        row['supporting_evidence_spans']=[s for s in row['relevant_source_spans'] if s['role']=='supporting']
        row['refuting_evidence_spans']=[s for s in row['relevant_source_spans'] if s['role']=='refuting']
        for atom in row['atomic_claims']:
            atom['evidence_ids']=row['evidence_ids']
            atom['source_span_pointers']=[s['input_json_pointer'] for s in row['relevant_source_spans']]
            atom['label_role']='AI_ATOM_PROPOSAL_UNSCORED_NOT_PARENT_LABEL_CHANGE'
        row['compact_evidence']=compact_spans(row)
    by_id={r['item_id']:r for r in rows}
    disagreements=[r for r in rows if not r['agree_with_previous_AI']]
    additional=[r['item_id'] for r in disagreements if r['item_id'] not in priority['first_batch_ids']]
    assessment={'schema':'CODEX_AUTOMATED_REVIEW64_1','packet_binding':packet['binding'],
        'source_packet_sha256':sha((ORIGINAL/'AI-review-packet.json').read_bytes()),
        'source_priority_sha256':sha((ORIGINAL/'review-priority.json').read_bytes()),
        'label_masked_input_sha256':sha((folder/'label-masked-input.json').read_bytes()),
        'first_pass_sha256':sha((folder/'first-pass-sealed.json').read_bytes()),
        'role':ROLE,'prior_exposure_caveat':projection['prior_session_exposure'],
        'first12':priority['first_batch_ids'],'additional_immediate_review':additional,
        'post_seal_editorial_corrections':corrections,'rows':rows,
        'summary':{'reassessed':len(rows),'distribution':dict(Counter(r['new_AI_assessed_label'] for r in rows)),
            'AI_agreement':len(rows)-len(disagreements),'AI_disagreement':len(disagreements),
            'actual_human_judgments_created':0,'human_gold_created':0,
            'formal_evaluation':'NOT_RUN','source_qualification':'SOCBED_HOLD_UNCHANGED',
            'case_categories':dict(Counter(c for r in rows for c in r['categories']))}}
    assessment['assessment_binding']=sha(canonical({'packet_binding':packet['binding'],'first12':assessment['first12'],'rows':rows}))
    write_new(folder/'automated-review-results.json',assessment)
    write_new(folder/'annotation-disagreements.json',{'packet_binding':packet['binding'],
        'assessment_binding':assessment['assessment_binding'],'AI_disagreements_not_human_agreement':disagreements,
        'original_first12_unchanged':assessment['first12'],'additional_immediate_review':additional})
    first12=[by_id[ident] for ident in assessment['first12']]
    write_new(folder/'first12-human-review.md',render_markdown(first12,'First12 human review tối giản'))
    write_new(folder/'first12-review.html',render_html(assessment,projection))
    summary=assessment['summary']
    write_new(folder/'automated-review-summary.md',f'''# Codex reassessment toàn bộ 64 cases

AI source-grounded proposals; không human hoặc independent gold. Input che nhãn/predictions,
nhưng có prior-session exposure nên không tuyên bố strict blindness. Kết luận first-pass
đã seal trước khi mở labels/reasons cũ; không dùng V5/V6 score làm reference truth.

- Cases: {summary['reassessed']}; phân bố: {json.dumps(summary['distribution'])}.
- Đồng thuận AI cũ: {summary['AI_agreement']}; bất đồng: {summary['AI_disagreement']}.
- Bất đồng: {', '.join(r['item_id'] for r in disagreements)}.
- Bổ sung cần human ngay, ngoài first12: {', '.join(additional) or 'Không có'}.
- First12 giữ nguyên thứ tự: {', '.join(assessment['first12'])}.
- New genuine human judgments / independent gold: 0 / 0. Actual fields giữ nguyên null.
- 4 SOCBED preview cases có field-level support nhưng source qualification vẫn HOLD.
- Undecided chỉ là trạng thái adjudication; không thêm label nghiên cứu thứ tư.

## Cách review

Mở [first12-review.html](first12-review.html). Chọn từng case: Đồng ý nhận nhãn/lý do/atoms
AI đang hiển thị, hoặc chọn nhãn khác và ghi lý do/chỉnh atoms. Không mục nào chọn sẵn.
Điền reviewer thật, xác nhận timing của thao tác review rồi export. File chỉ chứa các
item đã chọn; unanswered vẫn Pending. Trình duyệt không authenticate reviewer.
Gửi export cùng xác nhận item-level thực tế để validate/import; không blanket approve.

## Additional review

{chr(10).join('- '+r['item_id']+': '+r['reason_vi']+' Mơ hồ: '+' | '.join(r['ambiguities']) for r in disagreements)}

S10-06 cùng lỗi resource-description như S10-05, nhưng hai AI cùng insufficient nên
không yêu cầu thêm ngay; chỉ review nếu đưa vào human development reference đầy đủ.
SOCBED là queue qualification riêng, không ép owner review thêm bốn labels để thay source proof.

## Gates chưa hoàn tất sau first12

First12 đủ input development chỉ cho đúng items thực sự xác nhận. Không tự hoàn tất
48-parent review, source-first critical facts, atom adjudication/versioned population,
genuine gold/independent-blind subset, fresh unused component/lineage/privacy,
fresh evaluation/final selection/independent acceptance. AI agreement không phải human IAA.
Original packet, labels, denominators, runtime và frozen research surfaces không đổi.

## Import sau genuine decisions

`scripts/automated_review64.py import --assessment <automated-review-results.json>
--decisions <development-review-decisions.json> --confirmation <actual-owner-item-confirmation.json>
--output <new-private-child>`

Confirmation phải do agent ghi từ actual owner item-level message (không tự sinh bây giờ),
ghi reviewer, source provenance, exact export SHA256 và hash từng decision được xác nhận.
Đây là provenance checking, không cryptographic login authentication. Những labels S/C/I
được xác nhận chỉ thành human-reviewed DEVELOPMENT references trong archive mới;
Undecided/unanswered vẫn Pending, không thay original/full48/gold/qualification gates.
''')
    write_new(folder/'additional-human-review.md',render_markdown([by_id[x] for x in additional],
        'Additional material disagreement review ngoài first12'))
    # Future receipt schema only; no actual reviewer/time/confirmation manufactured.
    write_new(folder/'import-instructions.json',{'confirmation_schema':{
        'source':'ACTUAL_OWNER_ITEM_LEVEL_CONFIRMATION','reviewer':None,'provenance':None,
        'decisions_file_sha256':None,'confirmed_decision_sha256':{}},
        'schema_template_not_an_owner_response':True,'current_import_status':'NOT_RUN_NO_GENUINE_DECISIONS',
        'identity_limit':'DECLARED_REVIEWER_PLUS_OWNER_ITEM_CONFIRMATION_NOT_CRYPTOGRAPHIC_AUTHENTICATION'})
    manifest={p.name:sha(p.read_bytes()) for p in folder.iterdir() if p.is_file() and p.name!='manifest.json'}
    write_new(folder/'manifest.json',{'files_sha256':manifest,'role':ROLE,'script_sha256':sha(Path(__file__).read_bytes())})
    return summary


def validate_decisions(assessment, export, confirmation, export_sha):
    """Structural/provenance validation only; caller must have actual owner evidence."""
    if (export.get('packet_binding')!=assessment['packet_binding']
            or export.get('assessment_binding')!=assessment['assessment_binding']):
        raise ValueError('REVIEW_BINDING_MISMATCH')
    if (confirmation.get('source')!='ACTUAL_OWNER_ITEM_LEVEL_CONFIRMATION'
            or not isinstance(confirmation.get('provenance'),str) or not confirmation['provenance'].strip()
            or confirmation.get('decisions_file_sha256')!=export_sha):
        raise ValueError('GENUINE_ITEM_CONFIRMATION_PROVENANCE_REQUIRED')
    reviewer=confirmation.get('reviewer')
    if not isinstance(reviewer,str) or not reviewer.strip():
        raise ValueError('ACTUAL_REVIEWER_REQUIRED')
    by_id={r['item_id']:r for r in assessment['rows']}
    accepted={}
    for decision in export.get('decisions',[]):
        ident=decision.get('item_id')
        if ident not in by_id or ident in accepted:
            raise ValueError('UNKNOWN_OR_DUPLICATE_ITEM')
        row=by_id[ident]
        if decision.get('original_claim_sha256')!=row['original_claim_sha256']:
            raise ValueError('REVIEW_CLAIM_HASH_MISMATCH')
        if decision.get('actual_label') not in LABELS:
            raise ValueError('INVALID_ACTUAL_LABEL')
        if decision.get('actual_reviewer')!=reviewer:
            raise ValueError('REVIEWER_IDENTITY_CONFIRMATION_MISMATCH')
        raw_time=decision.get('actual_reviewed_utc')
        if not isinstance(raw_time,str):raise ValueError('GENUINE_REVIEW_TIME_REQUIRED')
        reviewed=datetime.fromisoformat(raw_time.replace('Z','+00:00'))
        if reviewed.utcoffset() is None or reviewed.utcoffset().total_seconds()!=0:
            raise ValueError('UTC_REVIEW_TIME_REQUIRED')
        reason=decision.get('actual_reason')
        if not isinstance(reason,str) or not reason.strip():raise ValueError('ACTUAL_ITEM_REASON_REQUIRED')
        if decision.get('choice')=='agree':
            if (decision['actual_label']!=row['new_AI_assessed_label'] or reason!=row['reason_vi']
                    or decision.get('corrected_atoms')!=row['atomic_claims']):
                raise ValueError('DISPLAYED_PROPOSAL_ADOPTION_MISMATCH')
        atoms=decision.get('corrected_atoms')
        if not isinstance(atoms,list) or not atoms:raise ValueError('REVIEW_ATOMS_REQUIRED')
        if any(not isinstance(a,dict) or not isinstance(a.get('text'),str) or not a['text'].strip()
                or a.get('AI_assessed_label',a.get('label')) not in LABELS for a in atoms):
            raise ValueError('REVIEW_ATOM_TEXT_OR_LABEL_INVALID')
        permitted=set(row.get('evidence_ids',[]))
        for atom in atoms:
            ids=atom.get('evidence_ids')
            if ids is not None and (not isinstance(ids,list) or not ids or not set(ids)<=permitted):
                raise ValueError('CORRECTED_ATOM_FOREIGN_EVIDENCE')
            allowed_spans={s['input_json_pointer'] for s in row.get('relevant_source_spans',[])}
            if not set(atom.get('source_span_pointers',[]))<=allowed_spans:
                raise ValueError('CORRECTED_ATOM_FOREIGN_SPAN')
        if confirmation.get('confirmed_decision_sha256',{}).get(ident)!=sha(canonical(decision)):
            raise ValueError('EXACT_ITEM_LEVEL_CONFIRMATION_REQUIRED_NOT_BLANKET')
        accepted[ident]=decision
    if not accepted:raise ValueError('NO_ITEM_LEVEL_DECISIONS')
    return accepted


def import_decisions(assessment_path, decisions_path, confirmation_path, output):
    assessment_path=Path(assessment_path)
    manifest=read(assessment_path.parent/'manifest.json')
    if sha(assessment_path.read_bytes())!=manifest['files_sha256'].get(assessment_path.name):
        raise ValueError('SEALED_ASSESSMENT_DRIFT')
    assessment=read(assessment_path)
    verified_packet()
    raw=Path(decisions_path).read_bytes()
    confirmation=read(confirmation_path)
    accepted=validate_decisions(assessment,parse_json(raw),confirmation,sha(raw))
    rows=json.loads(json.dumps(assessment['rows']))
    for row in rows:
        if row['item_id'] in accepted:
            d=accepted[row['item_id']]
            row.update(actual_label=d['actual_label'],human_label=d['actual_label'],actual_reviewer=d['actual_reviewer'],
                actual_reviewed_utc=d['actual_reviewed_utc'],actual_reason=d['actual_reason'],
                human_corrected_atoms=[{'text':a['text'], 'actual_label':a.get('AI_assessed_label',a.get('label')),
                    'evidence_ids':a.get('evidence_ids',row.get('evidence_ids',[])),
                    'label_origin':'EXPLICIT_HUMAN_ADOPTION_OF_DISPLAYED_AI_ATOM' if d.get('choice')=='agree' else 'REVIEWER_EDITED_ATOM',
                    'independent_gold':False} for a in d['corrected_atoms']],
                human_reviewed_development_reference=d['actual_label'] if d['actual_label']!='undecided' else None,
                review_status='PENDING_ADJUDICATION' if d['actual_label']=='undecided' else 'HUMAN_REVIEWED_DEVELOPMENT_NOT_GOLD',
                reviewer_identity_validation='DECLARED_AND_OWNER_ITEM_CONFIRMED_NOT_AUTHENTICATED_LOGIN')
            row['reference_eligibility']='REQUIRES_VERSIONED_ATOMIZATION' if 'COMPOUND_CLAIM' in row.get('categories',[]) else 'DEVELOPMENT_ONLY_NO_FORMAL_GOLD_OR_AUTOMATIC_EVAL_ADMISSION'
        else:row['review_status']='PENDING'
        row['independent_human_gold']=False
    folder=private_folder(output)
    with (folder/'supplied-decisions.json').open('xb') as stream:stream.write(raw)
    write_new(folder/'owner-item-confirmation.json',confirmation)
    write_new(folder/'development-review-state.json',{'rows':rows,'formal_gold':False,
        'packet_binding':assessment['packet_binding'],'assessment_binding':assessment['assessment_binding'],
        'source_qualification_unchanged':True,'evaluation_denominator_changed':False,
        'identity_is_cryptographically_authenticated':False})
    status={'status':'PARTIAL_ITEM_LEVEL_DEVELOPMENT_IMPORT_NOT_GOLD',
        'submitted_items':len(accepted),'human_SCI_references':sum(d['actual_label']!='undecided' for d in accepted.values()),
        'unanswered_pending':len(rows)-len(accepted),'formal_annotation_gate':'NOT_MARKED_DONE',
        'original_packet_changed':False,'source_qualification':'UNCHANGED'}
    write_new(folder/'status.json',status)
    write_new(folder/'manifest.json',{'files_sha256':{p.name:sha(p.read_bytes()) for p in folder.iterdir() if p.is_file()}})
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare','finalize','import'])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--assessment', type=Path)
    parser.add_argument('--decisions', type=Path)
    parser.add_argument('--confirmation', type=Path)
    args = parser.parse_args()
    if args.action=='prepare':result=prepare(args.output)
    elif args.action=='finalize':result=finalize(args.output)
    else:
        if not all([args.assessment,args.decisions,args.confirmation]):
            parser.error('import requires assessment, decisions and actual owner item confirmation')
        result=import_decisions(args.assessment,args.decisions,args.confirmation,args.output)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
