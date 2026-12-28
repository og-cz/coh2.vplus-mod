"""Vehicle markings with fixed colours (1.7.6). The game paints its marking sheet with the player's colour (shader: mix of tank colour and player colour, the sheet is only the stencil), so
the coloured signs are thin plates of their own, 1 cm above the armour, exactly where the game has its markings: same triangles, second texture place = first one, own coloured sheet with see-through ground.
The tank itself stays the game's file: the new animation list names it at its own place and the plates as one model more (like the commander in the turret)."""
import sys,os,struct,copy,json,re,numpy as np,cv2; sys.path[:0]=['/work','/work/asset']
import mkasset as mk,dual as DU; ck=mk.ck; VA='/work/va/art/armies/'; nm=lambda e:e[3].rstrip(b'\0').decode('latin1'); S_=lambda s:struct.pack('<I',len(s))+s
rd=lambda v,x:open(VA+v+'.'+x,'rb').read()
def trim(D):
    n=struct.unpack_from('<I',D,0)[0]; E=[struct.unpack_from('<3I',D,4+12*i) for i in range(n)]; q=4+12*n; nv,st=struct.unpack_from('<2I',D,q); q+=8; V=np.frombuffer(D[q:q+nv*st],np.uint8).reshape(nv,st); T=D[q+nv*st:]; return E,V,T
SZ={(0,4):12,(1,2):4,(2,2):4,(3,2):4,(4,2):4,(5,2):4,(8,2):4,(9,2):4,(8,3):8,(9,3):8,(1,4):12,(2,4):12,(3,4):12}
def off(E,i,mrg):
    q=0
    for a,_,t in E:
        if a==i: return q,t
        q+=SZ[(a,t)]
def uvs(V,o,t):
    if t==3: return V[:,o:o+8].copy().view('<f4').astype(float)
    B=V[:,o:o+4].astype(float); return np.stack([B[:,2]/256+(B[:,3]%32)/8192,B[:,1]/256+(B[:,0]%32)/8192],1)
def world(b): return DU.skel(b),{}
def pieces(v):
    """all triangles with a marking: (part name, bone, places, texture places)"""
    b=rd(v,'rgm'); L=ck.parse(b); S,W=world(b); low={s[0].lower():s[0] for s in S}; out=[]
    G=next(e for e in next(e for e in L if e[1]==b'MODL')[5] if e[1]==b'MESH')[5][0][5]; N={nm2(e):e[5] for e in G if e[1]==b'NODE'}
    def add(name,bone,P,U):
        d1,d2=U[:,1]-U[:,0],U[:,2]-U[:,0]; a=np.abs(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]); c=U.mean(1)*1024; hi=U.max(1)*1024; lo=U.min(1)*1024
        k=(a>2e-5)&(c[:,0]>262)&~((lo[:,0]>=268)&(hi[:,0]<=368)&(hi[:,1]<=114))
        if k.any(): out.append((name,bone,P[k],U[k]))
    for e in G:
        if e[0]!=b'FOLD': continue
        for t in e[5]:
            if t[1]==b'TRIM':
                E,V,T=trim(t[5][0][5]); o=off(E,9,0)
                if o is None: continue
                n=struct.unpack_from('<I',T,4)[0]; I=np.frombuffer(T[16:16+2*n],'<u2').reshape(-1,3).astype(int); d=N[nm(e)]; q=0; X=[]
                for _ in range(3): l=struct.unpack_from('<I',d,q)[0]; X.append(d[q+4:q+4+l].decode('latin1')); q+=4+l
                nb=struct.unpack_from('<I',T,0)[0]; P=V[:,:12].copy().view('<f4').astype(float)[I]; U=uvs(V,*o)[I]
                bn=low.get(X[2].lower())
                if bn is None: print('   no bone',v,nm(e),X); continue
                W[bn]=d[q:q+48]; add(nm(e),bn,P,U)
            elif t[1]==b'MRGM':
                from rgmio import Rgm
                i=[x for x in walkm(L)].index(id(t)); r=Rgm(b,i); d=r.d; q=5; n=struct.unpack_from('<I',d,1)[0]
                for _ in range(n): c=struct.unpack_from('<I',d,q)[0]; z=q+4+2*c; l=struct.unpack_from('<I',d,z+13)[0]; q=z+17+l
                E=[struct.unpack_from('<3I',d,q+4+12*j) for j in range(struct.unpack_from('<I',d,q)[0])]; o=off(E,9,1)
                if o is None: continue
                tl=bytes(d[r.vo+r.nv*r.st:]); z=4; l=struct.unpack_from('<I',tl,z)[0]; z+=4+l; nb=struct.unpack_from('<I',tl,z)[0]; z+=4; B=[]
                for _ in range(nb): l=struct.unpack_from('<I',tl,z+96)[0]; x=tl[z+100:z+100+l].decode('latin1'); B.append(x); W[low.get(x.lower(),x)]=tl[z:z+48]; z+=100+l
                U=uvs(r.V,*o); P=r.pos(); bi=r.V[:,12:16].astype(int); w=r.V[:,16:20][:,[2,1,0,3]].astype(int); WW=np.zeros((r.nv,len(B)))
                for j in range(4): np.add.at(WW,(np.arange(r.nv),np.minimum(bi[:,j],len(B)-1)),w[:,j])
                for g in r.g:
                    T=r.tri(g[0]); 
                    if not len(T): continue
                    D=WW[T].sum(1).argmax(1)
                    for k in np.unique(D): bn=low.get(B[k].lower()); add(g[0],bn,P[T[D==k]],U[T[D==k]])
    return out,S,W
