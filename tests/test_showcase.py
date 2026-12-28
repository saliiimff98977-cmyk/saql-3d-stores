"""Behaviour and layout of the example showcase page, on desktop and phones."""
import base64, unittest
from helpers import Project, have_playwright

SIZES = {'desktop': (1440, 900), 'phone': (390, 844), 'small phone': (320, 568)}
NO_WEBGL = """const get=HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext=function(t,...r){return t==='webgl2'?null:get.call(this,t,...r)}"""
# Rows of the canvas that hold the model, as fractions of its height.
MODEL_ROWS = """() => {
  draw();
  const c = document.querySelector('#product'), gl = c.getContext('webgl2');
  const px = new Uint8Array(c.width * c.height * 4);
  gl.readPixels(0, 0, c.width, c.height, gl.RGBA, gl.UNSIGNED_BYTE, px);
  let low = -1, high = -1, side = false;
  for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) if (px[4 * (y * c.width + x) + 3]) {
    if (low < 0) low = y;
    high = y; if (x === 0 || x === c.width - 1) side = true;
  }
  return {top: 1 - (high + 1) / c.height, bottom: 1 - low / c.height, side};
}"""
# Text rectangles with their color; the page is then photographed with text hidden.
TEXTS = """() => [...document.querySelectorAll('h1, h1 small, h2, output, p, button .name, .lift span, .tools button#reset, .segment button, bdi')]
  .filter(e => e.offsetParent && e.textContent.trim() && !e.closest('.keys'))
  .map(e => { const range = document.createRange(); range.selectNodeContents(e);
    const r = range.getBoundingClientRect(), s = getComputedStyle(e);
    return {text: e.textContent.trim().slice(0, 30), color: s.color, size: parseFloat(s.fontSize), bold: +s.fontWeight >= 700,
            x: r.x, y: r.y + scrollY, w: r.width, h: r.height}; })"""
CONTRAST = """async ([png, items]) => {
  const image = new Image(); image.src = 'data:image/png;base64,' + png; await image.decode();
  const c = document.createElement('canvas'); c.width = image.width; c.height = image.height;
  const g = c.getContext('2d'); g.drawImage(image, 0, 0);
  const lum = ([r, gr, b]) => [r, gr, b].map(v => v / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
    .reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0);
  return items.map(t => {
    const data = g.getImageData(t.x, t.y, Math.max(1, t.w), Math.max(1, t.h)).data;
    const ink = lum(t.color.match(/[\\d.]+/g).slice(0, 3).map(Number));
    let worst = 99;
    for (let i = 0; i < data.length; i += 4) {
      const paper = lum([data[i], data[i + 1], data[i + 2]]);
      worst = Math.min(worst, (Math.max(ink, paper) + .05) / (Math.min(ink, paper) + .05));
    }
    return {text: t.text, ratio: worst, need: t.size >= 24 || (t.bold && t.size >= 18.66) ? 3 : 4.5};
  });
}"""

