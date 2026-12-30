from pathlib import Path
import sys,tempfile,os,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core
class Store(unittest.TestCase):
 def setUp(self):
    t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
    core.HOME=Path(t.name);core.DB=core.HOME/'test.db';core.init()
 def test_history(self):
    a=core.get('audit');q=a['data']['questions'][0];core.init()
    assert len(core.overview())==2 and len(core.history('audit'))==1
    assert len(a['data']['questions'])==3 and len(core.get('generate')['data']['questions'])==3
    v={'sid':'audit','revision':a['revision'],'kind':'question','id':q['id'],'action':'delete'}
    b=core.change(v)
    with self.assertRaises(ValueError):core.change(v)
    assert len(core.get('audit')['data']['questions'])==2
    core.change(dict(v,action='restore',revision=b['revision'],target=a['revision']))
    assert core.get('audit')['data']==a['data']
 def test_isolation(self):
    a=core.get('audit');v=core.change(dict(action='import',value=a['data']))
    assert len(core.overview())==3 and core.get('audit')==a
    obj=core.get(v['id'])['data']
    assert obj['questions']==a['data']['questions'] and obj['runs']==a['data']['runs']
    assert obj['groups']==a['data']['groups']
    with self.assertRaises(ValueError):
        core.change(dict(sid=v['id'],kind='metric',id='m1',parent='g1',action='delete',revision=v['revision']))
    assert core.get(v['id'])['revision']==v['revision']
 def test_weight(self):
    v=core.change(dict(action='add',kind='suite',value={'name':'New'}))
    r=core.change(dict(sid=v['id'],action='add',kind='question',value={'prompt':'a','rubric':'b'},revision=v['revision']))
    with self.assertRaises(ValueError):
        core.change(dict(sid=v['id'],action='freeze',value={'name':'bad'},revision=r['revision']))
if __name__=='__main__':unittest.main()
