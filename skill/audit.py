"""Checks the actual site tree, including images never requested during the journey.

Static lint only. It cannot prove where URLs assembled at run time come from;
verify.py watches what the browser really loads.
"""
import json,re
from html.parser import HTMLParser
from urllib.parse import unquote
from native import digest
from pathlib import Path
root=Path(__file__).resolve().parent
folder=root/'generated'
MEDIA={'.png','.webp','.jpg','.jpeg','.gif','.avif','.bmp','.ico','.tif','.tiff','.heic','.svg','.apng','.jxl','.webm','.mp4','.mov'}
HTML={'.html','.htm','.xhtml'}
SCRIPT={'.js','.mjs','.jsx','.ts','.tsx'}
FONT=re.compile(r'\.(?:woff2?|ttf|otf)(?:[?#].*)?$',re.I)
MEDIA_URL=re.compile(r'\.(?:png|webp|jpe?g|gif|avif|bmp|ico|tiff?|heic|svg|apng|jxl|webm|mp4|mov)(?:[?#].*)?$',re.I)
JS_TOKEN=re.compile(r'//[^\n]*|/\*.*?\*/|"((?:\\.|[^"\\\n])*)"|\'((?:\\.|[^\'\\\n])*)\'|`((?:\\.|[^`\\])*)`',re.S)
def check(ok,reason):
    if not ok: raise SystemExit('FAIL: '+reason)

def local(url,base,where):
    """Resolve a page URL to a file inside the project, or fail."""
    text=re.sub(r'[\t\r\n]','',url).strip()
    check(not re.match(r'[A-Za-z][A-Za-z0-9+.-]*:',text),f'external, data or blob URL in {where}: {text[:100]}')
    check(not text.startswith(('/','\\')),f'absolute path in {where}: {text[:100]}')
    target=(base/unquote(re.split(r'[?#]',text)[0]).replace('\\','/')).resolve()
    check(target==root or root in target.parents,f'path leaves the project in {where}: {text[:100]}')
    return target

class Scan:
    def __init__(self,path,allowed):
        self.path=path;self.allowed=allowed
        self.where=path.relative_to(root).as_posix()

    def asset(self,url,extra_base=None):
        if not url.strip() or url.strip().startswith('#'): return
        targets=[local(url,self.path.parent,self.where)]
        if extra_base: targets.append(local(url,extra_base,self.where))
        check(any(t in self.allowed for t in targets),f'untracked visual asset in {self.where}: {url[:100]}')

    def code(self,url,suffixes):
        target=local(url,self.path.parent,self.where)
        check(target.suffix.lower() in suffixes,f'unexpected script or stylesheet in {self.where}: {url[:100]}')

    def css(self,text):
        text=re.sub(r'/\*.*?\*/',' ',text,flags=re.S)
        for m in re.finditer(r'@import\s+(?:url\(\s*)?["\x27]?([^"\x27()\s;]+)',text,re.I):
            self.code(m[1],{'.css'})
        text=re.sub(r'@import[^;]*;?',' ',text,flags=re.I)
        for m in re.finditer(r'url\(\s*(?:"([^"]*)"|\x27([^\x27]*)\x27|([^)\s]*))',text,re.I):
            url=next(g for g in m.groups() if g is not None)
            if not FONT.search(url): self.asset(url)
        for m in re.finditer(r'image-set\(((?:[^()]|\([^()]*\))*)\)',text,re.I):
            for quoted in re.findall(r'(?<![\w(])["\x27]([^"\x27]+)["\x27]',re.sub(r'(?:url|type)\([^)]*\)','',m[1])):
                self.asset(quoted)

    def script(self,text):
        for m in JS_TOKEN.finditer(text):
            value=next((g for g in m.groups() if g is not None),None)
            if value is None: continue
            value=value.replace('\\/','/')
            check(not value.lower().startswith('blob:'),f'blob URL in {self.where}')
            if '<' in value: self.html(value)
            elif 'url(' in value: self.css(value)
            elif (MEDIA_URL.search(value) and '${' not in value and not re.search(r'[\s,<>]',value)
                  and not re.fullmatch(r'\.\w+(?:[?#].*)?',value)):
                # Page scripts resolve against the page, which may sit above the script.
                self.asset(value,root)

    def html(self,text):
        parser=Page(self);parser.feed(text);parser.close()

