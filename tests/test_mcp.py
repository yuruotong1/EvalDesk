"""Optional integration check using the independent MCP Python client."""
import sys,asyncio,os,tempfile,json
from pathlib import Path
import unittest
try:
    from mcp import ClientSession,StdioServerParameters
except ImportError:
    raise unittest.SkipTest('Optional MCP client not installed')
from mcp.client.stdio import stdio_client
async def exercise(folder,mode):
    write=mode in ('--write','--full')
    params=StdioServerParameters(command=sys.executable,args=['-B',str(Path(__file__).resolve().parents[1]/'bridge.py')]+([mode] if mode else []),env={'EVALDESK_HOME':folder,'HOME':folder,'EVALDESK_PORT':str(port)})
    if mode=='--full':
        # Run just the bridge against a real read-only SQLite connection.
        # The separate HTTP service still owns a writable temporary database.
        params.args=['-B','-c',"""
import pathlib,runpy,sqlite3,sys
connect=sqlite3.connect
def readonly(path,*args,**kw):
    return connect(pathlib.Path(path).as_uri()+'?mode=ro',*args,uri=True,**kw)
sqlite3.connect=readonly
sys.path.insert(0,str(pathlib.Path(sys.argv[1]).parent))
runpy.run_path(sys.argv[1],run_name='__main__')
""",*params.args[1:]]
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as c:
            res=await c.initialize()
            tools={v.name for v in (await c.list_tools()).tools}
            print(res.serverInfo.name,res.protocolVersion,len(tools))
            assert len(tools)=={'--library':2,'':4,'--write':9,'--full':16}[mode]
            if mode!='--full':
                assert (await c.call_tool('evaluation_status',{'sid':'audit'})).isError
            async def call(tool,**args):
                r=await c.call_tool(tool,args)
                assert not r.isError,r
                return json.loads(r.content[0].text)
            if mode in ('--library','--full'):
                assert any(v['name']=='fixture' for v in await call('list_skills'))
                assert 'Sample instructions' in (await call('get_skill',id='fixture'))['body']
            if mode=='--library':
                assert (await c.call_tool('list_suites',{})).isError
                return
            assert len(await call('list_suites'))==2
            assert (await call('search_items',sid='audit',kind='question'))['total']==3
            assert (await call('search_items',sid='generate',kind='question'))['total']==3
            if not write:
                assert (await c.call_tool('create_suite',{'name':'denied'})).isError
                return
            r=await call('create_suite',name='Fixture',skill='fixture')
            sid=r['id'];old=r['revision']
            r=await call('save_item',sid=sid,revision=old,kind='group',action='add',value={'name':'大类'})
            assert (await c.call_tool('save_item',{'sid':sid,'revision':old,'kind':'group','action':'add','value':{'name':'stale'}})).isError
            r=await call('save_item',sid=sid,revision=r['revision'],kind='metric',parent=r['item_id'],action='add',value={'name':'质量','weight':100})
            r=await call('save_item',sid=sid,revision=r['revision'],kind='question',action='add',value={'id':'TEST','prompt':'问题','rubric':'判据','criteria':[r['item_id']]})
            r=await call('save_item',sid=sid,revision=r['revision'],kind='question',id='TEST',action='edit',value={'prompt':'更新后'})
            v=await call('save_snapshot',sid=sid,revision=r['revision'],name='保存')
            r=await call('remove_item',sid=sid,revision=v['revision'],kind='question',id='TEST',confirm=True)
            assert (await call('search_items',sid=sid,kind='question'))['total']==0
            r=await call('restore_revision',sid=sid,revision=r['revision'],target=v['revision'],confirm=True)
            assert (await call('search_items',sid=sid,kind='question'))['items'][0]['prompt']=='更新后'
            assert (await call('get_suite',sid=sid))['revision']==r['revision']
            assert (await call('list_changes',sid=sid))[0]['author']=='MCP'
            if mode!='--full':return
            assert res.serverInfo.name=='evodesk' and 'EvoDesk' in res.instructions
            sample=dict(skill='fixture',request='Edit this public note.',corrections=['Retain the date.'],add=True)
            entry=await call('save_regression',**sample)
            assert entry['state']=='linked' and (await call('save_regression',**sample))['unchanged']
            assert (await call('find_regressions',skill='fixture'))[0]['id']==entry['id']
            assert (await call('find_regressions',skill='fixture',id=entry['id']))['corrections']==sample['corrections']
            assert (await call('search_items',sid=entry['sid'],kind='question'))['total']==1
            pre=await call('evaluation_status',sid=sid)
            assert not pre['plan']['errors'] and pre['plan']['count']==1
            args=dict(sid=sid,revision=pre['revision'],agent='codex',digest=pre['plan']['digest'],consent=True)
            for change in (dict(consent=False),dict(digest='stale'),dict(revision=0)):
                assert (await c.call_tool('start_evaluation',{**args,**change})).isError
            job=(await call('start_evaluation',**args))['job']['id']
            assert (await c.call_tool('start_evaluation',args)).isError
            async def wait_for(state):
                for i in range(150):
                    info=(await call('evaluation_status',sid=sid,job=job))['job']
                    if info['state']==state:return info
                    await asyncio.sleep(.02)
                raise AssertionError(info)
            await call('control_evaluation',sid=sid,job=job,action='pause')
            await wait_for('paused')
            release.set()
            await call('control_evaluation',sid=sid,job=job,action='resume',confirm=True)
            final=await wait_for('done')
            assert final['score']==100 and final['verdict']=='Passed'
            assert (await call('search_items',sid=sid,kind='run'))['total']==pre['plan']['rounds']

# Real loopback app, temporary workspace and simulated provider.
import threading
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desk,core,catalog,assessment
release=threading.Event()
def answer(body,q,stop,agent):
    while not release.wait(.02):
        if stop.is_set():raise assessment.ai.Paused()
    return 'answer'
with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
    root=Path(temp).resolve()
    skill=root/'.codex/skills/fixture'
    skill.mkdir(parents=True)
    (skill/'SKILL.md').write_text('---\nname: fixture\ndescription: Demo\n---\nSample instructions')
    def mock(module,**values):
        for key,value in values.items():stack.enter_context(patch.object(module,key,value))
    mock(catalog,HOME=root)
    mock(assessment.ai,executable=lambda agent:'/test',respond=answer,
         independence=lambda *args:dict(status='ok',reason='fixture'),
         grade=lambda q,*args:dict(scores={k:100 for k in q['criteria']},ok=True,separate=None,reason='test'))
    with desk.ThreadingHTTPServer(('127.0.0.1',0),desk.Handler) as server:
        port=server.server_port
        addr='127.0.0.1:'+str(port)
        db=root/'desk.sqlite3'
        mock(core,HOME=root,DB=db)
        mock(desk,DB=db,PORT=port,ADDR=addr,ORIGIN='http://'+addr)
        core.init()
        assessment.install()
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            for mode in ('--library','','--write','--full'):
                with tempfile.TemporaryDirectory() as independent:
                    asyncio.run(exercise(str(root) if mode in ('--full','--library') else independent,mode))
        finally:
            release.set()
            server.shutdown()
            thread.join()
print('MCP OK')
