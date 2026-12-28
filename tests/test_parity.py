import json, sys, tempfile, unittest
from pathlib import Path
from helpers import REPO, have_playwright
sys.path.insert(0, str(REPO / 'tools'))
import parity

def block(left, color=(100, 120, 140), size=40):
    """A square of the given colour on a transparent size x size image."""
    out = bytearray()
    for y in range(size):
        for x in range(size):
            out += bytes((*color, 255)) if 10 <= y < 30 and left <= x < left + 20 else bytes(4)
    return bytes(out)

def recorded():
    return json.loads((REPO / 'tests/parity/expected.json').read_text('utf8'))

class Metric(unittest.TestCase):
    """Calibration of the numbers themselves on inputs with known answers."""

    def test_identical_images(self):
        r = parity.compare(block(10), block(10))
        self.assertEqual((r['mean'], r['composite'], r['iou'], r['iou128']), (0, 0, 1, 1))

    def test_uniform_offset_reads_back_exactly(self):
        r = parity.compare(block(10), block(10, (110, 130, 150)))
        self.assertEqual((r['mean'], r['p95'], r['bias'], r['iou']), (10, 10, [10, 10, 10], 1))

    def test_one_pixel_shift_is_visible_in_the_silhouette(self):
        r = parity.compare(block(10), block(11))
        self.assertAlmostEqual(r['iou'], 19 / 21)
        self.assertEqual(r['mean'], 0)  # Why silhouette and colour are both gated.
        self.assertGreater(r['composite'], 0)

@unittest.skipUnless(have_playwright(), 'Playwright is not installed: static/live parity NOT measured')
class StaticLive(unittest.TestCase):
    def test_every_case_is_inside_the_gate_and_has_not_regressed(self):
        results, expected = parity.measure(), recorded()
        self.assertEqual(set(results), set(expected))
        for case, r in results.items():
            with self.subTest(case):
                self.assertLessEqual(r['mean'], parity.GATE_MEAN)
                self.assertGreaterEqual(r['iou'], parity.GATE_IOU)
                # Tighter than the gate, so drift shows long before it matters.
                self.assertLessEqual(r['mean'], expected[case]['mean'] + .5)
                self.assertGreaterEqual(r['iou128'], expected[case]['iou128'] - .001)

@unittest.skipUnless(have_playwright(), 'Playwright is not installed')
class Controls(unittest.TestCase):
    """The measurement must notice when a ported ingredient is broken."""

    def mutated(self, old, new, only):
        source = (REPO / 'skill/engine/viewer.js').read_text('utf8')
        self.assertEqual(source.count(old), 1, old)
        with tempfile.TemporaryDirectory() as temp:
            viewer = Path(temp) / 'viewer.js'
            viewer.write_text(source.replace(old, new), 'utf8')
            return parity.measure(viewer, only=only)

    def test_missing_shadows_are_detected(self):
        for case, r in self.mutated('seen=visibility(P,k);', 'seen=1.;', ['matte']).items():
            self.assertGreater(r['mean'], recorded()[case]['mean'] + 2, case)

    def test_previous_tone_curve_fails_the_gate(self):
        results = self.mutated('c=mix(c,1.-.24*exp(-4.166667*(c-.76)),step(.76,c));', 'c=c/(1.+.32*c);', ['lamp'])
        self.assertGreater(results['lamp/square-closed']['mean'], parity.GATE_MEAN)

    def test_ignored_vertex_detail_is_detected(self):
        for case, r in self.mutated('float ao=D.x, tint=D.y;', 'float ao=1., tint=1.;', ['detail']).items():
            self.assertGreater(r['mean'], parity.GATE_MEAN, case)

if __name__ == '__main__':
    unittest.main()
