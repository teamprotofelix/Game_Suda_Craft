"""Chromium storage and round transition tests on an intercepted, local-only origin."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
HTML=(ROOT/'index.html').read_text(encoding='utf-8')
TEST_HTML=HTML.replace("new URLSearchParams(location.search).get('test')==='1'",'true')
with sync_playwright() as pw:
    opts={'args':['--no-sandbox','--enable-unsafe-swiftshader','--use-angle=swiftshader']}
    if os.getenv('CHROMIUM_PATH'):opts['executable_path']=os.environ['CHROMIUM_PATH']
    browser=pw.chromium.launch(**opts)
    context=browser.new_context(viewport={'width':1280,'height':900})
    # All requests intercepted; no actual network service is involved.
    context.route('**/*',lambda route:route.fulfill(status=200,content_type='text/html',body=TEST_HTML) if route.request.url.startswith('https://sudacraft.test/') else route.abort())
    p=context.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    mock=os.getenv('TEST_MOCK_STORAGE')=='1'
    def load(records=None):
        if mock:
            import json
            # The execution sandbox blocks navigations and origin storage. Use a browser-side
            # storage adapter to exercise application serialization and reinitialization.
            adapter='<script>const records='+json.dumps(records or {},ensure_ascii=True)+';Object.defineProperty(window,"localStorage",{configurable:true,value:{getItem:k=>Object.hasOwn(records,k)?records[k]:null,setItem:(k,v)=>records[k]=String(v)}});</script>'
            p.set_content(TEST_HTML.replace('<head>','<head>'+adapter))
        else:p.goto('https://sudacraft.test/?renderer=canvas')
    def reload_game():
        if mock:
            records=p.evaluate('({...records})');p.close();q=context.new_page();q.on('pageerror',lambda e:errors.append(str(e)));return q,records
        p.reload();return p,None
    load()
    p.wait_for_function('typeof __sudaTest!=="undefined"');p.locator('[data-diff=easy]').click();p.locator('#primary').click()
    p.wait_for_function("JSON.parse(localStorage.getItem('sudacraft.v2')).checkpoint.stage===0")
    # Save after a real K.O. and reload before clicking next round.
    p.evaluate("""()=>{const g=__sudaTest.game;g.brain=()=>Suda.empty();g.p.x=-1;g.e.x=1;g.p.z=g.e.z=0;g.e.hp=1;}""");p.keyboard.press('KeyJ')
    p.wait_for_function("JSON.parse(localStorage.getItem('sudacraft.v2')).checkpoint.stage===1")
    saved=p.evaluate("JSON.parse(localStorage.getItem('sudacraft.v2')).checkpoint")
    p,records=reload_game()
    if mock:load(records)
    p.wait_for_function('typeof __sudaTest!=="undefined"');assert p.locator('#continueGame').is_visible();assert '2관문' in p.locator('#continueGame').inner_text();p.locator('#continueGame').click()
    p.wait_for_function('__sudaTest.game.mode==="fight"');assert p.evaluate('__sudaTest.game.stage')==1;assert p.evaluate('__sudaTest.game.score')==saved['score'];assert p.evaluate('__sudaTest.game.p.hp')==100
    # Resume round 12, trigger second phase, inspect visuals and new ultimate.
    p.evaluate("""()=>{const g=__sudaTest.game;g.resumeRound({stage:11,score:9000,difficulty:'easy'});g.p.x=-1.8;g.e.x=1.8;g.p.z=g.e.z=0;g.e.hp=Math.floor(g.e.maxHP*.49);g.e.focus=100;g.ai=0;}""")
    p.wait_for_function('__sudaTest.game.phase===1');p.wait_for_function('__sudaTest.game.e.attack?.key==="debate"');p.wait_for_timeout(200)
    if os.getenv('CAPTURE_DIR'):p.screenshot(path=str(Path(os.environ['CAPTURE_DIR'])/'preview-boss.png'))
    # Test codex opens and pauses.
    p.locator('#codexToggle').click();assert p.locator('#codex').is_visible();assert p.evaluate('__sudaTest.game.mode')=='paused';assert p.locator('#codex article').count()==4;assert p.locator('#codex article>div').count()==16
    p.locator('#codexToggle').click();p.locator('#primary').click()
    # Final victory removes checkpoint, and there is no stale continue on next launch.
    p.evaluate("""()=>{const g=__sudaTest.game;g.brain=()=>Suda.empty();g.p.x=-1;g.e.x=1;g.p.z=g.e.z=0;g.p.attack=g.e.attack=null;g.p.stun=g.e.stun=0;g.p.inv=g.e.inv=0;g.p.silence=0;g.p.breath=100;g.waves=[];g.e.hp=1;}""");p.keyboard.press('Digit1');p.keyboard.press('KeyJ')
    p.wait_for_function("JSON.parse(localStorage.getItem('sudacraft.v2')).checkpoint===null")
    p,records=reload_game()
    if mock:load(records)
    p.wait_for_function('typeof __sudaTest!=="undefined"');assert p.locator('#continueGame').is_hidden();assert not errors,errors;assert p.locator('#error').is_hidden();browser.close();print('PASS checkpoint '+('serialization and mocked storage reinitialization' if mock else 'real storage reload')+' / boss phase / codex / final clear')
