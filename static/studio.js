'use strict'
let models=[],studioModel=localStorage.studioModel||'',runners=[],planInfo=null
function modelPage(){
 const groups=new Map()
 for(const m of models){if(!groups.has(m.group))groups.set(m.group,[]);groups.get(m.group).push(m)}
 return `<div class="stack model-page"><div><h1>Models</h1><p class="muted">Fetch a provider’s catalog and choose models for question drafting and evaluation.</p></div>${modelSettings()}
 ${models.length?[...groups.values()].map(group=>{
  const m=group[0]
  return `<section class="card pad"><div class="row spread"><h2 class="wrap">${esc(m.provider)}</h2>${pill(m.hasKey?'Key saved':'No API key','green')}</div>
  <p class="muted wrap">${esc(m.url)}</p>
  <div class="row model-actions">${btn('studio-fetch','Fetch models','down','primary',m.id)}${btn('studio-model','Edit','edit','',m.id)}${btn('studio-remove','Remove','trash','danger',m.id)}</div>
  <div class="model-items"><b>${group.length} selected</b>${group.map(item=>`<div class="row spread"><span class="wrap">${esc(item.model)}</span>${btn('studio-test','Test connection','play','plain link',item.id)}</div>`).join('')}</div></section>`
 }).join(''):empty('Connect your first model','Choose Add model to enter your base URL and API key, then fetch the available models.')}
 <small>Only selected models appear in the default model list. Some listed models may require additional permissions or a different API. Testing uses a short prompt.</small></div>`
}
function modelDialog(id,autoFetch=false){
 const m=models.find(x=>x.id===id),initial=m?models.filter(x=>x.group===m.group).map(x=>x.model):[]
 const selected=new Set(initial)
 let catalog=[],visible=[],version=0
 dialog(m?'Edit models':'Add models',`<div class="picker">
 <label>Connection name<input name="label" placeholder="Provider name" maxlength="180" value="${esc(m?.provider)}"></label>
 <label>Base URL<input required name="url" type="url" placeholder="https://your-provider.example/v1" value="${esc(m?.url)}" ${m?'readonly':''}></label>
 <label>API key<input type="password" name="key" autocomplete="new-password" placeholder="${m?.hasKey?'Leave blank to keep saved key':'Optional for local servers'}"></label>
 ${m?.hasKey?'<label class="pick-check"><input type="checkbox" name="clear">Remove saved key</label>':''}
 <div class="row spread pick-head"><b id="pickCount" aria-live="polite"></b><button type="button" id="fetchModels">${ic('down')}Fetch models</button></div>
 <div id="pickError" class="red" role="alert"></div>
 <div id="pickList" hidden>
 <div class="row pick-search"><input type="search" placeholder="Search model IDs" aria-label="Search model IDs" id="filterModels"><label class="pick-check"><input type="checkbox" id="pickedOnly">Selected only</label></div>
 <label class="pick-check pick-bulk"><input type="checkbox" id="pickAll"><span></span></label>
 <div id="modelChoices"></div></div>
 <details id="manualModels" open><summary>Edit model IDs manually</summary>
 <textarea name="model" rows="2" aria-label="Model IDs" placeholder="One model ID per line">${esc(initial.join('\n'))}</textarea></details>
 <small>Fetch uses GET /models. Use a new connection for a different base URL. Keys stay in a private, unencrypted local file.</small></div>`,async form=>{
  if(!selected.size)throw Error('Select at least one model or enter an ID manually.')
  const removed=initial.filter(x=>!selected.has(x))
  if(removed.length&&!confirm('Remove '+removed.length+' previously selected model(s) from this connection? Saved results will remain.'))return
  const data=await api('studio',{cmd:'save',id,revision:m?.revision,...Object.fromEntries(form),models:[...selected]})
  models=data.models
  if(!studioModel||studioModel.startsWith('api:')&&!models.some(x=>x.id===studioModel))localStorage.studioModel=studioModel=data.id
  modal.close();$('#fields').replaceChildren();await load();toast('Saved '+selected.size+(selected.size===1?' model':' models'))
 },'Save')
 const form=$('#edit'),box=$('#modelChoices'),bulk=$('#pickAll'),filter=$('#filterModels'),only=$('#pickedOnly'),manual=form.elements.model,fetchBtn=$('#fetchModels')
 function count(){
  $('#pickCount').textContent=selected.size+' selected'+(catalog.length?' · '+catalog.length+' fetched':'')
  const n=visible.filter(x=>selected.has(x)).length
  bulk.checked=!!n&&n===visible.length;bulk.indeterminate=n>0&&n<visible.length;bulk.disabled=!visible.length
  bulk.nextElementSibling.textContent=(filter.value||only.checked?'Select all matches':'Select all')+' ('+visible.length+')'
 }
 function draw(reset=true){
  const query=filter.value.trim().toLowerCase()
  visible=[...new Set([...catalog,...selected])].filter(x=>(!only.checked||selected.has(x))&&x.toLowerCase().includes(query))
  box.innerHTML=visible.map((x,i)=>`<label class="pick-check"><input type="checkbox" data-pick="${i}" ${selected.has(x)?'checked':''}><span>${esc(x)}</span>${catalog.includes(x)?'':'<small>Manual</small>'}</label>`).join('')||'<p class="muted">No matching models</p>'
  if(reset)box.scrollTop=0
  count()
 }
 function sync(){manual.value=[...selected].join('\n')}
 manual.oninput=()=>{
  selected.clear()
  for(const key of manual.value.split(/[\n,，]/).map(x=>x.trim()).filter(Boolean))selected.add(key)
  draw()
 }
 filter.onkeydown=e=>{if(e.key==='Enter')e.preventDefault()}
 filter.oninput=only.onchange=()=>draw()
 box.onchange=e=>{
  const key=visible[+e.target.dataset.pick]
  if(!key)return
  e.target.checked?selected.add(key):selected.delete(key)
  sync();if(only.checked)draw(false);else count()
 }
 bulk.onchange=()=>{for(const key of visible)bulk.checked?selected.add(key):selected.delete(key);sync();draw(false)}
 for(const el of [form.elements.url,form.elements.key,form.elements.clear].filter(Boolean)){
  el.oninput=()=>{version++;catalog=[];$('#pickList').hidden=true;$('#manualModels').open=true;count()}
 }
 fetchBtn.onclick=async()=>{
  if(!form.elements.url.reportValidity())return
  const seq=++version
  fetchBtn.disabled=true;fetchBtn.textContent='Fetching…';$('#pickError').textContent=''
  try{
   const data=await api('studio',{cmd:'discover',id,revision:m?.revision,url:form.elements.url.value,key:form.elements.key.value,clear:!!form.elements.clear?.checked})
   if(!fetchBtn.isConnected||!modal.open||seq!==version)return
   catalog=data.ids;filter.value='';only.checked=false
   $('#pickList').hidden=false;$('#manualModels').open=false;draw();filter.focus({preventScroll:true})
  }catch(err){if(fetchBtn.isConnected&&seq===version)$('#pickError').textContent=err.message}
  finally{fetchBtn.disabled=false;fetchBtn.innerHTML=ic('down')+'Fetch models'}
 }
 count()
 if(autoFetch)fetchBtn.click()
}
function currentModel(){return runners.find(x=>x.id===studioModel&&x.installed)}
function modelSettings(){
 return `<div class="card pad default-model"><div><h2>Default model</h2><p class="muted">Used for all plans, question drafts, rubric suggestions and skill evaluations in this browser.</p></div>
 <select id="defaultModel" aria-label="Default model">${opts([['','Choose a model'],...runners.filter(x=>x.installed).map(x=>[x.id,x.label])],studioModel)}</select></div>`
}
function modelHint(){
 return `<button class="plain link model-link" data-act="page" data-id="models" title="Change in Models">${ic('settings')}${esc(currentModel()?.label||'Choose a default model')}</button>`
}
function studioPage(){
 if(!S)return empty('Create a plan first','Link a skill to an evaluation plan to start.')
 const runner=currentModel(),count=S.questions.length,rounds=S.settings.rounds,mark=S.settings.threshold,calls=count*rounds*2+1
 const errors=planInfo?.errors||[],locked=activeEval||!runner||!boundSkill()||errors.length||!planInfo
 const disabled=locked?'disabled':''
 const task=(opt,title,desc,label)=>`<section class="card pad mode-card ${opt?'mode-improve':''}">
 <div class="mode-icon">${ic(opt?'layers':'play')}</div>
 <h2>${title}</h2><p>${desc}</p>
 <div class="mode-limits">${opt?`<label>Max rewrites <select id="optLimit" ${disabled}>${opts([1,2,3,4,5].map(n=>[n,n]),2)}</select></label><small id="optCost">Up to ${3*calls+2} calls</small>`:`<small>${rounds} ${rounds===1?'round':'rounds'} · ${calls} model calls</small>`}</div>
 <button class="${opt?'primary':''}" data-act="${opt?'studio-optimize':'studio-once'}" ${disabled}>${ic(opt?'back':'play')}${label}</button></section>`
 return `<div class="stack studio"><div class="row spread"><h1>AI Studio</h1>${modelHint()}</div>
 <section class="card pad studio-plan"><label>Evaluation plan<select id="studioPlan">${opts(list.filter(x=>!x.removed).map(x=>[x.id,x.name]),sid)}</select></label>
 <div class="studio-meta"><span class="row">${bindingButton()}</span><span>${count} ${count===1?'question':'questions'} · Pass mark <b>${mark} / 100</b></span></div></section>
 ${activeEval?`<div class="row spread card pad"><b>${esc(activeEval.stage)}</b>${btn('evaluate',evalLabel(),'play','primary')}</div>`:!runner?`<div class="note">Choose a model in Models to begin. ${modelHint()}</div>`:errors.length?`<div class="note warn">${errors.map(esc).join('<br>')} ${btn('page','Open plan','right','plain link','tree')}</div>`:''}
 <div class="mode-grid">
 ${task(false,'Evaluate once','Run the full plan and see the scores and reasons for deductions. The skill stays unchanged.','Evaluate once')}
 ${task(true,'Optimize until passed','Test the original first. Improve a copy and retest until it meets all plan requirements or reaches the rewrite limit. Review the changes before applying.','Optimize skill')}
 </div>
 <div class="studio-note">${ic('shield')}<span>Critical findings require your review. Starting a run sends skill text, questions, responses and grading criteria to the selected provider and may use paid quota. Call estimates exclude up to two automatic retries per malformed grading or independence response.</span></div></div>`
}
async function startStudio(optimize){
 if(inFlight||activeEval||!currentModel()||!planInfo||!boundSkill())return
 const scope=sid
 const data={cmd:'start',sid,agent:studioModel,digest:planInfo.digest,revision:rev,consent:true}
 if(optimize)Object.assign(data,{optimize:true,target:S.settings.threshold,limit:+$('#optLimit').value})
 inFlight=true
 evaluation.innerHTML='<div class="eval-body">Starting evaluation…</div>';evaluation.showModal()
 try{
  const result=await api('evaluation',data)
  if(scope!==sid)return
  await receiveEval(result,true)
  if(page==='studio')render()
 }catch(e){evaluation.close();toast(e.message);await load()}
 finally{inFlight=false;watchEvaluation()}
}
function rubricPreview(groups){
 function branch(n){
  const old=locate(S.groups,n.id)
  const delta=old&&!n.items&&old.weight!==n.weight?old.weight+' → ':''
  return `<li><div><b>${esc(n.name)}</b> ${n.priority==='high'?pill('Critical','amber'):''} ${!old?pill('New','green'):''}<span class="shade">${delta}${n.items?sum(n.items):n.weight} pts</span></div>
  ${n.description?`<small>${esc(n.description)}</small>`:''}${n.items?`<ul>${n.items.map(branch).join('')}</ul>`:''}</li>`
 }
 return '<ul class="preview-tree">'+groups.map(branch).join('')+'</ul>'
}
function assistPlan(isTree){
 if(!currentModel())return dialog('Choose a model','<p>Select a default model in Models first.</p>'+btn('studio-settings','Open Models','settings'),null)
 if(!boundSkill())return edit('suite',sid)
 const scope=sid,revision=rev,digest=boundSkill().digest,model=studioModel
 const title=isTree?'Optimize rubric':'Generate questions'
 const target=!isTree&&query.c&&query.c!=='-'?query.c:''
 const fields=isTree?'':`<label>Scoring area<select name="criterion">${opts([['','Entire plan'],...nodePaths(S.groups)],target)}</select></label><label>Number of questions<input name="count" type="number" value="3" min="1" max="10" required></label>`
 const request=isTree?'Simplify the scoring structure and clarify each criterion without losing coverage.':'Generate distinct, realistic tasks including edge cases and normal behavior.'
 dialog(title,`<p class="muted wrap">${esc(S.name)} · ${esc(currentModel().label)}</p>${fields}
 <label>Instructions <small>(optional)</small><textarea rows="3" name="instructions" placeholder="${request}"></textarea></label>
 <p class="muted">Shares the skill, rubric, topic counts and score summary with the selected model. Review the proposal before saving.</p>`,async form=>{
  const token=$('#fields textarea')
  $('#save').textContent='Generating…'
  let r
  try{r=await api('studio',{cmd:isTree?'rubric':'draft',sid:scope,revision,digest,model,count:+form.get('count'),criterion:form.get('criterion')||'',message:String(form.get('instructions')).trim()||request})}
  finally{if(token.isConnected)$('#save').textContent='Generate'}
  if(!token.isConnected||!modal.open||scope!==sid)return
  if(isTree){
   dialog('Review rubric',`<p class="wrap">${esc(r.reason)}</p><small>100 points · Existing question links and priority levels are preserved.</small>${rubricPreview(r.groups)}`,async()=>{
    if(scope!==sid||rev!==revision)throw Error('Plan changed. Refresh and try again.')
    await saveTree(r.groups,{})
    modal.close()
   },'Apply rubric')
  }else{
   const preview=r.questions.map((q,i)=>`<label class="draft"><input type="checkbox" data-draft="${i}" checked><span><b>${esc(q.topic)}</b><p>${esc(q.prompt)}</p><small>Scoring guide · ${esc(q.rubric)}</small><p class="shade">${esc(q.criteria.map(k=>all().find(n=>n.id===k)?.name||k).join(' · '))}</p></span></label>`).join('')
   dialog('Review questions',`<div class="stack drafts">${preview}</div>`,async()=>{
    const questions=[...modal.querySelectorAll('[data-draft]:checked')].map(x=>r.questions[+x.dataset.draft])
    if(!questions.length)throw Error('Select a draft first.')
    await api('studio',{questions,digest,revision,sid:scope,cmd:'accept'})
    modal.close();page='question';query={};qpage=Math.floor(S.questions.length/12)
    await load();toast('Questions added')
   },'Add selected')
  }
 },'Generate')
}
async function studioAction(a,id){
 if(a==='studio-once'||a==='studio-optimize')return startStudio(a==='studio-optimize')
 if(a==='studio-draft'||a==='studio-rubric')return assistPlan(a==='studio-rubric')
 if(a==='studio-settings'){modal.close();return act('page','models')}
 if(a==='studio-model'||a==='studio-fetch')return modelDialog(id,a==='studio-fetch')
 if(a==='studio-test'){toast('Testing connection…');await api('studio',{cmd:'test',model:id});return toast('Connection successful')}
 if(a==='studio-remove'){
  if(!confirm('Remove this connection, all its selected models and its saved key?'))return
  await api('studio',{cmd:'delete',id,revision:models.find(m=>m.id===id)?.revision,confirm:true})
  return load()
 }
}
document.addEventListener('change',e=>{
 if(e.target.id==='studioPlan'){sid=e.target.value;query={};closed.clear();$('#content').innerHTML='<p class="muted">Loading plan…</p>';load().catch(e=>toast(e.message))}
 if(e.target.id==='defaultModel'){localStorage.studioModel=studioModel=e.target.value;toast('Default model saved')}
 if(e.target.id==='optLimit'){const n=+e.target.value;$('#optCost').textContent='Up to '+(n+(n+1)*(S.questions.length*S.settings.rounds*2+1))+' calls'}
})
function optStats(opt){
 if(!opt)return ''
 return `<div class="opt-box"><b>Target ${opt.target} · Rewrite ${opt.step} of ${opt.limit}</b>
 ${opt.history.map(h=>`<div class="eval-line">${h.step?'Revision '+h.step:'Original'} <b>${h.score} pts · ${esc(h.verdict)}</b></div>`).join('')}
 ${opt.eligible&&opt.step?eb('preview','Review changes','primary'):opt.eligible?'<p>Original meets the target.</p>':opt.step===opt.limit&&opt.history.length>opt.limit?'<p>Target missed. Original unchanged.</p>':''}</div>`
}
async function showProposal(){
 const j=evalInfo.job,data={sid,job:j.id,digest:j.digest}
 const result=await api('studio',{...data,cmd:'proposal'})
 const note=result.applied?'Backup saved at '+result.applied:result.writable?'Updates the local SKILL.md only. A backup will be saved.':'Read-only source. Download the revised file.'
 dialog('Review skill changes','<p class="wrap">'+esc(j.skill)+' · '+esc(note)+'</p><pre class="diff">'+esc(result.diff)+'</pre><button type="button" id="saveMD">Download SKILL.md</button>',
 result.writable&&!result.applied?async()=>{
  const applied=await api('studio',{...data,cmd:'apply',confirm:true})
  modal.close();evaluation.close();await load()
  dialog('Skill updated','<p class="wrap">Original saved to '+esc(applied.backup)+'</p>',null)
 }:null,'Back up and apply')
 $('#saveMD').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([result.body],{type:'text/markdown'}));a.download='SKILL.md';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)}
}
