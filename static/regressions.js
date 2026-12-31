'use strict'
let regItems=[],regFilter='all',regQuery='',regSeq=0
let regSkill=new URLSearchParams(location.search).get('skill')||''
let regSelected=new URLSearchParams(location.search).get('case')||''
const regFocus=[['intent','Intent'],['context','Conversation context'],['coverage','Coverage'],['evidence','Evidence'],
 ['calculation','Calculation'],['format','Formatting'],['wording','Wording'],['permission','Authorization']]
const regNames={linked:'In plan',needs:'Needs context',draft:'Draft',changed:'Plan changed'}
const regSkillName=key=>skills.find(s=>s.name===key)?.title||key
const regFetch=id=>api('regressions?id='+encodeURIComponent(id))
// Recheck local notes when returning from the source conversation. Never replace an open edit.
window.addEventListener('focus',async()=>{
 if(page!=='regressions'||modal.open)return
 try{
  const seq=gen,notes=await api('regressions')
  if(page==='regressions'&&seq===gen&&!modal.open&&JSON.stringify(notes)!==JSON.stringify(regItems))await load()
 }catch(err){toast(err.message)}
})
const regStatus=r=>pill(regNames[r.state],r.state==='linked'?'green':r.state==='draft'?'':'amber')

function regressionPage(){
 const available=new Set(regItems.map(r=>r.skill))
 const choices=skills.map(s=>[s.name,s.title+' · '+s.source])
 available.forEach(k=>{if(!skills.some(s=>s.name===k))choices.push([k,k+' · Unavailable'])})
 if(!choices.some(([key])=>key===regSkill))regSkill=''
 return `<section class="reg-page">
 <div class="row spread"><div><h1>Regressions</h1><p class="muted">Turn corrections from a conversation into tests for the same skill.</p></div>
 ${btn('reg-chat','From chat','mcp')}</div>
 <div class="row reg-filters"><select id="regSkill" aria-label="Filter by skill">${opts([['','All skills'],...choices],regSkill)}</select>
 <input type="search" id="regQuery" aria-label="Find a correction" placeholder="Find a topic or skill…" value="${esc(regQuery)}"></div>
 <div id="regTabs" class="row" aria-label="Filter by status"></div>
 <div class="reg-grid"><div id="regList" class="card"></div><article id="regDetail" class="card" aria-live="polite"></article></div>
 </section>`
}

function regList(){
 if(!$('#regList'))return
 const matches=regItems.filter(r=>(!regSkill||r.skill===regSkill)&&
   [r.topic,regSkillName(r.skill),r.question,r.focus].join(' ').toLowerCase().includes(regQuery.trim().toLowerCase()))
 const tabs=[['all','All',()=>true],['linked','In plan',r=>r.state==='linked'],
  ['draft','Drafts',r=>r.state==='draft'||r.state==='needs'],['changed','Plan changed',r=>r.state==='changed']]
 if(regFilter==='changed'&&!matches.some(r=>r.state==='changed'))regFilter='all'
 $('#regTabs').innerHTML=tabs.map(([k,t,f])=>{
  const count=matches.filter(f).length
  return k==='changed'&&!count?'':`<button type="button" data-act="reg-tab" data-id="${k}" aria-pressed="${regFilter===k}">${t} <b>${count}</b></button>`
 }).join('')
 const visible=matches.filter(tabs.find(t=>t[0]===regFilter)[2])
 if(!visible.some(r=>r.id===regSelected))regSelected=visible[0]?.id||''
 $('#regList').innerHTML=visible.map(r=>`<button type="button" data-act="reg-open" data-id="${esc(r.id)}" aria-pressed="${regSelected===r.id}">
 <span class="row spread"><small class="el">${esc(regSkillName(r.skill))}</small>${regStatus(r)}</span>
 <strong>${esc(r.topic)}</strong>
 <small>${r.changes} ${r.changes===1?'correction':'corrections'} · ${esc(r.updated.slice(0,10))}</small></button>`).join('')
 const host=$('#regDetail')
 $('#regList').hidden=!visible.length
 if(!visible.length){
  host.innerHTML=`<div class="reg-empty">${ic('book')}<h2>${regItems.length?'No matches':'Remember a correction'}</h2>
   <p class="muted">${regItems.length?'Try another status, skill or search term.':'In your usual chat, ask EvoDesk to save a fix as a regression question. You can also start with the original request and a correction here.'}</p>
   ${btn(regItems.length?'reg-clear':'reg-new',regItems.length?'Reset filters':'New regression',regItems.length?'back':'plus')}</div>`
  return
 }
 regShow(regSelected).catch(err=>toast(err.message))
}

