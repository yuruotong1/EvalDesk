import { index, language, markdown } from './model.js'
import {liveRequest} from './delegation.js'
export const states={
  ready:{text:'Ready',detail:'All prerequisite results have been reported. Waiting for a free worker slot.',dispatch:true},
  waiting:{text:'Waiting',detail:'One or more prerequisite results are still outstanding.',dispatch:true},
  assigned:{text:'Assigned',detail:'The main agent has claimed this step. No worker start has been reported yet.',dispatch:true},
  done:{text:'Done',detail:'The run reported completion.'},
  skipped:{text:'Skipped',detail:'The run explicitly reported that this step was skipped.'},
  failed:{text:'Failed',detail:'The run reported a failed attempt.'},
  running:{text:'Running',detail:'The run reported that this step started.'},
  possible:{text:'Possible',detail:'Matching text was found. It does not prove the step ran.'},
  unknown:{text:'Unconfirmed',detail:'No clear evidence for this step. The output may omit intermediate work.'}
}
const statusOf=text=>{
 const s=text.trim().toLowerCase()
 if(/^(?:未执行|未做|没有执行|未运行|跳过|已跳过|略过|skipped|skip|not run|not executed)(?:$|[，,。：:、\s.;；-])/.test(s))return 'skipped'
 if(/^(?:失败|已失败|执行失败|报错|failed|failure|error)(?:$|[，,。：:、\s.;；-])/.test(s))return 'failed'
 if(/^(?:已开始|执行中|进行中|正在执行|running|started|in progress)(?:$|[，,。：:、\s.;；-])/.test(s))return 'running'
 if(/^(?:完成|已执行|已完成|成功|执行成功|done|completed|passed|success)(?:$|[，,。：:、\s.;；-])/.test(s))return 'done'
 return ''
}
const normalize=s=>s.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,'')
function terms(s){
 const out=new Set()
 for(const m of s.normalize('NFKC').toLowerCase().matchAll(/[\p{Script=Han}]{3,}|[a-z0-9]{4,}/gu)){
    const word=m[0]
    if(/^[a-z0-9]/.test(word)){
      if(!/^(that|please|from|with|into|step|after|then|user|your|this|when|before|result|output|write|text|input|must|only|keep|check|should|will|next|done)$/.test(word))out.add(word)
    }else for(let i=0;i<word.length-2;i++)out.add(word.slice(i,i+3))
 }
 return out
}
export function infer(doc,answer){
 const {steps}=index(doc)
 const found={},names=steps.map(s=>normalize(s.title))
 const cues=steps.map(s=>normalize(s.cue||''))
 const inputLines=new Set(markdown(doc).split('\n').map(x=>x.trim()))
 const uniqueCues=cues.map((cue,i)=>cue.length>=2&&cues.indexOf(cue)===i&&cues.lastIndexOf(cue)===i)
 const termSets=steps.map(s=>terms(s.title+' '+s.text.slice(0,1200)))
 const uses=new Map()
 for(const set of termSets)for(const t of set)uses.set(t,(uses.get(t)||0)+1)
 const useful=termSets.map(set=>[...set].filter(t=>uses.get(t)===1))
 const best=new Array(steps.length).fill(0)
 const namesSeen=new Map()
 names.forEach(n=>namesSeen.set(n,(namesSeen.get(n)||0)+1))
 const lookup=new Map()
 useful.forEach((words,i)=>words.forEach(w=>lookup.set(w,i)))
 const rows=answer.trim().split(/\r?\n/).filter(x=>x.trim()).flatMap(x=>x.match(/.{1,800}/gu)||[])
 let quoted=''
 for(const raw of rows){
   const fence=/^\s*(\x60{3,}|~{3,})/.exec(raw)
   if(fence){quoted=quoted?'':fence[1];continue}
   if(quoted||/^\s*>/.test(raw)||inputLines.has(raw.trim()))continue
   const line=raw.trim().replace(/^[\-*•]\s+/,'').replaceAll('**','')
   // Only dedicated markers or unambiguous step status lines count as reports.
   const marker=/^\[\[\s*(?:step\s*)?(\d{1,3})\s*[:：]\s*([^\]]{1,24})\s*\]\]\s*(.*)$/i.exec(line)
   const status=/^(?:第\s*(\d{1,3})\s*步|(?:step|步骤)\s*(\d{1,3})\b|\|\s*(\d{1,3})\s*\|)\s*[:：\s-]*([^|]+)/i.exec(line)
   const n=marker?Number(marker[1]):status?Number(status[1]||status[2]||status[3]):0
   const s=marker?statusOf(marker[2]):status?statusOf(status[4]):''
   if(s&&steps[n-1]){
     found[n]={step:n,status:s,note:(marker?.[3]||line).slice(0,320),method:'reported'}
     continue
   }
   if(marker||!line||/^(?:#{1,6}\s+\d+[.、]|接下来|下一步|计划|将要|即将|准备|打算|请先|待办|示例|我(?:们)?(?:会|将|打算|准备|计划)|待确认|建议先|请|后续|拟|example\b|TODO\b|(?:I|we)(?: will| plan|['’]ll)\b|will\b|plan to\b)/i.test(line))continue
   const plain=normalize(line)
   if(!plain)continue
   const weights={}
   for(const term of terms(line)){
     const i=lookup.get(term)
     if(i!==undefined)weights[i]=(weights[i]||0)+1
   }
   for(let i=0;i<steps.length;i++){
     if(found[i+1]?.method==='reported')continue
     const cue=cues[i]
     const direct=uniqueCues[i]&&plain.includes(cue)
     if(!direct&&/^#{1,6}\s/.test(line))continue
     const hit=names[i].length>=4&&namesSeen.get(names[i])===1&&plain.includes(names[i])
     const count=weights[i]||0
     if(!direct&&!hit&&count<Math.max(3,Math.ceil(Math.min(18,useful[i].length)*.28)))continue
     if(/(?:不会|暂未|无需|无须|不必|不打算|未核对|未做|没做|打算|尚未|未能|未执行|未进行|没有|无法|跳过|不含|未完成|失败|未提供|没提供|并未|未包含|未获取|\b(?:without|never|not|no|skipped|cannot|failed|missing|couldn['’]t|didn['’]t|won['’]t)\b)/i.test(line))continue
     const score=(direct?100:0)+(hit?5:0)+count
     if(score>best[i]){
        best[i]=score
        found[i+1]={step:i+1,status:'possible',note:line.slice(0,320),method:direct?'cue':'inferred'}
     }
   }
 }
 return found
}
export function latest(events,active=true,ready,steps=0){
 const result={}
 if(active&&ready){
   for(let n=1;n<=steps;n++)result[n]={step:n,status:ready.includes(n)?'ready':'waiting',method:'live'}
 }
 for(const e of events){
   const row={...e,method:'live'}
   if(e.blockedBy)row.note='Blocked by step '+e.blockedBy+'. EvalDesk did not dispatch this step.'
   if(!active&&['running','assigned'].includes(e.status)){
     row.status='unknown'
     row.note='The run closed without a final status for this step.'
   }
   result[e.step]=row
 }
 return result
}
export function counts(doc,results){
 const total=Object.fromEntries(Object.keys(states).filter(k=>!states[k].dispatch).map(k=>[k,0]))
 for(let i=1;i<=doc.steps.length;i++){
   const key=results[i]?.status||'unknown'
   total[key]=(total[key]||0)+1
 }
 return total
}
export function instructions(doc,live=null,origin=''){
 const zh=language(doc)
 if(live&&doc.subagents)return liveRequest(zh,live,origin)
 const task=markdown(doc)
 const notes=zh?[
   '## 本次执行回执',
   '按上面的步骤完成我的任务。仅报告实际进度，不要输出内部思考。如果缺少任务输入，先向我获取。',
   '在回答末尾逐行写 [[步骤编号:状态]] 和一句可核对的简短结果。步骤编号用阿拉伯数字，状态填 done、skipped、failed 或 running。无法确认的步骤不填。'
 ]:[
   '## Execution receipts for this run',
   'Use the steps above for my request. Report observable progress only, never private reasoning. Ask for missing task inputs first.',
   'End the answer with one line per reported step. Use [[number:status]] followed by a short verifiable result. Replace number with the step number and status with done, skipped, failed or running. Omit unknown steps.'
 ]
 if(live){
   notes.push(zh?'仅当你是这台电脑上的本地智能体且可以访问本机时，开始和结束每步时用下面的命令回报。将 step 和 status 换成真实的步骤编号与状态。只能向此回环地址发送编号和状态，不发送正文或用户数据。不可用时仅提供文本回执。':
    'Only on the same device, if local tools are available, report each step as it starts and ends. Replace step and status with actual values. Send only the step number and status to the loopback address. If unavailable, return text receipts only.')
   notes.push(`curl --noproxy '*' -fsS -H 'Content-Type: application/json' -H 'X-Flow-Token: ${live.token}' --data '{"run":"${live.id}","step":1,"status":"running"}' '${origin}/api/progress'`)
 }
 const request=doc.subagents?(zh?'请使用真实子 Agent 按以下流程执行，每个节点单独派发。':'Use real subagents for this workflow. Delegate each step separately.')+'\n\n':''
 return request+task+'\n'+notes.join('\n\n')
}

export const sampleResult=[
 '本次更新包含一项新增功能和一项修复。',
 '核对新增功能后，确认可以直接导出图片。',
 '[[1:done]] 已从发布记录整理出两项变更。',
 '[[3:skipped]] 没拿到复现记录，本次跳过。'
].join('\n')

// Compare reports with the declared dependencies. A late receipt can also
// explain apparent ordering errors, so report observations, never a verdict.
export function trace(doc,events){
 const {steps,numbers}=index(doc)
 const state={},warnings={},parallel=new Set()
 const concurrent=new Set(),waiting={}
 for(const event of events){
   const n=event.step,s=steps[n-1]
   if(!s)continue
   if(event.status==='running'||event.status==='done'){
     const missing=s.after.map(k=>numbers[k]).filter(i=>state[i]!=='done')
     if(missing.length&&!warnings[n])warnings[n]=missing
     if(event.status==='running'){
       for(const peer of concurrent)if(peer!==n&&state[peer]==='running'&&!missing.length&&!waiting[peer]){
          parallel.add([n,peer].sort((a,b)=>a-b).join(' + '))
       }
       waiting[n]=missing.length
     }
   }
   if(event.status==='running')concurrent.add(n)
   else concurrent.delete(n)
   state[n]=event.status
 }
 return {warnings,parallel:[...parallel]}
}
