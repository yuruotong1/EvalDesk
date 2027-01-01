"""Offline GitHub fixtures, release validation and safe launch decisions."""
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import tarfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request
import uuid
import zipfile

from test_canvas import Local
import core
import monitor
import installer
import releases
import updater

BASE = '2.0.0'
NEXT = '2.0.1'
PYTHON = 'Python.zip'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive(version=NEXT, extra=(), native=False):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        hashes = {}
        def file(name, data):
            hashes[name] = digest(data.encode() if isinstance(data, str) else data)
            z.writestr('EvalDesk/' + name, data)
        if native:
            file('VERSION', version)
            file('EvalDesk.exe', b'Windows')
        else:
            file('packaging/VERSION', version)
            for path in ('desk.py', 'updater.py', 'releases.py', 'installer.py', 'static/index.html', 'static/app.js',
                         'static/updates.js', 'static/canvas.js', 'static/canvas.css', 'static/style.css', 'static/mark.svg'):
                file(path, path.encode())
        file('README.md', 'notes')
        z.writestr('EvalDesk/INSTALL.json', installer.manifest(version, 'Windows-x64.zip' if native else PYTHON, hashes))
        for path, data in extra:
            z.writestr(path, data)
    return output.getvalue()


def github(package, version=NEXT, checksum=None):
    """Return the exact requests allowed in a release check. Never access the Internet."""
    assets, files = [], {}
    name = releases.filename(version, PYTHON)
    lines = ((checksum or digest(package)) + '  ' + name + '\n').encode()
    for filename, data in [(name, package), ('SHA256SUMS.txt', lines)]:
        url = releases.DOWNLOAD + 'v' + version + '/' + filename
        assets.append(dict(name=filename, size=len(data), state='uploaded', browser_download_url=url,
                           digest='sha256:' + digest(data)))
        files[url] = data
    meta = dict(tag_name='v'+version, draft=False, prerelease=False, assets=assets)
    files[releases.LATEST] = json.dumps(meta).encode()
    return files, assets


class Remote(unittest.TestCase):
    def test_stable_versions_only_and_numerical_order(self):
        self.assertGreater(releases.number('2.10.0'), releases.number('2.9.99'))
        self.assertGreater(releases.number('10.0.0'), releases.number('9.0.99'))
        for value in ('v2.0.1', '1.0', '2.001.0', '2.1.0-rc.1', '2.1.0+dev', '2.0.１',
                      '1.2.3/../../bad', '2.0.0\n', None, 201):
            with self.subTest(value=value), self.assertRaises(ValueError):
                releases.number(value)
        for item in ({'draft': True}, {'prerelease': True}, {'tag_name': 'v2.0.3-beta'}, {'tag_name':'2.0.3'}):
            data = dict(tag_name='v'+NEXT, draft=False, prerelease=False)
            data.update(item)
            with patch.object(releases, 'fetch', return_value=json.dumps(data).encode()), self.assertRaises(ValueError):
                releases.latest()

    def test_platform_mapping(self):
        with patch.object(sys, 'frozen', False, create=True):
            self.assertEqual(releases.target(), PYTHON)
        cases = [('win32', 'AMD64', 'Windows-x64.zip'), ('darwin', 'arm64', 'macOS-arm64.zip'),
                 ('darwin', 'x86_64', 'macOS-x64.zip'), ('linux', 'x86_64', 'Linux-x64.tar.gz'),
                 ('linux', 'aarch64', None), ('win32', 'x86', None)]
        for platform, arch, expected in cases:
            with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'platform', platform), \
                 patch.object(releases.platform, 'machine', return_value=arch):
                self.assertEqual(releases.target(), expected)

    def test_github_assets_and_digests(self):
        data = archive()
        files, assets = github(data)
        with patch.object(releases, 'fetch', side_effect=lambda url, limit: files[url]) as fetch:
            v, found = releases.latest()
            self.assertEqual(v, NEXT)
            self.assertEqual(releases.download(v, PYTHON, found), (data, digest(data)))
            self.assertEqual([call.args[0] for call in fetch.call_args_list],
                             [releases.LATEST, assets[1]['browser_download_url'], assets[0]['browser_download_url']])

    def test_wrong_package_or_untrusted_asset_rejected(self):
        data = archive()
        files, assets = github(data)
        bad = [[], assets[:1], assets+assets, None]
        for change in ({'browser_download_url':'https://example.org/file'}, {'state':'new'}, {'digest':None},
                       {'size':0}, {'size':True}, {'size':releases.MAX_PACKAGE+1}, {'name':'other.zip'}):
            bad.append([dict(assets[0], **change), assets[1]])
        for value in bad:
            with patch.object(releases, 'fetch', side_effect=lambda url, size, **kwargs: files[url]) as fetch:
                with self.assertRaises(ValueError):
                    releases.download(NEXT, PYTHON, value)
                self.assertTrue(all(c.args[0] == assets[1]['browser_download_url'] for c in fetch.call_args_list))

    def test_checksums_must_all_match(self):
        data = archive()
        for i in (0, 1, 2):
            files, assets = github(data, checksum='f'*64 if i == 2 else None)
            if i != 2:
                url = assets[i]['browser_download_url']
                files[url] = b'?' + files[url][1:]
            with patch.object(releases, 'fetch', side_effect=lambda url, size, **kwargs: files[url]), self.assertRaises(ValueError):
                releases.download(NEXT, PYTHON, assets)

    def test_only_https_github_asset_redirects(self):
        client = releases.AssetRedirect()
        def redirect(url, source=releases.DOWNLOAD+'v2.0.1/SHA256SUMS.txt'):
            return client.redirect_request(Request(source), None, 302, '', {}, url)
        ok = 'https://release-assets.githubusercontent.com/asset?x=1'
        self.assertEqual(redirect(ok).full_url, ok)
        with self.assertRaises(ValueError):
            redirect(ok, releases.LATEST)
        for path in ('http://release-assets.githubusercontent.com/asset', 'https://example.com/asset',
                     'https://release-assets.githubusercontent.com.example.org/asset',
                     'file:///tmp/update.zip', 'https://objects.githubusercontent.com@other.org/file'):
            with self.assertRaises(ValueError):
                redirect(path)


