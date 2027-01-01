import io,sqlite3,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import catalog,core,canvas_store as store,monitor,outline_reader

SAMPLE="""---
name: local-test
description: "Describe a new feature."
---

<!-- skill-flow:v1 -->

# Feature brief

Wait for all prerequisites. Independent steps can run in parallel.

## 1. Read
> After: none

Gather release notes.

## 2. Explain
> After: 1

Write a concise summary.
"""
POS=[[-1,2],[0,144]]

class Local(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        for m in (patch.object(catalog,'HOME',self.root),
                  patch.object(core,'HOME',self.root/'data'),
                  patch.object(core,'DB',self.root/'data'/'desk.sqlite3')):
            m.start()
            self.addCleanup(m.stop)
        core.init()
        monitor.init()

class Canvas(Local):
    def test_history_untouched(self):
        with core.connect(True) as db:
            db.execute('CREATE TABLE plans(name TEXT PRIMARY KEY)')
            db.execute("INSERT INTO plans VALUES('Existing')")
        core.init()
        monitor.init()
        with core.connect() as db:
            self.assertEqual(db.execute('SELECT name FROM plans').fetchone()[0],'Existing')

    def test_file_and_coordinates(self):
        d=store.save(dict(body=SAMPLE,positions=POS))
        self.assertTrue(d['id'].startswith('canvas:'))
        saved=catalog.detail(d['id'])
        self.assertEqual(saved['body'],SAMPLE)
        self.assertEqual(saved['title'],'Feature brief')
        self.assertEqual(store.read_layout(d['id'])['positions'],POS)
        lib=catalog.library()
        self.assertEqual(lib['folders']['auto:canvas'],'My skills')
        self.assertEqual(lib['skills'][0]['agent'],'shared')
        with zipfile.ZipFile(io.BytesIO(catalog.export(d['id']))) as z:
            self.assertEqual(z.namelist(),['Feature-brief/SKILL.md'])
            self.assertEqual(z.read(z.namelist()[0]).decode(),SAMPLE)

    def test_save_only_own_file(self):
        for value in ('my-skill','system:abc','canvas:/../private','canvas:'+('a'*25),'import:abc'):
            with self.assertRaises(ValueError):
                store.save(dict(id=value,body=SAMPLE,positions=POS))
        self.assertEqual(catalog.installed(),[])

    def test_reject_symlink_and_out_of_bounds(self):
        for bad in ([[10,False]],[['1',1]],[[0,0,0]],['0'],[[999000,1]],POS*70):
            with self.assertRaises(ValueError):store.save(dict(body=SAMPLE,positions=bad))
        if sys.platform!='win32':
            store.root().symlink_to(self.root,target_is_directory=True)
            with self.assertRaises(ValueError):store.save(dict(body=SAMPLE,positions=POS))
            self.assertFalse((self.root/'SKILL.md').exists())

    def test_position_only_edit_cannot_overwrite_other_window(self):
        d=store.save(dict(body=SAMPLE,positions=POS))
        newer=store.save(dict(**d,body=SAMPLE,positions=POS[::-1]))
        self.assertEqual(newer['digest'],d['digest'])
        self.assertNotEqual(newer['revision'],d['revision'])
        with self.assertRaisesRegex(ValueError,'another window'):
            store.save(dict(**d,body=SAMPLE,positions=POS))
        self.assertEqual(store.read_layout(d['id'])['positions'],POS[::-1])

    def test_external_change_preserved(self):
        d=store.save(dict(body=SAMPLE,positions=POS))
        md=store.folder_for(d['id'])/'SKILL.md'
        md.write_text('new text')
        self.assertEqual(store.read_layout(d['id']),{})
        with self.assertRaisesRegex(ValueError,'another window'):store.save(dict(**d,body=SAMPLE))
        with self.assertRaisesRegex(ValueError,'changed'):store.archive(d)
        self.assertEqual(md.read_text(),'new text')

    def test_archive_recoverable(self):
        d=store.save(dict(body=SAMPLE,positions=POS))
        store.archive(d)
        self.assertEqual(catalog.installed(),[])
        self.assertEqual(next((core.HOME/'archived-flows').glob('*/SKILL.md')).read_text(),SAMPLE)

    def test_save_and_restore_folder(self):
        entry=store.save(dict(body=SAMPLE,positions=POS))
        data=catalog.library(dict(action='create',revision=0,name='My group',skills=[entry['id']]))
        store.save(dict(**entry,body=SAMPLE.replace('Read','Review'),positions=POS))
        lib=catalog.library()
        self.assertEqual(lib['skills'][0]['folder'],data['changed'])
        self.assertIn('## 1. Review',catalog.detail(entry['id'])['body'])

class Runs(Local):
    scope='1'*64
    def start(self,n=3,scope=None):
        return monitor.command(dict(cmd='start',scope=scope or self.scope,labels=[str(i) for i in range(n)]))
    def emit(self,r,n,s='done',**kw):
        return monitor.event(dict(run=r['id'],step=n,status=s,**kw),r['token'])
    def call(self,r,cmd,scope=None):
        return monitor.command(dict(cmd=cmd,scope=scope or self.scope,id=r['id']))

    def test_live_one_key_per_run(self):
        r=self.start()
        s=self.start()
        self.assertNotEqual(r['token'],s['token'])
        with self.assertRaises(ValueError):self.emit({**r,'token':s['token']},1)
        with self.assertRaises(ValueError):self.call(r,'stop',scope='b'*64)
        self.assertNotIn('token',monitor.fetch(r['id']))
        self.assertNotIn('token',self.call(r,'list')[0])
        self.assertEqual(r['token'],self.call(r,'open')['token'])
        self.assertEqual(self.call(r,'list',scope='f'*64),[])

    def test_serial_and_concurrent_receipts(self):
        r=self.start(17)
        self.emit(r,1,'running')
        self.emit(r,1,'done')
        with ThreadPoolExecutor(max_workers=10) as pool:
            list(pool.map(lambda n:self.emit(r,n,'running'),range(2,18)))
            list(pool.map(lambda n:self.emit(r,n),range(2,18)))
        final=monitor.fetch(r['id'])
        self.assertEqual(len(final['events']),34)
        self.assertFalse(final['active'])
        self.assertNotIn('token',self.call(r,'open'))
        with self.assertRaises(ValueError):self.emit(r,1)

    def test_duplicated_events_and_conflicting_reports(self):
        r=self.start(3)
        self.emit(r,1,'running')
        self.emit(r,1,'running')
        self.emit(r,1,'done')
        self.emit(r,2,'failed')
        self.assertEqual(len(monitor.fetch(r['id'])['events']),3)
        self.assertTrue(self.emit(r,3,'skipped')['finished'])

    def test_run_can_be_stopped_and_removed(self):
        r=self.start()
        self.emit(r,1)
        self.assertFalse(self.call(r,'stop')['active'])
        with self.assertRaises(ValueError):self.emit(r,1,'running')
        self.assertEqual(self.call(r,'open')['events'][0]['step'],1)
        self.call(r,'delete')
        self.assertEqual(self.call(r,'list'),[])
        with self.assertRaisesRegex(ValueError,'not found'):monitor.fetch(r['id'])

    def test_invalid_event(self):
        r=self.start()
        for n,s in ((0,'done'),(True,'done'),(4,'done'),('1','done'),(1,'possible'),(1,'running ')):
            with self.assertRaises(ValueError):self.emit(r,n,s)
        with self.assertRaises(ValueError):self.emit(r,1,note='x'*321)
        self.assertFalse(monitor.fetch(r['id'])['events'])
        for invalid in (0,121):
            with self.assertRaises(ValueError):self.start(invalid)

    def test_run_expires_even_after_reopening_app(self):
        r=self.start()
        monitor.init()
        self.assertEqual(self.call(r,'open')['token'],r['token'])
        with patch.object(monitor,'now',return_value=r['created']+12*3600):
            with self.assertRaises(ValueError):self.emit(r,1,'done')
            self.assertNotIn('token',self.call(r,'open'))
            self.assertFalse(self.call(r,'list')[0]['active'])

class Preview(unittest.TestCase):
    def test_sequential_parallel_and_merge(self):
        for s,expect in [
           ('# 试写\n## 步骤\n1. 整理材料。\n2. 并行执行：提取要点、收集图片。\n3. 汇总输出。',['提取要点','收集图片']),
           ('# Demo\n## Workflow\n1. Read.\n2. Run tests and lint in parallel.\n3. Merge.',['tests','lint'])]:
            seq=outline_reader.extract(s)
            self.assertEqual(len(seq['items']),3)
            self.assertEqual(seq['items'][1]['kind'],'parallel')
            self.assertEqual([x['title'] for x in seq['items'][1]['branches']],expect)
    def test_no_implicit_concurrency(self):
        seq=outline_reader.extract('# Steps\n1. 读取设置。\n2. 不要并行执行A和B。\n3. 检查并行度。')
        self.assertFalse(any(x['kind']=='parallel' for x in seq['items']))
    def test_skip_examples_and_metadata(self):
        src='---\nname: sample\n---\n# Steps\n~~~\n1. This is code.\n~~~\n1. Read.\n2. Write.'
        seq=outline_reader.extract(src)
        self.assertEqual([t['title'] for t in seq['items']],['Read','Write'])
        self.assertEqual(seq['items'][0]['start'],8)
    def test_quoted_tables_are_not_workflows(self):
        table='| Step | Task |\n|--|--|\n| 1 | Wait |\n| 2 | Deliver |'
        self.assertNotEqual(outline_reader.extract('# Example\n~~~\n'+table+'\n~~~')['reason'],'table')
        self.assertEqual(outline_reader.extract('# Example\n'+table)['reason'],'table')
    def test_generic_headings_show_document_order(self):
        seq=outline_reader.extract('# Paper\n## Audience\nReaders.\n## Purpose\nExplains X.')
        self.assertEqual(seq['mode'],'outline')
