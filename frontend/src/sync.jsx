import React, {useEffect, useRef, useState} from 'react'
import {AlertCircle, Check, Loader2, RefreshCw, X} from 'lucide-react'

const statuses={ready:'', identical:'Same file', synced:'Synced', pending:'Update needed',
                conflict:'Conflict', blocked:'In use', error:'Unavailable'}
const linked=rows=>rows.filter(row=>row.enabled)
export const syncIssue=links=>links.some(row=>row.state!=='synced')
export function syncMessage(links){
 const count=links.filter(row=>row.state==='synced').length
 if(count!==links.length)return 'Synced to '+count+' of '+links.length+' destinations. Open Sync to review.'
 return 'Synced to '+count+(count===1?' destination':' destinations')
}

export function SyncDialog({raw,dirty,close,onLinks,saveFirst}){
 const ref=useRef()
 const [rows,setRows]=useState([]),[selected,setSelected]=useState([]),[replace,setReplace]=useState({})
 const [loading,setLoading]=useState(!!raw),[sending,setSending]=useState(false),[error,setError]=useState('')
 const {api,toast,refresh}=window.ED
 const request={id:raw?.name,digest:raw?.digest}
 const active=linked(rows)
 const needsConfirm=rows.some(r=>selected.includes(r.id)&&r.state==='conflict'&&!r.enabled&&!replace[r.id])
 const backups=rows.filter(r=>r.backup)
 useEffect(()=>{
   ref.current.showModal()
   if(raw)load()
 },[])
 async function load(){
   setLoading(true);setError('')
   try{
     const result=await api('sync',{...request,action:'status'})
     setRows(result)
     setSelected(linked(result).map(r=>r.id))
     setReplace({})
     onLinks(linked(result))
   }catch(e){setError(e.message)}
   finally{setLoading(false)}
 }
 function toggle(id,enabled){
   setSelected(enabled?[...selected,id]:selected.filter(key=>key!==id))
   if(!enabled)confirmReplace(id,null)
 }
 function confirmReplace(id,digest){
   const next={...replace}
   if(digest)next[id]=digest
   else delete next[id]
   setReplace(next)
 }
 async function submit(event){
   event.preventDefault()
   if(!raw){close();saveFirst();return}
   setSending(true);setError('')
   try{
     const result=await api('sync',{...request, action:'apply', targets:selected,
                                  previous:active.map(r=>r.id),replace})
     setRows(result);setReplace({})
     const links=linked(result)
     onLinks(links)
     refresh()
     if(result.some(r=>selected.includes(r.id)&&r.state!=='synced')){
       setError('Some files could not be synced. Review the marked destinations below.')
     }else{
       toast(links.length?syncMessage(links):'Sync stopped. Local files kept.')
       if(!result.some(r=>r.backup))close()
     }
   }catch(e){setError(e.message)}
   finally{setSending(false)}
 }
 return <dialog ref={ref} className="sync-dialog" aria-labelledby="sync-title"
    onCancel={e=>{e.preventDefault();if(!sending)close()}}>
   <form onSubmit={submit}>
     <div className="modal-head row">
       <RefreshCw size={18}/><h2 id="sync-title">Sync to agents</h2>
       <button type="button" className="icon push" aria-label="Close sync" disabled={sending} onClick={close}><X/></button>
     </div>
     <div className="modal-body">
       {!raw?<p>Save this skill to your library first. Then choose which agents on this computer will receive updates.</p>:<>
         <p>Sync the saved <b>SKILL.md</b> now and update it automatically each time you save in EvalDesk.</p>
         {dirty&&<p className="sync-notice">You have unsaved edits. Only the last saved version will be sent.</p>}
         {error&&<p role="alert" className="sync-notice">{error}</p>}
         {backups.map(r=><p className="sync-backup" key={r.id}>Backup saved at <code>{r.backup}</code></p>)}
         <div className="row sync-caption">
           <h3>Local destinations</h3>
           <button type="button" className="link push" disabled={loading||sending} onClick={load}>
             <RefreshCw className={loading?'busy':''}/>Check again
           </button>
         </div>
         {loading?<small role="status">Checking local folders…</small>:
           <div className="sync-list">
           {rows.map(r=>{
             const checked=selected.includes(r.id)
             const unavailable=r.state==='blocked'||r.state==='error'&&!r.enabled
             const conflict=r.state==='conflict'
             const warning=conflict||r.state==='error'||r.state==='pending'
             return <div key={r.id} className={'sync-target'+(checked?' picked':'')}>
               <label className="row">
                 <input type="checkbox" aria-label={r.label} checked={checked}
                   disabled={sending||unavailable&&!checked} onChange={e=>toggle(r.id,e.target.checked)}/>
                 <span className="sync-info">
                   <span className="row">{r.label}
                     {r.state!=='ready'&&<span className={'sync-state push '+r.state}>
                       {r.state==='synced'?<Check/>:warning?<AlertCircle/>:null}{statuses[r.state]}
                     </span>}
                   </span>
                   <code>{r.path}</code>
                   {r.message&&<small>{r.message}</small>}
                 </span>
               </label>
               {checked&&conflict&&<label className="row sync-confirm">
                  <input type="checkbox" disabled={sending} checked={!!replace[r.id]}
                    onChange={e=>confirmReplace(r.id,e.target.checked?r.localDigest:null)}/>
                  Back up and replace this local file
               </label>}
             </div>
           })}
           </div>}
         <small>Uncheck a destination to stop updates and keep its files. Scripts and other resources stay untouched.</small>
       </>}
     </div>
     <div className="modal-foot row">
       {raw&&<small>{selected.length} selected</small>}
       <button type="button" className="border push" disabled={sending} onClick={close}>{backups.length?'Done':'Cancel'}</button>
       <button className="primary" disabled={loading||sending||needsConfirm||raw&&!selected.length&&!active.length}>
         {sending&&<Loader2 className="busy"/>}{!raw?'Save & continue':!selected.length?'Stop sync':active.length?'Sync now':'Enable sync'}
       </button>
     </div>
   </form>
 </dialog>
}
