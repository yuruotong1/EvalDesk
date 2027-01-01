"""Read local skill definitions without loading or executing their code."""
import json,hashlib,io,os,re,stat,zipfile
from pathlib import Path
import core
from core import check

# Canonicalize the home itself (e.g. Windows short names or macOS /var).
# Agent folders and files beneath it must still have no symlinks.
HOME=Path.home().resolve()
MAX=16*1024*1024
MAIN='SKILL.md'
TEXT={'.md','.py','.js','.ts','.mjs','.json','.yaml','.yml','.css','.txt','.toml','.sh','.ps1','.xml','.csv','.html','.rst'}
def digest(data):return hashlib.sha256(data).hexdigest()
# Only personal roots are eligible for distribution. Keep them in step with discovery.
AGENTS={
    'codex': ('', 'Codex Personal', '.codex'),
    'claude': ('claude:', 'Claude', '.claude'),
    'workbuddy': ('wb:', 'WorkBuddy', '.workbuddy'),
    'codebuddy': ('cb:', 'CodeBuddy', '.codebuddy'),
    'shared': ('agent:', 'Shared', '.agents'),
}
def agent_root(target):
    return HOME/AGENTS[target][2]/'skills'
def roots():
    return [('canvas:', 'Canvas',core.HOME.resolve()/'flow-skills'),
        *((prefix,source,agent_root(key)) for key,(prefix,source,_) in AGENTS.items()),
        ('chatgpt:', 'ChatGPT snapshot',core.HOME.resolve()/'chatgpt-snapshots'),
        ('system:', 'Codex System',HOME/'.codex/skills/.system')]
def catalog_dir():return core.HOME.resolve()/'library'
def project_folders():
    # Only recognize conventional project skill directories. Do not follow links or index build copies.
    for app in ('Codex','ChatGPT','Claude','WorkBuddy','CodeBuddy'):
        workspace=HOME/'Documents'/app
        if not workspace.is_dir() or workspace.resolve()!=workspace:continue
        yield from scan_workspace(workspace,app)

def scan_workspace(workspace,app):
    if app=='Codex':
        # A delivered project can be inside work/. Exclude unpacked checks and build trees.
        for md in sorted(workspace.glob('*/*/work/*/delivery/*/.agents/skills/*/SKILL.md')):
            if not md.is_file() or md.resolve()!=md or md.parent.name.startswith('.'):continue
            rel=md.parent.relative_to(workspace).as_posix()
            yield 'project:'+digest(rel.encode())[:32],'Delivery · '+md.parents[3].name,md.parent
    skip={'work','outputs','node_modules','dist','build','vendor','__pycache__','venv','target','__macosx','cache'}
    locations={'.agents':'Project' if app=='Codex' else app+' project','.codex':'Codex project',
               '.claude':'Claude project','.workbuddy':'WorkBuddy project','.codebuddy':'CodeBuddy project',
               'skills':app+' project'}
    for current,dirs,_ in os.walk(workspace,followlinks=False):
        folder=Path(current)
        for entry in sorted(set(dirs)&locations.keys()):
            base=folder/entry if entry=='skills' else folder/entry/'skills'
            if not base.is_dir() or base.resolve()!=base:continue
            for md in sorted(base.glob('*/SKILL.md')):
                if not md.is_file() or md.resolve()!=md or md.parent.name.startswith('.'):continue
                rel=md.parent.relative_to(workspace).as_posix()
                # Preserve existing Codex bindings, including manually assigned folders.
                identity=rel if app=='Codex' else app+'\0'+rel
                key='project:'+digest(identity.encode())[:32]
                yield key,locations[entry]+' · '+folder.relative_to(workspace).as_posix(),md.parent
        depth=len(folder.relative_to(workspace).parts)
        dirs[:]=sorted(d for d in dirs if not d.startswith('.') and d.casefold() not in skip and d!='skills') if depth<6 else []

def folders(include_official=False):
    # Keep old bindings resolvable without offering managed skills in the library.
    for prefix,source,base in roots():
        if not include_official and prefix=='system:':continue
        if not base.is_dir() or base.is_symlink():continue
        for main in sorted(base.glob('*/SKILL.md')):
            folder=main.parent
            if not re.fullmatch(r'[\w][\w.-]{0,110}',folder.name):continue
            if folder.is_symlink() or main.is_symlink() or not main.is_file():continue
            yield prefix+folder.name,source,folder
    yield from project_folders()
    cache=HOME/'.codex/plugins/cache'
    versions={}
    for main in cache.glob('*/*/*/skills/*/SKILL.md'):
        if not main.is_file() or main.resolve()!=main:continue
        vendor,plugin,version,_,name,_=main.relative_to(cache).parts
        if not include_official and vendor.startswith('openai-'):continue
        key=vendor,plugin,name
        old=versions.get(key)
        if old is None or main.stat().st_mtime_ns>old.stat().st_mtime_ns:versions[key]=main
    for (vendor,plugin,name),main in sorted(versions.items()):
        yield 'plugin:'+digest((vendor+'/'+plugin+'/'+name).encode())[:20], 'Plugin cache · '+plugin, main.parent

