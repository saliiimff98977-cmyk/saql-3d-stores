"""Measure how far the live WebGL viewer is from the native C++ renderer.

python tools/parity.py [--viewer FILE] [--out DIR] [--images]

Both sides draw the same mesh, camera, size and colors. Needs Playwright.
Metric definitions and limits: docs/PARITY.md.
"""
import argparse, base64, json, os, shutil, struct, subprocess, sys, tempfile, zlib
from pathlib import Path

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / 'skill'))
from native import png  # noqa: E402  (writes the side-by-side images)

GATE_MEAN, GATE_IOU = 8.0, 0.995
PAGE = (0xF3, 0xEF, 0xE8)  # The example page background.
MATERIALS = {'matte': ('0xB85C38', .85, 0), 'gloss': ('0x2A5DA8', .15, 0), 'metal': ('0xC9A24B', .3, .9)}
ANGLES = {'front': (0, .12), 'high': (.9, .45), 'back': (-2.2, -.15)}
LAMP_SHAPES = {'square': (540, 540), 'desktop': (960, 540), 'mobile': (342, 506)}

def projects():
    """name -> (product.cpp text, views). Every view is one measured case."""
    source = (repo / 'tests/parity/calibration.cpp').read_text('utf8')
    for material, (color, rough, metal) in MATERIALS.items():
        text = source.replace('@COLOR@', color).replace('@ROUGH@', str(rough)).replace('@METAL@', str(metal))
        views = {a: dict(size=[540, 540], yaw=y, pitch=p, distance=4.2) for a, (y, p) in ANGLES.items()}
        yield material, text, views
        if material == 'matte':  # Same scene with per-vertex occlusion and tint.
            yield 'detail', text, {a: views[a] for a in ('front', 'high')}
    views = {f'{shape}-closed': dict(size=list(size), yaw=.3, pitch=.12, distance=4.2) for shape, size in LAMP_SHAPES.items()}
    views['square-open'] = dict(size=[540, 540], yaw=.3, pitch=.12, distance=4.2, progress=1)
    views['square-side'] = dict(size=[540, 540], yaw=1.6, pitch=.35, distance=4.2, colors={'shade': '#216353'})
    yield 'lamp', (repo / 'example/product.cpp').read_text('utf8'), views

def read_png(data):
    """Decode a PNG written by native.py (RGBA8, filter 0)."""
    w, h = struct.unpack('>II', data[16:24])
    offset, packed = 8, b''
    while offset < len(data):
        size = struct.unpack('>I', data[offset:offset + 4])[0]
        if data[offset + 4:offset + 8] == b'IDAT': packed += data[offset + 8:offset + 8 + size]
        offset += 12 + size
    raw = zlib.decompress(packed)
    return w, h, b''.join(raw[y * (4 * w + 1) + 1:(y + 1) * (4 * w + 1)] for y in range(h))

