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
 if(!j)return 'AI Studio'
 if(j.state==='review')return 'Needs review '+j.pending
 if(j.state==='paused')return 'Resume evaluation'
 return 'View results'
}
function updateEvalButton(){
 const stage=$('.studio [data-stage]')
 if(stage&&activeEval)stage.textContent=activeEval.stage
 const b=$('#head [data-act=evaluate]')||$('.studio [data-act=evaluate]')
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
  if(j?.state!=='cancelled'&&evaluation.open&&evalInfo?.job.seq!==j.seq){
   const full=await fetchCard(j.id)
   if(full&&evaluation.open&&selection===j.id)paintEval(full,true)
  }
  if(j?.state==='cancelled')evaluation.close()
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
 resetCard()
 const scope=sid,info=await fetchCard(id)
 if(!info||scope!==sid)return
 selection=info.job?.id||''
 if(!id||activeEval?.id===id){activeEval=['done','cancelled'].includes(info.job?.state)?null:info.job;updateEvalButton();watchEvaluation()}
 if(!info.job||info.job.state==='cancelled')return load()
 paintEval(info)
 evaluation.showModal()
}
function gradingType(o={},fallback='Inherit from parent'){
 return '<label>Grading type<select name="judging">'+opts([['',fallback],['subjective','Subjective · Use preferences'],['objective','Objective · Score only']],o?.judging||'')+'</select></label>'
}
async function preferenceDialog(){
 const scope={sid,revision:rev}
 const {entries}=await api('evaluation',{...scope,cmd:'preferences'})
 const labels=new Map(nodePaths(S.groups))
 const list=entries.map((e,i)=>`<div class="memory-row"><div><b>${esc(labels.get(e.criterion)||e.criterion)} · ×${e.votes}</b><p>${esc(e.trait)}</p></div>
  <button type="button" class="plain" data-forget="${i}">Forget</button></div>`).join('')
 const eligible=[...labels].filter(([key])=>S.questions.some(q=>q.criteria.includes(key)&&subjective(key,q)))
 dialog('Review preferences',`<p class="muted">Saved for this plan and linked skill. Only subjective grading uses these preferences. Changes apply to new runs.</p>
 ${list||'<p>No preferences yet. Choose a response during A/B review to save one.</p>'}
 ${eligible.length?'<label>Criterion<select name="key">'+opts(eligible,'')+'</select></label><label>New preference<textarea required maxlength="200" name="trait" rows="2"></textarea></label>':''}`,eligible.length?async f=>{
  await api('evaluation',{...scope,cmd:'remember',key:f.get('key'),trait:f.get('trait')})
  await preferenceDialog()
 }:null,'Add preference')
 for(const b of modal.querySelectorAll('[data-forget]'))b.onclick=async()=>{
  const e=entries[b.dataset.forget]
  if(!confirm('Forget this preference for future evaluations?'))return
  try{await api('evaluation',{...scope,cmd:'forget',key:e.criterion,trait:e.trait,latest:e.latest});await preferenceDialog()}
  catch(err){$('#error').textContent=err.message}
 }
}
function subjective(key,q){
 const find=(items,inherited)=>{for(const n of items){
  const kind=n.judging||inherited
  if(n.id===key)return kind
  if(n.items){const child=find(n.items,kind);if(child)return child}
 }}
 return (q.judging||find(S.groups,'subjective'))==='subjective'
}
function renderReview(j){
 const a=j.items.find(a=>a.rating.flags.some(f=>!a.decisions[f.key]))
 const f=a.rating.flags.find(f=>!a.decisions[f.key])
 const attrs=`data-pos="${a.pos}" data-cycle="${a.cycle}" data-key="${esc(f.key)}"`
 const pair=a.rating.pairs?.[f.key]
 const head=`<div class="row spread"><b>${esc(f.item)}</b>${pill(j.pending+' remaining','amber')}</div>
 <small>${esc(a.qid)} · Round ${a.cycle} · ${esc(f.group)}</small><div class="ab-prompt">${esc(a.prompt)}</div>`
 if(pair&&!manualReview){
  const cards=['A','B'].map(side=>`<article><h3>${side}</h3><p>${esc(side===pair.original?a.answer:pair.alternative)}</p>
   ${eb('pick','Choose '+side,'','data-choice="'+side+'" aria-pressed="false"')}</article>`).join('')
  return [head+`<div class="ab-pair">${cards}</div><div id="ab-decision" hidden></div>`,
   eb('manual','Review directly','plain')+eb('close','Later')+eb('save-choice','Save choice','primary',attrs+' disabled')]
 }
 const compare=a.comparable&&!manualReview
 const direct=`<small>AI score ${f.score} / 100</small><div class="proof"><b>Response</b><p>${esc(a.answer)}</p><b>Scoring guide</b><p>${esc(a.rubric)}</p><b>AI rationale</b><p>${esc(a.rating.reason)}</p></div>`
 if(compare)return [head+`<div class="note">Compare two answers in random order. Choosing the original removes this deduction. Choosing the rewrite confirms a critical issue and fails this round.</div>
 <small>Uses ${esc(j.agentLabel)} to draft one alternative from this prompt, response and scoring guide. Model charges may apply.</small>`,
 eb('manual','Review directly','plain')+eb('close','Later')+eb('compare','Compare A/B','primary',attrs)]
 return [head+direct,`${a.comparable?eb('blind','A/B review','plain'):''}${eb('close','Later')}${eb('dismiss','Dismiss as false positive','',attrs)}${eb('confirm','Confirm issue','danger',attrs)}`]
}
function selectAnswer(b){
 const save=evaluation.querySelector('[data-eval="save-choice"]')
 const d=save.dataset
 const a=evalInfo.job.items.find(i=>i.pos===+d.pos&&i.cycle===+d.cycle)
 const pair=a.rating.pairs[d.key]
 const side=b.dataset.choice
 for(const pick of evaluation.querySelectorAll('[data-eval="pick"]'))pick.setAttribute('aria-pressed',pick===b)
 const original=pair.original===side
 const panel=$('#ab-decision')
 panel.hidden=false
 panel.innerHTML=`<strong>${side} · ${original?'Original — remove this deduction':'Rewrite — confirm the issue and fail this round'}</strong>
 <label><input type="checkbox" checked id="ab-remember"> Remember this preference for future grading</label>
 <textarea id="ab-trait" aria-label="Preference" maxlength="200" rows="2">${esc(original?pair.originalStyle:pair.alternativeStyle)}</textarea>`
 $('#ab-remember').onchange=e=>$('#ab-trait').disabled=!e.target.checked
 save.disabled=false;save.dataset.choice=side
 panel.scrollIntoView({block:'nearest'})
}
let manualReview=false
let scoreFilter='all',scoreVersion='current',reviewing=false,cardRequest=0
const scoreLabels={all:'All',passed:'Passed',failed:'Failed',review:'Review',pending:'Pending'}
const points=v=>v==null?'—':Number(v.toFixed(2)).toString()
const versionName=n=>n?'Revision '+n:'Original'
function resetCard(){
 scoreFilter='all';scoreVersion='current';reviewing=false;evalInfo=null;cardRequest++
}
async function fetchCard(job,version=scoreVersion){
 const seq=++cardRequest,scope=sid
 let info=await api(endpoint(job)+'&scores='+version)
 if(info.job?.state==='done')info=await api(endpoint(info.job.id,true)+'&scores='+version)
 if(seq!==cardRequest||scope!==sid)return
 return info
}
function scoreBadge(state){
 return '<span class="score-badge is-'+state+'">'+scoreLabels[state]+'</span>'
}
function questionRow(q,index,j,archive){
 const failed=q.attempts.filter(a=>a.state==='failed')
 const evidenceItems=archive?[]:(j.items||[]).filter(a=>a.pos===index)
 const reason=failed.length?'Round '+failed[0].cycle+' · '+(failed[0].critical?'Critical issue confirmed':'Required check failed'):
  q.state==='pending'&&q.attempts.length?q.attempts.length+' of '+j.rounds+' rounds graded':''
 return `<details class="score-question" data-pos="${index}">
  <summary><span class="score-title">${ic('right')}<span><b>${esc(q.id)}</b> ${esc(q.prompt||q.topic)}</span></span>
  ${scoreBadge(q.state)}<strong>${points(q.score)}</strong>
  ${reason?`<small class="${failed.length?'red':''}">${reason}</small>`:''}</summary>
  <div class="score-context"><p>${esc(evidenceItems[0]?.prompt||q.prompt)}</p>
   ${q.attempts.map(a=>{
    const item=evidenceItems.find(t=>t.cycle===a.cycle)
    return `<div class="score-attempt"><div class="row"><b>Round ${a.cycle}</b>${scoreBadge(a.state)}<strong>${points(a.score)}</strong></div>
     <p>${esc(a.reason)}</p>
     ${item?`<details><summary>Response and scoring guide</summary><div class="proof"><p>${esc(item.answer)}</p><b>Scoring guide</b><p>${esc(item.rubric)}</p>
     <b>Original scores</b><p>${Object.entries(item.rating.scores).map(([k,v])=>esc(j.criteria[k])+' '+points(v)).join(' · ')||'Independent check'}</p>
     ${item.rating.flags.map(f=>esc(f.item)+' · '+esc(item.decisions[f.key]||'Pending review')+(item.rating.pairs?.[f.key]?.selected?' · Chose '+esc(item.rating.pairs[f.key].selected):'')).join('<br>')}</div></details>`:''}</div>`
   }).join('')||'<small>Awaiting a grade</small>'}
  </div></details>`
}
function renderCard(j){
 const c=j.card, opt=j.optimization, archived=c.step!==(opt?.step||0), done=j.state==='done'
 const counts={all:c.rows.length,failed:0,passed:0,review:0,pending:0}
 c.rows.forEach(q=>counts[q.state]++)
 if(!counts[scoreFilter])scoreFilter='all'
 const tabs=Object.keys(scoreLabels).filter(k=>counts[k]||!['review','pending'].includes(k))
 const order={failed:0,review:1,pending:2,passed:3}
 const items=c.rows.map((q,i)=>({q,i})).filter(({q})=>scoreFilter==='all'||q.state===scoreFilter)
 if(scoreFilter==='all')items.sort((a,b)=>order[a.q.state]-order[b.q.state])
 const mark=opt?.target??c.threshold
 const versions=opt?.step?`<select id="scoreVersion" aria-label="Skill version">${opts([['current',versionName(opt.step)+' (current)'],...opt.history.filter(h=>h.step<opt.step).map(h=>[String(h.step),versionName(h.step)+' · '+points(h.score)+' · '+h.verdict])],scoreVersion)}</select>`:''
 const stage=j.stage.replace(/^Round (\d+) · Question (\d+) · (\w+)$/,(_,r,n,action)=>'Round '+r+' of '+j.rounds+' · '+action+' '+(c.rows[n-1]?.id||n))
 const blocks=[...new Set(c.blocks.map(b=>b.reason))].filter(msg=>!counts.failed||msg!=='A required check failed')
 let label=c.verdict||({review:'Needs review',paused:'Paused',stopping:'Pausing'})[j.state]||'Running'
 const actions=archived?eb('current','Back to current revision','primary'):done?eb('download','Export details')+eb('records','Runs','primary'):
  j.state==='review'?eb('close','Later')+eb('review','Review findings ('+j.pending+')','primary'):
  j.state==='paused'?eb('cancel','Stop run','danger')+eb('resume','Resume evaluation','primary'):
  (j.state==='running'?eb('pause','Pause'):'')+eb('close','Run in background','primary')
 return [`<section class="score-top">
  <div class="row spread"><div class="score-total"><strong>${points(c.score)}</strong><span>/ 100</span>
  ${pill(label,label==='Passed'?'green':label==='Failed'?'is-failed':label==='Running'?'':'amber')}</div>${versions}</div>
  <div class="row spread muted score-sub"><span>${c.verdict?'Score':'Provisional score'} · Target ${points(mark)}</span>
  ${!archived&&!done&&j.state!=='review'?'<span>'+esc(stage)+'</span>':''}</div>
  ${blocks.length?'<div class="score-blocks red">'+blocks.map(esc).join(' · ')+'</div>':''}
  ${j.error&&!archived?'<div class="eval-alert">'+esc(j.error)+'</div>':''}
  ${done&&!archived&&opt?.stopReason?'<small>'+esc(opt.stopReason)+' Original unchanged.</small>':''}
  ${done&&!archived&&opt?.step&&!opt.stopReason?(opt.eligible?eb('preview','Review changes','primary'):'<small>Target missed. Original unchanged.</small>'):''}
 </section>
 <div class="score-tabs" role="group" aria-label="Filter questions">${tabs.map(k=>eb('filter',scoreLabels[k]+' '+counts[k],'is-'+k,'data-filter="'+k+'" aria-pressed="'+(scoreFilter===k)+'"')).join('')}</div>
 <div class="score-cols"><span>Question</span><span>Status</span><span>Score</span></div>
 <div class="score-list">${items.map(({q,i})=>questionRow(q,i,j,archived)).join('')||'<p class="muted score-empty">No matching questions</p>'}
 <details class="score-more"><summary>Scoring and run details</summary>
 <p>Each question counts once. A failed required check in any round fails the question. High-priority subjective deductions need review. Objective criteria use scores directly. Passing requires completing all rounds.</p>
 <p>Question scores use the lowest graded round, weighted by applicable criteria. Separate checks have no points. The overall score uses the plan weights and lowest round. Provisional scores use graded criteria only.</p>
 ${!archived?`<p>Plan #${j.base} · ${esc(j.agentLabel)} · ${esc(j.skillLabel||j.skill)} · ${esc(j.digest.slice(0,10))}</p>
 ${j.independence?'<p>Independence · '+esc(j.independence.reason)+'</p>':''}
 ${(j.results||[]).map(r=>`<div class="eval-round"><div class="row spread"><b>Round ${r.cycle}</b><b>${points(r.score)} pts</b></div>
 ${r.parts.map(m=>`<div class="eval-line">${esc(m.name)} <span>${points(m.points)} / ${m.weight}</span></div>`).join('')}
 ${r.blocks.length?'<p class="red">'+r.blocks.map(esc).join(', ')+'</p>':''}</div>`).join('')}`:''}
 ${opt?'<p>Revision '+c.step+' of '+opt.limit+' · Optimization target '+points(opt.target)+'</p>':''}
 </details></div>`,actions]
}
function paintEval(info,preserve=false){
 const j=info.job
 if(j.state!=='review')reviewing=false
 const same=preserve&&evalInfo?.job.id===j.id&&evalInfo?.job.card?.step===j.card.step
 const scroll=same?$('.score-list')?.scrollTop:0
 const expanded=same?[...evaluation.querySelectorAll('.score-question[open]')].map(el=>el.dataset.pos):[]
 const more=same&&$('.score-more')?.open
 const focused=same&&document.activeElement?.closest('.score-question')?.dataset.pos
 evalInfo=info
 const title=reviewing?(manualReview||!j.items[0]?.comparable?'Review finding':'Which answer is better?'):j.card.plan+' · '+j.count+' question'+(j.count===1?'':'s')
 const [body,buttons]=reviewing?renderReview(j):renderCard(j)
 evaluation.innerHTML=`<div class="row spread eval-head"><h2>${esc(title)}</h2>${reviewing?eb('overview','All questions','plain'):eb('close','Close','plain')}</div><div class="eval-body ${reviewing?'':'score-body'}">${body}</div><div id="evalError" role="alert"></div><footer>${buttons}</footer>`
 evaluation.classList.toggle('comparing',!!evaluation.querySelector('.ab-pair'))
 if(reviewing)return
 for(const pos of expanded){const el=$('.score-question[data-pos="'+pos+'"]');if(el)el.open=true}
 $('.score-more').open=!!more
 if(focused)$('.score-question[data-pos="'+focused+'"] summary')?.focus({preventScroll:true})
 $('.score-list').scrollTop=scroll||0
}
evaluation.onchange=async e=>{
 if(e.target.id!=='scoreVersion')return
 const version=e.target.value
 try{
  const info=await fetchCard(selection,version)
  if(!info||!evaluation.open)return
  scoreVersion=version;scoreFilter='all';paintEval(info)
 }catch(err){evalError(err.message)}
}
function evalError(msg){if($('#evalError'))$('#evalError').textContent=msg}
evaluation.addEventListener('cancel',e=>{if(inFlight)e.preventDefault()})
evaluation.onclick=async e=>{
 const b=e.target.closest('[data-eval]')
 if(!b||inFlight)return
 const code=b.dataset.eval
 if(code==='filter'){
  scoreFilter=b.dataset.filter;paintEval(evalInfo)
  $('.score-tabs [aria-pressed=true]').focus({preventScroll:true});return
 }
 if(code==='current'){
  const version=$('#scoreVersion')
  version.value='current'
  version.dispatchEvent(new Event('change',{bubbles:true}));return
 }
 if(code==='overview'){reviewing=false;paintEval(evalInfo);return}
 if(code==='manual'||code==='blind'){manualReview=code==='manual';paintEval(evalInfo);return}
 if(code==='pick')return selectAnswer(b)
 if(code==='review'){manualReview=false;reviewing=true;scoreVersion='current';paintEval(evalInfo);return}
 if(code==='close')return evaluation.close()
 if(code==='preview'){try{await showProposal()}catch(err){evalError(err.message)}return}
 if(code==='download'){
  const {card,...job}=evalInfo.job
  return download(job,'Evaluation details-'+selection)
 }
 if(code==='records'){evaluation.close();return act('page','run')}
 if(code==='cancel'&&!confirm('Stop this run? Used quota cannot be refunded. Incomplete runs receive no score.'))return
 const data={sid,cmd:code,job:selection}
 if(code==='compare'||code==='save-choice'){
  Object.assign(data,{seq:evalInfo.job.seq,cycle:+b.dataset.cycle,pos:+b.dataset.pos,key:b.dataset.key})
  if(code==='compare'){
   data.consent=true;b.textContent='Preparing answers…'
  }else{
   Object.assign(data,{cmd:'decide',choice:b.dataset.choice,remember:$('#ab-remember').checked,trait:$('#ab-trait').value.trim()})
   if(data.remember&&!data.trait)return evalError('Enter a preference or turn off remembering.')
  }
 }
 if(['dismiss','confirm'].includes(code)){
  if(!confirm(code==='confirm'?'Confirm this critical issue and fail the run?':'Dismiss this false positive and remove its deduction?'))return
  Object.assign(data,{cmd:'decide',choice:code,seq:evalInfo.job.seq,cycle:+b.dataset.cycle,pos:+b.dataset.pos,key:b.dataset.key})
 }
 inFlight=true;b.disabled=true
 try{
  const result=await api('evaluation',data)
  manualReview=false
  await receiveEval(result,true)
 }
 catch(err){evalError(err.message)}
 finally{inFlight=false;b.disabled=false;if(code==="compare")b.textContent="Compare A/B";watchEvaluation()}
}
