"""Save local skills as ordinary Markdown. Coordinates are local editor state."""
import json
import math
import os
import re
import threading
import uuid
import catalog
import core
import skill_sync
from core import atomic, check

LOCK = threading.RLock()
PREFIX = "canvas:"
MAX_STEPS = 120


def root():
    return core.HOME.resolve() / 'flow-skills'


def folder_for(key):
    check(isinstance(key,str) and re.fullmatch(r'canvas:[a-f0-9]{24}',key),'Select a saved canvas skill.')
    path = root() / key[len(PREFIX):]
    check(path.resolve()==path and not path.is_symlink(),'Invalid local skill path.')
    return path


def read_layout(key):
    folder = folder_for(key)
    try:
        data = json.loads(catalog.read_file(folder / '.layout.json', 30000))
        if data.get('digest') != catalog.digest(catalog.read_file(folder / catalog.MAIN,120000)):
            return {}
        return data
    except (OSError, ValueError, AttributeError):
        return {}


def sync(data):
    key = data.get('id')
    action = data.get('action')
    check(action in ('status', 'apply'), 'Select a sync action.')
    with LOCK, core.connect(action == 'apply') as db:
        body = catalog.read_file(folder_for(key)/catalog.MAIN, 120000)
        check(catalog.digest(body) == data.get('digest'), 'Reopen the skill to sync its latest version.')
        links = skill_sync.bindings(db, key)
        return skill_sync.run(db, key, body, links, settings=data, publish=action == 'apply')


def sync_status(key):
    with LOCK, core.connect() as db:
        links = skill_sync.bindings(db, key)
        if not links:
            return []
        body = catalog.read_file(folder_for(key)/catalog.MAIN, 120000)
        return skill_sync.run(db, key, body, links)


def save(data):
    body = core.text(data.get('body'),120000).encode('utf-8')
    decoded = catalog.decode(body)
    check(catalog.metadata(decoded,'name').strip() and re.search(r'^## 1\. \S',decoded,re.M),
          'Add a skill name and a first step.')
    positions = data.get('positions',[])
    check(isinstance(positions,list) and len(positions)<=MAX_STEPS and
          all(isinstance(p, list) and len(p)==2 and all(type(v) in (int,float)
              and math.isfinite(v) and abs(v)<=500000 for v in p) for p in positions),
          'Invalid canvas positions.')
    key = data.get('id')
    with LOCK, core.connect(True) as db:
        creating = not key
        if creating:
            key = PREFIX + uuid.uuid4().hex[:24]
        path = folder_for(key)
        if not creating:
            current = catalog.read_file(path/catalog.MAIN,120000)
            check(data.get('digest')==catalog.digest(current)
                  and data.get('revision','')==read_layout(key).get('revision',''),
                  'This skill changed in another window. Save a copy or reopen it first.')
        else:
            path.mkdir(parents=True, mode=0o700,exist_ok=False)
        links = skill_sync.bindings(db, key)
        skill_sync.check_name(body, links)
        digest=catalog.digest(body)
        revision=core.uid()
        layout=core.js(dict(digest=digest, revision=revision, positions=positions)).encode('utf-8')
        atomic(path/catalog.MAIN,body)
        atomic(path/'.layout.json',layout)
        sync_results = skill_sync.run(db, key, body, links, publish=True)
    return dict(id=key,digest=digest,revision=revision,sync=sync_results)


def archive(data):
    with LOCK, core.connect(True) as db:
        folder = folder_for(data.get('id'))
        check(data.get('digest')==catalog.digest(catalog.read_file(folder/catalog.MAIN,120000)),
              'The skill has changed. Reopen it first.')
        target=core.HOME.resolve()/'archived-flows'
        check(target.resolve()==target,'Invalid archive folder.')
        target.mkdir(mode=0o700,exist_ok=True)
        os.rename(folder,target/(folder.name+'-'+core.uid()))
        db.execute('DELETE FROM skill_sync WHERE skill=?', (data['id'],))
    return {'ok':True}
