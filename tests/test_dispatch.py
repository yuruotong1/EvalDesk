"""Test the real loopback scheduler without needing a model account."""
import json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from test_canvas import Local
import core
import monitor


def plan(*parents):
    return [dict(step=i, title=f'Node {i}', after=after, instruction=f'private task {i}',
                 expected=f'result {i}', background=False)
            for i, after in enumerate(parents, 1)]


class Dispatch(Local):
    scope = '4'*64

    def start(self, nodes):
        ticket = monitor.command(dict(cmd='start', scope=self.scope, plan=nodes))
        self.run = ticket['id']
        self.token = ticket['token']
        return ticket

    def send(self, **data):
        return monitor.event(dict(run=self.run, **data), self.token)

    def finish(self, n, **data):
        self.send(step=n, status='running')
        return self.send(step=n, status='done', **data)

    def stored(self):
        with core.connect() as db:
            return monitor.get(db, self.run)['plan']

    def test_serial_reservation_and_fork_join(self):
        nodes = plan([], [1], [1], [2, 3])
        ticket = self.start(nodes)
        self.assertEqual(ticket['ready'], [1])
        self.assertNotIn('private task', json.dumps(ticket))
        self.assertEqual(self.send(take=4)['tasks'], nodes[:1])
        self.assertEqual(self.send(take=4)['tasks'], [])
        self.assertEqual(self.send()['tasks'], nodes[:1])
        self.assertEqual(self.send(step=1, status='running')['ready'], [])
        self.assertEqual(self.send(step=1, status='done', take=4)['tasks'], nodes[1:3])
        self.send(step=2, status='running')
        self.send(step=3, status='running')
        first = self.send(step=3, status='done', take=2)
        self.assertEqual(first['tasks'], [])
        self.assertEqual(first['running'], [2])
        self.assertEqual(self.send(step=2, status='done', take=2)['tasks'], nodes[3:])
        final = self.finish(4)
        self.assertTrue(final['finished'])
        self.assertEqual(final['done'], [1, 2, 3, 4])
        self.assertIsNone(self.stored())
        self.assertFalse(monitor.fetch(self.run)['active'])
        with self.assertRaises(ValueError):
            self.send(take=1)

    def test_no_level_barrier_or_implicit_background_success(self):
        nodes = plan([], [], [1], [3], [2, 4])
        nodes[1]['background'] = True
        self.start(nodes)
        self.assertEqual(self.send(take=2)['assigned'], [1, 2])
        self.send(step=2, status='running')
        self.assertEqual(self.finish(1, take=1)['tasks'], nodes[2:3])
        self.assertEqual(self.finish(3, take=1)['tasks'], nodes[3:4])
        self.assertEqual(self.finish(4, take=1)['tasks'], [])
        self.assertEqual(self.send(step=2, status='done')['ready'], [5])

    def test_failure_blocks_only_descendants(self):
        self.start(plan([], [1], [1], [2, 3], [3], [4]))
        self.send(take=1)
        self.finish(1, take=2)
        for status in ['failed', 'skipped']:
            with self.subTest(status=status):
                if status == 'skipped':
                    self.start(plan([], [1], [1], [2, 3], [3], [4]))
                    self.send(take=1)
                    self.finish(1, take=2)
                result = self.send(step=2, status=status, take=2)
                self.assertEqual(result['assigned'], [3])
                self.assertTrue({4, 6}.issubset(result['skipped']))
                self.assertEqual(self.finish(3, take=1)['assigned'], [5])
                self.assertTrue(self.finish(5)['finished'])
                events = monitor.fetch(self.run)['events']
                self.assertEqual([(e['step'], e['blockedBy']) for e in events if 'blockedBy' in e],
                                 [(4, 2), (6, 4)])

    def test_no_out_of_order_or_simulated_finish(self):
        self.start(plan([], [1]))
        for invalid in [dict(step=1,status='running'), dict(step=2,status='done'), dict(step=1,status='assigned'),
                        dict(step=True,status='skipped'), dict(step=0,status='running'), dict(take=-1),
                        dict(take=True), dict(take='2'), dict(take=121), dict(step=1), dict(note='secret')]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.send(**invalid)
        self.send(take=1)
        with self.assertRaises(ValueError):
            self.send(step=1, status='done')
        self.finish(1)
        with self.assertRaises(ValueError):
            self.send(step=1, status='failed')
        self.assertEqual(len(monitor.fetch(self.run)['events']), 3)

    def test_atomic_parallel_claims_and_replayed_completion(self):
        self.start(plan([], *[[1] for _ in range(12)]))
        self.send(take=1)
        self.assertEqual(self.finish(1, take=1)['assigned'], [2])
        self.assertEqual(self.send(step=1, status='done', take=1)['assigned'], [2])
        with ThreadPoolExecutor(max_workers=6) as pool:
            offers = list(pool.map(lambda _: self.send(take=1)['tasks'], range(14)))
        claimed = [t['step'] for offer in offers for t in offer]
        self.assertEqual(sorted(claimed), list(range(3, 14)))
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(self.finish, range(2, 14)))
        self.assertFalse(monitor.fetch(self.run)['active'])

    def test_reopen_stop_expiry_and_scope(self):
        ticket = self.start(plan([], [1]))
        self.send(take=1)
        monitor.init()
        self.assertEqual(self.send()['tasks'][0]['instruction'], 'private task 1')
        with self.assertRaises(ValueError):
            monitor.event(dict(run=self.run, take=1), 'x'*32)
        with self.assertRaises(ValueError):
            monitor.command(dict(cmd='open', scope='e'*64, id=self.run))
        monitor.command(dict(cmd='stop', scope=self.scope, id=self.run))
        self.assertIsNone(self.stored())
        with self.assertRaises(ValueError):
            self.send()
        ticket = self.start(plan([]))
        with patch.object(monitor, 'now', return_value=ticket['created']+monitor.MAX_AGE):
            self.assertFalse(monitor.fetch(self.run)['active'])
            self.assertIsNone(self.stored())

    def test_old_database_migration(self):
        with core.connect(True) as db:
            db.execute('DROP TABLE flow_runs')
            db.execute('CREATE TABLE flow_runs(id TEXT PRIMARY KEY,scope TEXT,created INTEGER,'
                       'token TEXT,labels TEXT,events TEXT,closed INTEGER DEFAULT 0)')
            db.execute('INSERT INTO flow_runs VALUES(?,?,?,?,?,?,?)',
                       ('old',self.scope,monitor.now(),'z'*32,'["Old"]','[]',0))
        monitor.init()
        self.assertTrue(monitor.event(dict(run='old',step=1,status='done'), 'z'*32)['finished'])
        self.assertTrue(self.start(plan([]))['active'])

    def test_invalid_plan_does_not_create_a_run(self):
        for invalid in [None, {}, [], plan([1]), plan([2], []), plan([], [1,1]), plan([], [True]),
                        plan([], [0]), plan([], [-1]), plan([], ['1']), plan(*[[]]*121)]:
            with self.assertRaises(ValueError):
                self.start(invalid)
        for bad in [dict(step=2), dict(title=''), dict(instruction=4), dict(background=1),
                    dict(expected='x'*121), dict(unknown='arbitrary')]:
            with self.assertRaises(ValueError):
                self.start([{**plan([])[0], **bad}])
        self.assertEqual(monitor.command(dict(scope=self.scope, cmd='list')), [])
