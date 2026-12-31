from pathlib import Path
import unittest,sys,time,tempfile,json
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core,assessment as ev,model_runner as ai

class Agents(unittest.TestCase):
    def test_cli_round_trip(self):
        import threading
        with tempfile.TemporaryDirectory() as d:
            cli=Path(d)/'demo'
            cli.write_text("""#!/usr/bin/python3
import sys,json,pathlib
args=sys.argv[1:]
body=sys.stdin.read()
if '-o' in args:
    pathlib.Path(args[args.index('-o')+1]).write_text(body)
else:
    assert '--strict-mcp-config' in args and '-p' in args
    assert '--tools' in args or '--disallowedTools' in args
    print(json.dumps(dict(result=body)))
""")
            command=ai.command_for
            def python_cli(*args):
                return [sys.executable,*command(*args)]
            with patch.object(ai,'executable',return_value=str(cli)),patch.object(ai,'command_for',side_effect=python_cli):
                for k in ai.AGENTS:
                    self.assertEqual(ai.ask('测试 $USER',threading.Event(),k),'测试 $USER')

class Evaluate(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        core.HOME=Path(t.name);core.DB=core.HOME/'trial.sqlite';core.init();ev.install()
        s=dict(id='s',name='test',skill='test',settings=dict(core.get('generate')['data']['settings'],rounds=1,minimum=70,threshold=75),
           groups=[dict(id='top',name='一级',priority='high',items=[dict(id='sub',name='二级',items=[
           dict(id='x',name='末级',description='',weight=100)])])],
           questions=[dict(id='internal',label='hidden answer',rubric='hidden rubric',topic='topic',segment='Core',
               prompt='sample task',criteria=['x'],extra={})],runs=[])
        with core.connect(True) as db:core.save(db,s,'testing','testing')
        self.ind='clear'
        self.score=85
        self.agent='codex'
        self.prompts=[]
        def answer(prompt,stop,agent):
            self.assertEqual(agent,self.agent)
            self.prompts.append(prompt)
            if 'Independently check the skill' in prompt:return json.dumps(dict(status=self.ind,reason='fixture'))
            if 'independent evaluator' in prompt:return json.dumps(dict(scores={'x':self.score},reason='fixture',ok=True))
            return 'sample response'
        for m in [patch.object(ai,'executable',return_value='/test/cli'),patch.object(ai,'skill',return_value=('test rules','abc')),patch.object(ai,'ask',side_effect=answer)]:
            m.start();self.addCleanup(m.stop)
    def start(self):
        ev.action(dict(sid='s',cmd='start',agent=self.agent,digest='abc',consent=True,revision=core.get('s')['revision']))
        for _ in range(200):
            with ev.lock:
                if not ev.events:break
            time.sleep(.01)
        self.assertFalse(ev.events)
        with core.connect() as db:job=db.execute('SELECT id FROM sessions ORDER BY rowid DESC LIMIT 1').fetchone()[0]
        return ev.status('s',job,True)['job']
    def decide(self,j,choice):
        return ev.action(dict(cmd='decide',key='x',sid='s',job=j['id'],cycle=1,pos=0,choice=choice,seq=j['seq']))['job']
    def compare(self,j,side='B'):
        req=dict(cmd='compare',sid='s',job=j['id'],seq=j['seq'],cycle=1,pos=0,key='x',consent=True)
        result=dict(original_style='Lead with context',alternative_style='Lead with a request',alternative='A different answer')
        with patch('preferences.secrets.choice',return_value=side),patch.object(ai,'ask',return_value=json.dumps(result)) as mocked:
            next_job=ev.action(req)['job']
            cached=ev.action(dict(req,seq=next_job['seq']))['job']
            self.assertEqual(mocked.call_count,1)
            self.assertEqual(cached['items'],next_job['items'])
            self.assertNotIn('hidden answer',mocked.call_args.args[0])
        return next_job

    def test_ab_remembers_original_and_isolates_grader(self):
        old=self.start()
        j=self.compare(old)
        with self.assertRaises(ValueError):self.decide(old,'A')
        result=ev.action(dict(cmd='decide',sid='s',job=j['id'],seq=j['seq'],cycle=1,pos=0,key='x',choice='B',remember=True))['job']
        self.assertEqual((result['score'],result['verdict']),(100,'Passed'))
        self.prompts.clear()
        j=self.start()
        self.assertNotIn('Lead with context',self.prompts[1])
        self.assertIn('Lead with context',self.prompts[2])
        self.assertNotIn('A different answer',self.prompts[2])
        self.assertNotIn('styleMemory',j)
        self.assertNotIn('Lead with context',core.js(core.get('s')))
        with self.assertRaises(ValueError):self.decide(j,'B')

    def test_ab_alternative_fails_without_memory(self):
        j=self.compare(self.start(),'A')
        result=self.decide(j,'B')
        self.assertEqual((result['score'],result['verdict']),(85,'Failed'))
        self.assertFalse(ev.action(dict(cmd='preferences',sid='s',revision=core.get('s')['revision']))['entries'])

    def test_objective_score_only_and_preference_management(self):
        req=dict(sid='s',revision=core.get('s')['revision'],key='x',trait='Prefer a short lead')
        for _ in range(2):entry=ev.action(dict(req,cmd='remember'))['entries'][0]
        self.assertEqual(entry['votes'],2)
        core.change(dict(action='edit',kind='question',id='internal',sid='s',revision=req['revision'],value=dict(judging='objective')))
        j=self.start()
        self.assertEqual((j['state'],j['score'],j['verdict']),('done',85,'Passed'))
        self.assertNotIn(req['trait'],self.prompts[2])
        self.assertFalse(ev.action(dict(req,cmd='forget',revision=core.get('s')['revision'],latest=entry['latest']))['entries'])

    def test_mixed_criteria_never_share_preferences(self):
        import preferences
        s=core.get('s')['data']
        leaf=s['groups'][0]['items'][0]['items'][0]
        s['groups'][0]['judging']='objective'
        leaf['judging']='subjective'
        q=dict(s['questions'][0],criteria=['top','x'])
        saved={'top':{'noise':2},'x':{'relevant':3}}
        self.assertEqual(preferences.grading(s,q,{},saved)['stylePreferences'],{'x':{'relevant':3}})
        self.assertEqual(preferences.grading(s,dict(q,judging='objective'),{},saved),{})
        self.assertEqual([f['key'] for f in ev.flags_for(s,q,dict(scores={'top':80,'x':85}))],['x'])
        with core.connect(True) as db:
            preferences.remember(db,s,'x','relevant')
            self.assertFalse(preferences.snapshot(db,dict(s,skill='unrelated')))
            self.assertFalse(preferences.snapshot(db,dict(s,id='unrelated')))

    def test_bad_pair_is_not_saved(self):
        j=self.start()
        req=dict(sid='s',seq=j['seq'],cmd='compare',key='x',cycle=1,pos=0,job=j['id'])
        with self.assertRaises(ValueError):ev.action(req)
        with patch.object(ai,'ask',return_value='{"alternative":"sample response"}'),patch.object(ai,'RATING_RETRY_DELAYS',(0,0)):
            with self.assertRaises(ValueError):ev.action(dict(req,consent=True))
        self.assertEqual(ev.status('s')['job']['seq'],j['seq'])
        self.assertEqual(self.decide(j,'dismiss')['verdict'],'Passed')

    def test_card_review_and_decision(self):
        j=self.start()
        def card():
            return ev.status('s',j['id'],scores='current')['job']['card']
        self.assertEqual(card()['rows'][0]['state'],'review')
        self.assertIsNone(card()['verdict'])
        self.decide(j,'dismiss')
        self.assertEqual((card()['rows'][0]['state'],card()['rows'][0]['score']),('passed',100))
        self.assertEqual(card()['score'],100)
        self.assertNotIn('card',ev.status('s',j['id'])['job'])
        with self.assertRaises(ValueError):ev.status('s',j['id'],scores='1')

    def test_multiple_rounds_count_one_question(self):
        j=self.start()
        with core.connect(True) as db:
            r=ev.find(db,'s',j['id'])
            s=core.get('s')['data']
            s['settings']['rounds']=2
            db.execute("UPDATE attempts SET ref=? WHERE job=?",(core.js({'x':'dismiss'}),j['id']))
            def rows():
                return ev.scorecard(db,r,s,{},'current')['rows']
            self.assertEqual(rows()[0]['state'],'pending')
            rating=core.js(dict(flags=[],scores={'x':90},ok=False,reason='required'))
            db.execute("INSERT INTO attempts(job,cycle,pos,rating) VALUES (?,2,0,?)",(j['id'],rating))
            items=rows()
            self.assertEqual(len(items),1)
            self.assertEqual([a['state'] for a in items[0]['attempts']],['passed','failed'])
            self.assertEqual((items[0]['state'],items[0]['score']),('failed',90))
            db.execute("UPDATE attempts SET rating=?,ref=NULL WHERE job=?",
                (core.js(dict(flags=[],scores={},ok=True,reason='standalone')),j['id']))
            self.assertEqual((rows()[0]['state'],rows()[0]['score']),('passed',None))

    def test_high(self):
        j=self.start()
        self.assertEqual(j['state'],'review')
        self.assertEqual(core.get('s')['data']['runs'],[])
        self.assertNotIn('hidden',self.prompts[1])
        self.assertIn('hidden rubric',self.prompts[2])
        grade=self.decide(j,'confirm')
        self.assertEqual((grade['score'],grade['verdict']),(85,'Failed'))
        with self.assertRaises(ValueError):self.decide(j,'dismiss')
    def test_dismiss(self):
        j=self.start()
        result=self.decide(j,'dismiss')
        self.assertEqual(result['score'],100)
        self.assertEqual(result['verdict'],'Passed')
        self.assertEqual(ev.status('s',j['id'],True)['job']['items'][0]['rating']['scores']['x'],85)
    def test_low(self):
        core.change(dict(kind='group',action='edit',id='top',sid='s',value={'priority':'low'},revision=core.get('s')['revision']))
        j=self.start()
        self.assertEqual((j['state'],j['score'],j['verdict']),('done',85,'Passed'))
    def test_no_issue(self):
        self.score=100
        self.assertEqual(self.start()['state'],'done')
    def test_independent(self):
        self.score=100;self.ind='violation'
        self.assertEqual(self.start()['score'],59)
    def test_retry_grading_keeps_answer(self):
        self.score=100
        good=ai.ask.side_effect
        invalid=iter(['{"scores":', '{"scores":{}}'])
        def flaky(prompt,stop,agent):
            result=good(prompt,stop,agent)
            return next(invalid,result) if '"scores"' in result else result
        with patch.object(ai,'ask',side_effect=flaky),patch.object(ai,'RATING_RETRY_DELAYS',(0,0)):
            j=self.start()
        self.assertEqual((j['state'],j['answered'],j['done'],j['score']),('done',1,1,100))
        self.assertEqual(len(self.prompts),5)
        self.assertEqual(sum('sample response' in p for p in self.prompts),3)
        self.assertEqual(len(core.get('s')['data']['runs']),1)

    def test_stop_during_retry(self):
        import threading
        stop=threading.Event()
        def pause(delay):
            stop.set()
            return True
        with patch.object(ai,'ask',return_value='bad') as ask,patch.object(stop,'wait',side_effect=pause):
            with self.assertRaises(ai.Paused):ai.structured('check',stop,'codex',lambda obj:None)
            ask.assert_called_once()

    def test_no_regrade_on_uncertainty_or_provider_failure(self):
        import threading
        question=core.get('s')['data']['questions'][0]
        for value,reason in [('{"uncertain":true}','Insufficient grading evidence'),(ValueError('HTTP 401'),'HTTP 401')]:
            with patch.object(ai,'ask',side_effect=[value]) as ask:
                with self.assertRaisesRegex(ValueError,reason):
                    ai.grade(question,'answer',{'x':{}},{'policy':''},threading.Event(),'codex')
                ask.assert_called_once()

    def test_incomplete(self):
        self.score=None
        with patch.object(ai,'RATING_RETRY_DELAYS',(0,0)):
            j=self.start()
        self.assertIn('after 3 attempts',j['error'])
        self.assertEqual((j['answered'],j['done']),(1,0))
        self.assertEqual(len(self.prompts),5)
        self.assertEqual(j['state'],'paused')
        self.assertEqual(core.get('s')['data']['runs'],[])
    def test_agent_attribution(self):
        for agent in ('workbuddy','claude'):
            self.agent=agent;self.score=100
            j=self.start()
            self.assertEqual((j['agent'],j['state']),(agent,'done'))
            self.assertEqual(core.get('s')['data']['runs'][-1]['detail']['Agent'],ai.AGENTS[agent][0])
    def test_unavailable(self):
        with patch.object(ai,'executable',return_value=None):
            with self.assertRaises(ValueError):self.start()
        self.assertFalse(self.prompts)
    def test_no_consent(self):
        with self.assertRaises(ValueError):
            ev.action(dict(sid='s',cmd='start',agent=self.agent,digest='abc',consent=False,revision=core.get('s')['revision']))
        self.assertFalse(self.prompts)
if __name__=='__main__':unittest.main()
