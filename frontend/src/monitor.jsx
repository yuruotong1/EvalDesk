import React, {useEffect,useRef,useState} from 'react'
import { Activity, Pencil, Play, Check, ChevronLeft, Clipboard, History, LoaderCircle, Radio, Square, Trash2, X } from 'lucide-react'
import {index, scopeOf} from './model.js'
import {taskPlan} from './delegation.js'
import {infer, counts, instructions, states, latest, sampleResult, trace} from './observe.js'

const fmt=t=>new Date(t*1000).toLocaleString(undefined,{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit'})
export function Monitor({doc,origin,output,setOutput,active,select,api,copy,notify,cache,sample,editable,onExit}){
 const [scope,setScope]=useState(''),[run,setRun]=useState(null),[recent,setRecent]=useState([])
 const [busy,setBusy]=useState(false),[error,setError]=useState('')
 const [view,setView]=useState('home'),[answer,setAnswer]=useState('')
 const [ready,setReady]=useState(false)
 const disposed=useRef(false),body=useRef(null)
 const [demo,setDemo]=useState(false)
 const tracing=React.useMemo(()=>trace(doc,run?.events||[]),[run,doc])
 const resume=recent.find(r=>r.active)
 const summary=counts(doc,output)
 const graph=React.useMemo(()=>index(doc),[doc])
 const selected=active&&graph.info[active]
 const ordered=graph.steps
 const [isSeen,setSeen]=useState(false)
 const [confirm,setConfirm]=useState(false)
 const command=(cmd,args={})=>api('monitor',{scope,cmd,...args})
 const update=r=>{
   setRun(r);setOutput(latest(r.events,r.active,r.ready,ordered.length));setDemo(false)
   setRecent(rows=>rows.map(x=>x.id===r.id?{...x,active:r.active}:x))
 }
 async function refresh(id=scope){
   const recent=await api('monitor',{cmd:'list',scope:id})
   if(!disposed.current)setRecent(recent)
   return recent
 }
 useEffect(()=>{
   disposed.current=false
   let ignore=false
   const load=async()=>{
    const fingerprint=await scopeOf(doc,origin)
    if(ignore)return
    setScope(fingerprint)
    const history=await refresh(fingerprint)
    if(ignore)return
    const cached=cache.current?.scope===fingerprint?cache.current:null
    const previous=cached?.id&&history.find(r=>r.id===cached.id)
    const live=previous||(!cached&&history.find(r=>r.active))
    if(cached?.answer){setAnswer(cached.answer);setDemo(cached.demo)}
    if(cached?.view==='review'){
       setOutput(infer(doc,cached.answer));setSeen(true);setView('review')
    }else if(live){
       const r=await api('monitor',{cmd:'open',scope:fingerprint,id:live.id})
       if(!ignore){update(r);setView('live')}
    }
    if(ignore)return
    setReady(true)
   }
   load().catch(e=>{if(!ignore){setError(e.message);setReady(true)}})
   return ()=>{ignore=true;disposed.current=true}
 },[])
 useEffect(()=>{
   if(!run?.active)return
   let ignore=false,timer=0
   const read=async()=>{
     try{
       const r=await api('monitor?id='+run.id)
       if(ignore)return
       if(r.scope!==scope)throw Error('Workflow changed.')
       if(r.events.length!==run.events.length||!r.active)update({...r,token:r.active?run.token:null})
       setError('')
     }catch(e){if(!ignore)setError('Reconnecting to the local monitor…')}
     if(!ignore)timer=setTimeout(read,1350)
   }
   timer=setTimeout(read,1000)
   return ()=>{ignore=true;clearTimeout(timer)}
 },[run?.id,run?.active,run?.events.length,scope])
 useEffect(()=>{
   if(ready&&scope)cache.current={scope,answer,view,id:run?.id,demo}
 },[scope,ready,answer,view,run?.id,demo])
 useEffect(()=>{if(body.current)body.current.scrollTop=0},[view])
 useEffect(()=>{
   if(!active||!selected)return
   const el=body.current?.querySelector('[data-index="'+selected.number+'"]')
   if(el)el.scrollIntoView({block:'nearest',behavior:'instant'})
 },[active])
 async function exec(fn){
   if(busy)return
   setBusy(true);setError('')
   try{await fn()}catch(e){setError(e.message)}finally{setBusy(false)}
 }
 const start=()=>exec(async()=>{
    const r=await command('start',doc.subagents?{plan:taskPlan(graph)}:{labels:ordered.map(s=>s.title)})
    if(disposed.current)return
    update(r);setView('live')
    await copy(instructions(doc,r,location.origin))
    await refresh()
 })
 const choose=id=>exec(async()=>{
   const r=await command('open',{id})
   if(disposed.current)return
   update(r);setView('live');setConfirm(false);select(null)
 })
 const back=()=>{
   setView('home');setRun(null);setOutput({});setError('');setSeen(false);setConfirm(false);select(null)
   if(scope)refresh().catch(e=>setError(e.message))
 }
 function apply(value=answer,isDemo=demo){
   setError('')
   if(value.length>150000){setError('Paste up to 150,000 characters. The final answer and step receipts are enough.');return}
   const events=infer(doc,value)
   setDemo(isDemo);setAnswer(value);setSeen(true);setRun(null);setOutput(events);select(null);setView('review')
 }
 const analyzing=view==='review'||view==='live'
 return <aside className="inspector monitor" aria-label="Execution monitor" data-result={!!answer&&!demo||undefined}>
   <div className="inspect-head">
    {view!=='home'&&<button className="icon" title="Back" aria-label="Back" onClick={()=>{if(view==='history'&&run){setView('live');return}back()}}><ChevronLeft/></button>}
    <h2>{view==='history'?'Recent runs':view==='review'?'Result review':'Monitor'}</h2>
    <button className="icon push" title="Back to canvas" aria-label="Back to canvas" onClick={()=>onExit()}><X/></button>
   </div>
   <div className="inspect-body" ref={body}>
    {error&&<div className="alert" role="alert">{error}</div>}
    {view==='home'&&<>
      {doc.subagents&&!resume&&<section className="tool-card dispatch-card">
        <div className="row"><Radio size={18}/><h3>Live subagent dispatch</h3></div>
        <p>Give the copied request and your task to a local agent with subagent tools. EvalDesk releases ready steps. Your agent launches the workers.</p>
        <button className="primary full" disabled={busy||!scope||!ready} onClick={start}>
          {busy||!ready?<LoaderCircle className="busy"/>:<Clipboard/>}Start &amp; copy dispatch
        </button>
        <small>The private run token can read assigned steps and report status for up to 12 hours. Keep it with the main agent.</small>
      </section>}
      {sample&&!answer&&<button className="trial-example" disabled={!ready} onClick={()=>apply(sampleResult,true)}><Play size={16}/>Try sample result</button>}
      {resume&&<button className="border full" disabled={busy} onClick={()=>choose(resume.id)}><Radio/>Resume live view</button>}
      <label>Paste AI result<textarea rows={5} name="result" placeholder="Paste an answer or step receipts…" value={answer}
         onChange={e=>{setDemo(false);setAnswer(e.target.value)}} /></label>
      <button className="border full" disabled={!answer.trim()||!ready} onClick={()=>apply()}><Activity/>Map to steps</button>
      <p className="hint">Text matches are marked possible. Only explicit reports count as done or skipped.</p>
      <button className="link" onClick={()=>copy(instructions(doc))}><Clipboard/>Copy skill with receipt format</button>
      {!doc.subagents&&!resume&&<>
       <div className="line-title">Or follow a local agent</div>
       <section className="tool-card">
        <div className="row"><Radio size={18}/><h3>Live updates</h3></div>
        <p>Paste the instructions and your task into an agent that can run local commands.</p>
        <button className="primary full" disabled={busy||!scope||!ready} onClick={start}>{busy||!ready?<LoaderCircle className="busy"/>:<Clipboard/>}Start &amp; copy instructions</button>
        <small>Local use only. The run token expires after 12 hours or when the run closes.</small>
       </section>
      </>}
      {!!recent.length&&<button className="link" onClick={()=>setView('history')}><History/>Recent runs ({recent.length})</button>}
    </>}
    {view==='history'&&<>
     <p>Local reports for this exact skill version.</p>
     {recent.map(r=><button className="history-tile" key={r.id} onClick={()=>choose(r.id)}><span>{fmt(r.created)}</span><span>{r.active?'Live':'Closed'}</span></button>)}
    </>}
    {analyzing&&<>
     {demo&&view==='review'&&<div className="example-note">Sample result · No agent ran</div>}
     {run&&<div className="row"><div className={'signal '+(run.active?'active':'')}><i/>{run.active?'Listening':'Closed'}</div><small>{fmt(run.created)}</small></div>}
     <div className="summary">
      <strong>{summary.done} <small>/ {doc.steps.length} reported done</small></strong>
      <div className="meter" aria-label={summary.done+' of '+doc.steps.length+' done'}>{ordered.map((s,i)=><span key={s.id} data-status={output[i+1]?.status||'unknown'}/>)}</div>
      <div className="totals">{Object.entries(summary).filter(([k,v])=>v>0&&k!=='done').map(([k,v])=><small key={k}>{v} {states[k].text.toLowerCase()}</small>)}</div>
     </div>
     {run?.active&&<>
       <p>{!run.events.length?'Waiting for the agent. Paste the copied instructions and your task into a local chat.':
        doc.subagents?'Assignments and progress come from the main agent. Worker launches are self-reported.':'Waiting for the next report.'}</p>
       <button className="border full" onClick={()=>copy(instructions(doc,run,location.origin))}><Clipboard/>{doc.subagents?'Copy dispatch request':'Copy live instructions'}</button>
     </>}
     {isSeen&&view==='review'&&<p className="hint">{!Object.keys(output).length?'No clear matches. ':''}Possible matches use local text overlap. Missing evidence never counts as a skipped step.</p>}
     {tracing.parallel.length>0&&<p className="overlap">Overlapping reports · {tracing.parallel.slice(0,4).join(', ')}{tracing.parallel.length>4?' …':''}</p>}
     {Object.keys(tracing.warnings).length>0&&<p className="order-note">Step reports arrived before their prerequisites. Check the marked steps.</p>}
     <div className="observed-steps">
      {ordered.map((s,i)=>{
        const result=output[i+1],kind=result?.status||'unknown',shown=selected?.number===i+1
        return <div className={'observed '+(shown?'expanded':'')} key={s.id} data-index={i+1} data-status={kind}>
         <button aria-expanded={!!shown} onClick={()=>select(shown?null:s.id)}><span className={'tiny-number'+(tracing.warnings[i+1]?' early':'')}>{i+1}</span><b>{s.title}</b><span className="status-tag">{states[kind].text}</span></button>
         {shown&&<div className="evidence">
            {!result?.blockedBy&&<p>{result?.method==='cue'?'Expected phrase found · '+s.cue:states[kind].detail}</p>}
            {result?.note&&<blockquote>{result.note}</blockquote>}
            {result?.at&&<small>Last update · {fmt(result.at)}</small>}
            {tracing.warnings[i+1]?<p className="order-note">No completion report yet for {tracing.warnings[i+1].length===1?'step':'steps'} {tracing.warnings[i+1].join(', ')} when this report arrived.</p>:
             s.after.some(id=>output[graph.numbers[id]]?.status!=='done')&&kind==='done'&&<p>One or more prerequisites have no completion report.</p>}
            {s.cue&&result?.method!=='cue'&&<p>Expected output · {s.cue}</p>}
            {s.text&&<details><summary>Step instruction</summary><p>{s.text}</p></details>}
            {editable&&!run?.active&&<button className="link edit-evidence" onClick={()=>onExit(s.id)}><Pencil/>Edit this step</button>}
         </div>}
        </div>
      })}
     </div>
     {run?.events.length>0&&<details><summary>Timeline · {run.events.length} events</summary>
       {run.events.map((v,i)=><div className="timeline" key={i}><b>Step {v.step} · {states[v.status].text}</b><small>{fmt(v.at)}</small></div>)}
     </details>}
     {run?.active?<button className="border full" disabled={busy} onClick={()=>exec(async()=>{
       update(await command('stop',{id:run.id}));await refresh()
     })}><Square/>{doc.subagents?'Stop dispatch':'Stop listening'}</button>:<button className="border full" onClick={back}>{view==='review'?'Edit result':'New run'}</button>}
     {doc.subagents&&run?.active&&<small>Stopping dispatch revokes the token. Cancel already running workers in your agent.</small>}
     {run&&!run.active&&<button className="link danger" disabled={busy} onClick={()=>{if(!confirm){setConfirm(true);return}
      exec(async()=>{await command('delete',{id:run.id});await refresh();back();notify('Run removed')})
     }}><Trash2/>{confirm?'Confirm deleting this run':'Delete run'}</button>}
    </>}
   </div>
 </aside>
}