class Archive(Local):
    def unpack(self, data, build=PYTHON):
        folder = self.root / core.uid()
        folder.mkdir()
        return releases.unpack(data, NEXT, build, folder)

    def test_python_and_windows_extraction(self):
        p = self.unpack(archive())
        self.assertEqual(p.name, 'desk.py')
        self.assertFalse((p.parent/'other').exists())
        self.assertEqual((p.parent/'README.md').read_text(), 'notes')
        with self.assertRaises(ValueError):
            self.unpack(archive(extra=[('EvalDesk/other/desk.py', 'ignore')]))
        self.assertEqual(self.unpack(archive(native=True), 'Windows-x64.zip').name, 'EvalDesk.exe')
        with self.assertRaises(ValueError):
            self.unpack(archive(native=True), 'macOS-x64.zip')
        with self.assertRaises(ValueError):
            self.unpack(archive('2.0.3'))

    def test_paths_duplicates_links_and_limits(self):
        link = zipfile.ZipInfo('EvalDesk/link')
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for path in ('EvalDesk/../oops', 'EvalDesk/dir/../../oops', 'EvalDesk/.hidden', '/outside',
                     'EvalDesk/Desk.py', 'EvalDesk/x:y', 'EvalDesk/a\\b', 'other/desk.py', link):
            with self.subTest(path=str(path)), self.assertRaises(ValueError):
                self.unpack(archive(extra=[(path, 'blocked')]))
        self.assertFalse((self.root/'oops').exists())
        with patch.object(releases, 'MAX_CONTENTS', 50), self.assertRaises(ValueError):
            self.unpack(archive())
        with self.assertRaises(zipfile.BadZipFile):
            self.unpack(archive()[:100])

    def test_linux_tar_permissions_and_links(self):
        def linux(link=False):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode='w:gz') as t:
                hashes = {'VERSION':digest(NEXT.encode()), 'EvalDesk':digest(b'linux')}
                manifest = installer.manifest(NEXT, 'Linux-x64.tar.gz', hashes)
                for name, data in [('VERSION', NEXT.encode()), ('EvalDesk', b'linux'), ('INSTALL.json', manifest)]:
                    item = tarfile.TarInfo('EvalDesk/'+name)
                    item.size = len(data)
                    t.addfile(item, io.BytesIO(data))
                if link:
                    item = tarfile.TarInfo('EvalDesk/link')
                    item.type = tarfile.SYMTYPE
                    item.linkname = 'EvalDesk'
                    t.addfile(item)
            return buf.getvalue()
        entry = self.unpack(linux(), 'Linux-x64.tar.gz')
        self.assertEqual(entry.read_bytes(), b'linux')
        if os.name != 'nt':
            self.assertEqual(stat.S_IMODE(entry.stat().st_mode), 0o700)
        with self.assertRaises(ValueError):
            self.unpack(linux(True), 'Linux-x64.tar.gz')


