"""An opt-in, short-lived read-only view. No desktop routes on this listener."""
from ipaddress import IPv4Address, IPv4Network
import json
import re
import secrets
import socket
import threading
import time

import core
import dispatch
import monitor
import web
from core import check

NETWORKS = tuple(map(IPv4Network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')))
ASSETS = {
    '/': ('phone.html', 'text/html'),
    '/phone.js': ('phone.js', 'text/javascript'),
    '/phone.css': ('phone.css', 'text/css'),
    '/mark.svg': ('mark.svg', 'image/svg+xml'),
}
PAIR_SECONDS = 300
VIEW_SECONDS = 1800
MAX_TRIES = 5


def private(address):
    try:
        return isinstance(address, str) and any(IPv4Address(address) in block for block in NETWORKS)
    except ValueError:
        return False


def suggest_address():
    # Route lookup only. A UDP connect does not send a packet or need DNS.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('192.0.2.1', 80))
            address = sock.getsockname()[0]
            if private(address):
                return address
    except OSError:
        pass
    return ''


def snapshot(data):
    scope = core.text(data.get('scope'), 64)
    check(re.fullmatch('[0-9a-f]{64}', scope), 'Invalid workflow version.')
    title = core.text(data.get('title'), 180)
    plan = data.get('plan')
    dispatch.validate(plan)
    include = data.get('include') is True
    nodes = []
    for item in plan:
        node = {key: item[key] for key in ('step', 'title', 'after', 'background')}
        if include:
            node.update(instruction=item['instruction'], expected=item['expected'])
        nodes.append(node)
    return scope, dict(title=title, steps=nodes, include=include)


class Share:
    """Owned by the loopback server. At most one share may be open."""
    def __init__(self):
        self.lock = threading.Lock()
        self.server = None

    def command(self, data):
        action = data.get('action')
        if action == 'address':
            return {'address': suggest_address()}
        if action == 'stop':
            self.close()
            return {'active': False}
        check(action == 'start', 'Invalid phone action.')
        address = data.get('address')
        check(private(address), 'Enter the private IPv4 address of this computer on your Wi-Fi.')
        scope, view = snapshot(data)
        with self.lock:
            check(not self.server or not self.server.status()['active'], 'Stop the current phone view first.')
            try:
                self.server = Listener(address, scope, view)
            except OSError:
                raise ValueError('Cannot open this address. Check the Wi-Fi IPv4 address on this computer.') from None
            self.server.thread.start()
            return self.server.status()

    def status(self):
        with self.lock:
            return self.server.status() if self.server else {'active': False}

    def close(self):
        with self.lock:
            if self.server:
                self.server.stop()
                self.server = None


class Listener(web.Server):
    allow_reuse_address = False
    timeout = .2

    def __init__(self, address, scope, view):
        super().__init__((address, 0), Handler)
        self.address = f'{address}:{self.server_port}'
        self.origin = 'http://' + self.address
        self.scope, self.view = scope, view
        self.lock = threading.Lock()
        self.closed = threading.Event()
        self.slots = threading.BoundedSemaphore(12)
        self.qr = secrets.token_urlsafe(32)
        self.pin = f'{secrets.randbelow(10**8):08d}'
        self.tries = MAX_TRIES
        self.peer = self.token = ''
        self.limit(PAIR_SECONDS)
        self.thread = threading.Thread(target=self.run, daemon=True)

    def limit(self, seconds):
        # Bound time across both system sleep and clock adjustments.
        self.until = time.time() + seconds
        self.deadline = time.monotonic() + seconds

    def live(self):
        return time.time() < self.until and time.monotonic() < self.deadline

    def run(self):
        try:
            while self.live():
                self.handle_request()
        finally:
            self.closed.set()
            self.server_close()
            with self.lock:
                self.limit(0)
                self.qr = self.pin = self.token = self.peer = ''
                self.view = None

    def stop(self):
        with self.lock:
            self.limit(0)
        self.closed.set()
        self.thread.join()

    def verify_request(self, request, client_address):
        return private(client_address[0]) and self.live() and self.slots.acquire(blocking=False)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def status(self):
        # Only the local controls receive the single-use pairing material.
        with self.lock:
            if not self.live():
                return {'active': False}
            state = dict(active=True, title=self.view['title'], include=self.view['include'],
                         paired=bool(self.peer), expires=int(self.until), url=self.origin + '/')
            if self.peer:
                state.update(peer=self.peer)
            else:
                state.update(qr=self.qr, pin=self.pin)
            return state

    def pair(self, peer, code):
        with self.lock:
            if self.peer or not self.live():
                return 410, {}
            if not (isinstance(code, str) and code.isascii() and
                    (secrets.compare_digest(code, self.qr) or secrets.compare_digest(code, self.pin))):
                self.tries -= 1
                if not self.tries:
                    self.limit(0)
                    return 410, {}
                return 403, {}
            self.peer, self.token = peer, secrets.token_urlsafe(32)
            self.qr = self.pin = ''
            self.limit(VIEW_SECONDS)
            return 200, dict(token=self.token)

    def read(self, peer, auth, full, wait=False):
        with self.lock:
            if not self.live():
                return 410, {}
            if (not self.token or self.peer != peer or not auth.isascii() or
                    not secrets.compare_digest('Bearer ' + self.token, auth)):
                return 403, {}
            view = self.view
        # Hold the next refresh briefly so a connected phone can clear its
        # display on an explicit stop instead of reporting a Wi-Fi failure.
        if wait and not full and self.closed.wait(2.8):
            return 410, {}
        progress = monitor.phone_progress(self.scope, view['steps'])
        if not self.live():
            return 410, {}
        result = dict(progress=progress, remaining=max(0, int(self.until - time.time())))
        if full:
            result.update(view=view)
        return 200, result


class Handler(web.Response):
    timeout = 5

    def handle_request(self):
        # No CORS, content negotiation, proxying, file paths or URL parameters.
        origin = self.server.origin
        if (self.headers.get_all('Host') != [self.server.address] or
                self.headers.get_all('Origin', [origin]) != [origin]):
            return self.error('Forbidden', 403)
        if self.command == 'GET':
            if self.path not in ASSETS:
                return self.error('Not found', 404)
            name, mime = ASSETS[self.path]
            return self.reply((core.BASE / 'static' / name).read_bytes(), mime)
        if self.path not in ('/pair', '/view'):
            return self.error('Not found', 404)
        if self.headers.get('Origin') != origin or self.headers.get('X-EvalDesk') != '1':
            return self.error('Forbidden', 403)
        if (self.headers.get_content_type() != 'application/json' or 'Transfer-Encoding' in self.headers
                or len(self.headers.get_all('Content-Length', [])) != 1):
            return self.error('Invalid request')
        size = int(self.headers['Content-Length'])
        if not 0 < size <= 512:
            return self.error('Invalid request')
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            return self.error('Invalid request')
        peer = self.client_address[0]
        if self.path == '/pair':
            status, result = self.server.pair(peer, data.get('code'))
        else:
            status, result = self.server.read(peer, self.headers.get('Authorization', ''),
                                              data.get('full') is True, data.get('wait') is True)
        self.reply(result, code=status)

    def dispatch(self):
        try:
            self.handle_request()
        except (ConnectionError, TimeoutError):
            pass
        except (ValueError, RecursionError):
            self.error('Invalid request')
        except Exception:
            self.error('Unavailable', 503)

    do_GET = do_POST = dispatch
