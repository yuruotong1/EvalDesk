"""Distribution exercises use isolated data and agent homes."""
import sys
from pathlib import Path
from unittest.mock import patch

from test_canvas import Local, SAMPLE, POS
import canvas_store as store
import catalog
import core


class Sync(Local):
    def setUp(self):
        super().setUp()
        self.item = store.save(dict(body=SAMPLE, positions=POS))
        self.codex = self.root / '.codex/skills/local-test/SKILL.md'
        self.claude = self.root / '.claude/skills/local-test/SKILL.md'

    def sync(self, targets=None, previous=(), item=None, **options):
        entry = item or self.item
        rows = store.sync(dict(id=entry['id'], digest=entry['digest'],
                               action='status' if targets is None else 'apply',
                               targets=targets, previous=list(previous), **options))
        return {r['id']: r for r in rows}

    def test_opt_in_multiple_targets_restart_manual_retry_and_stop(self):
        self.assertEqual(self.item['sync'], [])
        agents = ['codex', 'claude', 'workbuddy', 'codebuddy', 'shared']
        self.assertEqual(list(self.sync()), agents)
        self.assertFalse(self.codex.parent.exists())
        rows = self.sync(agents)
        for agent, folder in zip(agents, ['.codex', '.claude', '.workbuddy', '.codebuddy', '.agents']):
            path = self.root / folder / 'skills/local-test'
            self.assertEqual(rows[agent]['state'], 'synced')
            self.assertEqual(list(path.iterdir()), [path/'SKILL.md'])
            self.assertEqual((path/'SKILL.md').read_bytes(), SAMPLE.encode())
        sources = [s['syncSource'] for s in catalog.library()['skills'] if 'syncSource' in s]
        self.assertEqual(sources, [self.item['id']] * len(agents))

        core.init()
        self.codex.unlink()
        self.assertEqual(self.sync()['codex']['state'], 'pending')
        self.sync(['codex'], agents)
        self.assertEqual(self.codex.read_bytes(), SAMPLE.encode())
        self.item = store.save(dict(self.item, body=SAMPLE.replace('Read', '阅读')))
        self.assertIn('阅读', self.codex.read_text(encoding='utf-8'))
        self.assertEqual(self.claude.read_bytes(), SAMPLE.encode())
        self.sync([], ['codex'])
        store.save(dict(self.item, body=SAMPLE))
        self.assertIn('阅读', self.codex.read_text(encoding='utf-8'))

    def test_existing_file_requires_explicit_current_confirmation_and_backup(self):
        self.codex.parent.mkdir(parents=True)
        self.codex.write_bytes(b'old')
        script = self.codex.parent/'helper.py'
        script.write_bytes(b'pass')
        check = self.sync(['codex'])['codex']
        self.assertEqual(check['state'], 'conflict')
        self.assertFalse(check['enabled'])
        self.assertEqual(self.codex.read_bytes(), b'old')
        self.codex.write_bytes(b'newer')
        check = self.sync(['codex'], replace={'codex':check['localDigest']})['codex']
        self.assertEqual(check['state'], 'conflict')
        self.assertFalse((core.HOME/'skill-backups').exists())
        result = self.sync(['codex'], replace={'codex':check['localDigest']})['codex']
        self.assertEqual(Path(result['backup']).read_bytes(), b'newer')
        self.assertEqual(self.codex.read_bytes(), SAMPLE.encode())
        self.assertEqual(script.read_bytes(), b'pass')

    def test_conflicts_are_isolated_and_save_never_uses_caller_overrides(self):
        self.sync(['codex', 'claude'])
        self.codex.write_bytes(b'local changes')
        latest = SAMPLE.replace('Explain', 'Write')
        item = store.save(dict(self.item, body=latest, targets=['shared'],
                               replace={'codex':catalog.digest(b'local changes')}))
        self.assertEqual([r['state'] for r in item['sync']], ['conflict', 'synced'])
        self.assertEqual(self.claude.read_bytes(), latest.encode())
        self.assertEqual(self.codex.read_bytes(), b'local changes')
        self.assertEqual(catalog.detail(item['id'])['body'], latest)
        self.assertFalse((self.root/'.agents').exists())
        self.assertEqual(store.sync_status(item['id']), item['sync'])
        with self.assertRaisesRegex(ValueError, 'latest version'):
            self.sync(['codex'], ['codex', 'claude'])

    def test_matching_file_layout_change_duplicate_source_and_archive(self):
        self.codex.parent.mkdir(parents=True)
        self.codex.write_bytes(SAMPLE.encode())
        self.assertEqual(self.sync()['codex']['state'], 'identical')
        with patch('core.atomic', side_effect=AssertionError('Unnecessary write')):
            self.sync(['codex'])
            self.item = store.save(dict(self.item, body=SAMPLE, positions=POS[::-1]))
        copy = store.save(dict(body=SAMPLE))
        self.assertEqual(copy['sync'], [])
        self.assertEqual(self.sync(['codex'], item=copy)['codex']['state'], 'blocked')
        with self.assertRaisesRegex(ValueError, 'Stop syncing'):
            store.save(dict(self.item, body=SAMPLE.replace('local-test', 'new-id')))
        self.assertFalse((self.codex.parent.parent/'new-id').exists())
        store.archive(self.item)
        self.assertEqual(self.codex.read_bytes(), SAMPLE.encode())
        self.assertEqual(self.sync(['codex'], item=copy)['codex']['state'], 'synced')

    def test_invalid_requests_and_stale_settings(self):
        for targets in (['../../dest'], ['system'], ['codex','codex'], [[]], 'codex'):
            with self.assertRaises(ValueError):
                self.sync(targets)
        for name in ('../file', '.system', r'bad\name', 'con', 'a'*65, 'bad--id'):
            item = store.save(dict(body=SAMPLE.replace('local-test', name)))
            with self.assertRaisesRegex(ValueError, 'valid skill ID'):
                self.sync(['codex'], item=item)
        self.assertFalse(self.codex.parent.exists())
        self.sync(['codex'])
        with self.assertRaisesRegex(ValueError, 'settings changed'):
            self.sync(['claude'])
        self.assertFalse(self.claude.exists())

    def test_changed_id_on_disk_can_disconnect_without_redirecting_writes(self):
        self.sync(['codex'])
        source = store.folder_for(self.item['id'])/'SKILL.md'
        source.write_bytes(SAMPLE.replace('local-test', 'changed').encode())
        self.item['digest'] = catalog.digest(source.read_bytes())
        self.assertEqual(store.sync_status(self.item['id'])[0]['state'], 'error')
        self.assertEqual(self.sync(['codex'], ['codex'])['codex']['state'], 'error')
        self.assertFalse((self.codex.parent.parent/'changed').exists())
        self.sync([], ['codex'])
        self.assertEqual(store.sync_status(self.item['id']), [])
        self.assertEqual(self.codex.read_bytes(), SAMPLE.encode())

    def test_an_edit_during_publication_is_preserved(self):
        self.sync(['codex'])
        publish = core.atomic

        def change_before_write(path, data, **options):
            path.write_bytes(b'just edited')
            publish(path, data, **options)

        with patch('core.atomic', side_effect=change_before_write):
            saved = store.save(dict(self.item, body=SAMPLE+'More.'))
        self.assertEqual(saved['sync'][0]['state'], 'error')
        self.assertEqual(self.codex.read_bytes(), b'just edited')
        self.assertEqual(list(self.codex.parent.iterdir()), [self.codex])

    def test_symlinks_and_write_errors(self):
        if sys.platform == 'win32':
            self.skipTest('Symlinks require a privilege on Windows.')
        outside = self.root/'unrelated'
        outside.mkdir()
        (self.root/'.codex').symlink_to(outside, target_is_directory=True)
        self.assertEqual(self.sync(['codex'])['codex']['state'], 'error')
        self.assertFalse(list(outside.iterdir()))
        (self.root/'.codex').unlink()
        self.sync(['codex', 'claude'])
        self.codex.unlink()
        self.codex.symlink_to(outside/'missing')
        with patch('core.atomic', side_effect=PermissionError):
            result = store.save(dict(self.item, body=SAMPLE+'more'))
        self.assertEqual([r['state'] for r in result['sync']], ['error', 'error'])
        self.assertFalse(list(outside.iterdir()))
        self.assertTrue(self.codex.is_symlink())
        self.assertEqual(self.claude.read_bytes(), SAMPLE.encode())
        self.assertEqual(catalog.detail(self.item['id'])['body'], SAMPLE+'more')
