"""Browser regression checks for all live demo workflows and presentation controls."""
import asyncio, os, json
from playwright.async_api import async_playwright
BASE=os.environ.get("BASE_URL","http://127.0.0.1:4186")
async def suite(browser,key,passed,api_count,db_count=0):
    page=await browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    await page.goto(BASE+"/#interview")
    await page.locator('[data-suite="'+key+'"]').click()
    await page.locator('#demo-speed').select_option("4")
    await page.locator('#demo-start').click()
    await page.wait_for_function("document.querySelector('#demo-summary').textContent.includes('Completed')",timeout=100000)
    summary=await page.locator('#demo-summary').inner_text()
    print(key,summary,flush=True)
    assert f"{passed} passed" in summary and "1 seeded failures" in summary and "0 unexpected failures" in summary, await page.locator("#demo-log").inner_text()
    async with page.expect_download() as d: await page.locator("#demo-export").click()
    download=await d.value
    report=json.load(open(await download.path()))
    assert report["suite"]==key
    rows=report["results"]
    api=next(r["checks"] for r in rows if r["id"]=="API-detail")
    assert len(api)==api_count and all(r["status"]=="passed" for r in api),api
    if db_count: assert len(next(r["checks"] for r in rows if r["id"]=="DB-detail"))==db_count
    async with page.expect_download() as d: await page.locator("#demo-allure").click()
    download=await d.value
    import zipfile
    with zipfile.ZipFile(await download.path()) as z:
        results=[json.loads(z.read(f)) for f in z.namelist()]
        assert len(results)==passed+1-1-(1 if db_count else 0)+api_count+db_count
        assert sum(r["status"]=="failed" for r in results)==1
    assert not errors,errors
    await page.close()
async def controls(browser):
    page=await browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
    await page.goto(BASE+"/#interview")
    await page.locator("#demo-start").click()
    await page.wait_for_function("document.querySelector('#action-type').textContent==='Navigate'")
    await page.locator("#demo-pause").click()
    await page.wait_for_timeout(1300)
    current=await page.locator("#action-title").inner_text()
    await page.wait_for_timeout(500)
    assert current==await page.locator("#action-title").inner_text()
    await page.locator("#demo-next").click()
    await page.wait_for_function("(prev)=>document.querySelector('#action-title').textContent!==prev",arg=current)
    await page.wait_for_timeout(450)
    next_action=await page.locator("#action-title").inner_text()
    await page.wait_for_timeout(800)
    assert next_action==await page.locator("#action-title").inner_text()
    assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    await page.screenshot(path='/tmp/quality-mobile-demo.png')
    await page.locator("#demo-pause").click()
    await page.wait_for_function("(prev)=>document.querySelector('#action-title').textContent!==prev",arg=next_action)
    await page.locator("#demo-stop").click()
    await page.wait_for_function("!document.querySelector('#demo-start').disabled")
    assert "Stopped" in await page.locator("#demo-summary").inner_text()
    await page.close()
    print("Pause, Next action, Resume, Stop and mobile overflow: passed",flush=True)
async def live_runner(browser):
    page=await browser.new_page(viewport={"width":1440,"height":1000})
    await page.goto(BASE+"/#runner")
    await page.locator("#runner-speed").select_option("4")
    await page.locator("#run").click()
    await page.wait_for_function("document.querySelector('#action-detail')?.textContent.includes('Sending request')")
    await page.wait_for_function("!document.querySelector('#run').disabled",timeout=30000)
    assert "9 of 9 passed" in await page.locator("#run-summary").inner_text()
    await page.close()
    print("Paced API runner: 9/9 passed",flush=True)
async def main():
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"),args=["--no-sandbox"])
        await asyncio.gather(suite(browser,"shop",7,2),suite(browser,"leave",6,3),suite(browser,"lab",6,9,4),controls(browser),live_runner(browser))
        await browser.close()
asyncio.run(main())
