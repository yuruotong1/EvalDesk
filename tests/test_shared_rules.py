import json,sys,tempfile,unittest,threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core,shared_rules as rules,model_runner

class Shared(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for field,value in [('HOME',Path(tmp.name)),('DB',Path(tmp.name)/'test.db')]:
            patcher=patch.object(core,field,value)
            patcher.start()
            self.addCleanup(patcher.stop)
        core.init()
        self.key=rules.change(dict(action='add',name='Evidence',body='Use direct evidence.'))['id']
        self.plans=[p['id'] for p in core.overview()][:2]
    def bind(self,sid,keys):
        return core.change(dict(action='edit',kind='settings',value=dict(ruleIds=keys),sid=sid,revision=core.get(sid)['revision']))
    def test_versions_and_deletion(self):
        saved=[self.bind(s,[self.key]) for s in self.plans]
        req=dict(action='edit',id=self.key,name='Evidence',body='Updated requirement.',revision=1)
        rules.change(req)
        self.assertEqual(len(rules.catalog()[0]['uses']),2)
        for rev in saved:
            old=core.get(rev['id'],rev['revision'])['data']
            new=core.get(rev['id'])['data']
            self.assertEqual(old['sharedRules'][self.key]['body'],'Use direct evidence.')
            self.assertEqual(new['sharedRules'][self.key]['body'],'Updated requirement.')
        with self.assertRaises(ValueError):rules.change(req)
        with self.assertRaises(ValueError):rules.change(dict(action='delete',id=self.key,revision=2))
        for sid in self.plans:self.bind(sid,[])
        rules.change(dict(action='delete',id=self.key,revision=2))
        self.assertFalse(rules.catalog())
        sid=self.plans[0]
        core.change(dict(sid=sid,revision=core.get(sid)['revision'],action='restore',target=saved[0]['revision']))
        self.assertEqual(rules.catalog()[0]['body'],'Use direct evidence.')
    def test_scope_and_grading(self):
        s=core.get(self.plans[0])['data']
        root=s['groups'][0]
        leaf=next(x for x in core.nodes([root]) if 'items' not in x)
        root['ruleIds']=leaf['ruleIds']=[self.key]
        q=dict(s['questions'][0],criteria=[leaf['id']])
        with core.connect(True) as db:rules.snapshot(db,s)
        self.assertFalse(rules.for_question(s,dict(q,criteria=[])))
        linked=rules.for_question(s,q)
        self.assertEqual(linked[0]['applies_to'],[leaf['id']])
        q['ruleIds']=[self.key]
        s['settings']['ruleIds']=[self.key]
        linked=rules.for_question(s,q)
        self.assertEqual(len(linked),1)
        self.assertEqual(linked[0]['applies_to'],'whole question')
        answer=json.dumps(dict(scores={leaf['id']:100},ok=True,reason='OK'))
        with patch.object(model_runner,'ask',side_effect=['response',answer]) as ask:
            stop=threading.Event()
            model_runner.respond('skill',q,stop,'codex')
            model_runner.grade(q,'response',{leaf['id']:leaf},dict(s['settings'],sharedRules=linked),stop,'codex')
            self.assertNotIn('Use direct evidence.',ask.call_args_list[0].args[0])
            self.assertEqual(ask.call_args_list[1].args[0].count('Use direct evidence.'),1)
    def test_import_preserves_text(self):
        self.bind(self.plans[0],[self.key])
        exported=core.get(self.plans[0])['data']
        rules.change(dict(action='edit',revision=1,id=self.key,name='Evidence',body='New text'))
        copy=core.change(dict(action='import',value=exported))
        restored=core.get(copy['id'])['data']
        self.assertEqual(rules.for_question(restored,restored['questions'][0])[0]['requirement'],'Use direct evidence.')
        self.assertNotIn(self.key,restored['sharedRules'])
        self.assertEqual(len(rules.catalog()),2)
    def test_invalid_links(self):
        for keys in [[self.key,self.key],['bad'],['f'*12]]:
            with self.assertRaises(ValueError):self.bind(self.plans[0],keys)
        with self.assertRaises(ValueError):rules.change(dict(action='add',name='evidence',body='test'))
