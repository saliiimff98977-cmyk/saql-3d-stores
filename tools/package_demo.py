"""Build an example and pack a demo that opens from disk, with no server or network.

python tools/package_demo.py [output.zip] [--example example]
"""
import argparse, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

repo = Path(__file__).resolve().parents[1]
README = """افتح الملف index.html بمتصفح حديث (Chrome أو Edge أو Firefox أو Safari).
لا يحتاج خادماً ولا إنترنت ولا تثبيتاً. فُكّ الضغط أولاً.
إن لم يتوفر WebGL 2 تظهر صور ثابتة صيّرها C++.

Unzip, then open index.html in a current browser. No server or network needed.
"""

parser = argparse.ArgumentParser()
parser.add_argument('output', nargs='?', type=Path)
parser.add_argument('--example', default='example')
args = parser.parse_args()
source = repo / args.example
name = f'saql-{source.name}-demo'
out = args.output or repo / 'dist' / f'{name}.zip'
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp) / 'site'
    ignore = shutil.ignore_patterns('__pycache__', 'generated', '.saql-*')
    shutil.copytree(repo / 'skill', root, ignore=ignore)
    shutil.copytree(source, root, ignore=ignore, dirs_exist_ok=True)
    for script in ('build.py', 'audit.py'):
        subprocess.run([sys.executable, script], cwd=root, check=True, stdout=subprocess.DEVNULL, timeout=900)
    files = [root / 'index.html', root / 'engine/viewer.js', root / 'generated/scene.js',
             *sorted((root / 'generated').glob('*.png'))]
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, f'{name}/{path.relative_to(root).as_posix()}')
        archive.write(repo / 'LICENSE', f'{name}/LICENSE')
        archive.writestr(f'{name}/OPEN.txt', README)
print(out)
