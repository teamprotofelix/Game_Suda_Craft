"""Real Chromium DOM/rendering smoke tests; no server required for injected mode."""
from pathlib import Path
import os, sys
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT/'index.html').read_text(encoding='utf-8')
TEST_HTML = HTML.replace("new URLSearchParams(location.search).get('test')==='1'", 'true')
CAPTURE = os.getenv('CAPTURE_DIR')

def capture(p,name):
    if CAPTURE:
        Path(CAPTURE).mkdir(parents=True,exist_ok=True)
        p.screenshot(path=str(Path(CAPTURE)/name))

def start_page(browser, width, height, touch=False, force_canvas=False, inject=True):
    p=browser.new_page(viewport={'width':width,'height':height}, device_scale_factor=1, has_touch=touch, is_mobile=touch)
    errors=[]; requests=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.on('request',lambda r: requests.append(r.url))
    if inject:
        src=TEST_HTML
        if force_canvas:
            src=src.replace("new URLSearchParams(location.search).get('renderer')!=='canvas'", 'false')
        p.set_content(src,wait_until='load')
    else:
        p.goto((ROOT/'index.html').as_uri()+'?test=1'+('&renderer=canvas' if force_canvas else ''))
    p.wait_for_function("typeof window.__sudaTest==='object' && ['Canvas 3D','WebGL 3D'].includes(document.documentElement.dataset.renderer)")
    p.wait_for_timeout(150)
    assert p.locator('#error').is_hidden(),p.locator('#error').text_content()
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'), 'horizontal overflow'
    assert p.locator('#primary').is_visible()
    return p, errors, requests

def assert_clean(p,errors,requests):
    assert not errors,errors
    assert p.locator('#error').is_hidden(),p.locator('#error').text_content()
    assert not [x for x in requests if x.startswith(('http://','https://'))],requests

def wait_mode(p,mode):
    p.wait_for_function(f"__sudaTest.game.mode==='{mode}'",timeout=5000)

def arrange(p):
    p.evaluate("""()=>{let g=__sudaTest.game;g.brain=()=>Suda.empty();g.p.x=-1.15;g.e.x=1.15;g.p.z=g.e.z=0;g.p.stun=g.e.stun=0;g.p.attack=g.e.attack=null;g.p.inv=g.e.inv=0;g.waves=[];}""")

