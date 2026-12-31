# QA Automation Lab | JMeter health benchmark

**Question** — How does response time change when the same synthetic health handler serves 4 and 12 paced users? The original six requests remain a quick functional check. Use larger samples to discuss latency and variability.

## Quick start

Run from the repository root with Python 3.10+, Java 21, Node.js 22 or 24, and Apache JMeter 5.6.3. The runner needs no npm, Maven or pip dependencies. Only dependency setup needs internet access. All test traffic stays on the runner's loopback interface.

**Linux / Bash**

```bash
curl -fsSL https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-5.6.3.tgz -o apache-jmeter-5.6.3.tgz
echo '5978a1a35edb5a7d428e270564ff49d2b1b257a65e17a759d259a9283fc17093e522fe46f474a043864aea6910683486340706d745fcdf3db1505fd71e689083 *apache-jmeter-5.6.3.tgz' | sha512sum -c - && tar xzf apache-jmeter-5.6.3.tgz
export JMETER_HOME="$PWD/apache-jmeter-5.6.3"
python3 -m unittest discover -s performance -v
python3 performance/run.py --profile smoke
python3 performance/run.py --profile baseline
python3 performance/run.py --profile load
```

**Windows / PowerShell**

Extract [Apache JMeter 5.6.3](https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-5.6.3.zip) under C:\Tools and validate the ZIP against its [official SHA-512](https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-5.6.3.zip.sha512). Ensure `java` and `node` are on PATH.

```powershell
$env:JMETER_HOME = 'C:\Tools\apache-jmeter-5.6.3'
py -3 -m unittest discover -s performance -v
py -3 performance/run.py --profile smoke
py -3 performance/run.py --profile baseline
py -3 performance/run.py --profile load
```

The runner creates a unique output under `performance/results/` unless you supply a fresh `--out` path. It refuses to overwrite evidence. Do not start another server or run the JMX by hand. The wrapper selects the port and supplies the safety and quality checks.

## Repeat the comparison

Use an idle machine and run profiles sequentially. Keep the power mode, runtime versions, server code and pacing constant. The original local comparison used Linux x86_64, Node 24.24.0, OpenJDK 21.0.13.1, Python 3.12.16 and JMeter 5.6.3. Different machines will produce different timings.

```bash
for i in 1 2 3; do
  for p in baseline load; do
    python3 performance/run.py --profile "$p" --out "repeat/$p-$i" || {
      code=$?
      if [ "$code" -ne 1 ]; then exit "$code"; fi
    }
  done
done
python3 performance/compare.py repeat
```

```powershell
foreach ($i in 1..3) {
  foreach ($p in 'baseline','load') {
    py -3 performance/run.py --profile $p --out "repeat/$p-$i"
    if ($LASTEXITCODE -gt 1) { throw 'Invalid benchmark' }
  }
}
py -3 performance/compare.py repeat
```

Open `repeat/Benchmark-report.html`. The comparison displays all valid runs, including any missed budgets. It rejects changed plan or sandbox hashes, mismatched runtimes and custom settings. Use a new folder for another series. For a single pair, use `--pairs 1`.

## What changes across profiles

| Profile | Users | Ramp | Warm-up per user | Measured per user | Pause | Minimum req/s |
|---|---:|---:|---:|---:|---:|---:|
| smoke | 2 | 1 s | 0 | 3 | 0 ms | none |
| baseline | 4 | 2 s | 20 | 250 | 50 ms | 40 |
| load | 12 | 3 s | 20 | 250 | 50 ms | 120 |

Each user sends the next request after the previous one finishes and a fixed pause. JMeter uses HTTP keep-alive. After warm-up, a barrier releases all users into measurement together. A readiness probe runs before JMeter and is never counted. The smoke profile checks six samples and errors only. Ignore smoke percentile values in the raw reports.

For a custom profile, start with baseline or load. For example, to measure 2,400 requests at 8 users:

```bash
python3 performance/run.py --profile baseline --users 8 --ramp 3 --warmup 25 --loops 300 --pace-ms 50 --min-rps 80 --max-p95-ms 50 --max-p99-ms 100 --max-error-pct 0
```

