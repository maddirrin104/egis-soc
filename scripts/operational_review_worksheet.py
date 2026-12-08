"""Render a private source-first / blind claim batch, without predictions."""
import argparse
import hashlib
import json
from pathlib import Path


HTML = r'''<!doctype html><html lang="vi"><meta charset="utf-8">
<title>EGIS-SOC · Blind operational development review</title>
<style>body{font:16px system-ui;max-width:1100px;margin:2em auto;padding:0 1em;background:#fafbfc;color:#16212c}
section{background:white;padding:1.2em;margin:1em 0;border:1px solid #bbc8d2;border-radius:8px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef2f5;padding:1em;font-size:13px}
textarea{width:95%;min-height:80px}input,select,button{font:inherit;padding:.4em;margin:.3em}
.notice{padding:1em;background:#fff2ce}label{display:block;margin:.6em 0}.status{font-weight:bold}</style>
<h1>EGIS-SOC · Batch human review</h1>
<p class="notice">Nguồn PDS01_ALL đã từng được sử dụng: đây là review development, không phải independent gold.
Không có model predictions hay nhãn AI trong worksheet. Đọc và ghi critical facts từ nguồn trước khi xem claims.</p>
<label>Reviewer thực tế <input id="reviewer" autocomplete="off"></label>
<h2>1. Source-first critical facts</h2><p>Facts phải có statement, evidence_ids, exact_quote và criticality (high/medium/low).
Nếu thực sự không có critical fact, ghi lý do thay vì tạo facts để đủ số lượng.</p><div id="sources"></div>
<button id="unlock">Tôi đã hoàn thành source-first review; mở claim review</button>
<div id="claimstage" hidden><h2>2. Blind claim review</h2><div id="claims"></div></div>
<p id="status" class="status"></p><button id="save">Lưu bản review JSON (giữ nguyên mục chưa hoàn thành)</button>
<script>
const packet=__PACKET__;
const sourceRows=[],claimRows=[];
const el=(tag,text)=>{const x=document.createElement(tag);if(text!==undefined)x.textContent=text;return x;};
function field(parent,label,tag='textarea'){const l=el('label',label),x=el(tag);l.append(x);parent.append(l);return x;}
function choice(parent,label,values){const x=field(parent,label,'select');for(const v of ['',...values]){const o=el('option',v||'Chưa review');o.value=v;x.append(o);}return x;}
for(const s of packet.sources){const box=el('section');box.append(el('h3',s.group+' · '+s.incident_id));
 const p=el('pre',JSON.stringify(s.evidence,null,2));box.append(p);
 const facts=field(box,'Independent critical facts — nhập JSON array, không dựa trên claims');facts.value='[]';
 const reason=field(box,'Nếu không có critical facts: lý do source-first');
 const done=field(box,'Xác nhận đã tự đọc bằng chứng gốc và hoàn thành source-first review','input');done.type='checkbox';
 done.addEventListener('change',()=>{done.dataset.receivedUtc=done.checked?new Date().toISOString():'';});
 sourceRows.push({s,facts,reason,done});document.getElementById('sources').append(box);}
document.getElementById('unlock').onclick=()=>{if(!sourceRows.every(x=>x.done.checked)){alert('Cần hoàn thành source-first cho từng incident.');return;}
 document.getElementById('claimstage').hidden=false;};
for(const c of packet.claims){const box=el('section');box.append(el('h3',c.pair_id));box.append(el('p',c.text));
 box.append(el('p','Citations: '+c.citation_ids.join(', ')));box.append(el('pre',JSON.stringify(c.evidence,null,2)));
 const label=choice(box,'Nhãn S/C/I',['supported','contradicted','insufficient']);
 const reason=field(box,'Rationale (missing evidence ≠ contradiction)');
 const spans=field(box,'Exact source spans: evidence_id + field/quote');
 const atomicity=choice(box,'Atomicity',['atomic','requires_split','ambiguous']);
 const criticality=choice(box,'Criticality',['high','medium','low','not_applicable']);
 const citation=choice(box,'Citation support — tách biệt với ID validity',['full','partial','not_supported','insufficient']);
 claimRows.push({c,label,reason,spans,atomicity,criticality,citation});document.getElementById('claims').append(box);}
document.getElementById('save').onclick=()=>{const reviewer=document.getElementById('reviewer').value.trim();if(!reviewer){alert('Nhập reviewer thực tế.');return;}
 const now=new Date().toISOString();let sources;
 try{sources=sourceRows.map(x=>{const facts=JSON.parse(x.facts.value);if(!Array.isArray(facts))throw Error('Facts phải là JSON array');
 if(x.done.checked&&facts.length===0&&!x.reason.value.trim())throw Error('Cần facts hoặc lý do không có critical facts');
 return {...x.s,independent_critical_facts:facts,no_critical_facts_reason:x.reason.value.trim()||null,
 reviewer:x.done.checked?reviewer:null,reviewed_utc:x.done.dataset.receivedUtc||null,
 status:x.done.checked?'HUMAN_SOURCE_FIRST_DEVELOPMENT_REVIEW':'PENDING_ACTUAL_HUMAN_SOURCE_FIRST_REVIEW'};});}
 catch(e){alert(e.message);return;}
 const claims=claimRows.map(x=>{const complete=x.label.value&&x.reason.value.trim()&&x.spans.value.trim()&&x.atomicity.value&&x.criticality.value&&x.citation.value;
 return {...x.c,reference_label:x.label.value||null,reason:x.reason.value.trim()||null,
 exact_evidence_spans:x.spans.value.trim()?[x.spans.value.trim()]:[],atomicity:x.atomicity.value||null,
 criticality:x.criticality.value||null,citation_support:x.citation.value||null,reviewer:complete?reviewer:null,
 reviewed_utc:complete?now:null,annotation_status:complete?'HUMAN_REVIEWED_DEVELOPMENT_NOT_GOLD':'UNREVIEWED_NOT_GOLD'};});
 const result={packet_manifest_sha256:packet.manifest_sha256,exported_utc:now,sources,claims,
 status:'DEVELOPMENT_OWNER_WORKSHEET_NOT_INDEPENDENT_GOLD'};
 const a=el('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));a.download='operational-human-review.json';a.click();
 document.getElementById('status').textContent=claims.filter(x=>x.reviewer).length+'/'+claims.length+' claim reviews completed; no automatic scoring.';};
</script></html>'''


def render(folder, output):
    folder = Path(folder)
    manifest_raw = (folder / "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    for name, expected in manifest["files_sha256"].items():
        path = folder / name
        if not path.resolve().is_relative_to(folder.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("packet_file_drift")
    claims = json.loads((folder / "02-blind-claims.json").read_bytes())
    if any(c["reference_label"] is not None or c["reviewer"] is not None for c in claims):
        raise ValueError("render_only_original_unreviewed_packet")
    data = {"sources": json.loads((folder / "01-source-first.json").read_bytes()),
        "claims": claims, "manifest_sha256": hashlib.sha256(manifest_raw).hexdigest()}
    embedded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    with Path(output).open("x", encoding="utf-8") as stream:
        stream.write(HTML.replace("__PACKET__", embedded))
    print(json.dumps({"rendered_pairs": len(claims), "model_predictions": 0,
        "human_labels": 0, "worksheet_sha256": hashlib.sha256(Path(output).read_bytes()).hexdigest()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    render(args.packet, args.output)