def permitted(path):
    parts=path.split('/')
    return (not any(not v or v.startswith('.') or v in ('__MACOSX','__pycache__','node_modules') for v in parts)
        and not any(c in path for c in ('\\',':','\0')) and not any(ord(c)<32 for c in path)
        and not re.search(r'(?i)(^|/)(credentials?|secrets?|auth|tokens?|id_rsa)(\.|$)|\.(pem|key|pfx|p12|sqlite3?|db)$',path))
def local_files(folder):
    for root,dirs,names in os.walk(folder,followlinks=False):
        dirs[:]=[x for x in dirs if permitted(x)]
        for name in sorted(names):
            path=Path(root)/name
            rel=path.relative_to(folder).as_posix()
            if permitted(rel) and not path.is_symlink() and path.is_file() and path.resolve()==path:yield rel,path
def read_file(path,limit):
    check(path.is_file() and not path.is_symlink() and path.resolve()==path,'File unavailable')
    check(path.stat().st_size<=limit,'File exceeds size limit')
    return path.read_bytes()
def metadata(body,attr):
    lines=body.splitlines()
    if len(lines)<3 or lines[0].strip()!='---':return ''
    end=next((i for i,line in enumerate(lines[1:],1) if line.rstrip() in ('---','...')),0)
    for i in range(1,end):
        match=re.match(re.escape(attr)+r':[ \t]*(.*)',lines[i])
        if not match:continue
        value=match[1].strip()
        if not value or re.fullmatch(r'[|>][+-]?',value):
            chunks=[]
            for line in lines[i+1:end]:
                if line.strip() and not line.startswith((' ','\t')):break
                if line.strip():chunks.append(line.strip())
            value=' '.join(chunks)
        return value.strip(chr(34)+chr(39))[:450]
    return ''
def decode(data):
    check(0<len(data)<=120000,'Select a nonempty skill file up to 120 KB')
    body=data.decode('utf-8-sig')
    check(body.strip() and '\x00' not in body,'Invalid skill instructions')
    return body
def describe(key,source,data,default):
    body=decode(data)
    title=metadata(body,'name') or default
    heading=re.search(r'^# +(.{1,100})$',body,re.M)
    note=url=''
    keywords=''
    if key.startswith('chatgpt:'):
        if heading:title=heading[1].strip()
        path=core.HOME.resolve()/'chatgpt-snapshots'/default/'.source.json'
        try:
            meta=json.loads(read_file(path,4096))
            if isinstance(meta,dict):
                note=str(meta.get('note',''))[:300]
                keywords+=' '+str(meta.get('keywords',''))[:300]
                if re.fullmatch('https://chatgpt.com/c/[a-f0-9-]{36}',str(meta.get('url'))):url=meta['url']
        except (OSError,ValueError):pass
    if key.startswith('canvas:') and heading:title=heading[1].strip()
    return dict(name=key,title=title,source=source,digest=digest(data),
        keywords=keywords+' '+(heading[1] if heading else ''),sourceNote=note,sourceURL=url,
        description=metadata(body,'description'),version=metadata(body,'version'),
        related=sorted(set(re.findall(r'~/.codex/skills/([\w.-]+)/',body))-{key}),
        exportable=not key.startswith(('plugin:','system:')))
def read_import(key):
    check(re.fullmatch('import:[a-f0-9]{32}',key),'Invalid import ID')
    path=catalog_dir()/(key[7:]+'.zip')
    check(path.is_file(),'Skill package not found')
    return path
def imported():
    for f in sorted(catalog_dir().glob('*.zip')):
        if re.fullmatch('[a-f0-9]{32}',f.stem) and not f.is_symlink():yield 'import:'+f.stem
