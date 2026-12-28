"""gear of the game's own soldiers (bags, canteens, rucksack, pouches, ammunition belts, knitted hood) as extra parts for the V+ uniforms"""
from gear import *; import anym
GR='/tmp/gr/gr/art/armies/'; W_='west_german/soldiers/'; D_='german/soldiers/'
SRC={'ap':(W_+'assault_pioneer/assault_pioneer.rgm',1,W_+'assault_pioneer/assault_pioneer_dif'),'fj':(W_+'fallschirmjaeger/fallschirmjaeger.rgm',1,W_+'fallschirmjaeger/fallschirmjaeger_dif'),'hg':(W_+'honour_guard/honour_guard.rgm',0,W_+'honour_guard/honour_guard_dif'),
 'pg':(D_+'panzer_grenadier/panzer_grenadier.rgm',0,D_+'panzer_grenadier/panzer_grenadier_dif'),'hmg':(D_+'hmg/hmg.rgm',0,D_+'hmg/hmg_dif'),'ost':(D_+'ostruppen/ostruppen.rgm',0,D_+'ostruppen/ostruppen_body_dif'),'hood':(D_+'ostruppen/skins/winter/ostruppen.rgm',1,D_+'ostruppen/skins/winter/ostruppen_winter_headband_dif'),'mo':(D_+'mortar/mortar.rgm',0,D_+'mortar/mortar_dif'),'gr':(D_+'grenadier/grenadier.rgm',1,D_+'grenadier/skins/winter/grenadier_dif')}
A=lambda s,*n:[(s,'GEO_accessory_%02d'%i if s in('ap','fj','hg') else 'accessory_%02d'%i) for i in n]
KITS={'a':A('ap',3,4),'b':A('hg',3,5,7),'c':A('mo',2),'d':A('ap',5,1,2),'e':A('pg',3,4)+A('hg',6,4),'f':A('hg',1,2,5)+A('ap',4),'h':A('hood',4),'m':A('hmg',1)+A('hood',4)}
TINT={'hood':(.62,(60,64,62))}   # knitted hood in field gray
RM={}
def src(s):
    if s not in RM: p,k,t=SRC[s]; RM[s]=(Rgm(open(GR+p,'rb').read(),k),anym.tex(GR+t+'.rgt')[...,:3])
    return RM[s]
def shade(s,im):
    """the relief of the game's normal map is drawn into the picture (the part itself gets a flat one)"""
    p=GR+SRC[s][2][:-3]+'nrm.rgt'
    try: n=anym.tex(p).astype(np.float32)
    except Exception: return im
    c=[n[...,i] for i in range(n.shape[2])]; sd=[float(q.std()) for q in c]; i=int(np.argsort(sd)[-1]); x=cv2.resize(c[i],(im.shape[1],im.shape[0]))-float(np.median(c[i])); return (im.astype(np.float32)*(1+np.clip(x/127*.35,-.3,.3))[...,None]).clip(0,255).astype(np.uint8)
