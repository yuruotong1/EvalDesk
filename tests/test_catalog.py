import io,sys,tempfile,unittest,zipfile
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import catalog,core
class Catalog(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        for m in [patch.object(catalog,'HOME',self.root),patch.object(core,'HOME',self.root/'data')]:
            m.start();self.addCleanup(m.stop)
        for parent in ['.workbuddy','.codex']:
            d=self.root/parent/'skills/sample';d.mkdir(parents=True)
            (d/'SKILL.md').write_text('---\nname: sample\n---\n'+parent)
            (d/'readme.md').write_text('hi')
            (d/'.env').write_text('private')
            try:(d/'link.md').symlink_to(d/'.env')
            except OSError as e:
                if getattr(e,'winerror',None)!=1314:raise
    def test_separate(self):
        self.assertEqual({s['name'] for s in catalog.installed()},{'sample','wb:sample'})
        self.assertNotEqual(catalog.read_source('sample'),catalog.read_source('wb:sample'))
        for f in ['../.env','link.md','.env','/etc/passwd']:
            with self.assertRaises(ValueError):catalog.detail('sample',f)
    def test_roundtrip(self):
        data=catalog.export('wb:sample')
        self.assertEqual(set(zipfile.ZipFile(io.BytesIO(data)).namelist()),{'sample/SKILL.md','sample/readme.md'})
        key=catalog.store(data,'zip')['id']
        self.assertEqual(key,catalog.store(data,'zip')['id'])
        self.assertEqual(catalog.read_source(key),catalog.read_source('wb:sample'))
        self.assertEqual(catalog.detail(key,'readme.md')['body'],'hi')
    def test_discover_local_projects_on_rescan(self):
        with patch.object(core,'DB',self.root/'test.sqlite3'):
            core.init()
            def projects():
                return [s for s in catalog.library()['skills'] if s['name'].startswith('project:')]
            self.assertEqual(projects(),[])
            paths=[]
            for app in ['ChatGPT','Codex','Claude','WorkBuddy','CodeBuddy']:
                md=self.root/'Documents'/app/'项目 A/skills/demo/SKILL.md'
                md.parent.mkdir(parents=True)
                md.write_text('demo')
                paths.append(md)
            first=projects()
            self.assertEqual(len({s['name'] for s in first}),5)
            self.assertEqual(sorted(s['agent'] for s in first),['claude','codex','codex','workbuddy','workbuddy'])
            key=next(s['name'] for s in first if s['source'].startswith('ChatGPT'))
            paths[0].write_text('edited')
            self.assertEqual(catalog.detail(key)['body'],'edited')
            self.assertNotEqual(next(s['digest'] for s in first if s['name']==key),next(s['digest'] for s in projects() if s['name']==key))
            paths[0].unlink()
            self.assertEqual(len(projects()),4)
            with self.assertRaises(ValueError):catalog.resolve(key)

    def test_project_scan_excludes_working_copies(self):
        base=self.root/'Documents/ChatGPT/my-project'
        for sub in ['build','work','outputs','node_modules','.private','skills/nested']:
            md=base/sub/'skills/demo/SKILL.md'
            md.parent.mkdir(parents=True)
            md.write_text('demo')
        self.assertFalse(list(catalog.project_folders()))

    def test_project_and_snapshot(self):
        workspace=self.root/'Documents/Codex/date/chat'
        for parent in ['app','work/check','work/pkg/delivery/app']:
            folder=workspace/parent/'.agents/skills/demo'
            folder.mkdir(parents=True)
            (folder/'SKILL.md').write_text('demo')
        try:(workspace/'alias').symlink_to(workspace/'app',target_is_directory=True)
        except OSError as e:
            if getattr(e,'winerror',None)!=1314:raise
        projects=[s for s in catalog.installed() if s['name'].startswith('project:')]
        self.assertEqual(len(projects),2)
        self.assertEqual(len({s['name'] for s in projects}),2)
        path=core.HOME/'chatgpt-snapshots/demo'
        path.mkdir(parents=True)
        (path/'SKILL.md').write_text('# 写作')
        (path/'.source.json').write_text('{"url":"javascript:alert(1)", "keywords":"文章"}')
        item=catalog.detail('chatgpt:demo')
        self.assertEqual((item['title'],item['sourceURL']),('写作',''))
        self.assertIn('文章',item['keywords'])
        self.assertEqual(list(zipfile.ZipFile(io.BytesIO(catalog.export(item['name']))).namelist()),['demo/SKILL.md'])
    def test_library_groups(self):
        with patch.object(core,'DB',self.root/'test.sqlite3'):
            core.init()
            for parent in ['.codex','.claude']:
                d=self.root/parent/'skills/notion-one'
                d.mkdir(parents=True)
                (d/'SKILL.md').write_text('---\nname: notion-one\n---\nhello')
            state=catalog.library()
            self.assertEqual({s['agent'] for s in state['skills']},{'codex','workbuddy','claude'})
            self.assertEqual(sum(s['folder']=='auto:notion' for s in state['skills']),2)
            req=dict(action='create',revision=0,name='自选',skills=['sample','notion-one'])
            folder=catalog.library(req)['changed']
            with self.assertRaises(ValueError):catalog.library(req)
            with self.assertRaises(ValueError):catalog.library(dict(req,revision=1,name='Notion'))
            with self.assertRaises(ValueError):catalog.library(dict(req,revision=1,name='无效',skills=['missing']))
            self.assertEqual(catalog.library()['revision'],1)
            catalog.library(dict(action='edit',revision=1,id=folder,name='工作'))
            self.assertEqual(catalog.library()['folders'][folder],'工作')
            catalog.library(dict(action='move',revision=2,id=folder,skills=['wb:sample']))
            self.assertEqual(sum(s['folder']==folder for s in catalog.library()['skills']),3)
            catalog.library(dict(action='remove',revision=3,id=folder))
            self.assertEqual(sum(s['folder'].startswith('solo:') for s in catalog.library()['skills']),3)
            catalog.library(dict(action='remove',revision=4,id='auto:notion'))
            library=catalog.library()
            self.assertTrue(all(library['folders'][s['folder']]==s['title'] for s in library['skills']))
            self.assertEqual(catalog.detail('notion-one')['body'].splitlines()[-1],'hello')
    def test_official_hidden_and_personal_copies_visible(self):
        for rel in ['skills/.system/sample','plugins/cache/openai-curated-remote/notion/1/skills/notion-test',
                    'plugins/cache/openai-primary-runtime/pdf/1/skills/pdf','plugins/cache/openai-bundled/plan/1/skills/plan']:
            folder=self.root/'.codex'/rel
            folder.mkdir(parents=True)
            (folder/'SKILL.md').write_text('managed')
        with patch.object(core,'DB',self.root/'test.sqlite3'):
            core.init()
            key=catalog.store(b'---\nname: sample\n---\ncopy','md')['id']
            expected={'sample','wb:sample',key}
            self.assertEqual({s['name'] for s in catalog.installed()},expected)
            library=catalog.library()
            self.assertEqual({s['name'] for s in library['skills']},expected)
            self.assertEqual(list(library['folders'].values()),['sample'])
            self.assertEqual(catalog.read_source('system:sample')[0],'managed')
    def test_individual_folder(self):
        with patch.object(core,'DB',self.root/'test.sqlite3'):
            core.init()
            d=self.root/'.codex/skills/jianying-create'
            d.mkdir(parents=True)
            (d/'SKILL.md').write_text('hello')
            state=catalog.library()
            single=next(s['folder'] for s in state['skills'] if s['name']=='jianying-create')
            self.assertEqual(state['folders'][single],'jianying-create')
            single=catalog.library(dict(action='edit',revision=0,id=single,name='视频'))['changed']
            self.assertEqual(catalog.library()['folders'][single],'视频')
            catalog.library(dict(action='move',revision=1,id=single,skills=['sample']))
            other=next(s['folder'] for s in catalog.library()['skills'] if s['name']=='wb:sample')
            catalog.library(dict(action='move',revision=2,id=other,skills=['jianying-create']))
            self.assertEqual(catalog.library()['folders'][single],'视频')
            catalog.library(dict(action='move',revision=3,id=other,skills=['sample']))
            self.assertIn(single,catalog.library()['folders'])
            catalog.library(dict(action='remove',revision=4,id=single))
            catalog.library(dict(action='remove',revision=5,id=other))
            self.assertEqual(len(catalog.library()['folders']),2)
    def test_bad_zip(self):
        for path in ['../../test','dir/SKILL.md','/abs']:
            buffer=io.BytesIO()
            with zipfile.ZipFile(buffer,'w') as z:
                z.writestr('SKILL.md','hello')
                z.writestr(path,'x')
            with self.assertRaises(ValueError):catalog.store(buffer.getvalue(),'zip')
if __name__=='__main__':unittest.main()
