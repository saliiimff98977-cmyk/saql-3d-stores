import json, os, unittest
from helpers import Project

def drop_variant(views):
    del views['crimson']

class Publishing(Project):
    def drop_crimson_references(self):  # The page uses it as a fallback and as a swatch.
        self.write('index.html', self.read('index.html').replace('generated/crimson.png', 'generated/hero.png'))

    def test_removed_view_is_deleted_and_unknown_files_are_kept(self):
        self.write('generated/notes.txt', 'mine')
        self.write('mine.txt', 'mine')
        self.views(drop_variant)
        self.drop_crimson_references()
        self.passes('build.py')
        self.assertFalse((self.root / 'generated/crimson.png').exists())
        self.assertEqual(self.read('generated/notes.txt'), 'mine')
        self.assertEqual(self.read('mine.txt'), 'mine')
        self.passes('audit.py')

    def test_modified_stale_output_is_not_deleted(self):
        (self.root / 'generated/crimson.png').write_bytes(b'changed by hand')
        self.views(drop_variant)
        self.assertIn('left in place', self.passes('build.py'))
        self.assertTrue((self.root / 'generated/crimson.png').exists())
        self.drop_crimson_references()
        self.fails('audit.py', reason='untracked image')

    def test_unknown_png_is_never_deleted(self):
        (self.root / 'generated/own.png').write_bytes(b'mine')
        self.passes('build.py')
        self.assertEqual((self.root / 'generated/own.png').read_bytes(), b'mine')

    def snapshot(self):
        return {p.name: p.read_bytes() for p in (self.root / 'generated').iterdir()}

    def assert_kept_last_good(self, before, reason, **env):
        self.fails('build.py', reason=reason, **env)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(list(self.root.glob('.saql-[sb]*')), [])

    def test_compile_error_keeps_last_good_output_and_audit_says_stale(self):
        before = self.snapshot()
        self.edit('product.cpp', 'void product(', 'broken void product(')
        self.assert_kept_last_good(before, 'BUILD FAILED')
        self.fails('audit.py', reason='stale source/render product.cpp')

    def test_failure_after_first_view_publishes_nothing(self):
        before = self.snapshot()
        self.views(lambda v: v['green'].update(colors={'nope': '#000000'}))
        self.assert_kept_last_good(before, 'Unknown mesh id')

    @unittest.skipUnless(os.name == 'posix', 'symlinks')
    def test_linked_output_folder_is_refused(self):
        target = self.outside / 'elsewhere'; target.mkdir()
        (target / 'keep.png').write_bytes(b'x')
        (self.root / 'generated').rename(self.outside / 'old')
        (self.root / 'generated').symlink_to(target)
        self.fails('build.py', reason='real directory')
        self.assertEqual(sorted(p.name for p in target.iterdir()), ['keep.png'])

# Runs the real build.py command line with chosen os.replace calls made to fail.
# A rule is [source folder, destination folder, file, exception]; folders are
# "live" (generated/), "stage" or "backup".
DRIVER = """
import json, os, pathlib, sys
sys.path.insert(0, os.getcwd())
import build
rules = json.loads(sys.argv[1]); sys.argv = ['build.py']
real = os.replace
def kind(path):
    folder = pathlib.Path(path).parent.name
    return 'live' if folder == 'generated' else 'backup' if folder.startswith('.saql-backup-') else 'stage'
def replace(source, target):
    for rule in rules:
        if rule[:3] == [kind(source), kind(target), pathlib.Path(target).name]:
            print('INJECTED', rule, 'hero-replaced=', pathlib.Path('generated/hero.png').read_bytes() != OLD)
            raise {'OSError': OSError, 'KeyboardInterrupt': KeyboardInterrupt}[rule[3]]('injected')
    real(source, target)
OLD = pathlib.Path('generated/hero.png').read_bytes()
os.replace = replace
build.main()
"""

class Transaction(Project):
    """The next build changes every output, adds a view and removes a view."""

    def setUp(self):
        super().setUp()
        self.edit('product.cpp', '0x7A4A2A', '0x335577')
        def change(views):
            views['extra'] = views.pop('crimson')
        self.views(change)

    def snapshot(self):
        return {p.name: p.read_bytes() for p in (self.root / 'generated').iterdir()
                if p.name not in ('browser.json', 'PASS.json')}

    def backups(self):
        return list(self.root.glob('.saql-backup-*'))

    def test_any_failed_step_restores_the_previous_generation(self):
        before = self.snapshot()
        steps = {'second output': ['stage', 'live', 'green.png'], 'backing up': ['live', 'backup', 'scene.js'],
                 'scene': ['stage', 'live', 'scene.js'], 'new view': ['stage', 'live', 'extra.png'],
                 'stale removal': ['live', 'backup', 'crimson.png'], 'manifest': ['stage', 'live', 'build.json']}
        for label, rule in steps.items():
            for kind in ('OSError', 'KeyboardInterrupt') if label == 'second output' else ('OSError',):
                with self.subTest(label, error=kind):
                    done = self.tool(self.root, '-c', DRIVER, json.dumps([rule + [kind]]))
                    self.assertNotEqual(done.returncode, 0, done.stdout)
                    self.assertIn('hero-replaced= True', done.stdout)  # Failed after a real replacement.
                    if kind == 'OSError': self.assertIn('previous generated/ files were restored', done.stdout)
                    self.assertNotIn('Nothing new was published', done.stdout)
                    self.assertEqual(self.snapshot(), before)
                    self.assertEqual(self.backups(), [])
        self.passes('build.py')  # The same change publishes once nothing fails.
        self.assertFalse((self.root / 'generated/crimson.png').exists())

    def test_failed_rollback_is_reported_and_keeps_the_backup(self):
        before = self.snapshot()
        done = self.tool(self.root, '-c', DRIVER, json.dumps(
            [['stage', 'live', 'green.png', 'OSError'], ['backup', 'live', 'hero.png', 'OSError']]))
        self.assertNotEqual(done.returncode, 0, done.stdout)
        self.assertIn('ROLLBACK ALSO FAILED', done.stdout)
        self.assertNotIn('were restored', done.stdout)
        [backup] = self.backups()
        self.assertEqual((backup / 'hero.png').read_bytes(), before['hero.png'])
        self.assertEqual((self.root / 'generated/green.png').read_bytes(), before['green.png'])
        self.fails('audit.py')