class UpdateService(Local):
    def setUp(self):
        super().setUp()
        self.store = updater.Store(core.HOME, PYTHON)
        self.base = patch.object(updater, 'VERSION', BASE)
        self.base.start()
        self.addCleanup(self.base.stop)
        self.updates = self.controller()
        self.tab = str(uuid.uuid4())
        self.other = str(uuid.uuid4())

    def controller(self):
        return updater.Updates(self.store, 'release')

    def offer(self, version=NEXT, package=None, manual=False):
        files, _ = github(package or archive(version), version)
        with patch.object(releases, 'fetch', side_effect=lambda url, size, **kwargs: files[url]) as fetch:
            self.updates.check_release(manual)
            return fetch.call_count

    def activity(self, tab, busy=True, action='activity', version=NEXT):
        return self.updates.command(dict(action=action, version=version, tab=tab, busy=busy))

    def test_modes_and_recovery_switch(self):
        (self.root/'.git').mkdir()
        with patch.object(core, 'BASE', self.root), patch.dict(os.environ, EVALDESK_NO_UPDATE='0'), \
             patch.object(sys, 'argv', ['desk.py']) as argv:
            self.assertEqual(updater.mode(), 'checkout')
            argv.append('--auto-update')
            self.assertEqual(updater.mode(), 'release')
            with patch.dict(os.environ, EVALDESK_NO_UPDATE='1'):
                self.assertEqual(updater.mode(), 'offline')
            argv.append('--no-update')
            self.assertEqual(updater.mode(), 'offline')
            with patch.object(updater.Store, 'read', side_effect=AssertionError):
                self.assertEqual(updater.launch(lambda updates, auto: updates.channel, '', False), 'offline')

    def test_default_auto_and_persistent_opt_out(self):
        self.assertTrue(self.updates.automatic)
        for args in ({'action':'automatic','enabled':'false'}, {'action':'check','url':'https://example.org'},
                     {'action':'install'}, {'action':'activity','tab':'x','busy':False}):
            with self.assertRaises(ValueError):
                self.updates.command(args)
        self.updates.command(dict(action='automatic', enabled=False))
        self.assertFalse(self.controller().automatic)
        self.assertEqual(self.offer(), 1)
        self.assertIsNone(self.updates.pending)
        self.assertEqual(self.offer(manual=True), 3)
        self.assertEqual(self.updates.pending, NEXT)
        self.assertFalse(self.controller().automatic)
        self.updates.command(dict(action='automatic', enabled=True))
        self.assertTrue(self.controller().automatic)

    def test_equal_and_older_never_download(self):
        for version in ['1.11.0', BASE, '0.0.1']:
            self.assertEqual(self.offer(version), 1)
            self.assertIsNone(self.updates.pending)
            self.assertEqual(self.updates.phase, 'current')
            self.assertIsNotNone(self.updates.checked)
            self.assertGreater(self.updates.due-time.monotonic(), 5*3600)
        self.assertEqual(self.store.read()['packages'], [])

    def test_network_and_content_failures_do_not_replace_install(self):
        for error in (TimeoutError(), OSError(), ValueError('Cannot verify release')):
            with patch.object(releases, 'latest', side_effect=error):
                self.updates.check_release()
            self.assertEqual(self.updates.phase, 'error')
            self.assertGreater(self.updates.due-time.monotonic(), 14*60)
        self.offer(package=b'incomplete')
        self.assertIsNone(self.updates.pending)
        self.assertFalse(self.store.package(NEXT).exists())
        with patch.object(core, 'atomic', side_effect=OSError('disk full')):
            self.offer()
        self.assertEqual(self.updates.phase, 'error')
        self.assertEqual(self.store.read()['packages'], [])
        self.offer()
        self.assertEqual(self.updates.phase, 'ready')
        self.assertEqual(self.updates.error, '')

    def test_settings_and_cache_safety(self):
        self.offer()
        record = self.store.read()['packages'][0]
        self.store.package(NEXT).write_bytes(b'modified')
        with self.assertRaises(ValueError):
            self.store.open_package(record, self.root)
        for data in [b'bad', b'{}', b'{"automatic":true,"packages":[{"version":"other"}]}', b'x'*8193]:
            self.store.path.write_bytes(data)
            self.assertEqual(self.controller().channel, 'unavailable')
        if os.name != 'nt':
            self.store.path.unlink()
            self.store.path.symlink_to(self.root/'outside')
            self.assertEqual(self.controller().channel, 'unavailable')
            self.assertFalse((self.root/'outside').exists())

    def test_safe_restart_waits_for_other_tabs_writes_and_live_runs(self):
        self.activity(self.other)
        self.offer()
        def restart():
            return self.activity(self.tab, False, 'restart')
        with self.assertRaises(ValueError):
            restart()
        self.activity(self.other, False)
        with self.assertRaises(ValueError):
            self.activity(self.tab, True, 'restart')
        with self.assertRaises(ValueError):
            self.activity(self.tab, False, 'restart', '3.2.1')
        with self.updates.writing(), self.assertRaises(ValueError):
            restart()
        scope = 'b'*64
        run = monitor.command(dict(cmd='start', scope=scope, labels=['test']))
        with self.assertRaises(ValueError):
            restart()
        monitor.command(dict(cmd='stop', scope=scope, id=run['id']))
        self.updates.busy_tabs[self.other] = time.monotonic()-181
        self.assertEqual(restart()['phase'], 'restarting')
        with self.assertRaises(ValueError), self.updates.writing():
            self.fail('write during restart')
        stop = Mock()
        self.updates.run(stop)
        stop.assert_called_once()

    def test_background_stages_silently_and_waits_for_restart_confirmation(self):
        files, _ = github(archive())
        stop = Mock()
        with patch.object(releases, 'fetch', side_effect=lambda url, size, **kwargs: files[url]) as fetch:
            worker = threading.Thread(target=self.updates.run, args=(stop,), daemon=True)
            worker.start()
            self.addCleanup(self.updates.close)
            end = time.monotonic()+4
            while self.updates.status()['phase'] != 'ready' and time.monotonic() < end:
                time.sleep(.01)
            self.assertEqual(fetch.call_count, 3)
            self.assertTrue(self.store.package(NEXT).is_file())
            self.assertEqual(self.updates.status()['phase'], 'ready')
            self.assertTrue(worker.is_alive())
            stop.assert_not_called()
            self.activity(self.tab, False, 'restart')
            worker.join(timeout=4)
            self.assertFalse(worker.is_alive())
        stop.assert_called_once()
        self.assertEqual(self.updates.status()['phase'], 'restarting')

    def test_manual_check_deduplicates_and_disable_during_download(self):
        self.updates.command(dict(action='check'))
        self.assertTrue(self.updates.manual)
        self.updates.manual = False
        self.updates.command(dict(action='check'))
        self.assertFalse(self.updates.manual)
        def cancel(*args):
            self.updates.command(dict(action='automatic', enabled=False))
            return b'', ''
        with patch.object(releases, 'download', side_effect=cancel):
            self.offer()
        self.assertFalse(self.store.package(NEXT).exists())
        self.assertIsNone(self.updates.pending)

    def test_ready_restart_does_not_wait_on_a_new_github_request(self):
        self.offer()
        stalled, release, stopped = threading.Event(), threading.Event(), threading.Event()
        def network():
            stalled.set()
            release.wait(8)
            raise TimeoutError()
        self.updates.due = 0
        with patch.object(releases, 'latest', side_effect=network):
            worker = threading.Thread(target=self.updates.run, args=(stopped.set,), daemon=True)
            worker.start()
            try:
                self.assertTrue(stalled.wait(3))
                self.assertEqual(self.updates.status()['phase'], 'ready')
                self.activity(self.tab, False, 'restart')
                self.assertTrue(stopped.wait(3))
            finally:
                self.updates.close()
                release.set()
                worker.join(timeout=3)

    def test_failed_boot_rolls_back_and_quarantines_until_retry(self):
        self.offer()
        serve = Mock(return_value=0)
        with patch.object(updater, 'mode', return_value='release'), \
             patch.object(updater, 'responding', return_value={}), \
             patch.object(updater, 'run_package', side_effect=RuntimeError) as start:
            self.assertEqual(updater.launch(serve, 'http://127.0.0.1:30001', False), 0)
        start.assert_called_once()
        serve.assert_called_once()
        self.updates = serve.call_args.args[0]
        self.assertEqual(self.updates.failed, NEXT)
        self.assertEqual(self.store.read()['packages'], [])
        self.assertEqual(self.offer(), 1)
        self.assertIsNone(self.updates.pending)
        self.assertEqual(self.offer(manual=True), 3)
        self.assertIsNone(self.controller().failed)

    def test_successive_upgrades_keep_one_good_fallback(self):
        self.offer()
        for installed, version in [(NEXT, '2.0.2'), ('2.0.2', '2.0.3')]:
            with patch.object(updater, 'VERSION', installed):
                self.updates = self.controller()
                self.offer(version)
        self.assertFalse(self.store.package(NEXT).exists())
        self.assertEqual([r['version'] for r in self.store.read()['packages']], ['2.0.3', '2.0.2'])
        with patch.object(updater, 'mode', return_value='release'), \
             patch.object(updater, 'responding', return_value={}), \
             patch.object(updater, 'run_package', side_effect=[RuntimeError, 0]) as start:
            self.assertEqual(updater.launch(Mock(side_effect=AssertionError), 'http://127.0.0.1:30001', False), 0)
        self.assertEqual([c.args[1]['version'] for c in start.call_args_list], ['2.0.3', '2.0.2'])
        self.assertEqual(self.store.read()['failed'], '2.0.3')

    def test_skip_intermediate_versions_and_keep_the_newest_verified_download(self):
        with patch.object(updater, 'VERSION', '1.0.0'):
            self.assertEqual(self.offer('4.0.0'), 3)
            self.assertEqual(self.updates.status()['pending'], '4.0.0')
            self.assertEqual(self.offer('3.0.0'), 1)
            self.assertEqual(self.offer('4.0.0'), 1)
            self.assertFalse(self.store.package('2.0.0').exists())
            self.assertFalse(self.store.package('3.0.0').exists())
            self.assertEqual(self.offer('5.0.0', b'bad'), 3)
            self.assertEqual(self.updates.status()['pending'], '4.0.0')
            self.assertEqual(self.offer('5.0.0'), 3)
            self.assertEqual(self.updates.status()['pending'], '5.0.0')
            self.assertFalse(self.store.package('4.0.0').exists())
            with self.assertRaises(ValueError):
                self.activity(self.tab, False, 'restart', '4.0.0')

    def test_invisible_check_download_and_retry(self):
        original = self.updates.status()
        def interrupted(*args):
            self.assertEqual(self.updates.phase, 'downloading')
            self.assertEqual(self.updates.status(), original)
            raise TimeoutError()
        self.updates.command(dict(action='check'))
        self.assertEqual(self.updates.status(), original)
        with patch.object(releases, 'download', side_effect=interrupted):
            self.offer()
        self.assertEqual(self.updates.phase, 'error')
        self.assertEqual(self.updates.status(), original)
        self.offer()
        self.assertEqual(self.updates.status()['phase'], 'ready')


