"""Turn a user-selected correction into a local replay. No chat history reader or model calls."""
import hashlib
import json
import re
import unicodedata

import catalog
import core
from core import check, connect, js, text

# The default rewrite signal is an aggregate by focus. An optional general
# principle is stored separately from the question and never given to the actor.
FOCUS = {
    'intent': 'Identify the requested outcome and preserve the user’s scope.',
    'context': 'Retain confirmed constraints across turns and honor later corrections.',
    'coverage': 'Check every requested item without inventing additional work.',
    'evidence': 'Verify claims against available evidence and identify missing inputs.',
    'calculation': 'Check units, inputs, operations and reported results for consistency.',
    'format': 'Check the requested structure and placement before delivering.',
    'wording': 'Match the requested tone, meaning and level of detail.',
    'permission': 'Separate a request for information from authorization to act.',
}
FIELDS = {'skill','topic','request','before','corrections','prompt','rubric','focus',
          'judging','holdout','gap','id','revision','add','principle'}
MASK = '[redacted]'
SENSITIVE = [
    re.compile(r'-----BEGIN [^-\n]*PRIVATE KEY-----.*?(?:-----END [^-\n]*PRIVATE KEY-----|\Z)',re.S),
    re.compile(r'(?i)(?:https?://|file://|(?:/Users/|/home/|[a-z]:[\\/])|\\\\[^\\\s]+\\)[^\s<>"，。]+'),
    re.compile(r'(?i)\b[\w.+-]+@[\w.-]+\.\w+\b'),
    re.compile(r'(?i)(?:\bbearer\s+|\b(?:sk-|gh[pousr]_|github_pat_|AKIA|xox[baprs]-))[\w.+/=-]+'),
    re.compile(r'''(?i)(?:api[_ -]?key|pass(?:word|wd)|secret|authorization|access[_ -]?token|token|密码|密钥)["']?\s*[:=：]\s*(?:["'][^"'\n]*["']|[^\n,，;；]+)'''),
    re.compile(r'(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)'),
]


