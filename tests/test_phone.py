"""Exercise the real phone HTTP handler without exposing test data on the LAN."""
from concurrent.futures import ThreadPoolExecutor
import http.client
from ipaddress import IPv4Network
import json
import time
from unittest.mock import patch

from test_canvas import Local
import core
import monitor
import phone


SCOPE = 'b' * 64
PLAN = [dict(step=i, title='Step ' + str(i), after=links, background=False,
             instruction='Private instructions', expected='Expected result')
        for i, links in enumerate([[], [1], [1], [2, 3]], 1)]


class Phone(Local):
    def setUp(self):
        super().setUp()
        self.share = phone.Share()
        self.addCleanup(self.share.close)

    def start(self, **extra):
        allowed = patch.object(phone, 'NETWORKS', (IPv4Network('127.0.0.1/32'),))
        allowed.start()
        self.addCleanup(allowed.stop)
        data = dict(action='start', address='127.0.0.1', scope=SCOPE, title='Private skill', plan=PLAN)
        self.status = self.share.command({**data, **extra})
        self.origin = self.status['url'].rstrip('/')
        self.port = self.share.server.server_port
        return self.status

    def call(self, path, body=None, auth='', code=200, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
        args = {} if headers is None else headers.copy()
        if body is not None:
            if headers is None:
                args.update({'Origin': self.origin, 'X-EvalDesk': '1'})
            args.setdefault('Content-Type', 'application/json')
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
        if auth:
            args['Authorization'] = 'Bearer ' + auth
        try:
            conn.request('GET' if body is None else 'POST', path, body, args)
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, code, raw[:60])
            self.assertNotIn('Access-Control-Allow-Origin', response.headers)
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertEqual(response.headers['Referrer-Policy'], 'no-referrer')
            self.assertEqual(response.headers['X-Frame-Options'], 'DENY')
            return json.loads(raw) if 'application/json' in response.headers['Content-Type'] else raw
        finally:
            conn.close()

    def pair(self):
        return self.call('/pair', {'code': self.status['qr']})['token']

    def test_off_by_default_private_addresses_only(self):
        self.assertEqual(self.share.status(), {'active': False})
        self.assertIsNone(self.share.server)
        for invalid in ['0.0.0.0', '127.0.0.1', '172.15.0.5', '172.32.0.1', '100.64.0.8',
                        '169.254.3.1', '192.0.2.1', '224.1.1.1', 'localhost', '::', '1.2.3.4', 5, None]:
            self.assertFalse(phone.private(invalid))
            with self.assertRaises(ValueError):
                self.share.command(dict(action='start', address=invalid, title='x', scope=SCOPE, plan=PLAN))
        for valid in ['10.2.0.1', '172.16.0.3', '172.31.255.254', '192.168.50.50']:
            self.assertTrue(phone.private(valid))
        with patch('phone.socket.socket', side_effect=OSError):
            self.assertEqual(self.share.command({'action':'address'}), {'address':''})
        self.assertIsNone(self.share.server)

    def test_only_phone_assets_are_public_and_no_editor_routes_exist(self):
        s = self.start()
        for path in phone.ASSETS:
            data = self.call(path)
            self.assertTrue(data)
            for value in (s['qr'], s['pin'], SCOPE, 'Private skill', 'Private instructions'):
                self.assertNotIn(value.encode(), data)
        self.call('/view', {'full': True}, code=403)
        self.call('/view', {}, s['qr'], 403)
        token = self.pair()
        for path in ('/api/library', '/api/skill', '/api/skill-zip', '/api/monitor', '/api/progress',
                     '/api/updates', '/api/canvas', '/api/sync', '/api/phone', '/api/skill-chat',
                     '/index.html', '/app.js', '/canvas.js', '/updates.js', '/../../core.py', '/?code=x'):
            self.call(path, auth=token, code=404)
            self.call(path, {}, token, 404)
        self.call('/pair', code=404)
        self.call('/view', code=404)
        self.assertFalse(self.share.server.verify_request(None, ('203.0.113.32', 4444)))

    def test_reject_bad_host_origin_method_format_and_size(self):
        s = self.start()
        self.call('/', headers={'Host':'foreign.invalid'}, code=403)
        self.call('/', headers={'Origin':'https://foreign.invalid'}, code=403)
        for headers in ({}, {'X-EvalDesk':'1'}, {'Origin':self.origin},
                        {'Origin':'null', 'X-EvalDesk':'1'},
                        {'Origin':self.origin, 'Host':'127.0.0.1', 'X-EvalDesk':'1'}):
            self.call('/pair', {'code':s['pin']}, headers=headers, code=403)
        self.call('/pair', {}, headers={'Origin':self.origin, 'X-EvalDesk':'1', 'Content-Type':'text/plain'}, code=400)
        for invalid in [b'bad', b'[]', b'\xff', b'{' + b' '*511 + b'}']:
            self.call('/pair', invalid, code=400)
        self.assertTrue(self.pair())

    def test_only_one_phone_can_pair_and_old_sessions_cannot_be_reused(self):
        s = self.start()
        self.assertEqual(len(s['pin']), 8)
        with self.assertRaises(ValueError):
            self.share.command(dict(action='start', address='127.0.0.1', title='Other', scope=SCOPE, plan=PLAN))
        server = self.share.server
        with ThreadPoolExecutor(max_workers=2) as pool:
            answers = list(pool.map(lambda code: server.pair('127.0.0.1', code), [s['qr'], s['pin']]))
        self.assertEqual(sorted(code for code, _ in answers), [200, 410])
        token = next(value['token'] for code, value in answers if code == 200)
        self.assertTrue(self.share.status()['paired'])
        self.assertFalse({'qr','pin','token','scope'} & set(self.share.status()))
        self.assertEqual(server.read('192.168.50.42', 'Bearer ' + token, True)[0], 403)
        self.call('/pair', {'code': s['qr']}, code=410)
        self.call('/view', {}, 'wrong', 403)
        self.call('/view', {}, token)
        self.assertEqual(self.share.command({'action':'stop'}), {'active':False})
        self.assertFalse(server.thread.is_alive())
        self.assertIsNone(server.view)
        self.assertEqual(server.read('127.0.0.1', 'Bearer ' + token, True)[0], 410)
        self.start()
        self.call('/view', {}, token, 403)
        self.call('/pair', {'code':s['qr']}, code=403)

    def test_pin_lockout_and_deadlines_close_listener(self):
        self.start()
        for i in range(phone.MAX_TRIES):
            self.call('/pair', {'code':'invalid'}, code=410 if i==phone.MAX_TRIES-1 else 403)
        self.share.server.thread.join(2)
        self.assertFalse(self.share.server.thread.is_alive())
        for paired in [False, True]:
            self.start()
            if paired:
                self.pair()
            server = self.share.server
            server.deadline = time.monotonic() - 1
            self.assertEqual(server.status(), {'active':False})
            server.thread.join(2)
            self.assertFalse(server.thread.is_alive())
            self.assertEqual(server.socket.fileno(), -1)
            self.assertFalse(server.token or server.pin or server.qr or server.view)

    def test_view_filters_private_fields_and_tracks_only_latest_matching_run(self):
        self.start()
        token = self.pair()
        first = self.call('/view', {'full':True}, token)
        self.assertIsNone(first['progress'])
        self.assertEqual(set(first['view']['steps'][0]), {'step','after','title','background'})
        self.assertNotIn('Private instructions', core.js(first))
        self.assertNotIn('Expected result', core.js(first))
        other = monitor.command(dict(cmd='start', scope='f'*64, labels=['Different skill']))
        self.assertIsNone(self.call('/view', {'id':other['id'], 'scope':'f'*64}, token)['progress'])
        run = monitor.command(dict(cmd='start', scope=SCOPE, labels=[n['title'] for n in PLAN]))
        monitor.event(dict(run=run['id'], step=1, status='done', note='Secret event note'), run['token'])
        update = self.call('/view', {}, token)
        self.assertNotIn('view', update)
        self.assertEqual(update['progress']['statuses'], ['done','ready','ready','waiting'])
        for value in (run['token'], run['id'], other['token'], SCOPE, 'Secret event note', 'Different skill'):
            self.assertNotIn(value, core.js(update))
        monitor.command(dict(cmd='stop', scope=SCOPE, id=run['id']))
        self.assertEqual(self.call('/view', {}, token)['progress']['statuses'], ['done']+['stopped']*3)
        new = monitor.command(dict(cmd='start', scope=SCOPE, plan=PLAN))
        monitor.event(dict(run=new['id'], take=1), new['token'])
        self.assertEqual(self.call('/view', {}, token)['progress']['statuses'], ['assigned']+['waiting']*3)
        monitor.event(dict(run=new['id'], step=1, status='failed'), new['token'])
        result = self.call('/view', {}, token)['progress']
        self.assertFalse(result['active'])
        self.assertEqual(result['statuses'], ['failed']+['skipped']*3)

    def test_explicit_inclusion_and_plan_validation(self):
        for invalid in [dict(scope='wrong'),dict(title=''),dict(plan=[]),dict(plan=[dict(PLAN[0], after=[1])])]:
            with self.assertRaises(ValueError):
                self.start(**invalid)
        s = self.start(include=True)
        token = self.call('/pair', {'code':s['pin']})['token']
        view = self.call('/view', {'full':True}, token)['view']
        self.assertEqual(view['steps'], PLAN)
        self.assertTrue(view['include'])
