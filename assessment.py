"""Private evaluation sessions, pinned to immutable suite revisions."""
from core import connect,check,uid,unpack,row,save,js,text,num,nodes
import datetime,json,threading
import model_runner as ai
import studio,catalog,shared_rules,preferences

def install():
    with connect(True) as db:
        preferences.install(db)
        db.execute("""CREATE TABLE IF NOT EXISTS sessions(
            id TEXT PRIMARY KEY, sid TEXT NOT NULL, base INTEGER NOT NULL, name TEXT NOT NULL,
            mode TEXT NOT NULL, status TEXT NOT NULL, seq INTEGER DEFAULT 1,
            started TEXT DEFAULT (datetime('now','localtime')), meta TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS attempts(
            job TEXT, cycle INTEGER, pos INTEGER, answer TEXT, rating TEXT, ref TEXT,
            PRIMARY KEY(job,cycle,pos))""")
        db.execute("CREATE TABLE IF NOT EXISTS revisions(job TEXT PRIMARY KEY,original TEXT,candidate TEXT)")
        db.execute("UPDATE sessions SET status='paused' WHERE status IN ('running','stopping')")
        db.execute("CREATE INDEX IF NOT EXISTS active_sid ON sessions(sid,status)")

def stamp():
    return datetime.datetime.now().isoformat(timespec='seconds')

def definitions(s):
    weights={x['id']:x for x in nodes(s['groups']) if 'items' not in x}
    lookup={x['id']:x for x in nodes(s['groups'])}
    return weights,lookup

def plan(s):
    weights,lookup=definitions(s)
    used=set(k for q in s['questions'] for k in q['criteria'])
    errors=[]
    if not s['questions']:errors.append('Add a question first.')
    if not weights or round(sum(m['weight'] for m in weights.values()),6)!=100:errors.append('Set the total weight to 100 points.')
    for m in lookup.values():
        if 'items' in m:
            if not m['items']:errors.append('Add children to “'+m['name']+'”.')
        elif not m['weight']:errors.append('Assign a weight to “'+m['name']+'”.')
        elif m['id'] not in used:errors.append('“'+m['name']+'” needs a linked question.')
    return dict(errors=errors,count=len(s['questions']),rounds=s['settings']['rounds'],
                separate=sum(not set(q['criteria']).intersection(weights) for q in s['questions']))

events={}
lock=threading.Lock()

def active(db,sid):
    return db.execute("SELECT * FROM sessions WHERE sid=? AND status NOT IN ('done','cancelled')",(sid,)).fetchone()

def find(db,sid,job):
    r=db.execute("SELECT * FROM sessions WHERE sid=? AND id=?",(sid,job)).fetchone()
    check(r,'Item details are unavailable. Imported plans contain score summaries only.')
    return r

def progress(db,r):
    meta=json.loads(r['meta'])
    meta.pop('styleMemory',None)
    meta.pop('regressionMemory',None)  # Do not expose private metadata from older jobs.
    if meta.get('optimization'):
        for field in ('directions','lastDirections'):
            meta['optimization'].pop(field,None)
    answered,done=db.execute("SELECT count(answer),count(rating) FROM attempts WHERE job=?",(r['id'],)).fetchone()
    return dict(id=r['id'],agent=r['mode'],agentLabel=meta.get('providerLabel') or ai.label(r['mode']),base=r['base'],name=r['name'],state=r['status'],seq=r['seq'],
        started=r['started'],answered=answered,done=done,**meta)

def attempts(db,r):
    return db.execute("SELECT * FROM attempts WHERE job=? ORDER BY cycle,pos",(r['id'],)).fetchall()

def adjusted_rating(g,decisions):
    scores=dict(g['scores'])
    pending=confirmed=0
    for flag in g['flags']:
        key=flag['key']
        decision=decisions.get(key)
        if decision=='dismiss':scores[key]=100
        elif decision=='confirm':confirmed+=1
        else:pending+=1
    ok=g['ok'] or (bool(decisions) and not pending and all(v==100 for v in scores.values())
                   and all(v=='dismiss' for v in decisions.values()))
    return scores,ok,confirmed,pending

