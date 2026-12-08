/* Local-only UI. Untrusted source text enters the DOM through textContent. */
const token = new URLSearchParams(location.search).get('token') || '';
let data = null;
let state = null;
let currentGroup = 'S05';
let pollTimer = null;
const $ = (id) => document.getElementById(id);
function node(tag, cls = '', value = '') { const x=document.createElement(tag); if(cls)x.className=cls; x.textContent=value; return x; }
function add(parent,...children){for(const child of children)parent.appendChild(child);return parent;}
function inputField(label, value='', type='text', hint=''){
  const wrap=node('div','field');const caption=node('span','',label);const field=type==='textarea'?node('textarea'):node('input');
  if(type!=='textarea')field.type=type;field.value=value??'';add(wrap,caption,field);if(hint)add(wrap,node('small','',hint));return {wrap,field};
}
function selectField(label, options, value=''){
  const wrap=node('div','field');const select=node('select');add(wrap,node('span','',label));
  const blank=node('option','','Choose…');blank.value='';select.appendChild(blank);
  for(const [id,text] of options){const option=node('option','',text);option.value=id;select.appendChild(option)}
  select.value=value||'';wrap.appendChild(select);return {wrap,field:select};
}
function check(label){const row=node('label');const box=node('input');box.type='checkbox';add(row,box,node('span','',label));return {row,box}}
function title(h,text){return node(h,'',text)}
function badge(action){const cls=action==='ACCEPT'?'accept':action==='REJECT'?'reject':'pending';return node('span',`badge ${cls}`,action||'UNTOUCHED')}
function showMessage(message,error=false){const target=$('message');target.textContent=message;target.className=error?'error':'';if(message)setTimeout(()=>{if(target.textContent===message)target.textContent=''},10000)}
async function request(path,body){
  const opt={headers:{'X-Review-Token':token}};
  if(body!==undefined){opt.method='POST';opt.headers['Content-Type']='application/json';opt.body=JSON.stringify(body)}
  const response=await fetch(path,opt);const result=await response.json();
  if(!response.ok)throw new Error(result.error||`HTTP ${response.status}`);return result;
}
function decision(kind,id){return state?.decisions?.[`${kind}:${id}`]||null}
let sourceFirst=[];
let assisted=null;
function proposalFor(id){return assisted?.get(id)||null}
function renderTopstat(){const approved=data.scenarios.filter(x=>decision('source',x.scenario)?.action==='ACCEPT').length;$('topstat').textContent=`Pinned source snapshot ${data.source_audit_snapshot.sequence} · ${data.fixed_population_version} active fixed set · ${approved}/10 approved sources · 50 pairs · 20 fixed facts · ${sourceFirst.length} supplementary candidates · NOT_GOLD`}
function updateState(next){state=next;renderIdentity();renderNav();renderProgress();renderScenario();renderFinalize();renderTopstat()}
function renderIdentity(){
  const host=$('identity');host.replaceChildren();add(host,title('h2','Reviewer identity'));
  if(state?.identity_confirmed){add(host,node('p','success','Minh An confirmed on this local account.'),node('p','tiny',`Audit actions: ${state.audit_sequence}`));return}
  add(host,node('p','muted','Type your own name and confirm before recording a review action.'));
  const name=inputField('Owner name');name.field.autocomplete='off';host.appendChild(name.wrap);
  const acknowledgement=check('I am Minh An and am personally reviewing the fixed evidence.');host.appendChild(acknowledgement.row);
  const button=node('button','primary','Confirm identity');button.onclick=async()=>{
    try{const result=await request('/api/identity',{name:name.field.value.trim(),acknowledgement:acknowledgement.box.checked});updateState(result.state);showMessage('Identity recorded with actual UTC time.')}catch(e){showMessage(e.message,true)}
  };host.appendChild(button);
}
function renderNav(){
  const host=$('scenario-nav');host.replaceChildren();
  for(const scenario of data.scenarios){const group=scenario.scenario;const item=decision('source',group);const button=node('button',`scenario-button ${group===currentGroup?'active':''}`);
    add(button,node('span','',group),badge(item?.action));button.onclick=()=>{currentGroup=group;renderNav();renderScenario();window.scrollTo({top:0,behavior:'smooth'})};host.appendChild(button)}
}
function renderProgress(){
  const host=$('progress');host.replaceChildren();const c=state.counts;
  add(host,node('p','',`Sources decided: ${c.sources_decided}/10`),node('p','',`Source-first reviewed: ${c.source_first_reviewed}/31`),node('p','',`Pairs acted on: ${c.pairs_acted}/50`),node('p','',`Pairs human-labeled: ${c.pairs_human_labeled}/50`),node('p','',`Facts acted on: ${c.facts_acted}/20`),node('p','',`Facts reviewed: ${c.facts_human_reviewed}/20`),node('p','tiny',`Checkpoint audit sequence: ${state.audit_sequence}`));
  add(host,node('p','warning',`Active ${data.fixed_population_version} fixed population · manifest ${data.fixed_population_manifest_sha256} · AI-assisted solo development · NOT_GOLD`));
  if(!assisted){const button=node('button','secondary','Show pinned AI-assisted proposals');button.onclick=async()=>{try{const result=await request('/api/assisted-proposals');if(result.manifest_sha256!==data.fixed_population_manifest_sha256)throw new Error('Proposal manifest differs from active population');assisted=new Map(result.rows.map(x=>[x.item_id,x]));renderProgress();renderScenario();showMessage('AI proposals shown for solo development review; no judgment was saved.')}catch(e){showMessage(e.message,true)}};host.appendChild(button)}
}
function renderScenario(){
  const host=$('scenario');host.replaceChildren();const scenario=data.scenarios.find(x=>x.scenario===currentGroup);if(!scenario)return;
  const card=node('section','panel');const header=node('div','split-head');add(header,title('h2',`${currentGroup} · source and boundary`),badge(decision('source',currentGroup)?.action));card.appendChild(header);
  const summary=scenario.bundle;add(card,node('p','meta',`Proposed UTC window: ${scenario.source.proposed_start_utc} → ${scenario.source.proposed_end_utc}`),node('p','meta',`Included evidence events: ${summary.evidence_count.toLocaleString()} · Observed hosts: ${summary.entities.hosts_observed.join(', ')}`),node('p','meta',`Source artifacts: ${summary.source_artifacts.map(a=>a.source_key+' SHA-256 '+a.artifact_sha256).join(' · ')}`),node('p','warning',`Limits: ${summary.limitations.join('; ')}. Missing: ${summary.missing_telemetry.join(', ')}.`));
  add(card,node('p','warning','Contributed-payload rights, tenant, original run, and boundary remain unverified until your source-specific decision.'));
  if(summary.possible_shared_lineage.length)add(card,node('p','warning','S01/S02 share possible lineage. Keep them in one train group until this is genuinely resolved.'));
  const sheet=node('details','item');const label=node('summary','','Read full pinned source review sheet');const pre=node('pre','review-sheet',scenario.source_sheet);add(sheet,label,pre);card.appendChild(sheet);
  renderMembership(card,currentGroup);
  add(card,node('div','divider'),title('h3','Source-specific owner decision'),node('p','muted','ACCEPT requires your factual rights, notice, privacy, tenant, boundary, membership and lineage review. CORRECT remains pending until a new reviewed exact manifest exists.'));
  renderSourceForm(card,scenario);
  host.appendChild(card);
  const facts=node('section','panel');add(facts,title('h2',`${currentGroup} · two active fixed facts`),node('p','muted','Version-pinned development candidates. Replacement provenance appears below; no fact is gold without actual owner review.'));
  for(const fact of data.facts.filter(x=>x.scenario===currentGroup))facts.appendChild(renderAnnotation('fact',fact));host.appendChild(facts);
  const pairs=node('section','panel');add(pairs,title('h2',`${currentGroup} · five claim–evidence pairs`),node('p','muted','Initial judgments are shown without AI labels or model scores. These owner decisions remain development-only.'));
  for(const pair of data.pairs.filter(x=>x.scenario===currentGroup))pairs.appendChild(renderAnnotation('pair',pair));host.appendChild(pairs);
  const excluded=data.excluded_historical_facts.filter(x=>x.scenario===currentGroup);
  if(excluded.length){const history=node('section','panel');add(history,title('h2','Excluded historical fixed facts'),node('p','muted','These original records remain preserved and cannot be counted in the active fixed population.'));for(const row of excluded)add(history,node('p','',`${row.original_fact_id} → ${row.replacement_fact_id}: ${row.reason}`));host.appendChild(history)}
  const sourceFacts=node('section','panel');add(sourceFacts,title('h2',`${currentGroup} · supplementary source-first queue`),node('p','muted','These 31 separate development decisions do not add another fixed fact or block the fixed response when left PENDING.'));
  for(const candidate of sourceFirst.filter(x=>x.scenario===currentGroup))sourceFacts.appendChild(renderSourceFact(candidate));host.appendChild(sourceFacts);
}
function renderSourceFact(row){
  const previous=decision('source_first_fact',row.candidate_id);const saved=previous?.values||{};
  const item=node('details','item');const heading=node('summary');add(heading,badge(previous?.action),node('strong','',row.candidate_id));add(item,heading,node('div','item-body'));
  const body=item.lastChild;
  add(body,node('p','claim',row.statement),node('p','meta',`Observed field: ${row.field} · event ${row.event_id} · UTC ${row.event_time_utc}`),node('p','tiny',`Evidence ${row.evidence_id} · source ${row.source_key} · raw SHA-256 ${row.raw_sha256}`),node('p','warning','Check support, observability, distinctness, and incident role under P-03. No judgment is recorded for this item in the fixed response.'));
  const ai=proposalFor(row.candidate_id);if(ai)add(body,node('p','muted',`AI proposal ${ai.proposed_workflow_action} · criticality ${ai.criticality||'unresolved'} · ${ai.rationale} · NOT_GOLD`));
  const event=node('details','item');add(event,node('summary','','Inspect exact normalized source event'),node('pre','event-json',JSON.stringify(row.evidence,null,2)));body.appendChild(event);
  const action=selectField('Development candidate action',[['ACCEPT','ACCEPT candidate'],['CORRECT','CORRECT statement'],['REJECT','REJECT candidate'],['PENDING','PENDING']],previous?.action||'');body.appendChild(action.wrap);
  const fields=node('div','grid three');const support=selectField('Source support',[['supported','Supported'],['contradicted','Contradicted'],['insufficient','Insufficient']],saved.support_status||'');const criticality=selectField('Criticality',[['high','High'],['medium','Medium'],['low','Low']],saved.criticality||'');const observability=selectField('Observability',[['observable','Fully observable'],['partially observable','Partially observable'],['not observable','Not observable']],saved.observability||'');add(fields,support.wrap,criticality.wrap,observability.wrap);body.appendChild(fields);
  const correction=inputField('Corrected atomic fact, if action is CORRECT',saved.corrected_statement||'','textarea');const rationale=inputField('Your reason, incident role, duplicate or uncertainty',saved.rationale||'','textarea');add(body,correction.wrap,rationale.wrap);
  const viewed=check('I inspected the exact normalized event and its provenance.');viewed.box.checked=saved.evidence_viewed===true;body.appendChild(viewed.row);
  const button=node('button','primary','Save source-first review');button.onclick=async()=>{try{const result=await request('/api/decision',{kind:'source_first_fact',id:row.candidate_id,action:action.field.value,values:{support_status:support.field.value,criticality:criticality.field.value,observability:observability.field.value,corrected_statement:correction.field.value.trim(),rationale:rationale.field.value.trim(),evidence_viewed:viewed.box.checked}});updateState(result.state);showMessage(`${row.candidate_id} development review checkpointed at ${result.event.recorded_at_utc}`)}catch(e){showMessage(e.message,true)}};body.appendChild(button);
  return item;
}
function renderMembership(host,group){
  const panel=node('details','item');const caption=node('summary','','Inspect proposed membership rows and exact manifest');panel.appendChild(caption);
  const body=node('div','item-body');add(body,node('p','muted','The full TSV includes every included and excluded source record. Inspect the rule and relevant rows before confirming membership.'));
  const download=node('a','link','Open full pinned membership TSV');download.href=`/download/membership/${group}?token=${encodeURIComponent(token)}`;download.target='_blank';download.rel='noreferrer';body.appendChild(download);
  const controls=node('div','grid');const filter=selectField('State filter',[['PROPOSED_INCLUDE','Include'],['PROPOSED_EXCLUDE_TIME','Exclude: time'],['PROPOSED_EXCLUDE_HOST','Exclude: host'],['PROPOSED_EXCLUDE_DUPLICATE','Exclude: duplicate']]);
  const offset=inputField('Row offset','0','number');add(controls,filter.wrap,offset.wrap);body.appendChild(controls);
  const results=node('div');body.appendChild(results);
  async function load(){try{const result=await request(`/api/membership?scenario=${group}&state=${encodeURIComponent(filter.field.value)}&offset=${offset.field.value||0}&limit=50`);results.replaceChildren(node('p','tiny',`${result.total.toLocaleString()} matching rows · manifest SHA-256 ${result.sha256}`));const table=node('table','membership-table');const head=node('tr');for(const value of ['Source','Ordinal','UTC','Host','Event','State','Raw SHA-256'])head.appendChild(node('th','',value));table.appendChild(head);for(const row of result.rows){const tr=node('tr');for(const value of [row.source_key,row.ordinal,row.event_time_utc,row.host,row.event_id,row.proposed_membership,row.raw_sha256])tr.appendChild(node('td','mono',value));table.appendChild(tr)}results.appendChild(table)}catch(e){showMessage(e.message,true)}}
  const button=node('button','secondary','Load 50 rows');button.onclick=load;body.appendChild(button);panel.appendChild(body);host.appendChild(panel);
}
function renderSourceForm(host,scenario){
  const previous=decision('source',scenario.scenario)?.values||{};
  const action=selectField('Decision',[['ACCEPT','ACCEPT proposed source/boundary'],['CORRECT','CORRECT; hold pending'],['REJECT','REJECT source'],['PENDING','PENDING']],decision('source',scenario.scenario)?.action||'');host.appendChild(action.wrap);
  const grid=node('div','grid');
  const tenant=inputField('Tenant / source scope ID',previous.tenant_id||'');const incident=inputField('Reviewed incident ID',previous.incident_id||`PDS01-DEV-${scenario.scenario}-v1`);
  add(grid,tenant.wrap,incident.wrap);host.appendChild(grid);
  const suggestions=data.pairs.filter(x=>x.scenario===scenario.scenario).map(x=>[x.source_ref,`${x.pair_id} · ${x.event_time_utc} · ${x.source_ref.slice(0,26)}…`]);
  const anchor=selectField('Suggested in-scope triage anchor',suggestions,suggestions.some(x=>x[0]===previous.triage_anchor_source_ref)?previous.triage_anchor_source_ref:'');host.appendChild(anchor.wrap);
  const otherAnchor=inputField('Or enter another included source reference',suggestions.some(x=>x[0]===previous.triage_anchor_source_ref)?'':previous.triage_anchor_source_ref||'');host.appendChild(otherAnchor.wrap);
  const rights=inputField('Contributed-payload rights basis and evidence',previous.rights_basis||'','textarea','Name the actual source/file/notice evidence checked; repository license alone is insufficient.');
  const notices=inputField('Per-file notices reviewed and retained',previous.notice_basis||'','textarea');
  const privacy=inputField('Privacy and local-use disposition',previous.privacy_basis||'','textarea','Include credential/PII handling; S07 requires explicit restricted-data treatment.');
  const missing=inputField('Missing telemetry / observable limits',previous.missing_telemetry_disposition||'','textarea');
  const lineage=inputField('Lineage / overlap disposition',previous.lineage_overlap_disposition||'','textarea');
  const rationale=inputField('Your source decision rationale',previous.rationale||'','textarea');
  add(host,rights.wrap,notices.wrap,privacy.wrap,missing.wrap,lineage.wrap,rationale.wrap);
  const checks=node('div','checks');
  const flags=[['boundary_confirmed','I inspected and accept the exact proposed UTC boundary.'],['membership_confirmed','I inspected and accept the complete proposed membership rule/manifest.'],['rights_confirmed','I verified contributed-payload rights for private local development.'],['privacy_confirmed','I reviewed privacy and required redaction/retention.'],['notices_confirmed','I verified and retained applicable notices.']];
  const boxes={};for(const [key,label] of flags){const c=check(label);c.box.checked=previous[key]===true;boxes[key]=c.box;checks.appendChild(c.row)}
  if(['S01','S02'].includes(scenario.scenario)){const c=check('I keep S01 and S02 in one train lineage; I do not claim independent runs.');c.box.checked=previous.shared_lineage_confirmed===true;boxes.shared_lineage_confirmed=c.box;checks.appendChild(c.row)}
  host.appendChild(checks);
  const button=node('button','primary','Save source action');button.onclick=async()=>{const values={rationale:rationale.field.value.trim(),tenant_id:tenant.field.value.trim(),incident_id:incident.field.value.trim(),triage_anchor_source_ref:otherAnchor.field.value.trim()||anchor.field.value,rights_basis:rights.field.value.trim(),notice_basis:notices.field.value.trim(),privacy_basis:privacy.field.value.trim(),missing_telemetry_disposition:missing.field.value.trim(),lineage_overlap_disposition:lineage.field.value.trim()};for(const [key,box] of Object.entries(boxes))values[key]=box.checked;try{const result=await request('/api/decision',{kind:'source',id:scenario.scenario,action:action.field.value,values});updateState(result.state);showMessage(`${scenario.scenario} source action checkpointed at ${result.event.recorded_at_utc}`)}catch(e){showMessage(e.message,true)}};host.appendChild(button);
}
function renderAnnotation(kind,row){
  const id=kind==='pair'?row.pair_id:row.fact_id;const previous=decision(kind,id);const values=previous?.values||{};
  const item=node('details','item');const summary=node('summary');add(summary,badge(previous?.action),node('strong','',id));item.appendChild(summary);
  const body=node('div','item-body');add(body,node('p','claim',kind==='pair'?row.claim:row.candidate_fact));
  const ai=proposalFor(id);if(ai){const exception=kind==='pair'&&ai.updated_ai_assisted_proposal.human_label!=='supported';add(body,node('p',exception?'warning':'muted',`AI-assisted proposal: ${ai.proposed_workflow_action} · ${kind==='pair'?ai.updated_ai_assisted_proposal.human_label:ai.criticality} · observability ${ai.observability} · ${ai.rationale} · NOT_GOLD. Inspect evidence before entering your own judgment.`))}
  if(kind==='fact'&&row.origin_source_first_id){add(body,node('p','warning',`Replacement origin ${row.origin_source_first_id}; the supplementary source-first action is separate and does not count twice.`));const sourceProposal=proposalFor(row.origin_source_first_id);if(sourceProposal?.corrected_proposition)add(body,node('p','muted',`Source-first CORRECT wording for the same event: ${sourceProposal.corrected_proposition}. The active fixed fact remains the pinned proposition above.`))}
  if(kind==='pair')add(body,node('p','meta','Review the atomic assertion against the fixed permitted evidence. Missing support is insufficient; direct refutation is contradicted.'));
  add(body,node('div','evidence',`Cited content: ${kind==='pair'?row.relevant_evidence_content:row.observed_value}`),node('p','tiny',`Source: ${row.evidence.source_key} #${row.evidence.ordinal} · UTC ${row.evidence.timestamp_utc} · host ${row.evidence.host} · byte ${row.evidence.byte_offset}+${row.evidence.byte_length} · raw SHA-256 ${row.evidence.raw_sha256}`));
  const eventDetails=node('details','item');add(eventDetails,node('summary','','Inspect normalized source event and provenance'),node('pre','event-json',JSON.stringify(row.evidence,null,2)));body.appendChild(eventDetails);
  const top=node('div','grid three');const action=selectField('Your action',[['ACCEPT','ACCEPT'],['CORRECT','CORRECT'],['REJECT','REJECT'],['PENDING','PENDING']],previous?.action||'');const criticality=selectField('Criticality',[['low','Low'],['medium','Medium'],['high','High']],values.criticality||'');const observability=selectField('Observability',[['observable','Fully observable'],['partially observable','Partially observable'],['not observable','Not observable']],values.observability||'');add(top,action.wrap,criticality.wrap,observability.wrap);body.appendChild(top);
  let support=null;if(kind==='fact'){support=selectField('Your fact support',[['supported','Supported'],['contradicted','Contradicted'],['insufficient','Insufficient']],values.support_status||'');body.appendChild(support.wrap)}
  let label=null;if(kind==='pair'){label=selectField('Your S/C/I judgment',[['supported','Supported'],['contradicted','Contradicted'],['insufficient','Insufficient']],values.human_label||'');body.appendChild(label.wrap)}
  const reason=selectField('Your review reason',[['Direct field and context checked','Direct field and context checked'],['Direct source refutation checked','Direct source refutation checked'],['Evidence does not establish asserted outcome','Evidence does not establish asserted outcome'],['Partial or ambiguous observation','Partial or ambiguous observation'],['Other; explain below','Other; explain below']],values.reason_code||'');body.appendChild(reason.wrap);
  const notes=inputField('Your additional reason or correction',values.notes||'','textarea');body.appendChild(notes.wrap);
  const viewed=check('I inspected the cited event and provenance.');viewed.box.checked=values.evidence_viewed===true;body.appendChild(viewed.row);
  const button=node('button','primary',`Save ${kind} action`);button.onclick=async()=>{const rationale=[reason.field.value,notes.field.value.trim()].filter(Boolean).join(' · ');const v={rationale,reason_code:reason.field.value,notes:notes.field.value.trim(),criticality:criticality.field.value,observability:observability.field.value,evidence_viewed:viewed.box.checked};if(label)v.human_label=label.field.value;if(support)v.support_status=support.field.value;try{const result=await request('/api/decision',{kind,id,action:action.field.value,values:v});updateState(result.state);showMessage(`${id} action checkpointed at ${result.event.recorded_at_utc}`)}catch(e){showMessage(e.message,true)}};body.appendChild(button);item.appendChild(body);return item;
}
function renderFinalize(){
  const host=$('finalize');host.replaceChildren();add(host,title('h2','Complete one owner response'),node('p','muted','Save actual owner actions while reviewing the exact evidence. This v2 response requires all 50 pair labels and 20 active fixed fact reviews before one-time finalization. Supplementary source-first PENDING items do not count as fixed facts. Finalization does not allocate REAL IDs or accept a pilot.'));
  const checkPending=check('I verified the 50 pair and 20 active fixed fact judgments and understand this response cannot be revised after finalization.');host.appendChild(checkPending.row);
  const button=node('button','primary','Validate and save completed response');button.disabled=state.counts.sources_decided!==10||state.counts.facts_human_reviewed!==20||state.counts.pairs_human_labeled!==50||!state.identity_confirmed;button.onclick=async()=>{if(!confirm('Create and validate a new owner response from your recorded actions?'))return;button.disabled=true;button.textContent='Validating protected response…';try{const result=await request('/api/finalize',{confirm_untouched_pending:checkPending.box.checked});const done=node('div');add(done,node('p','success',`Validated response: ${result.response_path}`),node('p','mono',`SHA-256: ${result.response_sha256}`),node('p','mono',`Custody receipt: ${result.receipt_path} · SHA-256 ${result.receipt_sha256}`),node('p','',`Approved sources: ${result.approved_sources.length}; human-labeled pairs: ${result.human_labeled_pairs}; accepted reviewed facts: ${result.reviewed_accepted_facts}.`));host.appendChild(done);showMessage('Completed owner response saved; production allocation remains a separate gated step.')}catch(e){showMessage(e.message,true);button.disabled=false;button.textContent='Validate and save completed response'}};host.appendChild(button);
  if(state.counts.sources_decided!==10)add(host,node('p','warning',`Record a source action for all ten scenarios first (${state.counts.sources_decided}/10).`));
  renderCompleted();
}
async function renderCompleted(){
  try{const completed=await request('/api/completed');if(!completed)return;const host=$('finalize');
    add(host,node('div','divider'),node('p','success',`Completed response: ${completed.path}`),node('p','mono',`Response SHA-256 ${completed.sha256}`),node('p','mono',`Custody receipt SHA-256 ${completed.receipt_sha256}`),node('p','',`Source-specific approvals: ${completed.approved_sources.length}`));
    if(!completed.approved_sources.length)return;
    const confirmation=check('Run guarded REAL-SRC3/REAL-EV3 development allocation only for the sources I approved above.');host.appendChild(confirmation.row);
    const button=node('button','secondary','Run reviewed v3 acceptance');button.onclick=async()=>{if(!confirm('Start audited source replay and production v3 development identity allocation for only approved sources?'))return;try{await request('/api/allocate',{confirm_reviewed_allocation:confirmation.box.checked});button.disabled=true;showMessage('Reviewed acceptance is running in the local server.');pollAcceptance()}catch(e){showMessage(e.message,true)}};host.appendChild(button);pollAcceptance();
  }catch(e){showMessage(e.message,true)}
}
async function pollAcceptance(){
  try{const status=await request('/api/accept-status');const host=$('finalize');let panel=$('acceptance-status');if(!panel){panel=node('div','', '');panel.id='acceptance-status';host.appendChild(panel)}panel.replaceChildren();
    if(status.status==='RUNNING'){panel.appendChild(node('p','warning','Audited v3 replay and allocation are running. This may take time for large scenarios.'))}
    else if(status.status==='PASS'){add(panel,node('p','success',`Reviewed acceptance PASS · report ${status.report_path}`),node('p','',`W1 bundles: ${status.result.valid_w1_bundle_count}; accepted development pilots: ${status.result.accepted_dev_pilot_count}; original M1: ${status.result.original_m1_accepted_count}.`));if(pollTimer)clearInterval(pollTimer)}
    else if(status.status==='FAILED'){panel.appendChild(node('p','warning',`Acceptance stopped: ${status.error}`));if(pollTimer)clearInterval(pollTimer)}
    if(status.status==='RUNNING'&&!pollTimer)pollTimer=setInterval(pollAcceptance,5000);
  }catch(e){showMessage(e.message,true)}
}
async function start(){if(!token){showMessage('Missing local review token.',true);return}try{data=await request('/api/bootstrap');sourceFirst=(await request('/api/source-first')).rows;state=data.state;renderIdentity();renderNav();renderProgress();renderScenario();renderFinalize();renderTopstat()}catch(e){showMessage(e.message,true)}}
start();
