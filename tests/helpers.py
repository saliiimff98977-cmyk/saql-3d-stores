"""Every test works on a throwaway copy of skill/ + example/."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

def have_playwright():
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except ImportError:
        return False

class Project(unittest.TestCase):
    built = True  # Start each test from a successful build of the lamp.

    @classmethod
    def setUpClass(cls):
        cls._cache = tempfile.TemporaryDirectory()
        cls.template = Path(cls._cache.name) / 'lamp'
        ignore = shutil.ignore_patterns('__pycache__', 'generated', '.saql-stage-*')
        shutil.copytree(REPO / 'skill', cls.template, ignore=ignore)
        shutil.copytree(REPO / 'example', cls.template, ignore=ignore, dirs_exist_ok=True)
        if cls.built:
            done = cls.tool(cls.template, 'build.py')
            if done.returncode: raise RuntimeError(done.stdout)

    @classmethod
    def tearDownClass(cls):
        cls._cache.cleanup()

    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.outside = Path(temp.name)
        self.root = self.outside / 'lamp'
        shutil.copytree(self.template, self.root)

    @staticmethod
    def tool(root, *args, **env):
        return subprocess.run([sys.executable, *args], cwd=root, env={**os.environ, **env}, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)

    def passes(self, *args, **env):
        done = self.tool(self.root, *args, **env)
        self.assertEqual(done.returncode, 0, done.stdout)
        return done.stdout

    def fails(self, *args, reason=None, **env):
        done = self.tool(self.root, *args, **env)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        if reason: self.assertIn(reason, done.stdout)
        return done.stdout

    def read(self, rel):
        return (self.root / rel).read_text('utf8')

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf8')

    def edit(self, rel, old, new):
        text = self.read(rel)
        self.assertEqual(text.count(old), 1, f'{old!r} in {rel}')
        self.write(rel, text.replace(old, new))

    def views(self, change):
        views = json.loads(self.read('views.json'))
        change(views)
        self.write('views.json', json.dumps(views))

    def manifest(self):
        return json.loads(self.read('generated/build.json'))
