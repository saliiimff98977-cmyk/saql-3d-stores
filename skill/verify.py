"""SAQL browser check. Run from a clean, local project folder.

python verify.py                 store: catalog -> cart journey (default, strict)
python verify.py --mode viewer   single product viewer without a cart
Needs Playwright (pip install playwright) and a Chromium-based browser.
"""
import sys,os,json,re,argparse
from audit import audit,root,folder,check,MEDIA_URL
try: from playwright.sync_api import sync_playwright
except ImportError: raise SystemExit('NOT VERIFIED: Playwright is not installed (pip install playwright)')

VIEWPORTS=[(1440,900),(390,844)]
COUNT_DRAWS="""const draw=WebGL2RenderingContext.prototype.drawElements;
window.saqlDraws=new WeakMap();
WebGL2RenderingContext.prototype.drawElements=function(...args){
  const result=draw.apply(this,args);
  if(args[0]===this.TRIANGLES){
    const counts=saqlDraws.get(this.canvas)||[];
    counts.push(args[1]);if(counts.length>50000)counts.splice(0,10000);
    saqlDraws.set(this.canvas,counts)
  }
  return result
}"""
NO_WEBGL="""const get=HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext=function(type,...rest){
  return type==='webgl2'?null:get.call(this,type,...rest)}"""
# Everything the DOM currently points at, including images assembled by script.
DOM_ASSETS=r"""()=>{
  const found=[];
  for(const i of document.images) found.push(i.currentSrc||i.src);
  for(const v of document.querySelectorAll('video')) found.push(v.poster,v.currentSrc);
  for(const e of document.querySelectorAll('svg image, link[rel~="icon"]'))
    found.push(new URL(e.getAttribute('href')||'',document.baseURI).href);
  for(const e of document.querySelectorAll('*')) for(const pseudo of [null,'::before','::after']){
    const s=getComputedStyle(e,pseudo);
    for(const value of [s.backgroundImage,s.borderImageSource,s.maskImage,s.listStyleImage,s.content])
      for(const m of String(value).matchAll(/url\("((?:[^"\\]|\\.)*)"\)/g)) found.push(m[1]);
  }
  return found.filter(Boolean)}"""

class Session:
    def __init__(self,browser,size,allowed,init=()):
        self.allowed=allowed;self.errors=[];self.bad=set()
        self.width,self.height=size
        self.page=p=browser.new_page(viewport={'width':self.width,'height':self.height},reduced_motion='reduce')
        p.set_default_timeout(4500)
        p.on('pageerror',lambda e:self.errors.append(str(e)))
        p.on('request',self.request)
        p.route(re.compile(r'^https?://'),lambda route:route.abort())  # Record, never fetch.
        for script in (COUNT_DRAWS,*init): p.add_init_script(script)
        p.goto((root/'index.html').as_uri())
        p.wait_for_timeout(550)
    def request(self,r):
        url=r.url.split('?')[0].split('#')[0]
        if re.match(r'(?:https?|wss?):',url): self.bad.add(url)
        elif (r.resource_type in ['image','media'] or MEDIA_URL.search(url)) and url not in self.allowed: self.bad.add(url)
    def inspect(self):
        urls={u.split('?')[0].split('#')[0] for u in self.page.evaluate(DOM_ASSETS)}
        bad=(urls-self.allowed)|self.bad
        check(not bad,'non-native or external assets '+str(bad)[:220])
        check(not self.errors,str(self.errors))
    def view(self,selector,item):
        target=self.page.locator(selector).first
        target.wait_for(state='visible')
        target.scroll_into_view_if_needed()
        target.evaluate('img=>img.decode()')
        uri=target.evaluate('img=>img.currentSrc')
        check(uri.split('?')[0]==(folder/(item+'.png')).as_uri(),'wrong render for '+item+': '+uri[-60:])
        check(target.evaluate('i=>i.naturalWidth>0&&i.width>20&&i.height>20'),'bad thumbnail')

def hero_canvas(s,report,expected):
    p=s.page
    c=p.locator('canvas[data-saql-build="'+report['build']+'"]').first
    c.wait_for(state='visible')
    r=c.bounding_box()
    visible=max(0,min(s.width,r['x']+r['width'])-max(0,r['x']))*max(0,min(s.height,r['y']+r['height'])-max(0,r['y']))
    check(visible>.09*s.width*s.height,'live hero must be in first viewport')
    counts=c.evaluate('c=>window.saqlDraws.get(c)||[]')
    check(counts[-len(expected):]==expected,'draws differ from C++ scene')
    style=p.add_style_tag(content='*{animation-play-state:paused!important;transition:none!important}')
    before=p.screenshot()
    css=c.evaluate('c=>{const old=c.style.cssText;c.style.setProperty("opacity","0","important");return old}')
    check(p.screenshot()!=before,'hero is invisible')
    c.evaluate('(c,s)=>c.style.cssText=s',css)
    style.evaluate('s=>s.remove()')
    return c