with sync_playwright() as pw:
    opts={'args':['--enable-unsafe-swiftshader','--use-angle=swiftshader','--no-sandbox']}
    chromium=os.getenv('CHROMIUM_PATH')
    if chromium:opts['executable_path']=chromium
    browser=pw.chromium.launch(**opts)
    # Desktop: boot, attack via real keyboard, pause, all result flows and no network.
    p,errors,requests=start_page(browser,1280,900,inject=os.getenv('TEST_FILE_URL')!='1')
    print('Desktop renderer:',p.locator('#rendererStatus').inner_text())
    capture(p,'preview-title.png')
    p.locator('[data-diff=easy]').click();p.locator('#primary').click();wait_mode(p,'fight');
    p.wait_for_function("__sudaTest.game.elapsed > .15")
    x=p.evaluate('__sudaTest.game.p.x');p.keyboard.down('KeyD');p.wait_for_timeout(330);p.keyboard.up('KeyD');assert p.evaluate('__sudaTest.game.p.x')>x+.25
    arrange(p);hp=p.evaluate('__sudaTest.game.e.hp');p.keyboard.press('KeyK');p.wait_for_function(f"__sudaTest.game.e.hp < {hp}");
    capture(p,'preview-battle.png');p.wait_for_function('__sudaTest.game.p.attack===null');assert p.evaluate('__sudaTest.game.e.hp')<=hp-21
    # All four schools switch via keyboard and mouse, and new attacks run in real Chromium.
    for n,key in [(2,'tmi'),(3,'question'),(4,'explain')]:
        arrange(p);p.evaluate('__sudaTest.game.p.breath=100;__sudaTest.game.e.hp=500;__sudaTest.game.e.maxHP=500');p.keyboard.press('Digit'+str(n));assert p.locator('[data-school="'+str(n-1)+'"]').get_attribute('aria-pressed')=='true';assert p.locator('[data-slot="1"]').get_attribute('data-act')==key;p.keyboard.press('KeyK');p.wait_for_function("__sudaTest.game.p.attack?.key==="+repr(key));p.wait_for_function('__sudaTest.game.e.hp<500');capture(p,'preview-'+key+'.png');p.wait_for_function('__sudaTest.game.p.attack===null')
    p.locator('[data-school="0"]').click();assert p.locator('[data-slot="0"]').get_attribute('data-act')=='jab'
    p.keyboard.press('Escape');wait_mode(p,'paused');t=p.evaluate('__sudaTest.game.time');p.wait_for_timeout(220);assert p.evaluate('__sudaTest.game.time')==t;p.locator('#primary').click();wait_mode(p,'fight')
    # Guard, dodge, super and defeat transitions using deterministic setup with genuine input.
    arrange(p);p.evaluate("__sudaTest.game.e.hp=42;__sudaTest.game.p.focus=100;__sudaTest.game.p.breath=100;");p.keyboard.press('KeyR');wait_mode(p,'result');p.wait_for_function("!document.getElementById('overlay').hidden");assert '귀가 졌다' in p.locator('#panelTitle').inner_text();assert p.evaluate('__sudaTest.game.e.dead');p.locator('#primary').click();wait_mode(p,'fight');assert p.evaluate('__sudaTest.game.stage')==1
    arrange(p);p.evaluate("__sudaTest.game.p.hp=1;__sudaTest.game.attack(__sudaTest.game.e,'jab',__sudaTest.game.p)");wait_mode(p,'result');p.wait_for_function("!document.getElementById('overlay').hidden");assert '말문이 막혔다' in p.locator('#panelTitle').inner_text();p.locator('#primary').click();wait_mode(p,'fight');assert p.evaluate('__sudaTest.game.p.hp')==100
    # Two subsequent wins, final restart.
    for expected in range(1,12):
        assert p.evaluate('__sudaTest.game.stage')==expected;arrange(p);p.evaluate("__sudaTest.game.e.hp=1");p.keyboard.press('KeyJ');wait_mode(p,'result');p.wait_for_function("!document.getElementById('overlay').hidden");
        if expected==11:assert '수다의 달인' in p.locator('#panelTitle').inner_text();capture(p,'preview-clear.png')
        p.locator('#primary').click();wait_mode(p,'fight')
    assert p.evaluate('__sudaTest.game.stage')==0
    p.locator('#blood').click();assert p.locator('#blood').get_attribute('aria-pressed')=='false';assert not p.evaluate('__sudaTest.renderer.red')
    p.locator('#audio').click();assert p.locator('#audio').get_attribute('aria-pressed')=='false'
    assert_clean(p,errors,requests);p.close();print('PASS desktop keyboard / attack / pause / progression / defeat / restart / settings')
    # Mobile sizes: native touch, forced Canvas, no overflow, pointer attack and hold controls.
    for w,h in [(390,844),(844,390)]:
        p,errors,requests=start_page(browser,w,h,touch=True,force_canvas=True);assert p.locator('#rendererStatus').inner_text()=='Canvas 3D';p.locator('#primary').tap();wait_mode(p,'fight');p.locator('[data-school="1"]').tap();assert p.locator('[data-slot="0"]').get_attribute('data-act')=='pun';p.locator('[data-school="0"]').tap();arrange(p);hp=p.evaluate('__sudaTest.game.e.hp');p.locator('[data-act=jab]').tap();p.wait_for_function(f"__sudaTest.game.e.hp < {hp}");p.wait_for_function('__sudaTest.game.p.attack===null');
        # Browser dispatches touch pointer events to the same held-movement path.
        x=p.evaluate('__sudaTest.game.p.x');btn=p.locator('[data-hold=left]');btn.dispatch_event('pointerdown',{'pointerId':5,'pointerType':'touch','isPrimary':True,'button':0,'buttons':1});p.wait_for_timeout(220);btn.dispatch_event('pointerup',{'pointerId':5,'pointerType':'touch','isPrimary':True,'button':0,'buttons':0});assert p.evaluate('__sudaTest.game.p.x')<x-.2
        capture(p,f'preview-mobile-{w}.png');assert_clean(p,errors,requests);p.close();print(f'PASS mobile {w}x{h} touch / move / attack / layout')
    # Production build should not expose test controls with no query.
    p=browser.new_page(viewport={'width':1024,'height':768});p.set_content(HTML);p.wait_for_timeout(120);assert p.evaluate('typeof window.__sudaTest')=='undefined';assert p.locator('#error').is_hidden();p.locator('#primary').click();assert p.locator('#overlay').is_hidden();p.close();print('PASS production boot (no debug state)')
    browser.close()
