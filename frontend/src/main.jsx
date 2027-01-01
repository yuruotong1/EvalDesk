import React, {useState,useEffect,useMemo,useRef,useLayoutEffect} from 'react'
import {createRoot} from 'react-dom/client'
import '@xyflow/react/dist/style.css'
import './canvas.css'
import { X,PanelLeft, RefreshCw, FileCode2, Activity, Check, Download, Save, Ellipsis, PenLine, Pencil, AlertCircle, Copy, Network, Workflow, FileText, Loader2, Trash2, RotateCcw } from 'lucide-react'
import { DEMO,MAGIC,checkDoc,edit,index,insert,layout,link,makeStep,markdown,ordered,parse,recover,remove,fresh } from './model.js'
import {Canvas} from './graph.jsx'
import {Inspector,Details,Source} from './editor.jsx'
import {Monitor} from './monitor.jsx'
import {Phone} from './phone.jsx'
import {AgentPlan} from './agents.jsx'
import {AGENT_MARKER} from './delegation.js'
import {SyncDialog,syncIssue,syncMessage} from './sync.jsx'

const root=createRoot(document.getElementById('skill'))
const workspace=document.getElementById('workspace')
const env=()=>window.ED
const editingKey=(entry)=>'evaldesk.canvas.draft.'+(entry.raw?.name||entry.slot||'example')
const getDraft=key=>{try{return JSON.parse(sessionStorage.getItem(key))}catch{return null}}
function boot(entry){
 const {raw,template,title,doc}=entry
 const editable=!raw||raw.name.startsWith('canvas:')
 const text=raw?.body||''
 const draft=editable&&getDraft(editingKey(entry))
 if(draft&&draft.digest===(raw?.digest||'')&&draft.doc?.steps){
   try{ordered(draft.doc);return {...draft,restored:true}}catch{}
 }
 if(doc)return {doc,editable}
 if(!raw)return {doc:template?fresh(title,template):layout(DEMO),editable}
 try{return {doc:recover(raw),editable}}catch(e){
   return {error:e.message,doc:layout({title:raw.title,description:raw.description,name:'skill',steps:[{id:'source',title:'SKILL.md',text:'View the source to check this skill.',after:[]}]}),editable:false}
 }
}
function Designer({entry}){
 const [init]=useState(()=>boot(entry))
 const {raw}=entry,managed=raw?.name.startsWith('canvas:'),editable=init.editable
 const [history,setHistory]=useState({doc:init.doc,past:[],future:[],stamp:0,last:''})
 const doc=history.doc,info=useMemo(()=>index(doc),[doc])
 const [active,setActive]=useState(entry.template?doc.steps[0].id:null),[target,setTarget]=useState(entry.template?doc.steps[0].id:null)
 const [tab,setTab]=useState(init.source!=null||init.error?'source':'canvas'),[source,setSource]=useState(init.source??(editable?markdown(doc):raw?.body||''))
 const [dirty,setDirty]=useState(!!entry.template||!!entry.doc||!!init.restored)
 const [frame,setFrame]=useState(0),[expanded,setExpanded]=useState(false)
 const [output,setOutput]=useState({}),[busy,setBusy]=useState(false),[error,setError]=useState(init.error||'')
 const [range,setRange]=useState(null),[details,setDetails]=useState('')
 const [menu,setMenu]=useState(false)
 const [showSync,setShowSync]=useState(!!entry.openSync)
 const [links,setLinks]=useState(raw?.sync||[])
 const issue=syncIssue(links)
 const watch=tab==='monitor',planning=tab==='agents'
 const {api,copy,toast,download,saved,openLibrary,options,editChat,archive,saveAs}=env()
 const key=editingKey(entry)
 const edited=tab==='source'&&editable&&source!==markdown(doc)
 const locked=!!details
 const activeStep=doc.steps.find(s=>s.id===active)
 const help='Drag between dots to link steps. Click a step to edit.'
 const draftWarning=useRef(false),wroteDraft=useRef(false),review=useRef(null)
 useEffect(()=>{
    if(!editable)return
    try{
      // Undoing a source edit can leave the document identical to the saved version.
      if(!dirty&&!edited){
        if(wroteDraft.current)sessionStorage.removeItem(key)
        wroteDraft.current=false
        return
      }
      sessionStorage.setItem(key,JSON.stringify({doc,editable:true,digest:raw?.digest||'',source:edited?source:null}))
      wroteDraft.current=true
      if(entry.slot)env().draftChanged()
    }catch{if(!draftWarning.current){toast('Keep this view open and save your changes. Tab storage is full.');draftWarning.current=true}}
 },[doc,dirty,edited,source,editable,key])
 useLayoutEffect(()=>{
   document.title=(doc.title||'New skill')+' · EvalDesk'
   workspace.classList.toggle('focus-mode',expanded)
   return ()=>workspace.classList.remove('focus-mode')
 },[expanded,doc.title])
 useEffect(()=>{
   const handler=e=>{
     if(e.target.closest('dialog')||document.querySelector('dialog[open]'))return
     if(e.key==='Escape'){
       if(menu)setMenu(false)
       else if(details){setDetails('');setError('')}
       else if(active)setActive(null)
       else if(planning)switchTab('canvas')
       else setExpanded(false)
     }
     if(!editable||locked||watch)return
     if(e.key.toLowerCase()==='s'&&(e.ctrlKey||e.metaKey)){e.preventDefault();save(doc);return}
     if(tab==='source')return
     if(e.target.matches('input,textarea,select'))return
     if(e.key.toLowerCase()==='z'&&(e.ctrlKey||e.metaKey)){e.preventDefault();e.shiftKey?redo():undo()}
   }
   const hide=e=>{if(!e.target.closest('.option-menu'))setMenu(false)}
   document.addEventListener('keydown',handler)
   document.addEventListener('pointerdown',hide)
   return ()=>{document.removeEventListener('keydown',handler);document.removeEventListener('pointerdown',hide)}
 })
 function select(id){
   setActive(id);setTarget(null)
 }
 function change(next,coalesce='',fit=false){
   const t=Date.now()
   setHistory(h=>({doc:next,future:[],past:coalesce&&coalesce===h.last&&t-h.stamp<850?h.past:[...h.past.slice(-59),h.doc],stamp:t,last:coalesce}))
   setDirty(true);setError('')
   if(fit)setFrame(v=>v+1)
 }
 function undo(){
   if(!history.past.length)return
   const prev=history.past.at(-1)
   setHistory({doc:prev,past:history.past.slice(0,-1),future:[doc,...history.future],last:'',stamp:0})
   if(!prev.steps.some(s=>s.id===active))select(null)
   setFrame(x=>x+1);setDirty(true)
 }
 function redo(){
   if(!history.future.length)return
   const next=history.future[0]
   setHistory({doc:next,past:[...history.past,doc],future:history.future.slice(1),last:'',stamp:0})
   if(!next.steps.some(s=>s.id===active))select(null)
   setFrame(x=>x+1);setDirty(true)
 }
 function connect(from,to,enabled){
   if(!editable||watch)return
   try{
     const next=link(doc,from,to,enabled)
     change(layout(next),'',true)
   }catch(e){toast(e.message)}
 }
 function add(id,mode){
   try{
     const step=makeStep(/[\u3400-\u9fff]/.test(doc.title)?'新步骤':'New step')
     change(insert(doc,id,mode,step),'',true)
     setActive(step.id);setTarget(step.id)
   }catch(e){toast(e.message)}
 }
 function del(id){
   try{change(remove(doc,id),'',true);select(null)}catch(e){toast(e.message)}
 }
 function move(id,pos){
   if(!editable||watch)return
   change(edit(doc,id,{pos:{x:Math.round(pos.x),y:Math.round(pos.y)}}))
 }
 function editStep(part){change(edit(doc,active,part),active+Object.keys(part)[0])}
 function arrange(){change(layout(doc),'',true)}
 function applySource(){
   if(!edited)return doc
   const next=parse(source)
   const a=info.steps,b=ordered(next)
   if(a.length===b.length&&a.every((s,i)=>s.after.map(id=>info.numbers[id]).sort().join()==b[i].after.map(k=>index(next).numbers[k]).sort().join())){
      next.steps.forEach((s,i)=>s.pos=a[i].pos)
   }
   change(next,'',true)
   setSource(markdown(next))
   return next
 }
 function switchTab(next,lines=null){
   if(tab===next)return
   try{
     const current=applySource()
     if(next==='monitor')checkDoc(current)
     if(next==='source')setSource(editable?markdown(current):raw.body)
     setRange(lines)
     if(!lines&&!range||next==='monitor'||watch)select(null)
     if(next!=='monitor')setOutput({})
     setTab(next);setError('');setMenu(false);setExpanded(false)
   }catch(e){setError(e.message)}
 }
 function metadata(draft){
   try{
     const next={...doc,title:draft.title.trim(),name:draft.name.trim(),description:draft.description.trim()}
     checkDoc(next);change(next);setDetails('')
   }catch(e){setError(e.message)}
 }
 async function save(document,asCopy=false,openSync=false){
   if(busy)return
   setBusy(true)
   const owner=env().context()
   try{
     const current=edited?applySource():document
     checkDoc(current)
     parse(markdown(current),ordered(current).map(s=>[s.pos.x,s.pos.y]))
     const result=await api('canvas',{
       id:managed&&!asCopy?raw.name:'',body:markdown(current),
       digest:raw?.digest||'',revision:raw?.layout?.revision||'',
       positions:ordered(current).map(s=>[s.pos.x,s.pos.y])
     })
     sessionStorage.removeItem(key)
     setMenu(false)
     await saved(result.id,owner,openSync)
     setDirty(false)
     if(!openSync)toast(result.sync?.length?'Saved · '+syncMessage(result.sync):'Skill saved locally')
   }catch(e){setError(e.message)}
   finally{setBusy(false)}
 }
 function exportMarkdown(){
   try{
     const current=edited?applySource():doc
     if(editable){checkDoc(current);parse(markdown(current),ordered(current).map(s=>[s.pos.x,s.pos.y]))}
     download(new Blob([editable?markdown(current):raw.body],{type:'text/markdown;charset=utf-8'}),'SKILL.md')
     setMenu(false)
   }catch(e){setError(e.message)}
 }
 function copyMarkdown(){
   try{
     // Refresh derived dispatch conditions without changing the in-progress source.
     let text=editable?(edited?source:markdown(doc)):raw.body
     if(edited&&source.includes(AGENT_MARKER))text=markdown(parse(source))
     copy(text)
     setMenu(false)
   }catch(e){setError(e.message)}
 }
 function duplicate(){
   setMenu(false)
   saveAs(asDraft({...doc,title:doc.title+' copy'}))
 }
 function reset(){
   setError('')
   if(edited){setSource(markdown(doc));return}
   sessionStorage.removeItem(key)
   const initial=boot(entry)
   change(initial.doc,'',true)
   setDirty(false);select(null);setMenu(false)
 }
 const example=!raw&&!entry.template&&!entry.doc
 const canMonitor=editable||(!init.error&&raw?.body?.split('\n').some(line=>line.trim()===MAGIC))
 const allOutline=!editable&&doc.steps.some(s=>s.section)
 const rawFiles=Object.keys(raw?.files||{}).sort((a,b)=>a==='SKILL.md'?-1:b==='SKILL.md'?1:a.localeCompare(b))
 const menuItems=<>
   <button onClick={exportMarkdown}><Download size={16}/>Download SKILL.md</button>
   <button onClick={copyMarkdown}><Copy size={16}/>Copy SKILL.md</button>
   {entry.syncSource&&!init.error&&<button onClick={duplicate}><Copy size={16}/>Make editable copy</button>}
   {raw&&<button onClick={()=>{setMenu(false);options()}}><Ellipsis size={16}/>Skill details &amp; ZIP</button>}
   {raw&&<button onClick={()=>{setMenu(false);editChat()}}><PenLine size={16}/>Edit in chat</button>}
   {editable&&managed&&<button onClick={()=>save(doc,true)}><FileText size={16}/>Save a copy</button>}
   {editable&&(dirty||edited)&&<button onClick={reset}><RotateCcw size={16}/>Reset changes</button>}
   {managed&&<button className="danger" onClick={()=>{setMenu(false);archive()}}><Trash2 size={16}/>Archive skill</button>}
 </>

 const controls=(
  <header className="designer-head">
   <div className="head-info">
    <div className="row skill-title">
      <button className="icon nav-trigger" aria-label="Open library" title="Open library" onClick={openLibrary}><PanelLeft size={19}/></button>
      {editable?<button className="name-edit" title="Edit skill details" aria-label="Edit skill details" disabled={edited||watch} onClick={()=>{setDetails('edit');setError('')}}><h1>{doc.title}</h1><Pencil size={15}/></button>:
        <h1>{doc.title}</h1>}
      {example&&!dirty&&<span className="example-pill">Example</span>}
      {editable&&(dirty||edited)&&<span className="draft-pill">Draft</span>}
      {!editable&&<span className="draft-pill">Read only</span>}
    </div>
    <p title={doc.description}>{doc.description||doc.name}</p>
   </div>
   <div className="row top-actions">
     <Phone {...{api,doc,canMonitor,edited}} origin={raw?.name||entry.slot||'example'}/>
     {editable&&<button className={'border sync-trigger'+(issue?' warning':links.length?' enabled':'')}
       onClick={()=>setShowSync(true)} aria-haspopup="dialog" aria-label="Sync to agents"
       title={issue?'Review sync issues':links.length?'Auto-sync on save · '+links.map(r=>r.label).join(', '):'Sync to local agents'}>
       {issue?<AlertCircle/>:<RefreshCw/>}Sync{links.length>0&&<span>{issue?'!':links.length}</span>}
     </button>}
     {editable&&!watch?<button className="primary" onClick={()=>save(doc)} disabled={busy||managed&&!dirty&&!edited}>{busy?<Loader2 className="busy"/>:managed&&!dirty&&!edited?<Check/>:<Save/>}{managed&&!dirty&&!edited?'Saved':'Save skill'}</button>:
       entry.syncSource?<button className="border" onClick={()=>env().openSkill(entry.syncSource)}><Pencil/>Edit on canvas</button>:
       !editable&&!init.error?<button className="border" title="Create editable copy" onClick={duplicate}><Copy/>Make editable copy</button>:
        <button className="border" title="Download SKILL.md" onClick={exportMarkdown}><Download/>SKILL.md</button>}
     <div className="option-menu">
       <button className="icon border" aria-label="Skill options" title="Skill options" aria-expanded={menu} onClick={()=>setMenu(!menu)}><Ellipsis size={18}/></button>
       {menu&&<div className="popup">{menuItems}</div>}
     </div>
   </div>
  </header>)
 return <div className="designer" inert={busy||undefined} aria-busy={busy}
   data-unsaved={editable&&(dirty||edited)||undefined}
   data-result={!watch&&!!review.current?.answer&&!review.current.demo||undefined}>
   {controls}
   <div className="tabs row" role="tablist" aria-label="Skill view">
    <button role="tab" aria-selected={tab==='canvas'} onClick={()=>switchTab('canvas')}><Workflow size={17}/>Canvas</button>
    {(editable||doc.subagents)&&<button role="tab" aria-selected={planning} onClick={()=>switchTab('agents')}
      title={doc.subagents?'One subagent per step':'Configure subagent dispatch'}><Network size={17}/>Subagents{doc.subagents&&<i className="plan-enabled"/>}</button>}
    <button role="tab" aria-selected={tab==='source'} onClick={()=>switchTab('source')}><FileCode2 size={17}/>SKILL.md</button>
    {canMonitor&&<button role="tab" aria-selected={watch} onClick={()=>switchTab('monitor')}><Activity size={17}/>Monitor</button>}
    <div className="push flow-count">{tab==='source'?null:allOutline?'Document order · execution unspecified':
      <>{doc.steps.length} step{doc.steps.length===1?'':'s'}<span className="connection-count"> · {doc.steps.reduce((n,s)=>s.after.length+n,0)} connections</span></>}</div>
   </div>
   {error&&!locked&&<div className="alert row" role="alert"><AlertCircle size={17}/>{error}{edited&&<button className="link push" onClick={reset}>Revert text</button>}<button className="icon" onClick={()=>setError('')} title="Dismiss"><X size={16}/></button></div>}
   {tab==='source'?<Source source={source} editable={editable} delegated={doc.subagents} setSource={setSource} range={range} files={rawFiles} apply={()=>switchTab('canvas')} copy={editable?copyMarkdown:copy} back={()=>switchTab('canvas')}
      loadFile={file=>api('skill?id='+encodeURIComponent(raw.name)+'&file='+encodeURIComponent(file))}/>:
    <div className={'body-grid'+(watch||planning||activeStep?' has-inspector':'')}>
     <Canvas {...{doc,watch,active,select,add,move,connect,undo,redo,arrange,frame,output,history,expanded,setExpanded}} editable={editable&&!watch&&!planning}/>
     {planning?<AgentPlan {...{doc,info,active,select,editable,copy}} toggle={subagents=>change({...doc,subagents})}
       installed={!dirty&&(links.some(r=>r.state==='synced')||!!entry.syncSource)}
       monitor={()=>switchTab('monitor')} exit={id=>{switchTab('canvas');if(id)select(id)}}/>:
      watch?<Monitor doc={doc} origin={raw?.name||entry.slot||'example'} output={output} setOutput={setOutput} active={active} select={select} api={api} copy={copy} notify={toast} cache={review} editable={editable} sample={example&&markdown(doc)===markdown(DEMO)} onExit={id=>{switchTab('canvas');if(id)select(id)}}/>:
       activeStep&&<Inspector doc={doc} id={active} select={select} editable={editable} update={editStep} add={add} remove={del} close={()=>select(null)} connect={connect} focusTitle={target===active} openSource={s=>switchTab('source',s)}/>}
    </div>}
    {details&&<Details doc={doc} syncing={!!links.length} modify={metadata} busy={busy} err={error} close={()=>{setDetails('');setError('')}}/>}
    {showSync&&<SyncDialog raw={raw} dirty={dirty||edited} close={()=>setShowSync(false)}
       onLinks={setLinks} saveFirst={()=>save(doc,false,true)}/>}
 </div>
}
let version=0
function asDraft(doc){
   return {...doc,steps:doc.steps.map(({source,section,hint,...s})=>({...s,text:source?s.text.replace(/^#{1,6}[^\n]*\n?/,'').trim():s.text}))}
}
window.Designer={
 convert(data){
   if(data.body.includes(MAGIC))return parse(data.body)
   return asDraft(recover(data))
 },
 open(entry={}){
   document.getElementById('skill').setAttribute('aria-busy','false')
   root.render(<Designer entry={entry} key={++version}/>)
 },
 message(title,text,action){
   root.render(<div className="empty"><Workflow size={26}/><h2>{title}</h2><p>{text}</p>{action&&<button className="border" onClick={action.fn}>{action.name}</button>}</div>)
 },
 close(){root.render(null)}
}
