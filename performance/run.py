"""Run only the local QA lab. Python 3.10+, Node 22+, JMeter 5.6.3, Java 21."""
import argparse
import csv
import hashlib
import http.client
import json
import math
import os
import platform
import socket
import subprocess
import sys
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE / 'lab-health.jmx'
HOST = '127.0.0.1'
PATH = '/api/lab?action=health'
PROFILES = {
    'smoke': dict(users=2, loops=3, warmup=0, ramp=1, pace_ms=0,
                  max_p95_ms=None, max_p99_ms=None, min_rps=None, max_error_pct=0),
    'baseline': dict(users=4, loops=250, warmup=20, ramp=2, pace_ms=50,
                     max_p95_ms=50, max_p99_ms=100, min_rps=40, max_error_pct=0),
    'load': dict(users=12, loops=250, warmup=20, ramp=3, pace_ms=50,
                 max_p95_ms=50, max_p99_ms=100, min_rps=120, max_error_pct=0),
    'load50': dict(users=50, loops=250, warmup=20, ramp=5, pace_ms=50,
                   max_p95_ms=50, max_p99_ms=100, min_rps=500, max_error_pct=0),
    'load100': dict(users=100, loops=250, warmup=20, ramp=10, pace_ms=50,
                    max_p95_ms=50, max_p99_ms=100, min_rps=1000, max_error_pct=0),
}


def options(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--profile', choices=PROFILES, default='smoke')
    p.add_argument('--sandbox-dir', type=Path, default=HERE.parent,
                   help='Local repository root containing tools/serve.cjs')
    p.add_argument('--out', type=Path, help='New directory, never overwritten')
    for name in PROFILES['baseline']:
        p.add_argument('--' + name.replace('_', '-'), dest=name,
                       type=int if name in ('users','loops','warmup','ramp','pace_ms') else float)
    a = p.parse_args(argv)
    cfg = PROFILES[a.profile].copy()
    for key in cfg:
        value = getattr(a, key)
        if value is not None:
            if a.profile in ('smoke', 'load50', 'load100'):
                p.error(f'{a.profile} is fixed. Use baseline for custom settings up to 12 users.')
            cfg[key] = value
    if a.profile != 'smoke':
        user_limit = {'load50': 50, 'load100': 100}.get(a.profile, 12)
        for k, lo, hi in [('users',1,user_limit), ('loops',1,500), ('ramp',0,10),
                          ('warmup',1,50), ('pace_ms',25,250), ('max_error_pct',0,100)]:
            if not lo <= cfg[k] <= hi:
                p.error(f'{k} must be within {lo}..{hi}')
        if cfg['loops'] * cfg['users'] < 1000:
            p.error('Require at least 1000 measured requests for percentile profiles')
        for k in ['max_p95_ms','max_p99_ms','min_rps']:
            if not math.isfinite(cfg[k]) or cfg[k] <= 0:
                p.error(f'{k} must be finite and positive')
    return a, cfg


def check_health(port):
    conn = http.client.HTTPConnection(HOST, port, timeout=2)
    try:
        conn.request('GET', PATH)
        response = conn.getresponse()
        if response.status != 200 or response.headers.get_content_type() != 'application/json':
            raise ValueError('Unexpected health response. Refusing load.')
        data = json.loads(response.read(4096))
        if not (isinstance(data, dict) and data.get('status') == 'ok'
                and data.get('environment') == 'synthetic-sandbox'
                and data.get('persistence') is False):
            raise ValueError('Synthetic identity check failed. Refusing load.')
    finally:
        conn.close()


@contextmanager
def sandbox(root, out, env):
    # Use an unused port and require this child to confirm its own successful bind.
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        port = probe.getsockname()[1]
    log = out / 'sandbox.log'
    with log.open('w') as stream:
        proc = subprocess.Popen(['node', 'tools/serve.cjs'], cwd=root, stdout=stream,
                                stderr=subprocess.STDOUT, env=dict(env, PORT=str(port)))
        try:
            for _ in range(150):
                if proc.poll() is not None:
                    raise RuntimeError('Sandbox exited during startup. See sandbox.log')
                if 'Synthetic QA Lab listening' in log.read_text(errors='replace'):
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError('Sandbox readiness timed out')
            check_health(port)
            yield port
            if proc.poll() is not None:
                raise RuntimeError('Sandbox exited during measurement')
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def percentiles(values):
    ordered = sorted(values)
    return {f'p{p}': ordered[math.ceil(p * len(ordered) / 100) - 1]
            for p in (50, 90, 95, 99)}


def analyse(out, cfg, port):
    with (out / 'raw.jtl').open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fields = reader.fieldnames
    counts = Counter()
    measured = []
    warm_errors = 0
    url = f'http://{HOST}:{port}{PATH}'
    for row in rows:
        if (None in row or None in row.values() or row['URL'] != url
                or row['success'] not in ('true', 'false')
                or row['label'] not in ('Warm-up','GET health')
                or min(int(row[k]) for k in ['elapsed','Latency','timeStamp']) < 0):
            raise ValueError('Invalid JTL data or unexpected target')
        counts[row['threadName'], row['label']] += 1
        if row['label'] == 'Warm-up':
            warm_errors += failed(row)
        else:
            measured.append(row)
    expected = Counter()
    for i in range(1, cfg['users']+1):
        expected[f'Health users 1-{i}', 'GET health'] = cfg['loops']
        expected[f'Health users 1-{i}', 'Warm-up'] = cfg['warmup']
    if counts != expected:
        raise ValueError(f'Incomplete or unexpected run ({len(measured)} measured, '
                         f'{cfg["users"] * cfg["loops"]} required). Inspect raw.jtl')
    with (out / 'measured.jtl').open('w',newline='',encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(measured)
    start = min(int(r['timeStamp']) for r in measured)
    end = max(int(r['timeStamp']) + int(r['elapsed']) for r in measured)
    if end <= start:
        raise ValueError('Unusable time window')
    n = len(measured)
    errors = sum(map(failed, measured))
    # The barrier must release the whole group before any user finishes.
    peak_users = max(int(r['grpThreads']) for r in measured)
    if cfg['warmup'] and peak_users != cfg['users']:
        raise ValueError(f'Expected {cfg["users"]} active users, saw {peak_users}')
    elapsed = percentiles([int(r['elapsed']) for r in measured])
    latency = percentiles([int(r['Latency']) for r in measured])
    result = dict(samples=n, peak_users=peak_users, errors=errors, warmup_errors=warm_errors, error_pct=100*errors/n,
                  duration_ms=end-start, rps=1000*n/(end-start), elapsed_ms=elapsed,
                  latency_ms=latency, codes=dict(Counter(r['responseCode'] for r in measured)))
    checks = {'warmup': warm_errors == 0, 'error_rate': result['error_pct'] <= cfg['max_error_pct']}
    if cfg['min_rps'] is not None:
        checks.update(p95=elapsed['p95'] <= cfg['max_p95_ms'],
                      p99=elapsed['p99'] <= cfg['max_p99_ms'],
                      throughput=result['rps'] >= cfg['min_rps'])
    result.update(checks=checks, passed=all(checks.values()))
    return result


def failed(row):
    return row['success'] != 'true' or row['responseCode'] != '200'


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2) + '\n', encoding='utf-8')


