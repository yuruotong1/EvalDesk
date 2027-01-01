"""Build a portable executable, then smoke-test it and assemble one release archive."""
import sysconfig
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request as http
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT/'packaging/VERSION').read_text().strip()
SYSTEM = {'darwin':'macOS','win32':'Windows','linux':'Linux'}[sys.platform]
ARCH = {'amd64':'x64','x86_64':'x64','arm64':'arm64','aarch64':'arm64'}[platform.machine().lower()]
NAME = f'EvalDesk-v{VERSION}-{SYSTEM}-{ARCH}'
BINARY = 'EvalDesk.exe' if os.name == 'nt' else 'EvalDesk'

ASSETS=('index.html','app.js','style.css','canvas.css','canvas.js','mark.svg')

def smoke(binary):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory() as home:
        env=dict(os.environ,EVALDESK_HOME=home,EVALDESK_PORT=str(port),HOME=home,USERPROFILE=home)
        app=subprocess.Popen([binary,'--no-browser'],env=env,cwd=home)
        root=f'http://127.0.0.1:{port}'
        client=http.build_opener(http.ProxyHandler({}))
        def load(path,data=None,token=None):
            headers={'Origin':root,'X-EvalDesk':'1','Content-Type':'application/json'} if data is not None else {}
            if token:headers={'Content-Type':'application/json','X-Flow-Token':token}
            req=http.Request(root+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
            with client.open(req, timeout=3) as r:
                return r.read()
        def call(path,*args):return json.loads(load('/api/'+path,*args))
        try:
            for _ in range(160):
                if app.poll() is not None:raise RuntimeError('App exited early')
                try:
                    if call('health')['service']=='evaldesk-skills-1':break
                except OSError:pass
                time.sleep(.15)
            else:raise RuntimeError('App timed out')
            for name in ASSETS:
                assert load('/'+(name if name!='index.html' else ''))==(ROOT/'static'/name).read_bytes()
            assert b'canvas.js' in load('/?view=samples')
            for path in ['api/models','api/config','api/list','api/ai','studio.js','api/regressions','samples.js','evaluate.js']:
                try:load('/'+path)
                except urllib.error.HTTPError as exc:assert exc.code==404
                else:raise AssertionError(path)
            sample='---\nname: test\ndescription: "Small test."\n---\n\n<!-- skill-flow:v1 -->\n\n# Test\n\n## 1. Confirm\n> After: none\n\nProvide an answer.\n'
            item=call('canvas',{'body':sample,'positions':[[0,0]]})
            assert call('skill?id='+item['id'])['body']==sample
            assert any(x['name']==item['id'] for x in call('library')['skills'])
            r=call('monitor',{'cmd':'start','scope':'e'*64,'labels':['Read','Write']})
            assert not call('progress',{'run':r['id'],'step':1,'status':'done'},r['token'])['finished']
            assert call('progress',{'run':r['id'],'step':2,'status':'skipped'},r['token'])['finished']
            assert not call('monitor?id='+r['id'])['active']
            print('Binary verified. Assets, skills, saving, reports, access controls and retired routes passed.')
        finally:
            if os.name == 'nt':
                subprocess.run(['taskkill','/PID',str(app.pid),'/T','/F'],check=False)
            else:
                app.terminate()
            app.wait(timeout=30)

def build():
    os.chdir(ROOT)
    subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--noupx',
                    '--name','EvalDesk','--paths',str(ROOT),*[arg for name in ASSETS for arg in ('--add-data','static/'+name+':static')],
                    'packaging/launcher.py'],check=True)
    with tempfile.TemporaryDirectory() as folder:
        src=Path(folder)/'EvalDesk'
        src.mkdir()
        shutil.copy2(ROOT/'dist'/BINARY,src/BINARY)
        for file in ('LICENSE','README.md','THIRD-PARTY-NOTICES.txt','packaging/START-HERE.txt','packaging/VERSION'):
            shutil.copy2(ROOT/file,src/Path(file).name)
        for path in (Path(sys.base_prefix),Path(sysconfig.get_path('stdlib'))):
            if (path/'LICENSE.txt').exists():
                shutil.copy2(path/'LICENSE.txt',src/'PYTHON-LICENSE.txt')
                break
        smoke(src/BINARY)
        out=ROOT/'release'
        out.mkdir(exist_ok=True)
        if SYSTEM=='Linux':
            with tarfile.open(out/(NAME+'.tar.gz'),'w:gz') as archive:
                archive.add(src,arcname='EvalDesk')
        else:
            shutil.make_archive(str(out/NAME),'zip',root_dir=folder,base_dir='EvalDesk')
        print(NAME)

if __name__=='__main__':build()
