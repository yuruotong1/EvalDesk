"""Background release checks and a side-by-side launcher for EvalDesk."""
import hashlib
import http.client
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import core
import installer
import monitor
import releases
from core import check

VERSION = (core.BASE / 'packaging/VERSION').read_text('ascii').strip()
releases.number(VERSION)
CHECK_INTERVAL = 6 * 3600
RETRY_INTERVAL = 15 * 60
RESTART = 42
WORKER = '--evaldesk-worker'
BOOT = os.environ.pop('EVALDESK_UPDATE_BOOT', '')


def mode():
    if '--no-update' in sys.argv or os.environ.get('EVALDESK_NO_UPDATE') == '1':
        return 'offline'
    if not getattr(sys, 'frozen', False) and (core.BASE / '.git').exists() and '--auto-update' not in sys.argv:
        return 'checkout'
    return 'release' if releases.target() else 'unsupported'


class Store:
    """Keep only verified packages, separate from the launcher and user skills."""
    def __init__(self, home, build):
        check(build in releases.TARGETS, 'Unsupported update platform.')
        self.build = build
        self.root = home.resolve() / 'updates' / build.split('.')[0]
        self.path = self.root / 'state.json'

    def prepare(self):
        check(self.root.resolve() == self.root and not self.path.is_symlink(), 'Unsafe update folder.')
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)

    def read(self):
        self.prepare()
        if not self.path.exists():
            return {'automatic': True, 'packages': []}
        check(self.path.is_file() and self.path.stat().st_size <= 8192, 'Invalid update settings.')
        state = json.loads(self.path.read_bytes())
        check(isinstance(state, dict) and type(state.get('automatic')) is bool and
              isinstance(state.get('packages'), list) and len(state['packages']) <= 2, 'Invalid update settings.')
        for p in state['packages']:
            check(isinstance(p, dict) and isinstance(p.get('sha256'), str)
                  and re.fullmatch('[a-f0-9]{64}', p['sha256']), 'Invalid update checksum.')
            releases.number(p.get('version'))
        if len(state['packages']) == 2:
            current, fallback = state['packages']
            check(releases.number(current['version']) > releases.number(fallback['version']),
                  'Invalid update order.')
        if state.get('failed'):
            releases.number(state['failed'])
        return state

    def write(self, state):
        self.prepare()
        core.atomic(self.path, core.js(state).encode())

    def package(self, version):
        return self.root / releases.filename(version, self.build)

    def stage(self, version, data, digest):
        check(releases.number(version) > releases.number(VERSION), 'Updates must be newer than this build.')
        check(hashlib.sha256(data).hexdigest() == digest, 'Invalid update checksum.')
        self.prepare()
        with tempfile.TemporaryDirectory(dir=self.root) as staging:
            releases.unpack(data, version, self.build, Path(staging))
        state = self.read()
        old = state['packages']
        record = {'version': version, 'sha256': digest}
        if old:
            newest = old[0]
            check(releases.number(version) > releases.number(newest['version']) or record == newest,
                  'A different update is already installed. Restart to use it.')
        # An interrupted install can leave an unreferenced archive, never a half-written app.
        core.atomic(self.package(version), data)
        state['packages'] = [record] + [p for p in old if p['version'] == VERSION]
        state.pop('failed', None)
        self.write(state)
        for p in old:
            if p['version'] not in (VERSION, version):
                self.discard(p['version'])

    def discard(self, version):
        try:
            self.package(version).unlink(missing_ok=True)
        except OSError:
            pass  # A locked archive need not delay a verified update.

    def open_package(self, record, folder):
        path = self.package(record['version'])
        check(path.is_file() and not path.is_symlink() and path.stat().st_size <= releases.MAX_PACKAGE,
              'Cached update unavailable.')
        data = path.read_bytes()
        check(hashlib.sha256(data).hexdigest() == record['sha256'], 'Cached update checksum changed.')
        return releases.unpack(data, record['version'], self.build, folder)

    def rollback(self, version):
        state = self.read()
        if not any(p['version'] == version for p in state['packages']):
            return
        state['failed'] = max(version, state.get('failed') or version, key=releases.number)
        state['packages'] = [p for p in state['packages'] if p['version'] != version]
        self.write(state)
        self.discard(version)


def has_runs():
    with core.connect() as db:
        return bool(db.execute('SELECT 1 FROM flow_runs WHERE closed=0 AND created>? LIMIT 1',
                               (monitor.now()-monitor.MAX_AGE,)).fetchone())


