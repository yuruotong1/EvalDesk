import React,{useEffect,useMemo,useRef} from 'react'
import {Check,ChevronDown,Clipboard,GitFork,GitMerge,Play,Radio,X} from 'lucide-react'
import {language} from './model.js'
import {dispatchGroups,invokeSkill,taskPlan,workerBrief} from './delegation.js'

export function AgentPlan({doc,info,active,select,editable,toggle,copy,installed,monitor,exit}){
 const groups=useMemo(()=>dispatchGroups(taskPlan(info)),[info])
 const zh=language(doc)
 const body=useRef(null)
 const number=info.numbers[active]
 useEffect(()=>{
   if(number)body.current?.querySelector('[data-agent="'+number+'"]')?.scrollIntoView({block:'nearest'})
 },[number])
 return <aside className="inspector agent-plan" aria-label="Subagent plan">
   <div className="inspect-head">
     <h2>Dispatch plan</h2>
     <button className="icon push" aria-label="Close plan" onClick={()=>exit()}><X/></button>
   </div>
   <div className="inspect-body" ref={body}>
     <div className="plan-setting">
       <label className="switch-row"><input type="checkbox" role="switch" checked={!!doc.subagents}
         disabled={!editable} onChange={e=>toggle(e.target.checked)}/>One subagent per step</label>
       <p>{doc.subagents?'The main agent launches ready steps together and checks each result before passing it on.':
       'This skill lets the host choose how to execute steps. Enable delegation to require separate workers.'}</p>
     </div>
     {doc.subagents&&<>
       <div className="plan-groups">
         {groups.map(({after,tasks})=>{
           const Icon=!after.length?Play:after.length>1?GitMerge:Check
           return <section className="plan-group" key={after.join(',')||'start'}>
             <div className="row plan-condition">
               <Icon size={15}/>
               <h3>{after.length?'After '+after.join(' + '):'Start'}</h3>
               {tasks.length>1&&<span className="push"><GitFork size={13}/>Parallel × {tasks.length}</span>}
             </div>
             {tasks.map(task=>{
               const id=info.steps[task.step-1].id,selected=id===active
               return <div className={'plan-step'+(selected?' selected':'')} data-agent={task.step} key={id}>
                 <button className="full" aria-expanded={selected} onClick={()=>select(selected?null:id)}>
                   <span className="tiny-number">{task.step}</span><span>{task.title||'Untitled step'}</span><ChevronDown size={15}/>
                 </button>
                 {selected&&<div className="plan-brief">
                   <p>{task.instruction||'Use the step title as the instruction.'}</p>
                   {task.expected&&<p><b>Expected output</b> · {task.expected}</p>}
                   {task.background&&<small>Background · dependents still wait for this result.</small>}
                   <div className="row wrap">
                     <button className="link" onClick={()=>copy(workerBrief(task,zh))}><Clipboard/>Copy brief</button>
                     {editable&&<button className="link push" onClick={()=>exit(id)}>Edit step</button>}
                   </div>
                 </div>}
               </div>
             })}
           </section>
         })}
       </div>
       <small>Each group waits only for the steps it lists. If a step fails, unrelated branches can continue.</small>
     </>}
   </div>
   {doc.subagents&&<div className="plan-footer">
     <small>Requires a host that can launch subagents. If unavailable, the main agent must stop and explain.</small>
     {installed&&<button className="border full" onClick={()=>copy(invokeSkill(doc.name,zh))}><Clipboard/>Copy request for installed skill</button>}
     <button className="primary full" onClick={monitor}><Radio/>Open live monitor</button>
   </div>}
 </aside>
}
