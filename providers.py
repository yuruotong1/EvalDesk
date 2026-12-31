"""Local model profiles. Only safe profile metadata is returned to clients."""
import http.client,json,os,tempfile,threading
from urllib.parse import urlsplit
import core
from core import check,text,js

lock=threading.RLock()
def path():return core.HOME/'model-profiles.json'
def connections():
    with lock:
        if not path().exists():return {}
        data=json.loads(path().read_text(encoding='utf-8'))
        for group,v in data.items():
            if 'model' in v:  # Single-model profiles keep their original evaluation IDs.
                model=v.pop('model')
                v['models']={group:model}
                title,sep,suffix=v['label'].rpartition(' · ')
                if sep and title and suffix.lower().replace(' ','-')==model.lower():v['label']=title
        return data

def profiles():
    out={}
    for group,v in connections().items():
        for key,model in v['models'].items():
            label=v['label']
            if label!=model:label+=' · '+model
            out[key]=dict(label=label,provider=v['label'],group=group,revision=v.get('revision',''),
                          model=model,url=v['url'],key=v['key'])
    return out

def get(key):
    result=profiles().get(key)
    check(result,'Model unavailable. Check Models in AI Studio.')
    return result

def public():
    return [dict(id=k,label=v['label'],provider=v['provider'],group=v['group'],revision=v['revision'],
                 model=v['model'],url=v['url'],hasKey=bool(v['key']),
                 command='',client='Model API',installed=True) for k,v in profiles().items()]

def endpoint(raw):
    url=text(raw,500).strip().rstrip('/')
    parts=urlsplit(url)
    check(parts.hostname and not parts.username and not parts.password and not parts.query and not parts.fragment
          and '@' not in parts.netloc and not any(c.isspace() for c in url)
          and (parts.scheme=='https' or (parts.scheme=='http' and parts.hostname in ('localhost','127.0.0.1','::1'))),
          'Use an HTTPS base URL or a local HTTP endpoint without credentials or query parameters.')
    if parts.port is not None:check(parts.port>0,'Invalid port')
    return parts

def connection(req,data):
    key=req.get('id','')
    if not key:return 'connection:'+core.uid(),None
    group=next((k for k,v in data.items() if key==k or key in v['models']),None)
    check(group,'Connection unavailable. Refresh the page.')
    old=data[group]
    check(req.get('revision',old.get('revision',''))==old.get('revision',''),'Connection changed. Refresh the page.')
    return group,old

def credentials(req,old):
    url=text(req['url'],500).strip().rstrip('/')
    endpoint(url)
    secret=text(req.get('key',''),4096,True).strip()
    check(all(32<ord(c)<127 for c in secret),'Invalid API key.')
    if old:
        check(old['url']==url,'Add another connection for a different base URL.')
        if not secret and not req.get('clear'):secret=old['key']
    return url,secret

def discover(req):
    from urllib.parse import urlencode
    _,old=connection(req,connections())
    base,secret=credentials(req,old)
    url=endpoint(base)
    route=url.path.removesuffix('/chat/completions').rstrip('/')+'/models'
    headers={'Accept':'application/json'}
    if secret:headers['Authorization']='Bearer '+secret
    ids=set();after='';visited=set()
    for _ in range(50):
        cls=http.client.HTTPSConnection if url.scheme=='https' else http.client.HTTPConnection
        conn=cls(url.hostname,url.port,timeout=20)
        try:
            conn.request('GET',route+('?'+urlencode({'after':after}) if after else ''),headers=headers)
            res=conn.getresponse()
            check(res.status==200,'Could not fetch models (HTTP %s). Check the URL and key, or enter IDs manually.'%res.status)
            raw=res.read(8000001)
            check(len(raw)<=8000000,'Model list too large.')
            try:page=json.loads(raw)
            except ValueError:raise ValueError('Expected a JSON model list. Enter IDs manually.') from None
        except (OSError,http.client.HTTPException,UnicodeError):
            raise ValueError('Unable to reach the models endpoint. Check your connection or enter IDs manually.') from None
        finally:conn.close()
        check(isinstance(page,dict) and isinstance(page.get('data'),list),'Unsupported model list. Enter IDs manually.')
        for item in page['data']:
            key=item.get('id') if isinstance(item,dict) else item
            if isinstance(key,str) and 0<len(key.strip())<=180 and key.isprintable() and not (secret and secret in key):
                ids.add(key.strip())
        if not page.get('has_more'):
            check(ids,'No model IDs returned. Enter IDs manually.')
            return dict(ids=sorted(ids,key=str.casefold))
        after=page.get('last_id')
        check(isinstance(after,str) and after and after not in visited,'Could not fetch the complete list. Check pagination.')
        visited.add(after)
    raise ValueError('Too many model pages. Enter IDs manually.')

def manage(req):
    with lock:
        data=connections()
        group,old=connection(req,data)
        previous=old['models'] if old else {}
        if req['cmd']=='delete':
            check(old and req.get('confirm') is True,'Confirm removal.')
            del data[group]
            selected={}
        else:
            url,secret=credentials(req,old)
            values=req.get('models',[req.get('model')])
            check(isinstance(values,list) and values,'Select at least one model.')
            names=list(dict.fromkeys(text(x,180).strip() for x in values))
            check(all(x.isprintable() for x in names),'Invalid model ID.')
            existing={name:k for k,name in previous.items()}
            selected={existing.get(n) or 'api:'+core.uid():n for n in names}
            label=text(req.get('label') or (names[0] if len(names)==1 else endpoint(url).hostname),180).strip()
            data[group]=dict(label=label,url=url,key=secret,models=selected,revision=core.uid())
        removed=previous.keys()-selected.keys()
        if removed:
            with core.connect() as db:
                active={r[0] for r in db.execute("SELECT mode FROM sessions WHERE status NOT IN ('done','cancelled')")}
                check(not active.intersection(removed),'Finish or stop active evaluations before removing their models.')
        fd,tmp=tempfile.mkstemp(dir=core.HOME)
        try:
            with os.fdopen(fd,'w',encoding='utf8') as f:f.write(js(data))
            os.replace(tmp,path())
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        return dict(models=public(),id=next(iter(selected),''))

def ask(key,prompt):
    cfg=get(key)
    url=endpoint(cfg['url'])
    cls=http.client.HTTPSConnection if url.scheme=='https' else http.client.HTTPConnection
    conn=cls(url.hostname,url.port,timeout=120)
    headers={'Content-Type':'application/json'}
    if cfg['key']:headers['Authorization']='Bearer '+cfg['key']
    data=dict(model=cfg['model'],messages=[dict(role='user',content=prompt)],stream=False)
    route=url.path if url.path.endswith('/chat/completions') else url.path+'/chat/completions'
    try:
        conn.request('POST',route,body=js(data).encode(),headers=headers)
        response=conn.getresponse()
        check(response.status==200,'Model returned HTTP %d. Check the URL, key, model and quota.'%response.status)
        raw=response.read(2000001)
        check(len(raw)<=2000000,'Model response too large.')
        try:answer=json.loads(raw)['choices'][0]['message']['content']
        except (ValueError,IndexError,TypeError,KeyError):raise ValueError('Expected a chat completions response.') from None
        answer=text(answer,150000).strip()
        if len(cfg['key'])>=8:answer=answer.replace(cfg['key'],'[redacted]')
        return answer
    except (OSError,http.client.HTTPException,UnicodeError):
        raise ValueError('Could not reach the model. Check the URL, network and timeout.') from None
    finally:conn.close()
