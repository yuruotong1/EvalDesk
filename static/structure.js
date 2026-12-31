'use strict'
// The main tree is also the editor. Only the row being edited has a draft.
let treeScroll=0, dragId='', busy=false, undoStack=[], redoStack=[], lastTreeRev
const cloneTree=()=>JSON.parse(JSON.stringify(S.groups))
const locate=(arr,id)=>walk(arr).find(n=>n.id===id)
const owner=(arr,id)=>walk(arr).find(n=>n.items?.some(t=>t.id===id))
function matchingQuestions(n,includeChildren=true){
 const ids=new Set((includeChildren?walk([n]):[n]).map(t=>t.id))
 return q=>q.criteria.some(k=>ids.has(k))
}
function withinScope(id){
 if(!id)return ()=>true
 if(id==='-')return q=>!q.criteria.length
 const n=locate(S.groups,id)
 return n?matchingQuestions(n,!query.direct):()=>false
}
const currentNode=()=>query.c&&locate(S.groups,query.c)
const rowFor=id=>document.querySelector('[data-node="'+CSS.escape(id)+'"]')
function nodePaths(arr,prefix=''){
 return arr.flatMap(n=>[[n.id,prefix+n.name],...nodePaths(n.items||[],prefix+n.name+' / ')])
}
function treeButton(action,title,icon,id='',cls='icon'){
 return btn('tree-'+action,title,icon,cls,id)
}
function drawNode(n,i,depth=0){
 const root=!depth,group=!!n.items,fold=closed.has(n.id),count=S.questions.filter(matchingQuestions(n)).length
 const weight=group?sum(n.items):n.weight
 const title=esc(n.name),id=esc(n.id)
 const arrow=group?btn('fold',fold?'Expand':'Collapse',fold?'right':'down','icon fold',n.id).replace('<button','<button aria-expanded="'+!fold+'"'):''
 const icon=root?'<span class="cat">'+ic(['target','shield','layers'][i%3])+'</span>':''
 return `<section class="branch ${root?'root':''}" style="--c:${palette[i%5]}">
  <div class="branch-row ${group?'parent':''}" data-node="${id}" draggable="true">
   <span class="handle" title="Drag to reorder">⠿</span>${arrow}${icon}
   <div class="fill"><button class="item-name" title="View questions for “${title}”" data-act="filter" data-id="${id}">${title}</button>${root?`<select class="priority ${n.priority==='high'?'high':''}" data-priority="${id}" aria-label="${title}priority" title="High priority subjective deductions need review. Objective criteria use scores directly.">${opts([['low','Low'],['high','High']],n.priority||'low')}</select>`:''}
   ${n.description?'<div class="muted">'+esc(n.description)+'</div>':''}${n.judging?pill(n.judging==='subjective'?'Subjective':'Objective',''):''}${rulePills(n)}</div>
   ${btn('filter',count+(count===1?' question':' questions'),'','plain link count',n.id)}
   <span class="weight">${weight?weight+' pts':group?'0 pts':'No weight'}</span>
   <div class="actions">${treeButton('add','Add child','plus',n.id,'icon plus')}${treeButton('edit','Edit','edit',n.id)}${treeButton('remove','Delete','trash',n.id,'icon danger')}</div>
  </div>
  ${group&&!fold?'<div class="subtree">'+n.items.map(c=>drawNode(c,i,depth+1)).join('')+'</div>':''}</section>`
}
function outline(){
 closed=new Set(branches().map(n=>n.id).filter(k=>closed.has(k)))
 if(lastTreeRev!==rev){undoStack=[];redoStack=[];lastTreeRev=rev}
 const pending=S.questions.filter(q=>!q.criteria.length).length
 const undo=undoStack.length?treeButton('undo','Undo','back'):''
 const redo=redoStack.length?treeButton('redo','Redo','back','','icon redo'):''
 const anyClosed=branches().some(g=>closed.has(g.id))
 return `<div class="cardhead row spread"><h2>Rubric <small> ${S.groups.length} categories · ${walk(S.groups).length-S.groups.length} items</small></h2>
 <div class="row">${undo}${redo}${S.groups.length?btn('expand',anyClosed?'Expand all':'Collapse all',anyClosed?'down':'layers','plain'):''}${treeButton('add','Add category','plus','','primary')}</div></div>
 <div class="tree">${S.groups.map((g,i)=>drawNode(g,i)).join('')||empty('No categories yet','Select Add category to start building your rubric.')}</div>
 <div class="tree-foot row spread"><small>Click a name to manage questions. Use + to add a child. Drag to reorder.</small>${pending?btn('filter','Unlinked '+pending+' questions →','','plain link','-'):''}</div>`
}
function questionContext(){
 const n=currentNode()
 return '<div id="questionContext">'+(n?`<div class="scope row">
 ${treeButton('return','Back to rubric','right','','plain return')}
 <b class="fill wrap">${esc(nodePaths(S.groups).find(([id])=>id===n.id)[1])}</b>
 ${n.items?.length?'<label class="children-toggle"><input type="checkbox" id="includeChildren" '+(!query.direct?'checked':'')+'>Include child items</label>':''}
 ${treeButton('link','Link questions','book',n.id,'associate')}
 </div>`:'')+'</div>'
}
function allowNavigation(action){
 if(busy)return false
 const form=$('#rowEdit')
 if(!form||action==='tree-cancel')return true
 if(form.dataset.dirty&&!confirm('Discard your changes to this row?'))return false
 cancelRow()
 return true
}
function cancelRow(){
 const f=$('#rowEdit')
 if(!f)return
 f.parentElement.querySelector('.editing')?.classList.remove('editing')
 f.remove()
}
function reveal(id){
 const r=rowFor(id)
 if(!r)return
 r.scrollIntoView({block:'nearest',inline:'nearest'})
 r.classList.add('recent')
 setTimeout(()=>r.classList.remove('recent'),1300)
}
function editRow(action,id){
 const n=id?locate(S.groups,id):null,add=action==='add',remove=action==='remove'
 const parent=id?owner(S.groups,id):null
 const root=add?!id:!parent
 const group=add?!id:(root||!!n.items?.length)
 const name=add?'':n.name,weight=add?(n?.weight||''):(n.weight||'')
 const form=document.createElement('form')
 form.id='rowEdit'
 const excluded=new Set(n?walk([n]).map(t=>t.id):[])
 const affected=S.questions.filter(q=>q.criteria.some(k=>excluded.has(k))).length
 const choices=add?[]:[...(group?[['','Top level']]:[]),...groupOptions(S.groups).filter(([k])=>!excluded.has(k))]
 const inherit=add&&weight?'The first child inherits this weight. Parent weights are calculated from their children.':''
 const save=remove?'Delete':add?'Add':'Save'
 const controls=`<div class="row f-actions">${treeButton('cancel','Cancel','','','plain')}<button type="submit" class="${remove?'danger':'primary'}">${save}</button></div>`
 form.innerHTML=remove?`<p class="wrap fill">Delete “${esc(n.name)}”${excluded.size>1?' and its '+(excluded.size-1)+' children':''}?${affected?' This will unlink '+affected+' questions without deleting them.':''}</p>${controls}`:
 `<div class="row inline-top"><input name="name" aria-label="Name" placeholder="${root?'Category name':'Item name'}" value="${esc(name)}" required maxlength="60">
 ${group?'':`<div class="points"><input type="number" aria-label="Weight" placeholder="Optional" min="0" max="100" step="any" name="weight" value="${weight}"> pts</div>`}
 ${root?`<select class="priority-edit" name="priority" aria-label="Category priority">${opts([['low','Low'],['high','High']],n?.priority||'low')}</select>`:''}
 ${controls}</div>${inherit?'<small>'+inherit+'</small>':''}
 ${add?'':`<div class="row more"><label class="fill">Parent<select name="parent">${opts(choices,parent?.id||'')}</select></label>
 <label class="fill">Requirements<textarea name="description" maxlength="4000" rows="1" placeholder="Optional">${esc(n.description)}</textarea></label></div>`}`
 if(!remove)form.insertAdjacentHTML('beforeend',gradingType(add?{}:n,root?'Default · Subjective':'Inherit from parent')+rulePicker(add?{}:n))
 form.insertAdjacentHTML('beforeend','<span class="row-error" role="alert"></span>')
 if(id&&add&&closed.delete(id))$('#treeCard').innerHTML=outline()
 const row=id?rowFor(id):null
 if(!row)$('.tree').prepend(form)
 else{

  row.after(form)
  if(!add)row.classList.add('editing')
  else form.classList.add('new-child')
 }
 form.oninput=()=>form.dataset.dirty='1'
 form.onkeydown=e=>{if(e.key==='Escape'&&!busy){e.preventDefault();cancelRow()}}
 form.onsubmit=async e=>{
  e.preventDefault()
  if(busy)return
  const f=new FormData(form),groups=cloneTree(),old=id?locate(groups,id):null
  const list=parent?locate(groups,parent.id).items:groups
  let target=id,links=Object.create(null)
  try{
   if(remove){
    list.splice(list.indexOf(old),1)
    for(const q of S.questions)if(q.criteria.some(k=>excluded.has(k)))links[q.id]=q.criteria.filter(k=>!excluded.has(k))
    target=parent?.id
   }else{
    const name=f.get('name').trim()
    if(!name)throw Error('Enter a name.')
    const values={name,ruleIds:f.getAll('ruleIds'),judging:f.get('judging')}
    if(root)values.priority=f.get('priority')
    if(!group)values.weight=Number(f.get('weight'))
    if(add){
     target=crypto.randomUUID().replaceAll('-','').slice(0,16)
     const child={id:target,...values,description:''}
     if(!old){child.items=[];groups.push(child)}
     else{
      if(!old.items){old.items=[];delete old.weight}
      old.items.push(child)
      closed.delete(id)
     }
    }else{
     if(!group)delete old.items
     Object.assign(old,values,{description:f.get('description').trim()})
     const dest=f.get('parent')
     if(dest!==(parent?.id||'')){
      list.splice(list.indexOf(old),1)
      const to=dest?locate(groups,dest).items:groups
      to.push(old)
      openPath(groups,dest)
     }
    }
   }
   await saveTree(groups,links,target)
  }catch(err){form.querySelector('.row-error').textContent=err.message}
 }
 form.querySelector('input, button')?.focus({preventScroll:true})
 form.querySelector('[name=name]')?.select()
 form.scrollIntoView({block:'nearest'})
}
function openPath(groups,id){
 while(id){closed.delete(id);id=owner(groups,id)?.id}
}
async function saveTree(groups,links,target,step=''){
 if(busy)return
 busy=true
 try{
  const from=rev
  const result=await api('change',step?{sid,revision:rev,action:'restore',target:(step==='undo'?undoStack:redoStack).at(-1)}:
    {sid,revision:rev,action:'structure',value:{groups,links}})
  if(step==='undo'){undoStack.pop();redoStack.push(from)}
  else if(step==='redo'){redoStack.pop();undoStack.push(from)}
  else{undoStack.push(from);redoStack=[]}
  lastTreeRev=result.revision
  await load()
  if(target&&page==='tree')reveal(target)
  toast(step==='undo'?'Undone':step==='redo'?'Redone':page==='question'?'Question links updated':'Saved')
 }finally{busy=false}
}
function treeAction(action,id){
 if(action==='cancel')return cancelRow()
 if(action==='link')return links(locate(S.groups,id))
 if(action==='return'){page='tree';query={};qpage=0;render();scrollTo(0,treeScroll);return}
 if(action==='undo'||action==='redo')return saveTree(null,null,null,action)
 editRow(action,id)
}
window.addEventListener('beforeunload',e=>{
 if($('#rowEdit')?.dataset.dirty){e.preventDefault();e.returnValue=''}
})

