import csv
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

import run


class Metrics(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.cfg = dict(run.PROFILES['baseline'], users=1, warmup=1, loops=100,
                        max_p95_ms=95, max_p99_ms=99, min_rps=10)
        self.rows = [dict(timeStamp=i*100, elapsed=i or 999, Latency=i//2, label='GET health',
                          responseCode='200', grpThreads=1, threadName='Health users 1-1', success='true',
                          URL='http://127.0.0.1:9876/api/lab?action=health') for i in range(101)]
        self.rows[0]['label'] = 'Warm-up'
        self.rows[0]['timeStamp'] = 0
        for row in self.rows[1:]:
            row['timeStamp'] += 1000

    def stats(self):
        with (self.out/'raw.jtl').open('w',newline='') as f:
            w = csv.DictWriter(f,fieldnames=self.rows[0].keys())
            w.writeheader()
            w.writerows(self.rows)
        return run.analyse(self.out, self.cfg, 9876)

    def test_window_nearest_rank_and_inclusive_thresholds(self):
        self.rows.reverse()
        s = self.stats()
        self.assertTrue(s['passed'])
        self.assertEqual(s['elapsed_ms'], {'p50':50, 'p90':90, 'p95':95, 'p99':99})
        self.assertEqual(s['latency_ms']['p95'],47)
        self.assertEqual(s['rps'],10)
        self.assertNotIn('Warm-up',(self.out/'measured.jtl').read_text())

    def test_failed_assertion_and_status(self):
        self.rows[1]['success'] = 'false'
        self.rows[2]['responseCode'] = '503'
        self.assertFalse(self.stats()['passed'])
        self.assertEqual(self.stats()['error_pct'],2)
        self.cfg['max_error_pct'] = 2
        self.assertTrue(self.stats()['passed'])

    def test_independent_gates(self):
        self.rows[0]['success'] = 'false'
        self.cfg.update(max_p95_ms=94,max_p99_ms=98,min_rps=10.01)
        checks = self.stats()['checks']
        self.assertEqual(checks,dict(warmup=False,error_rate=True,p95=False,p99=False,throughput=False))

    def test_missing_rows(self):
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.stats()

    def test_wrong_url(self):
        self.rows[1]['URL'] = 'http://127.0.0.1:9876/other'
        with self.assertRaises(ValueError):
            self.stats()

    def test_config_bounds(self):
        for args in [['--users','13'],['--pace-ms','0'],['--max-error-pct','nan'],
                     ['--loops','2'],['--host','example.invalid'],['--min-rps','inf']]:
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run.options(['--profile','baseline'] + args)

    def test_fixed_load_profiles(self):
        for users in (50, 100):
            args = ['--profile', f'load{users}']
            _, cfg = run.options(args)
            self.assertEqual(cfg, dict(run.PROFILES['load'], users=users,
                                       ramp=users//10, min_rps=10*users))
            for flags in (['--users', '101'], ['--pace-ms', '25'], ['--loops', '500']):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    run.options(args + flags)

    def test_insufficient_active_users(self):
        for row in self.rows:
            row['grpThreads'] = 0
        with self.assertRaisesRegex(ValueError, 'active users'):
            self.stats()

    def test_plan_local_only(self):
        plan = ET.parse(run.PLAN)
        samplers = plan.findall('.//HTTPSamplerProxy')
        self.assertEqual(len(samplers),1)
        props = {c.get('name'):c.text for c in samplers[0]}
        for k,v in dict(domain='127.0.0.1',protocol='http',path=run.PATH,method='GET',
                        follow_redirects='false',auto_redirects='false',image_parser='false').items():
            self.assertEqual(props['HTTPSampler.'+k],v)

    @patch('run.http.client.HTTPConnection')
    def test_identity_and_redirect_fail_closed(self, connection):
        response = connection.return_value.getresponse.return_value
        response.headers.get_content_type.return_value = 'application/json'
        response.status = 200
        response.read.return_value = b'{"status":"ok","persistence":false}'
        with self.assertRaises(ValueError):
            run.check_health(9876)
        response.status = 302
        with self.assertRaises(ValueError):
            run.check_health(9876)
        self.assertEqual(connection.return_value.request.call_count,2)
