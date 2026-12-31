"""Compare paired default benchmark profiles in an offline, printable report."""
import argparse
import json
from html import escape
from pathlib import Path
from statistics import median
from run import PROFILES

NAMES = ('baseline','load')


def load(root, count):
    data = {}
    common = None
    for name in NAMES:
        runs = []
        for i in range(1, count+1):
            folder = root/f'{name}-{i}'
            r = json.loads((folder/'summary.json').read_text(encoding='utf-8'))
            if r['profile'] != name or r['config'] != PROFILES[name]:
                raise ValueError(f'Expected the standard {name} settings in {folder}')
            identity = [r[k] for k in ['sha256','platform','node','java','jmeter','python']]
            if common is not None and identity != common:
                raise ValueError('Source, plan or runtime changed between runs')
            common = identity
            runs.append(r)
        data[name] = runs
    return data


def report(data):
    all_runs = data['baseline'] + data['load']
    count = len(data['baseline'])
    n = sum(r['samples'] for r in all_runs)
    errors = sum(r['errors'] for r in all_runs)
    ok = sum(r['passed'] for r in all_runs)
    tone = 'good' if ok == len(all_runs) else 'bad'
    medians = [median(r['rps'] for r in data[name]) for name in NAMES]
    factor = medians[1]/medians[0]
    r0 = all_runs[0]
    env = ' · '.join(escape(r0[k]) for k in ['platform','java','python'])
    timestamp = escape(min(r['started_utc'] for r in all_runs)[:10])
    def chart(title, key, unit, digits):
        parts = []
        top = max(key(r) for r in all_runs) or 1
        for name in NAMES:
            values = [key(r) for r in data[name]]
            mid = median(values)
            lo, hi = min(values), max(values)
            users = PROFILES[name]['users']
            parts.append(f"""<div class="metric"><b>{users} users</b><strong>{mid:.{digits}f} {unit}</strong></div>
            <div class="track"><div class="{name}" style="width:{mid*100/top:.3f}%"></div></div>
            <small>Range {lo:.{digits}f}–{hi:.{digits}f} {unit}</small>""")
        return f'<article><h3>{title}</h3>{"".join(parts)}</article>'
    cards = (chart('Throughput',lambda r:r['rps'],'req/s',1)
             +chart('First byte · p95',lambda r:r['latency_ms']['p95'],'ms',0)
             +chart('Full response · p99',lambda r:r['elapsed_ms']['p99'],'ms',0))
    rows = []
    for i in range(count):
        for name in NAMES:
            r = data[name][i]
            cells = ''.join(f'<td>{v}</td>' for v in
                            [f'{name.title()} {i+1}', f"{r['samples']:,}",f"{r['duration_ms']/1000:.2f}",
                             f"{r['rps']:.2f}", r['errors']] +
                            [r[k][p] for k in ['latency_ms','elapsed_ms'] for p in ['p50','p90','p95','p99']])
            verdict = 'PASS' if r['passed'] else 'FAIL'
            rows.append(f'<tr>{cells}<td class="{verdict}">{verdict}</td></tr>')
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Health benchmark | QA Automation Lab</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#f2f5f6;color:#132f43;font:16px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}}
main{{max-width:1120px;margin:auto;padding:32px 28px}}header{{background:#102e43;color:white;border-radius:16px;padding:28px 32px}}
header p{{max-width:825px;margin:8px 0}}.tag{{font-size:12px;letter-spacing:1.8px;font-weight:700;color:#90e6d7}}
h1{{font-size:clamp(28px,5vw,44px);letter-spacing:-1.4px;line-height:1.15;margin:16px 0}}
h2{{margin:26px 0 8px;font-size:21px}}h3{{margin:0 0 14px;font-size:16px}}
.good,.bad{{display:inline-block;border-radius:6px;padding:5px 10px;margin:10px 0 0;font-size:14px;font-weight:650}}
.good{{background:#bcf4dd;color:#065443}}.bad{{background:#ffe8db;color:#952b23}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:12px}}
article,.scroll{{border:1px solid #dce6e9;border-radius:12px;background:white;padding:18px}}
.metric{{display:flex;justify-content:space-between;align-items:center;gap:6px;margin-top:14px}}.metric b{{font-size:13px}}
.track{{height:9px;background:#ebf1f3;border-radius:6px;margin:5px 0 1px}}.track div{{height:100%;border-radius:6px}}
.baseline{{background:#4576bd}}.load{{background:#088578}}small,footer,.note{{color:#455f70;font-size:13px}}
.scroll{{overflow-x:auto;padding:0}}table{{width:100%;white-space:nowrap;border-collapse:collapse;font-size:13px}}
th,td{{text-align:right;padding:9px;border-bottom:1px solid #e4ecee}}
th{{background:#dfebef;font-size:12px}}thead tr:first-child th{{text-align:center}}td:first-child{{text-align:left;font-weight:600}}
.PASS{{color:#067364;font-weight:bold}}.FAIL{{color:#ae312d;font-weight:bold}}
footer{{margin-top:20px;border-top:1px solid #c8d9df;padding-top:12px;overflow-wrap:anywhere}}
@media(max-width:750px){{main{{padding:14px}}header{{padding:22px}}.grid{{grid-template-columns:1fr}}}}
@media print{{@page{{size:A4 landscape;margin:8mm}}body{{background:white;font-size:13px;print-color-adjust:exact}}main{{padding:0}}header{{padding:14px 22px}}h1{{font-size:29px;margin:6px 0}}h2{{margin:12px 0 6px}}th,td{{padding:4px}}article{{padding:10px}}.metric{{margin-top:6px}}footer{{margin-top:8px}}}}
</style><main><header><div class="tag">QA AUTOMATION LAB &nbsp; / &nbsp; MUZAMMIL PATEL &nbsp; / &nbsp; {timestamp}</div>
<h1>How does the health endpoint scale?</h1>
<p>At 12 users, median throughput was <b>{factor:.2f}×</b> the 4-user result. Each user paused 50 ms before each request. This measures a paced workload on one machine, so it cannot establish maximum capacity.</p>
<div class="{tone}">{ok}/{len(all_runs)} runs passed &nbsp; · &nbsp; {n:,} measured requests &nbsp; · &nbsp; {errors:,} errors</div></header>
<h2>Typical run</h2><div class="note">Median of {count} runs per profile. Each chart starts at zero and scales to its largest observation.</div>
<div class="grid">{cards}</div>
<h2>Run-by-run evidence</h2>
<div class="scroll"><table><thead><tr><th colspan="5">Measured window</th><th colspan="4">First byte (ms)</th><th colspan="4">Full response (ms)</th><th>Gates</th></tr>
<tr><th>Profile</th><th>Requests</th><th>Sec</th><th>Req/s</th><th>Errors</th>{'<th>p50</th><th>p90</th><th>p95</th><th>p99</th>'*2}<th>Result</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="note"><b>Pass criteria</b> &nbsp; Zero errors including warm-up. Full response p95 ≤ 50 ms and p99 ≤ 100 ms. Throughput ≥ 40 req/s at 4 users or ≥ 120 req/s at 12 users. These are proposed lab budgets.</p>
<p class="note"><b>Method</b> &nbsp; GET /api/lab?action=health on loopback. Each user completes 20 warm-up requests, waits for all users, then makes 250 measured requests. Percentiles use nearest rank. Throughput spans first start to last completion. The six-request smoke test is excluded.</p>
<footer>JMeter {escape(r0['jmeter'])} · Node {escape(r0['node'])} · {env} (Python)<br>
Synthetic JSON only · No storage, external network path or browser rendering · Plan SHA-256 {escape(r0['sha256']['lab-health.jmx'][:16])}…</footer></main></html>"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('--pairs', type=int, default=3, choices=range(1,11))
    args = parser.parse_args()
    output = args.results / 'Benchmark-report.html'
    html = report(load(args.results,args.pairs))
    with output.open('x', encoding='utf-8') as f:
        f.write(html)
    print(output)
