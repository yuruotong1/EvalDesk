"""Optional integration check using the independent MCP Python client."""
import sys,asyncio,os,tempfile,json
from pathlib import Path
import unittest
try:
    from mcp import ClientSession,StdioServerParameters
except ImportError:
    raise unittest.SkipTest('Optional MCP client not installed')
from mcp.client.stdio import stdio_client
async def exercise(folder,write):
    params=StdioServerParameters(command=sys.executable,args=['-B',str(Path(__file__).resolve().parents[1]/'bridge.py')]+(['--write'] if write else []),env={'EVALDESK_HOME':folder})
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as c:
            res=await c.initialize()
            tools={v.name for v in (await c.list_tools()).tools}
            print(res.serverInfo.name,res.protocolVersion,len(tools))
            assert len(tools)==(9 if write else 4)
            async def call(tool,**args):
                r=await c.call_tool(tool,args)
                assert not r.isError,r
                return json.loads(r.content[0].text)
            assert len(await call('list_suites'))==2
            assert (await call('search_items',sid='audit',kind='question'))['total']==3
            assert (await call('search_items',sid='generate',kind='question'))['total']==3
            if not write:
                assert (await c.call_tool('create_suite',{'name':'denied'})).isError
                return
            r=await call('create_suite',name='临时')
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
with tempfile.TemporaryDirectory() as tmp:
    for mode in [False,True]:asyncio.run(exercise(tmp,mode))
print('MCP OK')
