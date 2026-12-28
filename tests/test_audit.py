import os, unittest
from helpers import Project

PNG = b'\x89PNG\r\n\x1a\n' + bytes(32)
HTML = {
    'external img': '<img src="https://cdn.example/a.jpg">',
    'protocol relative': '<img src="//cdn.example/a.jpg">',
    'data url': '<img src="data:image/png;base64,AAAA">',
    'blob url': '<img src="blob:abc">',
    'untracked local img': '<img src="photos/a.jpg">',
    'traversal': '<img src="../a.png">',
    'encoded traversal': '<img src="%2e%2e/a.png">',
    'absolute path': '<img src="/a.png">',
    'img srcset': '<img src="generated/hero.png" srcset="generated/hero.png 1x, https://cdn.example/b 2x">',
    'picture source': '<picture><source srcset="https://cdn.example/b.webp"><img src="generated/hero.png"></picture>',
    'style attribute': '<div style="background:url(\'https://cdn.example/a.png\')"></div>',
    'style element': '<style>body{background-image:image-set("https://cdn.example/a.png" 1x)}</style>',
    'css import': '<style>@import "https://cdn.example/x.css";</style>',
    'external stylesheet': '<link rel="stylesheet" href="https://cdn.example/x.css">',
    'external icon': '<link rel="icon" href="https://cdn.example/x">',
    'external script': '<script src="https://cdn.example/x.js"></script>',
    'iframe': '<iframe src="https://example.com"></iframe>',
    'object': '<object data="a.swf"></object>',
    'script literal': '<script>const i = new Image(); i.src = "https://cdn.example/a.png";</script>',
    'script markup': '<script>document.body.innerHTML = \'<img src="https://cdn.example/a">\';</script>',
    'base href': '<base href="https://cdn.example/">',
}

class Audit(Project):
    def test_clean_project_passes(self):
        self.write('extra.html', '<img src="generated/hero.png?v=1"><a href="https://example.com/">x</a>'
                   '<style>@font-face{font-family:a;src:url(https://fonts.example/a.woff2)}</style>'
                   "<script>// it's fine: \"a.png\"\nconst ext = '.png'; const u = new URL('about:blank');</script>")
        self.passes('audit.py')

    def test_external_and_untracked_references_fail(self):
        for label, markup in HTML.items():
            with self.subTest(label):
                self.write('extra.html', markup)
                self.fails('audit.py', reason='FAIL:')

    def test_css_and_js_files_are_scanned(self):
        for name, text in (('a.css', 'b{background:url(data:image/png;base64,AA)}'), ('a.css', '@import url(//cdn.example/x.css);'),
                           ('a.js', 'el.src = "https://cdn.example/a.jpg";')):
            with self.subTest(text):
                self.write(name, text)
                self.fails('audit.py', reason='FAIL:')
                (self.root / name).unlink()

    def test_untracked_files_fail_even_with_another_extension(self):
        for name, data in (('a.png', PNG), ('a.dat', PNG), ('photo', b'\xff\xd8\xff\xe0' + bytes(16)), ('icon.txt', b'<svg></svg>')):
            with self.subTest(name):
                (self.root / name).write_bytes(data)
                self.fails('audit.py', reason='untracked image')
                (self.root / name).unlink()

    @unittest.skipUnless(os.name == 'posix', 'symlinks')
    def test_symlink_fails(self):
        (self.root / 'linked.txt').symlink_to('/etc/hostname')
        self.fails('audit.py', reason='link outside')

if __name__ == '__main__':
    unittest.main()