class Response(io.BytesIO):
    def __init__(self, data, status=200, content_range=None):
        super().__init__(data)
        self.status = status
        self.headers = {'Content-Range':content_range}


class InterruptedDownload(Local):
    def test_resume_from_disk_with_a_fresh_url(self):
        data = archive()
        files, assets = github(data)
        package, sums = [asset['browser_download_url'] for asset in assets]
        n = len(data)//3
        part = self.root/(digest(data)+'.part')
        responses = [Response(files[sums]), Response(data[:n]), Response(files[sums]),
                     Response(data[n:], 206, f'bytes {n}-{len(data)-1}/{len(data)}')]
        with patch.object(releases, 'open_remote', side_effect=responses) as open_remote:
            with self.assertRaises(OSError):
                releases.download(NEXT, PYTHON, assets, self.root)
            self.assertEqual(part.read_bytes(), data[:n])
            self.assertEqual(releases.download(NEXT, PYTHON, assets, self.root), (data, digest(data)))
            self.assertEqual(open_remote.call_args.args, (package, n))
            self.assertFalse(part.exists())

    def test_server_ignores_range_or_sends_unrelated_data(self):
        data = b'abcdef'
        part = self.root/'cache.part'
        part.write_bytes(b'abc')
        with patch.object(releases, 'open_remote', return_value=Response(data[2:],206,'bytes 2-5/6')):
            with self.assertRaises(ValueError):
                releases.resume('url', len(data), part)
        self.assertEqual(part.read_bytes(), b'abc')
        with patch.object(releases, 'open_remote', return_value=Response(data)):
            self.assertEqual(releases.resume('url',len(data),part),data)

    def test_corrupt_completed_part_rejected_and_removed(self):
        data = archive()
        files, assets = github(data)
        part = self.root/(digest(data)+'.part')
        part.write_bytes(b'x'*len(data))
        with patch.object(releases, 'open_remote', return_value=Response(files[assets[1]['browser_download_url']])):
            with self.assertRaises(ValueError):
                releases.download(NEXT, PYTHON, assets, self.root)
        self.assertFalse(part.exists())

    @unittest.skipIf(os.name == 'nt', 'symlink privileges vary')
    def test_partial_download_never_follows_a_link(self):
        outside = self.root/'user-file'
        outside.write_bytes(b'keep')
        part = self.root/'partial.part'
        part.symlink_to(outside)
        with self.assertRaises(ValueError):
            releases.resume('url',10,part)
        self.assertEqual(outside.read_bytes(), b'keep')