def scorecard(db,r,s,meta,version):
    """Summarize one revision on demand. Official scores still come from finish()."""
    opt=meta.get('optimization') or {}
    current=opt.get('step',0)
    step=current if version=='current' else int(version)
    check(0<=step<=current,'Unknown revision.')
    history=next((x for x in opt.get('history',[]) if x['step']==step),None)
    check(step==current or history is not None,'Revision unavailable.')
    key=r['id'] if step==current else r['id']+':'+str(step)
    weights,_=definitions(s)
    settings=s['settings']
    rows=[dict(id=q['id'],topic=q.get('topic',''),prompt=q['prompt'][:240],attempts=[]) for q in s['questions']]
    rounds={}
    records=db.execute('SELECT cycle,pos,rating,ref FROM attempts WHERE job=? ORDER BY cycle,pos',(key,))
    for record in records:
        if not record['rating']:continue
        g=json.loads(record['rating'])
        cycle=record['cycle']
        scores,ok,confirmed,pending=adjusted_rating(g,json.loads(record['ref'] or '{}'))
        parts=rounds.setdefault(cycle,{})
        points=weight=0
        for k,v in scores.items():
            if k not in weights:continue
            parts.setdefault(k,[]).append(v)
            weight+=weights[k]['weight']
            points+=weights[k]['weight']*v
        state='review' if pending else 'failed' if not ok or confirmed else 'passed'
        rows[record['pos']]['attempts'].append(dict(cycle=cycle,state=state,
            score=round(points/weight,6) if weight else None,reason=g.get('reason',''),
            critical=bool(confirmed)))
    for item in rows:
        attempts_=item['attempts']
        states={a['state'] for a in attempts_}
        item['state']=('failed' if 'failed' in states else 'review' if 'review' in states
                       else 'passed' if len(attempts_)==settings['rounds'] else 'pending')
        item['score']=min((a['score'] for a in attempts_ if a['score'] is not None),default=None)
    # Partial rounds use only criteria with grades. Standalone checks carry no points.
    totals=[]
    for parts in rounds.values():
        total=sum(weights[k]['weight'] for k in parts)
        if total:totals.append(sum(weights[k]['weight']*sum(v)/len(v) for k,v in parts.items())/total)
    result=history or (meta if r['status']=='done' else {})
    blocks=[dict(cycle=n,reason=reason) for n,entry in enumerate(result.get('rounds' if history else 'results',[]),1)
            for reason in entry['blocks']]
    estimate=min(totals,default=None)
    if step==current and estimate is not None and (meta.get('independence') or {}).get('status') in ('违规','violation'):
        estimate=min(59,estimate)
    return dict(rows=rows,step=step,plan=s['name'],threshold=settings['threshold'],blocks=blocks,
                score=result.get('score',estimate),verdict=result.get('verdict'))

def status(sid,job='',detail=False,scores=None):
    with connect() as db:
        live=row(db,sid)
        r=find(db,sid,job) if job else active(db,sid)
        if not r:
            s=unpack(live)
            p=plan(s)
            try:p['digest']=ai.skill(s['skill'])[1]
            except (ValueError,OSError) as e:p['errors'].append(str(e) if isinstance(e,ValueError) else 'Cannot read the skill file.')
            p['agents']=ai.available()
            return dict(plan=p,revision=live['rev'])
        out=progress(db,r)
        if scores is not None or detail or r['status']=='review':
            s=unpack(row(db,sid,r['base']))
        if scores is not None:out['card']=scorecard(db,r,s,out,scores)
        if detail or r['status']=='review':
            out['items']=[]
            out['criteria']={k:m['name'] for k,m in definitions(s)[1].items()}
            for a in attempts(db,r):
                q=s['questions'][a['pos']]
                g=json.loads(a['rating']) if a['rating'] else {}
                if not detail and (not g.get('flags') or len(g['flags'])==len(json.loads(a['ref'] or '{}'))):continue
                out['items'].append(dict(cycle=a['cycle'],pos=a['pos'],qid=q['id'],prompt=q['prompt'],
                    rubric=q['rubric'],comparable=not ai.isword(q),answer=a['answer'],rating=g,decisions=json.loads(a['ref'] or '{}')))
        return dict(job=out)

def update(db,job,state=None,**fields):
    data=db.execute('SELECT meta,status FROM sessions WHERE id=?',(job,)).fetchone()
    m=json.loads(data['meta']);m.update(fields)
    db.execute("UPDATE sessions SET meta=?,seq=seq+1,status=? WHERE id=?",(js(m),state or data['status'],job))

def flags_for(s,q,rating):
    out=[]
    kinds=preferences.modes(s,q)
    for root in s['groups']:
        if root.get('priority')!='high':continue
        for n in nodes([root]):
            k=n['id']
            if k in q['criteria'] and kinds[k]!='objective' and rating['scores'].get(k,100)<100:
                out.append(dict(key=k,group=root['name'],item=n['name'],score=rating['scores'][k]))
    return out