class Page(HTMLParser):
    def __init__(self,scan):
        super().__init__(convert_charrefs=True)
        self.scan=scan;self.inside=None;self.buffer=[]

    def handle_starttag(self,tag,attrs):
        a={k:(v or '') for k,v in attrs};s=self.scan
        check(tag not in {'iframe','frame','object','embed','portal','base'} or (tag=='base' and 'href' not in a),
              f'<{tag}> is not allowed in {s.where}')
        if tag in {'img','source'} or (tag=='input' and a.get('type','').lower()=='image'):
            if 'src' in a: s.asset(a['src'])
        for key in ('srcset','imagesrcset'):
            if key in a:
                check(not re.search(r'(?:data|blob):',a[key],re.I),'data or blob URL in srcset of '+s.where)
                for item in a[key].split(','):
                    if item.strip(): s.asset(item.split()[0])
        if 'poster' in a: s.asset(a['poster'])
        if 'background' in a: s.asset(a['background'])
        if tag in {'image','use','feimage'}:
            for key in ('href','xlink:href'):
                if key in a: s.asset(a[key])
        if tag=='link' and 'href' in a:
            rel=a.get('rel','').lower().split()
            if 'stylesheet' in rel: s.code(a['href'],{'.css'})
            elif 'modulepreload' in rel: s.code(a['href'],SCRIPT)
            elif set(rel)&{'icon','apple-touch-icon','mask-icon','preload','prefetch'}:
                if not FONT.search(a['href']): s.asset(a['href'])
        if tag=='meta' and re.search(r'(?:og|twitter):(?:image|video)',a.get('property',a.get('name','')),re.I):
            if MEDIA_URL.search(a.get('content','')): s.asset(a['content'])
        if tag=='script' and 'src' in a: s.code(a['src'],SCRIPT)
        if 'style' in a: s.css(a['style'])
        for key,value in a.items():
            if key.startswith('on'): s.script(value)
        if tag in {'script','style'}: self.inside=tag;self.buffer=[]

    def handle_data(self,data):
        if self.inside: self.buffer.append(data)

    def handle_endtag(self,tag):
        if tag!=self.inside: return
        (self.scan.script if tag=='script' else self.scan.css)(''.join(self.buffer))
        self.inside=None

    def close(self):
        super().close()
        if self.inside: self.handle_endtag(self.inside)

def looks_like_media(head):
    return (head.startswith((b'\x89PNG\r\n',b'\xff\xd8\xff',b'GIF87a',b'GIF89a',b'II*\0',b'MM\0*',b'\0\0\x01\0',b'\x1a\x45\xdf\xa3'))
            or (head[:4]==b'RIFF' and head[8:12]==b'WEBP') or (head[:2]==b'BM' and head[6:10]==b'\0'*4)
            or (head[4:8]==b'ftyp') or head.lstrip().startswith(b'<svg')
            or (head.lstrip().startswith(b'<?xml') and b'<svg' in head))

def audit():
    check((folder/'build.json').is_file(),'run python build.py first')
    try:
        report=json.loads((folder/'build.json').read_text('utf8'))
        hashes={'generated/'+name:info['sha256'] for name,info in report['assets'].items()}
        sources=dict(report['sources'])
    except (ValueError,KeyError,TypeError,AttributeError):
        check(False,'generated/build.json is damaged; rebuild')
    check(all(re.fullmatch(r'generated/[A-Za-z0-9_-]+\.png',k) for k in hashes),'bad asset name in manifest')
    check('generated/hero.png' in hashes and len(hashes)>1,'missing native hero or catalog')
    check({'product.cpp','views.json','engine/render.cpp','engine/viewer.js','generated/scene.js'}<=set(sources),
          'incomplete source list in manifest')
    for rel,sha in {**sources,**hashes}.items():
        p=local(rel,root,'build.json')
        check(p.is_file() and digest(p.read_bytes())==sha,'missing or stale source/render '+rel)
    allowed={(root/x).resolve() for x in hashes}
    for path in root.rglob('*'):
        rel=path.relative_to(root)
        if any(x in rel.parts for x in ('.git','.venv','node_modules','__pycache__')):continue
        check(not path.is_symlink(),'link outside site manifest '+rel.as_posix())
        if not path.is_file(): continue
        ext=path.suffix.lower()
        with path.open('rb') as f: head=f.read(512)
        if ext in MEDIA or (ext not in HTML|SCRIPT|{'.css','.md'} and looks_like_media(head)):
            check(rel.as_posix() in hashes,'untracked image or video '+rel.as_posix())
            continue
        if ext in HTML|SCRIPT|{'.css'} and rel.as_posix()!='generated/scene.js':
            source=path.read_text('utf8')
            check(not re.search(r'data\s*:\s*(?:image|video)/|<image\b|<video\b|<picture\b[^>]*src=',source,re.I),'embedded image or video '+rel.as_posix())
            scan=Scan(path,allowed)
            (scan.html if ext in HTML else scan.css if ext=='.css' else scan.script)(source)
    return report
if __name__=='__main__':
    print('Native asset audit OK:',list(audit()['assets']))