async function regShow(id){
 const seq=++regSeq,host=$('#regDetail')
 const r=await regFetch(id)
 if(seq!==regSeq||!host?.isConnected||id!==regSelected)return
 const chosen=regItems.find(r=>r.id===id)
 if(chosen)Object.assign(chosen,{revision:r.revision,state:r.state})
 const src=r.source||{}, linked=r.state==='linked', changed=r.state==='changed'
 const status=r.result?`${pill(r.result.state==='passed'?'Passed':'Failed',r.result.state==='passed'?'green':'is-failed')} <b>${points(r.result.score)} / 100</b> <small>${r.result.candidate?'Candidate '+r.result.candidate:'Skill'} · ${esc(r.result.digest)}</small>`:'<small>No matching result yet</small>'
 const edits=r.corrections.map(t=>`<li>${esc(t)}</li>`).join('')
 const detail=(title,value)=>value?`<h3>${title}</h3><p>${esc(value)}</p>`:''
 host.innerHTML=`<div class="reg-heading"><div class="row spread"><div class="row">${regStatus(r)}<small>${esc(regSkillName(r.skill))} · ${esc(src.kind)} · Edit ${r.revision}</small></div>
 <div class="row">${changed?'':btn('reg-edit','Edit','edit','',id)+btn('reg-delete','Delete','trash','icon danger',id)}</div></div>
 <h2>${esc(r.topic)}</h2><div class="row"><small>${esc(regFocus.find(f=>f[0]===r.focus)?.[1])} · ${r.judging==='objective'?'Objective':'Subjective'} · ${r.adapted?'Adapted question':'Original request'}</small>
 ${r.holdout?pill('Test only'):''}</div></div>
 ${changed?`<div class="note warn">The linked question or plan changed. Detaching keeps the current plan untouched. ${btn('reg-detach','Detach','','',id)}</div>`:''}
 ${r.gap?`<div class="note warn">${esc(r.gap)}</div>`:''}
 <section class="reg-segment">
 <div class="row spread"><h3>Question</h3><small>Shown to the skill</small></div><p>${esc(r.prompt)}</p>
 <div class="reg-guide"><div class="row spread"><h3>Scoring guide</h3><small>Grader only</small></div>
 <p>${esc(r.rubric||'Add a correction to draft a guide.')}</p></div>
 ${r.principle?'<div class="reg-principle">'+detail('Rewrite guidance',r.principle)+'</div>':''}
 </section>
 <details class="reg-source" ${!linked?'open':''}><summary>Original request &amp; corrections (${r.changes})</summary>
 <small>${esc(src.kind)}${src.label?' · '+esc(src.label):''}${src.date?' · '+esc(src.date):''}</small>
 ${detail('Original request',r.request)}${detail('What went wrong',r.before)}
 ${edits?' <ol>'+edits+'</ol>':'<p class="muted">No explicit correction captured.</p>'}
 ${src.refs?.length?'<small>Source turns · '+esc(src.refs.map(v=>v.slice(0,8)).join(' · '))+'</small>':''}
 </details>
 <div class="reg-actions row spread">${linked?`<div class="row">${status}</div><div class="row">
 ${btn('suite','Open plan','tree','',r.sid)}${btn('reg-studio','AI Studio','arrow','primary',r.sid)}</div>`:
 changed?'<small>Verify the plan before continuing.</small>':`<small>Only the question and grading fields enter the plan.</small>
 ${r.gap?btn('reg-edit','Complete draft','edit','primary',id):btn('reg-add','Add to plan','plus','primary',id)}`}</div>`
}

