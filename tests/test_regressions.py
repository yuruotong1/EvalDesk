"""Fictional corrections only. No client history or external providers."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assessment as ev
import catalog
import core
import regressions as rg


class Regressions(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        for mod,name,path in ((core,'HOME',self.root),(core,'DB',self.root/'tests.db'),(catalog,'HOME',self.root)):
            mock=patch.object(mod,name,path)
            mock.start()
            self.addCleanup(mock.stop)
        for folder in ('.codex','.claude'):
            skill=self.root/folder/'skills/clock/SKILL.md'
            skill.parent.mkdir(parents=True)
            skill.write_text('---\nname: clock\n---\nEdit a small notice.\n',encoding='utf8')
        self.skill=self.root/'.codex/skills/clock/SKILL.md'
        core.init()
        ev.install()
        self.input=dict(skill='clock',topic='Event details',request='Shorten the spring sale flyer.',
            before='The old reply omitted a detail.',corrections=['Mention the day.','Keep the closing time.'],
            focus='context',add=True)
        self.tip='Retain details needed for readers to attend a scheduled event.'

    def test_separate_question_and_guide(self):
        entry=rg.store(self.input,dict(kind='Chat',label='Private local note'))
        plan=core.get(entry['sid'])['data']
        q=plan['questions'][0]
        self.assertEqual(q['prompt'],self.input['request'])
        self.assertLess(q['rubric'].index('day'),q['rubric'].index('closing'))
        self.assertEqual(q['judging'],'objective')
        self.assertEqual(core.total(plan),100)
        self.assertEqual(ev.plan(plan)['errors'],[])
        self.assertNotIn('Private local note',core.js(plan))
        self.assertNotIn(self.input['before'],core.js(plan))
        self.assertNotIn('source',rg.listing('clock',entry['id'],brief=True))
        with patch.object(ev.ai,'ask',return_value='ok') as ask:
            ev.ai.respond('Edit',q,threading.Event(),'codex')
            sent=ask.call_args[0][0]
        self.assertIn(q['prompt'],sent)
        self.assertNotIn('closing time',sent)
        self.assertNotIn('omitted',sent)

    def test_exact_skill_scope_and_no_model_call(self):
        before=core.overview()
        with patch.object(ev.ai,'ask',side_effect=AssertionError('Unexpected model call')):
            a=rg.store(self.input)
            b=rg.store(dict(self.input,skill='claude:clock'))
            with self.assertRaises(ValueError):
                rg.store(dict(self.input,skill='missing'))
            with self.assertRaises(ValueError):
                rg.store(dict(self.input,id=a['id'],revision=1,skill='claude:clock'))
        self.assertNotEqual(a['sid'],b['sid'])
        self.assertEqual(len(core.overview()),len(before)+2)
        self.assertEqual(core.overview()[:len(before)],before)
        self.assertEqual(len(rg.listing('clock')),1)

    def test_draft_then_update_and_retry(self):
        a=rg.store(dict(self.input,add=False))
        self.assertEqual(a['state'],'draft')
        self.assertEqual(len(core.overview()),2)
        v=dict(self.input,id=a['id'],revision=1)
        b=rg.store(v)
        self.assertTrue(rg.store(v)['unchanged'])
        self.assertTrue(rg.store(self.input)['unchanged'])
        old=core.get(b['sid'])
        v.update(revision=b['revision'],corrections=self.input['corrections']+['Also retain the venue.'])
        updated=rg.store(v)
        self.assertEqual(updated['question'],b['question'])
        self.assertEqual(len(core.history(b['sid'])),2)
        self.assertEqual(core.get(b['sid'],old['revision']),old)
        now=core.get(b['sid'])['data']['questions']
        self.assertEqual(len(now),1)
        self.assertIn('venue',now[0]['rubric'])
        with self.assertRaises(ValueError):
            rg.store(dict(v,corrections=['Discard the time.']))
        self.assertEqual(len(rg.listing()),1)

    def test_manual_change_is_not_overwritten(self):
        a=rg.store(self.input)
        plan=core.get(a['sid'])
        core.change(dict(sid=a['sid'],id=a['question'],kind='question',action='edit',
                         revision=plan['revision'],value=dict(rubric='Edited in the plan.')))
        self.assertEqual(rg.listing()[0]['state'],'changed')
        with self.assertRaises(ValueError):
            rg.store(self.input)
        with self.assertRaises(ValueError):
            rg.store(dict(self.input,id=a['id'],revision=1,topic='Another title'))
        with self.assertRaises(ValueError):
            rg.remove(dict(cmd='remove',id=a['id'],revision=1,confirm=True))
        rg.remove(dict(cmd='detach',id=a['id'],revision=1,confirm=True))
        self.assertEqual(rg.listing()[0]['state'],'draft')
        self.assertEqual(core.get(a['sid'])['data']['questions'][0]['rubric'],'Edited in the plan.')

    def test_missing_or_vague_evidence_is_not_scored(self):
        for change in (dict(corrections=[]),dict(request='Review this'),dict(corrections=['不对啊']),
                       dict(gap='Missing material'),dict(prompt='The closing time.',rubric='The closing time.'),
                       dict(prompt='Use this guidance. Keep the closing time.')):
            item=rg.build(dict(self.input,**change))
            self.assertTrue(item['gap'])
        self.assertEqual(rg.store(dict(self.input,corrections=[]))['state'],'needs')
        self.assertEqual(len(core.overview()),2)
        with self.assertRaises(ValueError):
            rg.store(dict(self.input,corrections='string'))
        with self.assertRaises(ValueError):
            rg.store(dict(self.input,add='true'))

    def test_redaction_before_storage(self):
        item=rg.store(dict(self.input,request='Edit https://example.invalid/internal and test@example.org',
                           before='API key=secret88',corrections=['Use Bearer abcDEF123 instead.']))
        self.assertEqual(item['state'],'needs')
        with core.connect() as db:
            stored=db.execute('SELECT body FROM regression_cases').fetchone()[0]
        for value in ['example.invalid','test@example.org','secret88','abcDEF123']:
            self.assertNotIn(value,stored)
        self.assertIn(rg.MASK,stored)

    def test_remove_respects_plan_history(self):
        a=rg.store(self.input)
        req=dict(cmd='remove',id=a['id'],revision=1)
        with self.assertRaises(ValueError):
            rg.action(req)
        old=core.get(a['sid'])
        rg.action(dict(req,confirm=True))
        self.assertFalse(rg.listing())
        self.assertFalse(core.get(a['sid'])['data']['questions'])
        self.assertEqual(core.get(a['sid'],old['revision']),old)

    def test_guidance_rejects_obvious_leaks(self):
        for value in ['Q01 is correct.',self.input['request'],'Always answer with this example.',
                      'Score the assignment carefully.','Use https://example.invalid/secret']:
            with self.assertRaises(ValueError):
                rg.store(dict(self.input,principle=value))
        with self.assertRaises(ValueError):
            rg.store(dict(self.input,principle=self.tip,holdout=True))

    def simulate(self,grades):
        first=rg.store(dict(self.input,principle=self.tip,rubric='Private grading text.'))
        second=rg.store(dict(self.input,request='A different flyer.',corrections=['Retain the ticket office.'],
                             holdout=True,focus='format'))
        sid=first['sid']
        self.assertEqual(sid,second['sid'])
        plan=core.get(sid)
        self.assertNotIn(self.tip,core.js(plan))
        calls=[]
        def respond(body,q,stop,agent):
            return 'private answer'
        def grade(q,*args):
            n=len(calls)
            calls.append(q['id'])
            v=grades[n//4][int(q['id']==second['question'])]
            return dict(scores=dict.fromkeys(q['criteria'],v),separate=None,ok=v>=95,reason='Private reasoning')
        def rewrite(message,*args):
            return 'New wording for event notices.'
        with patch.object(ev.ai,'require_agent'),patch.object(ev.ai,'respond',respond),\
             patch.object(ev.ai,'independence',return_value=dict(status='ok',reason='ok')),\
             patch.object(ev.ai,'grade',grade),patch.object(ev.ai,'ask',side_effect=rewrite) as ask:
            job=ev.action(dict(cmd='start',sid=sid,agent='codex',consent=True,optimize=True,
                target=95,limit=3,digest=catalog.read_source('clock')[1],revision=plan['revision']))['job']
            for _ in range(500):
                job=ev.status(sid,job['id'])['job']
                if job['state']!='running':
                    break
                time.sleep(.01)
            self.assertEqual(job['state'],'done',job.get('error'))
            self.assertEqual(len(calls),4*len(grades))
            self.assertNotIn('regressionMemory',job)
            self.assertNotIn('New wording',self.skill.read_text())
            self.assertEqual(ask.call_count,len(grades)-1)
            if ask.call_count:
                message=ask.call_args[0][0]
                self.assertIn(self.tip,message)
                for private in (self.input['request'],first['question'],'Private grading text.','A different flyer.',
                                'private answer','Private reasoning','ticket office',rg.FOCUS['format']):
                    self.assertNotIn(private,message)
        return job

    def test_private_improvement_and_replay(self):
        job=self.simulate([(50,100),(100,100)])
        self.assertEqual(job['verdict'],'Passed')
        self.assertEqual(len(job['optimization']['history']),2)
        self.assertEqual({r['result']['state'] for r in rg.listing()},{'passed'})

    def test_only_holdout_fails_no_rewrite(self):
        job=self.simulate([(100,50)])
        self.assertEqual(job['verdict'],'Failed')
        self.assertEqual(job['optimization']['directions'],[])
        self.assertIn('stopReason',job['optimization'])

    def test_no_progress_stops_early(self):
        job=self.simulate([(45,100),(45,100)])
        self.assertEqual(job['verdict'],'Failed')
        self.assertIn('did not improve',job['optimization']['stopReason'])


if __name__=='__main__':
    unittest.main()
