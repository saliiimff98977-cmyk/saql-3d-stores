"""Package the current skill/ folder into a byte-reproducible zip.

python tools/package_skill.py [output.zip]     default: dist/saql-skill.zip
The zip in the repository root is the historical one from the episode.
"""
import sys, zipfile
from pathlib import Path

repo = Path(__file__).resolve().parents[1]
skill = repo / 'skill'
out = Path(sys.argv[1]) if sys.argv[1:] else repo / 'dist/saql-skill.zip'
out.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED) as archive:
    for path in sorted(skill.rglob('*'), key=lambda p: p.relative_to(skill).as_posix()):
        name = path.relative_to(skill)
        if not path.is_file() or {'__pycache__', 'generated'} & set(name.parts) or path.suffix == '.pyc' or name.parts[0].startswith('.saql-'): continue
        info = zipfile.ZipInfo(name.as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        archive.writestr(info, path.read_bytes())
print(out)
