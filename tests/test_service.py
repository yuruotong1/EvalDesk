"""Exercise the loopback web service with a temporary skills workspace."""
import io,json,http.client,threading,unittest
from unittest.mock import patch
from test_canvas import Local,SAMPLE,POS
import desk,core

class Web(Local):
    def setUp(self):
        super().setUp()
        with patch('socket.getfqdn',side_effect=AssertionError('Loopback must work without DNS')):
            self.http=desk.LocalServer(('127.0.0.1',0),desk.Handler)
        self.http.updates=desk.updater.Updates(channel='offline')
        self.port=self.http.server_port
        self.base='http://127.0.0.1:'+str(self.port)
        for setting,value in (('ADDR',self.base[7:]),('PORT',self.port),('ORIGIN',self.base)):
            update=patch.object(desk,setting,value)
            update.start()
            self.addCleanup(update.stop)
        self.thread=threading.Thread(target=self.http.serve_forever,kwargs={'poll_interval':.04},daemon=True)
        self.thread.start()
        self.addCleanup(self.close)

    def close(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=2)

    def call(self,path,data=None,headers=None,code=200):
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=4)
        self.addCleanup(conn.close)
        args={} if headers is None else headers.copy()
        if data is not None and not isinstance(data,bytes):
            data=json.dumps(data,ensure_ascii=False).encode()
            args.setdefault('Content-Type','application/json')
        if data is not None and headers is None:
            args.update({'Origin':self.base,'X-EvalDesk':'1'})
        conn.request('GET' if data is None else 'POST',path,body=data,headers=args)
        res=conn.getresponse()
        body=res.read()
        self.assertEqual(res.status,code,body[:80])
        self.assertEqual(res.headers.get('Cache-Control'),'no-store')
        self.assertNotIn('Access-Control-Allow-Origin',res.headers)
        return json.loads(body) if 'application/json' in res.headers['Content-Type'] else body

    def test_frontend_and_retired_routes(self):
        self.assertEqual(self.call('/api/health'),{'service':desk.SERVICE})
        for path in ['/','/?view=samples','/?view=studio','/?example=1']:
            body=self.call(path)
            self.assertIn(b'canvas.js',body)
            self.assertIn(b'New skill',body)
            self.assertNotIn(b'samples.js',body)
        for path in ['/api/config','/api/samples','/api/rules','/api/models','/api/list','/api/ai','/api/mcp','/api/regressions','/studio.js','/samples.css','/evaluate.js','/api/suites']:
            self.call(path,code=404)
            self.call(path,{},code=404)
        for path in desk.ASSETS:
            self.assertTrue(self.call(path))

    def test_host_and_post_limits(self):
        self.call('/api/library',headers={'Host':'a.remote.host'},code=403)
        self.call('/api/library',headers={'Origin':'https://example.com'},code=403)
        self.call('/api/preview',{'body':SAMPLE},{},400)
        self.call('/api/preview',{'body':SAMPLE},{'Origin':self.base},400)
        self.call('/api/preview',{'body':SAMPLE},{'X-EvalDesk':'1'},400)
        self.call('/api/preview',b'\x80',{'Origin':self.base,'X-EvalDesk':'1','Content-Type':'application/json'},400)
        self.call('/api/preview',{'body':'x'*120001},code=400)
        self.call('/api/skill?id=system:example',code=400)

    def test_phone_is_opt_in_and_desktop_only(self):
        self.assertEqual(self.call('/api/phone'), {'active':False})
        self.call('/api/phone', {'action':'start'}, {}, 400)
        self.call('/api/phone', {'action':'start'}, {'Origin':'https://example.com', 'X-EvalDesk':'1'}, 403)
        self.call('/api/phone', {'action':'start', 'address':'0.0.0.0'}, code=400)
        self.call('/api/phone', {'action':'unknown'}, code=400)
        self.assertIsNone(self.http.phone.server)
        for path in ('/phone.html','/phone.css','/phone.js','/pair','/view'):
            self.call(path, code=404)
        self.assertEqual(self.call('/api/phone', {'action':'stop'}), {'active':False})

    def test_local_update_controls(self):
        status=self.call('/api/updates')
        self.assertEqual(status['version'],desk.updater.VERSION)
        self.assertEqual(status['channel'],'offline')
        self.call('/api/updates',{'action':'check'},code=400)
        self.http.updates=desk.updater.Updates(channel='release')
        switch={'action':'automatic','enabled':False}
        self.call('/api/updates',switch,{},400)
        self.call('/api/updates',switch,{'Origin':self.base},400)
        self.call('/api/updates',switch,{'Origin':'https://example.org','X-EvalDesk':'1'},403)
        self.assertTrue(self.call('/api/updates')['automatic'])
        self.assertFalse(self.call('/api/updates',switch)['automatic'])
        self.assertFalse(desk.updater.Updates(channel='release').automatic)
        self.call('/api/updates',{'action':'check','url':'https://example.org/other'},code=400)
        self.assertEqual(self.call('/api/updates',{'action':'check'})['phase'],'idle')
        self.assertTrue(self.http.updates.manual)

    def test_preview_save_reopen_export_and_archive(self):
        preview=self.call('/api/preview',{'body':SAMPLE})
        self.assertEqual(preview['body'],SAMPLE)
        self.assertEqual(self.call('/api/library')['skills'],[])
        saved=self.call('/api/canvas',{'body':SAMPLE,'positions':POS})
        info=self.call('/api/skill?id='+saved['id'])
        self.assertEqual(info['body'],SAMPLE)
        self.assertEqual(info['layout']['positions'],POS)
        self.assertEqual(len(self.call('/api/library')['skills']),1)
        self.assertTrue(self.call('/api/skill-zip?id='+saved['id']).startswith(b'PK'))
        self.call('/api/archive',saved)
        self.assertEqual(self.call('/api/library')['skills'],[])

    def test_import_preserves_raw_and_never_overwrites_source(self):
        headers={'Origin':self.base,'X-EvalDesk':'1','Content-Type':'application/octet-stream'}
        imported=self.call('/api/skill-import?type=md',SAMPLE.encode(),headers)
        key=imported['id']
        info=self.call('/api/skill?id='+key)
        self.assertEqual(info['body'],SAMPLE)
        self.assertEqual(set(info['files']),{'SKILL.md'})
        self.call('/api/canvas',dict(body=SAMPLE,positions=POS,id=key),code=400)
        self.assertEqual(self.call('/api/skill?id='+key)['body'],SAMPLE)

    def test_sync_is_local_opt_in_and_reads_the_saved_version(self):
        saved = self.call('/api/canvas', {'body':SAMPLE})
        request = dict(saved, action='apply', targets=['codex'], previous=[])
        self.call('/api/sync', code=404)
        self.call('/api/sync', request, {}, 400)
        self.call('/api/sync', request, {'Origin':self.base}, 400)
        self.call('/api/sync', request, {'Origin':'https://example.com','X-EvalDesk':'1'}, 403)
        self.call('/api/sync', dict(request, id='system:example'), code=400)
        self.call('/api/sync', dict(request, digest='f'*64), code=400)
        self.call('/api/sync', dict(request, action='status'))
        path = self.root/'.codex/skills/local-test/SKILL.md'
        self.assertFalse(path.exists())
        rows = self.call('/api/sync', dict(request, body='untrusted', path='wrong'))
        linked = [row for row in rows if row['enabled']]
        self.assertEqual([r['id'] for r in linked], ['codex'])
        self.assertEqual(path.read_bytes(), SAMPLE.encode())
        self.assertEqual(self.call('/api/skill?id='+saved['id'])['sync'], linked)
        saved = self.call('/api/canvas', dict(saved, body=SAMPLE+'New version.'))
        self.assertEqual(saved['sync'][0]['state'], 'synced')
        self.assertEqual(path.read_bytes(), (SAMPLE+'New version.').encode())
        self.call('/api/sync', dict(request, previous=['codex']), code=400)
        self.call('/api/archive', saved)
        self.assertTrue(path.exists())
        self.assertNotIn('syncSource', self.call('/api/library')['skills'][0])

    def test_loopback_reporting_protocol(self):
        scope='2'*64
        ticket=self.call('/api/monitor',{'cmd':'start','scope':scope,'labels':['First','Second']})
        item={'run':ticket['id'],'step':1,'status':'running'}
        self.call('/api/progress',item,{},400)
        self.call('/api/progress',item,{'X-Flow-Token':'0'*32},400)
        headers={'X-Flow-Token':ticket['token']}
        self.call('/api/progress',item,{**headers,'Origin':'https://example.com'},403)
        self.call('/api/progress',item,headers)
        self.call('/api/progress',{**item,'status':'done'},headers)
        events=self.call('/api/monitor?id='+ticket['id'])
        self.assertEqual(len(events['events']),2)
        self.assertNotIn('token',events)
        final=self.call('/api/progress',{**item,'step':2,'status':'skipped'},headers)
        self.assertTrue(final['finished'])
        self.call('/api/progress',item,headers,400)
        self.assertNotIn('token',self.call('/api/monitor',dict(cmd='open',scope=scope,id=ticket['id'])))

    def test_live_dispatch_only_releases_the_ready_instructions_to_the_run_owner(self):
        from test_dispatch import plan
        nodes=plan([], [1], [1], [2,3])
        data=dict(cmd='start', scope='6'*64, plan=nodes)
        self.call('/api/monitor',data,{},400)
        ticket=self.call('/api/monitor',data)
        other=self.call('/api/monitor',data)
        run=dict(run=ticket['id'])
        token={'X-Flow-Token':ticket['token']}
        self.call('/api/progress',dict(run,take=3),{},400)
        self.call('/api/progress',dict(run,take=3),{'X-Flow-Token':other['token']},400)
        self.call('/api/progress',dict(run,take=3),dict(token,Origin='https://example.com'),403)
        first=self.call('/api/progress',dict(run,take=3),token)
        self.assertEqual(first['tasks'],nodes[:1])
        self.assertNotIn('private task 2',json.dumps(first))
        self.assertNotIn('token',first)
        self.call('/api/progress',dict(run,step=4,status='running'),token,400)
        self.call('/api/progress',dict(run,step=1,status='running'),token)
        branch=self.call('/api/progress',dict(run,step=1,status='done',take=2),token)
        self.assertEqual(branch['tasks'],nodes[1:3])
        self.call('/api/progress',dict(run,step=2,status='failed'),token)
        self.call('/api/progress',dict(run,step=3,status='running'),token)
        closed=self.call('/api/progress',dict(run,step=3,status='done',take=2),token)
        self.assertTrue(closed['finished'])
        self.assertEqual(closed['skipped'],[4])
        self.assertEqual(closed['tasks'],[])
        report=self.call('/api/monitor?id='+ticket['id'])
        self.assertNotIn('private task',json.dumps(report))
        self.assertNotIn('token',report)
        self.call('/api/progress',run,token,400)
