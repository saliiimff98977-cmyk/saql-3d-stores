"""اختبار سلوك متجر «مَدى العطر» في متصفح حقيقي (Chromium بلا واجهة).

python docs/mada/test_store.py            يشغّل الفحوص
python docs/mada/test_store.py --shots    ويحدّث لقطات docs/mada
يحتاج: playwright==1.63.0 وبناءً سابقاً في stores/mada-al-itr/generated.
"""
import io, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parent
PAGE = (DOCS.parents[1] / 'stores/mada-al-itr/index.html').as_uri()
SHOTS = '--shots' in sys.argv
results = []

def check(name, ok, detail=''):
    results.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''))

def pixels(page, settle=900):
    page.wait_for_timeout(settle)
    return page.locator('#stage').screenshot(style='.toast,.tools{visibility:hidden!important}')

def bbox(page):
    """مستطيل الأعمدة والصفوف التي رسمتها القنينة فعلاً (من قناة alpha للوحة)."""
    return page.evaluate("""() => new Promise(done => {
      const c = document.querySelector('#bottle');
      dispatchEvent(new Event('resize'));
      c.style.width = c.style.width;
      requestAnimationFrame(() => {
        const r = c.getBoundingClientRect(), s = document.querySelector('#stage').getBoundingClientRect();
        const gl = c.getContext('webgl2'), W = c.width, H = c.height;
        document.querySelector('#bottle').dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowLeft'}));
        document.querySelector('#bottle').dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowRight'}));
        requestAnimationFrame(() => {
          const d = new Uint8Array(W * H * 4);
          gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, d);
          let x0 = W, x1 = 0, y0 = H, y1 = 0;
          for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (d[(y * W + x) * 4 + 3]) {
            x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, H - 1 - y); y1 = Math.max(y1, H - 1 - y);
          }
          const k = r.height / H;
          done({left: r.left - s.left + x0 * k, right: r.left - s.left + x1 * k,
                top: r.top - s.top + y0 * k, bottom: r.top - s.top + y1 * k, stageW: s.width, stageH: s.height});
        });
      });
    })""")

def text(page, selector):
    return page.locator(selector).inner_text().strip()

def open_page(browser, errors, **options):
    context = browser.new_context(**options)
    page = context.new_page()
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    page.on('requestfailed', lambda r: errors.append('request failed ' + r.url))
    page.on('request', lambda r: r.url.startswith('http') and errors.append('network ' + r.url))
    page.goto(PAGE)
    page.wait_for_timeout(1800)
    return context, page

def shot(page, name, **kw):
    if SHOTS:
        page.wait_for_timeout(900)
        page.screenshot(path=DOCS / (name + '.png'), **kw)

