import sys,json,time,tempfile,unittest,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core,catalog,assessment as ev,studio,providers

class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.headers.get('Authorization')!='Bearer demo-secret':
            self.send_error(401);return
        if self.path=='/v1/models':
            page=dict(data=[dict(id='demo'),dict(id='test-1')],has_more=True,last_id='test-1')
        elif self.path=='/v1/models?after=test-1':
            page=dict(data=[dict(id='test-1'),dict(id='test-2'),dict(id='another')],has_more=False)
        else:self.send_error(404);return
        content=core.js(page).encode()
        self.send_response(200);self.send_header('Content-Length',str(len(content)));self.end_headers()
        self.wfile.write(content)
    def do_POST(self):
        msg=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        prompt=msg['messages'][0]['content']
        self.server.calls.append(prompt)
        result='Sample response'
        if 'Improve the structure' in prompt:
            result=dict(reason='Clarify intent',groups=[dict(id='g',name='Clarity',priority='low',
                items=[dict(id='metric',name='Accuracy',description='Correct meaning',weight=100)])])
        elif 'Draft exactly' in prompt:
            result=dict(questions=[dict(prompt='Test input',rubric='Private key facts',criteria=['metric'],topic='Meaning')])
        elif 'Improve the following skill' in prompt:result='Improved general instructions.'
        elif '独立检查技能' in prompt:result=dict(status='正常',reason='OK')
        elif 'Independently check' in prompt:result=dict(status='clear',reason='OK')
        elif not prompt.startswith('Assist') and 'scores' in prompt and 'metric' in prompt:
            result=dict(scores=dict(metric=self.server.grades.pop(0)),reason='Check',ok=True)
        if isinstance(result,dict):result=core.js(result)
        data=core.js(dict(choices=[dict(message=dict(content=result))])).encode()
        self.send_response(200 if self.path=='/v1/chat/completions' and self.headers.get('Authorization')=='Bearer demo-secret' else 401)
        self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)

