"""The grinder showcase: build, honest fallback, parity, dial and layout."""
import base64, json, re, shutil, sys, tempfile, unittest
from pathlib import Path
from helpers import REPO, Project, have_playwright

sys.path.insert(0, str(REPO / 'tools'))
import parity

class Grinder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(); cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name) / 'grinder'
        ignore = shutil.ignore_patterns('__pycache__', 'generated', '.saql-*')
        shutil.copytree(REPO / 'skill', cls.root, ignore=ignore)
        shutil.copytree(REPO / 'grinder', cls.root, ignore=ignore, dirs_exist_ok=True)
        for script in ('build.py', 'audit.py'):
            done = Project.tool(cls.root, script)
            if done.returncode: raise AssertionError(done.stdout)

    def scene(self):
        text = (self.root / 'generated/scene.js').read_text('utf8')
        return json.loads(text[len('window.SAQL_SCENE='):].rstrip().rstrip(';'))

    def test_model_is_an_assembly_not_a_token_shape(self):
        parts = {p['id']: p for p in self.scene()['parts']}
        for name in ('body', 'bay', 'dial', 'marks', 'burr_ring', 'burr_cone', 'hopper', 'beans', 'cup', 'screws', 'stone'):
            self.assertIn(name, parts)
        triangles = sum(len(p['indices']) // 3 for p in parts.values())
        self.assertTrue(100_000 < triangles < 400_000, triangles)
        for name in ('dial', 'burr_ring', 'burr_cone', 'hopper', 'cup'):
            self.assertTrue(any(parts[name]['travel']), name + ' must separate in the exploded view')

    @unittest.skipUnless(have_playwright(), 'Playwright is not installed: grinder page NOT verified')
    def test_browser_journey_and_fallbacks(self):
        done = Project.tool(self.root, 'verify.py', '--mode', 'viewer')
        self.assertEqual(done.returncode, 0, done.stdout)

    @unittest.skipUnless(have_playwright(), 'Playwright is not installed: grinder page NOT verified')
    def test_live_matches_native_and_dial_turns_alike_in_both(self):
        from playwright.sync_api import sync_playwright
        views = json.loads((self.root / 'views.json').read_text('utf8'))
        turned = dict(views['hero'], spin={'dial': -1.9, 'marks': -1.9})
        other = self.root.parent / 'turned'
        shutil.copytree(self.root, other)
        (other / 'views.json').write_text(json.dumps(dict(views, hero=turned)), encoding='utf8')
        done = Project.tool(other, 'build.py')
        self.assertEqual(done.returncode, 0, done.stdout)
        cases = {'hero': (self.root, views['hero']), 'open': (self.root, views['green-brass-open']), 'turned': (other, turned)}
        (self.root / 'parity.html').write_text(
            '<canvas style="display:block"></canvas><script src="generated/scene.js"></script><script src="engine/viewer.js">'
            '</script><script>window.viewer=saql(document.querySelector("canvas"))</script>', encoding='utf8')
        native = {}
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width': 1100, 'height': 1200}, device_scale_factor=1)
            page.goto((self.root / 'parity.html').as_uri())
            for name, (root, view) in cases.items():
                file = 'green-brass-open' if name == 'open' else 'hero'
                native[name] = parity.read_png((root / 'generated' / (file + '.png')).read_bytes())[2]
                w, h, data = page.evaluate(parity.CAPTURE, [view, view['size']])
                result = parity.compare(native[name], parity.straighten(w, h, base64.b64decode(data)))
                with self.subTest(name):
                    self.assertLessEqual(result['mean'], parity.GATE_MEAN)
                    self.assertGreaterEqual(result['iou'], parity.GATE_IOU)
            browser.close()
        self.assertNotEqual(native['hero'], native['turned'])

    @unittest.skipUnless(have_playwright(), 'Playwright is not installed: grinder page NOT verified')
    def test_layout_targets_labels_and_grind_control(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for width, height in ((1440, 900), (390, 844), (320, 568)):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    errors = []; page.on('pageerror', lambda e: errors.append(str(e)))
                    page.goto((self.root / 'index.html').as_uri()); page.wait_for_timeout(500)
                    self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                    self.assertEqual(page.evaluate("""() => [...document.querySelectorAll('button, input')]
                        .filter(e => { const r = e.getBoundingClientRect(); return r.width < 44 || r.height < 44; })
                        .map(e => e.id)"""), [])
                    page.locator('#grind').fill('8')
                    self.assertTrue(page.locator('#grind-name').inner_text().startswith('مكبس'))
                    page.click('#chapter-burrs')
                    self.assertEqual(page.locator('#open').input_value(), '1')
                    self.assertEqual(page.locator('#labels p').count() >= 3, width > 860)
                    page.click('#reset')
                    self.assertEqual(page.locator('#open').input_value(), '0')
                    self.assertEqual(errors, [])
                    page.close()
            browser.close()

if __name__ == '__main__':
    unittest.main()