def desktop(browser):
    errors = []
    context, page = open_page(browser, errors, viewport={'width': 1440, 'height': 900})
    check('desktop: WebGL 2 live', not page.locator('#stage.no3d').count() and
          int(page.locator('#bottle').get_attribute('data-saql-frames')) > 0)
    check('desktop: no horizontal overflow', page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
    check('desktop: Arabic fonts loaded', page.evaluate('[...document.fonts].filter(f=>f.status==="loaded").length>=4'))
    shot(page, 'desktop-oud')
    base = pixels(page)
    box = page.locator('#stage').bounding_box()
    cx, cy = box['x'] + box['width'] / 2, box['y'] + box['height'] * .5

    page.mouse.move(cx, cy); page.mouse.down(); page.mouse.move(cx + 220, cy, steps=8); page.mouse.up()
    rotated = pixels(page)
    check('rotate by mouse drag changes the render', rotated != base)
    check('drag does not toggle the cap', page.locator('#capbtn').get_attribute('aria-pressed') == 'false')
    shot(page, 'desktop-rotated')
    page.click('#reset'); pixels(page, 1200)

    closed = bbox(page)
    check('closed bottle is fully inside the stage', closed['top'] >= 0 and closed['bottom'] <= closed['stageH'], closed)
    page.click('#zoomin'); page.wait_for_timeout(1200); zoomed = bbox(page)
    grow = (zoomed['right'] - zoomed['left']) / (closed['right'] - closed['left'])
    check('zoom in enlarges the bottle', 1.2 < grow < 1.4, f'x{grow:.2f}')
    for _ in range(4):
        if page.locator('#zoomin').is_enabled(): page.click('#zoomin')
    check('zoom is capped', page.locator('#zoomin').is_disabled())
    page.click('#reset'); page.wait_for_timeout(1500)

    page.mouse.click(cx, cy); page.wait_for_timeout(1400)
    check('tap on bottle opens the cap', text(page, '#capbtn') == 'أغلق الغطاء')
    opened = bbox(page)
    check('open cap stays inside the stage', opened['top'] >= 0 and opened['top'] < closed['top'] + 5, opened['top'])
    shot(page, 'desktop-cap-open')
    page.click('#capbtn'); page.wait_for_timeout(1200)
    check('cap closes again', text(page, '#capbtn') == 'افتح الغطاء' and abs(bbox(page)['top'] - closed['top']) < 6)

    page.click('#explode'); page.wait_for_timeout(1600)
    exploded = bbox(page)
    check('exploded view fits the stage', exploded['top'] >= 0 and exploded['bottom'] <= exploded['stageH'], exploded)
    shot(page, 'desktop-exploded')
    seen = []
    for part in ['cap', 'head', 'collar', 'tube', 'body', 'heel']:
        page.click(f'[data-part={part}]'); seen.append(pixels(page, 1100))
        check(f'part "{part}": highlighted and described', len(text(page, '#partnote')) > 10)
        if part == 'head': shot(page, 'desktop-part-head')
    check('each part gives a different close-up', len(set(seen)) == 6)
    page.click('#explode'); page.wait_for_timeout(1500)
    check('reassembly returns to closed bottle', page.locator('#parts').is_hidden() and abs(bbox(page)['top'] - closed['top']) < 6)

    looks = {}
    for scent, price100, price50 in [('oud', '44.000', '28.500'), ('luban', '34.500', '22.000'), ('ward', '37.500', '24.500')]:
        page.click(f'#s-{scent}'); looks[scent] = pixels(page, 1200)
        check(f'{scent}: price and theme follow the choice', price100 in text(page, '#price') and price50 in text(page, '#p50')
              and page.evaluate('document.documentElement.dataset.scent') == scent)
        if scent != 'oud': shot(page, 'desktop-' + scent)
    check('three scents render three different bottles', len(set(looks.values())) == 3)

    page.focus('#bottle'); before = pixels(page)
    page.keyboard.press('ArrowLeft'); after = pixels(page)
    check('keyboard: arrow rotates', before != after)
    page.keyboard.press('Space'); page.wait_for_timeout(1000)
    check('keyboard: space opens the cap', text(page, '#capbtn') == 'أغلق الغطاء')
    page.keyboard.press('Home'); page.wait_for_timeout(1000)
    check('keyboard: Home resets', text(page, '#capbtn') == 'افتح الغطاء')
    page.focus('#s-ward'); page.keyboard.press('ArrowLeft')
    check('keyboard: scent radios move (RTL, wraps)', page.locator('#s-oud').get_attribute('aria-checked') == 'true')

    # 100 ml مقابل 50 ml
    page.wait_for_timeout(1000); big = bbox(page)
    page.click('.sizes label:first-of-type'); page.wait_for_timeout(1200); small = bbox(page)
    ratio = (small['bottom'] - small['top']) / (big['bottom'] - big['top'])
    check('50 ml looks smaller than 100 ml', .8 < ratio < .9, f'{ratio:.2f}')
    check('50 ml price', text(page, '#price').startswith('28.500'))

    # السلة: 2×(عود 50) + 1×(لبان 100) = 91.500
    page.click('#add'); page.click('#add')
    page.click('#s-luban'); page.click('.sizes label:last-of-type'); page.click('#add')
    check('badge counts units', text(page, '#count') == '3')
    check('toast announces the addition', 'لبان' in text(page, '#toast') and page.locator('#toast.show').count() == 1)
    page.click('#cartlink'); page.wait_for_timeout(1000)
    check('two cart lines for two combinations', page.locator('.line').count() == 2)
    check('total 2×28.500 + 34.500 = 91.500', text(page, '#total').startswith('91.500'), text(page, '#total'))
    shot(page, 'desktop-cart')
    page.click('[data-key="oud-50"] [data-act=more]')
    check('plus: total 120.000, 4 units', text(page, '#total').startswith('120.000') and text(page, '#count') == '4')
    page.click('[data-key="oud-50"] [data-act=less]')
    check('minus: total back to 91.500', text(page, '#total').startswith('91.500'))
    check('quantity floor: minus disabled at 1', page.locator('[data-key="luban-100"] [data-act=less]').is_disabled())
    page.reload(); page.wait_for_timeout(1500)
    check('cart survives reload', text(page, '#count') == '3' and text(page, '#total').startswith('91.500'))
    page.click('[data-key="oud-50"] [data-act=remove]')
    check('remove line: 34.500, 1 unit', text(page, '#total').startswith('34.500') and text(page, '#count') == '1')
    page.click('#review')
    check('review states that nothing is sent or paid', 'لم يُرسل شيء' in text(page, '#reviewbox') and '34.500' in text(page, '#reviewbox'))
    page.click('[data-key="luban-100"] [data-act=remove]')
    check('empty cart state', page.locator('#empty').is_visible() and page.locator('#sum').is_hidden() and text(page, '#count') == '0')

    page.evaluate('localStorage.setItem("mada-cart-v1", \'[{"scent":"x","size":7,"qty":999},{"scent":"oud","size":50,"qty":2}]\')')
    page.reload(); page.wait_for_timeout(1200)
    check('tampered storage is filtered', text(page, '#count') == '2')
    for _ in range(12): page.click('#s-oud'); page.click('.sizes label:first-of-type'); page.click('#add')
    check('quantity ceiling is 9', text(page, '#count') == '9' and 'الحد' in text(page, '#toast'))
    page.evaluate('localStorage.clear()')

    page.evaluate('scrollTo(0,0)')
    page.evaluate('window.lose=document.querySelector("#bottle").getContext("webgl2").getExtension("WEBGL_lose_context");lose.loseContext()')
    page.wait_for_timeout(600)
    check('context lost: C++ still image shown', page.locator('#fallback').is_visible() and page.locator('#bottle').is_hidden())
    page.evaluate('lose.restoreContext()'); page.wait_for_timeout(1200)
    check('context restored: live view returns', page.locator('#bottle').is_visible() and page.locator('#fallback').is_hidden())
    check('desktop: no errors, no network requests', not errors, errors[:4])
    context.close()

def mobile(browser):
    errors = []
    device = dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    context, page = open_page(browser, errors, **device)
    check('mobile 390: no horizontal overflow', page.evaluate('document.documentElement.scrollWidth<=390'))
    price = page.locator('#price').bounding_box(); add = page.locator('#add').bounding_box()
    check('mobile: price and add are on the first screen', price['y'] + price['height'] <= 844 and add['y'] + add['height'] <= 844)
    picker = page.locator('#s-oud').bounding_box()
    check('mobile: scent picker is on the first screen above the buy bar', picker['y'] + picker['height'] <= add['y'], picker)
    small = page.evaluate("""[...document.querySelectorAll('button:not([hidden]),.cartlink,.sizes label')]
        .filter(e=>e.offsetParent||e.closest('.buybar')).map(e=>{const r=e.getBoundingClientRect();return [e.textContent.trim().slice(0,12),Math.round(r.width),Math.round(r.height)]})
        .filter(([t,w,h])=>w&&(w<36||h<36))""")
    check('mobile: tap targets are at least 36px', not small, small)
    shot(page, 'mobile-oud')

    cdp = context.new_cdp_session(page)
    def touch(kind, points):
        cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': x, 'y': y, 'id': i} for i, (x, y) in enumerate(points)]})
    def swipe(x0, y0, x1, y1, steps=8):
        touch('touchStart', [(x0, y0)])
        for n in range(1, steps + 1):
            touch('touchMove', [(x0 + (x1 - x0) * n / steps, y0 + (y1 - y0) * n / steps)])
        touch('touchEnd', [])

    before = pixels(page)
    swipe(120, 180, 300, 182); after = pixels(page)
    check('touch: horizontal swipe rotates', before != after and page.locator('#capbtn').get_attribute('aria-pressed') == 'false')
    y0 = page.evaluate('scrollY')
    swipe(195, 260, 195, 80); page.wait_for_timeout(900)
    check('touch: vertical swipe on the bottle scrolls the page', page.evaluate('scrollY') > y0 + 50, page.evaluate('scrollY'))
    page.evaluate('scrollTo(0,0)'); page.click('#reset'); page.wait_for_timeout(1200)

    one = bbox(page)
    touch('touchStart', [(160, 190), (230, 190)])
    for d in range(1, 9): touch('touchMove', [(160 - 5 * d, 190), (230 + 5 * d, 190)])
    touch('touchEnd', []); page.wait_for_timeout(1400)
    two = bbox(page)
    check('touch: pinch zooms in', two['right'] - two['left'] > (one['right'] - one['left']) * 1.2)
    check('touch: pinch does not toggle the cap', page.locator('#capbtn').get_attribute('aria-pressed') == 'false')
    page.click('#reset'); page.wait_for_timeout(1400)

    page.touchscreen.tap(195, 200); page.wait_for_timeout(1400)
    check('touch: tap opens the cap', page.locator('#capbtn').get_attribute('aria-pressed') == 'true')
    top = bbox(page)['top']
    check('mobile: lifted cap stays below the header', top >= 50, round(top))
    shot(page, 'mobile-cap-open')
    page.click('#explode'); page.wait_for_timeout(1500)
    b = bbox(page)
    check('mobile: exploded view fits', b['top'] >= 0 and b['bottom'] <= b['stageH'], b)
    shot(page, 'mobile-exploded')
    page.click('#explode')
    for scent in ['luban', 'ward']:
        page.click(f'#s-{scent}'); shot(page, 'mobile-' + scent)
    page.click('.sizes label:first-of-type'); page.click('#add')
    check('mobile: add updates badge', text(page, '#count') == '1')
    page.click('#cartlink'); page.wait_for_timeout(900)
    check('mobile: cart shows ward 50 at 24.500', 'ورد' in text(page, '.line') and text(page, '#total').startswith('24.500'))
    check('mobile cart: no horizontal overflow', page.evaluate('document.documentElement.scrollWidth<=390'))
    shot(page, 'mobile-cart')
    check('mobile: no errors, no network requests', not errors, errors[:4])
    context.close()

def fallbacks(browser):
    errors = []
    context = browser.new_context(viewport={'width': 390, 'height': 844})
    context.add_init_script("""const g=HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext=function(t,...r){return t==='webgl2'?null:g.call(this,t,...r)}""")
    page = context.new_page()
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(PAGE); page.wait_for_timeout(1000)
    check('no WebGL: still image and notice', page.locator('#fallback').is_visible() and 'غير متاح' in text(page, '#hint'))
    check('no WebGL: 3D-only tools hidden', page.locator('#explode').is_hidden() and page.locator('#zoomin').is_hidden())
    page.click('#s-ward'); page.click('#capbtn')
    check('no WebGL: open cap still works', page.locator('#fallback').get_attribute('src') == 'generated/ward-open.png'
          and page.locator('#fallback').evaluate('i=>i.complete&&i.naturalWidth>0'))
    page.click('#add')
    check('no WebGL: purchase still works', text(page, '#count') == '1')
    shot(page, 'mobile-no-webgl')
    check('no WebGL: no page errors', not errors, errors[:4])
    context.close()

    context = browser.new_context(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce')
    page = context.new_page(); page.goto(PAGE); page.wait_for_timeout(600)
    page.click('#explode'); page.wait_for_timeout(60)
    one = page.locator('#stage').screenshot(); page.wait_for_timeout(700)
    check('reduced motion: state changes without animation', one == page.locator('#stage').screenshot())
    context.close()

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for run in (desktop, mobile, fallbacks):
        run(browser)
    browser.close()
print(f'\n{sum(results)}/{len(results)} checks passed')
sys.exit(0 if all(results) else 1)
