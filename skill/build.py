"""Build a product from C++17. No downloads, external libraries or installation.

Everything is produced in a staging folder. generated/ changes only after every
step succeeded, and generated/build.json is written last.
"""
import hashlib, json, math, os, re, shutil, sys, tempfile
from pathlib import Path
root = Path(__file__).resolve().parent
from native import render, digest
from limits import BuildError, run, setting, clean_env, RUN_ENV, COMPILER_ENV

SOURCES = ['product.cpp', 'views.json', 'engine/saql.hpp', 'engine/render.cpp', 'engine/viewer.js',
           'native.py', 'build.py', 'limits.py']
MEGA = 1024 * 1024

def require(value, msg):
    if not value: raise BuildError(msg)

def encode(x):
    return json.dumps(x, allow_nan=False, separators=(',', ':'))

def compiler():
    cxx = os.getenv('CXX') or next((shutil.which(k) for k in ['c++', 'g++', 'clang++', 'cl', 'zig'] if shutil.which(k)), None)
    require(cxx, 'C++17 compiler unavailable. Set CXX to the executable path. No build claimed.')
    return cxx

def compile_cpp(cxx, source, d):
    exe = Path(d) / (source.stem + ('.exe' if os.name == 'nt' else ''))
    name = Path(cxx).stem.lower()
    if name == 'cl':
        args = ['/nologo', '/std:c++17', '/EHsc', '/I' + str(root), str(source), '/Fe:' + str(exe)]
    else:
        args = (['c++'] if name == 'zig' else []) + ['-std=c++17', '-O2', '-I', str(root), str(source), '-o', str(exe)]
    run([cxx, *args], what='compile ' + source.name, cwd=d, env=clean_env(COMPILER_ENV),
        timeout=setting('SAQL_COMPILE_TIMEOUT', 120), max_output=4 * MEGA, max_file=512 * MEGA)
    return exe

def validate(data):
    ids = set(); triangles = vertices = 0
    for p in data['parts']:
        name = p['id']
        require(re.fullmatch('[a-zA-Z0-9_-]+', name) and name not in ids, 'Invalid or duplicate part id')
        require(not name.startswith('probe_'), 'Calibration geometry cannot be delivered')
        ids.add(name)
        v = p['vertices']; i = p['indices']
        require(v and len(v) % 6 == 0 and all(map(math.isfinite, v)), 'Invalid vertex data')
        require(i and len(i) % 3 == 0 and min(i) >= 0 and max(i) < len(v) // 6, 'Invalid triangles')
        require(0 <= p['color'] <= 0xffffff and all(0 <= p[k] <= 1 for k in ('rough', 'metal')), 'Invalid material')
        require(all(abs(sum(x * x for x in v[j:j + 3]) - 1) < .002 for j in range(3, len(v), 6)), 'Normals must be unit vectors')
        vertices += len(v) // 6; triangles += len(i) // 3
    require(ids and triangles, 'Empty mesh')
    return ids, vertices, triangles

def previous_assets(out):
    """PNG files the last successful build created, with their hashes."""
    try:
        assets = json.loads((out / 'build.json').read_text('utf8'))['assets']
        return {name: info['sha256'] for name, info in assets.items() if re.fullmatch(r'[A-Za-z0-9_-]+\.png', name)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}

def publish(stage, out, report):
    old = previous_assets(out)
    names = [*report['assets'], 'scene.js']
    for name in [*names, 'build.json']:
        require(not (out / name).is_dir(), f'generated/{name} is a directory')
    (stage / 'build.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    for name in names:
        os.replace(stage / name, out / name)
    # Delete only what the previous build made and nobody changed since.
    for name, sha in old.items():
        path = out / name
        if name in report['assets'] or path.is_symlink() or not path.is_file(): continue
        if digest(path.read_bytes()) == sha: path.unlink()
        else: print(f'WARNING: generated/{name} was modified after the last build; left in place', file=sys.stderr)
    os.replace(stage / 'build.json', out / 'build.json')

def build():
    out = root / 'generated'
    require(not out.is_symlink(), 'generated/ must be a real directory, not a link')
    out.mkdir(exist_ok=True)
    for stale in ['browser.json', 'PASS.json']:  # Earlier verification claims.
        (out / stale).unlink(missing_ok=True)
    source = root / 'product.cpp'
    require(source.exists(), 'Create product.cpp for the requested object first. Read SKILL.md.')
    require((root / 'views.json').exists(), 'Create views.json first. Read README.md.')
    sources = {k: digest((root / k).read_bytes()) for k in SOURCES}
    cxx = compiler()
    scene_limit = int(setting('SAQL_MAX_SCENE_MB', 64) * MEGA)
    with tempfile.TemporaryDirectory(dir=root, prefix='.saql-stage-') as temp:
        work = Path(temp) / 'work'; stage = Path(temp) / 'out'
        work.mkdir(); stage.mkdir()
        exe = compile_cpp(cxx, source, work)
        raw = run([str(exe)], what='run product.cpp', cwd=work, env=clean_env(RUN_ENV),
                  timeout=setting('SAQL_RUN_TIMEOUT', 30), max_output=scene_limit)
        try:
            data = json.loads(raw)
            ids, vertices, triangles = validate(data)
        except (ValueError, KeyError, TypeError) as error:
            raise BuildError(f'product.cpp printed an invalid scene: {error}')
        data['build'] = hashlib.sha256(encode(data).encode()).hexdigest()[:16]
        renderer = compile_cpp(cxx, root / 'engine/render.cpp', work)
        assets = render(root, renderer, data, stage)
        scene = ('window.SAQL_SCENE=' + encode(data) + ';\n').encode('utf8')
        (stage / 'scene.js').write_bytes(scene)
        sources['generated/scene.js'] = digest(scene)
        report = dict(input=source.name, compiler=Path(cxx).name, build=data['build'], parts=sorted(ids),
                      vertices=vertices, triangles=triangles, assets=assets, sources=sources)
        publish(stage, out, report)
    print(encode(report))

if __name__ == '__main__':
    if sys.byteorder != 'little': raise SystemExit('Little-endian build machine required')
    if sys.argv[1:]: raise SystemExit('Usage: python build.py')
    try:
        build()
    except (BuildError, ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f'BUILD FAILED: {error}\nNothing new was published. Run python audit.py to check what is on disk.')
