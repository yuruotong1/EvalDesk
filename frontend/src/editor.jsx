import React,{useLayoutEffect,useEffect,useState} from 'react'
import {ArrowDown,ArrowUp,ArrowRight,ChevronLeft,ChevronRight,GitFork,Trash2,X,Clock3,FileText,Copy,Layers,Plus,Check,Link2,ArrowUpRight} from 'lucide-react'
import {index,ordered} from './model.js'

export function Inspector({doc,id,update,select,add,remove,close,connect,raw,openSource,editable,focusTitle}){
 const {steps,info,numbers}=index(doc)
 const step=steps.find(s=>s.id===id)
 const [confirm,setConfirm]=useState(false)
 const [more,setMore]=useState(false)
 const title=React.useRef(),body=React.useRef()
 useLayoutEffect(()=>{
   setMore(false);setConfirm(false);if(body.current)body.current.scrollTop=0
   if(focusTitle&&title.current){title.current.focus();title.current.select()}
 },[id])
 if(!step)return null
 const num=numbers[id]
 const after=info[id].outgoing
 const disabled=new Set([id])
 for(const s of steps)if(s.after.some(parent=>disabled.has(parent)))disabled.add(s.id)
 const related=keys=>keys.map(key=><button className="step-link" key={key} onClick={()=>select(key)}>
   <span className="tiny-number">{numbers[key]}</span><span>{steps[numbers[key]-1].title}</span><ChevronRight size={15}/></button>)
 const peers=steps.filter(s=>!disabled.has(s.id))
 return <aside className="inspector" aria-label="Step details">
  <div className="inspect-head">
   <h2>{step.section?'Section':'Step'} {num}</h2>
   <button className="icon push" disabled={num===1} aria-label="Previous step" onClick={()=>select(steps[num-2].id)}><ChevronLeft/></button>
   <button className="icon" disabled={num===steps.length} aria-label="Next step" onClick={()=>select(steps[num].id)}><ChevronRight/></button>
   <button className="icon" aria-label="Close step" onClick={close}><X/></button>
  </div>
  <div ref={body} className="inspect-body">
   {editable?<><label>Step name<input ref={title} name="stepTitle" maxLength={140} placeholder="Name the action" value={step.title} onChange={e=>update({title:e.target.value})}/></label>
     <label>Instruction<textarea rows={5} name="stepText" value={step.text} placeholder="What should the AI do here?" onChange={e=>update({text:e.target.value})}/></label>
     <details key={id} className="cue-option" open={!!step.cue||undefined}>
       <summary>Expected output <small>Optional</small></summary>
       <label><input type="text" aria-label="Expected output" name="cue" maxLength={120} placeholder="A phrase or section heading" value={step.cue||''} onChange={e=>update({cue:e.target.value})}/></label>
       <small>The monitor can look for this phrase in a final answer. A match is marked possible.</small>
     </details>
     <label className="switch-row"><input type="checkbox" checked={!!step.bg} onChange={e=>update({bg:e.target.checked})}/><span>Run in background</span></label>
     {step.bg&&<small>Independent work can continue. Connected steps still wait for this result.</small>}
     <section className="relations">
       <div className="row"><h3>Wait for</h3><button className="link push" onClick={()=>setMore(!more)}>{more?'Done':'Edit links'}</button></div>
       {more?<div className="dependencies">
        {peers.map(s=><label key={s.id} className="check-line"><input type="checkbox" checked={step.after.includes(s.id)} onChange={e=>connect(s.id,id,e.target.checked)}/><span>{numbers[s.id]}. {s.title}</span></label>)}
        {!peers.length&&<small>All other steps depend on this one.</small>}
       </div>:step.after.length?related(step.after):<small>No prerequisites</small>}
     </section>
     {!!after.length&&<section className="relations"><h3>{after.length===1?'Next step':info[id].splits?'Parallel branches':'Dependent steps'}</h3>{related(after)}</section>}
     <div className="section-line"/>
     <div className="add-group">
       <button className="border" onClick={()=>add(id,'next')}><ArrowDown size={17}/>Add step after</button>
       <button className="border" onClick={()=>add(id,'parallel')}><GitFork size={17}/>Add parallel step</button>
       <button className="border" onClick={()=>add(id,'before')}><ArrowUp size={17}/>Add step before</button>
     </div>
     {steps.length>1&&<button className="link danger" onClick={()=>confirm?remove(id):setConfirm(true)}><Trash2 size={15}/>{confirm?'Confirm removal':'Remove step'}</button>}
     {confirm&&<small>This reconnects the surrounding steps. Undo restores the original links.</small>}
    </>:<>
     <h3>{step.title}</h3><div className="raw-excerpt">{step.text}</div>{step.cue&&<p>Expected output · {step.cue}</p>}
     {step.source&&<button className="border full" onClick={()=>openSource(step.source)}><FileText size={16}/>View lines {step.source.start}–{step.source.end}</button>}
    </>}
  </div>
 </aside>
}
export function Details({doc,modify,save,close,busy,err,saveMode,syncing}){
 const [draft,setDraft]=useState(doc)
 const field=k=>({value:draft[k],onChange:e=>setDraft({...draft,[k]:e.target.value})})
 return <div className="shade" onMouseDown={e=>{if(e.currentTarget===e.target)close()}}>
  <form className="settings" aria-label="Skill details" onSubmit={e=>{e.preventDefault();if(saveMode)save(draft);else modify(draft)}}>
    <div className="inspect-head"><h2>{saveMode?'Save skill':'Skill details'}</h2><button type="button" className="icon push" onClick={close} aria-label="Close details"><X/></button></div>
    <div className="inspect-body">
     <label>Title<input autoFocus name="title" maxLength={100} required {...field('title')}/></label>
     <label>Skill ID<input name="name" spellCheck="false" required maxLength={64} disabled={syncing} {...field('name')}/></label>
     {syncing&&<small>Stop syncing to change the folder name used by your agents.</small>}
     <label>Description<textarea rows={3} maxLength={1024} name="description" placeholder="When should the agent use this skill?" {...field('description')}/></label>
     {err&&<div className="alert" role="alert">{err}</div>}
     <div className="row"><button type="button" className="push border" onClick={close}>Cancel</button><button disabled={busy} className="primary">{saveMode?'Save skill':'Apply'}</button></div>
    </div>
  </form>
 </div>
}
export function Source({source,editable,delegated,setSource,apply,error,raw,range,files,loadFile,copy,back}){
 const target=React.useRef()
 useLayoutEffect(()=>{
   if(range&&target.current)target.current.scrollIntoView({block:'center'})
 },[range])
 const [file,setFile]=useState('SKILL.md')
 const [text,setText]=useState(source)
 const req=React.useRef(0)
 async function change(path){
   setFile(path)
   const num=++req.current
   setText('Loading…')
   try{
    const file=path==='SKILL.md'?{body:source}:await loadFile(path)
    if(req.current===num)setText(file.body??'No text preview available.')
   }catch(e){if(req.current===num)setText(e.message)}
 }
 return <section className="source-pane">
   <div className="source-tools row">
   <FileText size={16}/>
   {editable?<b>SKILL.md</b>:<select aria-label="Select file" value={file} onChange={e=>change(e.target.value)}>{files.map(f=><option key={f}>{f}</option>)}</select>}
   {range&&<button className="link" onClick={back}><ChevronLeft size={15}/>Back to step</button>}
   <button className="icon push" title="Copy text" aria-label="Copy text" onClick={()=>copy(editable?source:text)}><Copy/></button>
   {editable&&<button className="primary" onClick={apply}><Check size={16}/>Apply to canvas</button>}
   </div>
   {error&&<div className="alert" role="alert">{error}</div>}
   {editable?<textarea className="source-code" spellCheck="false" aria-label="Markdown source" value={source} onChange={e=>setSource(e.target.value)}/>:
    <div className="source-code" tabIndex={0}>{text.split(/\r?\n/).map((line,i)=>{
     const hit=file==='SKILL.md'&&range&&i+1>=range.start&&i+1<=range.end
     return <div className={'line'+(hit?' highlight':'')} key={i} ref={hit&&i+1===range.start?target:null}><span>{i+1}</span><code>{line||' '}</code></div>
    })}</div>}
   <div className="source-help">{!editable?'Original skill files · Read only':delegated?
     'The subagent plan is generated. Edit the numbered steps and their “After” or “前置” lines to change it.':
     'One numbered heading per step. List prerequisite numbers after “After” or “前置”. Steps with the same prerequisites can run together.'}</div>
 </section>
}
