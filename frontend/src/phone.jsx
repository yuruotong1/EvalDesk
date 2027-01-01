import React,{useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {QRCodeSVG} from 'qrcode.react'
import {Check,ChevronRight,LoaderCircle,Smartphone,Wifi,X} from 'lucide-react'
import {checkDoc,index,scopeOf} from './model.js'
import {taskPlan} from './delegation.js'
import './phone.css'

const clock=seconds=>new Date(seconds*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})

export function Phone({api,doc,origin,canMonitor,edited}){
 const [open,setOpen]=useState(false),[session,setSession]=useState(null)
 const [busy,setBusy]=useState(false),[error,setError]=useState('')
 const [address,setAddress]=useState(''),[include,setInclude]=useState(false)
 const [checking,setChecking]=useState(true),[manual,setManual]=useState(false)
 const dialog=useRef(null),request=useRef(0)
 const active=session?.active,paired=session?.paired
 const problem=edited?'Apply your Markdown changes on the canvas before sharing.':
   !canMonitor?'Open a canvas skill or make an editable copy to share its steps.':''
 useEffect(()=>{
   if(busy)return
   let timer
   const refresh=async()=>{
     clearTimeout(timer)
     const id=++request.current
     try{
       const status=await api('phone')
       if(id!==request.current)return
       setSession(status)
       if(status.active)timer=setTimeout(refresh,open&&!status.paired?1600:5000)
     }catch{
       if(id===request.current&&open)setError('Could not check phone access. Reopen this dialog to retry.')
     }
   }
   refresh()
   window.addEventListener('focus',refresh)
   return ()=>{++request.current;clearTimeout(timer);window.removeEventListener('focus',refresh)}
 },[open,busy])
 useEffect(()=>{
   if(!open)return
   const modal=dialog.current
   modal.showModal()
   return ()=>modal.close()
 },[open])
 useEffect(()=>{
   if(!open||active||problem)return
   let ignore=false
   setChecking(true)
   api('phone',{action:'address'}).then(r=>{if(!ignore){setAddress(r.address);setManual(!r.address)}})
     .catch(()=>{if(!ignore){setAddress('');setManual(true)}})
     .finally(()=>{if(!ignore)setChecking(false)})
   return ()=>{ignore=true}
 },[open,active,problem])
 function close(){setOpen(false);setError('');setInclude(false)}
 async function change(e){
   e.preventDefault()
   if(busy)return
   setBusy(true);setError('')
   try{
     if(active){
       setSession(await api('phone',{action:'stop'}))
       close()
     }else{
       checkDoc(doc)
       const scope=await scopeOf(doc,origin)
       const plan=taskPlan(index(doc))
       if(!include)for(const step of plan){step.instruction='';step.expected=''}
       setSession(await api('phone',{action:'start',scope,title:doc.title,plan,address:address.trim(),include}))
     }
   }catch(e){setError(e.message)}
   finally{setBusy(false)}
 }
 return <>
   <button className={'border phone-trigger'+(active?' sharing':'')} aria-haspopup="dialog"
     aria-label="View on phone" title={active?'Manage phone access · '+session.title:'View on phone'}
     onClick={()=>setOpen(true)}>
     <Smartphone/><span>Phone</span>{active&&<i/>}
   </button>
   {open&&createPortal(<dialog ref={dialog} className="phone-dialog" aria-labelledby="phone-title"
      onCancel={e=>{e.preventDefault();if(!busy)close()}}>
    <form onSubmit={change}>
     <div className="modal-head row">
       <Smartphone size={19}/><h2 id="phone-title">View on phone</h2>
       <button type="button" className="icon push" aria-label="Close phone view" onClick={close} disabled={busy}><X/></button>
     </div>
     <div className="modal-body">
       {!session?<p>Checking phone access…</p>:active?<Session session={session}/>:problem?<p>{problem}</p>:<>
         <div className="phone-summary">
           <strong>{doc.title}</strong>
           <small>Read only · {doc.steps.length} {doc.steps.length===1?'step':'steps'} · One phone for 30 minutes</small>
         </div>
         <p>See the step titles, dependencies and latest run status for this version. Later edits stay on the computer.</p>
         <label className="row phone-include">
           <input type="checkbox" checked={include} onChange={e=>setInclude(e.target.checked)}/>
           Include step instructions and expected outputs
         </label>
         <div className="phone-wifi">
           <Wifi size={18}/><p>Use the same trusted Wi-Fi on both devices. This local HTTP connection is unencrypted. Keep sensitive details private.</p>
         </div>
         {!checking&&<details className="phone-address" open={manual} onToggle={e=>setManual(e.currentTarget.open)}>
           <summary><ChevronRight size={15}/>Computer address {address&&<code>{address}</code>}</summary>
           <label>Wi-Fi IPv4 address
             <input type="text" inputMode="decimal" value={address} autoComplete="off" spellCheck={false}
               placeholder="192.168.1.12" onChange={e=>setAddress(e.target.value)}/>
           </label>
           <small>Use this computer’s Wi-Fi address if a VPN or another adapter is selected.</small>
         </details>}
       </>}
       {error&&<p className="alert" role="alert">{error}</p>}
     </div>
     <div className="modal-foot row">
       {active?<><button className="border danger" disabled={busy}>Stop sharing</button>
         <button type="button" className="primary push" onClick={close} disabled={busy}>{paired?'Done':'Keep sharing'}</button></>:
       <><button type="button" className="border push" onClick={close} disabled={busy}>Close</button>
       {!problem&&<button className="primary" disabled={!session||busy||checking||!address.trim()}>
         {busy&&<LoaderCircle className="busy"/>}Show QR code</button>}</>}
     </div>
    </form>
   </dialog>,document.body)}
 </>
}

function Session({session:s}){
 return <>
   <div className="phone-summary">
     <strong>{s.title}</strong>
     <small>Read only · {s.include?'Instructions included':'Titles and progress only'}</small>
   </div>
   {s.paired?<div className="phone-connected" role="status">
     <span><Check size={25}/></span><h3>Phone connected</h3>
     <p>{s.peer} · Access ends at {clock(s.expires)}</p>
   </div>:<>
     <div className="phone-qr">
       <QRCodeSVG value={s.url+'#'+s.qr} title="Single-use phone pairing link" size={198}
         marginSize={4} level="M" fgColor="#151729"/>
       <strong>Scan with your phone’s camera</strong>
       <small>Same Wi-Fi · Scan by {clock(s.expires)}</small>
     </div>
     <div className="phone-fallback">
       <small>Or open <code>{s.url}</code> on your phone</small>
       <span>Pairing code <b>{s.pin.slice(0,4)} {s.pin.slice(4)}</b></span>
     </div>
   </>}
   <small>Keep EvalDesk running and this computer awake. Closing this dialog keeps sharing on.</small>
 </>
}
