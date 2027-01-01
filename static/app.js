'use strict'
const $=s=>document.querySelector(s)
const $$=s=>Array.from(document.querySelectorAll(s))
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const icons={
  panel:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M10 4v16"/>',
  monitor:'<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  right:'<path d="m9 6 6 6-6 6"/>',
  arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
  left:'<path d="m15 6-6 6 6 6"/>',
  back:'<path d="M20 12H4m6-6-6 6 6 6"/>',
  refresh:'<path d="M3.6 11A8.5 8.5 0 0 1 18 6.3L20.5 9M20.5 4v5h-5M20.4 13A8.5 8.5 0 0 1 6 17.7L3.5 15M3.5 20v-5h5"/>',
  folderPlus:'<path d="M3 7V5.5A1.5 1.5 0 0 1 4.5 4H10l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Zm6 6h6m-3-3v6"/>',
  folder:'<path d="M3 8V6a2 2 0 0 1 2-2h4l3 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Zm0 1h18"/>',
  folderOpen:'<path d="M3 16V6a2 2 0 0 1 2-2h4l3 3h6a2 2 0 0 1 2 2M3 18l2-6a2 2 0 0 1 2-1.4h14.7L19.6 18a2.5 2.5 0 0 1-2.4 2H5a2 2 0 0 1-2-2Z"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.8"/><path d="m16 16 5 5"/>',
  add:'<path d="M12 5v14M5 12h14"/>',
  minus:'<path d="M5 12h14"/>',
  flow:'<rect x="8" y="2.8" width="8" height="5.2" rx="1.2"/><rect x="2.5" y="16" width="7" height="5.2" rx="1.2"/><rect x="14.5" y="16" width="7" height="5.2" rx="1.2"/><path d="M12 8v4M6 16v-4h12v4"/>',
  layers:'<path d="m3 7 9-4.5L21 7l-9 4.5Zm0 5 9 4.5 9-4.5M3 17l9 4.5 9-4.5"/>',
  file:'<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Zm0 0v6h6M8 13h8m-8 4h6"/>',
  code:'<path d="m7 7-5 5 5 5M17 7l5 5-5 5m-4-13-3 16"/>',
  edit:'<path d="m4 16-1 5 5-1L20 8a2 2 0 0 0 0-3l-1-1a2 2 0 0 0-3 0ZM14 6l4 4"/>',
  menu:'<g fill="currentColor" stroke="none"><circle cx="5" cy="12" r="1.85"/><circle cx="12" cy="12" r="1.85"/><circle cx="19" cy="12" r="1.85"/></g>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M5 16a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2"/>',
  download:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  fit:'<path d="M8 4H4v4M16 4h4v4M8 20H4v-4m12 4h4v-4"/><rect x="8.5" y="8.5" width="7" height="7" rx="1.3"/>',
  expand:'<path d="M8 3H3v5M16 3h5v5M3 16v5h5m8 0h5v-5"/>',
  restore:'<path d="M9 3v6H3m12-6v6h6M3 15h6v6m12-6h-6v6"/>',
  check:'<path d="m4 12 5.5 5.5L20 6"/>',
  fork:'<path d="M12 3v4c0 5-6 4-6 9v4m-3-3 3 3 3-3m3-10c0 5 6 4 6 9v4m-3-3 3 3 3-3"/>',
  join:'<path d="M5 4v3c0 6 7 4 7 10v3m7-16v3c0 6-7 4-7 10m-4-1 4 4 4-4"/>',
  async:'<path d="M8 4a9 9 0 1 1-4.5 12M12 7v5l4 2M2 7h4M2 11h3"/>',
  condition:'<path d="m12 2 10 10-10 10L2 12Z"/><path d="M10 9a2 2 0 1 1 3 2l-1 1v1m0 3h.01"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9h.01"/>',
  open:'<path d="M14 4h6v6m0-6-10 10M9 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  trash:'<path d="M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7m4-7v7"/>',
  flag:'<path d="M5 21V4m0 0c6-4 8 4 15 0v9c-7 4-9-4-15 0"/>',
}
const icon=name=>name?`<svg class="symbol" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icons[name]||''}</svg>`:''
$$('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon))
const button=(action,label,glyph='',css='',key='')=>`<button type="button" class="${css}" data-action="${action}" data-key="${esc(key)}" title="${esc(label)}" aria-label="${esc(label)}">${icon(glyph)}${css.split(' ').includes('icon')?'':esc(label)}</button>`
const options=(rows,selected)=>rows.map(([v,label])=>`<option value="${esc(v)}" ${v===selected?'selected':''}>${esc(label)}</option>`).join('')
const empty=(title,note,extra='')=>`<div class="empty">${icon('layers')}<h2>${esc(title)}</h2><p>${esc(note)}</p>${extra}</div>`
const modal=$('#modal')
const params=new URLSearchParams(location.search)
const STORE='evaldesk.skills.view.v1'
const state={skills:[],folders:{},revision:0,search:params.get('q')||'',agent:'',key:'',opened:new Set(),skill:null,tab:'flow',file:null,preview:null}
let seq=0,libraryBusy=false,toastTimer=0,draftKey=''
let exampleOpen=params.get('example')==='1'
try{
 const saved=JSON.parse(localStorage.getItem(STORE)||'{}')
 state.agent=saved.agent||''
 state.key=saved.key||''
 state.opened=new Set(saved.open||[])
}catch{}
if(params.has('id')){state.key=params.get('id');state.agent=''}
$('#search').value=state.search
function remember(){
 try{localStorage.setItem(STORE,JSON.stringify({key:state.key,agent:state.agent,open:[...state.opened]}))}catch{}
}
function toast(message){
 const t=$('#toast')
 t.textContent=message
 t.hidden=false
 clearTimeout(toastTimer)
 toastTimer=setTimeout(()=>{t.hidden=true},3200)
}
async function api(path,data,blob=false){
 const init=data===undefined?{}:{method:'POST',headers:{'X-EvalDesk':'1','Content-Type':data instanceof Blob?'application/octet-stream':'application/json'},body:data instanceof Blob?data:JSON.stringify(data)}
 const response=await fetch('/api/'+path,init)
 if(!response.ok){
   const err=await response.json().catch(()=>({}))
   throw Error(err.error||'Could not load this skill.')
 }
 return blob?response.blob():response.json()
}
async function copy(text){
 try{await navigator.clipboard.writeText(text);toast('Copied')}
 catch{dialog('Copy text',`<textarea rows="10" readonly>${esc(text)}</textarea>`);$('#modal textarea').select()}
}
function download(blob,filename){
 const url=URL.createObjectURL(blob),el=document.createElement('a')
 el.href=url;el.download=filename;el.click()
 setTimeout(()=>URL.revokeObjectURL(url),5000)
}
function closeLibrary(){
 $('#workspace').classList.remove('drawer')
}
function errorText(error){
 return error instanceof TypeError&&/fetch|network|load failed/i.test(error.message)?'Cannot reach the local app. Check that EvalDesk is running.':error.message
}
function dialog(title,inner,submit,action='Save'){
 modal.innerHTML=`<form id="dialog-form"><div class="row modal-head"><h2 id="modal-title">${esc(title)}</h2>${button('cancel','Close','close','icon push')}</div>
   <div class="modal-body">${inner}<p id="error" role="alert" hidden></p></div><div class="row modal-foot">${button('cancel',submit?'Cancel':'Close','','push border')}
    ${submit?`<button class="primary" type="submit" id="submit">${esc(action)}</button>`:''}</div></form>`
 $('#dialog-form').onsubmit=async e=>{
   e.preventDefault()
   if(!submit||$('#submit').disabled)return
   const b=$('#submit'),error=$('#error')
   b.disabled=true
   try{await submit(new FormData(e.currentTarget))}
   catch(err){error.textContent=errorText(err);error.hidden=false}
   finally{b.disabled=false}
 }
 if(!modal.open)modal.showModal()
}
function setViewURL(example=false){
 const dest=new URL(location.href)
 dest.search=''
 if(example)dest.searchParams.set('example','1')
 else if(state.key)dest.searchParams.set('id',state.key)
 history.replaceState(null,'',dest)
}
function inAgent(s){return !state.agent||s.agent===state.agent||s.agent==='shared'}
const folderName=s=>state.folders[s.folder]||''
const entries=()=>Object.entries(state.folders).sort((a,b)=>Number(b[0]==='auto:canvas')-Number(a[0]==='auto:canvas')||a[1].localeCompare(b[1],undefined,{numeric:true}))
function matching(){
 const q=state.search.trim().toLocaleLowerCase()
 return state.skills.filter(s=>inAgent(s)&&(!q||[s.title,s.keywords,s.description,folderName(s)].join(' ').toLocaleLowerCase().includes(q)))
}
function where(s){
 if(s.syncSource)return s.source+' · Linked copy'
 if(s.source.includes(' · '))return s.source.split(' · ').pop().split('/').pop()
 return s.source.replace('Codex Personal','Local')
}
function initial(items){
 return items.find(s=>s.name===state.key)||items.find(s=>s.name.startsWith('canvas:'))||items[0]
}
function fillAgents(){
 const agents=[['','All agents'],['codex','GPT'],['claude','Claude'],['workbuddy','WorkBuddy']]
 if(!agents.some(([v])=>v===state.agent))state.agent=''
 $('#agent').innerHTML=options(agents.map(([k,v])=>[k,v+' · '+state.skills.filter(s=>!k||s.agent===k||s.agent==='shared').length]),state.agent)
}
function tree(scroll=false){
 drawDrafts()
 const items=matching(),groups=new Map(),counts=new Map()
 for(const s of items){
   if(!groups.has(s.folder))groups.set(s.folder,[])
   groups.get(s.folder).push(s)
   counts.set(s.title,(counts.get(s.title)||0)+1)
 }
 $('#count').textContent=items.length
 const active=!exampleOpen&&!state.preview&&!draftKey&&items.find(s=>s.name===state.key)
 const folders=entries().filter(([id,name])=>groups.has(id)||(!state.skills.some(s=>s.folder===id)&&name.toLowerCase().includes(state.search.trim().toLowerCase())))
 const list=folders.map(([id,title])=>{
   const kids=groups.get(id)||[],open=state.opened.has(id)||!!state.search.trim()
   const activeFolder=active?.folder===id
   const content=kids.map(s=>{
     const twin=counts.get(s.title)>1||s.syncSource
     return `<button class="item ${active&&s.name===state.key?'selected':''}" data-action="select" data-key="${esc(s.name)}" aria-current="${active&&s.name===state.key?'true':'false'}" title="${esc(s.title+(twin?' · '+s.source:''))}">
       ${icon(s.name.startsWith('canvas:')?'flow':'file')}<span class="item-name">${esc(s.title)}${twin?`<small>${esc(where(s))}</small>`:''}</span></button>`
   }).join('')
   return `<section class="folder ${activeFolder?'current':''}"><div class="row">
      <button data-action="folder" class="folder-label" data-key="${esc(id)}" aria-expanded="${open}" title="${esc(title)}">
       ${icon('right')}${icon(open?'folderOpen':'folder')}<span>${esc(title)}</span><small>${kids.length}</small></button>
      ${button('folder-menu','Manage '+title,'menu','icon folder-menu',id)}</div>
      <div class="folder-list" ${open?'':'hidden'}>${content||button('folder-edit','Add skills','add','link',id)}</div></section>`
 }).join('')
 $('#tree').innerHTML=list||empty('No matches','Try another search or agent.',button('reset','Clear filters','','link'))
 $('.example').classList.toggle('on',exampleOpen)
 if(scroll)$('#tree .selected')?.scrollIntoView({block:'nearest'})
 remember()
}

async function refresh(manual=false){
 if(libraryBusy)return
 libraryBusy=true
 $('#refresh').classList.add('busy')
 const old=new Map(state.skills.map(s=>[s.name,s.digest]))
 try{
   const list=await api('library')
   if(list.revision>=state.revision){
     Object.assign(state,list)
     fillAgents()
     if(manual){
       const added=list.skills.filter(s=>!old.has(s.name)).length
       const changed=list.skills.filter(s=>old.has(s.name)&&old.get(s.name)!==s.digest).length
       const removed=old.size+added-list.skills.length
       toast([added&&added+' new',changed&&changed+' updated',removed&&removed+' removed'].filter(Boolean).join(' · ')||'All skills are up to date')
     }
     tree()
     if(!state.skill){
       const lastDraft=sessionStorage.getItem('flow.active')
       if(!params.has('id')&&!exampleOpen&&lastDraft&&entryFor(lastDraft))openDraft(lastDraft)
       else if(exampleOpen||(!state.search&&!state.key&&!state.skills.some(s=>s.name.startsWith('canvas:'))))openExample()
       else await pickAvailable(true)
     }else if(state.skill.name&&state.skill.name!=='preview'&&!state.preview&&!draftKey){
       const found=list.skills.find(x=>x.name===state.key)
       if(found&&found.digest!==state.skill.digest){
          if(!getDraft('evaldesk.canvas.draft.'+state.key))await pick(state.key,false)
          else toast('Skill changed on disk. This draft is kept separately.')
       }
     }
   }
 }catch(err){
   if(!state.skill)Designer.message('Could not open the library',errorText(err),{name:'Retry',fn:()=>refresh(true)})
   toast(errorText(err))
 }finally{
   libraryBusy=false
   $('#refresh').classList.remove('busy')
 }
}
async function pickAvailable(force=false){
 const items=matching(),item=initial(items)
 if(!item){
   tree()
   if(!state.skill)openExample()
   return
 }
 state.opened.add(item.folder)
 if(force||item.name!==state.skill?.name)return pick(item.name,false)
 tree(true)
}
async function pick(key,close=true,openSync=false){
 const skill=state.skills.find(s=>s.name===key)
 if(!skill)return
 if(close)closeLibrary()
 if(!matching().some(x=>x.name===key)){
   state.search=$('#search').value=''
   if(!inAgent(skill)){state.agent='';fillAgents()}
 }
 exampleOpen=false
 draftKey=''
 sessionStorage.removeItem('flow.active')
 state.preview=null
 state.opened.add(skill.folder)
 state.key=key
 const request=++seq
 const host=$('#skill')
 tree(true)
 setViewURL()
 host.setAttribute('aria-busy','true')
 Designer.message('Reading SKILL.md…','')
 state.skill=null
 try{
   const data=await api('skill?id='+encodeURIComponent(key))
   if(seq!==request)return
   state.skill=data
   Designer.open({raw:data,openSync,syncSource:skill.syncSource})
 }catch(e){
   if(seq!==request)return
   Designer.message('Skill unavailable',errorText(e),{name:'Retry',fn:()=>pick(key)})
   host.setAttribute('aria-busy','false')
 }
}
function getDraft(key){
 try{return JSON.parse(sessionStorage.getItem(key))}catch{return null}
}
function entryFor(key){return getDraft('flow.entry.'+key)}
function drawDrafts(){
 const host=$('#drafts')
 const rows=Object.keys(sessionStorage).filter(k=>k.startsWith('flow.entry.')).map(k=>{
    const key=k.slice('flow.entry.'.length),entry=entryFor(key)
    const item=getDraft('evaldesk.canvas.draft.'+key)
    const title=item?.doc?.title||entry?.title||'Untitled'
    if(!title.toLowerCase().includes(state.search.trim().toLowerCase()))return ''
    return `<div class="row"><button class="item ${draftKey===key?'selected':''}" data-action="open-draft" data-key="${esc(key)}">${icon('flow')}<span class="item-name">${esc(title)}</span></button>${button('delete-draft','Discard draft','close','icon',key)}</div>`
 })
 host.hidden=!rows.join('')
 host.innerHTML='<small>Drafts · this tab</small>'+rows.join('')
}
function openExample(){
 ++seq
 draftKey='';exampleOpen=true;state.preview=null
 state.skill={name:'preview'}
 sessionStorage.removeItem('flow.active')
 tree();closeLibrary();setViewURL(true)
 Designer.open({})
}
function openDraft(key){
 const entry=entryFor(key)
 if(!entry)return
 ++seq
 state.preview=null;exampleOpen=false;draftKey=key
 state.skill={name:'preview'}
 history.replaceState(null,'',location.pathname)
 sessionStorage.setItem('flow.active',key)
 tree();closeLibrary()
 Designer.open({...entry,slot:key})
}
function create(entry){
 const key=crypto.randomUUID()
 sessionStorage.setItem('flow.entry.'+key,JSON.stringify(entry))
 modal.close()
 openDraft(key)
}
function newSkill(){
 dialog('New skill',`<label>Skill name<input name="title" required maxlength="100" placeholder="What should this skill do?" autocomplete="off"></label>
 <div class="template-set"><h3>Starting point</h3>
 ${[['blank','file','Blank','Start with a single step'],['serial','layers','Sequence','Three steps in order'],['parallel','flow','Parallel','Split two tasks and merge their results']].map(([value,glyph,label,detail],i)=>`<label class="template"><input type="radio" name="template" value="${value}" ${i===0?'checked':''}>${icon(glyph)}<span>${label}<small>${detail}</small></span></label>`).join('')}</div>`,
   f=>{const title=f.get('title').trim();if(!title)throw Error('Enter a skill name.');create({title,template:f.get('template')})},'Open canvas')
 $('#modal [name=title]').focus()
}
async function preview(body){
 const data=await api('preview',{body})
 const doc=Designer.convert({...data,body})
 create({title:doc.title,doc})
}
const context=()=>({seq,draftKey})
async function saved(id,owner,openSync=false){
 if(owner.draftKey){
   sessionStorage.removeItem('flow.entry.'+owner.draftKey)
   sessionStorage.removeItem('evaldesk.canvas.draft.'+owner.draftKey)
 }
 const list=await api('library')
 if(list.revision>=state.revision)Object.assign(state,list)
 fillAgents()
 if(seq!==owner.seq){tree();return}
 state.search=$('#search').value=''
 await pick(id,true,openSync)
}
function archive(){
 const s=state.skill
 dialog('Archive skill?',`<p>Move “${esc(s.title)}” to archived-flows and stop syncing it. Copies in agent folders will be kept.</p>`,async()=>{
   await api('archive',{id:s.name,digest:s.digest})
   modal.close()
   state.key=''
   Object.assign(state,await api('library'))
   fillAgents();openExample()
   toast('Skill archived')
 },'Archive skill')
}
async function updateFolder(data){
 const result=await api('library',{...data,revision:state.revision})
 Object.assign(state,result)
 if(result.changed)state.opened.add(result.changed)
 modal.close()
 fillAgents()
 tree(true)
 toast(data.action==='remove'?'Folder removed. Skills kept.':'Folder saved')
}
function folderForm(key){
 const existing=!!key,folder=state.folders[key]
 const group=state.skills.filter(s=>s.folder===key)
 const choices=state.skills.filter(s=>inAgent(s)&&s.folder!==key)
 const body=`<label>Folder name<input required name="name" maxlength="40" value="${esc(folder||'')}" placeholder="Folder name"></label>
 <label>${existing?'Add skills':'Choose skills'}<input id="pick-search" type="search" placeholder="Search skills"></label>
 <div class="pick-list">${choices.map(s=>`<label class="row"><input type="checkbox" name="members" value="${esc(s.name)}"><span>${esc(s.title)}<small>${esc(where(s))}</small></span></label>`).join('')||'<small>No more skills to add.</small>'}</div>
 <small>Selected skills move here. Their files stay in place.</small>
 ${existing&&!key.startsWith('solo:')?button('remove-folder','Remove folder','trash','danger link',key):''}`
 dialog(existing?'Manage folder':'New folder',body,f=>updateFolder({action:existing?'edit':'create',id:key,name:f.get('name'),skills:f.getAll('members')}),existing?'Save':'Create folder')
 $('#pick-search').oninput=e=>$$('.pick-list label').forEach(el=>el.hidden=!el.textContent.toLowerCase().includes(e.target.value.toLowerCase()))
 $('#modal input').focus()
}

function skillOptions(){
 const x=state.skill,s=state.skills.find(item=>item.name===x.name)
 const deps=x.related||[]
 const related=deps.map(name=>{
   const peer=state.skills.find(item=>item.name===name||item.title===name)
   return peer?button('related',peer.title,'open','link',peer.name):`<small>${esc(name)}</small>`
 }).join('')
 dialog('Skill details',`<div><h3>${esc(x.title)}</h3><p>${esc(x.description||x.flow?.heading)}</p></div>
   <div class="row"><small>${esc(x.source)} · ${esc(x.digest.slice(0,10))}</small></div>
   ${x.sourceNote?`<p>${esc(x.sourceNote)} ${x.sourceURL?`<a href="${esc(x.sourceURL)}" rel="noreferrer" target="_blank">Original chat</a>`:''}</p>`:''}
   ${related?`<div><h3>Related skills</h3><div class="row wrap">${related}</div></div>`:''}
   <label>Folder<select name="target">${options([...entries(),['','Use skill name']],s.folder)}</select></label>
   <div class="row wrap">${x.exportable?button('export','Export ZIP','download','border'):''}${button('chat',x.chat?'Change chat':'Edit in chat','edit','border')}</div>`,
   async f=>{
    if(f.get('target')===s.folder)return modal.close()
    await updateFolder({action:'move',skills:[s.name],id:f.get('target')})
   },'Save')
}
async function exportSkill(){
 const x=state.skill
 const extra=x.related?.length?' Referenced skills are not included.':''
 dialog('Export skill',`<p>Include SKILL.md, scripts and resources for ${esc(x.title)}.${extra} Check the files before sharing.</p>`,async()=>{
    const blob=await api('skill-zip?id='+encodeURIComponent(x.name),undefined,true)
    download(blob,(x.title.replace(/[^\w.\u4e00-\u9fa5-]+/g,'_')||'skill')+'.zip')
    modal.close()
 },'Export ZIP')
}
const agentLabels={codex:'Codex',chatgpt:'ChatGPT',claude:'Claude',workbuddy:'WorkBuddy'}
async function editChat(){
 const x=state.skill
 const data=await api('skill-chat',{action:'options',id:x.name})
 if(x!==state.skill)return
 const c=x.chat,values={chatgpt:x.sourceURL||''}
 if(c)values[c.agent]=c.url
 dialog('Edit in chat',`<p>${esc(x.title)}</p>
   <label>Agent<select name="agent">${options(Object.entries(agentLabels),c?.agent||(x.sourceURL?'chatgpt':'codex'))}</select></label>
   <div id="dest"></div><label>Editing instructions<textarea id="brief" rows="4"></textarea></label>
   <div class="row wrap">${button('copy-brief','Copy instructions','copy','link')}${c?button('unlink','Unlink chat','close','link danger'):''}</div>
   <small>Opening the linked chat sends no message. Copy the instructions there to request a change.</small>`,
   async f=>{
      const url=f.get('url').trim(),agent=f.get('agent')
      await api('skill-chat',{action:'save',id:x.name,agent,url,title:data.recent.find(r=>r.url===url)?.title||''})
      modal.close();await pick(x.name);toast('Chat linked')
   },'Link chat')
 const agent=$('[name=agent]'),brief=$('#brief')
 brief.oninput=()=>brief.dataset.changed='1'
 function destination(){
   const codex=agent.value==='codex',wb=agent.value==='workbuddy',url=values[agent.value]||''
   $('#submit').hidden=wb
   $('#submit').disabled=wb
   $('#dest').innerHTML=wb?'<p>Copy the instructions to your WorkBuddy chat.</p>':
    (codex?`<label>Recent chats<select id="recent">${options([['','Choose a conversation'],...data.recent.map(t=>[t.url,t.date+' · '+t.title])],url)}</select></label>`:'')+
    `<label>Chat link<input name="url" required maxlength="512" value="${esc(url)}" placeholder="${codex?'codex://threads/… or conversation ID':agent.value==='chatgpt'?'https://chatgpt.com/c/…':'https://claude.ai/chat/…'}"></label>`
   if(codex)$('#recent').onchange=e=>values[agent.value]=$('[name=url]').value=e.target.value
   if(!wb)$('[name=url]').oninput=e=>values[agent.value]=e.target.value
   if(!brief.dataset.changed)brief.value='Edit the skill “'+x.title+'”. '+(codex&&data.path?'Read '+data.path+'.':'Use the attached SKILL.md.')+' Keep the other behavior unchanged. Summarize your changes and checks.\n\nRequested changes\n'
 }
 agent.onchange=destination
 destination()
}
function importDialog(){
 dialog('Import skill',`<p>Choose a SKILL.md file or a ZIP containing one skill. Imported files stay on this computer.</p>
  <button type="button" id="drop" data-action="choose-file">${icon('upload')}<b>Choose a file</b><small>or drop a Markdown file or ZIP here</small></button>
  ${button('paste','Paste SKILL.md instead','file','link')}`)
 const drop=$('#drop')
 drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')}
 drop.ondragleave=()=>drop.classList.remove('over')
 drop.ondrop=e=>{
   e.preventDefault()
   drop.classList.remove('over')
   if(e.dataTransfer.files.length!==1)return report(Error('Choose one skill at a time.'))
   importFile(e.dataTransfer.files[0]).catch(report)
 }
}
async function importFile(file){
 if(!file)return
 if(!file.size||file.size>16*1024*1024||!/\.(zip|md)$/i.test(file.name))throw Error('Choose a nonempty .md or .zip file up to 16 MB.')
 const type=/\.md$/i.test(file.name)?'md':'zip'
 const result=await api('skill-import?type='+type,file)
 modal.close()
 await saved(result.id,{seq,draftKey:''})
 toast('Saved to your local library')
}
function paste(){
 dialog('Paste SKILL.md',`<label>Skill instructions<textarea rows="14" spellcheck="false" name="body" required placeholder="Paste the skill text here…">${esc(state.preview||'')}</textarea></label>
 <small>This creates a local draft. Check the steps before saving to your library.</small>`,
 async f=>{await preview(f.get('body'));modal.close()},'Preview workflow')
}
async function act(action,key,el){
 if(action==='cancel')return modal.close()
 if(action==='open-library')return matchMedia('(max-width: 900px)').matches?$('#workspace').classList.add('drawer'):$('#workspace').classList.remove('collapsed')
 if(action==='collapse')return matchMedia('(max-width: 900px)').matches?closeLibrary():$('#workspace').classList.add('collapsed')
 if(action==='close-library')return closeLibrary()
 if(action==='folder'){
   if(state.opened.has(key))state.opened.delete(key)
   else {
     state.opened.add(key)
     const members=matching().filter(s=>s.folder===key)
     if(members.length===1&&(members[0].name!==state.key||state.preview||draftKey||exampleOpen))return pick(members[0].name)
   }
   return tree()
 }
 if(action==='new-folder'||action==='folder-menu'||action==='folder-edit')return folderForm(key)
 if(action==='remove-folder')return dialog('Remove folder?',`<p>Remove “${esc(state.folders[key])}” and regroup its skills by name. All skill files will be kept.</p>`,()=>updateFolder({action:'remove',id:key}),'Remove')
 if(action==='select'||action==='related'){modal.close();return pick(key)}
 if(action==='refresh')return refresh(true)
 if(action==='example')return openExample()
 if(action==='new')return newSkill()
 if(action==='open-draft')return openDraft(key)
 if(action==='delete-draft')return dialog('Discard draft?','<p>This removes only the unsaved draft from this browser tab.</p>',()=>{
   sessionStorage.removeItem('flow.entry.'+key)
   sessionStorage.removeItem('evaldesk.canvas.draft.'+key)
   modal.close()
   if(draftKey===key)openExample()
   else drawDrafts()
 },'Discard draft')
 if(action==='return'){state.preview=null;exampleOpen=false;return pickAvailable(true)}
 if(action==='reset'){
   state.search=$('#search').value=state.agent=$('#agent').value=''
   state.preview=null;exampleOpen=false
   return pickAvailable(true)
 }
 if(action==='options')return skillOptions()
 if(action==='export')return exportSkill()
 if(action==='chat')return editChat()
 if(action==='copy-brief')return copy($('#brief').value)
 if(action==='open-chat'){
   const v=state.skill
   return api('skill-chat',{id:v.name,action:'open',url:v.chat.url})
 }
 if(action==='unlink'){
   await api('skill-chat',{action:'clear',id:state.key})
   modal.close()
   return pick(state.key)
 }
 if(action==='import')return importDialog()
 if(action==='choose-file')return $('#upload').click()
 if(action==='paste')return paste()
 if(action==='save-preview')return importFile(new File([state.preview],'SKILL.md'))

}
function report(err){
 const e=$('#error')
 if(modal.open&&e){e.textContent=errorText(err);e.hidden=false}
 else toast(errorText(err))
}
document.addEventListener('click',event=>{
 const target=event.target.closest('[data-action]')
 if(!target)return
 event.preventDefault()
 act(target.dataset.action,target.dataset.key,target).catch(report)
})
$('#upload').onchange=async e=>{
 const file=e.target.files[0]
 e.target.value=''
 try{await importFile(file)}catch(err){report(err)}
}
$('#agent').onchange=e=>{
 state.agent=e.target.value
 tree()
}
let searchTimer
$('#search').oninput=e=>{
 state.search=e.target.value
 clearTimeout(searchTimer)
 tree()
 searchTimer=setTimeout(()=>{if(!state.search.trim())tree()},140)
}
document.addEventListener('keydown',e=>{
 if(document.querySelector('dialog[open]'))return
 if(e.key==='Escape'){
   if($('#workspace').classList.contains('drawer'))return closeLibrary()
 }
 if(e.key==='/'&&!e.target.matches('input,textarea,select')&&!e.metaKey&&!e.ctrlKey){
   e.preventDefault()
   act('open-library')
   $('#search').focus()
 }
 if(e.target.matches('[role=tab]')&&['ArrowLeft','ArrowRight'].includes(e.key)){
   e.preventDefault()
   const tabs=$$('[role=tab]'),move=e.key==='ArrowRight'?1:-1
   const other=tabs[(tabs.indexOf(e.target)+move+tabs.length)%tabs.length]
   other.click();other.focus()
 }
})
let lastScan=Date.now()
window.addEventListener('focus',()=>{
 if(!document.querySelector('dialog[open]')&&!state.preview&&Date.now()-lastScan>12000){
   lastScan=Date.now()
   refresh()
 }
})
window.ED={
 api,toast,copy,download,context,saved,archive,options:skillOptions,refresh,openSkill:pick,
 openLibrary:()=>act('open-library'),editChat:()=>act('chat').catch(report),
 saveAs:doc=>create({doc,title:doc.title}),draftChanged:drawDrafts
}
refresh()