def act(page,step):
    if 'click' in step: page.locator(step['click']).first.click()
    elif 'set' in step: page.locator(step['set']).first.fill(step['value'])
    elif 'press' in step:
        if step.get('on'): page.locator(step['on']).first.focus()
        else: page.evaluate('()=>document.activeElement?.blur()')
        page.keyboard.press(step['press'])

def store(browser,report,allowed,expected,steps):
    check(isinstance(steps,list),'store journey.json is a list; a viewer project uses --mode viewer')
    stages=[step.get('stage') for step in steps]
    check('catalog' in stages and 'cart' in stages and stages.index('catalog')<stages.index('cart'),'catalog then cart required')
    results=[]
    for size in VIEWPORTS:
        s=Session(browser,size,allowed);p=s.page
        s.inspect()
        hero_canvas(s,report,expected)
        checked=[]
        for step in steps:
            if 'click' in step:p.locator(step['click']).first.click()
            if 'wait' in step:p.locator(step['wait']).first.wait_for(state='visible')
            p.wait_for_timeout(350)
            s.inspect()
            if step.get('stage') in ['catalog','cart']:
                check(step.get('items'),'declare each expected product view')
            for item in step.get('items',[]):
                check(item!='hero' and (folder/(item+'.png')).as_uri() in allowed,'unknown SKU '+item)
                s.view('img[data-saql-view="'+item+'"]:visible',item)
            s.inspect()
            checked.append(step.get('stage','step'))
        results.append(dict(viewport=list(size),stages=checked,draws=len(expected),hero=True))
        p.close()
    return results

def viewer(browser,report,allowed,expected,journey):
    check(isinstance(journey,dict) and journey.get('mode')=='viewer','journey.json must declare "mode": "viewer"')
    live=journey.get('live',[]);fallback=journey.get('fallback',{});states=fallback.get('states',[])
    check(any(x.get('expect')=='changes' for x in live),'declare live interactions that change the canvas')
    covered={x['view']+'.png' for x in states}
    check(covered==set(report['assets']),'fallback states must cover every render; missing or unknown: '+str(covered^set(report['assets'])))
    image=fallback['image'];results=[]
    for size in VIEWPORTS:
        s=Session(browser,size,allowed);p=s.page
        s.inspect()
        c=hero_canvas(s,report,expected)
        shot=lambda:(p.wait_for_timeout(120),c.screenshot(style='*{outline:none!important}'))[1]
        for step in live:
            c.scroll_into_view_if_needed()
            before=shot();act(p,step);c.scroll_into_view_if_needed();after=shot()
            check((before!=after)==(step['expect']=='changes'),'live step did not behave as declared: '+json.dumps(step))
            s.inspect()
        frames=int(c.get_attribute('data-saql-frames'))
        c.evaluate('c=>{window.saqlLose=c.getContext("webgl2").getExtension("WEBGL_lose_context");saqlLose.loseContext()}')
        p.locator(image).first.wait_for(state='visible')
        c.wait_for(state='hidden')
        p.wait_for_timeout(100)
        p.evaluate('()=>saqlLose.restoreContext()')
        c.wait_for(state='visible')
        p.wait_for_timeout(200)
        check(int(c.get_attribute('data-saql-frames'))>frames,'no frame drawn after context restore')
        p.locator(image).first.wait_for(state='hidden')
        s.inspect();p.close()
        s=Session(browser,size,allowed,[NO_WEBGL]);p=s.page
        for state in states:
            for step in state.get('do',[]): act(p,step)
            s.view(image,state['view']);s.inspect()
        p.close()
        results.append(dict(viewport=list(size),draws=len(expected),live_steps=len(live),
                            context_restore=True,fallback_states=len(states)))
    return results

def verify(mode='store'):
    (folder/'browser.json').unlink(missing_ok=True)
    report=audit()
    allowed={(folder/k).as_uri() for k in report['assets']}
    journey=json.loads((root/'journey.json').read_text('utf8'))
    scene=json.loads((folder/'scene.js').read_text('utf8').split('=',1)[1].strip()[:-1])
    omit=json.loads((root/'views.json').read_text('utf8'))['hero'].get('omit',[])
    expected=[len(m['indices']) for m in scene['parts'] if m['id'] not in omit]
    with sync_playwright() as pw:
        channel=os.environ.get('SAQL_BROWSER') or ('msedge' if sys.platform=='win32' else None)
        b=pw.chromium.launch(channel=channel,executable_path=os.environ.get('SAQL_BROWSER_PATH'),headless=True)
        results=(viewer if mode=='viewer' else store)(b,report,allowed,expected,journey)
        b.close()
    result={'build':report['build'],'mode':mode,'triangles':report['triangles'],'checks':results}
    (folder/'browser.json').write_text(json.dumps(result,indent=2),'utf8')
    print('PASS',result)
    if mode=='viewer': print('Viewer mode: no catalog or cart was tested.')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description='SAQL browser check')
    parser.add_argument('--mode',choices=['store','viewer'],default='store')
    verify(parser.parse_args().mode)