class Updates:
    def __init__(self, store=None, channel=None):
        self.channel = channel or mode()
        self.store = store
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.closed = False
        self.restart = False
        self.writes = 0
        self.busy_tabs = {}
        self.checked = None
        self.automatic = False
        self.pending = None
        self.failed = None
        self.error = ''
        self.phase = 'idle'
        self.manual = False
        self.checking = False
        self.due = 0
        if self.channel == 'release':
            try:
                self.store = store or Store(core.HOME, releases.target())
                state = self.store.read()
                self.automatic = state['automatic']
                if state.get('failed') and releases.number(state['failed']) > releases.number(VERSION):
                    self.failed = state['failed']
            except (ValueError, OSError, RuntimeError):
                self.channel = 'unavailable'
                self.error = 'Cannot read the local update folder. The current version still works.'

    def status(self):
        with self.lock:
            # Never advertise a version until it is verified and available offline.
            phase = 'restarting' if self.restart else 'ready' if self.pending else 'idle'
            return dict(version=VERSION, channel=self.channel, automatic=self.automatic,
                        phase=phase, pending=self.pending, failed=self.failed, boot=BOOT)

    @contextmanager
    def writing(self):
        """Finish a save, sync or run start before allowing an update to stop the service."""
        with self.lock:
            check(not self.restart, 'EvalDesk is restarting. Try again in a moment.')
            self.writes += 1
        try:
            yield
        finally:
            with self.lock:
                self.writes -= 1

    def expire_tabs(self):
        now = time.monotonic()
        self.busy_tabs = {tab:t for tab,t in self.busy_tabs.items() if now-t < 180}

    def can_switch(self, except_tab=None):
        self.expire_tabs()
        try:
            return not self.writes and not any(t != except_tab for t in self.busy_tabs) and not has_runs()
        except sqlite3.Error:
            return False  # Defer if an active run cannot be ruled out.

    def command(self, data):
        with self.lock:
            check(self.channel == 'release', 'Updating is disabled in this build.')
            check(not self.restart, 'EvalDesk is restarting.')
            action = data.get('action')
            if action == 'check':
                check(set(data) == {'action'}, 'Invalid update request.')
                if self.phase not in ('checking','downloading'):
                    self.manual = True
                    self.phase = 'checking'
                    self.wake.set()
            elif action == 'automatic':
                enabled = data.get('enabled')
                check(set(data) == {'action', 'enabled'} and type(enabled) is bool, 'Choose whether to update automatically.')
                state = self.store.read()
                state['automatic'] = enabled
                self.store.write(state)
                self.automatic = enabled
                if enabled:
                    self.due = 0
                self.wake.set()
            elif action in ('activity', 'restart'):
                tab, busy = data.get('tab'), data.get('busy')
                check(isinstance(tab, str) and re.fullmatch('[a-f0-9-]{36}', tab) and type(busy) is bool,
                      'Invalid editor state.')
                if action == 'restart':
                    check(self.pending and data.get('version') == self.pending, 'No matching update is ready.')
                    check(not busy and self.can_switch(except_tab=tab),
                          'Finish live runs and save edits in all tabs before restarting.')
                    self.restart = True
                    self.phase = 'restarting'
                    self.wake.set()
                elif busy:
                    self.expire_tabs()
                    self.busy_tabs[tab] = time.monotonic()
                else:
                    self.busy_tabs.pop(tab, None)
            else:
                raise ValueError('Unknown update action.')
            return self.status()

    def check_release(self, manual=False):
        with self.lock:
            self.phase, self.error = 'checking', ''
        try:
            version, assets = releases.latest()
            with self.lock:
                self.checked = int(time.time())
                self.due = time.monotonic() + CHECK_INTERVAL
                self.phase = 'ready' if self.pending else 'current'
                if self.closed or self.restart or releases.number(version) <= releases.number(self.pending or VERSION):
                    return
                if not manual and (version == self.failed or not self.automatic):
                    return
                self.phase = 'downloading'
            data, digest = releases.download(version, self.store.build, assets, self.store.root)
            with self.lock:
                if self.closed or self.restart or (not manual and not self.automatic):
                    self.phase = 'idle'
                    return
                self.store.stage(version, data, digest)
                self.pending, self.failed = version, None
                self.phase = 'ready'
        except Exception as exc:
            # A network failure, corrupt archive or read-only disk must never prevent local use.
            with self.lock:
                self.due = time.monotonic() + RETRY_INTERVAL
                self.error = (str(exc) if type(exc) is ValueError else
                              'Update unavailable. Check your connection and free disk space.')
                self.phase = 'error'

    def background_check(self, manual):
        try:
            self.check_release(manual)
        finally:
            with self.lock:
                self.checking = False
                self.wake.set()

    def run(self, shutdown):
        while True:
            with self.lock:
                if self.closed:
                    return
                if self.restart:
                    self.phase = 'restarting'
                    break
                self.wake.clear()
                now = time.monotonic()
                if not self.checking and (self.manual or self.automatic and now >= self.due):
                    # Applying a verified update must not wait for a later GitHub request.
                    self.checking = True
                    self.phase = 'checking'
                    manual, self.manual = self.manual, False
                    threading.Thread(target=self.background_check, args=(manual,),
                                     name='EvalDesk download', daemon=True).start()
                delay = max(1, self.due - now) if self.automatic and not self.checking else None
            self.wake.wait(delay)
        shutdown()

    def start(self, shutdown):
        if self.channel == 'release':
            threading.Thread(target=self.run, args=(shutdown,), daemon=True, name='EvalDesk updates').start()

    def close(self):
        with self.lock:
            self.closed = True
            self.wake.set()