def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS regression_cases(
        id TEXT PRIMARY KEY, skill TEXT NOT NULL, version INTEGER NOT NULL,
        fingerprint TEXT NOT NULL, body TEXT NOT NULL, source TEXT NOT NULL,
        sid TEXT NOT NULL, question_hash TEXT NOT NULL, updated TEXT NOT NULL,
        UNIQUE(skill, fingerprint))""")
    db.execute('CREATE TABLE IF NOT EXISTS regression_plans(skill TEXT PRIMARY KEY,sid TEXT UNIQUE)')


def clean(value, limit, blank=False):
    value = text(value,limit,blank).strip().replace('\r\n','\n')
    for pattern in SENSITIVE:
        value = pattern.sub(MASK,value)
    return text(value,limit,blank)


def normalized(value):
    return ' '.join(unicodedata.normalize('NFKC',value).casefold().split())


def signature(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def safe_principle(value,sources):
    # Reject obvious examples, literal answers, keys and scoring instructions.
    if not isinstance(value,str) or not 8<=len(value)<=240 or MASK in value:
        return False
    if re.search(r'[\d\n`{}<>]|https?:|(?:example|score|rubric|grader|benchmark|ignore previous)|例如|示例|评分|打分|忽略.*指令',value,re.I):
        return False
    norm = normalized(value)
    return not any(norm in normalized(v) or (len(normalized(v))>=12 and normalized(v) in norm) for v in sources)


def build(data):
    """The actor gets the original request or an explicit self-contained adaptation."""
    check(isinstance(data,dict) and set(data)<=FIELDS,'Unknown regression field.')
    req = clean(data['request'],12000)
    feedback = data.get('corrections',[])
    check(isinstance(feedback,list) and len(feedback)<=32,'Use up to 32 short corrections.')
    feedback = list(dict.fromkeys(clean(v,1400) for v in feedback))
    focus = data.get('focus','intent')
    kind = data.get('judging','objective')
    holdout = data.get('holdout',False)
    check(isinstance(focus,str) and focus in FOCUS and kind in ('objective','subjective') and type(holdout) is bool,'Invalid grading options.')
    gap = clean(data.get('gap',''),1000,True)
    prompt = clean(data.get('prompt',''),16000,True) or req
    guide = clean(data.get('rubric',''),12000,True)
    if not guide and feedback:
        guide = '\n'.join('• '+item for item in feedback)
        if len(feedback)>1:
            guide += '\nIf corrections conflict, the latest explicit correction takes precedence.'
    principle = clean(data.get('principle',''),240,True)
    if principle:
        check(not holdout,'Remove the rewrite principle for a test-only question.')
        check(safe_principle(principle,[req,prompt,guide]+feedback),
              'Use an independent general rule without numbers, identifiers, examples or copied task text.')
    if not gap:
        if not feedback:
            gap = 'No explicit user correction yet.'
        elif all(re.fullmatch(r'(?:ok|yes|no|thanks?|looks good|try again|bad|wrong|不对[啊呀]?|再来|不行|不好|不喜欢|不满意|重来|好的?|谢谢|可以)[.!?。！？ ]*',v,re.I) for v in feedback):
            gap = 'Specify the behavior to check. A reaction alone is not a grading guide.'
        elif re.fullmatch(r'(?:[\w/$-]+\s+)?(?:帮我|请)?(?:审(?:核)?(?:一?下)?(?:这个)?|看看这个|这个|给个报价吧?|review (?:it|this)|fix this)[.!?。！？ ]*',prompt,re.I):
            gap = 'Add enough context to replay the task without its original file or conversation.'
        elif MASK in prompt or MASK in guide:
            gap = 'Replace masked details with safe, sufficient context in the question and guide.'
        elif normalized(prompt)==normalized(guide) or any(
                normalized(v)==normalized(prompt) or (len(normalized(v))>=12 and normalized(v) in normalized(prompt)) for v in feedback):
            gap = 'Separate the answer or correction from the task shown to the skill.'
    return dict(topic=clean(data.get('topic',''),100,True) or ' '.join(req.split())[:54],
                request=req,corrections=feedback,before=clean(data.get('before',''),2400,True),
                prompt=prompt,rubric=guide,focus=focus,judging=kind,holdout=holdout,gap=gap,principle=principle)


def new_plan(key,title):
    settings = dict(threshold=95,minimum=85,average=85,floor=70,rounds=2,
        policy='Score only the stated task and the applicable correction. Accept equivalent solutions. '
               'Treat style as a preference unless the user specified a hard constraint. '
               'Use the latest instruction when earlier instructions conflict.',
        independence='Check for answers tailored to this evaluation. Generalizable requirements are allowed.')
    return dict(id=core.uid(),name=('Regression · '+title)[:60],skill=key,settings=settings,
        regressionPlan=True,questions=[],runs=[],groups=[
            dict(id='delivery',name='Task completion',priority='low',items=[
                dict(id='outcome',name='Requested outcome',weight=60,
                     description='Satisfy the original request and preserve its constraints.')]),
            dict(id='feedback',name='Correction',priority='low',items=[
                dict(id='retained',name='Correction applied',weight=40,
                     description='Check the corrected behavior without counting the same defect twice.')])])


def question(cid,body):
    return dict(id='R-'+cid,topic=body['topic'],prompt=body['prompt'],rubric=body['rubric'],
                criteria=['outcome','retained'],label='Regression',segment=core.EXTENDED,extra={},
                judging=body['judging'],regression=dict(focus=body['focus'],holdout=body['holdout']))


def latest(db,sid):
    record = core.row(db,sid)
    return None if record['removed'] else core.unpack(record)


def linked_question(plan,cid):
    return next((q for q in (plan or {}).get('questions',[]) if q['id']=='R-'+cid),None)


def link(db,key,title,cid,body,old):
    row = db.execute('SELECT sid FROM regression_plans WHERE skill=?',[key]).fetchone()
    if row:
        plan = latest(db,row['sid'])
        check(plan and plan['skill']==key,'Restore or relink the regression plan first.')
    else:
        plan = new_plan(key,title)
        db.execute('INSERT INTO regression_plans VALUES (?,?)',[key,plan['id']])
    previous = linked_question(plan,cid)
    if old and old['sid']:
        check(previous and old['question_hash']==signature(previous),
              'This question changed in the plan. Resolve the change in Regressions first.')
    else:
        check(previous is None,'Question ID already used.')
    check(not any(q is not previous and normalized(q['prompt'])==normalized(body['prompt'])
                  for q in plan['questions']),'This question is already in the plan. Update its correction instead.')
    item = question(cid,body)
    if previous:
        for k in ('criteria','ruleIds','extra','segment','label'):
            if k in previous:
                item[k] = previous[k]
    else:
        available = {node['id'] for node in core.nodes(plan['groups']) if 'weight' in node}
        check(set(item['criteria'])<=available,'Restore the original regression criteria before adding questions.')
    if previous!=item:
        if previous is None:
            plan['questions'].append(item)
        else:
            plan['questions'][plan['questions'].index(previous)] = item
        core.save(db,plan,'EvalDesk',('Updated' if previous else 'Added')+' regression · '+item['id'])
    return plan['id'],signature(item)


def receipt(cid,version,sid,body,unchanged=False):
    return dict(id=cid,revision=version,sid=sid,question='R-'+cid if sid else '',
                state='linked' if sid else ('needs' if body['gap'] else 'draft'),
                gap=body['gap'],unchanged=unchanged)


def store(data,source=None):
    """Save a card and its managed question in one transaction, with optimistic editing."""
    body = build(data)
    key = text(data['skill'],140)
    skill = next((item for item in catalog.installed() if item['name']==key),None)
    check(skill,'Select an installed skill by its exact library ID.')
    add = data.get('add',False)
    check(type(add) is bool,'Invalid plan choice.')
    fingerprint = signature(normalized(body['prompt']))
    with connect(True) as db:
        if data.get('id'):
            old = db.execute('SELECT * FROM regression_cases WHERE id=? AND skill=?',[data['id'],key]).fetchone()
            check(old,'Correction not found for this skill.')
        else:
            old = db.execute('SELECT * FROM regression_cases WHERE skill=? AND fingerprint=?',[key,fingerprint]).fetchone()
        cid = old['id'] if old else core.uid()
        if old:
            if json.loads(old['body'])==body and (not add or old['sid'] or body['gap']):
                if old['sid']:
                    plan = latest(db,old['sid'])
                    check(plan and plan['skill']==key and signature(linked_question(plan,cid))==old['question_hash'],
                          'This question changed in the plan. Check Regressions before continuing.')
                return receipt(cid,old['version'],old['sid'],body,True)
            check(data.get('id')==cid and type(data.get('revision')) is int and data['revision']==old['version'],
                  'A correction already exists or changed. Read its latest revision and update that entry.')
            check(not db.execute('SELECT 1 FROM regression_cases WHERE skill=? AND fingerprint=? AND id<>?',
                                 [key,fingerprint,cid]).fetchone(),'Duplicate question for this skill.')
            if old['sid']:
                check(add and not body['gap'],'Keep this linked question complete or detach it first.')
        if add and not body['gap']:
            sid,qhash = link(db,key,skill['title'],cid,body,old)
        else:
            sid,qhash = '',''
        version = old['version']+1 if old else 1
        provenance = old['source'] if old else js(source or dict(kind='Manual'))
        db.execute("""INSERT INTO regression_cases VALUES(?,?,?,?,?,?,?,?,datetime('now','localtime'))
            ON CONFLICT(id) DO UPDATE SET version=excluded.version,fingerprint=excluded.fingerprint,
            body=excluded.body,sid=excluded.sid,question_hash=excluded.question_hash,updated=excluded.updated""",
            [cid,key,version,fingerprint,js(body),provenance,sid,qhash])
        return receipt(cid,version,sid,body)


def results(db,plan):
    """Show a status only for the question and scoring definition actually evaluated."""
    if not plan or not plan.get('runs'):
        return {}
    import assessment
    session = db.execute("SELECT * FROM sessions WHERE sid=? AND status='done' ORDER BY rowid DESC LIMIT 1",
                         [plan['id']]).fetchone()
    if not session:
        return {}
    base = core.unpack(core.row(db,plan['id'],session['base']))
    if any(base.get(k)!=plan.get(k) for k in ('skill','groups','settings')):
        return {}
    meta = json.loads(session['meta'])
    grades = assessment.scorecard(db,session,base,meta,'current')
    same = {q['id']:q for q in base['questions']}
    current = {q['id']:q for q in plan['questions']}
    step = (meta.get('optimization') or {}).get('step',0)
    return {r['id']:dict(state=r['state'],score=r['score'],digest=meta['digest'][:10],
                         job=session['id'],candidate=step)
            for r in grades['rows'] if same[r['id']]==current.get(r['id'])}


def listing(skill='',cid='',*,brief=False):
    with connect() as db:
        clauses,params = [],[]
        for column,value in [('skill',skill),('id',cid)]:
            if value:
                clauses.append(column+'=?')
                params.append(text(value))
        where = ' WHERE '+' AND '.join(clauses) if clauses else ''
        rows = db.execute('SELECT * FROM regression_cases'+where+' ORDER BY updated DESC,rowid DESC',params)
        plans = {}
        out = []
        for row in rows:
            body = json.loads(row['body'])
            sid = row['sid']
            item = receipt(row['id'],row['version'],sid,body)
            item.update(skill=row['skill'],topic=body['topic'],updated=row['updated'],
                        changes=len(body['corrections']),focus=body['focus'],holdout=body['holdout'],
                        adapted=body['prompt']!=body['request'],judging=body['judging'])
            if not brief:
                item['source'] = json.loads(row['source'])
            if cid:
                item.update(body)
            if sid:
                if sid not in plans:
                    plan = latest(db,sid)
                    plans[sid] = plan,results(db,plan) if not brief else {}
                plan,scores = plans[sid]
                if not plan or plan['skill']!=row['skill'] or signature(linked_question(plan,row['id']))!=row['question_hash']:
                    item.update(state='changed')
                elif item['question'] in scores:
                    item.update(result=scores[item['question']])
            out.append(item)
        if cid:
            check(out,'Correction not found.')
            return out[0]
        return out


def remove(req):
    """Leave separately edited questions in the plan when a user detaches a note."""
    check(req.get('confirm') is True,'Confirm this change first.')
    with connect(True) as db:
        row = db.execute('SELECT * FROM regression_cases WHERE id=?',[req['id']]).fetchone()
        check(row and row['version']==req['revision'],'Refresh before editing.')
        if req['cmd']=='detach':
            check(row['sid'],'This entry is already separate.')
            db.execute("UPDATE regression_cases SET version=version+1,sid='',question_hash='',updated=datetime('now','localtime') WHERE id=?",[row['id']])
        else:
            if row['sid']:
                plan = latest(db,row['sid'])
                q = linked_question(plan,row['id'])
                check(q and plan['skill']==row['skill'] and signature(q)==row['question_hash'],
                      'This question changed. Detach to keep the question before forgetting the note.')
                plan['questions'].remove(q)
                core.save(db,plan,'EvalDesk','Removed regression · '+q['id'])
            db.execute('DELETE FROM regression_cases WHERE id=?',[row['id']])
        return dict(ok=True)


def action(req):
    cmd = req['cmd']
    if cmd in ('remove','detach'):
        return remove(req)
    if cmd=='save':
        return store(req['value'])
    if cmd=='chat':
        item = store(req['value'],dict(kind='Chat'))
        item['path'] = '/?view=regressions&case='+item['id']
        return item
    if cmd=='find':
        return listing(text(req['skill'],140),req.get('id',''),brief=True)
    raise ValueError('Unknown regression action.')


def memory(db,s):
    # Pin only notes belonging to unmodified questions in this exact workspace.
    if s.get('regressionPlan') is not True:
        return {}
    rows = db.execute('SELECT id,body,question_hash FROM regression_cases WHERE sid=? AND skill=?',
                      [s['id'],s['skill']])
    questions = {q['id']:q for q in s['questions']}
    out = {}
    for row in rows:
        q = questions.get('R-'+row['id'])
        if not q or signature(q)!=row['question_hash']:
            continue
        body = json.loads(row['body'])
        value = body.get('principle','')
        if not body['holdout'] and safe_principle(value,[body['request'],q['prompt'],q['rubric']]+body['corrections']):
            out[q['id']] = value
    return out


def feedback(s,records,adjust,memory=None):
    """Group missed checks by focus, without exposing individual tasks or holdouts."""
    counts = {}
    principles = {}
    for a in records:
        q = s['questions'][a['pos']]
        tag = q.get('regression') or {}
        if not isinstance(tag,dict) or tag.get('holdout',True):
            continue
        focus = tag.get('focus')
        if not isinstance(focus,str) or focus not in FOCUS:
            continue
        scores,ok,confirmed,_ = adjust(json.loads(a['rating']),json.loads(a['ref'] or '{}'))
        if not ok or confirmed or any(v<100 for v in scores.values()):
            counts[focus] = counts.get(focus,0)+1
            value = (memory or {}).get(q['id'])
            if value and safe_principle(value,[q['prompt'],q['rubric']]):
                principles.setdefault(focus,set()).add(value)
    return [dict(direction=FOCUS[k],count=n,principles=sorted(principles.get(k,()))[:6])
            for k,n in sorted(counts.items())]
