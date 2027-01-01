import { parseDocument } from 'yaml'
import dagre from '@dagrejs/dagre'
import {AGENT_MARKER,agentBlock,readAgentBlock,taskPlan} from './delegation.js'

export const NODE_W = 278, NODE_H = 130, LIMIT = 120
export const MAGIC = '<!-- skill-flow:v1 -->'
export const DEMO = {
  subagents:true,
  name:'release-notes', title:'编写产品更新说明',
  description:'把版本变更整理成一份简短、准确的产品更新说明。',
  steps:[
    {id:'a', title:'收集版本变更', text:'从发布记录中提取版本号、功能改动和修复清单。', after:[]},
    {id:'b', title:'核对新增功能', text:'对照需求和实际界面，确认用户现在能做什么。', after:['a']},
    {id:'c', title:'核对问题修复', text:'逐条查看复现步骤及修复结果，排除未验证的改动。', after:['a']},
    {id:'d', title:'汇总并交付', text:'合并两份核对结果，按用户影响排序，写出最终说明。', after:['b','c']},
  ],
}
export function uid(){return 's'+crypto.randomUUID().replaceAll('-','').slice(0,12)}
export const makeStep=(title='',text='',after=[])=>({id:uid(),title,text,after})
export function fresh(title,kind='blank'){
 const zh=/[\u3400-\u9fff]/.test(title)
 const first=makeStep(zh?'准备输入':'Start here','')
 const steps=[first]
 if(kind==='serial'){
   const second=makeStep(zh?'处理输入':'Process','',[first.id])
   steps.push(second,makeStep(zh?'交付结果':'Deliver','',[second.id]))
 }
 if(kind==='parallel'){
   const a=makeStep(zh?'并行任务一':'First task','',[first.id]),b=makeStep(zh?'并行任务二':'Second task','',[first.id])
   steps.push(a,b,makeStep(zh?'汇总结果':'Combine results','',[a.id,b.id]))
 }
 return layout({name:slug(title),title,description:'',steps,subagents:true})
}
export function slug(text){
 const normal=text.toLowerCase().trim().replace(/[^a-z0-9-]+/g,'-').replace(/-+/g,'-').slice(0,64).replace(/^-+|-+$/g,'')
 return normal||'skill-'+uid().slice(-8)
}
const requireThat=(v,msg)=>{if(!v)throw Error(msg)}
export function ordered(doc){
 const input=doc.steps
 requireThat(input.length&&input.length<=LIMIT,'Use between 1 and '+LIMIT+' steps.')
 const ids=new Set(input.map(n=>n.id))
 requireThat(input.length===ids.size,'Two steps have the same ID.')
 const depths=new Map(),done=[],remaining=new Set(input)
 for(const x of input){
   requireThat(Array.isArray(x.after)&&x.after.every(id=>ids.has(id)), 'A step refers to a missing prerequisite.')
   requireThat(new Set(x.after).size===x.after.length,'A prerequisite was listed twice.')
 }
 while(remaining.size){
   const next=[...remaining].filter(s=>s.after.every(k=>depths.has(k)))
   requireThat(next.length,'That connection would create a loop. Steps cannot depend on themselves.')
   for(const s of next){
     depths.set(s.id,1+Math.max(0,...s.after.map(id=>depths.get(id))))
     done.push(s)
     remaining.delete(s)
   }
 }
 return done
}
export function index(doc){
 const steps=ordered(doc)
 const numbers=Object.fromEntries(steps.map((s,i)=>[s.id,i+1]))
 const outgoing=Object.fromEntries(steps.map(s=>[s.id,[]]))
 for(const to of steps)for(const from of to.after)outgoing[from].push(to.id)
 const roots=steps.filter(s=>!s.after.length)
 const ancestors={}
 for(const s of steps)ancestors[s.id]=new Set(s.after.flatMap(id=>[id,...ancestors[id]]))
 const peers=(a,b)=>a!==b&&!ancestors[a].has(b)&&!ancestors[b].has(a)
 const info=Object.fromEntries(steps.map((s,i)=>{
   const fork=s.after.length?s.after.some(f=>outgoing[f].some(other=>peers(other,s.id))):roots.length>1
   const kind=s.bg?'background':s.after.length>1?'join':fork?'parallel':!s.after.length?'start':!outgoing[s.id].length?'end':'step'
   const splits=outgoing[s.id].some(id=>outgoing[s.id].some(peer=>peers(id,peer)))
   return [s.id,{number:i+1,kind,outgoing:outgoing[s.id],splits}]
 }))
 return {steps,numbers,info}
}
export function link(doc,from,to,enabled=true){
 requireThat(doc.steps.some(s=>s.id===to)&&doc.steps.some(s=>s.id===from),'Choose two steps.')
 if(enabled)requireThat(!doc.steps.find(s=>s.id===to).after.includes(from),'These steps are already connected.')
 const result={...doc,steps:doc.steps.map(s=>s.id===to?{...s,after:enabled?[...s.after,from]:s.after.filter(p=>p!==from)}:s)}
 ordered(result)
 return result
}
export function edit(doc,id,part){
 return {...doc,steps:doc.steps.map(s=>s.id===id?{...s,...part}:s)}
}
export function insert(doc,anchor,mode,step){
 const {steps,info}=index(doc)
 requireThat(steps.length<LIMIT,'This flow has reached the limit of '+LIMIT+' steps.')
 const target=steps.find(s=>s.id===anchor)
 const end=steps.filter(s=>!info[s.id].outgoing.length&&!s.bg)
 let nextSteps=steps.slice()
 if(!target){
   step={...step,after:mode==='independent'?[]:end.map(s=>s.id)}
   nextSteps.push(step)
 }else if(mode==='parallel'){
   // A sibling has the same prerequisites. Existing downstream joins wait for both.
   step={...step,after:target.after.slice()}
   nextSteps=steps.map(s=>s.after.includes(anchor)?{...s,after:[...s.after,step.id]}:s)
   nextSteps.splice(steps.indexOf(target)+1,0,step)
 }else if(mode==='before'){
   step={...step,after:target.after.slice()}
   nextSteps=steps.map(s=>s.id===anchor?{...s,after:[step.id]}:s)
   nextSteps.splice(steps.indexOf(target),0,step)
 }else{
   step={...step,after:[anchor]}
   nextSteps=steps.map(s=>s.after.includes(anchor)?{...s,after:s.after.map(k=>k===anchor?step.id:k)}:s)
   nextSteps.splice(steps.indexOf(target)+1,0,step)
 }
 return layout({...doc,steps:nextSteps})
}
export function remove(doc,id){
 requireThat(doc.steps.length>1,'A skill needs at least one step. Edit this step or start a new skill.')
 const old=doc.steps.find(s=>s.id===id)
 if(!old)return doc
 // Bridge only dependencies the remaining paths do not already satisfy.
 const inherited={}
 const steps=ordered(doc).filter(s=>s.id!==id).map(s=>{
   const parents=s.after.filter(k=>k!==id)
   const covered=new Set(parents.flatMap(k=>[k,...inherited[k]]))
   const add=s.after.includes(id)?old.after.filter(k=>!covered.has(k)):[]
   const after=[...parents,...add]
   inherited[s.id]=new Set(after.flatMap(k=>[k,...inherited[k]]))
   return {...s,after}
 })
 return layout({...doc,steps})
}
export function layout(doc){
 const sorted=ordered(doc)
 const graph=new dagre.graphlib.Graph()
 graph.setGraph({rankdir:'TB',ranksep:70,nodesep:54,marginx:32,marginy:28,ranker:'longest-path'})
 graph.setDefaultEdgeLabel(()=>({}))
 for(const s of sorted)graph.setNode(s.id,{width:NODE_W,height:NODE_H})
 for(const s of sorted)for(const from of s.after)graph.setEdge(from,s.id)
 dagre.layout(graph)
 // Preserve the order of sibling instructions when Dagre can swap equivalent lanes.
 const lanes=new Map()
 for(const s of sorted){
   const to=sorted.filter(t=>t.after.includes(s.id)).map(t=>t.id)
   const key=JSON.stringify([s.after.slice().sort(),to,graph.node(s.id).y])
   if(!lanes.has(key))lanes.set(key,[])
   lanes.get(key).push(s)
 }
 for(const lane of lanes.values()){
   const xs=lane.map(s=>graph.node(s.id).x).sort((a,b)=>a-b)
   lane.forEach((s,i)=>graph.node(s.id).x=xs[i])
 }
 const steps=sorted.map(s=>{
   const pos=graph.node(s.id)
   return {...s,pos:{x:Math.round(pos.x-NODE_W/2),y:Math.round(pos.y-NODE_H/2)}}
 })
 return {...doc,steps}
}
export function language(doc){
 return /[\u3400-\u9fff]/.test([doc.title,doc.description,...doc.steps.map(n=>n.title+' '+n.text+' '+(n.cue||''))].join(' '))
}
export function markdown(doc){
 const {steps,numbers}=index(doc)
 const zh=language(doc)
 const meta=[
   '---','name: '+(/^(?:true$|false$|null$|\d)/i.test(doc.name)?JSON.stringify(doc.name):doc.name),
   'description: '+JSON.stringify(doc.description.trim()||doc.title.trim()),
   '---','',MAGIC,'','# '+(doc.title.trim()||doc.name),''
 ]
 if(doc.subagents)meta.push(...agentBlock(taskPlan({steps,numbers}),zh))
 else{
   meta.push(zh?'前置步骤全部完成后再开始。没有相互依赖的步骤可以并行。':
      'Wait for all prerequisites. Independent steps can run in parallel.')
   if(steps.some(s=>s.bg))meta.push(zh?'后台任务启动后可继续独立步骤，需要其结果时仍要等待。':'Background tasks can overlap independent work. Wait for their results where required.')
 }
 for(const s of steps){
   const inputs=s.after.map(p=>numbers[p]).sort((a,b)=>a-b)
   const deps=inputs.length?inputs.join(zh?'、':', '):zh?'无':'none'
   const intro=(zh?'> 前置：':'> After: ')+deps+(s.bg?(zh?' | 后台':' | Background'):'')
   meta.push('','## '+numbers[s.id]+'. '+(s.title.trim()||(zh?'未命名步骤':'Untitled step')),intro)
   if(s.cue?.trim())meta.push((zh?'> 预期输出：':'> Expected output: ')+s.cue.trim())
   if(s.text.trim())meta.push('',s.text.trim().replace(/^(\\*)(?=##\s+\d+[.、]\s|>\s*(?:前置|after|预期输出|expected output)\s*[:：])/gim,'\\$1'))
 }
 return meta.join('\n')+'\n'
}
export function checkDoc(doc){
 requireThat(doc.title.trim()&&doc.title.length<=100&&!/[\r\n]/.test(doc.title),'Give the skill a title of up to 100 characters.')
 requireThat(/^[a-z0-9][a-z0-9-]{0,63}$/.test(doc.name)&&!doc.name.endsWith('-')&&!doc.name.includes('--'),'Use a short lowercase skill ID with letters, numbers or hyphens.')
 requireThat(doc.description.length<=1024,'Use a description up to 1,024 characters.')
 for(const step of ordered(doc)){
   requireThat(!step.cue||step.cue.length<=120&&!/[\r\n]/.test(step.cue),'Use one short expected output per step, up to 120 characters.')
   requireThat(step.title.trim()&&step.title.length<=140&&!/[\r\n]/.test(step.title),'Give each step a short title (up to 140 characters).')
 }
 requireThat(new TextEncoder().encode(markdown(doc)).length<=120000,'Keep SKILL.md under 120 KB.')
 return doc
}
export function parse(text,positions=[]){
 const lines=text.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').split('\n')
 requireThat(lines[0]?.trim()==='---','Keep the opening metadata block starting with ---.')
 const end=lines.findIndex((line,i)=>i>0&&line.trim()==='---')
 requireThat(end>1,'Close the metadata block with ---.')
 const parsed=parseDocument(lines.slice(1,end).join('\n'),{schema:'core',strict:true})
 requireThat(!parsed.errors.length,'Check the name and description in the metadata.')
 const meta=parsed.toJS({maxAliasCount:0})
 requireThat(typeof meta?.name==='string'&&(!('description' in meta)||typeof meta.description==='string'),'Use plain text for the name and description.')
 requireThat(Object.keys(meta).every(k=>['name','description'].includes(k)),'Keep only name and description in the metadata. Put instructions in a step.')
 let title='',current=null,fence='',subagents=false
 const rows=[]
 for(let i=end+1;i<lines.length;i++){
   const line=lines[i]
   if(!current){
     if(line===AGENT_MARKER){
       requireThat(!subagents,'Keep only one subagent plan.')
       i=readAgentBlock(lines,i)
       subagents=true
       continue
     }
     if(/^#\s+/.test(line)){requireThat(!title,'Use only one skill title.');title=line.slice(2).trim();continue}
     if(!line.trim()||line===MAGIC||/^(前置步骤全部完成后再开始。没有相互依赖的步骤可以并行。|后台任务启动后可继续独立步骤，需要其结果时仍要等待。|Wait for all prerequisites\. Independent steps can run in parallel\.|Background tasks can overlap independent work\. Wait for their results where required\.)$/.test(line))continue
   }
   const marker=!fence&&/^##\s+(\d{1,3})[.、]\s+(.+)/.exec(line)
   if(marker){
     const num=Number(marker[1])
     requireThat(num>0&&!rows.some(r=>r.n===num),'Step numbers must be unique and start at 1 or above.')
     current={n:num,id:'n'+num,title:marker[2].trim(),body:[],after:null,bg:false}
     rows.push(current)
     continue
   }
   requireThat(current,'Put instructions under a heading like “## 1. Read the brief” (line '+(i+1)+').')
   const expected=!fence&&/^>\s*(?:预期输出|expected output)\s*[:：]\s*(.+)$/i.exec(line)
   if(expected&&current.body.every(x=>!x.trim())){
     requireThat(!current.cue,'Only one expected output per step.')
     current.cue=expected[1].trim()
     continue
   }
   const m=!fence&&/^>\s*(?:前置|after)\s*[:：]\s*([^|]+?)(?:\s*\|\s*(后台|background))?\s*$/i.exec(line)
   if(m&&current.body.every(x=>!x.trim())){
     requireThat(current.after===null,'Only one prerequisite line per step.')
     const spec=m[1].trim()
     requireThat(/^(无|none|\d{1,3}(?:[、,，\s]+\d{1,3})*)$/i.test(spec),'Use step numbers separated by commas or “none” for the first step.')
     current.after=/^(无|none)$/i.test(spec)?[]:spec.split(/[、,，\s]+/).map(n=>'n'+Number(n))
     current.bg=!!m[2]
   }else{
     if(!fence&&/^>\s*(?:前置|after|预期输出|expected output)\s*[:：]/i.test(line))throw Error('Place prerequisites and expected output directly under the step title.')
     current.body.push(line.replace(/^\\(\\*)(?=##\s+\d+[.、]\s|>\s*(?:前置|after|预期输出|expected output)\s*[:：])/i,'$1'))
     const code=/^\s*(\x60{3,}|~{3,})/.exec(line)
     if(code)fence=fence?(fence[0]===code[1][0]&&code[1].length>=fence.length?'':fence):code[1]
   }
 }
 requireThat(!fence,'Close the code block before the next step.')
 const steps=rows.map((r,i)=>({id:r.id,title:r.title,cue:r.cue||'',text:r.body.join('\n').trim(),bg:r.bg,after:r.after??(i?[rows[i-1].id]:[])}))
 const doc=checkDoc({name:meta.name,description:meta.description||'',title:title||meta.name,steps,subagents})
 if(positions.length===steps.length&&positions.every(a=>Array.isArray(a)&&a.length===2&&a.every(Number.isFinite))){
   return {...doc,steps:ordered(doc).map((s,i)=>({...s,pos:{x:positions[i][0],y:positions[i][1]}}))}
 }
 return layout(doc)
}

export function recover(raw){
 if(raw.body.split('\n').some(line=>line.trim()===MAGIC)||raw.name?.startsWith('canvas:'))return parse(raw.body,raw.layout?.positions||[])
 const flow=raw.flow||{items:[]}
 const doc={name:slug(raw.title),title:(flow.heading||raw.title||'Untitled skill').slice(0,100),description:raw.description||'',steps:[]}
 const lines=raw.body.replace(/\r\n?/g,'\n').split('\n')
 function row(node,after){
   const step=makeStep(node.title,lines.slice(node.start-1,node.end).join('\n'),after.slice())
   step.source={start:node.start,end:node.end}
   step.hint=node.note
   step.bg=node.kind==='async'
   if(flow.mode==='outline')step.section=true
   doc.steps.push(step)
   return step.id
 }
 let last=[]
 for(const node of flow.items){
   if(doc.steps.length>=LIMIT)break
   if(node.kind==='parallel'&&node.branches?.length>1&&doc.steps.length+node.branches.length<LIMIT){
      last=node.branches.map(x=>row(x,last))
   }else last=[row(node,last)]
 }
 if(!doc.steps.length){
   doc.steps.push({id:uid(),title:doc.title.slice(0,120),text:raw.body,after:[],section:true,source:{start:1,end:lines.length}})
 }
 return layout(doc)
}
export async function scopeOf(doc,origin=''){
 const data=new TextEncoder().encode(origin+'\n'+markdown(doc))
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),b=>b.toString(16).padStart(2,'0')).join('')
}
export function issues(doc){
 // Catch redundant shortcuts when a branch already depends on this step transitively.
 const result=[]
 const {steps,numbers}=index(doc)
 const ancestors={}
 for(const s of steps){
   const deep=new Set(s.after.flatMap(id=>[...(ancestors[id]||[])]))
   for(const id of s.after)if(deep.has(id))result.push([numbers[id],numbers[s.id]])
   ancestors[s.id]=new Set([...deep,...s.after])
 }
 return result
}
