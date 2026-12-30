import tempfile,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import skill_chat as chat,core,catalog
class Chat(unittest.TestCase):
    def test_link(self):
        key='12345678-1234-1234-1234-123456789012'
        for agent,prefix in chat.PREFIX.items():
            self.assertEqual(chat.normalize(agent,prefix+key),prefix+key)
            for url in [prefix+key+'?q=hi','https://example.org/'+key,'javascript:alert(1)','https://chatgpt.com/share/'+key]:
                with self.assertRaises(ValueError):chat.normalize(agent,url)
    def test_bind(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(catalog,'HOME',Path(tmp).resolve()),patch.object(core,'HOME',Path(tmp)),patch.object(core,'DB',Path(tmp)/'test.db'),patch.object(chat.subprocess,'run') as launch:
            core.init()
            d=catalog.HOME/'.codex/skills/demo'
            d.mkdir(parents=True)
            (d/'SKILL.md').write_text('example')
            link='codex://threads/12345678-1234-1234-1234-123456789012'
            chat.action(dict(id='demo',agent='codex',action='save',url=link))
            self.assertEqual(chat.binding('demo')['url'],link)
            self.assertIsNone(chat.binding('other'))
            launch.assert_not_called()
            with self.assertRaises(ValueError):chat.action(dict(id='demo',action='open',url=link+'a'))
            with patch.object(chat.sys,'platform','darwin'):
                launch.return_value.returncode=0
                chat.action(dict(id='demo',action='open',url=link))
                self.assertEqual(launch.call_args.args[0],['/usr/bin/open',link])
            chat.action(dict(id='demo',action='clear'))
            self.assertIsNone(chat.binding('demo'))
if __name__=='__main__':unittest.main()