def walkm(L):
    for e in L:
        if e[1]==b'MRGM': yield id(e)
        elif e[0]==b'FOLD': yield from walkm(e[5])
def shown(v):
    """when the game shows a part: name of the part -> condition"""
    M=next(e for e in next(e for e in ck.parse(rd(v,'rgo')) if e[1]==b'MODL')[5] if e[1]==b'MSBP')[5]; C={}
    for a,c in zip(M[1::2],M[2::2]):
        d=a[5]; l=struct.unpack_from('<I',d)[0]; q=4+l; n=struct.unpack_from('<I',d,q)[0]; q+=4
        for _ in range(n): l=struct.unpack_from('<I',d,q)[0]; C.setdefault(d[q+4:q+4+l].decode('latin1').lower(),[]).append(c); q+=4+l
    return C
def enc(U):
    X=np.clip(np.round(U*8192),0,8191).astype(int); o=np.zeros((len(U),4),np.uint8); o[:,2]=X[:,0]>>5; o[:,3]=0xE0|(X[:,0]&31); o[:,1]=X[:,1]>>5; o[:,0]=X[:,1]&31; return o
_T=[]
def template():
    if not _T:
        L=ck.parse(rd('aef/vehicles/sherman_m4a3/sherman_m4a3','rgm')); G=next(e for e in next(e for e in L if e[1]==b'MODL')[5] if e[1]==b'MESH')[5][0][5]; m=next(e for e in G if nm(e)=='WRK_Body'); E,V,T=trim(m[5][0][5][0][5]); assert V.shape[1]==28,(E,V.shape); _T.append((m,next(e for e in G if e[1]==b'NODE' and nm2(e)=='WRK_Body'),E,T))
    return _T[0]