function clearDrag(){
 document.querySelectorAll('[data-drop]').forEach(el=>delete el.dataset.drop)
 dragId=''
}
document.addEventListener('dragstart',e=>{
 const r=e.target.closest('[data-node]')
 if(!r)return
 if($('#rowEdit')||busy){e.preventDefault();return}
 dragId=r.dataset.node
 e.dataTransfer.setData('text/plain',dragId)
 e.dataTransfer.effectAllowed='move'
})
document.addEventListener('dragover',e=>{
 if(!dragId)return
 const row=e.target.closest('[data-node]')
 document.querySelectorAll('[data-drop]').forEach(el=>delete el.dataset.drop)
 if(!row)return
 const n=locate(S.groups,dragId),dest=locate(S.groups,row.dataset.node)
 if(!dest||locate([n],dest.id))return
 const box=row.getBoundingClientRect(),y=(e.clientY-box.top)/box.height
 const mode=dest.items&&y>.25&&y<.75?'inside':y<.5?'before':'after'
 if(!n.items&&mode!=='inside'&&!owner(S.groups,dest.id))return
 row.dataset.drop=mode;e.preventDefault()
})
document.addEventListener('dragend',clearDrag)
document.addEventListener('drop',e=>{
 const r=e.target.closest('[data-drop]')
 if(!dragId||!r)return
 e.preventDefault()
 const groups=cloneTree(),node=locate(groups,dragId),target=locate(groups,r.dataset.node)
 const from=owner(groups,dragId)?.items||groups
 const mode=r.dataset.drop
 clearDrag()
 from.splice(from.indexOf(node),1)
 if(mode==='inside'){target.items.push(node);closed.delete(target.id)}
 else{
  const to=owner(groups,target.id)?.items||groups
  to.splice(to.indexOf(target)+(mode==='after'?1:0),0,node)
 }
 if(JSON.stringify(groups)!==JSON.stringify(S.groups))saveTree(groups,{},node.id).catch(err=>toast(err.message))
})