class Ownership(Project):
    def add_view(self):
        self.views(lambda v: v.update(extra=dict(v['green'])))

    def test_untracked_file_with_a_new_view_name_is_not_overwritten(self):
        (self.root / 'generated/extra.png').write_bytes(b'my own file')
        self.add_view()
        before = {p.name: p.read_bytes() for p in (self.root / 'generated').iterdir()}
        self.fails('build.py', reason='no previous build made it')
        self.assertEqual({p.name: p.read_bytes() for p in (self.root / 'generated').iterdir()}, before)

    def test_without_manifest_only_identical_outputs_are_replaced(self):
        (self.root / 'generated/build.json').unlink()
        self.passes('build.py')
        (self.root / 'generated/build.json').unlink()
        (self.root / 'generated/green.png').write_bytes(b'unknown')
        self.fails('build.py', reason='no previous build made it')
        self.assertEqual((self.root / 'generated/green.png').read_bytes(), b'unknown')

    def test_known_outputs_are_rebuilt_even_if_edited(self):
        good = (self.root / 'generated/green.png').read_bytes()
        (self.root / 'generated/green.png').write_bytes(b'edited')
        self.passes('build.py')
        self.assertEqual((self.root / 'generated/green.png').read_bytes(), good)

    @unittest.skipUnless(os.name == 'posix', 'uses fcntl')
    def test_second_build_is_refused_while_one_holds_the_lock(self):
        import fcntl
        with open(self.root / '.saql-lock', 'a+b') as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.fails('build.py', reason='another build is running')
        self.passes('build.py')

class Limits(Project):
    built = False

    def main_with(self, statement):
        self.edit('product.cpp', 'void product(saql::Scene& s){', 'void product(saql::Scene& s){\n  ' + statement)
        self.edit('product.cpp', '#include "engine/saql.hpp"', '#include "engine/saql.hpp"\n#include <cstdio>\n#include <cstdlib>')

    def test_hanging_product_times_out(self):
        self.main_with('volatile bool spin = true; while (spin) {}')
        self.fails('build.py', reason='timed out', SAQL_RUN_TIMEOUT='2')

    def test_flooding_product_is_cut_off(self):
        self.main_with('for (;;) fputs("xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", stdout);')
        self.fails('build.py', reason='BUILD FAILED', SAQL_MAX_SCENE_MB='1', SAQL_RUN_TIMEOUT='20')

    def test_product_does_not_inherit_secrets(self):
        self.main_with('if (getenv("SAQL_TEST_TOKEN")) { fputs("leaked", stderr); exit(7); }')
        self.passes('build.py', SAQL_TEST_TOKEN='secret')

class Contract(Project):
    def hashes(self):
        return {name: info['sha256'] for name, info in self.manifest()['assets'].items()}

    def test_manifest_hash_detects_tampered_render_and_source(self):
        self.passes('audit.py')
        png = self.root / 'generated/green.png'
        good = png.read_bytes(); png.write_bytes(good + b'x')
        self.fails('audit.py', reason='stale source/render generated/green.png')
        png.write_bytes(good)
        self.write('product.cpp', self.read('product.cpp') + '\n// changed\n')
        self.fails('audit.py', reason='stale source/render product.cpp')

    def test_native_omit_removes_the_part(self):
        self.views(lambda v: v.update({'no-shade': dict(v['hero'], omit=['shade'])}))
        self.passes('build.py')
        self.assertNotEqual(self.hashes()['no-shade.png'], self.hashes()['hero.png'])

    def test_native_rejects_bad_views(self):
        original = self.read('views.json')
        cases = [(dict(omit=['nope']), 'Unknown mesh id'), (dict(parts={'nope': 1}), 'Unknown mesh id'),
                 (dict(omit=['shade', 'stem', 'base']), 'omits every part'), (dict(colors={'shade': '#fff'}), 'Invalid color'),
                 (dict(colors={'shade': '216353'}), 'Invalid color'), (dict(colors={'shade': 2 ** 24}), 'Invalid color')]
        for change, reason in cases:
            with self.subTest(change=change):
                self.write('views.json', original)
                self.views(lambda v: v['green'].update(change))
                self.fails('build.py', reason=reason)

    def test_integer_and_hex_colors_render_identically(self):
        before = self.hashes()['green.png']
        self.views(lambda v: v['green'].update(colors={'shade': 0x216353}))
        self.passes('build.py')
        self.assertEqual(self.hashes()['green.png'], before)

if __name__ == '__main__':
    unittest.main()