def nm2(e): d=e[5]; l=struct.unpack_from('<I',d)[0]; return d[4:4+l].decode('latin1')
def fewer(out):
    """1.8.6: not overdecorated: per vehicle one kind of small sign, at most two of it, two swastikas, two eagles, two names, two plates (front and back); crosses all stay"""
    Q=[]   # (cell, area, piece, triangle)
    for i,(n,b,P,U) in enumerate(out):
        a=np.linalg.norm(np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]),axis=1)/2; c=(U.min(1)+U.max(1))/2*1024
        for t in range(len(P)):
            x,y=c[t]; k='cross' if (x>512 and y<508) or (x<512 and 510<=y<766) else 'plate' if x>512 and y>766 else 'name' if x>512 else 'eagle' if y>894 else 'hk' if y>766 else 'sign%d%d'%(x//382,y//127.5)
            Q.append((k,a[t],i,t))
    # triangles that share an edge on the same sign belong together
    par=list(range(len(Q)))
    def f(j):
        while par[j]!=j: j=par[j]
        return j
    D={}
    for j,(k,a,i,t) in enumerate(Q):
        for p in np.round(out[i][2][t]*200).astype(int): D.setdefault((k,*p),[]).append(j)
    for v in D.values():
        for j in v[1:]: par[f(j)]=f(v[0])
    G={}
    for j,q in enumerate(Q): G.setdefault(f(j),[]).append(j)
    B={}
    for g,v in G.items(): B.setdefault(Q[v[0]][0],[]).append((sum(Q[j][1] for j in v),v))
    keep=set(); sg=[(max(x[0] for x in v),k) for k,v in B.items() if k.startswith('sign')]; best=max(sg)[1] if sg else None
    for k,v in B.items():
        if k.startswith('sign') and k!=best: continue
        v.sort(key=lambda x:-x[0])
        for _,js in (v if k=='cross' else v[:2]): keep|=set(js)
    o=[]
    for i,(n,b,P,U) in enumerate(out):
        s=[t for j,(k,a,i_,t) in enumerate(Q) if i_==i and j in keep]
        if s: o.append((n,b,P[s],U[s]))
    print('   signs',{k:len(v) for k,v in B.items()},'kept',best,sum(len(x[2]) for x in o),'of',len(Q),'triangles'); return o
def build(v,sheet,root,name):
    """returns (model, rules, list of what is on it)"""
    out,S,W=pieces(v); out=fewer(out) if sheet in("okw","okd") else out; m0,n0,E,T0=template(); b=rd(v,'rgm'); L=ck.parse(b); MO=next(e for e in L if e[1]==b'MODL'); X=MO[5]; wr=ck.parse(rd('aef/vehicles/sherman_m4a3/sherman_m4a3','rgm')); WX=next(e for e in wr if e[1]==b'MODL')[5]
    tex=[sheet+'_dif',sheet+'_alp','plain_nrm','plain_gls','plain_spc']; pre=root+'marks\\'; ts0=next(e for e in WX if e[1]==b'TSET'); ts=[]
    for t in tex: q=copy.deepcopy(ts0); q[3]=(pre+t).encode()+b'\0'; d=q[5][0][5]; l=struct.unpack_from('<I',d)[0]; q[5][0][5]=S_(b'GENERIC:'+(pre+t).encode())+d[4+l:]; ts.append(q)
    mt=copy.deepcopy(next(e for e in WX if e[1]==b'MTRL' and nm(e)=='sherman_wreck')); mt[3]=b'vplus_marks\0'
    for k,t in zip([e for e in mt[5] if e[1]==b'\0VAR'],tex): d=k[5]; l=struct.unpack_from('<I',d)[0]; k[5]=d[:4+l+4]+S_((pre+t).encode()+b'\0')
    ms=[];nd=[];info=[];C=shown(v); M=[]
    for i,(pn,bone,P,U) in enumerate(out):
        n_='vmark_%02d'%i; fn=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); fn/=np.linalg.norm(fn,axis=1,keepdims=True)+1e-12; vn=np.repeat(fn[:,None],3,1)
        info.append((pn,bone,P,U,fn)); nv=3*len(P); V=np.zeros((nv,28),np.uint8); M.append((n_,C.get(pn.lower(),[None])))
        d1=P[:,1]-P[:,0];d2=P[:,2]-P[:,0];u1=U[:,1]-U[:,0];u2=U[:,2]-U[:,0]; r=u1[:,0]*u2[:,1]-u1[:,1]*u2[:,0]; tg=(d1*u2[:,1:2]-d2*u1[:,1:2])/r[:,None]; tg/=np.linalg.norm(tg,axis=1,keepdims=True)+1e-12; bt=np.cross(fn,tg)*np.sign(r)[:,None]
        ref=orient(v,pn,P,fn); fo=fn*ref[:,None]; Q=(P+fo[:,None]*.012).reshape(-1,3); V[:,:12]=Q.astype('<f4').view(np.uint8).reshape(-1,12)
        for o,w in((12,fo),(16,tg),(20,bt)): V[:,o:o+3]=np.clip(np.round((np.repeat(w,3,0)+1)*127.5),0,255).astype(np.uint8)[:,::-1]
        V[:,24:28]=enc(U.reshape(-1,2)); idx=np.arange(nv).astype('<u2').tobytes()
        me=copy.deepcopy(m0); me[3]=n_.encode()+b'\0'; tr=me[5][0]; tr[3]=me[3]; nT=struct.unpack_from('<I',T0,4)[0]
        tail=T0[16+2*nT:]; l=struct.unpack_from('<I',tail)[0]; tail=S_(b'vplus_marks')+tail[4+l:]
        tr[5][0][5]=struct.pack('<I',len(E))+b''.join(struct.pack('<3I',*e) for e in E)+struct.pack('<2I',nv,28)+V.tobytes()+T0[:4]+struct.pack('<I',nv)+T0[8:12]+struct.pack('<I',nv)+idx+tail
        c=(Q.min(0)+Q.max(0))/2; h=(Q.max(0)-Q.min(0))/2+.01; bv=next(k for k in tr[5] if k[1]==b'BVOL'); bv[5]=b'\x01'+np.r_[c,h].astype('<f4').tobytes()+np.eye(3).astype('<f4').tobytes(); ms.append(me)
        e=copy.deepcopy(n0); e[5]=S_(n_.encode())*2+S_(bone.encode())+W[bone]; nd.append(e)
    me=copy.deepcopy(next(e for e in X if e[1]==b'MESH')); me[3]=b'vplus_marks\0'; g=me[5][0]; g[3]=b'vplus_marks\0'; g[5]=ms+nd
    MO[5]=[copy.deepcopy(next(e for e in X if e[1]==b'INFO'))]+ts+[mt,me]+[[b'DATA',b'MRKS',*_mk(X),struct.pack('<I',0)]]+[e for e in X if e[1]==b'SKEL']
    inf=MO[5][0]; d=bytearray(inf[5]); inf0=d; MO[3]=(pre+name).encode()+b'\0'
    struct.pack_into('<I',d,2,len(ts)); struct.pack_into('<I',d,6,1); inf[5]=bytes(d)
    return b[:36]+ck.ser(L),rules(v,M,pre+name),info
