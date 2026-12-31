'use strict'
let libraryAgent='codex',libraryKey='',librarySearch=new URLSearchParams(location.search).get('q')?.slice(0,120)||'',libraryFile='SKILL.md',librarySeq=0,libraryReturn=false
let libraryFolders={},libraryRev=0,openFolders=new Set()
function setLibrary(data){
 skills=data.skills;libraryFolders=data.folders;libraryRev=data.revision
}
let scanning=false
async function refreshLibrary(manual=false){
 if(scanning||page!=='catalog'||modal.open)return
 scanning=true
 try{
  const before=new Map(skills.filter(inAgent).map(s=>[s.name,s.digest]))
  const view=libraryAgent
  const seq=gen
  if(manual)toast('Scanning local skills…')
  const data=await api('library')
  if(page!=='catalog'||view!==libraryAgent||seq!==gen||modal.open||data.revision<libraryRev)return
  const current=data.skills.filter(inAgent)
  const added=current.filter(s=>!before.has(s.name))
  const changed=current.filter(s=>before.has(s.name)&&before.get(s.name)!==s.digest).length
  const removed=before.size+added.length-current.length
  const summary=[added.length&&added.length+' new',changed&&changed+' updated',removed&&removed+' removed'].filter(Boolean)
  if(!manual&&!summary.length&&libraryRev===data.revision)return
  setLibrary(data)
  if(added.length&&!librarySearch){
   for(const s of added)openFolders.add(s.folder)
   if(manual){libraryKey=added[0].name;libraryFile='SKILL.md'}
  }
  render()
  const info=summary.length?summary.join(', ')+(added.length===1?' · '+added[0].title:''):'No changes'
  toast(current.length+' local skills · '+info+(librarySearch?' · Search filter active':''))
 }finally{scanning=false}
}
function checkLibrary(){
 if(!document.hidden&&page==='catalog'&&!document.querySelector('#findSkill:focus'))refreshLibrary().catch(err=>toast('Skill scan failed. '+err.message))
}
window.addEventListener('focus',checkLibrary)
document.addEventListener('visibilitychange',checkLibrary)
const inAgent=s=>!libraryAgent||s.agent===libraryAgent||s.agent==='shared'
const folderEntries=()=>Object.entries(libraryFolders).sort((a,b)=>a[1].localeCompare(b[1],'en'))
const groupName=s=>libraryFolders[s.folder]||s.title
const searchText=s=>[s.title,s.name,s.description,s.keywords,s.source,groupName(s)].join(' ').toLowerCase()
function libraryPage(){
 const agents=[['codex','GPT'],['workbuddy','WorkBuddy'],['claude','Claude'],['','All agents']]
 return `<div class="library-top row spread"><div class="row"><h1>Skills</h1>
 <select id="libraryAgent" aria-label="Agent">${opts(agents.map(([id,label])=>[id,label+' · '+skills.filter(s=>!id||s.agent===id||s.agent==='shared').length]),libraryAgent)}</select></div>
 <div class="row">${libraryReturn?btn('skill-back','Back to plan','right','plain return'):''}${btn('skill-help','Using skills','mcp')}</div></div>
 <div class="library"><section class="card catalog-list">
 <div class="catalog-controls"><input type="search" id="findSkill" aria-label="Search skills" placeholder="Search skills, descriptions or folders" value="${esc(librarySearch)}">
 <div class="row spread"><small id="libraryCount"></small>${btn('skill-folder-new','New folder','plus','plain link')}</div></div>
 <div id="skillChoices"></div></section>
 <section class="card" id="skillDoc"></section></div>`
}
function fillLibrary(){
 const term=librarySearch.trim().toLowerCase()
 const exactFolder=folderEntries().find(([id,label])=>label.toLowerCase()===term)?.[0]
 const items=skills.filter(s=>inAgent(s)&&(exactFolder?s.folder===exactFolder:searchText(s).includes(term)))
 if(term)items.sort((a,b)=>Number(b.title.toLowerCase()===term)-Number(a.title.toLowerCase()===term)||Number(b.title.toLowerCase().includes(term))-Number(a.title.toLowerCase().includes(term))||Number(b.name.startsWith('chatgpt:'))-Number(a.name.startsWith('chatgpt:')))
 if(!items.some(s=>s.name===libraryKey)){
  libraryKey=(!term&&items.find(s=>s.name===S?.skill)?.name)||items[0]?.name||''
  libraryFile='SKILL.md'
 }
 const selected=items.find(s=>s.name===libraryKey)
 if(selected?.folder)openFolders.add(selected.folder)
 const byFolder=new Map()
 for(const s of items){
  if(!byFolder.has(s.folder))byFolder.set(s.folder,[])
  byFolder.get(s.folder).push(s)
 }
 function choice(s){
  const twins=items.filter(t=>t.title===s.title)
  return `<button class="skill-choice ${libraryKey===s.name?'active':''}" data-act="skill-pick" data-id="${esc(s.name)}"><span class="row"><b class="fill wrap">${esc(s.title)}${twins.length>1?' <small>#'+(twins.indexOf(s)+1)+' · '+esc(s.digest.slice(0,6))+'</small>':''}</b>${list.some(v=>!v.removed&&v.skill===s.name)?pill('Linked','green'):''}</span></button>`
 }
 const entries=folderEntries().filter(([id,name])=>byFolder.has(id)||(!skills.some(s=>s.folder===id)&&(!term||name.toLowerCase().includes(term))&&(!id.startsWith('auto:')||libraryAgent==='codex'||!libraryAgent)))
 if(term)entries.sort(([a],[b])=>Number(b===selected?.folder)-Number(a===selected?.folder))
 const groups=entries.map(([id,name])=>{
  const members=byFolder.get(id)||[],expanded=!!term||openFolders.has(id)
  return `<section class="skill-group"><div class="folder-head">
   <button type="button" class="plain folder-toggle" data-act="skill-folder-toggle" data-id="${esc(id)}" aria-expanded="${expanded}">${ic('right')}${ic('file')}<b class="wrap fill">${esc(name)}</b><small>${members.length}</small></button>
   ${btn('skill-folder-add','Add skills','plus','icon',id)}${btn('skill-folder-edit','Edit folder','edit','icon',id)}</div>
   <div class="folder-items" ${expanded?'':'hidden'}>${members.map(choice).join('')||'<small>Select + to add skills</small>'}</div></section>`
 }).join('')
 $('#libraryCount').textContent=entries.length+' folders · '+items.length+' skills'
 $('#skillChoices').innerHTML=groups||empty('No skills found','Try a different keyword or agent.')
 const target=$('.skill-choice.active'),host=$('#skillChoices')
 if(target){
  const dy=target.getBoundingClientRect().top-host.getBoundingClientRect().top
  if(dy<0||dy+target.offsetHeight>host.clientHeight)host.scrollTop+=dy-58
 }
 showLibraryFile()
}
async function saveFolder(data){
 const result=await api('library',{revision:libraryRev,...data})
 setLibrary(result)
 if(modal.open)modal.close()
 if(data.action!=='remove'&&result.changed)openFolders.add(result.changed)
 if(data.skills?.length&&!data.skills.includes(libraryKey)){libraryKey=data.skills[0];libraryFile='SKILL.md'}
 librarySearch=''
 render()
 if(data.action==='create'&&!data.skills.length){
  const folder=[...document.querySelectorAll('.folder-toggle')].find(x=>x.dataset.id===result.changed)
  folder?.scrollIntoView({block:'nearest'})
 }
 toast(data.action==='remove'?'Folder removed. Skills retained.':'Folder saved')
}
function folderDialog(action,id){
 const create=action==='create',edit=action==='edit'
 const members=skills.filter(s=>s.folder===id)
 const individual=id.startsWith('solo:')&&members.every(s=>s.title===libraryFolders[id])
 const available=skills.filter(s=>inAgent(s)&&(create||s.folder!==id))
 const rows=available.map(s=>`<label class="folder-check"><input type="checkbox" name="members" value="${esc(s.name)}"><span class="wrap fill">${esc(s.title)}</span><small>${esc(groupName(s))}</small></label>`).join('')
 dialog(create?'New folder':edit?'Edit folder':'Add to “'+libraryFolders[id]+'”',
  (create||edit?`<label>Folder name<input required maxlength="40" name="folderName" value="${esc(libraryFolders[id]||'')}" placeholder="Enter folder name"></label>`:'')+
  (edit?`<p class="muted">Contains ${members.length} skills.${individual?'This folder was named after the skill. Rename it or move the skill to another folder.':'Removing the folder puts each skill in its own folder.'}</p>${individual?'':btn('skill-folder-remove','Delete folder','trash','plain danger',id)}`:
   `<label>Select skills${create?' (optional)':''}<input type="search" id="folderQuery" placeholder="Search skills or folders"></label><div class="folder-checks">${rows||'<small>No skills available</small>'}</div><small id="folderStatus">Selected skills move here. Files stay in place.</small>`),
  f=>saveFolder({action,id,name:f.get('folderName'),skills:f.getAll('members')}),create?'Create folder':edit?'Save':'Move here')
 const search=$('#folderQuery')
 if(search)search.oninput=()=>{
  const term=search.value.trim().toLowerCase()
  const labels=[...document.querySelectorAll('.folder-check')]
  labels.forEach((label,i)=>label.hidden=![available[i].title,groupName(available[i])].join(' ').toLowerCase().includes(term))
  $('#folderStatus').textContent=labels.some(l=>!l.hidden)?'Selected skills move here. Files stay in place.':'No matching skills'
 }
 $('#modal input')?.focus()
}
async function showLibraryFile(){
 const seq=++librarySeq,host=$('#skillDoc')
 if(!libraryKey){host.innerHTML=empty('No matching skills','Switch agents or import SKILL.md or a skill ZIP.');return}
 try{
  const x=await api('skill?id='+encodeURIComponent(libraryKey)+'&file='+encodeURIComponent(libraryFile))
  if(seq!==librarySeq||!host.isConnected)return
  const matches=list.filter(v=>!v.removed&&v.skill===x.name)
  const paths=Object.keys(x.files).sort((a,b)=>a==='SKILL.md'?-1:b==='SKILL.md'?1:a.localeCompare(b))
  host.innerHTML=`<div class="docmeta"><div class="row spread"><h2 class="wrap fill">${esc(x.title)}</h2>
   <div class="row">${editorActions(x)}${x.exportable?btn('skill-zip','Export ZIP','out','',x.name):''}</div></div>
   <div class="row"><label class="folder-select">Folder<select id="moveSkill" data-id="${esc(x.name)}">${opts([...folderEntries(),...(groupName(skills.find(s=>s.name===x.name))===x.title?[]:[['','Use skill name']])],skills.find(s=>s.name===x.name)?.folder)}</select></label><small title="${esc(x.digest)}">SKILL.md · ${esc(x.digest.slice(0,10))}</small>${x.version?pill(x.version):''}</div>
   ${x.sourceNote?'<div class="note wrap">'+esc(x.sourceNote)+(x.sourceURL?' <a href="'+esc(x.sourceURL)+'" target="_blank" rel="noreferrer">Original chat</a>':'')+'</div>':''}

   ${x.description?'<p class="muted wrap">'+esc(x.description)+'</p>':''}
   ${x.related.length?'<div class="row"><small>Local dependencies</small>'+x.related.map(k=>skills.some(s=>s.name===k)?btn('skill-show',k,'arrow','plain link',k):esc(k)).join(' ')+'<small>Migrate separately</small></div>':''}
   <div class="row"><small>Plans</small>${matches.map(v=>btn('suite',v.name,'tree','plain link',v.id)).join('')||'<small>None</small>'}
   ${btn('skill-create','Create evaluation plan','plus','plain link',x.name)}${btn('reg-skill','Regressions','time','plain link',x.name)}</div></div>
   <div class="file-picker row"><select id="inspectFile" aria-label="Select skill file" class="fill">${opts(paths.map(k=>[k,k]),libraryFile)}</select>
   <small>${paths.length} files</small>${x.body!=null?btn('skill-copy','Copy text','copy','icon'):''}</div>
   ${x.body==null?empty('Preview unavailable',x.files[x.path]+' bytes. Text previews support files up to 500 KB .'):'<pre class="source-text" tabindex="0">'+esc(x.body)+'</pre>'}`
 }catch(err){if(seq===librarySeq)host.innerHTML=empty('Could not load file',err.message)}
}
async function libraryAction(a,id){
 if(a==='skill-chat')return configureEditor(currentEditor)
 if(a==='skill-open-chat'){
  const c=currentEditor.chat
  if(currentEditor.name===id&&c?.agent==='codex')await api('skill-chat',{action:'open',id,url:c.url})
  return
 }
 if(a==='skill-unlink'){
  await api('skill-chat',{action:'clear',id})
  modal.close();await showLibraryFile();toast('Chat unlinked')
  return
 }
 if(a==='skill-brief'){
  const brief=$('#editBrief')
  try{await navigator.clipboard.writeText(brief.value);toast('Instructions copied')}catch{brief.select();$('#error').textContent='Text selected. Copy it manually.'}
  return
 }
 if(a==='skill-folder-toggle'){
  const el=[...document.querySelectorAll('.folder-toggle')].find(t=>t.dataset.id===id)
  const expanding=el.getAttribute('aria-expanded')!=='true'
  el.setAttribute('aria-expanded',expanding)
  el.parentElement.nextElementSibling.hidden=!expanding
  if(expanding)openFolders.add(id);else openFolders.delete(id)
  return
 }
 if(a==='skill-folder-new')return folderDialog('create','')
 if(a==='skill-folder-edit')return folderDialog('edit',id)
 if(a==='skill-folder-add')return folderDialog('move',id)
 if(a==='skill-folder-remove'){
  if(confirm('Delete “'+libraryFolders[id]+'”? Each skill will have its own folder. Plans stay linked.'))return saveFolder({action:'remove',id})
  return
 }
 if(a==='skill-help')return dialog('Using skills',`<div class="library-help"><h3>Import a skill</h3><p>Choose Import skill and select SKILL.md or a single-skill ZIP. A local copy is saved without installing it elsewhere. Local skills are detected automatically.</p>
 <h3>Move to WorkBuddy or ChatGPT</h3><p>Select a personal skill and choose Export ZIP. Check scripts, configuration, dependencies and permissions before importing into the destination.</p>
 <h3>Using MCP access</h3><p>Clients supporting local stdio can use the configuration under MCP setup. It provides the skill list, main file and file names.</p>
 <p class="muted">Local directories include ~/.codex/skills, ~/.workbuddy/skills, ~/.codebuddy/skills, ~/.claude/skills, ~/.agents/skills and local Codex project skill directories. Cloud accounts do not sync. Select an evaluation agent separately.</p></div>`,null)
 if(a==='skill-back')return act('suite',sid)
 if(a==='skill-show'){
  libraryKey=id;libraryFile='SKILL.md';libraryAgent=skills.find(s=>s.name===id)?.agent||'';if(libraryAgent==='shared')libraryAgent='codex';librarySearch='';libraryReturn=true
  return act('page','catalog')
 }
 if(a==='skill-pick'){
  libraryKey=id;libraryFile='SKILL.md'
  document.querySelectorAll('.skill-choice').forEach(el=>el.classList.toggle('active',el.dataset.id===id))
  return showLibraryFile()
 }
 if(a==='skill-create'){
  const x=skills.find(t=>t.name===id)
  if(!x)throw Error('The skill changed. Refresh and try again.')
  const base=x.title.trim().slice(0,48)+' evaluation'
  let title=base,i=2
  while(list.some(v=>!v.removed&&v.name===title))title=base+' '+i++
  dialog('Create evaluation plan',`<label>Plan name<input name="name" maxlength="60" required value="${esc(title)}"></label>
    <label>Skill</label><p class="wrap"><b>${esc(x.title)}</b> ${pill(groupName(x))}</p>
    <p class="muted">The new plan starts with an empty rubric. Existing plans stay unchanged.</p>`,async f=>{
   const name=f.get('name').trim()
   if(!name)throw Error('Enter a plan name.')
   if(!(await api('skills')).some(v=>v.name===id&&v.digest===x.digest))throw Error('The skill changed. Refresh and try again.')
   await write({kind:'suite',action:'add',value:{name,skill:id}})
   scrollTo(0,0)
  },'Create plan')
  $('#modal input[name=name]').select()
  return
 }
 if(a==='skill-copy')return copy($('.source-text').textContent)
 if(a==='skill-import')return $('#skillUpload').click()
 if(a==='skill-zip'){
  const x=skills.find(t=>t.name===id)
  dialog('Export skill',(x.related.length?'<p class="note warn wrap">Dependencies '+x.related.map(esc).join(',')+'. Other skills are excluded. Check dependencies and paths on the target platform.</p>':'')+'<p>Exports instructions, scripts and supporting files. Hidden files, symlinks and some sensitive file names are skipped. Check for credentials and private data first.</p>',async()=>{
   const resp=await fetch('/api/skill-zip?id='+encodeURIComponent(id))
   if(!resp.ok)throw Error((await resp.json()).error)
   const link=document.createElement('a')
   link.href=URL.createObjectURL(await resp.blob());link.download=x.title.replace(/[^a-zA-Z0-9_\u4e00-\u9fa5.-]/g,'_')+'.zip'
   link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000);modal.close()
  },'Export ZIP')
 }
}
document.addEventListener('input',e=>{
 if(e.target.id==='findSkill'){librarySearch=e.target.value;fillLibrary()}
})
document.addEventListener('change',e=>{
 if(e.target.id==='libraryAgent'){
  libraryAgent=e.target.value;fillLibrary()
 }
 if(e.target.id==='moveSkill'){
  const el=e.target;el.disabled=true
  saveFolder({action:'move',id:el.value,skills:[el.dataset.id]}).catch(err=>{toast(err.message);load()})
 }
 if(e.target.id==='inspectFile'){libraryFile=e.target.value;showLibraryFile()}
})
$('#skillUpload').onchange=async e=>{
 try{
  const file=e.target.files[0]
  if(!file)return
  if(file.size>16*1024*1024||!file.size)throw Error('Choose a nonempty file up to 16 MB .')
  if(!/\.(zip|md)$/i.test(file.name))throw Error('Choose SKILL.md or a skill ZIP.')
  const type=/\.md$/i.test(file.name)?'md':'zip'
  const res=await fetch('/api/skill-import?type='+type,{method:'POST',headers:{'Content-Type':'application/octet-stream','X-EvalDesk':'1'},body:file})
  const result=await res.json()
  if(!res.ok)throw Error(result.error)
  librarySearch='';libraryFile='SKILL.md';libraryKey=result.id
  await load();toast('Saved to the skill library')
 }catch(err){toast(err.message)}finally{e.target.value=''}
}
if(new URLSearchParams(location.search).get('view')==='skills'){
 page='catalog'
 const params=new URLSearchParams(location.search)
 libraryKey=params.get('id')||''
 if(libraryKey)libraryAgent=/^(wb|cb):/.test(libraryKey)?'workbuddy':libraryKey.startsWith('claude:')?'claude':'codex'
 librarySearch=params.get('q')||''
}


