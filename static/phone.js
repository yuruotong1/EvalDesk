// The phone has no access to the editor, local library or agent controls.
'use strict'
const $=selector=>document.querySelector(selector)
const zh=navigator.language.toLowerCase().startsWith('zh')
const t=(en,cn)=>zh?cn:en
const words={
  pair:t('Pair with your computer','连接电脑'),
  help:t('Keep both devices on the same trusted Wi-Fi. Enter the code shown under Phone in EvalDesk.','请将手机和电脑连接到同一个可信 Wi-Fi，输入电脑端 EvalDesk 的 Phone 窗口中显示的配对码。'),
  code:t('8-digit pairing code','8 位配对码'),
  connect:t('Connect','连接'),
  readonly:t('Read only','只读'),
  footer:t('Manage this view in Phone on your computer.','在电脑端点 Phone 即可管理分享。'),
  ready:t('Ready','可执行'),assigned:t('Assigned','已分配'),running:t('Running','执行中'),
  done:t('Done','已完成'),skipped:t('Skipped','已跳过'),failed:t('Failed','失败'),
  stopped:t('Stopped','已停止'),waiting:t('Waiting','等待中')
}
document.documentElement.lang=zh?'zh-CN':'en'
for(const el of document.querySelectorAll('[data-i18n]'))el.textContent=words[el.dataset.i18n]
function item(tag,cls='',text=''){
  const el=document.createElement(tag)
  if(cls)el.className=cls
  el.textContent=text
  return el
}
function show(section){
  for(const el of document.querySelectorAll('main > section'))el.hidden=el.id!==section
}
function message(title,body=''){
  $('#message h1').textContent=title
  $('#message p').textContent=body
  show('message')
}
function connection(label,online=false){
  $('#connection').textContent=label
  $('#connection').classList.toggle('online',online)
}
function format(at){
  return new Date(at).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})
}
function syncToggle(){
  const closed=$('#steps details:not([open])')
  $('#toggle').textContent=closed?t('Expand all','全部展开'):t('Collapse all','全部收起')
}
$('#toggle').onclick=()=>{
  const expand=!!$('#steps details:not([open])')
  for(const el of document.querySelectorAll('#steps details'))el.open=expand
  syncToggle()
}

function render(view,remaining){
  const steps=view.steps
  $('#title').textContent=view.title
  $('#heading').textContent=t(steps.length+' step'+(steps.length===1?'':'s'),steps.length+' 个步骤')
  $('#until').textContent=t('Access until ','有效至 ')+format(Date.now()+remaining*1000)
  $('#steps').replaceChildren()
  $('#meter').replaceChildren()
  $('#meter').classList.toggle('dense',steps.length>24)
  const groups=new Map()
  for(const s of steps){
    const key=s.after.join(',')
    groups.set(key,(groups.get(key)||0)+1)
  }
  for(const s of steps){
    const card=item('li')
    const parallel=groups.get(s.after.join(','))>1
    if(parallel){
      card.classList.add('parallel')
      const sibling=node=>node&&node.after.join(',')===s.after.join(',')
      if(sibling(steps[s.step-2]))card.classList.add('above')
      if(sibling(steps[s.step]))card.classList.add('below')
    }else if(s.after.includes(s.step-1))card.classList.add('linked')
    const expand=!!(s.instruction||s.expected)
    const head=item(expand?'summary':'div','step-head')
    const label=item('span','label'),meta=item('span','meta')
    const name=item('span','name',s.title)
    name.dir='auto'
    const tags=[]
    if(s.background)tags.push(t('Background','后台'))
    if(parallel)tags.push(t('Parallel','并行'))
    if(s.after.length>1)tags.push(t('Join','汇合'))
    if(s.after.length)tags.push(t('After '+s.after.join(', '),'依赖 '+s.after.join('、')))
    else tags.push(t('Start','起点'))
    meta.append(item('span','state'),item('span','relation',tags.join(' · ')))
    label.append(name,meta)
    head.append(item('span','number',s.step),label)
    if(expand){
      const details=item('details')
      const body=item('div','body',s.instruction)
      body.dir='auto'
      if(s.expected)body.append(item('span','expected',t('Expected output · ','预期输出 · ')+s.expected))
      details.append(head,body)
      details.ontoggle=syncToggle
      card.append(details)
    }else card.append(head)
    $('#steps').append(card)
    $('#meter').append(item('i'))
  }
  $('#toggle').hidden=!$('#steps details')
  syncToggle()
}

