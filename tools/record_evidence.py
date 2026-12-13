"""Execute actual browser and API checks; no production services involved."""
import json, os, subprocess, tempfile, time, urllib.request, urllib.error, uuid, zipfile
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright, expect
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "site" / "evidence"
OUTPUT.mkdir(exist_ok=True)
BASE = "http://127.0.0.1:4173"
TOKEN = "synthetic-recruiter-demo"
ORDER = {"patient":"Demo Alex", "accession":"LAB-0042", "test":"CBC"}
results = []
frames = []
tmp = tempfile.TemporaryDirectory()
frame_dir = Path(tmp.name)
server = subprocess.Popen(["node",str(ROOT/"tools/serve.cjs")],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def request(action, data=None, auth=True):
    headers = {"Content-Type":"application/json"}
    if auth: headers["Authorization"] = "Bearer " + TOKEN
    req=urllib.request.Request(BASE+"/api/lab?action="+action,headers=headers,data=None if data is None else json.dumps(data).encode())
    try:
        with urllib.request.urlopen(req,timeout=6) as r: return r.status,json.load(r)
    except urllib.error.HTTPError as e: return e.code,json.load(e)
def record(id,name,fn,browser="HTTP contract",expected_failure=False):
    start = time.time()
    detail = "Assertion satisfied."; status = "passed"
    try: fn()
    except Exception as e: status="failed";detail=("Intentional seeded assertion failure. " if expected_failure else "")+str(e)[:450]
    results.append(dict(id=id,name=name,status=status,durationMs=round((time.time()-start)*1000),browser=browser,detail=detail,start=int(start*1000),stop=int(time.time()*1000)))
    print(f"{id} {status}: {name}", flush=True)
def snapshot(page, name=None, frame=True):
    if name: page.screenshot(path=str(OUTPUT/name),animations="disabled",full_page=False)
    if frame:
        f=frame_dir/f"frame-{len(frames):03d}.png"
        page.screenshot(path=str(f),animations="disabled",full_page=False)
        with Image.open(f) as img: img.resize((960,600),Image.Resampling.LANCZOS).convert("RGB").save(f)
        frames.append(f)
def api_case(action, data, auth, status, check):
    actual,payload=request(action,data,auth)
    assert actual==status, f"Expected {status}; got {actual}"
    assert check(payload), f"Response assertion failed: {payload}"
try:
    for _ in range(50):
        try:
            if request("health")[0]==200: break
        except OSError: time.sleep(.1)
    else: raise RuntimeError("Local sandbox unavailable")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        page=browser.new_page(viewport={"width":1440,"height":900},device_scale_factor=1)
        page.goto(BASE)
        snapshot(page)
        def form(patient, accession, test):
            page.goto(BASE+"/#sandbox")
            page.locator("#patient").fill(patient)
            page.locator("#accession").fill(accession)
            page.locator("#test").select_option(test)
            page.locator("#register").click()
        def valid():
            form("Demo Alex","LAB-0042","CBC")
            expect(page.locator("#order-result")).to_contain_text("Registered",timeout=5000)
            expect(page.locator("#order-result")).to_contain_text("LAB-0042")
            snapshot(page,"passed.png")
        def invalid():
            form("Invalid","LAB-0042","CBC")
            expect(page.locator("#order-result")).to_contain_text("Validation failed")
            expect(page.locator("#patient-error")).to_contain_text("synthetic")
            snapshot(page)
        def duplicate():
            form("Demo Alex","LAB-0001","CBC")
            expect(page.locator("#order-result")).to_contain_text("Duplicate accession")
            snapshot(page)
        def responsive():
            mobile=browser.new_page(viewport={"width":393,"height":852},device_scale_factor=1,is_mobile=True,has_touch=True)
            try:
                mobile.goto(BASE+"/#sandbox")
                expect(mobile.locator("#order-form")).to_be_visible()
                mobile.locator("#fill-fixture").click()
                mobile.locator("#register").click()
                expect(mobile.locator("#order-result")).to_contain_text("Registered")
                assert mobile.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                snapshot(mobile,"mobile.png",False)
            finally: mobile.close()
        def seeded():
            form("Demo Alex","LAB-0042","CBC")
            expect(page.locator("#order-result")).to_contain_text("Registered")
            snapshot(page,"failed.png")
            expected="INJECTED EXPECTATION"
            actual=page.locator("#order-result").inner_text()
            assert expected in actual, f"Expected {expected!r}, actual {actual!r}"
        for i,n,fn in [("UI-01","Register valid fixture",valid),("UI-02","Reject invalid patient",invalid),("UI-03","Reject duplicate accession",duplicate),("UI-04","Responsive registration",responsive)]:
            record(i,n,fn,"Chromium via Playwright")
        record("REG-01","Seeded screenshot assertion",seeded,"Chromium via Playwright",True)
        cases=[
          ("API-01","Health contract","health",None,False,200,lambda x:x["status"]=="ok" and x["persistence"] is False),
          ("API-02","Catalogue schema","catalog",None,False,200,lambda x:len(x["tests"])==3 and x["tests"][0]["code"]=="CBC"),
          ("API-03","Unauthorized request","order",ORDER,False,401,lambda x:x["error"]=="UNAUTHORIZED"),
          ("API-04","Valid order","order",ORDER,True,201,lambda x:x["order"]["accession"]=="LAB-0042" and x["order"]["status"]=="Registered"),
          ("API-05","Required fields","order",{"patient":"","accession":"","test":""},True,422,lambda x:len(x["errors"])==3),
          ("API-06","Duplicate accession","order",{**ORDER,"accession":"LAB-0001"},True,409,lambda x:x["error"]=="DUPLICATE_ACCESSION"),
          ("API-07","Role validation","approve",{"role":"Reception","status":"Completed"},True,403,lambda x:x["error"]=="FORBIDDEN"),
          ("API-08","Invalid transition","approve",{"role":"Reviewer","status":"Registered"},True,409,lambda x:x["error"]=="INVALID_TRANSITION"),
          ("API-09","Approve completed","approve",{"role":"Reviewer","status":"Completed"},True,200,lambda x:x["status"]=="Approved")
        ]
        for i,n,action,data,auth,status,check in cases:record(i,n,lambda:api_case(action,data,auth,status,check))
        # Also exercise the public interactive runner itself.
        page.goto(BASE+"/#runner")
        page.locator("#run").click()
        expect(page.locator("#run-summary")).to_have_text("9 of 9 passed",timeout=10000)
        snapshot(page,"runner.png")
        browser.close()
    expected=[r for r in results if r["id"]!="REG-01"]
    assert all(r["status"]=="passed" for r in expected), "Unexpected test failure"
    assert len(expected)==13 and [r["status"] for r in results if r["id"]=="REG-01"]==["failed"]
    report={"timestamp":datetime.now(timezone.utc).isoformat(),"browser":"Chromium (Playwright) + HTTP contracts","results":results}
    (OUTPUT/"results.json").write_text(json.dumps(report,indent=2))
    # Allure-compatible schema; evidence generated by actual checks above.
    with zipfile.ZipFile(OUTPUT/"allure-results.zip","w",zipfile.ZIP_DEFLATED) as z:
        for r in results:
            uid=str(uuid.uuid4())
            attachments=[]
            if r["id"] in ("UI-01","REG-01","UI-04"):
                file={"UI-01":"passed.png","REG-01":"failed.png","UI-04":"mobile.png"}[r["id"]]
                target=uid+"-attachment.png"; z.write(OUTPUT/file,target)
                attachments.append({"name":file,"source":target,"type":"image/png"})
            raw=dict(uuid=uid,historyId=r["id"],name=r["name"],fullName=r["id"]+" "+r["name"],status=r["status"],statusDetails={"message":r["detail"]},stage="finished",start=r["start"],stop=r["stop"],labels=[{"name":"suite","value":"Synthetic QA Automation Lab"},{"name":"framework","value":"Playwright + HTTP"}],attachments=attachments)
            z.writestr(uid+"-result.json",json.dumps(raw))
    concat=frame_dir/"concat.txt"
    concat.write_text("".join("file '"+str(f)+"'\nduration 1.5\n" for f in frames)+"file '"+str(frames[-1])+"'\n")
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",str(concat),"-c:v","libx264","-pix_fmt","yuv420p","-crf","33","-r","12","-movflags","+faststart",str(OUTPUT/"execution.mp4")],check=True)
    print(f"Executed: {len(results)} · {len(expected)} pass · 1 intentional fail · evidence saved")
finally:
    server.terminate();server.wait(timeout=5);tmp.cleanup()