def _mk(X): e=next((e for e in X if e[1]==b'MRKS'),None) or template_mrks(); return e[2],e[3],e[4]
def template_mrks(): return next(e for e in DU.walk(ck.parse(rd('aef/vehicles/sherman_m4a3/sherman_m4a3','rgm')),b'MRKS'))
_O={}
def orient(v,pn,P,fn):
    """+1 where the triangle's own turning already gives the outer side"""
    if v not in _O:
        b=rd(v,'rgm'); _O[v]=side(b)
    return np.full(len(P),_O[v])
def side(b):
    """compare with the normals in the file"""
    from rgmio import Rgm
    s=0
    try:
        i=0
        while 1:
            r=Rgm(b,i); i+=1
            for g in r.g: T=r.tri(g[0]); P=r.pos()[T]; f=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); s+=np.sign((f*r.nrm()[T].mean(1)).sum(1)).sum()
    except (IndexError,AssertionError,StopIteration): pass
    L=ck.parse(b); G=next(e for e in next(e for e in L if e[1]==b'MODL')[5] if e[1]==b'MESH')[5][0][5]
    for e in G:
        if e[0]!=b'FOLD': continue
        for t in e[5]:
            if t[1]!=b'TRIM': continue
            E,V,T=trim(t[5][0][5]); n=struct.unpack_from('<I',T,4)[0]; I=np.frombuffer(T[16:16+2*n],'<u2').reshape(-1,3).astype(int); o,ty=off(E,3,0); P=V[:,:12].copy().view('<f4').astype(float)[I]; N=((V[:,o:o+3].astype(float)/127.5-1)[:,::-1])[I].mean(1); f=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); s+=np.sign((f*N).sum(1)).sum()
    return 1. if s>0 else -1.
