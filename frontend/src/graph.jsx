import React,{useCallback,useEffect,useLayoutEffect,useMemo,useRef,useState,memo} from 'react'
import {Background, Handle, MarkerType, Position, ReactFlow, ReactFlowProvider, useReactFlow, useNodesInitialized, applyNodeChanges} from '@xyflow/react'
import {ArrowRight, Check, Ellipsis, GitFork, GitMerge, ArrowDown, Flag, Clock3, X, CircleX, CircleDashed, SkipForward, Play, Plus, Minus, Scan, Undo2, Redo2, Workflow, Trash2, Layers3, Maximize, Minimize, LayoutGrid, AlignLeft, CircleHelp, ListRestart, LoaderCircle, Split, BookOpen} from 'lucide-react'
import {NODE_W,NODE_H,index} from './model.js'
import {states} from './observe.js'

const styles={
 start:{label:'Start',Icon:Play,color:'#6555dc'},
 step:{label:'Step',Icon:ArrowDown,color:'#6555dc'},
 end:{label:'Finish',Icon:Flag,color:'#6555dc'},
 parallel:{label:'Parallel',Icon:GitFork,color:'#087f7b'},
 join:{label:'Merge',Icon:GitMerge,color:'#9952b1'},
 background:{label:'Background',Icon:Clock3,color:'#bb6a19'},
 section:{label:'Section',Icon:BookOpen,color:'#78859d'},
 ready:{label:'Ready',Icon:Play,color:'#6555dc'},
 waiting:{label:'Waiting',Icon:Clock3,color:'#78859d'},
 assigned:{label:'Assigned',Icon:ArrowRight,color:'#9e6412'},
 done:{label:'Done',Icon:Check,color:'#00855f'},
 running:{label:'Running',Icon:LoaderCircle,color:'#3765df'},
 failed:{label:'Failed',Icon:CircleX,color:'#cf364d'},
 skipped:{label:'Skipped',Icon:SkipForward,color:'#b55818'},
 possible:{label:'Possible',Icon:CircleHelp,color:'#7c54ca'},
 unknown:{label:'Unconfirmed',Icon:CircleDashed,color:'#7a8499'}
}
const allowPan=[0,1]
const nodeTypes={instruction:memo(function Instruction({data,isConnectable}){
 const {step,number,kind,watch,selected,editable}=data
 const type=styles[kind]
 return <div data-step={number} className={'task-card '+(selected?'is-selected ':'')+kind} style={{'--node':type.color}}>
  <Handle type="target" position={Position.Top} id="in" isConnectable={isConnectable} title={editable?'Drag a connection here':'Incoming'}/>
  <div className="task-line">
    <span className="step-index">{String(number).padStart(2,'0')}</span>
    <span className="task-type"><type.Icon className={kind==='running'?'busy':''} strokeWidth={2.1} size={14}/>{type.label}</span>
    {!watch&&<span className="edit-action"><ArrowRight size={15}/></span>}
  </div>
  <h3 title={step.title}>{step.title||'Untitled step'}</h3>
  <div className={'instruction'+(!(step.hint||step.text)?' placeholder':'')}>{step.hint||step.text||'Click to add an instruction'}</div>
  <Handle type="source" position={Position.Bottom} id="out" isConnectable={isConnectable} title={editable?'Drag to the top of another step':'Outgoing'}/>
 </div>
})}
const b=(key,Icon,action,disabled=false,cls='')=><button type="button" className={'icon '+cls} aria-label={key} title={key} onClick={action} disabled={disabled}><Icon size={17}/></button>
function Surface({doc,editable,expanded,setExpanded,active,select,watch,output,connect,move,add,arrange,undo,redo,history,frame,ready}) {
 const rf=useReactFlow(),initialized=useNodesInitialized()
 const [edge,setEdge]=useState(null),[zoom,setZoom]=useState(1)
 const wrapper=useRef(),size=useRef({w:0,h:0}),timer=useRef(0)
 const data=useMemo(()=>index(doc),[doc])
 const makeNodes=useCallback(()=>data.steps.map((step,i)=>({
   id:step.id,type:'instruction',position:step.pos,style:{width:NODE_W,height:NODE_H},
   ariaLabel:'Step '+(i+1)+', '+step.title, dragHandle:'.task-card',
   data:{step,number:i+1,kind:watch?(output[i+1]?.status||'unknown'):(step.section?'section':data.info[step.id].kind),
         watch,editable,selected:active===step.id},
 })),[data,watch,output,editable,active])
 const [nodes,setNodes]=useState(makeNodes)
 useLayoutEffect(()=>{
    const current=makeNodes()
    setNodes(old=>{
     const info=new Map(old.map(n=>[n.id,n]))
     return current.map(n=>({...n,measured:info.get(n.id)?.measured}))
    })
 },[makeNodes])
 useEffect(()=>setEdge(null),[doc,watch])
 const edges=useMemo(()=>data.steps.flatMap(step=>step.after.map(id=>{
   const to=data.info[step.id],from=data.info[id],key=id+'_'+step.id
   const chosen=edge?.id===key,focused=active&&(active===id||active===step.id)
   const kind=to.kind==='parallel'?'parallel':to.kind==='join'?'join':'step'
   const source=output[from.number]?.status
   const color=chosen?'#e15050':watch?(source?styles[source].color:'#aab3c6'):
     step.section?'#a6b0c5':focused?'#5546df':kind==='step'?'#8d90c2':kind==='parallel'?'#4da99e':'#a88ac3'
   return {
     id:key,source:id,target:step.id,sourceHandle:'out',targetHandle:'in',
     type:'smoothstep',pathOptions:{borderRadius:14,offset:16},
     markerEnd:{type:MarkerType.ArrowClosed,color,width:16,height:16},
     style:{stroke:color,strokeWidth:chosen||focused?2.5:1.8,strokeDasharray:step.bg||step.section?'5 5':undefined},
     animated:watch&&source==='running',deletable:false,focusable:editable,selectable:editable,
     interactionWidth:27,ariaLabel:'From step '+from.number+' to step '+to.number
   }
 })),[data,watch,output,active,edge,editable])
 const fit=useCallback((duration=0,full=false)=>{
   const host=wrapper.current
   if(!host||!host.clientWidth)return
   const marginX=host.clientWidth>700?56:20
   const top=editable?78:35,bottom=68
   const xs=doc.steps.map(n=>n.pos.x),ys=doc.steps.map(n=>n.pos.y)
   const minX=Math.min(...xs),minY=Math.min(...ys)
   const w=Math.max(...xs)+NODE_W-minX,h=Math.max(...ys)+NODE_H-minY
   const available=host.clientHeight-top-bottom
   const overview=Math.min(1.1,(host.clientWidth-marginX*2)/w,available/h)
   const compact=host.clientWidth<570
   const focus=active&&doc.steps.find(n=>n.id===active)
   const floor=full?.01:(focus&&compact?.84:doc.steps.length>6?.74:Math.min(.64,(host.clientWidth-20)/Math.min(w,620)))
   const scale=Math.max(floor,overview,.01)
   let x=(host.clientWidth-w*scale)/2-minX*scale
   let y=top+Math.max(0,(available-h*scale)/2)-minY*scale
   if(!full&&scale>overview+.02){
     // Keep the selected card in view even when the full graph is too large to read.
     const anchor=focus||data.steps[0]
     if(w*scale>host.clientWidth-16)x=host.clientWidth/2-(anchor.pos.x+NODE_W/2)*scale
     if(h*scale>available)y=top+available/2-(anchor.pos.y+NODE_H/2)*scale
     if(!focus)y=Math.min(y,top-minY*scale)
   }
   rf.setViewport({x,y,zoom:scale},{duration})
 },[doc,editable,rf,active,data])
 const fitting=useRef(fit)
 fitting.current=fit
 useLayoutEffect(()=>{
    if(!initialized)return
    fitting.current()
 },[frame,initialized,watch])
 useLayoutEffect(()=>{
   if(!initialized||!active)return
   const host=wrapper.current,step=doc.steps.find(n=>n.id===active)
   if(!host||!step)return
   const {x,y,zoom:z}=rf.getViewport()
   const left=x+step.pos.x*z,top=y+step.pos.y*z
   if(left<0||top<(editable?62:0)||left+NODE_W*z>host.clientWidth||top+NODE_H*z>host.clientHeight-44||z<.6)fitting.current(100)
 },[active])
 useLayoutEffect(()=>{
   const host=wrapper.current
   const observer=new ResizeObserver(()=>{
     if(!host)return
     const width=host.clientWidth,height=host.clientHeight
     const prev=size.current
     if(prev.w!==width||prev.h!==height){
       size.current={w:width,h:height}
       clearTimeout(timer.current)
       timer.current=setTimeout(()=>fitting.current(),35)
     }
   })
   observer.observe(host)
   return ()=>{observer.disconnect();clearTimeout(timer.current)}
 },[])
 useEffect(()=>{
   const handler=e=>{
     if(['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)||document.querySelector('dialog[open]'))return
     if(e.key==='Escape')setEdge(null)
     if(edge&&editable&&(e.key==='Delete'||e.key==='Backspace')){
       e.preventDefault();connect(edge.source,edge.target,false);setEdge(null)
     }
   }
   const run=e=>{
     if(['Enter',' '].includes(e.key)){
       const holder=e.target.closest('.react-flow__node')
       if(holder&&wrapper.current?.contains(holder)){e.preventDefault();setEdge(null);select(holder.dataset.id)}
     }
     handler(e)
   }
   document.addEventListener('keydown',run)
   return ()=>document.removeEventListener('keydown',run)
 },[edge,editable,connect,select])
 const onChanges=useCallback(changes=>{
    const updates=changes.filter(c=>c.type==='dimensions'||c.type==='position')
    if(updates.length)setNodes(n=>applyNodeChanges(updates,n))
 },[])
 return <div className={"surface"+(zoom<.79?" compact":"")} ref={wrapper}>
   <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes}
    nodesConnectable={editable} nodesDraggable={editable} nodesFocusable
    onNodesChange={onChanges} onConnect={({source,target})=>connect(source,target,true)}
    onNodeDragStop={(e,n)=>move(n.id,n.position)}
    onNodeClick={(e,n)=>{setEdge(null);select(n.id)}}
    onEdgeClick={(e,ed)=>{if(editable){if(active)select(null);setEdge(ed)}}}
    onPaneClick={()=>{setEdge(null);select(null)}}
    deleteKeyCode={null} elementsSelectable={false}
    onMove={(e,viewport)=>setZoom(viewport.zoom)}
    minZoom={.01} maxZoom={2} zoomOnDoubleClick={false}
    panOnDrag={allowPan} selectionOnDrag={false} connectOnClick connectionRadius={26}
    onlyRenderVisibleElements={false} preventScrolling={true}
    attributionPosition="bottom-right">
      <Background gap={20} size={1.15} color="#d6dbea"/>
   </ReactFlow>
   {editable&&<div className="canvas-tools float-bar" role="toolbar" aria-label="Workflow tools">
     <button className="bar-action" onClick={()=>add(active||'','next')} title={active?'Insert a step after the selected step':'Append a step'}><Plus size={17}/>Add step</button>
     <span className="sep"/>
     {b('Undo',Undo2,undo,!history.past.length)}
     {b('Redo',Redo2,redo,!history.future.length)}
     <span className="sep"/>
     <button onClick={arrange} title="Auto arrange" aria-label="Auto arrange" className="layout-button"><LayoutGrid size={16}/><span>Auto arrange</span></button>
   </div>}
   {edge&&editable&&<div className="remove-connection float-bar"><span>Step {data.numbers[edge.source]} → {data.numbers[edge.target]}</span><button className="danger" onClick={()=>{connect(edge.source,edge.target,false);setEdge(null)}}><Trash2 size={15}/>Disconnect</button>{b('Dismiss',X,()=>setEdge(null))}</div>}
   <div className="zoom-bar float-bar" role="toolbar" aria-label="Canvas view">
     {b('Zoom out',Minus,()=>rf.zoomOut({duration:130}),zoom<=.011)}
     <button className="zoom-number" title="Actual size" onClick={()=>rf.zoomTo(1,{duration:130})}>{Math.round(zoom*100)}%</button>
     {b('Zoom in',Plus,()=>rf.zoomIn({duration:130}),zoom>=1.999)}
     <span className="sep"/>
     {b('Fit workflow',Scan,()=>fit(170,true))}
     {b(expanded?'Exit focus':'Focus canvas',expanded?Minimize:Maximize,()=>setExpanded(!expanded))}
   </div>
   {!watch&&editable&&!active&&<div className="canvas-hint"><span className="dot-demo"/>Click to edit · Drag between dots to connect</div>}
 </div>
}
export function Canvas(props){
 return <ReactFlowProvider><Surface {...props}/></ReactFlowProvider>
}