def responding(origin, path):
    conn = http.client.HTTPConnection('127.0.0.1', urlsplit(origin).port, timeout=1)
    try:
        conn.request('GET', path)
        res = conn.getresponse()
        if res.status == 200:
            data = json.loads(res.read(8192))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError, http.client.HTTPException):
        pass
    finally:
        conn.close()
    return {}


def run_package(store, record, origin, open_browser, timeout=35):
    """The original launcher remains usable even on Windows where an open exe is locked."""
    with tempfile.TemporaryDirectory(dir=store.root, ignore_cleanup_errors=True) as directory:
        entry = store.open_package(record, Path(directory))
        args = [str(entry), WORKER, '--no-browser']
        if store.build == 'Python.zip':
            args = [sys.executable, '-E', '-s', '-B', *args]
        boot = uuid.uuid4().hex
        env = dict(os.environ, EVALDESK_UPDATE_BOOT=boot, PYINSTALLER_RESET_ENVIRONMENT='1')
        child = subprocess.Popen(args, env=env)
        try:
            deadline = time.monotonic() + timeout
            while child.poll() is None and time.monotonic() < deadline:
                status = responding(origin, '/api/updates')
                if status.get('boot') == boot and status.get('version') == record['version']:
                    try:
                        installer.apply(installer.installation(), entry.parent, record['version'], store.build)
                    except (ValueError, OSError, RuntimeError):
                        # The working build stays cached if this folder is read-only or edited.
                        pass
                    if open_browser:
                        webbrowser.open(origin)
                    return child.wait()
                time.sleep(.15)
            if child.poll() is not None:
                raise RuntimeError(f'Updated app exited during startup with code {child.returncode}.')
            raise RuntimeError(f'Updated app did not confirm its version within {timeout} seconds.')
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


def launch(serve, origin, open_browser):
    """On each start or safe restart prefer a verified newer build, then the last good one."""
    if WORKER in sys.argv or mode() != 'release':
        return serve(Updates(), open_browser)
    installer.cleanup_windows(installer.installation())
    store = Store(core.HOME, releases.target())
    while True:
        if responding(origin, '/api/health').get('service') == 'evaldesk-skills-1':
            if open_browser:
                webbrowser.open(origin)
                return 0
            raise OSError('EvalDesk is already running.')
        try:
            packages = store.read()['packages']
        except (ValueError, RuntimeError, OSError):
            packages = []
        record = next((p for p in packages if releases.number(p['version']) > releases.number(VERSION)), None)
        if record:
            try:
                result = run_package(store, record, origin, open_browser)
            except Exception:
                print('Could not start EvalDesk v'+record['version']+'. Restoring the previous version.', flush=True)
                try:
                    store.rollback(record['version'])
                except (ValueError, RuntimeError, OSError):
                    return serve(Updates(channel='unavailable'), open_browser)
                continue
        else:
            result = serve(Updates(store), open_browser)
        if result != RESTART:
            return result
        open_browser = False
