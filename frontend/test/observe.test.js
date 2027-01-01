import test from 'node:test'
import assert from 'node:assert/strict'
import {infer,counts,states,latest,trace,sampleResult,instructions} from '../src/observe.js'
import {DEMO,markdown,parse,edit} from '../src/model.js'

const doc=DEMO
const hasStatus=(raw,want)=>{
 const got=infer(doc,raw)
 assert.deepEqual(Object.fromEntries(Object.entries(got).map(([k,e])=>[k,e.status])),want,raw)
}
test('sample shows four different outcomes with direct and possible evidence',()=>{
 const found=infer(doc,sampleResult)
 assert.deepEqual(counts(doc,found),{done:1,running:0,skipped:1,failed:0,unknown:1,possible:1})
 assert.equal(found[1].method,'reported')
 assert.equal(found[2].method,'inferred')
 assert(found[2].note.includes('导出图片'))
 assert(!found[4])
})
test('empty and generic answers never imply completed or skipped steps',()=>{
 for(const s of ['', '一切都处理好了。','I have done everything requested.','2, 3, 4', 'All steps complete', '[[0:done]]','[[5:skipped]]', '[[3:maybe]]','步骤3：待確認'])hasStatus(s,{})
})
test('structured receipts take precedence over a textual match',()=>{
 const text='[[1:running]] Started\n核对新增功能后已完成。\n[[2:skipped]] ignored\n[[1:done]] Completed\n核对新增功能已经有了结果。\n[[3:failed]]\n[[4:running]]'
 hasStatus(text,{1:'done',2:'skipped',3:'failed',4:'running'})
 assert.equal(infer(doc,text)[2].note,'ignored')
})
test('dedicated bilingual statuses and table lines',()=>{
 hasStatus('- **Step 1:** completed.\n步骤2：跳过。\n第 3 步：失败，缺少记录。\n|4|running|',{1:'done',2:'skipped',3:'failed',4:'running'})
 hasStatus('第1步 未执行；无文件。\nStep 2: not run\n[[3:完成]]\n步骤 4：已开始。',{1:'skipped',2:'skipped',3:'done',4:'running'})
})
test('do not report plans, quotations, examples, future actions or negations',()=>{
 for(const raw of ['我会尝试核对问题修复','接下来核对问题修复。','计划核对问题修复','准备核对问题修复','打算核对问题修复','将要核对问题修复','我尚未核对问题修复','不会核对问题修复','未核对问题修复','没有核对问题修复','> [[1:done]]','~~~\n[[1:done]]\n~~~','示例：核对问题修复','I plan to 核对问题修复','I will 核对问题修复','We didn’t 核对问题修复','## 3. 核对问题修复'])hasStatus(raw,{})
})
test('a title or distinctive prose can only mark a possible match',()=>{
 hasStatus('已核对新增功能，确认此次有三项调整。',{2:'possible'})
 hasStatus('已逐条查看复现步骤及修复结果。',{3:'possible'})
 hasStatus('我已汇总并交付。',{4:'possible'})
 assert.equal(counts(doc,infer(doc,'我已经核对新增功能。')).done,0)
})
test('an author-specified output phrase can be found without copying the step title',()=>{
 const d=parse(markdown(edit(doc,'b',{cue:'下载说明'})))
 const possible=infer(d,'### 下载说明\n点击右上角按钮。')
 assert.equal(possible[2].method,'cue')
 assert.equal(possible[2].status,'possible')
 assert.deepEqual(infer(d,'我并未提供下载说明。'),{})
 const same=edit(d,d.steps[0].id,{cue:'下载说明'})
 assert.deepEqual(infer(same,'### 下载说明'),{})
})
test('live state is step-scoped, deduplicated and based on the final receipt',()=>{
 const updates=[{step:2,status:'running'},{step:1,status:'done'},{step:2,status:'failed'}]
 assert.equal(latest(updates)[2].status,'failed')
 assert.equal(counts(doc,latest(updates)).unknown,2)
 assert.deepEqual(trace(doc,updates).warnings,{2:[1]})
})
test('detect overlapping reports without claiming the two tasks ran concurrently',()=>{
 const row=(step,status='done')=>({step,status})
 const events=[row(1),row(2,'running'),row(3,'running'),row(3),row(2),row(4)]
 assert.deepEqual(trace(doc,events),{parallel:['2 + 3'],warnings:{}})
 assert.deepEqual(trace(doc,[row(1),row(2),row(3),row(4)]).parallel,[])
 assert.deepEqual(trace(doc,[row(1),row(3,'skipped'),row(2),row(4)]).warnings,{4:[3]})
})
test('live instructions include only the scoped reporting command, plain text export never includes it',()=>{
 const ticket={token:'z'.repeat(32),id:'9'.repeat(32)}
 const remote=instructions(doc)
 const live=instructions(doc,ticket,'http://127.0.0.1:18767')
 assert(remote.includes('执行回执')&&remote.includes('skipped'))
 assert(live.includes(ticket.token)&&live.includes(ticket.id))
 assert(live.includes('http://127.0.0.1:18767/api/progress'))
 assert(!remote.includes('curl')&&!remote.includes(ticket.token))
 assert(!markdown(doc).includes('回执')&&!markdown(doc).includes(ticket.token))
 assert.deepEqual(infer(doc,remote),{})
})

test('a closed run does not claim a step is still running',()=>{
 const events=[{step:1,status:'done'},{step:2,status:'running'}]
 assert.equal(latest(events,false)[2].status,'unknown')
 assert.equal(latest(events,false)[1].status,'done')
 assert.equal(latest(events,true)[2].status,'running')
})