document.addEventListener('change',e=>{
 if(e.target.id==='includeChildren'){query.direct=!e.target.checked;qpage=0;rows()}
})
const picker=$('#association')
function pickerButton(op,label,icon='',cls=''){
 return btn('',label,icon,cls).replace('data-act=""','data-op="'+op+'"')
}
 function links(n){
  const checked=new Set(S.questions.filter(q=>q.criteria.includes(n.id)).map(q=>q.id))
  picker.innerHTML=`<div class="row spread picker-top"><h2 class="wrap">Link questions · ${esc(n.name)}</h2>${pickerButton('dismiss','Close','close','icon')}</div>
   <div class="picker-controls">${n.items?.length?'<p class="muted">Only direct links change here. Child items keep their links.</p>':''}<input type="search" placeholder="Search by ID, topic or prompt"><div class="row spread"><label><input type="checkbox" id="only"> Selected only</label><span>${pickerButton('select-all','Select results','','plain link')}${pickerButton('deselect','Clear results','','plain')}</span></div></div>
   <div class="matches"></div><span class="row-error" role="alert"></span><div class="picker-bottom row spread"><b id="checked"></b><div class="row">${pickerButton('dismiss','Cancel')}${pickerButton('apply','Apply links','','primary')}</div></div>`
  let visible=[]
  function refreshList(){
   const term=picker.querySelector('[type=search]').value.trim().toLowerCase()
   visible=S.questions.filter(q=>(!$('#only').checked||checked.has(q.id))&&[q.id,q.topic,q.prompt].join(' ').toLowerCase().includes(term))
   picker.querySelector('.matches').innerHTML=visible.map(q=>`<label><input type="checkbox" data-q="${q.id}" ${checked.has(q.id)?'checked':''}><span><b>${esc(q.id)}</b> ${esc(q.topic)}<div>${esc(q.prompt)}</div></span></label>`).join('')||empty('No matching questions')
   $('#checked').textContent='Selected '+checked.size+' / '+S.questions.length
  }
  picker.oninput=e=>{
   if(e.target.dataset.q){
    if(e.target.checked)checked.add(e.target.dataset.q);else checked.delete(e.target.dataset.q)
    $('#checked').textContent='Selected '+checked.size+' / '+S.questions.length
    if(!$('#only').checked)return
   }
   refreshList()
  }
  picker.onclick=async e=>{
   const op=e.target.closest('button')?.dataset.op
   if(op==='dismiss')picker.close()
   if(['select-all','deselect'].includes(op)){
    for(const q of visible)op==='select-all'?checked.add(q.id):checked.delete(q.id)
    refreshList()
   }
   if(op==='apply'){

    const changed=Object.create(null)
    for(const q of S.questions){
     if(q.criteria.includes(n.id)!==checked.has(q.id))
      changed[q.id]=checked.has(q.id)?[...q.criteria,n.id]:q.criteria.filter(id=>id!==n.id)
    }
    if(Object.keys(changed).length){
     try{await saveTree(S.groups,changed)}catch(err){picker.querySelector('.row-error').textContent=err.message;return}
    }
    picker.close()
   }
  }
  refreshList();picker.showModal()
 }

document.addEventListener('change',async e=>{
 const field=e.target
 if(!field.dataset.priority)return
 const groups=cloneTree(),n=locate(groups,field.dataset.priority)
 const value=field.value
 field.value=n.priority||'low'
 if(!allowNavigation('priority'))return
 n.priority=value
 try{await saveTree(groups,{},n.id)}catch(err){toast(err.message)}
})
