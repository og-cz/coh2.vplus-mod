"""Rifle trace of the Volksgrenadiers, drawn on the real bullet. The engine draws no fx_tracer for weapons that fire a bullet entity."""
import struct,base64
S=lambda b:struct.pack('<I',len(b))+b
SH='/tmp/w4/ArtHigh__art__armies__common__projectiles__shell_light__shell_light.'
def chunks(d,o,e):
    while o<e:
        sz,nl=struct.unpack_from('<2I',d,o+12); b=o+28+nl; yield o,b,b+sz,d[o:o+8],d[o+28:b]; o=b+sz
def edit(d,o,e,fn):
    """rebuild chunks o..e; fn(type,name,body)->body | None (drop)"""
    out=b''
    for h,b,x,ty,nm in chunks(d,o,e):
        body=edit(d,b,x,fn) if ty[:4]==b'FOLD' else d[b:x]
        body=fn(ty,nm.rstrip(b'\0'),body)
        if body is None: continue
        out+=d[h:h+12]+struct.pack('<I',len(body))+d[h+16:b]+body
    return out
def fx(kind,f,delay=0.,**kw):
    p=dict(position='self',orientation='self',length='1.0',scale='1.0',self_marker='',other='self',other_marker='random',spawn_offscreen='true',stop_with_marker='false',always_visible='false'); p.update(kw)
    r=S(kind)+struct.pack('<2I',len(p)+1,2)[:4]
    r+=S(b'fx')+S(f.encode())
    for k,v in p.items(): r+=S(k.encode())+S(v.encode())
    return r+struct.pack('<f',delay)
def bullet(actions):
    d=open(SH+'rgo','rb').read()
    def fn(ty,nm,b):
        if ty==b'FOLDBVBP' and nm==b'SFX_B_incoming_tank_gun': return None      # no shell noise on a rifle bullet
        if ty==b'DATAACTN' and nm==b'fx_tankgun': return struct.pack('<I',len(actions))+b''.join(actions)
        return b
    return d[:36]+edit(d,36,len(d),fn),open(SH+'rgm','rb').read()
def gun(d,extra):
    def fn(ty,nm,b):
        if ty==b'DATAACTN' and nm==b'kar98_fire_fx': return struct.pack('<I',struct.unpack_from('<I',b)[0]+len(extra))+b[4:]+b''.join(extra)
        return b
    return d[:36]+edit(d,36,len(d),fn)
def beam(w,rgb=None,length=None):
    b=base64.b64decode(open('/tmp/rifle_tracer.b64').read()); b=b.replace(struct.pack('<2f',.15,.15),struct.pack('<2f',w,w))
    c=b'\x50\x8e\xc2\xff'; assert b.count(c)==2
    if rgb: b=b.replace(c,bytes(rgb[::-1])+b'\xff')
    if length: assert b.count(struct.pack('<2f',-20,-20))==1; b=b.replace(struct.pack('<2f',-20,-20),struct.pack('<2f',-length,-length))
    return b
if __name__=='__main__':
    d=open(SH+'rgo','rb').read(); assert d[:36]+edit(d,36,len(d),lambda t,n,b:b)==d
    r=open('/tmp/an/q/art/armies/german/weapons/rifle_kar98/rifle_kar98.rgo','rb').read(); assert r[:36]+edit(r,36,len(r),lambda t,n,b:b)==r
    i=d.find(b'fx_tankgun\0\1')+11; a=fx(b'fx_attach','fx_weapons\\tracers\\small_shell',scale='1',self_marker='marker_motion_blur',stop_with_marker='true'); print(d[i:i+274]); print(a)
