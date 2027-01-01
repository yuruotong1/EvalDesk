"""A scoped loopback event receiver. Never opens a chat or calls a model."""
import json
import re
import secrets
import time
import uuid

import core
import dispatch
from core import check

MAX_AGE=12*60*60
MAX_STEPS=dispatch.MAX_STEPS
TERMINAL=dispatch.TERMINAL
ALLOWED=('running',*TERMINAL)


def init():
    with core.connect(True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS flow_runs(
            id TEXT PRIMARY KEY,scope TEXT NOT NULL,created INTEGER NOT NULL,
            token TEXT NOT NULL, labels TEXT NOT NULL, events TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0,
            plan TEXT)""")
        if 'plan' not in {r['name'] for r in db.execute('PRAGMA table_info(flow_runs)')}:
            db.execute('ALTER TABLE flow_runs ADD COLUMN plan TEXT')
        db.execute("CREATE INDEX IF NOT EXISTS flow_runs_scope ON flow_runs(scope,created)")
        expire(db)


def now():
    return int(time.time())


def expire(db):
    db.execute("UPDATE flow_runs SET closed=1,token='',plan=NULL WHERE closed=0 AND created<=?",
               (now()-MAX_AGE,))


def active(r):
    return not r['closed'] and now() < r['created']+MAX_AGE


def info(r,include_token=False):
    value=dict(id=r['id'],scope=r['scope'],created=r['created'],active=active(r),
               labels=json.loads(r['labels']),events=json.loads(r['events']))
    if r['plan'] and value['active']:
        states={event['step']:event['status'] for event in value['events']}
        value['ready']=dispatch.ready(json.loads(r['plan']),states)
    if include_token and value['active']:
        value['token']=r['token']
    return value


def get(db,key):
    key=core.text(key,32)
    r=db.execute('SELECT * FROM flow_runs WHERE id=?',(key,)).fetchone()
    check(r,'Run not found.')
    return r


def fetch(key):
    with core.connect() as db:
        r=get(db,key)
        value=info(r)
    if not value['active'] and not r['closed']:
        with core.connect(True) as db:
            expire(db)
    return value


def command(data):
    cmd=data['cmd']
    scope=core.text(data.get('scope'),64)
    check(re.fullmatch('[0-9a-f]{64}',scope),'Invalid workflow version.')
    if cmd=='list':
        with core.connect() as db:
            rows=db.execute('SELECT id,created,closed FROM flow_runs WHERE scope=? ORDER BY rowid DESC LIMIT 25',(scope,))
            return [dict(id=r['id'],created=r['created'],active=active(r)) for r in rows]
    with core.connect(True) as db:
        expire(db)
        if cmd=='start':
            plan=None
            if 'plan' in data:
                plan=data['plan']
                dispatch.validate(plan)
                labels=[node['title'] for node in plan]
            else:
                labels=data.get('labels')
            check(isinstance(labels,list) and 0<len(labels)<=MAX_STEPS,'Add one or more steps.')
            titles=[core.text(x,150) for x in labels]
            key=uuid.uuid4().hex
            db.execute('INSERT INTO flow_runs(id,scope,created,token,labels,events,plan) VALUES(?,?,?,?,?,?,?)',
                       (key,scope,now(),secrets.token_urlsafe(24),core.js(titles),'[]',core.js(plan) if plan else None))
            return info(get(db,key),True)
        r=get(db,data.get('id'))
        check(r['scope']==scope,'Run does not match this skill version.')
        if cmd=='stop':
            db.execute("UPDATE flow_runs SET closed=1,token='',plan=NULL WHERE id=?",(r['id'],))
            return info(get(db,r['id']))
        if cmd=='delete':
            db.execute("DELETE FROM flow_runs WHERE id=?",(r['id'],))
            return {'ok':True}
        check(cmd=='open','Unrecognized operation.')
        return info(r,True)


def event(data,token):
    """A run token can only access work and reports from its own active run."""
    check(isinstance(token,str) and re.fullmatch('[A-Za-z0-9_-]{32}',token),'Invalid run token.')
    with core.connect(True) as db:
        r=get(db,data.get('run'))
        check(active(r) and secrets.compare_digest(r['token'],token),'This run is closed or the token does not match.')
        entries=json.loads(r['events'])
        if r['plan']:
            count=len(entries)
            result=dispatch.advance(json.loads(r['plan']),entries,data,now())
            if len(entries)!=count:
                final=result['finished']
                db.execute("""UPDATE flow_runs SET events=?,closed=?,token=?,
                              plan=CASE WHEN ? THEN NULL ELSE plan END WHERE id=?""",
                           (core.js(entries),int(final),'' if final else token,int(final),r['id']))
            return result
        step=data.get('step')
        labels=json.loads(r['labels'])
        check(type(step)==int and 1<=step<=len(labels),'Unknown step.')
        status=data.get('status')
        check(status in ALLOWED,'Choose running, done, skipped or failed.')
        note=core.text(data.get('note',''),320,True).strip()
        check(len(entries)<max(100,len(labels)*8),'Too many events in this run.')
        previous=next((v for v in reversed(entries) if v['step']==step),None)
        if not previous or previous['status']!=status or previous['note']!=note:
            entries.append(dict(step=step,status=status,note=note,at=now()))
        states={v['step']:v['status'] for v in entries}
        final=len(states)==len(labels) and all(v in TERMINAL for v in states.values())
        db.execute("UPDATE flow_runs SET events=?,closed=?,token=? WHERE id=?",
                   (core.js(entries),int(final),'' if final else token,r['id']))
        return {'accepted':True,'finished':final}


def phone_progress(scope, steps):
    """Project only the newest run's states for the exact shared workflow."""
    with core.connect() as db:
        row = db.execute('SELECT created,closed,events FROM flow_runs WHERE scope=? ORDER BY rowid DESC LIMIT 1',
                         (scope,)).fetchone()
    if not row:
        return None
    states = {e['step']: e['status'] for e in json.loads(row['events'])
              if e['status'] in ('assigned', *ALLOWED)}
    live = active(row)
    ready = set(dispatch.ready(steps, states)) if live else set()
    statuses = []
    for node in steps:
        n = node['step']
        status = states.get(n, 'ready' if n in ready else 'waiting')
        statuses.append(status if live or status in TERMINAL else 'stopped')
    return dict(active=live, created=row['created'], statuses=statuses)
