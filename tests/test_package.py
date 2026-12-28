import hashlib, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from helpers import REPO

SKILL = REPO / 'skill'
HISTORICAL = 'SAQL-CPP-ONLY-NO-IMAGEGEN.zip'

class Package(unittest.TestCase):
    def read(self, rel):
        return (SKILL / rel).read_bytes()

    def test_license_and_instruction_copies_match(self):
        self.assertEqual(self.read('LICENSE'), (REPO / 'LICENSE').read_bytes())
        self.assertEqual(self.read('.claude/skills/saql/SKILL.md'), self.read('.agents/skills/saql/SKILL.md'))
        self.assertEqual(self.read('CLAUDE.md'), self.read('AGENTS.md'))
        self.assertEqual(self.read('CLAUDE.md'), self.read('GEMINI.md'))
        self.assertEqual(self.read('agents/openai.yaml'), self.read('.agents/skills/saql/agents/openai.yaml'))

    def test_episode_zip_is_untouched(self):
        self.assertEqual(hashlib.sha256((REPO / HISTORICAL).read_bytes()).hexdigest(),
                         '1857ed955e981c4fdff3e7dc7a9e0b4970a804758ad956703a20fe2eb1b891a4')

    def test_current_package_is_reproducible_and_matches_skill(self):
        with tempfile.TemporaryDirectory() as d:
            outputs = [Path(d) / 'a.zip', Path(d) / 'b.zip']
            for out in outputs:
                subprocess.run([sys.executable, str(REPO / 'tools/package_skill.py'), str(out)], check=True,
                               stdout=subprocess.DEVNULL, timeout=60)
            self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes())
            with zipfile.ZipFile(outputs[0]) as archive:
                names = set(archive.namelist())
                for name in names:
                    self.assertEqual(archive.read(name), self.read(name), name)
        self.assertTrue({'LICENSE', 'limits.py', 'build.py', 'engine/viewer.js', 'SKILL.md'} <= names)
        self.assertFalse([n for n in names if '__pycache__' in n or n.startswith('generated/')])

if __name__ == '__main__':
    unittest.main()
