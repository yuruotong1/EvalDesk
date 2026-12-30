'use strict'
const evaluation=$('#evaluation')
let evalTimer,selection='',evalInfo=null,inFlight=false
function boundSkill(){return skills.find(t=>t.name===S?.skill)}
function bindingButton(){
 const sk=boundSkill()
 const label=sk?('Linked '+sk.title+' · '+sk.digest.slice(0,10)):S.skill?S.skill+' unavailable. Relink':'Link skill'
 return `<button type="button" class="binding ${sk?'':'missing'}" data-act="bind" title="Change skill">${ic('layers')}${esc(label)}${ic('down')}</button>`+(sk?btn('skill-show','View skill','doc','plain link',sk.name):'')
}
function bindingSelect(name){
 return `<label>Skill<select name="skill" required><option value="">Select a skill</option>${opts(skills.map(t=>[t.name,(libraryFolders[t.folder]?libraryFolders[t.folder]+' / ':'')+t.title+' · '+t.digest.slice(0,10)]),name)}</select></label>
 <small>Choose a local or imported skill. Each run pins its SKILL.md version. Switching preserves existing results.</small>`
}
function evalLabel(){
 const j=activeEval
 if(!j)return boundSkill()?'Start evaluation':'Link skill'
 if(j.state==='review')return 'Needs review '+j.pending
 if(j.state==='paused')return 'Resume evaluation'
 return 'Running '+j.done+'/'+(j.count*j.rounds)
}
function updateEvalButton(){
 const b=$('#head [data-act=evaluate]')
 if(b){b.innerHTML=ic('play')+esc(evalLabel());b.title=evalLabel();b.setAttribute('aria-label',evalLabel())}
}
function endpoint(job='',detail=false){
 return 'evaluation?id='+encodeURIComponent(sid)+(job?'&job='+encodeURIComponent(job):'')+(detail?'&detail=1':'')
}
function watchEvaluation(){
 clearTimeout(evalTimer)
 if(!activeEval||!['running','stopping'].includes(activeEval.state))return
 const job=activeEval.id,scope=sid
 evalTimer=setTimeout(async()=>{
  if(scope!==sid||activeEval?.id!==job)return
  try{
   const info=await api(endpoint(job))
   if(scope!==sid||activeEval?.id!==job||inFlight)return
   await receiveEval(info,evaluation.open&&selection===job)
  }catch{if(evaluation.open)evalError('Connection lost. Retrying…')}
  finally{if(scope===sid)watchEvaluation()}
 },2000)
}
async function receiveEval(info,visible){
 let j=info.job
 const finished=['done','cancelled'].includes(j?.state)
 activeEval=finished?null:j
 if(visible){
  selection=j?.id||''
  if(j?.state==='done'&&!j.items)info=await api(endpoint(j.id,true))
  if(j?.state==='cancelled')evaluation.close()
  else if(evaluation.open)paintEval(info)
 }
 updateEvalButton()
 if(finished&&!$('#rowEdit')&&!modal.open&&!$('#association').open){await load()}
 else if(finished&&$('#stale'))$('#stale').hidden=false
 watchEvaluation()
}
function eb(op,t,cls='',attrs=''){
 return `<button type="button" data-eval="${op}" class="${cls}" ${attrs}>${esc(t)}</button>`
}
async function showEvaluation(id=''){
 const scope=sid,info=await api(endpoint(id,!!id))
 if(scope!==sid)return
 selection=info.job?.id||''
 if(!id){activeEval=info.job;updateEvalButton();watchEvaluation()}
 paintEval(info)
 evaluation.showModal()
}
function agentChoice(){
 try{return localStorage.getItem('evaldesk.agent.'+sid)||'codex'}catch{return 'codex'}
}
function setupAgent(agents){
 const select=$('#evalAgent'),start=$('[data-eval=start]')
 const update=()=>{
  const agent=agents.find(a=>a.id===select.value)
  const hint=$('#agentHint')
  hint.className=agent?.installed?'muted':'eval-alert'
  hint.textContent=agent?.installed?'Uses your local '+agent.client+' account.':'Install '+agent.client+'('+agent.command+')and sign in, then reopen this dialog.'
  if(start)start.disabled=!agent?.installed
 }
 select.onchange=()=>{
  try{localStorage.setItem('evaldesk.agent.'+sid,select.value)}catch{}
  update()
 }
 update()
}
function renderIntro(p,revision){
 const high=S.groups.filter(g=>g.priority==='high')
 const total=p.rounds*p.count
 const errors=revision===rev?p.errors:['This plan has changed. Refresh and try again.']
 return [`<div class="eval-lead">${esc(S.name)} <small>Plan #${revision}</small></div>
 <div class="eval-stats"><div><b>${p.count}</b>questions / round</div><div><b>${p.rounds}</b>Independent rounds</div><div><b>${S.settings.threshold}</b>Pass mark</div></div>
 <div class="eval-line">Skill <b class="wrap">${esc(boundSkill()?.title||S.skill||'Not linked')+' · '+esc(p.digest?.slice(0,10)||'')}</b></div>
 <label for="evalAgent">Evaluator</label>
 <select id="evalAgent">${opts(p.agents.map(a=>[a.id,a.label+(a.installed?'':' · CLI unavailable')]),agentChoice())}</select>
 <small id="agentHint" aria-live="polite"></small>
 <div class="eval-line">High priority · Manual review <b class="wrap">${esc(high.map(g=>g.name).join(',')||'None')}</b></div>
 <p class="muted">AI answers, grades and checks independence. Review only high priority issues. The lowest round score counts. ${p.separate?p.separate+' questions checked separately.':''}</p>
 ${errors.length?'<div class="eval-alert">'+errors.map(esc).join('<br>')+'</div>':`<div class="note">About ${total*2+1} model calls will use your account quota. The selected agent will receive skill instructions, questions, responses and grading criteria. Criteria are withheld during answering. Verify that you can share these materials.</div>
 <small>Checks SKILL.md and text output. Verify dependencies separately. Word questions check document structure. Scripts and release checks do not run.</small>`}`,
 eb('close','Cancel')+(errors.length?'':eb('start','Run evaluation','primary'))]
}
function renderProgress(j){
 const total=j.rounds*j.count
 const paused=j.state==='paused'
 return [`<div class="eval-lead">${esc(j.name)}</div>
 <div class="row spread"><b>${esc(j.stage)}</b><strong class="shade">${j.done} / ${total}</strong></div>
 <progress value="${j.done}" max="${total}"></progress>
 <p class="muted">Answered ${j.answered} questions, graded ${j.done} questions. Plan #${j.base} · ${esc(j.agentLabel)} · ${esc(j.skillLabel||j.skill)} · ${esc(j.digest.slice(0,10))}</p>
 ${j.error?'<div class="eval-alert">'+esc(j.error)+'</div>':''}
 <p>${paused?'Progress saved. Resume at the unfinished call.':'Keep the local server running after closing this dialog.'}</p>`,
 paused?eb('cancel','Stop run','danger')+eb('resume','Resume evaluation','primary'):
 (j.state==='running'?eb('pause','Pause'):'')+eb('close','Run in background','primary')]
}
function evidence(a){
 return `<div class="proof"><b>Prompt</b><p>${esc(a.prompt)}</p><b>Response</b><p>${esc(a.answer)}</p><b>Scoring guide</b><p>${esc(a.rubric)}</p><b>AI rationale</b><p>${esc(a.rating.reason)}</p></div>`
}
function renderReview(j){
 const a=j.items.find(a=>a.rating.flags.some(f=>!a.decisions[f.key]))
 const f=a.rating.flags.find(f=>!a.decisions[f.key])
 const attrs=`data-pos="${a.pos}" data-cycle="${a.cycle}" data-key="${esc(f.key)}"`
 return [`<div class="row spread"><b class="red">High priority · ${esc(f.group)} / ${esc(f.item)}</b>${pill('Remaining '+j.pending+' items','amber')}</div>
 <small> ${esc(j.agentLabel)} · ${esc(j.skillLabel||j.skill)} · Round ${a.cycle} · ${esc(a.qid)} · AI score ${f.score} / 100</small>
 ${evidence(a)}<div class="note">Confirming fails this run. Dismissing removes the deduction and preserves the original rating.</div>`,
 eb('close','Later')+eb('dismiss','Dismiss as false positive','',attrs)+eb('confirm','Confirm issue','danger',attrs)]
}
function renderReport(j){
 return [`<div class="row spread"><b class="eval-lead">${esc(j.verdict)}</b><strong class="eval-points">${j.score} pts</strong></div>
 <small>Lowest round score · Plan #${j.base} · ${esc(j.agentLabel)} · ${esc(j.skillLabel||j.skill)} · ${esc(j.digest.slice(0,10))} · For regression tracking only</small>
 <p class="wrap"><b>Independence · ${esc(({clear:'Passed',violation:'Violation',uncertain:'Insufficient evidence'})[j.independence.status]||j.independence.status)}</b> ${esc(j.independence.reason)}</p>
 ${j.results.map(r=>`<div class="eval-round"><div class="row spread"><b>Round ${r.cycle}</b><b>${r.score} pts</b></div>
 ${r.parts.map(m=>`<div class="eval-line">${esc(m.name)} <span>${m.points} / ${m.weight}</span></div>`).join('')}
 ${r.blocks.length?'<p class="red">'+r.blocks.map(esc).join(',')+'</p>':''}</div>`).join('')}
 <h3>Question details</h3>${(j.items||[]).map(a=>`<details><summary>Round ${a.cycle} · ${esc(a.qid)} ${esc(a.prompt.slice(0,24))}</summary>
 ${evidence(a)}<p>Original scores ${Object.entries(a.rating.scores).map(([k,v])=>esc(j.criteria[k])+' '+esc(v)).join(' · ')||(a.rating.ok?'Separate check passed':'Separate check failed')}</p>${a.rating.flags.map(f=>`<p>${esc(f.group)} · ${esc(f.item)} ${a.decisions[f.key]==='dismiss'?'Dismissed':'Confirmed'}</p>`).join('')}</details>`).join('')}`,
 eb('download','Export details')+eb('records','Runs','primary')]
}
function paintEval(info){
 evalInfo=info
 const j=info.job
 const title=!j?'Start evaluation':j.state==='done'?'Evaluation report':j.state==='review'?'Needs review':j.state==='paused'?'Evaluation paused':'Evaluation running'
 const [body,buttons]=!j?renderIntro(info.plan,info.revision):j.state==='done'?renderReport(j):j.state==='review'?renderReview(j):renderProgress(j)
 evaluation.innerHTML=`<div class="row spread eval-head"><h2>${title}</h2>${eb('close','Close','plain')}</div><div class="eval-body">${body}</div><div id="evalError" role="alert"></div><footer>${buttons}</footer>`
 if(!j)setupAgent(info.plan.agents)
 evaluation.scrollTop=0
}
function evalError(msg){if($('#evalError'))$('#evalError').textContent=msg}
evaluation.addEventListener('cancel',e=>{if(inFlight)e.preventDefault()})
evaluation.onclick=async e=>{
 const b=e.target.closest('[data-eval]')
 if(!b||inFlight)return
 const code=b.dataset.eval
 if(code==='close')return evaluation.close()
 if(code==='download')return download(evalInfo.job,'Evaluation details-'+selection)
 if(code==='records'){evaluation.close();return act('page','run')}
 if(code==='cancel'&&!confirm('Stop this run? Used quota cannot be refunded. Incomplete runs receive no score.'))return
 const data={sid,cmd:code,job:selection}
 if(code==='start')Object.assign(data,{agent:$('#evalAgent').value,consent:true,revision:evalInfo.revision,digest:evalInfo.plan.digest})
 if(['dismiss','confirm'].includes(code)){
  if(!confirm(code==='confirm'?'Confirm this critical issue and fail the run?':'Dismiss this false positive and remove its deduction?'))return
  Object.assign(data,{cmd:'decide',choice:code,seq:evalInfo.job.seq,cycle:+b.dataset.cycle,pos:+b.dataset.pos,key:b.dataset.key})
 }
 inFlight=true;b.disabled=true
 try{await receiveEval(await api('evaluation',data),true)}
 catch(err){evalError(err.message)}
 finally{inFlight=false;b.disabled=false;if($('#evalAgent'))setupAgent(evalInfo.plan.agents);watchEvaluation()}
}
