# QA Automation Lab — Muzammil Patel

[![QA Automation Lab](https://github.com/Muzammil-patel019/qa-automation-lab/actions/workflows/qa.yml/badge.svg)](https://github.com/Muzammil-patel019/qa-automation-lab/actions/workflows/qa.yml)

[View workflow runs and download Allure HTML artifacts](https://github.com/Muzammil-patel019/qa-automation-lab/actions).

A separate recruiter-facing interview project demonstrating how I design, automate, execute, and report test coverage. The application under test is an original **synthetic** laboratory-order sandbox, not the real LabFlow system. No employer code, medical records, production API credentials, or production database connections are included.

## Run locally

Prerequisites: Node.js 22, Java 21, Maven 3.9+, Chrome and/or Firefox, Python 3 with Playwright (optional evidence harness).

```sh
node tools/serve.cjs
# in another terminal:
cd automation
mvn clean test -Dbrowser=chrome
mvn clean test -Dbrowser=firefox
# choose another origin with -DbaseUrl=https://...
```

Default local base URL is http://127.0.0.1:4173. Java checks include reusable Selenium Page Object Model and Cucumber/Gherkin scenarios, plus nine REST contracts using JDK HttpClient and Jackson. Selenium Manager resolves browser drivers. CI uses Chrome and Firefox matrix jobs, uploads JUnit/Cucumber reports, failure screenshots, Allure results and generated Allure HTML. A separate controlled-failure CI job runs the @seeded BDD scenario, verifies that only the intended assertion failed, checks for screenshot and Allure evidence, and publishes its own report. The deliberately failing @seeded BDD scenario is excluded from the normal matrix; run it explicitly with `mvn test -Dtest=RunCucumberTest -Dcucumber.filter.tags=@seeded` to inspect failure evidence.

## Evidence and reproducibility

```sh
pip install playwright pillow
python tools/record_evidence.py
```

Use CHROMIUM_PATH to point at a working Chromium executable and install FFmpeg. The Python harness executes Chromium UI checks and real REST calls against the local Node sandbox, captures screenshots, assembles an MP4 from actual execution frames (FFmpeg), and generates machine-readable results and Allure-compatible files. Allure CLI can display the latter with `allure serve` after extracting the result zip. This is independent of the Java test suite; it does not imply Chrome/Firefox Java CI has already passed. See the workflow for Java build status and generated reports when GitHub CI runs.

## Technical decisions

- Dedicated no-persistence sandbox. The hard-coded token and role values are public test fixtures, not a real auth service or security boundary.
- Stateless server-side validation of registration, required fields, reserved duplicate accession and workflow transitions.
- Browser-side live runner measures actual HTTP status, payload assertions and timing.
- All fixtures use names prefixed with Demo; API never saves requests.
- No access to the existing portfolio, private QA Intelligence Hub or real LabFlow.

## Interview demo and extended engineering toolkit
The public walkthrough uses a **browser-side DOM driver**, live HTTP and server-side SQL fixture checks; it does not execute Selenium on Vercel. Use the Java suite and CI for WebDriver execution. Browser execution history and illustrative defect status are local only.

- SQL: `node tools/run_db_checks.cjs` executes four SQLite assertions (Node >=22.13).
- Visual/OCR: `CHROMIUM_PATH=/path/to/chromium python tools/visual_regression.py` (Playwright, Pillow, Tesseract).
- **Performance** — Run `python3 performance/run.py --profile baseline` with `JMETER_HOME` set to Apache JMeter 5.6.3. The runner starts the isolated Node sandbox, measures latency, throughput and errors, and produces a JMeter HTML dashboard, JTL and JSON. See the [benchmark guide](performance/README.md) for load profiles and CI. The browser demo runs five separate sequential requests.
- Jenkins: the Jenkinsfile expects Java 21, Maven, Node 22, Chrome, Firefox and a shell-capable Linux agent. It archives reports and screenshots; Jenkins execution is not yet verified.
- Traceability and fixture/defect exports are available in Engineering toolkit.

### Multi-domain interview walkthrough
Select **Retail checkout**, **Employee leave**, or **Laboratory order** on the interview page. The retail and HR fixtures execute independent server-side validation at `/api/practice`; lab checks continue to use `/api/lab` and isolated SQLite. Retail tests cover discount arithmetic, expired coupons, stock and quantity boundaries, and server-derived pricing. HR tests cover inclusive date arithmetic, insufficient balances, and role/state validation. All fixture responses are stateless; no real purchases or employee records are created. Java snippets for non-lab scenarios are illustrative. The included executable Java suite remains scoped to lab registration.

The walkthrough defaults to 1× presentation speed with 0.5×, 2× and 4× options. Pause, resume, advance one action, or stop; the DOM target, expected and actual result, HTTP request/response, and execution timeline are shown. Test-stage durations include the presentation delay; HTTP latency is measured separately.

To verify all three suites and presentation controls using Chromium:
```sh
PORT=4186 node tools/serve.cjs
# in a separate terminal:
CHROMIUM_PATH=/path/to/chromium python tools/check_interview.py
```
