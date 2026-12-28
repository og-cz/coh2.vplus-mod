"""adds picture names to the script part of an icon file of the game (each picture needs a class of its own there, else the game draws nothing)"""
import struct
class R:
    def __init__(s,b): s.b=b; s.o=0
    def u(s):
        r=k=0
        while 1:
            c=s.b[s.o]; s.o+=1; r|=(c&127)<<k; k+=7
            if c<128 or k>=35: return r
    def n(s,k): s.o+=k; return s.b[s.o-k:s.o]
def w(v):
    o=b''; v&=0xffffffff
    while v>127: o+=bytes([v&127|128]); v>>=7
    return o+bytes([v])
def parse(b):
    r=R(b); A={'ver':r.n(4)}
    pool=lambda f:[f() for _ in range(max(0,r.u()-1))]
    A['int']=pool(r.u); A['uint']=pool(r.u); A['dbl']=pool(lambda:r.n(8)); A['str']=pool(lambda:r.n(r.u())); A['ns']=pool(lambda:(r.n(1)[0],r.u())); A['nss']=pool(lambda:[r.u() for _ in range(r.u())])
    def mn():
        k=r.n(1)[0]
        if k in(7,0xd): return (k,r.u(),r.u())
        if k in(0xf,0x10): return (k,r.u())
        if k in(0x11,0x12): return (k,)
        if k in(9,0xe): return (k,r.u(),r.u())
        if k in(0x1b,0x1c): return (k,r.u())
        if k==0x1d: q=r.u(); return (k,q,tuple(r.u() for _ in range(r.u())))
        raise SystemExit('multiname %x'%k)
    A['mn']=pool(mn)
    def method():
        p=r.u(); ret=r.u(); ps=[r.u() for _ in range(p)]; nm=r.u(); fl=r.n(1)[0]; op=[(r.u(),r.n(1)[0]) for _ in range(r.u())] if fl&8 else None; pn=[r.u() for _ in range(p)] if fl&0x80 else None; return [ret,ps,nm,fl,op,pn]
    A['meth']=[method() for _ in range(r.u())]; A['meta']=[(r.u(),[(r.u(),r.u()) for _ in range(r.u())]) for _ in range(r.u())]
    def traits():
        o=[]
        for _ in range(r.u()):
            n=r.u(); k=r.n(1)[0]; t=k&15
            if t in(0,6): a=r.u(); b_=r.u(); c=r.u(); d=r.n(1)[0] if c else None; x=(a,b_,c,d)
            else: x=(r.u(),r.u())
            o.append([n,k,x,[r.u() for _ in range(r.u())] if k&0x40 else None])
        return o
    def inst():
        n=r.u(); s=r.u(); f=r.n(1)[0]; p=r.u() if f&8 else None; i=[r.u() for _ in range(r.u())]; ii=r.u(); return [n,s,f,p,i,ii,traits()]
    c=r.u(); A['inst']=[inst() for _ in range(c)]; A['cls']=[[r.u(),traits()] for _ in range(c)]; A['scr']=[[r.u(),traits()] for _ in range(r.u())]
    A['body']=[[r.u(),r.u(),r.u(),r.u(),r.u(),r.n(r.u()),[[r.u() for _ in range(5)] for _ in range(r.u())],traits()] for _ in range(r.u())]
    assert r.o==len(b),(r.o,len(b)); return A
