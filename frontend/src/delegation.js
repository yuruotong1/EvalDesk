// The editor, the portable skill and live dispatch all use the canvas numbering.
export function taskPlan({steps,numbers}){
 return steps.map((s,i)=>({
   step:i+1,title:s.title.trim(),instruction:s.text.trim(),expected:s.cue?.trim()||'',
   after:s.after.map(id=>numbers[id]).sort((a,b)=>a-b),background:!!s.bg
 }))
}

// These are independent activation conditions, not global execution rounds.
export function dispatchGroups(plan){
 const groups=new Map()
 for(const node of plan){
   const key=node.after.join(',')
   if(!groups.has(key))groups.set(key,{after:node.after,tasks:[]})
   groups.get(key).tasks.push(node)
 }
 return [...groups.values()]
}

export const AGENT_MARKER='<!-- skill-subagents:v1 -->'
const END='<!-- /skill-subagents -->'
const zhRules=[
 '## 主 Agent 调度规则',
 '',
 '你是主 Agent。先确认任务输入，再按前置关系调度。每个编号节点必须用宿主的原生工具新建一个独立子 Agent，包括串行节点和汇合节点。若无法调用子 Agent，停止并说明限制，不得模拟执行或自行代做。',
 '',
 '- 同时启动所有就绪节点，再等待结果。并发槽位不足时排队，有空位就补上。每个节点只派发一次。',
 '- 每个子 Agent 只收到本节点的指令、预期输出、必要的用户要求和按编号标明的直接前置结果。要求它只执行这一步，返回可核验的产物或具体障碍，不再分派任务。',
 '- 子 Agent 返回后核验产物。只有全部直接前置节点成功，才能新建下游子 Agent。任一前置失败或跳过，阻止依赖它的节点，继续处理独立分支。后台任务也遵守这些规则。',
 '- 保留节点编号与实际子 Agent 的对应关系。所有分支结束后汇总交付，说明失败或被阻断的节点。',
 '',
 '### 派发条件',
 '',
 '每行独立判断。箭头左侧节点需全部成功，右侧节点应并行启动。',
 ''
]
const enRules=[
 '## Main agent orchestration',
 '',
 'Act as the main agent. Confirm the task inputs, then use the native delegation tool to launch one fresh subagent per numbered step, including serial and merge steps. If subagents are unavailable, stop and explain the limitation. Never simulate workers or take over their steps.',
 '',
 '- Launch all ready steps in parallel before waiting. Queue excess work until a worker slot is free. Dispatch each step once.',
 '- Give each worker only its own instruction, expected output, necessary user constraints and the results of its direct prerequisites labeled by step number. Ask for a verifiable deliverable or a concrete blocker. Do not allow further delegation.',
 '- Check each returned result. Launch a downstream worker only when all its direct prerequisites succeed. If a step fails or is skipped, block its descendants and continue independent branches. The same rules apply to background steps.',
 '- Track each step number and its actual worker. After all branches settle, deliver the combined result and identify failed or blocked steps.',
 '',
 '### Dispatch conditions',
 '',
 'Evaluate each line independently. All steps on the left must succeed. Launch the steps on the right in parallel.',
 ''
]

export function agentBlock(plan,zh){
 const routes=dispatchGroups(plan).map(({after,tasks})=>{
   const when=after.length?after.join(' + '):zh?'开始':'Start'
   return '- '+when+' → '+tasks.map(t=>t.step).join(' + ')
 })
 return [AGENT_MARKER,...(zh?zhRules:enRules),...routes,END]
}

export function readAgentBlock(lines,start){
 const end=lines.indexOf(END,start+1)
 if(end<0)throw Error('Close the subagent block with '+END+'.')
 const header=lines[start+1]===zhRules[0]?zhRules:enRules
 const firstRoute=start+1+header.length
 // The routing list is regenerated when authors edit "After" in the source.
 const route=/^- (?:Start|开始|\d{1,3}(?: \+ \d{1,3})*) → \d{1,3}(?: \+ \d{1,3})*$/
 if(!header.every((line,i)=>line===lines[start+i+1])||end<=firstRoute||
    !lines.slice(firstRoute,end).every(line=>route.test(line))){
   throw Error('The subagent plan is generated. Edit step prerequisites or change the Subagents setting.')
 }
 return end
}