class InPlaceInstall(Local):
    def setUp(self):
        super().setUp()
        self.app, self.stage = self.root/'app', self.root/'stage'
        self.app.mkdir()
        self.stage.mkdir()
        releases.unpack(archive('1.0.0'), '1.0.0', PYTHON, self.app)
        releases.unpack(archive('4.0.0'), '4.0.0', PYTHON, self.stage)
        self.note = self.app/'my-notes.txt'
        self.note.write_text('user file')
        self.change(self.stage, 'desk.py', b'new app')
        self.change(self.stage, 'static/app.js', b'new interface')

    def change(self, root, name, data):
        (root/name).write_bytes(data)
        version, files = installer.read(root, PYTHON)
        files[name] = digest(data)
        (root/installer.MANIFEST).write_bytes(installer.manifest(version, PYTHON, files))

    def install(self):
        return installer.apply(self.app, self.stage, '4.0.0', PYTHON)

    def test_direct_upgrade_replaces_files_but_keeps_unmanaged_data(self):
        self.assertTrue(self.install())
        self.assertEqual((self.app/'desk.py').read_bytes(),b'new app')
        self.assertEqual((self.app/'packaging/VERSION').read_text(),'4.0.0')
        self.assertEqual((self.app/'static/app.js').read_bytes(),b'new interface')
        self.assertEqual(self.note.read_text(), 'user file')
        self.assertEqual(installer.read(self.app,PYTHON)[0], '4.0.0')
        self.assertFalse(self.install())
        self.assertFalse(any(p.name.startswith('.evaldesk-') for p in self.app.iterdir()))

    def test_disk_failure_undoes_an_incomplete_replacement(self):
        before = {p:p.read_bytes() for p in self.app.rglob('*') if p.is_file()}
        original = installer.replace
        def partial(source, dest, old):
            if dest.name == 'app.js':
                self.assertEqual((self.app/'desk.py').read_bytes(), b'new app')
                raise PermissionError('busy')
            return original(source, dest, old)
        with patch.object(installer, 'replace', side_effect=partial), self.assertRaises(PermissionError):
            self.install()
        self.assertEqual(before, {p:p.read_bytes() for p in self.app.rglob('*') if p.is_file()})

    def test_edited_files_checkouts_and_unmanaged_folders_are_preserved(self):
        (self.app/'desk.py').write_text('local change')
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual((self.app/'desk.py').read_text(), 'local change')
        (self.app/'.git').mkdir()
        self.assertFalse(self.install())
        self.assertFalse(installer.apply(self.root, self.stage, '4.0.0', PYTHON))
        self.assertEqual(installer.read(self.app,PYTHON)[0], '1.0.0')

    def test_windows_locked_executable_can_be_renamed_and_cleaned_later(self):
        old, new = self.app/'EvalDesk.exe', self.stage/'EvalDesk.exe'
        old.write_bytes(b'old')
        new.write_bytes(b'new')
        replace = os.replace
        def locked(source, dest):
            if dest==old and dest.exists():
                raise PermissionError('locked')
            return replace(source, dest)
        with patch.object(installer.os, 'replace', side_effect=locked):
            installer.replace(new, old, digest(b'old'))
        self.assertEqual(old.read_bytes(),b'new')
        self.assertEqual(len(list(self.app.glob('.evaldesk-*.old'))),1)
        with patch.object(sys, 'platform', 'win32'), patch.object(sys, 'frozen', True, create=True):
            installer.cleanup_windows(self.app)
        self.assertFalse(list(self.app.glob('.evaldesk-*.old')))


