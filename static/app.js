'use strict'
const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]))
const icons={
play:'M6 4l13 8-13 8z',logo:'M5 5h14v4H5zM5 14h5v5H5zM13 16l2.2 2.5L20 13',
plus:'M12 5v14M5 12h14',edit:'M5 14l11-11 5 5-11 11-7 2zM13 6l5 5',trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7',
right:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',back:'M4 4v6h6M4 10a9 9 0 1 1 1 8',tree:'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4',
doc:'M5 3h10l4 4v14H5zM14 3v6h5M8 13h8M8 17h5',book:'M3 4q5-2 9 1 4-3 9-1v16q-5-2-9 1-4-3-9-1zM12 5v16',
file:'M3 7h18v13H3zM3 7V4h7l3 3',check:'M4 12l5 5L20 6',run:'M4 20V9M10 20V4M16 20v-8M22 20H2',mcp:'M6 3v4M18 3v4M3 7h18v5l-5 5H8l-5-5zM12 17v5',
save:'M4 3h13l4 4v14H4zM8 3v6h8V3M8 21v-8h9v8',out:'M12 3v12M7 10l5 5 5-5M4 15v6h16v-6',up:'M12 16V3M7 8l5-5 5 5M4 15v6h16v-6',
arrow:'M5 19 19 5M6 5h13v13',menu:'M3 6h18M3 12h18M3 18h18',settings:'M3 7h5M12 7h9M3 17h10M17 17h4M8 5h4v4H8zM13 15h4v4h-4z',close:'M6 6l12 12M6 18 18 6',copy:'M8 8h13v13H8zM3 16V3h13',
shield:'M12 2 3 6v6q0 6 9 10 9-4 9-10V6zM8 12l3 3 5-6',target:'M20 12a8 8 0 1 1-8-8M15 12a3 3 0 1 1-3-3M12 12l9-9M16 3v5h5',
time:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v6l4 2',layers:'M3 7l9-5 9 5-9 5zM3 12l9 5 9-5M3 17l9 5 9-5',eye:'M2 12Q12-3 22 12 12 27 2 12M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0'
}
function ic(k){return k?'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[k]+'"/></svg>':''}
function btn(a,t,k='',cls='',id='',parent=''){return `<button type="button" data-act="${a}" data-id="${esc(id)}" data-parent="${esc(parent)}" class="${cls}" title="${esc(t)}" aria-label="${esc(t)}">${ic(k)}${cls.includes('icon')?'':esc(t)}</button>`}
const opts=(arr,x)=>arr.map(([k,s])=>`<option value="${esc(k)}" ${k===x?'selected':''}>${esc(s)}</option>`).join('')
const pill=(v,c='')=>'<span class="pill '+c+'">'+esc(v)+'</span>'
const empty=(title,desc='')=>`<div class="empty"><h2>${esc(title)}</h2><p>${esc(desc)}</p></div>`
const names={suite:'Plan',question:'Question',group:'Category',metric:'Criterion',run:'Runs',settings:'Scoring rules',freeze:'snapshot'}
const palette=['#5c51d3','#0c967d','#d38524','#4588da','#bd5882']
const walk=arr=>arr.flatMap(it=>it.items?[it,...walk(it.items)]:[it])
const leaves=arr=>walk(arr).filter(n=>!n.items)
const sum=arr=>+leaves(arr).reduce((v,m)=>v+(Number(m.weight)||0),0).toFixed(6)
const all=()=>leaves(S.groups)
const branches=()=>walk(S.groups).filter(n=>n.items)
function groupOptions(arr,prefix=''){
 return arr.filter(n=>n.items).flatMap(n=>[[n.id,prefix+n.name],...groupOptions(n.items,prefix+n.name+' / ')])
}
let ruleLibrary=[],skills=[],activeEval=null,list=[],S=null,rev,tag,sid=localStorage.lastSuite||'audit',page=({regressions:'regressions',rules:'rules',catalog:'catalog',mcp:'mcp',studio:'studio',models:'models'})[new URLSearchParams(location.search).get('view')]||'tree',logs=[],cfg,formFn,stale=false
let query={},closed=new Set(),qpage=0,openQ=false,gen=0,toastTimer
const modal=$('#modal')
async function api(path,obj){
 const res=await fetch('/api/'+path,obj?{method:'POST',headers:{'Content-Type':'application/json','X-EvalDesk':'1'},body:JSON.stringify(obj)}:{})
 const x=await res.json();if(!res.ok)throw Error(x.error);return x
}
function toast(s){let t=$('#toast');t.textContent=s;t.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.hidden=true,3400)}
async function load(){
 const seq=++gen,[ls,available,profiles,rules]=await Promise.all([api('list'),api('library'),api('agents'),api('rules')]);if(seq!==gen)return;ruleLibrary=rules;list=ls;runners=profiles;models=profiles.filter(x=>x.url);setLibrary(available)
 studioModel=localStorage.studioModel??(models[0]?.id||runners.find(x=>x.installed)?.id||'')
 if(!currentModel())studioModel=''
 if(!list.some(s=>!s.removed&&s.id===sid))sid=list.find(s=>!s.removed)?.id||''
 if(sid){localStorage.lastSuite=sid;let [r,h,info]=await Promise.all([api('suite?id='+encodeURIComponent(sid)),api('history?id='+encodeURIComponent(sid)),api('evaluation?id='+encodeURIComponent(sid))]);if(seq!==gen)return;activeEval=info.job;planInfo=info.plan;S=r.data;rev=r.revision;tag=r.tag;logs=h}else S=null
 if(!cfg)cfg=await api('config')
 if(page==='regressions'){
  const notes=await api('regressions')
  if(seq===gen)regItems=notes
 }
 if(seq!==gen)return
 stale=false;render();watchEvaluation()
}
async function write(req){
 const result=await api('change',{sid,revision:rev,...req})
 if(modal.open)modal.close()
 if(req.action==='import'||(req.kind==='suite'&&req.action==='add')||req.action==='restore'||result.removed){sid=result.id;page='tree';query={};closed.clear();qpage=0}

 await load();toast(result.message)
 return result
}
function render(){
 const nav=(p,k,t)=>`<button class="nav ${page===p?'selected':''}" data-act="page" data-id="${p}">${ic(k)}${t}</button>`
 $('#side').innerHTML=`<div class="brand"><span class="logo">${ic('logo')}</span>EvalDesk<span class="fill"></span>${btn('menu','Close','close','icon mob')}</div>
 <div class="section row spread">Evaluation plans ${btn('add-suite','New plan','plus','icon')}</div>
 ${list.filter(v=>!v.removed).map(v=>`<button class="nav ${v.id===sid&&!['mcp','bin','catalog','models','studio','rules','regressions'].includes(page)?'selected':''}" data-act="suite" data-id="${esc(v.id)}">${ic(v.id==='generate'?'layers':'doc')}<span class="el">${esc(v.name)}</span><small>${v.questions}</small></button>`).join('')}
 <button class="nav" data-act="import">${ic('up')}Import plan</button>
 <div class="divider"></div><div class="section">Workspace</div>
 ${nav('studio','target','AI Studio')}${nav('regressions','time','Regressions')}${nav('rules','shield','Shared rules')}${nav('models','settings','Models')}${nav('catalog','layers','Skills')}${nav('bin','trash','Trash')}${nav('mcp','mcp','MCP setup')}
 <a class="nav" href="/article" target="_blank" rel="noopener">${ic('book')}Workflow guide<span class="fill"></span>${ic('arrow')}</a>
 <div class="foot"><span class="dot"></span>Local workspace<div class="sm">EvalDesk &nbsp; 1.10</div></div>`
 const project=S&&!['mcp','bin','catalog','models','studio','rules','regressions'].includes(page)
 $('#head').innerHTML=`<div class="row fill">${btn('menu','Menu','menu','icon mob')}<span class="row crumb muted">${project?'Evaluation plans':'Workspace'} ${ic('right')}</span><b class="el">${esc(project?S.name:page==='regressions'?'Regressions':page==='rules'?'Shared rules':page==='studio'?'AI Studio':page==='models'?'Models':page==='catalog'?'Skills':page==='mcp'?'MCP setup':page==='bin'?'Trash':'Evaluation plans')}</b></div><div class="row headerTools">${btn('refresh','Refresh','back','icon')}${project?btn('export','Export','out')+btn('freeze','Save snapshot','save')+btn('evaluate',evalLabel(),'play','primary'):page==='regressions'?btn('reg-new','New regression','plus','primary'):page==='rules'?btn('rule-new','New rule','plus','primary'):page==='catalog'?btn('skill-import','Import skill','up','primary'):page==='models'?btn('studio-model','Add model','plus','primary'):page==='mcp'||page==='studio'&&S?'':btn('add-suite','New plan','plus','primary')}</div>`
 let main=''
 if(project){
  const tabs=[['tree','Rubric','tree'],['question','Questions','book',S.questions.length],['run','Runs','run',S.runs.length],['log','History','time']]
  main=`<div class="lead"><div><div class="row"><h1 class="wrap">${esc(S.name)}</h1>${pill(tag||'Draft',tag?'green':'amber')}${btn('edit-suite','Edit plan','edit','icon')}</div><div class="muted">${bindingButton()} Version #${rev} · ${S.questions.length} questions · ${new Set(S.questions.map(q=>q.topic)).size} topics</div></div><div class="plan-actions">${page==='tree'?btn('studio-rubric','Optimize rubric','layers'):page==='question'?btn('studio-draft','Generate questions','layers')+btn('add-question','Add question','plus','primary'):page==='run'?btn('add-run','Record score','plus','primary'):btn('delete-suite','Delete plan','trash','danger')}</div></div>
 <div class="tabs">${tabs.map(([k,t,z,n])=>`<button class="tab ${page===k?'selected':''}" data-act="page" data-id="${k}">${ic(z)}${t}${n!=null?'<span class="counter">'+n+'</span>':''}</button>`).join('')}</div>`
 }
 $('#content').innerHTML='<div id="stale" hidden class="stale note warn">Local data changed. Refresh before continuing. '+btn('refresh','Refresh')+'</div>'+main+(page==='regressions'?regressionPage():page==='rules'?sharedPage():page==='studio'?studioPage():page==='models'?modelPage():page==='catalog'?libraryPage():page==='mcp'?connectPage():page==='bin'?trashPage():!S?empty('No plans yet','Create a plan above or import one from the sidebar. JSON.'):page==='tree'?tree():page==='question'?questions():page==='run'?records():logPage())
 if(page==='question'&&S)rows()
 if(page==='catalog')fillLibrary()
 if(page==='regressions')regList()
}
function tools(kind,key,parent=''){return '<div class="actions">'+btn('edit-'+kind,'Edit '+names[kind],'edit','icon',key,parent)+btn('delete-'+kind,'Delete '+names[kind],'trash','icon danger',key,parent)+'</div>'}
function tree(){
 const total=sum(all()),c=S.settings,ready=total===100&&all().every(n=>n.weight>0)&&branches().every(n=>n.items.length)
 return `<div class="layout"><div class="card" id="treeCard">${outline()}</div>
 <div class="stack"><div class="card pad"><h2>Score breakdown</h2><div class="row spread" style="margin-top:13px"><div class="num">${total} <small>/ 100 pts</small></div>${pill(ready?'Balanced':'Unbalanced',ready?'green':'amber')}</div>
 <div class="bar">${S.groups.map((v,i)=>`<i style="background:${palette[i%5]};flex:${sum(v.items)}"></i>`).join('')}</div>
 ${S.groups.map((v,i)=>`<div class="legend"><i style="background:${palette[i%5]}"></i><span class="wrap fill">${esc(v.name)}</span><b>${sum(v.items)} pts</b></div>`).join('')}</div>
 <div class="card pad rule-side"><div class="row spread"><h2>Shared rules</h2>${btn('rule-plan','Link rules','plus','plain link')}</div>
 <p>${rulePills(c)||'Link a rule to grade every question in this plan.'}</p>
 ${btn('page','Manage shared rules','','plain link','rules')}</div>
 <div class="card pad rule-side"><div class="row spread"><h2>Review preferences</h2>${btn('preferences','Manage','settings','plain link')}</div><small>Personalize subjective grading for this skill.</small></div>
 <div class="card pad score"><div class="row spread" style="margin:0 0 13px"><h2>Scoring rules</h2>${btn('edit-settings','Edit scoring rules','settings','icon')}</div>
 ${[['Pass mark',c.threshold+' pts'],['Rounds',c.rounds],['Minimum per criterion',c.minimum+' pts'],['Mean clarity',c.average+' pts'],['Minimum clarity',c.floor+' pts']].map(([k,v])=>`<div class="row spread"><small>${k}</small><b>${v}</b></div>`).join('')}
 <div class="rule"><div class="divider"></div><p>${esc(c.policy)}</p><h3 class="row shade">${ic('shield')}Independence check</h3><p>${esc(c.independence)}</p></div></div>
 <div class="muted sm">Snapshots preserve your current work without changing release rules.</div></div></div>`
}
function questions(){
 const criteria=nodePaths(S.groups),topics=Array.from(new Set(S.questions.map(q=>q.topic))).map(t=>[t,t])
 return questionContext()+`<div class="card"><div class="filters"><input type="search" id="query" placeholder="Find an ID, prompt or rubric…" value="${esc(query.q)}"><select aria-label="Criterion" id="criteria">${opts([['','All criteria'],...criteria,['-','Unlinked']],query.c)}</select><select aria-label="Topic" id="topic">${opts([['','All topics'],...topics],query.t)}</select><select aria-label="Set" id="segment">${opts([['','All sets'],['Core','Core'],['Extended','Extended']],query.s)}</select></div><div class="row spread" style="padding:10px 18px 0"><span id="hits" class="muted"></span><div>${btn('clear','Reset','','plain')}${btn('reveal',openQ?'Hide rubrics':'Show rubrics','','plain link')}</div></div><div id="qlist"></div></div>`
}
function rows(){
 const inScope=withinScope(query.c)
 const arr=S.questions.filter(t=>(!query.q||[t.id,t.topic,t.prompt,t.rubric,t.label].join(' ').toLowerCase().includes(query.q.toLowerCase()))&&inScope(t)&&(!query.t||t.topic===query.t)&&(!query.s||t.segment===query.s))
 const pages=Math.max(1,Math.ceil(arr.length/12))
 qpage=Math.max(0,Math.min(pages-1,qpage))
 $('#hits').textContent='Total '+arr.length+(arr.length===1?' question':' questions')
 $('#qlist').innerHTML=(arr.slice(qpage*12,qpage*12+12).map(t=>`<div class="q"><div class="row"><b class="mono">${esc(t.id)}</b>${pill(t.segment==='Core'?'Core':'Extended',t.segment==='Core'?'':'green')}<span class="muted fill wrap">${esc(t.topic)}</span>${btn('blind','Copy prompt','copy','icon',t.id)}${tools('question',t.id)}</div><p>${esc(t.prompt)}</p><details ${openQ?'open':''}><summary>Scoring guide</summary><div class="ref">${pill(t.label)}<p>${esc(t.rubric)}</p>${rulePills(t)}<small>${esc(walk(S.groups).filter(m=>t.criteria.includes(m.id)).map(m=>m.name).join(' · ')||'Separate check')}</small>${Object.keys(t.extra).length?'<details><summary>Extra fields</summary><pre>'+esc(JSON.stringify(t.extra,null,2))+'</pre></details>':''}</div></details></div>`).join('')||empty('No matching questions','Try different filters or add a question.'))+`<div class="row spread pager"><small>Page ${qpage+1} / ${pages} </small><div class="row"><button data-act="prev" ${qpage?'':'disabled'}>Previous</button><button data-act="next" ${qpage+1<pages?'':'disabled'}>Next</button></div></div>`
}
function records(){
 return '<div class="note brief">Each round is saved separately. Open a report for individual ratings. Scores are for regression tracking only.</div><div class="card">'+(S.runs.map(r=>`<div class="entry"><div class="row"><h2 class="fill wrap">${esc(r.name)} · Round ${r.round}</h2><strong class="shade">${r.score} pts</strong>${r.detail?.runId?btn('evaluate','View report','run','plain link',r.detail.runId):tools('run',r.id)}</div><small>${esc(r.date)} ${esc(r.version)}</small><p class="wrap">${esc(r.note)}</p><details><summary>Score details</summary><pre>${esc(JSON.stringify(r.detail,null,2))}</pre></details></div>`).join('')||empty('No results yet','Run an evaluation or record a score with its supporting evidence.'))+'</div>'
}
function logPage(){
 return '<div class="card">'+logs.map((r,i)=>`<div class="entry row"><div class="fill wrap"><b>#${r.rev} ${esc(r.reason)}</b> ${i===0?pill('Current','green'):''}<div class="muted">${esc(r.at)} · ${esc(r.author)}</div></div>${btn('past','View','eye','plain',r.rev)}${i&&!r.removed?btn('restore','Restore','back','',r.rev):''}</div>`).join('')+'</div>'
}
function trashPage(){
 return '<div class="stack"><h1>Trash</h1><p class="muted">Restore deleted plans here. Recover individual questions and scores from plan history.</p><div class="card">'+(list.filter(s=>s.removed).map(s=>`<div class="entry row"><b class="fill wrap">${esc(s.name)}</b><small>${s.questions} questions</small>${btn('undelete','Restore plan','back','',s.id)}</div>`).join('')||empty('Trash is empty'))+'</div></div>'
}
let examplePlan='',examplesZh=false
function connectPage(){
 const plans=list.filter(p=>!p.removed), plan=plans.find(p=>p.id===examplePlan)||plans.find(p=>p.id===sid&&p.skill)||plans.find(p=>p.skill)||plans[0]
 const target=plan?('“'+plan.name+'”'+(plan.skill?' ('+plan.skill+')':'')):'[plan name]'
 const prompts=[
  ['layers','Explore skills','List my skills and show which ones have no evaluation plan.','列出我的技能，找出还没有评估方案的技能。'],
  ['tree','Create a plan','Create a 100-point evaluation plan for [skill] with 5 starter questions.','为 [技能名] 创建一套百分制评估方案，生成 5 道初始题。'],
  ['doc','Draft test cases','Draft 5 evaluation questions for '+target+'. Show me the drafts before saving.','为'+target+'生成 5 道评估用例，先给我看草稿，不写入题库。'],
  ['plus','Add test cases','Add 3 new edge cases to '+target+'. Check for duplicates and link each case to a scoring criterion.','给'+target+'补充 3 道边界用例，先查重，再写入题库并关联评分项。'],
  ['play','Run an evaluation','Evaluate '+target+' with Codex. Show me the scope before starting.','用 Codex 评估'+target+'，启动前告诉我题量、轮次和发送范围。'],
  ['run','Check results','Check progress for '+target+'. If finished, summarize scores and where points were lost.','查看'+target+'的评估进度，完成后汇总各项得分及扣分原因。'],
  ['time','Remember a correction','Turn my corrections in this chat into a regression question for the skill I used. Update it if it exists. Do not run it.','把这次改法记成刚才所用技能的回归题。已有同一题就更新，先不跑评估。'],
  ['time','Save a snapshot','Save a snapshot of '+target+' named “Before revisions”.','给'+target+'保存一个名为“修改前”的快照。']
 ]
 return `<div class="stack mcp-page">
 <section class="card pad">
 <div class="row spread"><div class="row"><h1>EvoDesk</h1>${pill('Full access','green')}</div>${btn('copy','Copy config','copy','primary','full')}</div>
 <p>Connect a trusted local MCP client to read skills, edit plans and questions, run evaluations and restore versions.</p>
 <details><summary>Connection details</summary>
 <p class="muted">Merge this entry into your client’s stdio MCP settings, then reconnect. The client can read answer keys and delete records. Keep it separate from the agent answering questions.</p>
 <pre class="config">${esc(JSON.stringify(cfg.full,null,2))}</pre></details></section>
 <section class="card"><div class="pad"><h2>Try it in chat</h2>
 <p class="muted">In a connected ChatGPT / Codex session, type <strong>EvoDesk</strong>, a space and your request. Copy an example or use your own words.</p>
 <div class="row mcp-select">${plans.length?`<select id="example-plan" aria-label="Example plan">${plans.map(p=>`<option value="${esc(p.id)}" ${p===plan?'selected':''}>${esc(p.name)}</option>`).join('')}</select>`:''}
 <select id="example-lang" aria-label="Example language"><option value="en">English</option><option value="zh" ${examplesZh?'selected':''}>中文</option></select></div>
 ${plan&&!plan.skill?'<p class="muted">Link a skill to this plan before starting an evaluation.</p>':''}</div>
 ${prompts.map(([icon,title,en,zh],i)=>`<div class="mcp-example">${ic(icon)}<div><b>${title}</b><p id="prompt-${i}"><strong>EvoDesk</strong> ${esc(examplesZh?zh:en)}</p></div>${btn('example','Copy prompt · '+title,'copy','icon',i)}</div>`).join('')}
 <div class="pad muted">Keep EvalDesk running to start, pause or resume evaluations. The selected agent may send evaluation data to its provider and use paid quota. Review critical findings in EvalDesk.</div>
 </section></div>`
}
document.addEventListener('change',e=>{
 if(e.target.id==='example-plan')examplePlan=e.target.value
 else if(e.target.id==='example-lang')examplesZh=e.target.value==='zh'
 else return
 render()
})
function dialog(title,body,fn,action='Save',danger=false){
 $('#fields').innerHTML='<div class="row spread"><h2>'+esc(title)+'</h2>'+btn('cancel','Close','close','icon')+'</div>'+body
 $('#error').textContent='';$('#save').textContent=action;$('#save').className=danger?'danger':'primary';$('#save').hidden=!fn;formFn=fn
 modal.showModal();modal.scrollTop=0
}
$('#edit').onsubmit=async e=>{
 e.preventDefault();if(!formFn)return
 $('#save').disabled=true
 try{await formFn(new FormData(e.currentTarget))}catch(err){$('#error').textContent=err.message;modal.scrollTop=modal.scrollHeight}
 finally{$('#save').disabled=false}
}
function edit(kind,id,parent){
 let o=({suite:S,settings:S?.settings,group:S&&branches().find(v=>v.id===id),metric:allIf().find(v=>v.id===id),question:S?.questions.find(v=>v.id===id),run:S?.runs.find(v=>v.id===id)})[kind]||{}
 if(kind==='suite'&&!id)o={}
 const add=!id&&kind!=='settings'
 const input=(k,l,type='text',fallback='',req=true)=>`<label>${l}<input name="${k}" type="${type}" value="${esc(o[k]??fallback)}" ${type==='number'?'min="0" step="any"':''} ${req?'required':''}></label>`
 const ta=(k,l,n,req=true)=>`<label>${l}<textarea rows="${n}" name="${k}" ${req?'required':''}>${esc(['extra','detail'].includes(k)?JSON.stringify(o[k]||{},null,2):o[k])}</textarea></label>`
 const sel=(k,l,a,x)=>`<label>${l}<select name="${k}">${opts(a,o[k]??x)}</select></label>`
 const grid=(...a)=>'<div class="grid">'+a.join('')+'</div>'
 let body=''
 if(kind==='suite')body=input('name','Plan name')+bindingSelect(o.skill)+(add?'<p class="muted">Add categories and criteria directly in the rubric.</p>':'')
 if(kind==='freeze')body=input('name','Snapshot name')+'<p class="muted">You can restore the saved version later.</p>'
 if(kind==='settings')body=grid(...[['threshold','Pass mark per round'],['rounds','Rounds'],['minimum','Minimum score per criterion'],['average','Mean clarity'],['floor','Minimum clarity per response']].map(([k,l])=>input(k,l,'number')))+ta('policy','Additional requirements',3,false)+ta('independence','Independence check',3,false)+'<div class="note">These settings apply to the local plan. Existing snapshots stay unchanged.</div>'
 if(kind==='question')body=grid(add?input('id','Question ID','text','Q-'+Date.now().toString().slice(-6)):'<label>Question ID '+esc(id)+'</label>',sel('segment','Set',[['Core','Core'],['Extended','Extended']],'Extended'),input('topic','Topic name','text',query.t||currentNode()?.name||'Uncategorized'),input('label','Label or outcome','text','General'))+ta('prompt','Prompt shown to the skill',5)+ta('rubric','Scoring guide · Evaluator only',4)+'<label>Linked criteria</label><div class="checks">'+nodePaths(S.groups).map(([id,name])=>({id,name})).map(v=>`<label><input type="checkbox" value="${v.id}" name="criteria" ${(o.criteria||[query.c]).includes(v.id)?'checked':''}>${esc(v.name)}</label>`).join('')+'</div><details style="margin-top:14px"><summary>Extra grading fields</summary>'+ta('extra','JSON object',5,false)+'</details>'
 if(kind==='run')body=grid(input('name','Skill version or batch'),input('date','Date','date',new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10)),input('round','Round','number',1),input('score','Score','number'),input('version','Rubric version','text','#'+rev))+ta('note','Notes and evidence',4,false)+ta('detail','Score details or evidence IDs · JSON object',4,false)
 if(kind==='question')body+=gradingType(o,'Follow each criterion')
 if(kind==='settings'||kind==='question')body+=rulePicker(o,kind==='settings'?'Apply to all questions in this plan.':'Apply to this question. Plan and category rules are inherited.')
 dialog((kind==='freeze'?'Save ':kind==='settings'?'Edit ':add?'New ':'Edit ')+names[kind].toLowerCase(),body,async f=>{
  let v=Object.fromEntries(f),move=v.move;delete v.move
  if(kind==='settings'||kind==='question')v.ruleIds=f.getAll('ruleIds')
  if(kind==='suite'){
   const available=await api('skills')
   if(!v.skill||!available.some(x=>x.name===v.skill))throw Error('Select an available skill.')
   if(!add&&v.skill!==S.skill&&activeEval)throw Error('Finish or stop the current evaluation before switching skills.')
  }
  for(let k of ['extra','detail'])if(k in v){try{v[k]=JSON.parse(v[k]||'{}')}catch{throw Error('Enter a valid JSON object')}}
  for(let k of ['weight','threshold','minimum','rounds','average','floor','score','round'])if(k in v)v[k]=Number(v[k])
  if(kind==='question'){v.criteria=f.getAll('criteria');if(add){
    const c=v.criteria.includes(query.c)?query.c:(!v.criteria.length?'-':'')
    query={c,direct:query.direct};qpage=Math.floor(S.questions.filter(withinScope(c)).length/12)
   }}
  return write({action:kind==='freeze'?'freeze':add?'add':'edit',kind,id,parent:add&&move?move:parent,move,value:v})
 })
}
function allIf(){return S?all():[]}
function download(v,name){
 const url=URL.createObjectURL(new Blob([JSON.stringify(v,null,2)],{type:'application/json'})),a=document.createElement('a')
 a.href=url;a.download=name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1500)
}
function confirmChange(t,msg,req,button='Confirm deletion'){
 dialog(t,'<p class="wrap">'+esc(msg)+'</p>',()=>write(req),button,true)
}
async function copy(v){
 try{await navigator.clipboard.writeText(v);toast('Copied')}catch{dialog('Copy manually','<textarea readonly rows="10">'+esc(v)+'</textarea>')}
}
async function act(a,id,p){
 if(a.startsWith('reg-'))return regressionAction(a,id)
 if(a==='preferences')return preferenceDialog()
 if(a.startsWith('rule-'))return ruleAction(a,id)
 if(a.startsWith('studio-'))return studioAction(a,id)
 if(a.startsWith('skill-'))return libraryAction(a,id)
 if(a==='evaluate'){if(!id&&!activeEval)return act('page','studio');return showEvaluation(id)}
 if(a==='cancel')return modal.close()
 if(a==='menu')return $('#side').classList.toggle('open')
 $('#side').classList.remove('open')
 if(a==='suite'||a==='page'){if(a==='suite'){sid=id;closed.clear()}if(page==='tree')treeScroll=window.scrollY;page=a==='suite'?'tree':id;query={};qpage=0;openQ=false;await load();scrollTo(0,page==='tree'&&a==='page'?treeScroll:0);return}
 if(a==='import')return $('#upload').click()
 if(a==='refresh')return page==='catalog'?refreshLibrary(true):load()
 if(a.startsWith('tree-'))return treeAction(a.slice(5),id)
 if(a==='bind')return edit('suite',sid)
 if(a==='freeze')return edit('freeze')
 if(a.startsWith('add-')||a.startsWith('edit-'))return edit(a.split('-')[1],a==='edit-suite'?sid:id,p)
 if(a.startsWith('delete-')){
  let kind=a.split('-')[1]
  const obj=kind==='suite'?S:(kind==='group'?branches():kind==='metric'?all():kind==='question'?S.questions:S.runs).find(x=>x.id===id)
  return confirmChange('Delete '+names[kind]+'?','Delete “'+(obj.name||obj.id)+'”. '+(kind==='suite'?'You can restore it from Trash.':'Restore the previous plan from History to undo this deletion.'),{kind,action:'delete',id,parent:p})
 }
 if(a==='export')return download(S,S.name+'-Draft-'+rev)
 if(a==='example')return copy($('#prompt-'+id).textContent)
 if(a==='copy')return copy(JSON.stringify(cfg[id],null,2))
 if(a==='blind')return copy(S.questions.find(q=>q.id===id).prompt)
 if(a==='expand')closed=closed.size?new Set():new Set(branches().map(g=>g.id))
 if(a==='fold')closed.has(id)?closed.delete(id):closed.add(id)
 if(a==='filter'){treeScroll=window.scrollY;query={c:id};qpage=0;page='question';scrollTo(0,0)}
 if(a==='prev'||a==='next'){qpage+=a==='prev'?-1:1;rows();scrollTo(0,0);return}
 if(a==='clear'){query={};qpage=0}
 if(a==='reveal')openQ=!openQ
 if(a==='past'){
  let past=await api('suite?id='+encodeURIComponent(sid)+'&rev='+id)
  return dialog('Version #'+id,'<p class="muted">This snapshot is read-only. Export and import it to create an independent plan.</p><pre>'+esc(JSON.stringify(past.data,null,2))+'</pre>',()=>{download(past.data,'Version-'+id);modal.close()},'Export snapshot')
 }
 if(a==='restore')return confirmChange('Restore version #'+id+'?','Restore questions, rubric, rules and scores. The current version stays in History.',{action:'restore',target:+id},'Restore')
 if(a==='undelete'){
  const latest=list.find(v=>v.id===id),r=(await api('history?id='+encodeURIComponent(id))).find(h=>!h.removed)
  return write({action:'restore',sid:id,revision:latest.revision,target:r.rev})
 }
 render()
}
document.addEventListener('click',e=>{
 const x=e.target.closest('[data-act]')
 if(x){const t=x.dataset;if(!allowNavigation(t.act))return;act(t.act,t.id,t.parent).catch(err=>toast(err.message))}
 else if(!e.target.closest('aside'))$('#side').classList.remove('open')
})
document.addEventListener('input',e=>{
 const k=({query:'q',criteria:'c',topic:'t',segment:'s'})[e.target.id]
 if(k){query[k]=e.target.value;qpage=0;if(k==='c'){delete query.direct;$('#questionContext').outerHTML=questionContext()}rows()}
})
$('#upload').onchange=async e=>{
 try{let f=e.target.files[0];if(!f)return;if(f.size>6000000)throw Error('File too large');let v=JSON.parse(await f.text());await write({action:'import',value:v})}catch(err){toast('Import failed. '+err.message)}finally{e.target.value=''}
}
window.addEventListener('focus',async()=>{
 if(page==='regressions'||!S||modal.open||$('#association').open||$('#evaluation').open)return
 try{const latest=await api('list');if(JSON.stringify(latest)!==JSON.stringify(list)&&$('#stale'))$('#stale').hidden=false}catch{}
})
const initialView=new URLSearchParams(location.search)
if(page==='studio'&&initialView.has('plan'))sid=initialView.get('plan')
load().then(()=>{
 if(page==='studio'&&sid===initialView.get('plan')&&initialView.get('run'))return showEvaluation(initialView.get('run'))
}).catch(e=>toast('Could not load local data. '+e.message))