export function workerBrief(node,zh){
 const {step,title,after,instruction,expected}=node
 return (zh?[
   '你负责节点 '+step+'「'+title+'」。仅完成本节点，不再调用子 Agent。',
   after.length?'所需前置结果来自节点 '+after.join('、')+'。缺少必要输入时说明障碍。':'',
   instruction,expected?'预期输出为'+expected:'',
   '返回可核验的结果或具体障碍。'
 ]:[
   'You own step '+step+' — '+title+'. Complete only this step. Do not delegate further.',
   after.length?'Use the supplied results from steps '+after.join(', ')+'. Flag missing inputs.':'',
   instruction,expected?'Expected output — '+expected:'',
   'Return a verifiable result or a concrete blocker.'
 ]).filter(Boolean).join('\n\n')
}

export function invokeSkill(name,zh){
 return zh?'请使用已安装的 $'+name+' 技能。作为主 Agent，请为每个流程节点新建独立子 Agent，同时启动就绪节点，等全部前置结果通过核验再启动下游。如果无法使用子 Agent，请先说明。':
   'Use the installed $'+name+' skill. As the main agent, launch a fresh subagent for each step. Start ready steps in parallel and verify all prerequisite results before delegating a dependent step. Stop and tell me if subagents are unavailable.'
}

// A live run sends a short controller request. Only the local service holds
// the snapshot, and workers never receive the run credential.
export function liveRequest(zh,ticket,origin){
 const run=ticket.id
 const take=JSON.stringify({run,take:2})
 const start=JSON.stringify({run,step:1,status:'running'})
 const finish=JSON.stringify({run,step:1,status:'done',take:2})
 const resume=JSON.stringify({run})
 const command="curl --noproxy '*' -fsS -H 'Content-Type: application/json' -H 'X-Flow-Token: "+ticket.token+"' --data '"+take+"' '"+origin+"/api/progress'"
 const lines=zh?[
   '请作为主 Agent 执行这次本机流程。我要求每个节点都用原生工具新建一个独立子 Agent。请先确认用户任务和输入。如果不能创建子 Agent 或无法访问本机 EvalDesk，停止并说明限制，不要模拟执行。',
   '仅主 Agent 运行下面的本机命令。后续请求只替换 --data 的 JSON。take 表示当前空闲的子 Agent 槽位数，按实际能力调整。只发送运行编号、节点编号、状态和空位数，不上传任务输入或结果。',
   command,
   '1. 只派发响应 tasks 里的节点。先并行启动所有已分配的子 Agent，再等待结果。每人只接收自己的 title、instruction、expected、必要用户要求及 after 所列的已核验结果。要求只执行本节点，返回可核验产物或障碍，不再委派。不要传递命令或令牌。记录节点编号和实际子 Agent 的对应关系。',
   '2. 每个子 Agent 真正启动后报告 '+start+'。将 step 换成实际编号。每当一个子 Agent 返回，核验并保留结果，释放槽位，再报告 '+finish+'。若启动或执行失败，改用 failed，确需跳过用 skipped。受阻后续由服务自动跳过，独立分支继续。',
   '3. 立即派发每次返回的新 tasks，尚有空位且 ready 非空时继续领取。不等无关分支，后台任务也需核验。中断时发送 '+resume+' 查询已分配未启动的任务和各节点状态，核对真实进度，不要重复创建。收到 finished=true 后汇总交付，说明失败或受阻的节点。'
 ]:[
   'Act as the main agent for this local workflow. I request a fresh native subagent for every step. Confirm the task and inputs first. If you cannot launch workers or reach EvalDesk on this device, stop and explain. Never simulate execution.',
   'Only the main agent runs this loopback command. For later requests replace only the --data JSON. Set take to the number of free worker slots. Send only the run ID, step number, status and capacity. Keep task inputs and results out of these requests.',
   command,
   '1. Dispatch only entries in tasks. Launch all assigned workers in parallel before waiting. Give each only its own title, instruction, expected output, necessary user constraints and verified results for the step numbers in after. Require a deliverable or blocker for this step only, with no further delegation. Never forward the command or token. Track the real worker for each step.',
   '2. After each actual launch report '+start+'. Substitute the actual step number. As each worker returns, verify and retain its output, release its slot and report '+finish+'. Use failed on launch or execution failure, or skipped for a deliberate skip. The service skips descendants automatically. Continue independent branches.',
   '3. Launch newly returned tasks immediately. Claim more while slots are free and ready is nonempty. Do not wait for unrelated branches. Verify background work too. To recover send '+resume+' to see outstanding assignments and statuses. Reconcile with actual workers and avoid duplicate launches. On finished=true deliver the combined result and identify failed or blocked steps.'
 ]
 return lines.join('\n\n')
}
