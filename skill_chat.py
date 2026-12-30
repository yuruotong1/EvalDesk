"""Per-skill editing destinations, separate from evaluation agents and MCP."""
import json,re,subprocess,sys
from pathlib import Path
import core,catalog
from core import check

UUID=r'[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}'
PREFIX={'codex':'codex://threads/','chatgpt':'https://chatgpt.com/c/','claude':'https://claude.ai/chat/'}

def normalize(agent,value):
    check(isinstance(agent,str) and agent in PREFIX,'Select a supported agent')
    value=core.text(value,512).strip().rstrip('/')
    if agent=='codex' and re.fullmatch(UUID,value):value=PREFIX[agent]+value
    if agent=='claude' and value.startswith('claude://claude.ai/chat/'):
        value=value.replace('claude://','https://',1)
    check(re.fullmatch(re.escape(PREFIX[agent])+UUID,value),'Enter a private chat link without query parameters or sharing tokens.')
    return value

def recent():
    # The desktop title index is sufficient. Never open the conversations themselves.
    path=Path.home()/'.codex/session_index.jsonl'
    found={}
    try:
        with path.open('rb') as f:
            f.seek(max(0,path.stat().st_size-2000000))
            for line in f:
                try:r=json.loads(line)
                except (ValueError,UnicodeError):continue
                if not isinstance(r,dict):continue
                key,title=r.get('id'),r.get('thread_name')
                if not (isinstance(key,str) and re.fullmatch(UUID,key) and isinstance(title,str) and title.strip()):continue
                found[key]=dict(url=PREFIX['codex']+key,title=title.strip()[:140],date=str(r.get('updated_at',''))[:10])
    except OSError:return []
    return sorted(reversed(list(found.values())),key=lambda item:item['date'],reverse=True)[:120]

def binding(key):
    with core.connect() as db:
        row=db.execute('SELECT agent,url,title FROM skill_chats WHERE skill=?',(key,)).fetchone()
        if row:
            return dict(agent=row['agent'],url=normalize(row['agent'],row['url']),title=row['title'])

def action(req):
    key=core.text(req['id'],140)
    cmd=req['action']
    skill=next((s for s in catalog.installed() if s['name']==key),None)
    check(skill is not None,'Skill not found. Refresh the page.')
    if cmd=='options':
        path='' if key.startswith('import:') else str(catalog.resolve(key)[1]/catalog.MAIN)
        return dict(recent=recent(),path=path)
    if cmd=='open':
        saved=binding(key)
        check(saved and saved['agent']=='codex' and saved['url']==req.get('url'),'Chat link changed. Refresh the page.')
        check(sys.platform=='darwin','Open the conversation link in Codex.')
        try:
            result=subprocess.run(['/usr/bin/open',saved['url']],timeout=6,capture_output=True)
            check(result.returncode==0,'Cannot open Codex. Check the desktop app.')
        except (OSError,subprocess.TimeoutExpired):
            raise ValueError('Cannot launch Codex. Check the desktop app.')
        return dict(ok=True)
    check(cmd in ('save','clear'),'Unsupported chat action')
    with core.connect(True) as db:
        if cmd=='clear':
            db.execute('DELETE FROM skill_chats WHERE skill=?',(key,))
        else:
            url=normalize(req['agent'],req['url'])
            title=core.text(req.get('title',''),140,True).strip()
            db.execute('INSERT OR REPLACE INTO skill_chats VALUES(?,?,?,?)',(key,req['agent'],url,title))
    return dict(ok=True)