def finish(db,r,s):
    weights,lookup=definitions(s)
    c=s['settings']
    meta=json.loads(r['meta'])
    records=attempts(db,r)
    check(len(records)==len(s['questions'])*c['rounds'],'Evaluation incomplete')
    pending=sum(len(json.loads(a['rating'])['flags'])-len(json.loads(a['ref'] or '{}')) for a in records)
    if pending:
        update(db,r['id'],'review',pending=pending,stage='Waiting for review')
        return
    live=row(db,r['sid']);check(not live['removed'],'Restore the plan first')
    current=unpack(live)
    results=[]
    for cycle in range(1,c['rounds']+1):
        grades={k:[] for k in weights}
        checks=0;issues=[];blocks=[];confirmed=0;hard_failure=False
        for a in records:
            if a['cycle']!=cycle:continue
            q=s['questions'][a['pos']]
            g=json.loads(a['rating']);decisions=json.loads(a['ref'] or '{}')
            adjusted,ok,confirmed_count,_=adjusted_rating(g,decisions)
            confirmed+=confirmed_count
            for k,v in adjusted.items():
                if k in grades:grades[k].append(v)
            if not ok:hard_failure=True
            if g['separate'] is not None:
                checks+=1
                if not ok:blocks.append(q['id']+' failed the separate check')
            if not ok or any(v<100 for v in adjusted.values()):issues.append(q['id'])
        if confirmed:blocks.append('Critical issues confirmed  '+str(confirmed)+'  times')
        parts=[];score=0
        for k,m in weights.items():
            check(grades[k],'Missing rating')
            mean=sum(grades[k])/len(grades[k]);earned=mean*m['weight']/100
            score+=earned
            clarity='清晰度' in m['name'] or 'clarity' in m['name'].casefold()
            if mean<(c['average'] if clarity else c['minimum']) or (clarity and min(grades[k])<c['floor']):
                blocks.append(m['name']+' fell below its minimum')
            parts.append(dict(name=m['name'],points=round(earned,4),weight=m['weight'],count=len(grades[k])))
        if meta['independence']['status'] in ('violation',):
            score=min(59,score);blocks.append('Failed the independence check')
        if score+1e-9<c['threshold']:blocks.append('Below the pass mark')
        if hard_failure and not blocks:blocks.append('A required check failed')
        result=dict(cycle=cycle,score=round(score,6),parts=parts,blocks=blocks,issues=issues,checks=checks,confirmed=confirmed)
        results.append(result)
    score=min(x['score'] for x in results)
    verdict='Failed' if any(x['blocks'] for x in results) else 'Passed'
    opt=meta.get('optimization')
    if opt:
        if not opt['history'] or opt['history'][-1]['step']!=opt['step']:
            opt['history'].append(dict(step=opt['step'],digest=meta['digest'],score=score,verdict=verdict,
                                       rounds=[dict(parts=x['parts'],blocks=x['blocks']) for x in results]))
        opt['eligible']=verdict=='Passed' and score>=opt['target']
        if not opt['eligible'] and opt['step']<opt['limit'] and not opt.get('stopReason'):
            opt['rewrite']=True
            update(db,r['id'],'running',optimization=opt,stage='Improving a private copy',pending=0)
            return True
    agent_label=meta.get('providerLabel') or ai.label(r['mode'])
    if opt and opt['step']:agent_label+=' · Candidate '+str(opt['step'])
    for result in results:
        current['runs'].append(dict(id=uid(),name=r['name'],round=result['cycle'],score=result['score'],
            note=agent_label+' · '+verdict+' · Lowest round score  '+str(score)+' · Regression run',date=datetime.date.today().isoformat(),
            version=meta.get('skillLabel',s['skill'])+' · '+meta['digest'][:10]+' · Plan #'+str(r['base']),
            detail={'Agent':agent_label,'Skill':s['skill'],'Skill SHA256':meta['digest'],'runId':r['id'],'Round':result,'Independence':meta['independence']}))
    save(db,current,'EvalDesk','Completed evaluation · '+r['name'])
    update(db,r['id'],'done',optimization=opt,stage='Complete',pending=0,results=results,score=score,verdict=verdict)

