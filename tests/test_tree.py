import unittest,tempfile,sys,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core
class Tree(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        core.HOME=Path(t.name);core.DB=core.HOME/'tree.db';core.init()
        self.initial=core.get('audit')
        self.tree=copy.deepcopy(self.initial['data']['groups'])
    def save(self,links=None):
        return core.change(dict(action='structure',sid='audit',revision=self.initial['revision'],
                                value=dict(groups=self.tree,links=links or {})))
    def test_structure(self):
        group=self.tree[0]
        leaf=group['items'].pop()
        group['items'].append(dict(name='内层',id='inner',items=[dict(name='第三层',id='child',items=[leaf])]))
        self.tree.reverse()
        r=self.save({'X01':self.initial['data']['questions'][0]['criteria']+[leaf['id']]})
        new=core.get('audit')['data']
        self.assertEqual(core.total(new),100)
        self.assertEqual(new['groups'],self.tree)
        self.assertEqual(new['runs'],self.initial['data']['runs'])
        old=copy.deepcopy(self.initial['data']['questions'])
        core.look(old,'X01')['criteria'].append(leaf['id'])
        self.assertEqual(new['questions'],old)
        self.assertEqual(len(core.history('audit')),2)
        with self.assertRaises(ValueError):self.save()
        restored=core.change(dict(action='restore',sid='audit',revision=r['revision'],target=self.initial['revision']))
        self.assertEqual(core.get('audit')['data'],self.initial['data'])
    def test_reject_broken_links_and_collisions(self):
        leaf=self.tree[0]['items'].pop()
        with self.assertRaises(ValueError):self.save()
        self.tree[0]['items']+=[leaf,leaf]
        with self.assertRaises(ValueError):self.save()
        self.assertEqual(core.get('audit'),self.initial)
    def test_empty_child_blocks_snapshot(self):
        self.tree[0]['items'].append(dict(name='未完成',id='inner',items=[]))
        r=self.save()
        with self.assertRaises(ValueError):
            core.change(dict(action='freeze',sid='audit',revision=r['revision'],value={'name':'test'}))
    def test_new_child_preserves_questions_and_score(self):
        item=self.tree[0]['items'][0]
        item['items']=[dict(id='newChild',name='新增子项',weight=item.pop('weight'),description='')]
        initial=self.initial['data']['questions']
        q=next(q for q in initial if item['id'] in q['criteria'])
        self.save({q['id']:q['criteria']+['newChild']})
        s=core.get('audit')['data']
        self.assertEqual(core.total(s),100)
        self.assertEqual(core.look(s['questions'],q['id'])['criteria'],q['criteria']+['newChild'])
        self.assertEqual(len(s['questions']),len(initial))
    def test_unweighted_draft_only(self):
        self.tree[0]['items'].append(dict(id='draft',name='未配分',weight=0,description=''))
        r=self.save()
        self.assertEqual(core.total(core.get('audit')['data']),100)
        with self.assertRaises(ValueError):
            core.change(dict(action='freeze',sid='audit',revision=r['revision'],value={'name':'bad'}))
    def test_nested_legacy_api(self):
        def run(action,kind,**kw):
            core.change(dict(action=action,kind=kind,sid='audit',revision=core.get('audit')['revision'],**kw))
        run('add','group',parent='g1',value={'name':'分组','id':'child'})
        run('edit','metric',parent='g2',id='m3',move='child',value={'weight':20})
        run('edit','group',parent='g1',id='child',move='g3',value={'name':'下级'})
        with self.assertRaises(ValueError):run('edit','group',id='g3',move='child')
        s=core.get('audit')['data']
        self.assertEqual(core.total(s),100)
        self.assertEqual(core.collection(s,'metric','child')[0]['id'],'m3')
        self.assertEqual(s['questions'],self.initial['data']['questions'])
if __name__=='__main__': unittest.main()
