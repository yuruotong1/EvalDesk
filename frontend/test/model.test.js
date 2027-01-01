import test from 'node:test'
import assert from 'node:assert/strict'
import {DEMO, LIMIT, MAGIC, layout, makeStep, index, ordered, link, edit, insert, remove, parse, fresh, markdown, recover, checkDoc, scopeOf, issues} from '../src/model.js'
const doc=()=>layout(structuredClone(DEMO))
const shape=d=>ordered(d).map(s=>s.after.map(id=>index(d).numbers[id]).sort((x,y)=>x-y))
const encoded=d=>markdown(d)
test('a split rejoins only after both tasks',()=>{
 const d=doc()
 assert.deepEqual(shape(d),[[],[1],[1],[2,3]])
 assert.deepEqual(ordered(d).map(s=>index(d).info[s.id].kind),['start','parallel','parallel','join'])
 assert.equal(d.steps[1].pos.y,d.steps[2].pos.y)
 assert(d.steps[1].pos.x<d.steps[2].pos.x)
 assert(d.steps[3].pos.y>d.steps[1].pos.y)
})
test('insert before a fork, after merge, next to a parallel branch',()=>{
 for(const [anchor,kind,deps] of [
   ['a','before',[[],[1],[2],[2],[3,4]]],
   ['a','next',[[],[1],[2],[2],[3,4]]],
   ['b','parallel',[[],[1],[1],[1],[2,3,4]]],
   ['d','before',[[],[1],[1],[2,3],[4]]],
   ['d','next',[[],[1],[1],[2,3],[4]]]]){
   const d=doc(),step=makeStep('Check consistency'),next=insert(d,anchor,kind,step)
   assert.deepEqual(shape(next),deps)
   assert.deepEqual(shape(remove(next,step.id)),shape(d))
   assert.equal(d.steps.length,4)
   if(kind==='parallel')assert.deepEqual(next.steps.slice(1,4).map(s=>s.pos.x),[32,364,696])
 }
})
test('an unconnected background task is not an implicit blocker',()=>{
 const d=doc(),step={...makeStep('Prepare a copy'),bg:true}
 const other=insert(d,'','independent',step)
 const final=insert(other,'','next',makeStep('Publish'))
 assert.deepEqual(final.steps.at(-1).after,['d'])
 assert.equal(index(final).info[step.id].kind,'background')
 assert(ordered(parse(markdown(final)))[1].bg)
})
test('unlinked starts can run concurrently, explicit links control merging',()=>{
 const d=link(doc(),'a','b',false)
 assert.equal(index(d).info.b.kind,'parallel')
 assert.equal(index(d).info.a.kind,'parallel')
 assert.deepEqual(shape(link(d,'a','b')),shape(doc()))
})
test('do not silently transform bad connections into different workflows',()=>{
 const d=doc()
 assert.throws(()=>link(d,'d','a'),/loop/)
 assert.throws(()=>link(d,'c','c'),/loop/)
 assert.throws(()=>link(d,'a','b'),/already/)
 assert.throws(()=>link(d,'z','a'),/two steps/)
 assert.throws(()=>ordered({steps:[d.steps[0],d.steps[0]]}),/same ID/)
 assert.throws(()=>remove(fresh('One'),'nonexistent'),/at least one/)
 assert.deepEqual(issues(link(d,'a','d')),[[1,4]])
})
test('serial and parallel templates and both languages can be reopened',()=>{
 for(const title of ['产品更新','Summary','false','2027','null','3-2-1','A light "version"']){
   for(const kind of ['blank','serial','parallel']){
     const d=fresh(title,kind),m=markdown(d),p=parse(m)
     assert.equal(p.title,title)
     assert.equal(p.name,d.name)
     assert.deepEqual(shape(p),shape(d))
     assert.equal(encoded(p),m)
     assert(m.includes(MAGIC))
   }
 }
})
test('body preserves multiline quotes, reserved headings, code and metadata',()=>{
 const d=doc()
 d.description='Description: "full" # name\nmulti-line\n中文'
 d.steps[2].text='First paragraph\n\n## 2. Quoted heading\n> 前置：无\n> Expected output: three\n\\## 1. Existing escape\n~~~md\n## 4. Text\n~~~'
 d.steps[0].cue='发布记录'
 const m=markdown(d),r=parse(m)
 assert.equal(r.description,d.description)
 assert.equal(r.steps[2].text,d.steps[2].text)
 assert.equal(r.steps[0].cue,'发布记录')
 assert.equal(encoded(r),m)
 assert.equal(markdown(parse('\ufeff'+m.replaceAll('\n','\r\n'))),m)
})
test('human numbered headings can omit obvious serial links',()=>{
 const d=parse('---\nname: audit\n---\n# Check\n## 1. Review\nRead.\n## 2. Report\nWrite.')
 assert.deepEqual(shape(d),[[],[1]])
 assert.equal(d.steps[1].text,'Write.')
})
test('source errors retain clear errors and never produce a loop',()=>{
 const m=markdown(doc())
 for(const [pattern,v,msg] of [
    ['name: release-notes','name: Bad Name',/skill ID/],
    ['> 前置：无','> 前置：4',/loop/],
    ['> 前置：2、3','> 前置：8',/missing/],
    ['> 前置：2、3','> 前置：2、2',/twice/],
    ['> 前置：2、3','> 前置：?',/step numbers/],
    ['## 2.', '## 1.',/unique/],
    ['> 前置：2、3','> 前置：2、3\n> 前置：2',/Only one/],
    ['---\n\n','private: 1\n---\n\n',/metadata/],
    ['---\n\n','name: new\n---\n\n',/metadata/]
 ]){
    assert.throws(()=>parse(m.replace(pattern,v)),msg)
 }
 assert.throws(()=>parse(m+'~~~\nmissing closing fence'),/code block/)
 assert.throws(()=>checkDoc(edit(doc(),'a',{text:'大'.repeat(42000)})),/120 KB/)
 assert.throws(()=>checkDoc(edit(doc(),'a',{title:' '})),/short title/)
})
test('stored positions survive reopen and are excluded from compiled instructions',async()=>{
 const d=doc(),m=markdown(d),points=d.steps.map(s=>[s.pos.x+178,s.pos.y+140])
 const r=recover({layout:{positions:points},name:'canvas:abc',body:m})
 assert.equal(r.steps[0].pos.x,points[0][0])
 assert.equal(encoded(r),m)
 assert.equal(await scopeOf(d,'key'),await scopeOf(r,'key'))
 assert.notEqual(await scopeOf(d,'key'),await scopeOf(d,'other'))
 assert.notEqual(await scopeOf(d,'key'),await scopeOf(edit(r,r.steps[0].id,{title:'Review first'}),'key'))
})
test('legacy outline links reference exact source lines',()=>{
 const data={title:'Demo',body:'# Notes\nan example\n## About\ntext',name:'demo',flow:{mode:'outline',heading:'Notes',items:[{title:'About',start:3,end:4}]}}
 const first=recover(data).steps[0]
 assert(first.section)
 assert.equal(first.text,'## About\ntext')
 assert.deepEqual(first.source,{start:3,end:4})
})
test('long workflows can be opened and edited at the documented limit',()=>{
 const steps=Array.from({length:LIMIT},(_,i)=>({id:'r'+i,title:'Step '+i,after:i?['r'+(i-1)]:[],text:'Review.'}))
 const d=layout({...doc(),steps})
 assert.equal(parse(markdown(d)).steps.length,LIMIT)
 assert.throws(()=>insert(d,'','next',makeStep('Publish')),/limit/)
})
test('round-trip varied DAG shapes without turning positions into dependencies',()=>{
 let seed=342
 const rand=()=>((seed=(seed*48271)%2147483647)/2147483647)
 for(let n=2;n<29;n+=2){
    const steps=Array.from({length:n},(_,i)=>({
       id:'id'+i,title:'Item '+(i+1),text:'Do '+(i+1),bg:rand()<.14,
       after:Array.from({length:i},(_,j)=>'id'+j).filter(()=>rand()<.15)
    }))
    const d=layout({...doc(),steps})
    const m=markdown(d)
    assert.deepEqual(shape(parse(m)),shape(d))
    assert.equal(markdown(parse(m)),m)
 }
})