@unittest.skipUnless(have_playwright(), 'Playwright is not installed: showcase page NOT verified')
class Showcase(Project):
    def setUp(self):
        super().setUp()
        from playwright.sync_api import sync_playwright
        self.pw = sync_playwright().start(); self.addCleanup(self.pw.stop)
        self.browser = self.pw.chromium.launch(); self.addCleanup(self.browser.close)
        self.errors = []

    def open(self, size=(1440, 900), init=None, motion='reduce', **options):
        page = self.browser.new_page(viewport={'width': size[0], 'height': size[1]}, reduced_motion=motion, **options)
        page.on('pageerror', lambda e: self.errors.append(str(e)))
        if init: page.add_init_script(init)
        page.goto((self.root / 'index.html').as_uri())
        page.wait_for_load_state('load')
        page.wait_for_timeout(300)
        return page

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_no_sideways_scroll_and_targets_are_large_enough(self):
        for label, size in SIZES.items():
            with self.subTest(label):
                page = self.open(size)
                self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), size[0])
                small = page.evaluate("""() => [...document.querySelectorAll('button, input')]
                  .map(e => [e.id, e.getBoundingClientRect()]).filter(([, r]) => r.width < 44 || r.height < 44)
                  .map(([id, r]) => id + ' ' + r.width + 'x' + r.height)""")
                self.assertEqual(small, [])

    def test_text_contrast_against_the_painted_page(self):
        for label, size in SIZES.items():
            with self.subTest(label):
                page = self.open(size)
                items = page.evaluate(TEXTS)
                page.add_style_tag(content='*{color:transparent!important;text-decoration:none!important;transition:none!important}')
                shot = base64.b64encode(page.screenshot(full_page=True)).decode()
                results = page.evaluate(CONTRAST, [shot, items])
                self.assertGreater(len(results), 10)
                self.assertEqual([f"{r['text']}: {r['ratio']:.2f}" for r in results if r['ratio'] < r['need']], [])

    def test_whole_lamp_is_visible_above_the_buttons(self):
        for label, size in SIZES.items():
            for amount in ('0', '0.5', '1'):
                with self.subTest(label, lift=amount):
                    page = self.open(size)
                    page.locator('#open').fill(amount)
                    rows = page.evaluate(MODEL_ROWS)
                    stage = page.locator('#product').bounding_box()
                    tools = page.locator('#reset').bounding_box()
                    self.assertGreater(rows['top'], 0)
                    self.assertFalse(rows['side'])
                    self.assertLess(rows['bottom'] * stage['height'] + stage['y'], tools['y'] + 1)

    def test_dragging_the_rail_lifts_the_shade(self):
        page = self.open()
        rail = page.locator('#open').bounding_box()
        x = rail['x'] + rail['width'] / 2
        page.mouse.move(x, rail['y'] + rail['height'] - 6); page.mouse.down()
        page.mouse.move(x, rail['y'] + 2, steps=8); page.mouse.up()
        self.assertEqual(page.locator('#open').input_value(), '1')
        self.assertEqual(page.locator('#state-name').inner_text(), 'مرفوع')
        self.assertEqual(page.get_attribute('#state-open', 'aria-pressed'), 'true')

    def test_keyboard_chooses_color_and_state_in_visual_order(self):
        page = self.open()
        order = []
        for _ in range(12):
            page.keyboard.press('Tab')
            order.append(page.evaluate('document.activeElement.id'))
        expected = ['product', 'open', 'turn-right', 'reset', 'turn-left', 'cream', 'green', 'crimson',
                    'state-closed', 'state-open']
        self.assertEqual([x for x in order if x in expected][:10], expected)
        page.focus('#green'); page.keyboard.press('Enter')
        self.assertEqual(page.locator('#color-name').inner_text(), 'أخضر')
        self.assertEqual(page.get_attribute('#green', 'aria-pressed'), 'true')
        self.assertEqual(page.evaluate("getComputedStyle(document.querySelector('#stage')).getPropertyValue('--wall')"), '#c3c9b2')

    def test_lift_animates_unless_motion_is_reduced(self):
        page = self.open(motion='no-preference')
        page.click('#state-open')
        page.wait_for_function("(v => v > 0 && v < 1)(+document.querySelector('#open').value)", timeout=2000)
        page.wait_for_function("document.querySelector('#open').value === '1'", timeout=3000)
        page = self.open()
        self.assertEqual(page.evaluate("document.querySelector('#state-open').click(), document.querySelector('#open').value"), '1')

    def test_touch_drag_turns_the_lamp(self):
        context = self.browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
        page = context.new_page(); page.goto((self.root / 'index.html').as_uri())
        box = page.locator('#product').bounding_box()
        cdp = context.new_cdp_session(page)
        x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
        before = page.evaluate('yaw')
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
        for step in range(1, 8):
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x + step * 15, 'y': y}]})
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        page.wait_for_function(f'yaw > {before} + .3', timeout=3000)

    def test_without_webgl_the_controls_still_change_the_native_image(self):
        page = self.open((390, 844), init=NO_WEBGL)
        self.assertTrue(page.locator('#turn-left').is_disabled())
        page.click('#crimson'); page.click('#state-open')
        self.assertTrue(page.get_attribute('#fallback', 'src').endswith('crimson-open.png'))
        self.assertIn('غير متاح', page.locator('#note').inner_text())
        page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth > 0)", timeout=4000)

if __name__ == '__main__':
    unittest.main()
