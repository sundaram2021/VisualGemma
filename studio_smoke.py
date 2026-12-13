"""Optional Chromium test including a real local Kokoro render and verification."""
import threading
import time
import uvicorn
from playwright.sync_api import sync_playwright
from studio import app


def main():
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=8765,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        with sync_playwright() as p:
            browser=p.chromium.launch()
            page=browser.new_page(viewport={'width':1360,'height':840})
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto('http://127.0.0.1:8765/')
            page.wait_for_selector('#examples button')
            page.locator('#mediaState').filter(has_text='Loading').wait_for(state='hidden')
            page.screenshot(path='build/studio-preview.png')
            page.click('#plan')
            page.wait_for_selector('#chapters button')
            assert page.locator('#chapters button').count()==24
            assert 'corrected draw conditions' in page.inner_text('#source')
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.get_by_role('button',name='Fractions',exact=True).click()
            page.click('#plan')
            page.wait_for_selector('#board:visible')
            page.click('#render')
            page.get_by_text('Video ready.',exact=True).wait_for(timeout=180000)
            for name in ('movie','captions'):
                url=page.locator('#'+name).get_attribute('href')
                assert page.request.get(url).ok
            page.select_option('#style','film')
            page.click('#render')
            page.get_by_text('Video ready.',exact=True).wait_for(timeout=420000)
            for name in ('movie','captions'):
                url=page.locator('#'+name).get_attribute('href')
                assert page.request.get(url).ok
            assert not errors,errors
            browser.close()
    finally:
        server.should_exit=True
        thread.join(timeout=4)


if __name__=='__main__':
    main()