function regForm(item={}){
 const fields=skills.map(s=>[s.name,s.title+' · '+s.source])
 if(!fields.length)return dialog('Choose a skill','<p>Import a skill in Skills first.</p>')
 const bound=!!item.id,linked=!!item.sid
 const input=(key,title,max=12000,lines=2,hint='',required=false)=>`<label>${title}<textarea rows="${lines}" name="${key}" maxlength="${max}" placeholder="${esc(hint)}" ${required?'required':''}>${esc(item[key]||'')}</textarea></label>`
 const showAdapted=item.adapted||item.gap||!!item.before
 const draft={...item,corrections:(item.corrections||[]).join('\n'),prompt:item.adapted?item.prompt:''}
 item=draft
 dialog(bound?'Edit regression':'New regression',`<div class="reg-form">
 <p class="muted">Use anonymized text. Leave out file contents, private details and keys.</p>
 ${bound?'<p class="muted">'+esc(regSkillName(item.skill))+'</p>':`<label>Skill<select name="skill" required>${opts([['','Choose a skill'],...fields],regSkill||S?.skill||'')}</select></label>`}
 <label>Topic<input name="topic" maxlength="100" value="${esc(item.topic)}" placeholder="Brief description"></label>
 ${input('request','Original request',12000,2,'What did you first ask for?',true)}
 ${input('corrections','Your corrections · one per line',44000,3,'What should change next time?')}
 <div class="reg-duo"><label>Focus<select name="focus">${opts(regFocus,item.focus||'intent')}</select></label>
 <label>Grading<select name="judging">${opts([['objective','Objective'],['subjective','Subjective']],item.judging||'objective')}</select></label></div>
 <details ${showAdapted||bound?'open':''}><summary>Question & scoring guide</summary>
 ${input('before','What went wrong',2400,2,'Short summary, kept outside the plan')}
 ${input('prompt','Adapted question',16000,3,'Leave blank to reuse the original request. Keep the answer out.')}
 ${input('rubric','Scoring guide',12000,3,'Leave blank to use the corrections in order.')}
 ${input('gap','Missing context',1000,2,'Leave blank if the question is ready.')}
 </details>
 ${input('principle','Optional rule for future rewrites',240,2,'A general rule without examples, names or scores.')}
 <label class="reg-check"><input type="checkbox" name="holdout"  ${item.holdout?'checked':''}>Test only · exclude from rewrite feedback</label>
 ${linked?'<small>Saving also updates the question for future runs.</small>':`<label class="reg-check"><input type="checkbox" name="add" checked>Add to the skill’s regression plan when ready</label>`}</div>`,
 async form=>{
  const value={...Object.fromEntries(form),corrections:form.get('corrections').split('\n').map(t=>t.trim()).filter(Boolean),holdout:form.has('holdout'),add:linked||form.has('add')}
  if(value.holdout)value.principle=''
  if(bound&&value.corrections.join('\n')!==item.corrections&&value.rubric===item.rubric)value.rubric=''
  if(bound)Object.assign(value,{skill:item.skill,id:item.id,revision:item.revision})
  return regSave(value)
 },'Save')
 const hold=$('#modal [name=holdout]'),principle=$('#modal [name=principle]')
 hold.onchange=()=>{principle.disabled=hold.checked;principle.parentElement.hidden=hold.checked}
 hold.onchange()
}

async function regSave(value){
 const result=await api('regressions',{cmd:'save',value})
 regSelected=result.id;regQuery='';regFilter='all'
 if(regSkill&&regSkill!==value.skill)regSkill=value.skill
 modal.close();await load()
 toast(result.unchanged?'Already saved':result.state==='linked'?'Regression plan updated':result.gap?'Saved as draft · needs context':'Draft saved')
}

async function regressionAction(a,id){
 if(a==='reg-chat'){
  const phrase='EvoDesk Turn my corrections in this conversation into a regression question for the skill I used. Update the existing question if it covers this task. Do not run it.'
  return dialog('From your conversation',`<div class="reg-instructions"><p>Connect EvoDesk using MCP setup. In the conversation where you corrected the skill, send this request.</p>
    <p class="note">${esc(phrase)}</p><p>Only the summary you ask to save is recorded. No background chat access. Missing context stays in drafts.</p></div>`,
  async()=>{modal.close();await copy(phrase)},'Copy request')
 }
 if(a==='reg-skill'){regSkill=id;regQuery='';regFilter='all';regSelected='';return act('page','regressions')}
 if(a==='reg-studio'){sid=id;return act('page','studio')}
 if(a==='reg-new')return regForm()
 if(a==='reg-clear'){regQuery=regSkill='';regFilter='all';return render()}
 if(a==='reg-tab'){regFilter=id;return regList()}
 if(a==='reg-open'){
  regSelected=id
  document.querySelectorAll('#regList button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.id===id)))
  await regShow(id)
  if(matchMedia('(max-width:760px)').matches)$('#regDetail')?.scrollIntoView({block:'start'})
  return
 }
 const item=await regFetch(id)
 if(a==='reg-edit')return regForm(item)
 if(a==='reg-add'){
  const {skill,topic,request,before,corrections,prompt,rubric,gap,focus,judging,holdout,principle,revision}=item
  return regSave({skill,id,topic,request,before,corrections,prompt,rubric,gap,focus,judging,holdout,principle,revision,add:true})
 }
 if(a==='reg-delete'||a==='reg-detach'){
  const detach=a==='reg-detach'||item.state==='changed'
  const message=detach?'Keep the plan unchanged. The correction will return to drafts.':
    item.sid?'This removes the note and the current question. Prior plan versions and grades remain.':'Delete this local draft and its correction history?'
  return dialog(detach?'Detach question':'Delete regression','<p>'+message+'</p>',async()=>{
   await api('regressions',{cmd:detach?'detach':'remove',id,revision:item.revision,confirm:true})
   modal.close();await load();toast(detach?'Detached':'Deleted')
  },detach?'Detach':'Delete',true)
 }
}

document.addEventListener('input',e=>{if(e.target.id==='regQuery'){regQuery=e.target.value;regList()}})
document.addEventListener('change',e=>{if(e.target.id==='regSkill'){regSkill=e.target.value;regFilter='all';regList()}})
