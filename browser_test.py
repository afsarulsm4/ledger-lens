"""Run a real Chromium UI over an in-process FastAPI transport."""
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from test_system import app,csv,TestClient
from fixtures import workbook

with TestClient(app) as backend, sync_playwright() as p:
    browser=p.chromium.launch(slow_mo=550)
    context=browser.new_context(record_video_dir='data/videos',record_video_size={'width':1280,'height':850},viewport={'width':1280,'height':850})
    page=context.new_page()
    def handle(route):
        req=route.request
        url=urlsplit(req.url)
        if url.hostname!='workspace.test':
            route.abort()
            return
        headers={k:v for k,v in req.headers.items() if k in ('content-type','authorization')}
        resp=backend.request(req.method,url.path+'?'+url.query,content=req.post_data_buffer,headers=headers)
        route.fulfill(status=resp.status_code,body=resp.content,content_type=resp.headers.get('content-type','text/plain'))
    page.route('**/*',handle)
    page.goto('http://workspace.test/')
    page.get_by_placeholder('Access token').fill('test-only')
    page.get_by_text('Open workspace').click()
    page.locator('[type=file]').set_input_files([
        {'name':'april.csv','mimeType':'text/csv','buffer':csv.replace(b'INV123',b'INV00000').replace(b'110',b'120')},
        {'name':'ledger.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':workbook()}])
    page.get_by_text('Upload files').click()
    expect(page.get_by_text('completed',exact=False)).to_have_count(2,timeout=20000)
    for name in ['ledger.xlsx','april.csv']: page.get_by_label('Compare '+name).check()
    compare=page.get_by_text('Compare selected',exact=False)
    compare.click()
    expect(page.locator('pre').first).to_contain_text('conflict')
    page.get_by_text('april.csv',exact=True).click()
    page.get_by_text('Source 1',exact=True).click()
    expect(page.locator('details')).to_contain_text('INV00000')
    page.locator('[name=total]').fill('110')
    page.get_by_placeholder('Reason for correction').fill('Verified against ledger')
    page.get_by_text('Save correction').click()
    expect(page.locator('h3')).to_contain_text('Revision 2')
    compare.click()
    expect(page.locator('pre').first).to_contain_text('"matched"')
    page.locator('[name=query]').fill('INV00000')
    page.get_by_role('button',name='Search',exact=True).click()
    expect(page.locator('article')).to_have_count(2)
    page.wait_for_timeout(1000)
    video=page.video
    context.close()
    video.save_as('walkthrough.webm')
    browser.close()
    print('Browser workflow passed')
