"""Optional Chromium UI smoke test. Requires built web export and Python Playwright."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path
from functools import partial
import os
import tempfile
from playwright.sync_api import sync_playwright, expect

dist=Path(__file__).resolve().parents[1]/'dist'
if not (dist/'index.html').is_file():
    raise SystemExit('Run npm run build:web from companion first.')
shots=Path(tempfile.mkdtemp(prefix='meowpod-ui-'))
class SPA(SimpleHTTPRequestHandler):
    def do_GET(self):
        if not Path(self.translate_path(self.path)).exists() and '.' not in self.path.rsplit('/',1)[-1]:
            self.path='/index.html'
        return super().do_GET()
    def log_message(self,*a): pass

server=ThreadingHTTPServer(('127.0.0.1',0),partial(SPA,directory=str(dist)))
Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('MEOWPOD_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
    errors=[]
    page=browser.new_page(viewport={'width':1440,'height':960},device_scale_factor=1)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console',lambda m: print('CONSOLE',m.text[:300]) if m.type=='error' else None)
    page.goto(url,wait_until='networkidle')
    expect(page.get_by_text('My MeowPod',exact=True)).to_be_visible(timeout=15000)
    expect(page.get_by_text('Disconnected',exact=True)).to_be_visible()
    page.wait_for_timeout(600)
    page.screenshot(path=str(shots/'meowpod-home-disconnected.png'))
    page.get_by_role('button',name='Try the demo',exact=True).click()
    expect(page.get_by_text('Demo · no device',exact=True)).to_be_visible()
    page.wait_for_timeout(600)
    page.screenshot(path=str(shots/'meowpod-home-desktop.png'))
    page.get_by_role('tab',name='Music',exact=True).click()
    expect(page.get_by_text('Iraaday',exact=True)).to_be_visible()
    page.wait_for_timeout(600)
    page.screenshot(path=str(shots/'meowpod-music-desktop.png'))
    page.get_by_role('button',name='Preview on MeowPod',exact=True).click()
    expect(page.get_by_text('My MeowPod',exact=True)).to_be_visible()
    page.get_by_role('tab',name='Customize',exact=True).click()
    page.get_by_role('radio',name='Preview Banana Cat',exact=True).click()
    expect(page.get_by_text('Banana Cat',exact=True).first).to_be_visible()
    page.wait_for_timeout(600)
    page.screenshot(path=str(shots/'meowpod-customize-desktop.png'))
    page.get_by_role('tab',name='Settings',exact=True).click()
    page.get_by_role('radio',name='Light',exact=True).click()
    expect(page.get_by_role('radio',name='Light',exact=True)).to_have_attribute('aria-checked','true')
    page.get_by_role('switch',name='Reduce motion',exact=True).click()
    page.wait_for_timeout(600)
    page.screenshot(path=str(shots/'meowpod-settings-light.png'))
    page.get_by_role('button',name='Diagnostics',exact=True).click()
    page.get_by_role('radio',name='Paused',exact=True).click()
    page.get_by_role('button',name='Inspect music',exact=True).click()
    expect(page.get_by_text('Paused',exact=True)).to_be_visible()
    page.get_by_role('tab',name='Settings',exact=True).click()
    page.get_by_role('button',name='Diagnostics',exact=True).click()
    page.get_by_role('radio',name='Artwork unavailable',exact=True).click()
    page.get_by_role('button',name='Inspect music',exact=True).click()
    expect(page.get_by_text('Unavailable',exact=True)).to_be_visible()
    page.get_by_role('tab',name='Settings',exact=True).click()
    page.wait_for_url('**/settings')
    expect(page.get_by_role('radio',name='Light',exact=True)).to_be_visible()
    page.reload(wait_until='networkidle')
    expect(page.get_by_role('radio',name='Light',exact=True)).to_have_attribute('aria-checked','true')
    expect(page.get_by_role('switch',name='Reduce motion',exact=True)).to_be_checked()
    page.get_by_role('radio',name='Dark',exact=True).click()
    page.get_by_role('switch',name='Reduce motion',exact=True).click()
    page.set_viewport_size({'width':390,'height':844})
    page.get_by_role('tab',name='Home',exact=True).click()
    expect(page.get_by_text('My MeowPod',exact=True)).to_be_visible()
    page.get_by_role('button',name='Try the demo',exact=True).click()
    page.wait_for_timeout(600)
    page.screenshot(path=str(shots/'meowpod-home-mobile.png'))
    page.get_by_role('tab',name='Music',exact=True).click()
    expect(page.get_by_text('Iraaday',exact=True)).to_be_visible()
    page.wait_for_timeout(600)
    page.screenshot(path=str(shots/'meowpod-music-mobile.png'))
    for tab in ['Customize','Settings','Home','Music']:
        page.get_by_role('tab',name=tab,exact=True).click()
        page.wait_for_timeout(300)
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Horizontal overflow on '+tab
    assert not errors, errors
    print('Desktop and mobile smoke passed; no page errors, theme persistence, demo routing, scenarios and overflow checks.')
    print(f'Screenshots: {shots}')
    browser.close()
server.shutdown()