def normalize(z):
    infos=z.infolist()
    check(len(infos)<=1500 and sum(i.file_size for i in infos)<=MAX*3,'Maximum  1500  files. Uncompressed size limit  48 MB')
    files={}
    for i in infos:
        path=i.filename
        check(not stat.S_ISLNK(i.external_attr>>16) and not i.flag_bits&1,'Symlinks and encrypted files are unsupported')
        check(not path.startswith('/') and '..' not in path.split('/') and '\\' not in path and ':' not in path,'Unsafe archive path')
        if i.is_dir() or not permitted(path):continue
        check(path not in files,'Duplicate file name')
        files[path]=i
    mains=[p for p in files if p.split('/')[-1]==MAIN]
    check(len(mains)==1,'Import one skill with  SKILL.md  at a time')
    prefix=mains[0][:-len(MAIN)]
    return {k[len(prefix):]:v for k,v in files.items() if k.startswith(prefix)}
def store(data,kind):
    check(0<len(data)<=MAX,'Select a file up to 16 MB ')
    buf=io.BytesIO()
    try:
        with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as out:
            if kind=='md':
                decode(data);out.writestr(MAIN,data)
            else:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    files=normalize(z);decode(z.read(files[MAIN]))
                    for path,i in files.items():out.writestr(path,z.read(i))
    except (zipfile.BadZipFile,EOFError,RuntimeError,NotImplementedError) as e:
        raise ValueError('Invalid ZIP file') from e
    key='import:'+digest(data)[:32]
    folder=catalog_dir();folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    check(folder.resolve()==folder,'Library unavailable')
    try:
        with (folder/(key[7:]+'.zip')).open('xb') as f:f.write(buf.getvalue())
    except FileExistsError:pass
    return {'id':key}
def open_import(key):
    return zipfile.ZipFile(io.BytesIO(read_file(read_import(key),MAX*4)))
def installed():
    out=[]
    for key,source,f in folders():
        try:out.append(describe(key,source,read_file(f/MAIN,120000),f.name))
        except (ValueError,OSError):continue
    for key in imported():
        try:
            with open_import(key) as z:
                files=normalize(z)
                out.append(describe(key,'Imported',z.read(files[MAIN]),'Imported skill'))
        except (ValueError,OSError,zipfile.BadZipFile):continue
    return out
def resolve(key):
    for k,source,folder in folders(include_official=True):
        if k==key:return source,folder
    raise ValueError('Skill unavailable. Check the library or relink it.')
def read_source(key):
    if key.startswith('import:'):
        with open_import(key) as z:data=z.read(normalize(z)[MAIN])
    else:data=read_file(resolve(key)[1]/MAIN,120000)
    return decode(data),digest(data)
def detail(key,path=MAIN):
    check(permitted(path),'Unsupported path')
    if key.startswith('import:'):
        with open_import(key) as z:
            files=normalize(z);check(path in files,'File not found')
            listing={k:f.file_size for k,f in files.items()}
            data=z.read(files[path]) if listing[path]<=500000 and Path(path).suffix.lower() in TEXT else None
            entry=describe(key,'Imported',z.read(files[MAIN]),'Imported skill')
    else:
        source,folder=resolve(key);files=dict(local_files(folder));check(path in files,'File not found')
        listing={k:f.stat().st_size for k,f in files.items()}
        data=read_file(files[path],500000) if listing[path]<=500000 and Path(path).suffix.lower() in TEXT else None
        entry=describe(key,source,read_file(files[MAIN],120000),folder.name)
    return dict(**entry,files=listing,path=path,body=data.decode('utf-8-sig',errors='replace') if data is not None else None)
def export(key):
    info=detail(key)
    check(info['exportable'],'Only personal skills can be exported')
    check(len(info['files'])<=1500 and sum(info['files'].values())<=MAX*3,'Package too large to export')
    root=re.sub(r'[^\w.-]+','-',key.split(':',1)[1] if key.startswith('chatgpt:') else info['title']).strip('.-')[:100] or 'skill'
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        if key.startswith('import:'):
            with open_import(key) as src:
                for k,f in normalize(src).items():z.writestr(root+'/'+k,src.read(f))
        else:
            for k,f in local_files(resolve(key)[1]):z.writestr(root+'/'+k,read_file(f,MAX*3))
    return buf.getvalue()

# Folders only change the local catalog. They never move source files.
FAMILY_NAMES={'notion':'Notion','canva':'Canva','google-drive':'Google Workspace',
    'cloud-environment':'Cloud','openai-templates':'Templates','pages':'Pages',
    'sites':'Sites','work-pets':'Desktop pets','spreadsheets':'Spreadsheets',
    'writing':'Writing'}

