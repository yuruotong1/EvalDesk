'use strict'
function sharedPage(){
 const entries=ruleLibrary.map(r=>{
  const plans=new Set(r.uses.map(x=>x.sid)).size
  const usage=r.uses.map(x=>`<button type="button" data-act="suite" data-id="${esc(x.sid)}" class="plain link">${esc(x.plan)} · ${esc(x.scope)}</button>`).join('')
  return `<article class="card pad shared-card"><div class="row spread">
   <h2 class="wrap fill">${esc(r.name)}</h2>
   <div class="actions">${btn('rule-edit','Edit rule','edit','icon',r.id)}${btn('rule-delete','Delete rule','trash','icon danger',r.id)}</div></div>
   <p>${esc(r.body)}</p>
   ${usage?`<details><summary>Used in ${plans} ${plans===1?'plan':'plans'} · ${r.uses.length} ${r.uses.length===1?'link':'links'}</summary><div class="row">${usage}</div></details>`:'<small>Not linked yet</small>'}
   </article>`
 }).join('')
 return `<section class="stack rule-page"><h1>Shared rules</h1>
 <p class="muted">Write a rule once. Select it in a plan, category, criterion or question. Changes apply to future evaluations.</p>
 ${entries||'<div class="card pad rules-empty">'+ic('layers')+'<h2>Create your first shared rule</h2><p>Use the same grading requirement across several plans without copying it.</p>'+btn('rule-new','New rule','plus','primary')+'</div>'}</section>`
}
function rulePills(obj){
 return (obj?.ruleIds||[]).map(k=>{
  const r=ruleLibrary.find(x=>x.id===k)
  return r?`<span class="pill shared-pill" title="${esc(r.body)}">${ic('layers')}${esc(r.name)}</span>`:''
 }).join('')
}
function sharedFields(r){
 return `<label>Rule name<input data-rule-name maxlength="80" placeholder="Give this rule a short name" value="${esc(r?.name)}"></label>
 <label>Grading requirement<textarea data-rule-body maxlength="6000" rows="4" placeholder="What should the evaluator check?">${esc(r?.body)}</textarea></label>`
}
function sharedChoice(r,checked){
 return `<label><input name="ruleIds" type="checkbox" value="${esc(r.id)}" ${checked?'checked':''}>
 <span><b>${esc(r.name)}</b><small>${esc(r.body)}</small></span></label>`
}
function rulePicker(obj={},scope='',open=false){
 const selected=obj.ruleIds||[]
 return `<details class="rule-picker" ${open?'open':''}>
  <summary>Shared rules <span class="rule-count">${selected.length||''}</span></summary>
  <small>${esc(scope||'These rules apply to this item and its children.')}</small>
  <div class="rule-options">${ruleLibrary.map(r=>sharedChoice(r,selected.includes(r.id))).join('')}</div>
  <details class="rule-inline"><summary>+ New rule</summary>${sharedFields()}
    <button type="button" data-new-rule>Create and select</button>
    <span class="red" role="alert"></span></details></details>`
}
function ruleData(host){
 const name=host.querySelector('[data-rule-name]').value.trim(),body=host.querySelector('[data-rule-body]').value.trim()
 if(!name||!body)throw Error('Enter the rule name and grading requirement.')
 return {name,body}
}
document.addEventListener('change',e=>{
 const picker=e.target.closest('.rule-picker')
 if(picker)picker.querySelector('.rule-count').textContent=picker.querySelectorAll('input:checked').length||''
})
document.addEventListener('click',async e=>{
 const button=e.target.closest('[data-new-rule]')
 if(!button)return
 const host=button.closest('.rule-inline'),choices=host.closest('.rule-picker').querySelector('.rule-options')
 button.disabled=true
 try{
  const data=ruleData(host)
  const result=await api('rules',{action:'add',...data})
  const rule={...data,id:result.id,revision:1,uses:[]}
  ruleLibrary.push(rule)
  choices.insertAdjacentHTML('beforeend',sharedChoice(rule,true))
  const check=choices.lastElementChild.querySelector('input')
  check.dispatchEvent(new Event('change',{bubbles:true}))
  host.querySelectorAll('input,textarea').forEach(field=>field.value='')
  host.querySelector('[role=alert]').textContent=''
  host.open=false;choices.scrollTop=choices.scrollHeight
  toast('Rule created. Save to apply it.')
 }catch(err){host.querySelector('[role=alert]').textContent=err.message}
 finally{button.disabled=false}
})
function ruleAction(action,id){
 if(action==='rule-plan'){
  return dialog('Plan rules',rulePicker(S.settings,'Use these rules when grading every question in this plan.',true),
   f=>write({action:'edit',kind:'settings',value:{ruleIds:f.getAll('ruleIds')}}),'Apply rules')
 }
 const rule=ruleLibrary.find(x=>x.id===id),remove=action==='rule-delete'
 if(remove&&rule?.uses.length)return toast('Unlink this rule from its plans before deleting it.')
 const note=rule?.uses.length?`<div class="note">Saving updates ${new Set(rule.uses.map(x=>x.sid)).size} linked plan(s). Existing runs keep their original rules.</div>`:''
 const fields=remove?'<p>Delete “'+esc(rule.name)+'”?</p>':sharedFields(rule)+note
 dialog(remove?'Delete rule':rule?'Edit rule':'New shared rule',fields,async()=>{
  const values=remove?{}:ruleData($('#fields'))
  const result=await api('rules',{action:remove?'delete':rule?'edit':'add',id,revision:rule?.revision,...values})
  modal.close();await load();toast(result.message)
 },remove?'Delete':rule?'Save changes':'Create rule',remove)
}