def conds(c):
    """variables a condition asks for"""
    d=c[5]; n=struct.unpack_from('<I',d)[0]; q=4; o=[]
    for _ in range(n):
        t=struct.unpack_from('<I',d,q)[0]; l=struct.unpack_from('<I',d,q+5)[0]; a=d[q+9:q+9+l].decode('latin1'); q+=9+l
        if t==2: l=struct.unpack_from('<I',d,q)[0]; o.append((a,d[q+4:q+4+l].decode('latin1'))); q+=4+l
        elif t in(3,4): o.append((a,None)); q+=8
        elif t!=1: raise SystemExit('condition %s'%d)
    return o
def dtbp(d):
    q=4; n=struct.unpack_from('<I',d)[0]; ev=[]; st={}
    def s():
        nonlocal q; l=struct.unpack_from('<I',d,q)[0]; x=d[q+4:q+4+l]; q+=4+l; return x
    for _ in range(n): ev.append(s())
    n=struct.unpack_from('<I',d,q)[0]; q+=4
    for _ in range(n):
        a=s(); k=struct.unpack_from('<I',d,q)[0]; q+=4; V=[s() for _ in range(k)]; st[a.decode('latin1').lower()]=(a,V,s())
    return ev,st,d[q:]
def rules(v,M,label):
    b=rd(v,'rgo'); X=next(e for e in ck.parse(b) if e[1]==b'MODL')[5]; D=next(e for e in X if e[1]==b'DTBP')[5]; ev,st,rest=dtbp(D); t=DU.gun('luger')[1]; L=ck.parse(t); MO=next(e for e in L if e[1]==b'MODL'); Y=MO[5]; MO[3]=label.encode()+b'\0'; g=lambda k:next(e for e in Y if e[1]==k)
    dl=g(b'DTBP'); _,_,tail=dtbp(dl[5]); ms=g(b'MSBP'); h,a0,c0=ms[5][0],ms[5][1],ms[5][2]; al=copy.deepcopy(c0); al[5]=struct.pack('<IIB',1,2,0)+S_(b'damage_state')+S_(b'healthy')+bytes(4); use={'damage_state'}; o=[]; k=0
    for n_,C in M:
        for j,c in enumerate(C):
            a=copy.deepcopy(a0); a[5]=S_(b'show_%02d'%k)+struct.pack('<I',1)+S_(n_.encode()); k+=1; cc=copy.deepcopy(c) if c is not None else copy.deepcopy(al); use|={x[0].lower() for x in conds(cc)}; o+=[a,cc]
    h[5]=struct.pack('<I',k); ms[5][:]=[h]+o; V=[st[u] for u in sorted(use) if u in st]
    dl[5]=struct.pack('<I',0)+struct.pack('<I',len(V))+b''.join(S_(a)+struct.pack('<I',len(w))+b''.join(S_(x) for x in w)+S_(z) for a,w,z in V)+tail
    for k_ in (b'BBPC',b'ACTC'): g(k_)[5][:]=[]
    ls=g(b'LSBP'); ls[5]=ls[5][:1]; ls[5][0][5]=struct.pack('<I',0); return t[:36]+ck.ser(L)
if __name__=='__main__':
    D=json.load(open('/tmp/van.json')); bad=0
    for k in sorted(D):
        v=k[7:]
        try: a,b,i=build(v,'okw','art\\x\\','m_test'); print(v,len(a),len(b),[(p[0],p[1],len(p[2])) for p in i][:30])
        except Exception as e: import traceback; print('!!',v,repr(e)); bad+=1; traceback.print_exc(limit=-2)
    print('bad',bad)