def rewrite_feedback(s,records,rounds):
    # Previously saved test-only questions must never guide a rewrite, even
    # when resuming a paused job. No legacy notes or source tables are read.
    if not s.get('regressionPlan'):
        return rounds
    weights,_=definitions(s)
    grades={}
    for a in records:
        tag=s['questions'][a['pos']].get('regression')
        if not isinstance(tag,dict) or tag.get('holdout') is not False:continue
        scores,ok,confirmed,_=adjusted_rating(json.loads(a['rating']),json.loads(a['ref'] or '{}'))
        for k,v in scores.items():
            if k in weights and (v<100 or not ok or confirmed):
                grades.setdefault(k,[]).append(v)
    return [dict(name=weights[k]['name'],count=len(v),mean=round(sum(v)/len(v),3)) for k,v in grades.items()]

def worker(sid,job,stop,body):
    try:
        with connect() as db:
            r=find(db,sid,job);s=unpack(row(db,sid,r['base']));meta=json.loads(r['meta'])
        agent=r['mode']
        _,lookup=definitions(s)
        while True:
            opt=meta.get('optimization')
            if opt and opt.get('rewrite'):
                rounds=opt['history'][-1]['rounds']
                if s.get('regressionPlan'):
                    with connect() as db:
                        records=attempts(db,find(db,sid,job))
                    rounds=rewrite_feedback(s,records,rounds)
                    if not rounds:
                        with connect(True) as db:
                            opt.update(rewrite=False,stopReason='No eligible feedback for another rewrite.')
                            update(db,job,optimization=opt)
                            finish(db,find(db,sid,job),s)
                        break
                body=studio.rewrite(body,rounds,stop,agent)
                if stop.is_set():raise ai.Paused()
                with connect(True) as db:
                    db.execute('UPDATE revisions SET candidate=? WHERE job=?',(body,job))
                    db.execute('UPDATE attempts SET job=? WHERE job=?',(job+':'+str(opt['step']),job))
                    opt.update(step=opt['step']+1,rewrite=False)
                    meta.update(optimization=opt,digest=catalog.digest(body.encode()),independence=None,stage='Checking independence')
                    update(db,job,**meta)
            if not run_cycle(sid,job,stop,body,agent,s,lookup,meta):break
            with connect() as db:meta=json.loads(find(db,sid,job)['meta'])
    except ai.Paused:
        with connect(True) as db:update(db,job,'paused',stage='Paused')
    except Exception as e:
        reason=str(e)[:350] if type(e) is ValueError else 'Unexpected error. Check the environment and resume.'
        with connect(True) as db:update(db,job,'paused',error=reason)
    finally:
        with lock:
            if events.get(job) is stop:events.pop(job,None)

def run_cycle(sid,job,stop,body,agent,s,lookup,meta):

    if stop.is_set():raise ai.Paused()
    if not meta.get('independence'):
        result=ai.independence(body,s,stop,agent)
        check(result['status'] not in ('uncertain',),'Insufficient evidence for the independence check.'+result['reason'][:250])
        with connect(True) as db:update(db,job,independence=result)
    for cycle in range(1,s['settings']['rounds']+1):
        for pos,q in enumerate(s['questions']):
            if stop.is_set():raise ai.Paused()
            key=job,cycle,pos
            with connect() as db:
                a=db.execute('SELECT * FROM attempts WHERE job=? AND cycle=? AND pos=?',key).fetchone()
            if a and a['rating']:continue
            title='Round %d · Question %d · '%(cycle,pos+1)
            if not a:
                with connect(True) as db:update(db,job,stage=title+'Answering')
                answer=ai.respond(body,q,stop,agent)
                with connect(True) as db:db.execute('INSERT INTO attempts(job,cycle,pos,answer) VALUES (?,?,?,?)',(*key,answer))
            else:answer=a['answer']
            if stop.is_set():raise ai.Paused()
            with connect(True) as db:update(db,job,stage=title+'Grading')
            settings=s['settings']
            rules=shared_rules.for_question(s,q)
            if rules:settings=dict(settings,sharedRules=rules)
            settings=preferences.grading(s,q,settings,meta.get('styleMemory',{}))
            rating=ai.grade(q,answer,lookup,settings,stop,agent)
            rating['flags']=flags_for(s,q,rating)
            with connect(True) as db:
                db.execute('UPDATE attempts SET rating=? WHERE job=? AND cycle=? AND pos=?',(js(rating),*key))
    with connect(True) as db:
        if stop.is_set():raise ai.Paused()
        return finish(db,find(db,sid,job),s)

