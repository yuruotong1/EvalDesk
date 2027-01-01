"""Storage for library folders and optional chat links."""
from pathlib import Path
from contextlib import contextmanager
import sys,os,json,uuid,sqlite3,tempfile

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

def check(value,message):
    if not value:raise ValueError(message)
def uid():return uuid.uuid4().hex[:12]
def js(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def text(s,n=180,blank=False):
    check(isinstance(s,str) and (blank or s.strip()) and len(s)<=n,'Enter text up to %s  characters'%n)
    return s

def atomic(path, data, *, create=False, verify=None):
    """Stage beside the destination, then publish the complete file."""
    f = tempfile.NamedTemporaryFile('wb', dir=path.parent, prefix='.temp-', delete=False)
    tmp = Path(f.name)
    try:
        with f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if verify:
            verify()
        if create:
            os.link(tmp, path)  # Never clobber a file created since the initial check.
        else:
            os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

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
        db.execute('CREATE TABLE IF NOT EXISTS skill_chats(skill TEXT PRIMARY KEY,agent TEXT NOT NULL,url TEXT NOT NULL,title TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS skill_library(id INTEGER PRIMARY KEY,revision INTEGER NOT NULL,body TEXT NOT NULL)')
        db.execute('''CREATE TABLE IF NOT EXISTS skill_sync(
            skill TEXT NOT NULL, target TEXT NOT NULL, name TEXT NOT NULL, digest TEXT NOT NULL,
            PRIMARY KEY(skill,target), UNIQUE(target,name))''')