def execute(a, cfg, out):
    root = a.sandbox_dir.resolve()
    files = [root/'tools/serve.cjs', root/'site/api/lab.js', PLAN]
    home = os.environ.get('JMETER_HOME')
    if not home:
        raise ValueError('Set JMETER_HOME to extracted Apache JMeter 5.6.3')
    jar = Path(home).resolve()/'bin/ApacheJMeter.jar'
    if not jar.is_file():
        raise ValueError(f'Missing JMeter jar at {jar}')
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')
           and k.upper() not in ('JAVA_TOOL_OPTIONS','_JAVA_OPTIONS','JDK_JAVA_OPTIONS','NODE_OPTIONS')}
    env.update(NO_PROXY=HOST, TZ='UTC')
    java = ['java','-Xms128m','-Xmx512m','-Djava.awt.headless=true',
            '-Djava.net.useSystemProxies=false','-Duser.timezone=UTC','-jar',str(jar)]
    def version(command):
        return subprocess.check_output(command, env=env, stderr=subprocess.STDOUT,
                                       text=True, timeout=20).splitlines()[0]
    info = dict(profile=a.profile, config=cfg, started_utc=datetime.now(timezone.utc).isoformat(),
                platform=f'{platform.system()} {platform.machine()}',
                python=platform.python_version(), node=version(['node','--version']),
                java=version(['java','-version']),
                sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    save(out/'run.json', info)
    def jmeter(name, args):
        with (out/f'{name}.log').open('w') as log:
            subprocess.run(java + args, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                           timeout=240, check=True)
    with sandbox(root, out, env) as port:
        info['port'] = port
        save(out/'run.json', info)
        props = dict(sandbox_port=port, total_loops=cfg['loops']+cfg['warmup'],
                     **{k:cfg[k] for k in ['users','warmup','ramp','pace_ms']})
        jmeter('console', ['-n','-t',str(PLAN),'-l','raw.jtl','-j','jmeter.log',
                           '-Jsampleresult.timestamp.start=true','-Jjmeterengine.nongui.port=0',
                           *[f'-J{k}={v}' for k,v in props.items()]])
    logs = (out/'jmeter.log').read_text(errors='replace')
    if 'Version 5.6.3' not in logs or ' ERROR ' in logs:
        raise ValueError('Expected JMeter 5.6.3 with no engine errors. Inspect jmeter.log')
    info['jmeter'] = '5.6.3'
    stats = analyse(out, cfg, port)
    save(out/'summary.json', dict(**info, **stats))
    status = 'PASS' if stats['passed'] else 'FAIL'
    line = (f"{status} | {a.profile} | {stats['samples']} requests | "
            f"{stats['rps']:.2f} req/s | {stats['errors']} errors | "
            f"elapsed p95 {stats['elapsed_ms']['p95']} ms | p99 {stats['elapsed_ms']['p99']} ms")
    print(line, flush=True)
    (out/'summary.md').write_text('### '+line+'\n\n'+
        ' · '.join(f"{k} {v}" for k,v in stats['checks'].items())+'\n', encoding='utf-8')
    jmeter('render',['-g','measured.jtl','-o','dashboard','-j','report.log',
                     '-Jjmeter.reportgenerator.overall_granularity=1000'])
    if not (out/'dashboard/index.html').is_file():
        raise ValueError('Dashboard generation failed. See report.log')
    return 0 if stats['passed'] else 1


if __name__ == '__main__':
    args, config = options()
    dest = (args.out or HERE/'results'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
                                        + '-' + args.profile)).resolve()
    try:
        dest.mkdir(exist_ok=False, parents=True)
        print(f'Output: {dest}', flush=True)
        sys.exit(execute(args, config, dest))
    except (OSError, ValueError, KeyError, csv.Error, http.client.HTTPException,
            RuntimeError, subprocess.SubprocessError) as exc:
        print(f'Benchmark invalid: {exc}', file=sys.stderr)
        sys.exit(2)
