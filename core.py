"""Shared local draft store for the browser and stdio clients."""
from pathlib import Path
import sys,datetime,os,sqlite3,json,uuid,zlib,re,math
from contextlib import contextmanager

BASE=Path(__file__).resolve().parent
def data_home():
    if os.environ.get('EVALDESK_HOME'):return Path(os.environ['EVALDESK_HOME'])
    legacy=Path.home()/'Library/Application Support/EvalDeskCommunity'
    if sys.platform=='darwin' or (legacy/'desk.sqlite3').is_file():return legacy
    if os.name=='nt':
        return Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData/Local'))/'EvalDeskCommunity'
    return Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'evaldesk-community'
HOME=data_home()
DB=HOME/'desk.sqlite3'
os.umask(0o077)
EXTENDED='Extended'

def check(value,message):
    if not value:raise ValueError(message)
def uid():return uuid.uuid4().hex[:12]
def js(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def text(s,n=180,blank=False):
    check(isinstance(s,str) and (blank or s.strip()) and len(s)<=n,'Enter text up to %s  characters'%n)
    return s
def num(v,low=0,hi=100,integer=False):
    check(type(v) in (float,int) and low<=v<=hi and (not integer or type(v)==int),f'Enter a value between {low} and {hi}')
def nodes(items, depth=0):
    """A category owns ordered items. A metric is always a leaf."""
    check(isinstance(items,list),'Children must be a list')
    check(depth<=64,'Too many nested levels')
    for node in items:
        check(isinstance(node,dict),'Invalid rubric node')
        check(depth or 'items' in node,'Top-level nodes must be categories')
        yield node
        if 'items' in node:
            check('weight' not in node,'Parent scores are calculated from their children')
            yield from nodes(node['items'],depth+1)
def validate(s):
    text(s['name'],60);text(s['skill'],140,True)
    cfg=s['settings']
    for k in ('threshold','minimum','average','floor'):num(cfg[k])
    num(cfg['rounds'],1,99,True)
    for k in ('policy','independence'):text(cfg[k],6000,True)
    def ids(arr):
        check(isinstance(arr,list),'A list is required')
        found=set()
        for x in arr:
            k=text(x['id'],64);check(re.fullmatch(r'[\w.-]+',k),'IDs may contain letters, digits, dots, dashes and underscores')
            check(k not in found,'Duplicate ID  '+k);found.add(k)
        return found
    ids([s]);ids(s['questions']);ids(s['runs'])
    tree=list(nodes(s['groups']))
    node_ids=ids(tree)
    for group in s['groups']:check(group.get('priority','low') in ('high','low'),'Invalid category priority')
    for item in tree+s['questions']:
        check(item.get('judging','') in ('','subjective','objective'),'Invalid grading type.')
    for it in tree:
        text(it['name'],60)
        text(it.get('description',''),4000,True)
        if 'items' not in it:
            num(it['weight'])
            check(not it['weight'] or it['weight']>=0.01,'Use at least 0.01 points, or 0 for an unassigned weight.')
    for q in s['questions']:
        for k in ('prompt','rubric'):text(q[k],50000)
        for k in ('topic','segment','label'):text(q[k],120)
        check(isinstance(q['criteria'],list) and len(q['criteria'])==len(set(q['criteria'])) and set(q['criteria'])<=node_ids,'Unlink questions before deleting this criterion')
        check(q['segment'] in ('Core','Extended'),'Choose Core or Extended')
        check(isinstance(q['extra'],dict),'Extra rules must be a JSON object')
    for r in s['runs']:
        for k in ('name','version','date'):text(r[k])
        datetime.date.fromisoformat(r['date'])
        text(r['note'],30000,True);num(r['round'],1,999,True);num(r['score'])
        check(isinstance(r['detail'],dict),'Details must be a JSON object')
    check(len(js(s).encode())<=5_000_000,'Plan exceeds  5 MB')
def total(s):return round(sum(t['weight'] for t in nodes(s['groups']) if 'items' not in t),6)
def unpack(r):return json.loads(zlib.decompress(r['body']))
def save(db,s,who,why,gone=False,tag=''):
    import shared_rules
    shared_rules.snapshot(db,s)
    validate(s)
    row=db.execute('INSERT INTO history(sid,body,author,reason,removed,tag) VALUES (?,?,?,?,?,?)',
        [s['id'],zlib.compress(js(s).encode()),who,why,int(gone),tag])
    return {'id':s['id'],'revision':row.lastrowid,'removed':gone,'message':why}
@contextmanager
def connect(write=False):
    db=sqlite3.connect(DB,timeout=8);db.row_factory=sqlite3.Row
    try:
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        yield db
        db.commit()
    finally:db.close()
def init():
    HOME.mkdir(parents=True,exist_ok=True)
    with connect(True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS history(rev INTEGER PRIMARY KEY,sid TEXT,body BLOB,author TEXT,reason TEXT,removed INTEGER,tag TEXT,at TEXT DEFAULT (datetime('now','localtime')))""")
        db.execute('CREATE TABLE IF NOT EXISTS skill_chats(skill TEXT PRIMARY KEY,agent TEXT NOT NULL,url TEXT NOT NULL,title TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS skill_library(id INTEGER PRIMARY KEY,revision INTEGER NOT NULL,body TEXT NOT NULL)')
        db.execute('CREATE INDEX IF NOT EXISTS h1 ON history(sid,rev)')
        import shared_rules
        shared_rules.init(db)
        import regressions
        regressions.init(db)
        if not db.execute('SELECT 1 FROM history LIMIT 1').fetchone():
            for s in json.loads((BASE/'seed.json').read_text(encoding='utf8')):
                save(db,s,'Import','Imported starter plans',tag='Initial version')
def row(db,sid,revision=None):
    r=db.execute('SELECT * FROM history WHERE sid=?'+(' AND rev=?' if revision is not None else '')+' ORDER BY rev DESC LIMIT 1',[sid]+([revision] if revision is not None else [])).fetchone()
    check(r,'Plan or version not found');return r
def overview():
    with connect() as db:
        out=[]
        for r in db.execute('SELECT *, (SELECT min(rev) FROM history t WHERE t.sid=h.sid) AS first FROM history h WHERE rev IN (SELECT max(rev) FROM history GROUP BY sid) ORDER BY first'):
            s=unpack(r)
            out.append(dict(id=s['id'],revision=r['rev'],name=s['name'],skill=s['skill'],removed=bool(r['removed']),tag=r['tag'],questions=len(s['questions']),runs=len(s['runs']),points=total(s)))
        return out
def get(sid,revision=None):
    with connect() as db:
        r=row(db,sid,revision)
        return dict(data=unpack(r),revision=r['rev'],removed=bool(r['removed']),tag=r['tag'])
def history(sid):
    with connect() as db:
        return [dict(r) for r in db.execute('SELECT rev,author,reason,at,removed,tag FROM history WHERE sid=? ORDER BY rev DESC',[sid])]
def look(items,key):
    for a in items:
        if a['id']==key:return a
    raise ValueError('Unknown ID ')
def collection(s,kind,parent=''):
    if kind=='metric' or (kind=='group' and parent):
        return look((g for g in nodes(s['groups']) if 'items' in g), parent)['items']
    return s[{'question':'questions','run':'runs','group':'groups'}[kind]]
def change(req,who='Browser'):
    import shared_rules
    action=req['action'];kind=req.get('kind','suite');sid=req.get('sid');key=req.get('id');v=req.get('value',{})
    check(isinstance(v,dict),'Expected a JSON object')
    with connect(True) as db:
        if action=='import':
            s=v.copy();s['id']=uid();s['name']=s['name'][:54]+' · Import'
            return save(db,shared_rules.restore(db,s),who,'Imported plan copy')
        if kind=='suite' and action=='add':
            s=dict(id=uid(),name=v['name'],skill=v.get('skill',''),groups=[],questions=[],runs=[],
                settings=dict(threshold=95,minimum=85,average=85,floor=70,rounds=2,policy='',independence='Targeted answers cap the score at 59 points. Review before releasing.'))
            return save(db,s,who,'Created plan')
        r=row(db,sid)
        check(r['rev']==req.get('revision'),'Another window or  AI  changed this plan. Refresh before editing.')
        if action=='restore':
            target=row(db,sid,req['target']);check(not target['removed'],'Choose a version before deletion')
            return save(db,shared_rules.restore(db,unpack(target)),who,'Restored version #'+str(target['rev']))
        check(not r['removed'],'Restore the deleted plan first')
        s=unpack(r)
        if action=='structure':
            # This request may update the tree and its links, never prompts, answers or history.
            # Adding the first child keeps the original ID and its direct question links.
            s['groups']=v['groups']
            links=v.get('links',{})
            check(isinstance(links,dict) and set(links)<={q['id'] for q in s['questions']},'Unknown question')
            for q in s['questions']:
                if q['id'] in links:q['criteria']=links[q['id']]
            return save(db,s,who,'Updated rubric · %s  categories, %s  items, updated  %s  question links'%(
                len(s['groups']),sum('items' not in t for t in nodes(s['groups'])),len(links)))
        if action=='freeze':
            check(total(s)==100 and all(g['items'] for g in nodes(s['groups']) if 'items' in g),'Fill every category and assign a total of 100 points')
            check(all(t.get('weight',1)>0 for t in nodes(s['groups'])),'Assign a weight to every leaf criterion')
            check(s['questions'],'Add a question first')
            title=text(v['name'],60)
            return save(db,s,who,'Saved snapshot · '+title,tag=title)
        if kind=='suite' and action=='delete':return save(db,s,who,'Moved to trash',True)
        if kind in ('suite','settings'):
            check(action=='edit','Invalid operation')
            obj=s if kind=='suite' else s['settings']
            check(set(v)<=({'name','skill'} if kind=='suite' else set(obj)|{'ruleIds'}),'Unknown field')
            obj.update(v)
            return save(db,s,who,'Updated plan' if kind=='suite' else 'Updated scoring rules')
        kindname={'question':'question','run':'run','group':'category','metric':'criterion'}[kind]
        arr=collection(s,kind,req.get('parent',''))
        if action!='add' and kind in ('metric','group'):
            check(('items' in look(arr,key))==(kind=='group'),'Node type mismatch')
        if action=='add':
            check(kind!='metric' or 'items' not in v,'Criteria cannot have children')
            item={'id':v.get('id') or uid(),**v}
            if kind=='group':item['items']=[]
            if kind=='question':
                for k,b in dict(criteria=[],extra={},topic='Uncategorized',label='General',segment='Extended').items():item.setdefault(k,b)
            if kind=='run':
                item.setdefault('detail',{});item.setdefault('note','');item.setdefault('date',datetime.date.today().isoformat());item.setdefault('version','#'+str(r['rev']))
            if kind=='metric':item.setdefault('description','')
            arr.append(item)
        else:
            item=look(arr,key)
            if action=='delete':
                check(kind!='group' or not item['items'],'Move or remove the criteria first')
                arr.remove(item)
            elif action=='edit':
                if kind=='group' and not req.get('parent'):item.setdefault('priority','low')
                check(set(v)<=(set(item)-{'id','items'})|({'ruleIds','judging'} if kind in ('group','metric','question') else set()),'Cannot edit IDs, entire subtrees or unknown fields')
                item.update(v)
                if kind in ('group','metric') and 'move' in req and req['move']!=req.get('parent',''):
                    check(req['move'] or kind=='group','Choose a parent category')
                    # Resolve the destination after removal so descendants cannot be parents.
                    arr.remove(item)
                    collection(s,kind,req['move']).append(item)
            else:raise ValueError('Invalid operation')
        title=item['id'] if kind=='question' else item['name']
        res=save(db,s,who,dict(add='Added ',edit='Edited ',delete='Deleted ')[action]+kindname+' · '+title)
        res['item_id']=item['id']
        return res