User count is bounded to 1–12, ramp to 0–10 s, warm-up to 1–50 requests per user, measured loops to 1–500, and pause to 25–250 ms. At least 1,000 measured samples are required, so some combinations are invalid. The largest accepted run has 6,600 requests including warm-up, plus one preflight. Each JMeter invocation times out after 240 seconds. Thresholds are inherited from the profile. Adjust the throughput floor deliberately when changing pace or users.

## Measurements and gates

- Each GET must return HTTP 200 and JSON with status `ok`, environment `synthetic-sandbox` and persistence `false`. The wrapper checks these on a fresh child process before load. A bad payload during load stops the test. Incomplete evidence invalidates a run.
- The server binds only to 127.0.0.1. The plan has a single fixed path, no URL parameter, no redirect following and no embedded resource loading. Run against the reviewed, trusted local repository. The wrapper removes inherited proxy variables and stops its own Node process afterward.
- The runner verifies exact per-thread counts and destination. It excludes warm-up timings from both the dashboard and the gate metrics. Any warm-up error fails the run.
- For each percentile, sort all measured samples and use rank ceil(p × N / 100), starting at 1. `Latency` measures time to first response bytes. `elapsed` includes receiving the complete body. Both are in milliseconds. They can coincide for this small JSON payload. JMeter's own dashboard can use different percentile interpolation or sample windows. The full-data calculation in `summary.json` decides the gates.
- Throughput = measured attempts / seconds from earliest start to latest completion. This includes pacing between samples, failures and client overhead. An error is a failed assertion, transport failure or non-200 response, counted once. Error percentage = 100 × failed measured attempts / measured attempts.
- Proposed starting budgets for baseline and load are elapsed p95 ≤ 50 ms, elapsed p99 ≤ 100 ms, zero errors and at least 40 or 120 requests/s respectively. At 50 ms pacing, ideal steady rates approach 80 and 240 requests/s before overhead. The floors allow roughly half that rate. They are illustrative. Calibrate on multiple comparable runners before making them required checks.
- Exit 0 means all checks passed, 1 means valid measurements breached a gate, and 2 means invalid arguments, missing or invalid evidence, or a runtime problem. Keep the results even when a gate fails.

## Reading the artifacts

| File | What to inspect |
|---|---|
| `summary.json` and `summary.md` | Exact results, verdict and CI summary |
| `run.json` | Environment, UTC start, input hashes, port and settings |
| `raw.jtl` | All JMeter samples including warm-up |
| `measured.jtl` | Only the samples evaluated by the gates |
| `dashboard/index.html` | Native Apache JMeter charts and statistics, generated offline |
| `sandbox.log`, `console.log`, `jmeter.log`, `render.log`, `report.log` | Diagnostic evidence. JMeter's console summary includes warm-up. |

To confirm that automation catches regressions, run baseline with `--min-rps 9999`. This changes only the gate and should return 1 while preserving the dashboard. To rebuild a native dashboard from a measured run, use a new output directory:

```bash
java -jar "$JMETER_HOME/bin/ApacheJMeter.jar" -g repeat/load-1/measured.jtl -o rebuilt-dashboard -Jjmeter.reportgenerator.overall_granularity=1000
```

## GitHub Actions

Select **Actions → Local sandbox benchmark → Run workflow** on a branch containing the workflow once it is available on the default branch. Choose smoke, baseline or load. The [workflow](../.github/workflows/benchmark.yml) runs the selected profile with Node 22, Java 21 and Python 3.12. It verifies the JMeter download against a pinned SHA-512 checksum, tests the metric calculations and propagates the benchmark exit code. Look for the result in the run summary and download the sandbox artifact for the dashboard and JTLs. Artifacts expire after 14 days. Calibrate hosted thresholds on comparable runners before using them as required checks.

The [Jenkins stage example](ci/Jenkins.stage.example) is inactive. It needs a preinstalled JMeter distribution with JMETER_HOME, Python 3.10+, Node and Java on PATH. It uses a separate port from the existing Jenkins sandbox and runs only when RUN_BENCHMARK=true.

## Interview takeaway

Explain why a fast health response cannot establish the performance of form validation, browser rendering or database work. The client and server share one host, the handler returns constant JSON and the workload is paced. More requests per second as users increase mainly reflects additional concurrent clients. A capacity claim would require a different experiment. If a run slows down, compare p95 and p99, check the error mix and warm-up labels, then repeat on the same idle runner before diagnosing a regression.
