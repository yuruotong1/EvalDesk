"""Save local skills as ordinary Markdown. Coordinates are local editor state."""
import json
import math
import os
import re
import tempfile
import threading
import uuid
from pathlib import Path
import catalog
import core
from core import check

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


def atomic(path, data):
    with tempfile.NamedTemporaryFile('wb', dir=path.parent, prefix='.temp-', delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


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
    with LOCK:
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
        digest=catalog.digest(body)
        revision=core.uid()
        layout=core.js(dict(digest=digest, revision=revision, positions=positions)).encode('utf-8')
        atomic(path/catalog.MAIN,body)
        atomic(path/'.layout.json',layout)
    return dict(id=key,digest=digest,revision=revision)


def archive(data):
    with LOCK:
        folder = folder_for(data.get('id'))
        check(data.get('digest')==catalog.digest(catalog.read_file(folder/catalog.MAIN,120000)),
              'The skill has changed. Reopen it first.')
        target=core.HOME.resolve()/'archived-flows'
        check(target.resolve()==target,'Invalid archive folder.')
        target.mkdir(mode=0o700,exist_ok=True)
        os.rename(folder,target/(folder.name+'-'+core.uid()))
    return {'ok':True}