class PythonWorker(Local):
    def test_verified_process_starts_offline_and_replaces_an_older_installation(self):
        # The actual worker checks the cache and serves HTTP on a private ephemeral port.
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        origin = f'http://127.0.0.1:{port}'
        output = io.BytesIO()
        files = {}
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
            for name in ('core.py', 'desk.py', 'updater.py', 'releases.py', 'installer.py', 'catalog.py',
                         'phone.py', 'web.py', 'static/phone.html', 'static/phone.js', 'static/phone.css',
                         'dispatch.py', 'canvas_store.py', 'skill_chat.py', 'skill_sync.py', 'monitor.py',
                         'outline_reader.py', 'static/index.html', 'static/updates.js', 'static/app.js',
                         'static/canvas.css', 'static/canvas.js', 'static/style.css', 'static/mark.svg',
                         'packaging/VERSION'):
                data = b'4.0.0' if name=='packaging/VERSION' else (core.BASE/name).read_bytes()
                z.writestr('EvalDesk/'+name, data)
                files[name] = digest(data)
            z.writestr('EvalDesk/INSTALL.json', installer.manifest('4.0.0', PYTHON, files))
        package = output.getvalue()
        store = updater.Store(core.HOME, PYTHON)
        store.write({'automatic':False, 'packages':[]})
        app = self.root/'old'
        app.mkdir()
        releases.unpack(archive('1.0.0'), '1.0.0', PYTHON, app)
        with patch.object(updater, 'VERSION', '1.0.0'):
            store.stage('4.0.0', package, digest(package))
        record = store.read()['packages'][0]
        popen, children = subprocess.Popen, []
        def start(*args, **kwargs):
            children.append(popen(*args, **kwargs))
            return children[-1]
        def opened(url):
            self.assertEqual(url, origin)
            status = updater.responding(url, '/api/updates')
            self.assertEqual(status['version'],'4.0.0')
            self.assertFalse(status['automatic'])
            self.assertTrue(status['boot'])
            self.assertEqual((app/'packaging/VERSION').read_text(), '4.0.0')
            self.assertEqual((app/'desk.py').read_bytes(), (core.BASE/'desk.py').read_bytes())
            children[0].terminate()
        with patch.dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root),
                        EVALDESK_HOME=str(core.HOME), EVALDESK_PORT=str(port)), \
             patch.object(subprocess, 'Popen', side_effect=start), \
             patch.object(installer, 'installation', return_value=app), \
             patch.object(updater.webbrowser, 'open', side_effect=opened) as browser:
            updater.run_package(store, record, origin, True)
        browser.assert_called_once_with(origin)
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())
