import test from 'node:test'
import assert from 'node:assert/strict'
import {DEMO,edit,fresh,index,insert,link,makeStep,markdown,parse,scopeOf} from '../src/model.js'
import {AGENT_MARKER,dispatchGroups,invokeSkill,taskPlan,workerBrief} from '../src/delegation.js'
import {counts,instructions,latest,trace} from '../src/observe.js'

const plan=doc=>taskPlan(index(doc))
const routes=doc=>dispatchGroups(plan(doc)).map(g=>[g.after,g.tasks.map(t=>t.step)])
const ticket={id:'a'.repeat(32),token:'T'.repeat(32)}
const origin='http://127.0.0.1:18767'

test('a fresh worker for each serial step and all children of a fork',()=>{
 const serial=fresh('Audit','serial')
 assert.equal(serial.subagents,true)
 assert.deepEqual(routes(serial),[[[],[1]],[[1],[2]],[[2],[3]]])
 const parallel=fresh('Audit','parallel')
 assert.deepEqual(routes(parallel),[[[],[1]],[[1],[2,3]],[[2,3],[4]]])
 const md=markdown(parallel)
 assert.match(md,/one fresh subagent per numbered step/)
 assert.match(md,/If subagents are unavailable, stop/)
 assert.match(md,/- Start → 1\n- 1 → 2 \+ 3\n- 2 \+ 3 → 4/)
 assert.equal(markdown(parse(md)),md)
 const zh=markdown(DEMO)
 assert.match(zh,/新建一个独立子 Agent/)
 assert.match(zh,/全部直接前置节点成功/)
 assert.match(zh,/开始 → 1/)
 assert.equal(markdown(parse(zh)),zh)
})

test('dispatch is based on exact parents, with independent roots and no level barrier',()=>{
 const opened=link(DEMO,'a','c',false)
 const stage=insert(opened,'b','next',makeStep('Check again','Verify input'))
 assert.deepEqual(routes(stage),[[[],[1,2]],[[1],[3]],[[3],[4]],[[2,4],[5]]])
 const other=structuredClone(stage)
 other.steps.forEach(s=>s.pos={x:0,y:400})
 assert.deepEqual(plan(other),plan(stage))
 const changed=markdown(DEMO).replace('> 前置：2、3','> 前置：2')
 assert.match(markdown(parse(changed)),/\n- 2 → 4/)
 assert.doesNotMatch(markdown(parse(changed)),/\n- 2 \+ 3 → 4/)
})

test('old skills retain their mode, new mode changes the monitor scope',async()=>{
 const old={...DEMO,subagents:false}
 const plain=markdown(old)
 const reopened=parse(plain)
 assert(!reopened.subagents)
 assert.equal(markdown(reopened),plain)
 assert(!plain.includes(AGENT_MARKER))
 assert.notEqual(await scopeOf(DEMO),await scopeOf(old))
 assert(instructions(reopened,ticket,origin).includes(plain))
 assert(!instructions(reopened,ticket,origin).includes('"take"'))
 const simple=parse('---\nname: review\n---\n## 1. Read\nInspect.')
 assert.equal(simple.subagents,false)
})

test('edited rule text is never silently dropped and marker examples in a node stay literal',()=>{
 const md=markdown(DEMO)
 assert.throws(()=>parse(md.replace('你是主 Agent','增加说明')),/generated/)
 assert.throws(()=>parse(md.replace('<!-- \/skill-subagents -->','')),/Close/)
 assert.throws(()=>parse(md.replace(AGENT_MARKER,AGENT_MARKER+'\n- custom instruction')),/generated/)
 const ordinary=edit({...DEMO,subagents:false},'c',{text:AGENT_MARKER})
 assert(!parse(markdown(ordinary)).subagents)
})

test('a brief contains its own instruction and direct input IDs, excluding sibling prompts',()=>{
 const doc=edit(DEMO,'b',{cue:'Feature list',bg:true})
 const tasks=plan(doc)
 assert.deepEqual(tasks[1],{step:2,title:doc.steps[1].title,after:[1],instruction:doc.steps[1].text,expected:'Feature list',background:true})
 for(const zh of [true,false]){
   const brief=workerBrief(tasks[1],zh)
   assert(brief.includes('Feature list')&&brief.includes(doc.steps[1].text))
   assert(!brief.includes(doc.steps[2].text)&&!brief.includes(doc.steps[0].text))
   const launch=invokeSkill(DEMO.name,zh)
   assert(launch.includes('$release-notes'))
   assert(!launch.includes(doc.steps[1].text))
 }
})

test('live uses an isolated controller request and the plain skill keeps the plan without credentials',()=>{
 for(const doc of [DEMO,fresh('Audit','parallel')]){
   const live=instructions(doc,ticket,origin)
   assert(live.includes('"take":2')&&live.includes('"status":"running"')&&live.includes('"status":"done"'))
   assert(live.includes(ticket.token)&&live.includes(origin+'/api/progress'))
   assert(!live.includes('## 1.')&&!live.includes(AGENT_MARKER))
   assert(!live.includes(doc.steps[2].title))
   assert(!markdown(doc).includes(ticket.token))
   assert(instructions(doc).includes(AGENT_MARKER)&&!instructions(doc).includes(origin))
 }
})

test('assigned, ready, blocked and actual start reports remain distinct',()=>{
 const assigned=[{step:1,status:'done'},{step:2,status:'assigned'}]
 const statuses=latest(assigned,true,[3],4)
 assert.equal(statuses[3].status,'ready')
 assert.equal(statuses[4].status,'waiting')
 assert.equal(counts(DEMO,statuses).assigned,1)
 assert.equal(latest(assigned,false)[2].status,'unknown')
 assert.deepEqual(trace(DEMO,assigned).parallel,[])
 assert.match(latest([{step:4,status:'skipped',blockedBy:2}])[4].note,/Blocked by step 2/)
})