class Studio(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        for mod,prop,value in [(core,'HOME',self.root),(core,'DB',self.root/'test.db'),(catalog,'HOME',self.root)]:
            p=patch.object(mod,prop,value);p.start();self.addCleanup(p.stop)
        core.init();ev.install()
        self.skill=self.root/'.codex/skills/sample/SKILL.md'
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text('---\nname: sample\n---\nOriginal instructions.\n')
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Provider)
        self.server.calls=[];self.server.grades=[60,100]
        threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.02},daemon=True).start()
        self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)
        self.cfg=dict(cmd='save',url='http://127.0.0.1:%d/v1'%self.server.server_port,model='demo',key='demo-secret')
        result=studio.action(self.cfg)
        self.assertNotIn('demo-secret',core.js(result))
        self.model=result['id']
        s=dict(id='sample',name='Trial',skill='sample',groups=[dict(id='g',name='Group',items=[
            dict(id='metric',name='Meaning',weight=100)])],questions=[],runs=[],
            settings=dict(core.get('generate')['data']['settings'],threshold=90,minimum=80,rounds=1))
        with core.connect(True) as db:core.save(db,s,'test','trial')
        self.base=dict(sid='sample',digest=ev.ai.skill('sample')[1],model=self.model,revision=core.get('sample')['revision'],message='test',count=1)
    def draft(self):
        result=studio.action(dict(self.base,cmd='draft'))
        self.accept=dict(result,cmd='accept',sid='sample')
        self.rev=studio.action(self.accept)['revision']
    def run_evaluation(self):
        self.draft()
        j=ev.action(dict(sid='sample',revision=self.rev,digest=self.base['digest'],agent=self.model,cmd='start',
                   consent=True,optimize=True,limit=1,target=95))['job']
        for _ in range(250):
            if j['id'] not in ev.events:break
            time.sleep(.02)
        self.job=ev.status('sample',j['id'])['job']
        self.assertEqual(self.job['state'],'done',self.job.get('error'))
        self.apply=dict(cmd='apply',sid='sample',job=j['id'],digest=self.job['digest'],confirm=True)
    def test_upgrade_keeps_private_checks_out_of_rewrites(self):
        s=core.get('sample')['data']
        s['questions']=[dict(regression=dict(holdout=x)) for x in (False,True)]
        records=[dict(pos=i,rating=core.js(dict(scores=dict(metric=v),ok=False,flags=[])),ref=None)
                 for i,v in enumerate((67,11))]
        rounds=[dict(blocks=['aggregate with private results'])]
        self.assertEqual(ev.rewrite_feedback(s,records,rounds),rounds)
        s['regressionPlan']=True
        self.assertEqual(ev.rewrite_feedback(s,records,rounds),[dict(name='Meaning',count=1,mean=67)])
        self.assertEqual(ev.rewrite_feedback(s,records[1:],rounds),[])

    def test_upgrade_preserves_scores_when_all_data_is_test_only(self):
        self.draft()
        with core.connect(True) as db:
            s=core.unpack(core.row(db,'sample'))
            s['regressionPlan']=True
            s['questions'][0]['regression']=dict(holdout=True)
            rev=core.save(db,s,'test','legacy import')['revision']
        job=ev.action(dict(sid='sample',revision=rev,digest=self.base['digest'],agent=self.model,
                           cmd='start',consent=True,optimize=True,limit=2,target=95))['job']['id']
        for _ in range(250):
            if job not in ev.events:break
            time.sleep(.02)
        result=ev.status('sample',job)['job']
        self.assertEqual((result['state'],result.get('score')),('done',60))
        self.assertEqual(len(result['optimization']['history']),1)
        self.assertEqual(len(core.get('sample')['data']['runs']),1)
        self.assertFalse(any('Improve the following skill' in c for c in self.server.calls))
        self.assertIn('Original',self.skill.read_text())
    def test_discovery(self):
        req=dict(cmd='discover',id=self.model,url=self.cfg['url'])
        before=providers.path().read_bytes()
        self.assertEqual(studio.action(req)['ids'],['another','demo','test-1','test-2'])
        other=dict(req,url=self.cfg['url']+'/other')
        with self.assertRaisesRegex(ValueError,'different base URL'):studio.action(other)
        with self.assertRaisesRegex(ValueError,'401'):studio.action(dict(req,key='wrong'))
        self.assertEqual(before,providers.path().read_bytes())
        self.assertEqual(studio.action(dict(self.cfg,cmd='discover',url=self.cfg['url']+'/chat/completions'))['ids'][0],'another')
    def test_batch(self):
        req=dict(cmd='save',id=self.model,url=self.cfg['url'],models=['demo','test-1','test-2','demo'])
        result=studio.action(req)
        items=result['models']
        self.assertEqual(len(items),3)
        self.assertEqual(items[0]['id'],self.model)
        self.assertEqual(len({i['group'] for i in items}),1)
        self.assertNotIn('demo-secret',core.js(result))
        self.assertEqual(providers.path().read_text().count('demo-secret'),1)
        for m in items:self.assertEqual(providers.get(m['id'])['model'],m['model'])
        studio.action(dict(req,revision=items[0]['revision'],models=['test-1','manual']))
        self.assertEqual(providers.public()[0]['id'],items[1]['id'])
        with self.assertRaises(ValueError):studio.action(dict(req,id=items[1]['id'],revision=items[0]['revision']))
        with self.assertRaises(ValueError):studio.action(dict(req,id=items[1]['id'],models=[]))
        with core.connect(True) as db:
            db.execute("INSERT INTO sessions(id,sid,base,name,mode,status,meta) VALUES ('old','sample',1,'old',?,'paused','{}')",(items[1]['id'],))
        with self.assertRaisesRegex(ValueError,'active evaluations'):studio.action(dict(req,id=items[1]['id'],models=['manual']))
    def test_legacy_profile(self):
        providers.path().write_text(core.js({self.model:dict(model='demo',url=self.cfg['url'],label='Provider',key='demo-secret')}))
        self.assertEqual(providers.get(self.model)['model'],'demo')
        result=studio.action(dict(cmd='save',url=self.cfg['url'],id=self.model,models=['demo','second']))
        self.assertEqual(result['models'][0]['id'],self.model)
        self.assertEqual(providers.get(result['models'][1]['id'])['key'],'demo-secret')
    def test_rubric(self):
        self.draft()
        src=core.get('sample')
        req=dict(self.base,cmd='rubric',revision=self.rev)
        result=studio.action(req)
        self.assertEqual(result['groups'][0]['name'],'Clarity')
        self.assertEqual(core.get('sample'),src)
        core.change(dict(action='structure',sid='sample',revision=self.rev,value=dict(groups=result['groups'])))
        current=core.get('sample')['data']
        self.assertEqual(src['data']['questions'],current['questions'])
        self.assertEqual(src['data']['settings'],current['settings'])
        with self.assertRaises(ValueError):studio.action(req)
        req.update(revision=core.get('sample')['revision'])
        for field,value in [('priority','high'),('id','replacement')]:
            with patch.object(ev.ai,'structured',return_value=dict(groups=[dict(result['groups'][0],**{field:value})],reason='edit')):
                with self.assertRaises(ValueError):studio.action(req)
        result['groups'][0]['items'][0]['weight']=80
        with patch.object(ev.ai,'structured',return_value=result):
            with self.assertRaises(ValueError):studio.action(req)
    def test_scoped_draft(self):
        result=studio.action(dict(self.base,cmd='draft',criterion='g'))
        self.assertEqual(result['questions'][0]['criteria'],['metric'])
        with self.assertRaises(ValueError):studio.action(dict(self.base,cmd='draft',criterion='missing'))
    def test_chat(self):
        self.assertEqual(studio.action(dict(self.base,cmd='chat'))['answer'],'Sample response')
        if sys.platform!='win32':self.assertEqual(providers.path().stat().st_mode & 0o777,0o600)
        with self.assertRaises(ValueError):studio.action(dict(self.cfg,id=self.model,url='https://example.org/',key=''))
        with self.assertRaises(ValueError):providers.endpoint('http://example.org/v1')
        self.draft()
        with self.assertRaises(ValueError):studio.action(self.accept)
        self.assertNotIn('demo-secret',core.js(core.get('sample')))
    def test_apply(self):
        before=self.skill.read_bytes()
        self.run_evaluation()
        self.assertEqual([x['score'] for x in self.job['optimization']['history']],[60,100])
        self.assertEqual(before,self.skill.read_bytes())
        self.assertNotIn('Private key facts',next(x for x in self.server.calls if 'Improve the following skill' in x))
        self.assertIn('+Improved',studio.action(dict(self.apply,cmd='proposal'))['diff'])
        result=studio.action(self.apply)
        self.assertEqual(Path(result['backup']).read_bytes(),before)
        self.assertTrue(self.skill.read_text().startswith('---\nname: sample\n---\nImproved'))
        with self.assertRaises(ValueError):studio.action(self.apply)
    def test_external_edit(self):
        self.run_evaluation()
        self.skill.write_text('Newer version')
        with self.assertRaises(ValueError):studio.action(self.apply)
        self.assertEqual(self.skill.read_text(),'Newer version')
    def test_critical_review(self):
        core.change(dict(action='edit',kind='group',id='g',sid='sample',revision=self.base['revision'],value={'priority':'high'}))
        self.base['revision']=core.get('sample')['revision']
        self.draft()
        job=ev.action(dict(sid='sample',revision=self.rev,digest=self.base['digest'],agent=self.model,cmd='start',
                   consent=True,optimize=True,limit=1,target=95))['job']['id']
        def wait():
            for _ in range(250):
                if job not in ev.events:break
                time.sleep(.02)
            return ev.status('sample',job)['job']
        state=wait()
        self.assertEqual(state['state'],'review')
        self.assertEqual(self.server.grades,[100])
        ev.action(dict(sid='sample',job=job,cmd='decide',cycle=1,pos=0,key='metric',choice='confirm',seq=state['seq']))
        self.assertTrue(wait()['optimization']['eligible'])
        self.assertIn('Original',self.skill.read_text())
    def test_limit(self):
        self.server.grades=[60,92]
        self.run_evaluation()
        original=ev.status('sample',self.job['id'],scores='0')['job']['card']
        current=ev.status('sample',self.job['id'],scores='current')['job']['card']
        self.assertEqual((original['score'],current['score']),(60,92))
        self.assertEqual((original['rows'][0]['score'],current['rows'][0]['score']),(60,92))
        self.assertFalse(self.job['optimization']['eligible'])
        with self.assertRaises(ValueError):studio.action(self.apply)
        self.assertIn('Original',self.skill.read_text())
    def test_pass_without_rewrite(self):
        self.server.grades=[100]
        self.run_evaluation()
        self.assertEqual(self.job['optimization']['step'],0)
        with self.assertRaises(ValueError):studio.action(self.apply)
if __name__=='__main__':unittest.main()
