'use strict'

// GitHub requests and retries stay in the service. A tab sees only verified updates.
;(()=>{
 const $=id=>document.getElementById(id)
 const dialog=$('updates-dialog'),toggle=$('update-auto'),check=$('update-check'),restart=$('update-restart')
 const notice=$('update-notice'),apply=$('update-apply')
 const tab=crypto.randomUUID(),{api,toast}=window.ED
 const disabled={
   checkout:'Development checkout. Start with --auto-update to run published versions, or use a release download.',
   offline:'Updates are disabled for this session. Start without --no-update or EVALDESK_NO_UPDATE=1 to enable them.',
   unsupported:'This platform has no matching portable build. Use the Python download for automatic updates.',
   unavailable:'The local update folder is unavailable. You can keep working in this version.'
 }
 let status,initial,later='',submitting=false,error='',timer,sequence=0
 let lastBusy=false,reportedAt=0,reporting=false,activityTimer
 function unsaved(){
   if(document.querySelector('#modal[open],.shade,.designer[aria-busy="true"],[data-unsaved],[data-result]'))return true
   try{return Object.keys(sessionStorage).some(key=>key.startsWith('evaldesk.canvas.draft.')||key.startsWith('flow.entry.'))}
   catch{return true}
 }
 function render(){
   const s=status
   if(!s)return
   const available=s.channel==='release',switching=s.phase==='restarting',changed=s.version!==initial
   const dirty=unsaved(),ready=s.phase==='ready'&&!changed
   const blocked=switching||submitting||changed
   let badge='Updates'
   let note=s.automatic?'EvalDesk will let you know when an update is ready.':
       'Automatic updates are off. Choose Check now to look for a new release.'
   if(!available){badge=s.channel==='checkout'?'Development':'Updates off';note=disabled[s.channel]}
   else if(s.failed){badge='Restored';note='Version '+s.failed+' could not start. The previous version was restored. You can retry the update.'}
   if(ready){
     badge='Update ready'
     note='Version '+s.pending+' is ready to install. '+(dirty?'Save your drafts and finish reviewing any pasted results first.':'Restart to update in place. Your skills and settings will stay on this computer.')
   }
   if(switching){badge='Restarting…';note='Restarting EvalDesk. This tab will reconnect automatically.'}
   if(changed){badge='Updated';note='EvalDesk has updated. Save drafts and finish reviewing any pasted results to reload this tab.'}
   $('updates').dataset.state=s.phase
   $('app-version').textContent='v'+s.version
   $('update-badge').textContent=badge
   $('update-version').textContent='EvalDesk v'+s.version
   $('update-checked').textContent=available?'Stable releases · GitHub':'Local workspace'
   $('update-status').textContent=note
   $('update-controls').hidden=!available
   toggle.disabled=blocked
   if(!submitting)toggle.checked=s.automatic
   check.hidden=!available||!!s.pending||changed
   check.disabled=blocked
   check.textContent=s.failed?'Retry update':'Check now'
   restart.hidden=!s.pending||changed
   restart.disabled=apply.disabled=blocked||dirty
   $('update-error').hidden=!error
   $('update-error').textContent=error
   notice.hidden=!ready||later===s.pending||dialog.open
   if(ready){
     $('ready-title').textContent='EvalDesk v'+s.pending+' is ready'
     $('ready-message').textContent=dirty?'Save drafts and finish reviewing pasted results before restarting.':
       'Restart to install the update. Your skills and settings will be kept.'
   }
 }
 async function activity(){
   if(status?.channel!=='release'||submitting||reporting||status.phase==='restarting')return
   const busy=unsaved()
   if(busy===lastBusy&&(!busy||Date.now()-reportedAt<30000))return
   reporting=true
   try{
     await api('updates',{action:'activity',tab,busy})
     lastBusy=busy
     reportedAt=Date.now()
   }catch{}finally{reporting=false}
 }
 function reportChanges(){
   clearTimeout(activityTimer)
   activityTimer=setTimeout(()=>{activity();if(status?.pending)render()},100)
 }
 function schedule(delay){
   clearTimeout(timer)
   timer=setTimeout(()=>read(),delay??(status?.phase==='restarting'?750:status?.pending||dialog.open?3000:20000))
 }
 async function read(data){
   if(submitting)return
   const id=++sequence
   if(data){submitting=true;error='';render()}
   let retry
   try{
     const next=await api('updates',data)
     if(id!==sequence)return
     initial??=next.version
     if(next.pending!==status?.pending)error=''
     status=next
     if(next.version!==initial&&!unsaved()){
       try{sessionStorage.setItem('evaldesk.updated',next.version)}catch{}
       location.reload()
       return
     }
     if(data?.action==='check'){
       dialog.close()
       toast('You’ll be notified when a new version is ready.')
     }
     if(data?.action==='restart'&&!dialog.open)dialog.showModal()
   }catch(e){
     if(id!==sequence)return
     if(data){
       error=e instanceof TypeError?'Cannot reach the local app. Please try again.':e.message
       if(!dialog.open)toast(error)
     }
     retry=status?.pending?1000:10000
   }finally{
     if(id===sequence){
       submitting=false
       render()
       activity()
       schedule(retry)
     }
   }
 }
 new MutationObserver(reportChanges).observe($('skill'),{subtree:true,attributes:true,childList:true,
   attributeFilter:['data-unsaved','data-result','aria-busy']})
 document.addEventListener('input',reportChanges)
 document.addEventListener('visibilitychange',()=>document.hidden?activity():read())
 window.addEventListener('pagehide',e=>{
   if(!e.persisted&&lastBusy)fetch('/api/updates',{method:'POST',keepalive:true,
     headers:{'X-EvalDesk':'1','Content-Type':'application/json'},
     body:JSON.stringify({action:'activity',tab,busy:false})}).catch(()=>{})
 })
 $('updates').onclick=()=>{error='';dialog.showModal();render();read()}
 dialog.onclose=render
 toggle.onchange=()=>read({action:'automatic',enabled:toggle.checked})
 check.onclick=()=>read({action:'check'})
 restart.onclick=apply.onclick=()=>read({action:'restart',version:status.pending,tab,busy:unsaved()})
 $('update-later').onclick=()=>{
   later=status.pending
   try{sessionStorage.setItem('evaldesk.later',later)}catch{}
   render()
 }
 try{
   later=sessionStorage.getItem('evaldesk.later')||''
   const updated=sessionStorage.getItem('evaldesk.updated')
   if(updated)toast('Updated to EvalDesk v'+updated)
   sessionStorage.removeItem('evaldesk.updated')
 }catch{}
 read()
})()