function progress(run){
  const cards=$('#steps').children
  const states=run?.statuses||[]
  const total=cards.length,counts={}
  for(let i=0;i<total;i++){
    const status=states[i]||''
    counts[status]=(counts[status]||0)+1
    cards[i].dataset.status=status
    cards[i].querySelector('.state').textContent=words[status]||''
    $('#meter').children[i].dataset.status=status
  }
  const done=counts.done||0,finished=done+(counts.skipped||0)+(counts.failed||0)
  $('#run').textContent=!run?t('Workflow preview','流程预览'):run.active?t('Live progress','实时进度'):
    counts.failed?t('Run failed','运行失败'):counts.stopped?t('Run stopped','运行已停止'):
    counts.skipped?t('Finished with skips','部分步骤已跳过'):t('Completed','已完成')
  $('#count').textContent=run?finished+' / '+total:''
  $('#summary').textContent=run?
    [t('Started ','开始于 ')+format(run.created*1000),...['running','ready','assigned','done','failed','skipped'].filter(s=>counts[s]).map(s=>counts[s]+t(' ',' 个')+words[s])].join(' · '):
    t('Start a live run in Monitor on your computer to follow it here.','在电脑端 Monitor 中启动实时任务，即可在这里查看进度。')
  const focus=['running','assigned','ready','failed'].find(s=>counts[s])
  const jump=$('#jump')
  jump.hidden=total<=6||!focus
  if(!jump.hidden){
    const n=states.indexOf(focus)
    jump.textContent=t('Go to step '+(n+1),'定位到第 '+(n+1)+' 步')+' · '+words[focus]
    jump.onclick=()=>cards[n].scrollIntoView({block:'center'})
  }
}

const storageKey='evaldesk.phone'
let token='',timer,expiry,request=0,lastProgress='',loaded=false
function remember(value){
  token=value
  try{
    if(value)sessionStorage.setItem(storageKey,value)
    else sessionStorage.removeItem(storageKey)
  }catch{} // A private tab can still use the in-memory token.
}
function resetView(){
  loaded=false
  lastProgress=''
  $('#title').textContent=''
  $('#steps').replaceChildren()
  $('#meter').replaceChildren()
  $('#jump').hidden=true
  $('#jump').onclick=null
  $('#run').textContent=$('#summary').textContent=$('#count').textContent=''
  $('#workflow').hidden=true
}
function end(){
  ++request
  clearTimeout(timer)
  clearTimeout(expiry)
  remember('')
  resetView()
  connection(t('Disconnected','已断开'))
  message(t('Phone access ended','分享已结束'),t('Open Phone in EvalDesk on your computer and scan a new code.','请在电脑端打开 Phone，重新生成二维码并扫码。'))
}
async function post(path,body){
  const headers={'Content-Type':'application/json','X-EvalDesk':'1'}
  if(path==='/view')headers.Authorization='Bearer '+token
  const controller=new AbortController()
  const timeout=setTimeout(()=>controller.abort(),6000)
  try{
    const response=await fetch(path,{method:'POST',headers,body:JSON.stringify(body),
      signal:controller.signal,cache:'no-store',redirect:'error',credentials:'omit'})
    if(response.status===410||response.status===403)return {error:response.status}
    if(!response.ok)throw Error()
    return await response.json()
  }finally{clearTimeout(timeout)}
}
async function poll(){
  clearTimeout(timer)
  if(document.hidden||!token)return
  const id=++request
  try{
    const result=await post('/view',{full:!loaded,wait:loaded})
    if(id!==request)return
    if(result.error||!result.remaining)return end()
    if(!loaded){
      render(result.view,result.remaining)
      loaded=true
      clearTimeout(expiry)
      expiry=setTimeout(end,result.remaining*1000)
    }
    const key=JSON.stringify(result.progress)
    if(lastProgress!==key){progress(result.progress);lastProgress=key}
    connection(t('Connected','已连接'),true)
    show('workflow')
  }catch{
    if(id!==request)return
    resetView()
    connection(t('Offline','连接中断'))
    message(t('Reconnecting…','正在重连…'),t('Check Wi-Fi and keep your computer awake. If sharing stopped, scan a new code.','请检查 Wi-Fi 并保持电脑唤醒。如果分享已停止，请重新扫码。'))
  }
  timer=setTimeout(poll,loaded?120:3000)
}
async function pair(code){
  connection(t('Connecting…','正在连接…'))
  $('#connect').disabled=true
  $('#error').textContent=''
  try{
    const result=await post('/pair',{code})
    if(result.error===410)return end()
    if(result.error){
      $('#error').textContent=t('Check the code on your computer.','请核对电脑上的配对码。')
    }else{
      remember(result.token)
      $('#code').value=''
      show('')
      return poll()
    }
  }catch{
    $('#error').textContent=t('Check your Wi-Fi and the code on your computer.','请检查 Wi-Fi 和电脑上的配对码。')
  }finally{$('#connect').disabled=false}
  connection('')
  show('pair')
  $('#code').select()
}
$('form').onsubmit=e=>{e.preventDefault();pair($('#code').value)}
function conceal(){
  ++request
  clearTimeout(timer)
  resetView()
}
document.addEventListener('visibilitychange',()=>{
  if(document.hidden)conceal()
  else if(token)poll()
})
window.addEventListener('pagehide',conceal)
window.addEventListener('pageshow',e=>{if(e.persisted&&token)poll()})
window.addEventListener('online',()=>{if(token)poll()})

const qr=location.hash.slice(1)
if(qr)history.replaceState(null,'','/')
if(/^[a-zA-Z0-9_-]{43}$/.test(qr)){
  remember('')
  pair(qr)
}else{
  try{token=sessionStorage.getItem(storageKey)||''}catch{}
  if(token)poll()
  else show('pair')
}