const editorNames={codex:'Codex',chatgpt:'ChatGPT',claude:'Claude',workbuddy:'WorkBuddy'}
let currentEditor
function editorActions(x){
 currentEditor=x
 const c=x.chat
 if(!c)return btn('skill-chat','Edit in chat','edit','primary',x.name)
 const name='Edit in '+editorNames[c.agent]
 const link=c.agent==='codex'?btn('skill-open-chat',name,'arrow','primary',x.name):
  '<a class="btn chat-link" rel="noreferrer" target="_blank" href="'+esc(c.url)+'">'+ic('arrow')+esc(name)+'</a>'
 return '<div class="row" title="'+esc(c.title||c.url)+'">'+link+btn('skill-chat','Change chat or copy instructions','settings','icon',x.name)+'</div>'
}
async function configureEditor(x){
 const data=await api('skill-chat',{action:'options',id:x.name})
 if(currentEditor!==x||!$('#skillDoc'))return
 const c=x.chat,initial=c?.agent||(x.sourceURL?'chatgpt':'codex')
 const urls={chatgpt:x.sourceURL||''}
 if(c)urls[c.agent]=c.url
 dialog('Choose an editing chat','<div class="wrap muted">'+esc(x.title)+'</div>'+
 '<label>Agent<select id="editAgent">'+opts(Object.entries(editorNames),initial)+'</select></label>'+
 '<div id="editDestination"></div><label>Editing instructions<textarea rows="3" id="editBrief"></textarea></label>'+
 '<div class="row spread">'+btn('skill-brief','Copy instructions','copy','plain link')+(c?btn('skill-unlink','Unlink chat','close','plain danger',x.name):'')+'</div>'+
 '<small>Links stay on this device. Opening a chat sends no message. Web chats require manual file upload and reimport.</small>',async()=>{
  const agent=$('#editAgent').value,url=$('#editURL').value.trim()
  const title=data.recent.find(t=>t.url===url)?.title||''
  await api('skill-chat',{action:'save',id:x.name,agent,url,title})
  modal.close();await showLibraryFile();toast('Linked. Select “Edit in '+editorNames[agent]+'” to open your chat.')
 },'Link chat')
 const select=$('#editAgent')
 const draw=()=>{
  const agent=select.value,local=agent==='codex',wb=agent==='workbuddy'
  const url=urls[agent]||''
  const examples={codex:'codex://threads/… or conversation ID',claude:'https://claude.ai/chat/…',chatgpt:'https://chatgpt.com/c/…'}
  $('#save').hidden=wb
  $('#editDestination').innerHTML=wb?'<p class="note">Direct links to WorkBuddy chats are unavailable. Copy the instructions into your chat.</p>':
   (local?'<label>Recent local chats<select id="editRecent">'+opts([['','Select a chat or paste a link below'],...data.recent.map(t=>[t.url,t.date+' · '+t.title+' · '+t.url.slice(-6)])],url)+'</select></label>':'')+
   '<label>Chat link<input id="editURL" required maxlength="512" autocomplete="off" value="'+esc(url)+'" placeholder="'+examples[agent]+'"></label>'
  if(local)$('#editRecent').onchange=evt=>{urls[agent]=$('#editURL').value=evt.target.value}
  if(!wb)$('#editURL').oninput=evt=>{urls[agent]=evt.target.value;if(local)$('#editRecent').value=evt.target.value}
  const brief=$('#editBrief')
  if(!brief.dataset.modified)brief.value='Please edit the skill “'+x.title+'”'+(local&&data.path?'. The main file is at '+data.path:'. Use the supplied SKILL.md as the source')+'. Preserve existing behavior and summarize changes and checks.\nRequested changes'
  brief.oninput=()=>brief.dataset.modified='true'
 }
 select.onchange=draw;draw()
}