def nrmsrc(s):
    """x and y of the game's normal map (alpha and green part of the biggest picture in the file)"""
    import struct,zlib,mkasset as mk; ck=mk.ck; L=ck.parse(open(GR+SRC[s][2][:-3]+'nrm.rgt','rb').read()); dx=next(c for c in next(c for c in L if c[1]==b'TSET')[5] if c[1]==b'TXTR')[5][0][5]; q=lambda t:next(c for c in dx if c[1]==t)[5]; tm,td=q(b'TMAN'),q(b'TDAT'); n=struct.unpack_from('<I',tm)[0]; S=[struct.unpack_from('<2I',tm,4+8*i) for i in range(n)]; p=0; best=None
    for a,z in S:
        r=td[p:p+z]; p+=z; r=zlib.decompress(r) if a!=z else r; lv,w,h,_=struct.unpack_from('<4I',r)
        if best is None or w>best[0]: best=(w,h,r[16:])
    w,h,r=best; B=np.frombuffer(r,np.uint8).reshape((h//4)*(w//4),16); a0,a1=B[:,0].astype(float),B[:,1].astype(float); T=np.zeros((len(B),8)); T[:,0]=a0; T[:,1]=a1; m=a0<=a1
    for k in range(1,7): T[:,k+1]=((7-k)*a0+k*a1)/7
    for k in range(1,5): T[m,k+1]=(((5-k)*a0+k*a1)/5)[m]
    T[m,6]=0; T[m,7]=255; bits=sum(B[:,2+k].astype(np.uint64)<<np.uint64(8*k) for k in range(6)); al=np.stack([T[np.arange(len(B)),(bits>>np.uint64(3*k)&np.uint64(7)).astype(int)] for k in range(16)],1)
    c0,c1=[(B[:,8+2*i].astype(int)|B[:,9+2*i].astype(int)<<8) for i in(0,1)]; g0,g1=[(c>>5&63)*255/63. for c in(c0,c1)]; G=np.stack([g0,g1,(2*g0+g1)/3,(g0+2*g1)/3],1); ix=B[:,12:].copy().view('<u4')[:,0]; gr=np.stack([G[np.arange(len(B)),ix>>(2*k)&3] for k in range(16)],1)
    f=lambda v:v.reshape(h//4,w//4,4,4).transpose(0,2,1,3).reshape(h,w); return np.ascontiguousarray(np.stack([f(al),f(gr)],2).clip(0,255).astype(np.uint8))
def grade(c,s):
    """same look as the uniforms: their muted colours, their depth of light and dark, their worn cloth grain"""
    f=c.astype(np.float32); L=f.mean(2,keepdims=True); hsvs=f.max(2,keepdims=True)-f.min(2,keepdims=True); keep=.80 if s=='hmg' else .52; f=L+(f-L)*keep; f=f*(1-.26)+L*np.array((.80,1.06,1.00),np.float32)*.26 if s!='hmg' else f
    b=cv2.GaussianBlur(f,(0,0),1.6); f=b+(f-b)*1.25; h,w=f.shape[:2]; g=GRAIN()[:h,:w]; f=f*g[...,None]; m=np.median(f.mean(2)); f*=np.clip(36./max(m,1),.50,1.0) if s!='hmg' else .92; o=f.mean(2,keepdims=True); f*=np.where(o>62,(62+(o-62)*.45)/np.maximum(o,1),1.) if s!='hmg' else 1.; return f.clip(0,255).astype(np.uint8)
_g=[]
def GRAIN():
    """wear and fibre like the uniform cloth"""
    if not _g:
        r=np.random.RandomState(11); n=lambda a,b:(lambda q:q/q.std())(cv2.GaussianBlur(r.normal(0,1,(1024,1024)).astype(np.float32),(0,0),sigmaX=a,sigmaY=b)); _g.append((1+.035*n(.7,2.2)+.035*n(2.2,.7)+.045*n(9,9)+.035*n(28,28)).clip(.75,1.25))
    return _g[0]
def bc3xy(xy):
    """normal map blocks: x in the alpha part, y in the green part"""
    h,w=xy.shape[:2]; B=xy.reshape(h//4,4,w//4,4,2).transpose(0,2,1,3,4).reshape(-1,16,2).astype(np.float32); n=len(B); o=np.zeros((n,16),np.uint8); a=B[...,0]; hi,lo=a.max(1),a.min(1); lv=np.stack([hi,lo]+[((7-i)*hi+i*lo)/7 for i in range(1,7)],1); ix=np.abs(a[:,:,None]-lv[:,None]).argmin(2); ix[hi==lo]=0; o[:,0]=hi; o[:,1]=lo; bits=(ix.astype(np.uint64)<<(3*np.arange(16,dtype=np.uint64))).sum(1).astype(np.uint64)
    for j in range(6): o[:,2+j]=(bits>>np.uint64(8*j))&np.uint64(255)
    g=B[...,1]; q=lambda v:np.clip(np.round(v*63/255),0,63).astype(int); H_,L_=q(g.max(1)),q(g.min(1)); d=lambda v:v*255/63.; lv=np.stack([d(H_),d(L_),(2*d(H_)+d(L_))/3,(d(H_)+2*d(L_))/3],1); ix=np.abs(g[:,:,None]-lv[:,None]).argmin(2); ix[H_==L_]=0; c0,c1=H_<<5,L_<<5; o[:,8]=c0&255;o[:,9]=c0>>8;o[:,10]=c1&255;o[:,11]=c1>>8; bits=(ix.astype(np.uint32)<<(2*np.arange(16,dtype=np.uint32))).sum(1).astype(np.uint32)
    for j in range(4): o[:,12+j]=bits>>(8*j)&255
    return o
def write_nrm(tplb,ck):
    """the sheet's normal map in the container of a game normal map"""
    import struct,zlib; atlas(); xy=_c['nm']; L=ck.parse(tplb); dx=next(c for c in next(c for c in L if c[1]==b'TSET')[5] if c[1]==b'TXTR')[5][0][5]; g=lambda t:next(c for c in dx if c[1]==t); tm=g(b'TMAN')[5]; n=struct.unpack_from('<I',tm)[0]; S=[struct.unpack_from('<2I',tm,4+8*i) for i in range(n)]; td=g(b'TDAT')[5]; q=0; o=b''; nt=struct.pack('<I',n)
    for a,z in S:
        r=td[q:q+z]; q+=z; r=zlib.decompress(r) if a!=z else r; lv,w,h,_=struct.unpack_from('<4I',r); W_,H_=max(4,(w+3)//4*4),max(4,(h+3)//4*4); b=bc3xy(cv2.resize(xy,(W_,H_),interpolation=cv2.INTER_AREA)).tobytes(); assert len(b)==len(r)-16,(len(b),len(r)); r=r[:16]+b; c=zlib.compress(r,9); c=c if len(c)<len(r) else r; nt+=struct.pack('<2I',len(r),len(c)); o+=c
    g(b'TMAN')[5]=nt; g(b'TDAT')[5]=o; return tplb[:36]+ck.ser(L)
def items():
    """every part once: triangles, points, picture area"""
    o={}
    for k in KITS.values():
        for s,g in k:
            if (s,g) in o: continue
            r,im=src(s); T=r.tri(g); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; u=np.unique(T); m=np.full(r.nv,-1); m[u]=range(len(u)); U=r.uv()[u]; H,W=im.shape[:2]; a=np.floor(U.min(0)*(W,H)).astype(int)-3; b=np.ceil(U.max(0)*(W,H)).astype(int)+3; o[s,g]=dict(P=r.pos()[u],T=m[T],N=r.nrm()[u],B=r.V[u][:,20:32].copy(),U=U*(W,H)-a,a=a,b=b,s=s)
    return o
def islands(o):
    """areas of the pictures that are really used (overlapping ones joined): [source, x0,y0,x1,y1]"""
    R=[]
    for k,i in o.items():
        n=len(i['P']); p=list(range(n))
        def f(x):
            while p[x]!=x: p[x]=p[p[x]]; x=p[x]
            return x
        for t in i['T']: p[f(t[0])]=f(t[1]); p[f(t[1])]=f(t[2])
        g=np.array([f(x) for x in range(n)]); i['px']=i['U']+i['a']
        for q in np.unique(g): v=i['px'][g==q]; R.append([i['s'],*np.floor(v.min(0)-3).astype(int),*np.ceil(v.max(0)+3).astype(int)])
    ch=True
    while ch:
        ch=False; N=[]
        for r in R:
            for m in N:
                if m[0]==r[0] and min(m[3],r[3])>max(m[1],r[1]) and min(m[4],r[4])>max(m[2],r[2]): m[1:]=[min(m[1],r[1]),min(m[2],r[2]),max(m[3],r[3]),max(m[4],r[4])]; ch=True; break
            else: N.append(list(r))
        R=N
    return R
def pack_(R,S=1024):
    for f in np.arange(1.,.2,-.02):
        L=sorted(range(len(R)),key=lambda j:-(R[j][4]-R[j][2])); x=y=h=0; pl={}; ok=True
        for j in L:
            w_,h_=int(np.ceil((R[j][3]-R[j][1])*f)),int(np.ceil((R[j][4]-R[j][2])*f))
            if x+w_>S: x=0; y+=h; h=0
            if y+h_>S-26 or w_>S: ok=False; break
            pl[j]=(x,y,w_,h_); x+=w_; h=max(h,h_)
        if ok: return f,pl
    raise SystemExit('sheet too small')
_c={}
def sheet():
    if not _c:
        o=items(); R=islands(o); f,pl=pack_(R); im=np.zeros((1024,1024,3),np.uint8); NM=np.full((1024,1024,2),128,np.uint8); sh={}
        for j,(x,y,w,h) in pl.items():
            s,x0,y0,x1,y1=R[j]
            if s not in sh: sh[s]=src(s)[1]
            t=sh[s]; c=np.take(np.take(t,range(y0,y1),0,mode='wrap'),range(x0,x1),1,mode='wrap'); c=cv2.resize(c,(w,h),interpolation=cv2.INTER_AREA)
            if s in TINT: q,col=TINT[s]; L=c.astype(np.float32).mean(2); c=(np.array(col,np.float32)*((L/np.median(L)).clip(.4,1.7)**q)[...,None]).clip(0,255).astype(np.uint8)
            nm=nrmsrc(s); q=np.take(np.take(nm,range(y0*nm.shape[0]//t.shape[0],max(y0*nm.shape[0]//t.shape[0]+1,y1*nm.shape[0]//t.shape[0])),0,mode='wrap'),range(x0*nm.shape[1]//t.shape[1],max(x0*nm.shape[1]//t.shape[1]+1,x1*nm.shape[1]//t.shape[1])),1,mode='wrap'); NM[y:y+h,x:x+w]=cv2.resize(q,(w,h),interpolation=cv2.INTER_AREA)
            if s=='pg': c=c.astype(np.float32); b_=c[...,0:1]>c[...,2:3]; c=np.where(b_,c.mean(2,keepdims=True)*np.array((.72,.98,1.02)),c).clip(0,255).astype(np.uint8)   # MP 40 pouches: canvas, not blue
            im[y:y+h,x:x+w]=grade(c,s)
        for i in o.values():
            uv=np.zeros((len(i['P']),2)); done=np.zeros(len(uv),bool)
            for j,(x,y,w,h) in pl.items():
                s,x0,y0,x1,y1=R[j]; q=i['px']; m=(~done)&(s==i['s'])&(q[:,0]>=x0+2)&(q[:,0]<=x1-2)&(q[:,1]>=y0+2)&(q[:,1]<=y1-2); uv[m]=((q[m]-(x0,y0))*(w/float(x1-x0),h/float(y1-y0))+(x,y))/1024.; done|=m
            assert done.all(); i['uv']=uv
        _c['o'],_c['im'],_c['f'],_c['nm']=o,im,f,NM
    return _c
TOR=HI[(np.abs(HP[HI][:,0])<.21)&(HP[HI][:,1]>.95)&(HP[HI][:,1]<1.58)]
def swell(P,s,coat):
    """long coats are wider than the tunic"""
    if s=='hood' or not coat: return P
    q=P.copy(); k=.016 if s=='hmg' else .010; d=P*[1,0,1]-[0,0,.03]; q+=d/(np.linalg.norm(d,axis=1)[:,None]+1e-9)*k; return q
def rgm(letter,coat=False):
    c=sheet(); P=[];U=[];T=[];N=[];BB=[];own=[]; n=0; hat=np.unique(HB.tri('hat')); hv=hat[np.argmax(HB.V[hat][:,18])]
    for k in KITS[letter]:
        i=c['o'][k]; p=swell(i['P'],i['s'],coat); P.append(p); U.append(i['uv']); T.append(i['T']+n); N.append(i['N']); BB.append(i['B']); n+=len(p)
        if i['s']=='hood': own+=[hv if y>1.69 else HI[np.argmin(np.linalg.norm(HP[HI]-q,axis=1))] for q,y in zip(p,p[:,1])]
        elif i['s']=='hmg': own+=[TOR[np.argmin(np.linalg.norm(HP[TOR]-q,axis=1))] for q in p]
        else: m=p.mean(0)*[1,1,.8]; a=TOR[np.argmin(np.linalg.norm(HP[TOR]-m,axis=1))]; own+=[a]*len(p)   # stiff things move in one piece
    if letter=='c':   # binoculars on the chest
        z=Kit(); binos(z); p,u,t=z.raw(); u=bin_uv(u); P.append(p);U.append(u);T.append(t+n);N.append(np.zeros((len(p),3)));own+=[TOR[np.argmin(np.linalg.norm(HP[TOR]-[0,1.42,.1],axis=1))]]*len(p); n+=len(p)
    return put(np.vstack(P),np.vstack(U),np.vstack(T),np.vstack(N),np.array(own),np.vstack(BB))
def bin_uv(u):
    """binoculars use a black leather corner of the sheet"""
    x,y,w,h=BLK(); return np.stack([x+(u[:,0]%.25)*4*w,y+(u[:,1]%.25)*4*h],1)
def BLK():
    im=sheet()['im']; im[1000:1024,1000:1024]=(26,26,28); return 1003/1024.,1003/1024.,17/1024.,17/1024.
def put(P,U,T,N,own,raw=None):
    r=Rgm(rd(F_HMG)); h0=int(np.unique(r.tri('hat'))[0]); a0=int(r.tri('accessory_01').min()); pool=np.array([i for i in list(HI)+[j for j in range(r.nv) if j not in set(HI)] if i not in(h0,a0)]); assert len(P)<=len(pool) and len(T)<=len(r.tri('body'))+len(r.tri('accessory_01')),(len(P),len(T)); i=pool[:len(P)]; V0=r.V.copy(); r.V[i]=V0[own]; r.setpos(i,P); r.setuv(i,U.clip(0,.9995))
    fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); M=np.zeros((len(P),3))
    for k in range(3): np.add.at(M,T[:,k],fn)
    M/=np.linalg.norm(M,axis=1)[:,None]+1e-9; z=np.linalg.norm(N,axis=1)<.1; s=np.sign((M*N).sum(1)[~z].mean()) if (~z).any() else 1; N=np.where(z[:,None],M*(s or 1),N); r.setvec(i,20,N); t=np.cross([0,1,0],N); t[np.linalg.norm(t,axis=1)<.1]=[1,0,0]; r.setvec(i,24,np.cross(N,t)); r.setvec(i,28,t)
    if raw is not None: r.V[i[:len(raw)],20:32]=raw   # the game's own light directions
    nb=len(r.tri('body')); r.put('body',i[T[:nb]]); r.put('hat',np.full((1,3),h0)); r.put('accessory_01',i[T[nb:]] if len(T)>nb else np.full((1,3),a0)); return r.out(True)
def atlas():
    BLK()
    if 'hair' not in _c: import hair; hair.paint(sheet()['im']); _c['hair']=1
    return sheet()['im']
if __name__=='__main__':
    print('scale',sheet()['f'])
    for l in KITS: b=rgm(l); q=Rgm(b); print(l,sum(len(c['P']) for c in [sheet()['o'][k] for k in KITS[l]]),len(b))
    cv2.imwrite('/tmp/c.png',atlas())