def dump(A):
    L=lambda x:w(len(x)+1 if x else 0); o=A['ver']+L(A['int'])+b''.join(map(w,A['int']))+L(A['uint'])+b''.join(map(w,A['uint']))+L(A['dbl'])+b''.join(A['dbl'])+L(A['str'])+b''.join(w(len(s))+s for s in A['str'])+L(A['ns'])+b''.join(bytes([k])+w(v) for k,v in A['ns'])+L(A['nss'])+b''.join(w(len(s))+b''.join(map(w,s)) for s in A['nss'])+L(A['mn'])
    for m in A['mn']: o+=bytes([m[0]])+(w(m[1])+w(len(m[2]))+b''.join(map(w,m[2])) if m[0]==0x1d else b''.join(map(w,m[1:])))
    o+=w(len(A['meth']))
    for ret,ps,nm,fl,op,pn in A['meth']: o+=w(len(ps))+w(ret)+b''.join(map(w,ps))+w(nm)+bytes([fl])+(w(len(op))+b''.join(w(a)+bytes([b]) for a,b in op) if op is not None else b'')+(b''.join(map(w,pn)) if pn is not None else b'')
    o+=w(len(A['meta']))+b''.join(w(n)+w(len(i))+b''.join(w(a)+w(b) for a,b in i) for n,i in A['meta'])
    def tr(T):
        q=w(len(T))
        for n,k,x,m in T: q+=w(n)+bytes([k])+(w(x[0])+w(x[1])+w(x[2])+(bytes([x[3]]) if x[3] is not None else b'') if len(x)==4 else w(x[0])+w(x[1]))+(w(len(m))+b''.join(map(w,m)) if m is not None else b'')
        return q
    o+=w(len(A['inst']))+b''.join(w(n)+w(s)+bytes([f])+(w(p) if p is not None else b'')+w(len(i))+b''.join(map(w,i))+w(ii)+tr(t) for n,s,f,p,i,ii,t in A['inst'])+b''.join(w(c)+tr(t) for c,t in A['cls'])
    return o+w(len(A['scr']))+b''.join(w(c)+tr(t) for c,t in A['scr'])+w(len(A['body']))+b''.join(b''.join(map(w,x[:5]))+w(len(x[5]))+x[5]+w(len(x[6]))+b''.join(b''.join(map(w,e)) for e in x[6])+tr(x[7]) for x in A['body'])
OPS={0x30:0,0xd0:0,0x47:0,0x1d:0,0xd1:0,0xd2:0,0xd3:0,0x60:1,0x65:-1,0x58:1,0x68:1,0x5d:1,0x49:1,0x24:-1,0x2d:1,0x25:1}
def code(c):
    r=R(c); o=[]
    while r.o<len(c):
        k=r.n(1)[0]; assert k in OPS,hex(k); o.append([k,r.u() if OPS[k]==1 else r.n(1)[0] if OPS[k]==-1 else None])
    return o
def uncode(o): return b''.join(bytes([k])+(w(v) if OPS[k]==1 else bytes([v]) if OPS[k]==-1 else b'') for k,v in o)
def add(b,like,names):
    """names: list of bytes; every new class is a copy of the class `like`"""
    a=b.index(b'\0',4)+1; A=parse(b[a:]); assert dump(A)==b[a:]
    si=A['str'].index(like)+1; qi=[i+1 for i,m in enumerate(A['mn']) if m[0]==7 and m[2]==si]; ci=next(i for i,x in enumerate(A['inst']) if x[0] in qi); sc=next(s for s in A['scr'] if any(t[1]&15==4 and t[2][1]==ci for t in s[1])); body={x[0]:x for x in A['body']}; import copy
    assert len(sc[1])==1,('one script per class expected',len(sc[1]))
    for n in names:
        assert n not in A['str']; A['str'].append(n); s=len(A['str']); q=A['inst'][ci][0]; A['mn'].append((7,A['mn'][q-1][1],s)); nq=len(A['mn']); c=len(A['inst'])
        def meth(i,edit=None):
            m=copy.deepcopy(A['meth'][i]); m[2]=s if m[2]==si else m[2]; A['meth'].append(m); j=len(A['meth'])-1; x=copy.deepcopy(body[i]); x[0]=j
            if edit: x[5]=uncode(edit(code(x[5])))
            A['body'].append(x); return j
        I=copy.deepcopy(A['inst'][ci]); assert not I[6]; I[0]=nq
        if I[3] is not None and A['ns'][I[3]-1][1]==si: A['ns'].append((A['ns'][I[3]-1][0],s)); I[3]=len(A['ns'])
        I[5]=meth(I[5]); K=copy.deepcopy(A['cls'][ci]); assert not K[1]; K[0]=meth(K[0]); z=[0,0]
        def ed(O):
            for e in O:
                if e[0]==0x58 and e[1]==ci: e[1]=c; z[0]+=1
                elif e[1] is not None and OPS[e[0]]==1 and e[0] in(0x68,0x5d,0x60) and e[1] in qi: e[1]=nq; z[1]+=1
            return O
        S=copy.deepcopy(sc); S[0]=meth(S[0],ed); assert z[0]==1 and z[1]>=1,z; t=S[1][0]; assert t[0] in qi; t[0]=nq; t[2]=(t[2][0],c); A['inst'].append(I); A['cls'].append(K); A['scr'].insert(len(A['scr'])-1,S)
    o=dump(A); assert dump(parse(o))==o; return b[:a]+o
