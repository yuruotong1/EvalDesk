"""Build a portable executable, then smoke-test it and assemble one release archive."""
import importlib.metadata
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
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT/'packaging/VERSION').read_text().strip()
SYSTEM = {'darwin':'macOS','win32':'Windows','linux':'Linux'}[sys.platform]
ARCH = {'amd64':'x64','x86_64':'x64','arm64':'arm64','aarch64':'arm64'}[platform.machine().lower()]
NAME = f'EvalDesk-v{VERSION}-{SYSTEM}-{ARCH}'
BINARY = 'EvalDesk.exe' if os.name == 'nt' else 'EvalDesk'

def smoke(binary):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ,EVALDESK_HOME=home,EVALDESK_PORT=str(port))
        app = subprocess.Popen([binary,'--no-browser'],env=env,cwd=home)
        def load(path):
            with urllib.request.urlopen(f'http://127.0.0.1:{port}'+path, timeout=3) as r:
                return r.read()
        try:
            for _ in range(180):
                if app.poll() is not None:raise RuntimeError('Launcher exited early')
                try:
                    if b'evaldesk-community-1' in load('/api/health'):break
                except OSError:pass
                time.sleep(.25)
            else:raise RuntimeError('Launcher timed out')
            assert b'EvalDesk' in load('/') and b'studio-once' in load('/studio.js')
            assert b'Compare A/B' in load('/evaluate.js') and b'.ab-pair' in load('/evaluate.css')
            assert b'sharedPage' in load('/rules.js') and b'.rule-picker' in load('/rules.css')
            assert json.loads(load('/api/rules'))==[]
            assert b'regressions.js' not in load('/') and b'regressionPage' not in load('/app.js')
            for removed in ('/api/regressions','/regressions.js','/regressions.css'):
                try:load(removed)
                except urllib.error.HTTPError as exc:assert exc.code==404
                else:raise AssertionError('Retired route still served')
            plans=json.loads(load('/api/list'))
            assert sorted(x['questions'] for x in plans)==[3,3]
            assert not json.loads(load('/api/models'))
            mcp=json.loads(load('/api/config'))['full']['mcpServers']['evodesk']
            assert Path(mcp['command']).samefile(binary) and mcp['args']==['--mcp','--full']
            messages=[dict(jsonrpc='2.0',id=i,method=method,params={}) for i,method in enumerate(('initialize','tools/list'))]
            res=subprocess.run([mcp['command'],*mcp['args']],env=dict(env,**mcp['env']),cwd=home,
                               input=''.join(json.dumps(v)+'\n' for v in messages).encode(),
                               stdout=subprocess.PIPE,timeout=50,check=True)
            tools={t['name'] for t in json.loads(res.stdout.splitlines()[-1])['result']['tools']}
            assert len(tools)==14 and {'evaluation_status','start_evaluation','save_item'}<=tools
            assert not tools.intersection({'find_regressions','save_regression'})
        finally:
            if os.name == 'nt':
                subprocess.run(['taskkill','/PID',str(app.pid),'/T','/F'],check=False)
            else:
                app.terminate()
            app.wait(timeout=30)
    print('Packaged app and MCP checks passed')

def build():
    os.chdir(ROOT)
    subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--noupx',
                    '--name','EvalDesk','--paths',str(ROOT),'--add-data','static:static',
                    '--add-data','seed.json:.','--collect-data','certifi','packaging/launcher.py'],check=True)
    with tempfile.TemporaryDirectory() as folder:
        src=Path(folder)/'EvalDesk'
        src.mkdir()
        shutil.copy2(ROOT/'dist'/BINARY,src/BINARY)
        for file in ('LICENSE','README.md','packaging/START-HERE.txt'):
            shutil.copy2(ROOT/file,src/Path(file).name)
        shutil.copytree('examples',src/'examples')
        shutil.copytree('docs',src/'docs')
        for path in (Path(sys.base_prefix),Path(sysconfig.get_path('stdlib'))):
            if (path/'LICENSE.txt').exists():
                shutil.copy2(path/'LICENSE.txt',src/'PYTHON-LICENSE.txt')
                break
        dist=importlib.metadata.distribution('certifi')
        for entry in dist.files or ():
            if entry.name.lower().startswith('license'):
                shutil.copy2(dist.locate_file(entry),src/'CERTIFI-LICENSE.txt')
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