def action(req):
    sid=req['sid'];cmd=req['cmd'];job=req.get('job','')
    if cmd in ('preferences','forget','remember'):return preferences.manage(req)
    if cmd=='compare':
        preferences.compare(req)
        return status(sid,job)
    launch=False
    with lock:
        with connect(True) as db:
            live=row(db,sid);check(not live['removed'],'Restore the plan to continue')
            if cmd=='start':
                check(not active(db,sid),'A run is already active. Refresh the page.')
                check(live['rev']==req['revision'],'Plan changed. Refresh before restarting.')
                s=unpack(live);p=plan(s)
                check(not p['errors'],' '.join(p['errors']))
                agent=req.get('agent')
                ai.require_agent(agent)
                body,digest=ai.skill(s['skill'])
                check(req.get('consent') is True and req.get('digest')==digest,'Verify the skill and scope first')
                job=uid()
                match=next((x for x in ai.installed() if x['name']==s['skill']),None)
                label=(match['title']+' · '+match['source'])[:105] if match else s['skill']
                meta=dict(skill=s['skill'],skillLabel=label,count=p['count'],rounds=p['rounds'],digest=digest,stage='Checking independence',error='')
                meta['styleMemory']=preferences.snapshot(db,s)
                meta['providerLabel']=ai.label(agent)
                if req.get('optimize'):
                    target=req['target'];limit=req['limit']
                    num(target,s['settings']['threshold'],100)
                    num(limit,1,5,True)
                    meta['optimization']=dict(target=target,limit=limit,step=0,original=digest,history=[])
                    db.execute('INSERT INTO revisions VALUES (?,?,?)',(job,body,body))
                db.execute("INSERT INTO sessions(id,sid,base,name,mode,status,meta) VALUES(?,?,?,?,?,'running',?)",
                    (job,sid,live['rev'],s['name']+' · '+stamp().replace('T',' '),agent,js(meta)))
                launch=True
            else:
                r=find(db,sid,job)
                if cmd=='pause':
                    check(r['status']=='running' and job in events,'Cannot pause now')
                    events[job].set();update(db,job,'stopping',stage='Pausing')
                elif cmd=='resume':
                    check(r['status']=='paused' and job not in events,'Try resuming later')
                    check(req.get('agent',r['mode'])==r['mode'],'Resume with the original agent')
                    ai.require_agent(r['mode'])
                    s=unpack(row(db,sid,r['base']));body,digest=ai.skill(s['skill'])
                    meta=json.loads(r['meta'])
                    if meta.get('optimization'):
                        check(digest==meta['optimization']['original'],'Original skill changed. Restart the run.')
                        body=db.execute('SELECT candidate FROM revisions WHERE job=?',(job,)).fetchone()[0]
                        digest=meta['digest'] if meta['optimization']['step']==0 else catalog.digest(body.encode())
                    check(digest==meta['digest'],'The skill changed. Stop the run and restart.')
                    update(db,job,'running',error='',stage='Resume evaluation');launch=True
                elif cmd=='cancel':
                    check(r['status'] in ('paused','review'),'Pause first')
                    update(db,job,'cancelled',stage='Stopped')
                elif cmd=='decide':
                    check(r['status']=='review' and req['seq']==r['seq'],'State changed. Refresh the page.')
                    key=job,req['cycle'],req['pos']
                    a=db.execute('SELECT * FROM attempts WHERE job=? AND cycle=? AND pos=?',key).fetchone()
                    check(a and req['key'] in [f['key'] for f in json.loads(a['rating'])['flags']],'Critical issue not found')
                    decisions=json.loads(a['ref'] or '{}')
                    choice=req['choice']
                    if choice in ('A','B'):
                        choice=preferences.choose(db,req,unpack(row(db,sid,r['base'])))
                    check(req['key'] not in decisions and choice in ('confirm','dismiss'),'Select a valid decision')
                    decisions[req['key']]=choice
                    db.execute('UPDATE attempts SET ref=? WHERE job=? AND cycle=? AND pos=?',(js(decisions),*key))
                    if finish(db,r,unpack(row(db,sid,r['base']))):
                        body=db.execute('SELECT candidate FROM revisions WHERE job=?',(job,)).fetchone()[0]
                        launch=True
                else:raise ValueError('Invalid operation')
        if launch:
            stop=events[job]=threading.Event()
            threading.Thread(target=worker,args=(sid,job,stop,body),daemon=True).start()
    return status(sid,job)
