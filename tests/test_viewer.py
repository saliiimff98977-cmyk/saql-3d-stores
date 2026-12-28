import json, shutil, subprocess, unittest
from helpers import Project, REPO, have_playwright

class ViewerContract(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'node is not installed')
    def test_viewer_omit_color_and_id_contract(self):
        done = subprocess.run(['node', str(REPO / 'tests/viewer_contract.js'), str(REPO / 'skill/engine/viewer.js')],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout)

class ExampleFallback(Project):
    def test_every_color_and_state_has_its_own_native_render(self):
        page = self.read('index.html')
        assets = self.manifest()['assets']
        journey = json.loads(self.read('journey.json'))
        states = {s['view'] + '.png' for s in journey['fallback']['states']}
        self.assertEqual(states, set(assets))
        self.assertEqual(len({a['sha256'] for a in assets.values()}), 6)
        for name in assets:
            self.assertIn('generated/' + name, page)

@unittest.skipUnless(have_playwright(), 'Playwright is not installed: browser behaviour NOT verified')
class Browser(Project):
    def test_viewer_mode_passes(self):
        self.assertIn("'fallback_states': 6", self.passes('verify.py', '--mode', 'viewer'))

    def test_store_mode_stays_strict_for_the_single_product(self):
        self.fails('verify.py', reason='store journey.json is a list')
        self.write('journey.json', '[{"stage":"catalog","items":["green"]}]')
        self.fails('verify.py', reason='catalog then cart required')

    def test_broken_fallback_is_caught(self):
        self.edit('index.html', 'if (fallback.getAttribute', 'if (0 && fallback.getAttribute')
        self.fails('verify.py', '--mode', 'viewer', reason='wrong render')

    def test_unscoped_arrow_keys_are_caught(self):
        self.edit('index.html', 'canvas.onkeydown', 'window.onkeydown')
        self.fails('verify.py', '--mode', 'viewer', reason='did not behave as declared')

    def test_missing_context_loss_handling_is_caught(self):
        self.edit('index.html', "canvas.addEventListener('webglcontextlost'", "canvas.addEventListener('unused'")
        self.fails('verify.py', '--mode', 'viewer')

    def test_runtime_assembled_external_image_is_caught(self):
        self.edit('index.html', 'addEventListener(\'resize\', draw);',
                  "addEventListener('resize', draw);\nnew Image().src = ['https:', '', 'cdn.invalid', 'x'].join('/');")
        self.passes('audit.py')  # Static lint cannot see it.
        self.fails('verify.py', '--mode', 'viewer', reason='non-native or external')

    def test_expected_draws_respect_hero_omit(self):
        self.views(lambda v: v['hero'].update(omit=['stem']))
        self.edit('index.html', 'colors: {shade}})', "colors: {shade}, omit: ['stem']})")
        self.passes('build.py')
        self.passes('verify.py', '--mode', 'viewer')

    def test_touch_scroll_and_pointer_cancel(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context(viewport={'width': 390, 'height': 500}, has_touch=True, is_mobile=True)
            page = context.new_page()
            page.goto((self.root / 'index.html').as_uri())
            box = page.locator('#product').bounding_box()
            cdp = context.new_cdp_session(page)
            x, y = box['x'] + box['width'] / 2, box['y'] + 150
            def swipe_up():
                page.evaluate('scrollTo(0, 0)')
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
                for step in range(1, 12):
                    cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y - step * 18}]})
                    page.wait_for_timeout(16)
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
                page.wait_for_timeout(600)
                return page.evaluate('scrollY')
            self.assertGreater(swipe_up(), 20, 'a swipe on the canvas must scroll the page')
            page.evaluate("document.querySelector('#product').style.touchAction = 'none'")
            self.assertEqual(swipe_up(), 0, 'control: the gesture does detect a scroll trap')
            page.reload()
            for end in ('pointercancel', 'lostpointercapture', 'pointerup'):
                frames = page.evaluate("""end => {
                  const c = document.querySelector('#product');
                  c.setPointerCapture = () => {};  // synthetic pointers cannot be captured
                  const send = (type, x) => c.dispatchEvent(new PointerEvent(type,
                    {pointerId: 9, isPrimary: true, button: 0, clientX: x, bubbles: true}));
                  send('pointerdown', 10); send(end, 10);
                  const before = +c.dataset.saqlFrames; send('pointermove', 200);
                  return +c.dataset.saqlFrames - before;
                }""", end)
                self.assertEqual(frames, 0, 'drag still active after ' + end)
            browser.close()

if __name__ == '__main__':
    unittest.main()
