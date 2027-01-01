"""Build a portable executable, then smoke-test it and assemble one release archive."""
import sysconfig
import json
from importlib.metadata import distribution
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

ASSETS=('index.html','app.js','updates.js','style.css','canvas.css','canvas.js','mark.svg')

PHONE_ASSETS=('phone.html','phone.css','phone.js')

def smoke(binary):
    # Phone-only files must be in every binary, without opening a LAN port in CI.
    from PyInstaller.archive.readers import CArchiveReader
    bundle=CArchiveReader(str(binary))
    paths={path.replace('\\','/'):path for path in bundle.toc}
    for name in PHONE_ASSETS:
        assert bundle.extract(paths['static/'+name])==(ROOT/'static'/name).read_bytes()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory() as home:
        home=str(Path(home).resolve())
        env=dict(os.environ,EVALDESK_HOME=home,EVALDESK_PORT=str(port),HOME=home,USERPROFILE=home)
        # Check TLS and the bundled CA files without contacting GitHub from CI.
        subprocess.run([binary,'--verify-update-tls'],env=env,cwd=home,timeout=45,check=True)
        app=subprocess.Popen([binary,'--no-browser','--no-update'],env=env,cwd=home)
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
            assert call('phone')=={'active':False}
            updates=call('updates')
            assert updates['version']==VERSION and updates['channel']=='offline'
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
            result=call('sync',dict(item,action='apply',targets=['codex'],previous=[]))
            assert any(r['id']=='codex' and r['state']=='synced' for r in result),result
            copy=Path(home)/'.codex/skills/test/SKILL.md'
            assert copy.read_bytes()==sample.encode()
            call('canvas',dict(item,body=sample+'Updated.'))
            assert copy.read_bytes()==(sample+'Updated.').encode()
            r=call('monitor',{'cmd':'start','scope':'e'*64,'labels':['Read','Write']})
            assert not call('progress',{'run':r['id'],'step':1,'status':'done'},r['token'])['finished']
            assert call('progress',{'run':r['id'],'step':2,'status':'skipped'},r['token'])['finished']
            assert not call('monitor?id='+r['id'])['active']
            plan=[dict(step=i,title='Task',after=parents,instruction='Test',expected='',background=False)
                  for i,parents in enumerate([[],[1],[1],[2,3]],1)]
            r=call('monitor',dict(cmd='start',scope='a'*64,plan=plan))
            def dispatch(**data):
                return call('progress',dict(run=r['id'],**data),r['token'])
            assert dispatch(take=2)['assigned']==[1]
            dispatch(step=1,status='running')
            assert dispatch(step=1,status='done',take=2)['assigned']==[2,3]
            dispatch(step=2,status='running')
            dispatch(step=3,status='running')
            assert not dispatch(step=2,status='done',take=1)['tasks']
            assert dispatch(step=3,status='done',take=2)['assigned']==[4]
            dispatch(step=4,status='running')
            assert dispatch(step=4,status='done')['finished']
            print('Binary verified. Version, assets, skills, saving, sync, dispatch, reports, access controls and retired routes passed.')
        finally:
            if os.name == 'nt':
                subprocess.run(['taskkill','/PID',str(app.pid),'/T','/F'],check=False)
            else:
                app.terminate()
            app.wait(timeout=30)

def build():
    os.chdir(ROOT)
    subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--noupx',
                    '--add-data','packaging/VERSION:packaging','--collect-data','certifi',
                    '--name','EvalDesk','--paths',str(ROOT),*[arg for name in ASSETS+PHONE_ASSETS for arg in ('--add-data','static/'+name+':static')],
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
        certifi=distribution('certifi')
        license_file=next(path for path in certifi.files if path.name=='LICENSE')
        shutil.copy2(certifi.locate_file(license_file),src/'CERTIFI-LICENSE.txt')
        sys.path.insert(0, str(ROOT))
        import installer, releases
        target=f'{SYSTEM}-{ARCH}'+('.tar.gz' if SYSTEM=='Linux' else '.zip')
        hashes={path.name:installer.digest(path) for path in src.iterdir()}
        (src/installer.MANIFEST).write_bytes(installer.manifest(VERSION,target,hashes))
        out=ROOT/'release'
        out.mkdir(exist_ok=True)
        if SYSTEM=='Linux':
            package=out/(NAME+'.tar.gz')
            with tarfile.open(package,'w:gz') as archive:
                archive.add(src,arcname='EvalDesk')
        else:
            package=Path(shutil.make_archive(str(out/NAME),'zip',root_dir=folder,base_dir='EvalDesk'))
        # Test the same extraction and launch paths used by installed clients.
        assert package.name==releases.filename(VERSION,target)
        verify=Path(folder)/'verify'
        verify.mkdir()
        smoke(releases.unpack(package.read_bytes(),VERSION,target,verify))
        print(NAME)

if __name__=='__main__':build()
