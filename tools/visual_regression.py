"""Capture genuine fixture screenshots and verify changed accession by pixels + OCR."""
import json, os, subprocess, time
from pathlib import Path
from datetime import datetime,timezone
from playwright.sync_api import sync_playwright,expect
from PIL import Image,ImageChops,ImageEnhance
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'site/evidence'
server=subprocess.Popen(['node',str(ROOT/'tools/serve.cjs')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    time.sleep(.5)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1100,'height':850},device_scale_factor=2)
        page.goto('http://127.0.0.1:4173/#sandbox')
        page.locator('#fill-fixture').click()
        page.locator('#register').click()
        expect(page.locator('#order-result')).to_contain_text('LAB-0042')
        box=page.locator('#order-result')
        box.screenshot(path=str(OUT/'visual-baseline.png'))
        # Deliberate DOM-only mutation for the visual regression test.
        box.evaluate("(el)=>el.textContent=el.textContent.replace('LAB-0042','LAB-0099')")
        box.screenshot(path=str(OUT/'visual-candidate.png'))
        browser.close()
    a=Image.open(OUT/'visual-baseline.png').convert('RGB')
    b=Image.open(OUT/'visual-candidate.png').convert('RGB')
    assert a.size==b.size
    diff=ImageChops.difference(a,b)
    count=sum(1 for r,g,blue in diff.getdata() if max(r,g,blue)>12)
    ratio=round(count/(a.width*a.height)*100,4)
    heat=Image.new('RGB',a.size,'#23344d')
    mask=diff.convert('L').point(lambda x:255 if x>8 else 0)
    heat.paste('#ff714c',(0,0,a.width,a.height),mask)
    heat.save(OUT/'visual-diff.png')
    def ocr(f):
        return subprocess.run(['tesseract',str(OUT/f),'stdout','--psm','7'],capture_output=True,text=True,check=True).stdout.strip()
    before=ocr('visual-baseline.png');after=ocr('visual-candidate.png')
    result={'timestamp':datetime.now(timezone.utc).isoformat(),'method':'Playwright screenshots + PIL pixel difference + Tesseract OCR','seededMutation':'LAB-0042 → LAB-0099, injected only in local fixture DOM','pixelsChanged':count,'percentChanged':ratio,'baselineOcr':before,'candidateOcr':after,'checks':[{'id':'VIS-01','status':'passed' if count>0 else 'failed','assertion':'Detect nonzero pixel difference'},{'id':'OCR-01','status':'passed' if 'LAB-0042' in before and 'LAB-0099' in after else 'failed','assertion':'Detect changed accession via OCR'}]}
    (OUT/'visual-report.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    assert all(r['status']=='passed' for r in result['checks'])
finally:
    server.terminate();server.wait()