def family(skill):
    name=skill['title'].casefold()
    if name in ('write-like-me',):return 'writing'
    for key in ('notion','canva'):
        if name==key or name.startswith(key+'-'):return key
    if skill['name'].startswith('plugin:'):
        plugin=skill['source'].partition(' · ')[2]
        if plugin in FAMILY_NAMES:return plugin
    return ''

def library(req=None):
    items=installed()
    defaults={}
    # Namespaced skills often ship together. Never group two copies of
    # the same file into a family based on the duplicate alone.
    families={}
    for s in items:
        t=s['title'].casefold()
        prefix=t.split('-',1)[0]
        if re.fullmatch('[a-z][a-z0-9_]{2,35}',prefix):
            families.setdefault(prefix,set()).add(t)
    for s in items:
        src=s['source']
        s['agent']=('claude' if src.startswith('Claude') else 'workbuddy' if src.startswith(('WorkBuddy','CodeBuddy'))
                    else 'shared' if s['name'].startswith(('import:','agent:','canvas:')) else 'codex')
        key=family(s)
        prefix=s['title'].casefold().split('-',1)[0]
        if not key and len(families.get(prefix,()))>=2:key=prefix
        if s['name'].startswith('canvas:'):key='canvas'
        s['folder']='auto:'+key if key else ''
        if key:defaults[s['folder']]='My skills' if key=='canvas' else FAMILY_NAMES.get(key,key)
    with core.connect(req is not None) as db:
        row=db.execute('SELECT revision,body FROM skill_library WHERE id=1').fetchone()
        rev,state=(row[0],json.loads(row[1])) if row else (0,dict(labels={},moves={}))
        labels,moves=state['labels'],state['moves']
        def layout():
            # Rebuild the visible directory list without rewriting the user's saved choices.
            active={moves.get(s['name'],s['folder']) for s in items}
            folders={k:v for k,v in {**defaults,**labels}.items()
                     if v and (k.startswith('user:') or k in defaults or k in active)}
            names={v.casefold():k for k,v in folders.items()}
            assigned={}
            for item in items:
                key=moves.get(item['name'],item['folder'])
                if key not in folders:
                    title=item['title'].strip() or item['name']
                    key=names.setdefault(title.casefold(),'solo:'+digest(title.casefold().encode())[:24])
                    folders.setdefault(key,labels.get(key) or title)
                assigned[item['name']]=key
            return folders,assigned
        folders,assigned=layout()
        target=''
        if req is not None:
            check(isinstance(req,dict) and req.get('revision')==rev,'Folders changed. Refresh and retry.')
            action=req['action']
            check(action in ('create','edit','remove','move'),'Invalid folder action')
            target='user:'+core.uid() if action=='create' else core.text(req['id'],80,True)
            check(action=='create' or target in folders or (action=='move' and target==''),'Folder not found')
            if action in ('create','edit'):
                name=core.text(req['name'],40).strip()
                check(name!='Uncategorized' and not any(ord(c)<32 for c in name),'Choose a different name')
                check(all(k==target or v.casefold()!=name.casefold() for k,v in folders.items()),'Folder name already in use')
                if target.startswith('solo:') and name!=folders[target]:
                    # Renaming a generated folder makes it a regular, editable group.
                    members=[k for k,v in assigned.items() if v==target]
                    labels.pop(target,None)
                    target='user:'+core.uid()
                    moves.update(dict.fromkeys(members,target))
                folders[target]=labels[target]=name
            if action=='remove':
                folders.pop(target)
                if target.startswith('auto:'):labels[target]=None
                else:labels.pop(target,None)
                for k,v in moves.items():
                    if v==target:moves[k]=''
            else:
                keys=req.get('skills',[])
                known={i['name'] for i in items}
                check(isinstance(keys,list) and all(isinstance(k,str) and k in known for k in keys),'Skill changed. Refresh and retry.')
                check(keys or action!='move','Select a skill')
                if keys and target.startswith('solo:'):labels[target]=folders[target]
                moves.update(dict.fromkeys(keys,target))
            rev+=1
            db.execute('INSERT OR REPLACE INTO skill_library VALUES(1,?,?)',(rev,core.js(state)))
            folders,assigned=layout()
        sources={AGENTS[r['target']][0]+r['name']:r['skill']
                 for r in db.execute('SELECT skill,target,name FROM skill_sync') if r['target'] in AGENTS}
        for item in items:
            item['folder']=assigned[item['name']]
            origin=sources.get(item['name'])
            if origin in assigned:item['syncSource']=origin
        return dict(revision=rev,folders=folders,skills=items,changed=target)