def straighten(w, h, pixels):
    """readPixels is bottom-up and premultiplied; return top-down straight alpha."""
    out = bytearray()
    for y in range(h - 1, -1, -1):
        row = bytearray(pixels[y * w * 4:(y + 1) * w * 4])
        for i in range(0, len(row), 4):
            a = row[i + 3]
            if 0 < a < 255:
                for k in range(3): row[i + k] = min(255, (row[i + k] * 255 + a // 2) // a)
        out += row
    return bytes(out)

def compare(reference, live):
    """Silhouette overlap, and color differences in sRGB 0..255 units.

    iou: sum(min alpha) / sum(max alpha), no threshold (the gate).
    iou128: masks cut at alpha >= 128. Both renderers quantise edge coverage to
    quarters, so half-covered pixels sit exactly on this cut; reported only.
    """
    low = sum(min(a, b) for a, b in zip(reference[3::4], live[3::4]))
    high = sum(max(a, b) for a, b in zip(reference[3::4], live[3::4]))
    both = either = 0
    histogram = [0] * 256; signed = [0, 0, 0]; composite = 0
    for i in range(0, len(reference), 4):
        a, b = reference[i + 3], live[i + 3]
        if not a and not b: continue
        inside_a, inside_b = a >= 128, b >= 128
        if inside_a or inside_b:
            either += 1
            for k in range(3):
                over_a = (reference[i + k] * a + PAGE[k] * (255 - a)) / 255
                over_b = (live[i + k] * b + PAGE[k] * (255 - b)) / 255
                composite += abs(over_a - over_b)
        if inside_a and inside_b:
            both += 1
            for k in range(3):
                d = live[i + k] - reference[i + k]
                signed[k] += d; histogram[abs(d)] += 1
    total = sum(histogram)
    if not total: raise ValueError('The two images do not overlap')
    running = 0
    for p95, count in enumerate(histogram):
        running += count
        if running >= .95 * total: break
    return dict(mean=sum(d * c for d, c in enumerate(histogram)) / total, p95=p95,
                bias=[s / both for s in signed], composite=composite / (3 * either), iou=low / high, iou128=both / either)

CAPTURE = """([view, size]) => {
  const c = document.querySelector('canvas');
  c.style.width = size[0] + 'px'; c.style.height = size[1] + 'px';
  const colors = Object.fromEntries(Object.entries(view.colors || {}));
  window.viewer.draw({yaw: view.yaw, pitch: view.pitch, distance: view.distance, pan: view.pan || 0,
                      progress: view.progress || 0, colors, spin: view.spin || {}});
  const gl = c.getContext('webgl2'), pixels = new Uint8Array(c.width * c.height * 4);
  gl.readPixels(0, 0, c.width, c.height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
  let text = '';
  for (let i = 0; i < pixels.length; i += 32768) text += String.fromCharCode(...pixels.subarray(i, i + 32768));
  return [c.width, c.height, btoa(text)];
}"""

# Adds per-vertex [AO, tint, u, v] to a built scene and renders it again natively.
ADD_DETAIL = """
import json, pathlib, sys, tempfile
sys.path.insert(0, '.')
import build, native
root = pathlib.Path.cwd(); path = root / 'generated/scene.js'
scene = json.loads(path.read_text().split('=', 1)[1].strip()[:-1])
for part in scene['parts']:
    height = part['vertices'][1::6]; span = max(height) - min(height) or 1
    part['detail'] = [x for y in height for x in (round(60 + 195 * (y - min(height)) / span), 150, 0, 0)]
with tempfile.TemporaryDirectory() as work:
    renderer = build.compile_cpp(build.compiler(), root / 'engine/render.cpp', work)
    native.render(root, renderer, scene, root / 'generated')
path.write_text('window.SAQL_SCENE=' + json.dumps(scene) + ';')
"""

def side_by_side(path, w, h, reference, live):
    """native | live | difference x4, over the page background."""
    rows = bytearray()
    for y in range(h):
        line = [bytearray(), bytearray(), bytearray()]
        for x in range(w):
            i = 4 * (y * w + x)
            over = [[(img[i + k] * img[i + 3] + PAGE[k] * (255 - img[i + 3])) // 255 for k in range(3)]
                    for img in (reference, live)]
            line[0] += bytes(over[0] + [255]); line[1] += bytes(over[1] + [255])
            line[2] += bytes([min(255, 4 * abs(p - q)) for p, q in zip(*over)] + [255])
        rows += line[0] + line[1] + line[2]
    path.write_bytes(png(3 * w, h, bytes(rows)))

def measure(viewer=None, out=None, images=False, only=None):
    from playwright.sync_api import sync_playwright
    results = {}
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('SAQL_BROWSER_PATH'))
        for name, source, views in projects():
            if only and name not in only: continue
            root = Path(temp) / name
            shutil.copytree(repo / 'skill', root, ignore=shutil.ignore_patterns('__pycache__', 'generated', '.saql-*'))
            (root / 'product.cpp').write_text(source, 'utf8')
            first = next(iter(views))
            (root / 'views.json').write_text(json.dumps({'hero': views[first], **views}), 'utf8')
            done = subprocess.run([sys.executable, 'build.py'], cwd=root, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, timeout=600)
            if done.returncode: raise RuntimeError(done.stdout)
            if name == 'detail': subprocess.run([sys.executable, '-c', ADD_DETAIL], cwd=root, check=True, timeout=600)
            if viewer: shutil.copyfile(viewer, root / 'engine/viewer.js')  # Native output is unaffected.
            (root / 'parity.html').write_text(
                '<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas></canvas>'
                '<script src="generated/scene.js"></script><script src="engine/viewer.js"></script>'
                "<script>window.viewer = saql(document.querySelector('canvas'))</script>", 'utf8')
            page = browser.new_page(viewport={'width': 1000, 'height': 600}, device_scale_factor=1)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto((root / 'parity.html').as_uri())
            for case, view in views.items():
                w, h, reference = read_png((root / 'generated' / (case + '.png')).read_bytes())
                lw, lh, data = page.evaluate(CAPTURE, [view, view['size']])
                if errors or (w, h) != (lw, lh): raise RuntimeError(f'{name}/{case}: {errors or "size mismatch"}')
                live = straighten(w, h, base64.b64decode(data))
                results[f'{name}/{case}'] = compare(reference, live)
                if out and images:
                    out.mkdir(parents=True, exist_ok=True)
                    side_by_side(out / f'{name}-{case}.png', w, h, reference, live)
            page.close()
        browser.close()
    return results

def table(results):
    lines = ['| case | mean | p95 | composite | bias R,G,B | IoU | IoU@128 | gate |', '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for name, r in results.items():
        ok = r['mean'] <= GATE_MEAN and r['iou'] >= GATE_IOU
        lines.append(f"| {name} | {r['mean']:.2f} | {r['p95']} | {r['composite']:.2f} | "
                     f"{', '.join(f'{b:+.1f}' for b in r['bias'])} | {r['iou']:.4f} | {r['iou128']:.4f} | {'pass' if ok else 'FAIL'} |")
    return '\n'.join(lines)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Static/live parity measurement')
    parser.add_argument('--viewer', help='measure another viewer.js, for before/after comparison')
    parser.add_argument('--out', type=Path, help='folder for results.json and images')
    parser.add_argument('--images', action='store_true', help='write native | live | difference x4 images')
    args = parser.parse_args()
    found = measure(args.viewer, args.out, args.images)
    print(table(found))
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / 'results.json').write_text(json.dumps(found, indent=2), 'utf8')
