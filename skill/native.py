"""C++ renders the final RGBA samples. Python packages those bytes losslessly."""
import json,hashlib,math,struct,zlib,re
from array import array
from limits import BuildError, run, setting, clean_env, RUN_ENV
def digest(x): return hashlib.sha256(x).hexdigest()
def chunk(tag,data):
    return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
def png(w,h,rgba):
    stride=4*w
    if len(rgba)!=stride*h: raise ValueError('Incomplete render')
    rows=b''.join(b'\0'+rgba[y:y+stride] for y in range(0,len(rgba),stride))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+
            chunk(b'IDAT',zlib.compress(rows,7))+chunk(b'IEND',b''))
def color(value):
    """Same contract as engine/viewer.js: integer 0..0xFFFFFF or "#RRGGBB"."""
    if type(value) is int and 0<=value<=0xffffff: return value
    if isinstance(value,str) and re.fullmatch('#[0-9a-fA-F]{6}',value): return int(value[1:],16)
    raise ValueError(f'Invalid color {value!r}: use an integer 0..0xFFFFFF or "#RRGGBB"')
def number(value,name):
    if type(value) not in (int,float) or not math.isfinite(value): raise ValueError(name+' must be a finite number')
    return value
def render(root,exe,scene,out):
    views=json.loads((root/'views.json').read_text('utf8'))
    if 'hero' not in views or len(views)<2:raise ValueError('Define hero and each sellable variant in views.json')
    if len(views)>64:raise ValueError('At most 64 views')
    ids={p['id'] for p in scene['parts']}
    records={}
    for name,cfg in views.items():
        if not re.fullmatch('[A-Za-z0-9_-]+',name): raise ValueError('View id')
        unknown=set(cfg)-{'size','yaw','pitch','distance','pan','colors','parts','progress','omit','spin'}
        if unknown: raise ValueError(str(unknown))
        w,h=cfg.get('size',[768,768])
        if not(type(w) is int and type(h) is int and 64<=w<=3072 and 64<=h<=3072): raise ValueError('Size 64..3072')
        colors=cfg.get('colors',{});transforms=cfg.get('parts',{});omit=cfg.get('omit',[]);spins=cfg.get('spin',{})
        if not(isinstance(colors,dict) and isinstance(transforms,dict) and isinstance(spins,dict) and isinstance(omit,list)):
            raise ValueError('colors and parts are objects, omit is a list ('+name+')')
        if (set(colors)|set(omit)|set(transforms)|set(spins))-ids: raise ValueError('Unknown mesh id for '+name)
        parts=[p for p in scene['parts'] if p['id'] not in omit]
        if not parts: raise ValueError('View omits every part: '+name)
        camera=[number(cfg.get(k,d),k) for k,d in (('yaw',0),('pitch',0),('distance',4),('pan',0))]
        buf=bytearray(struct.pack('<IIIffff',w,h,len(parts),*camera))
        for p in parts:
            n=len(p['vertices'])//6
            c=color(colors.get(p['id'],p['color']))
            progress=number(transforms.get(p['id'],cfg.get('progress',0)),'progress')
            buf.extend(struct.pack('<III15f',n,len(p['indices']),c,p['rough'],p['metal'],p.get('env',0),*p['pivot'],*p['travel'],*p['axis'],p['angle'],progress,number(spins.get(p['id'],0),'spin')))
            buf.extend(array('f',p['vertices']).tobytes())
            detail=p.get('detail')
            if detail is not None:
                if len(detail)!=n*4:raise ValueError('Expected AO, tint, u, v per vertex')
                buf.extend(array('f',(v for i in range(0,len(detail),4) for v in (detail[i]/255.,detail[i+1]/180.))).tobytes())
            else:buf.extend(struct.pack('<ff',1,1)*n)
            buf.extend(array('I',p['indices']).tobytes())
        rgba=run([str(exe)],what='render view '+name,cwd=out,env=clean_env(RUN_ENV),data=bytes(buf),
                 timeout=setting('SAQL_RENDER_TIMEOUT',180),max_output=w*h*4)
        file=out/(name+'.png')
        content=png(w,h,rgba);file.write_bytes(content)
        records[file.name]=dict(sha256=digest(content),size=[w,h],view=name,renderer='engine/render.cpp')
    return records
