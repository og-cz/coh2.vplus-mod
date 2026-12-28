import sys,os,ctypes,pickle,re,numpy as np,cv2; sys.path[:0]=['/home/claude','/home/claude/asset']; import anym,rgt
R=ctypes.CDLL('/home/claude/asset/ras.so'); ME='art/armies/7e3d90b4c15a4f86a2d85b0f9c61e7d3/'; A='/tmp/m184/art/armies/'; TC={}
SK=('wreck','wrk','crush','dmg','destroy','orphan','shadow','damage','_dam')
def texture(m,F):
    if m not in TC:
        if m.lower().endswith('leaf_dif'): TC[m]=cv2.imread('/tmp/p184/leaf.png',-1); return TC[m]
        if re.search(r'marks.(okw|ost|[ks]\d\d)_dif$',m.lower()): TC[m]=cv2.imread('/tmp/p184/m_%s.png'%m.lower().split('marks')[1][1:-4],-1); return TC[m]
        p=m.lower().replace('\\','/'); hit=next((k for k in F if k.lower()==p+'.rgt' or k.lower().endswith('/'+p.split('/')[-1]+'.rgt')),None)
        if hit: open('/tmp/_v%d.rgt'%os.getpid(),'wb').write(F[hit]); f='/tmp/_v%d.rgt'%os.getpid()
        else:
            b=p.split('/')[-1]+'.rgt'; f=next((os.path.join(d,x) for r in(A,'/home/claude/iron/mdl/data/art/armies') for d,_,X in os.walk(r) for x in X if x.lower()==b),None)
        if f is None: TC[m]=None
        else: i=rgt.decode(*max(rgt.mips(f)[0],key=lambda x:x[0]))[0]; TC[m]=np.dstack([i[...,:3],i[...,3] if i.shape[2]==4 and 'marks' in str(hit) else np.full(i.shape[:2],255,np.uint8)]).astype(np.uint8)
    return TC[m]
def tri(F,name,path=None):
    b=F[path] if path else F[ME+'vehicles/%s/%s.rgm'%(name,name)]; open('/tmp/_v%d.rgm'%os.getpid(),'wb').write(b); P,mats=anym.load('/tmp/_v%d.rgm'%os.getpid()); o=[]
    import marks as MA,struct
    G=[e for e in next(e for e in MA.ck.parse(b) if e[1]==b'MODL')[5] if e[1]==b'MESH'][0][5][0][5]; X=[]
    for e in G:
        for t in (e[5] if e[0]==b'FOLD' else []):
            if t[1]==b'TRIM':
                E,V,T=MA.trim(t[5][0][5]); n=struct.unpack_from('<I',T,4)[0]; I=np.frombuffer(T[16:16+2*n],'<u2').astype(int); tl=T[16+2*n:]; l=struct.unpack_from('<I',tl)[0]; k=MA.off(E,8,0)
                if k: X.append((e[3].rstrip(b'\0').decode('latin1'),[('',I)],V[:,:12].copy().view('<f4'),MA.uvs(V,*k),0,tl[4:4+l].decode('latin1')))
    if X:
        md={}
        for e in next(e for e in MA.ck.parse(b) if e[1]==b'MODL')[5]:
            if e[1]==b'MTRL':
                for k in e[5]:
                    if k[1]==b'\0VAR' and k[5].endswith(b'_dif\0') and b'diffusetex' in k[5][:20]: md[e[3].rstrip(b'\0').decode('latin1').lower()]=re.search(rb'(art[\\\w]+_dif)\0$',k[5]).group(1).decode('latin1')
        if not P: mats={x[0]:md.get(x[5].lower(),'') for x in X}; P=X
    for n,g,p,uv,st,el in P:
        m=mats.get(n,'')
        if any(x in (n+' '+m).lower() for x in SK): continue
        t=texture(m,F)
        if t is None: t=np.dstack([np.full((4,4,3),70,np.uint8),np.full((4,4),255,np.uint8)])
        for a,q in g:
            if any(x in a.lower() for x in SK) or not len(q): continue
            q=np.asarray(q).reshape(-1,3).astype(int); o.append((p[q].astype(float),uv[q].astype(np.float32),t))
    return o
def draw(L,W=520,H=380,yaw=215,pitch=22,gain=2.0):
    a,b=np.radians(yaw),np.radians(pitch); M=np.array([[np.cos(a),0,np.sin(a)],[np.sin(a)*np.sin(b),np.cos(b),-np.cos(a)*np.sin(b)],[-np.sin(a)*np.cos(b),np.sin(b),np.cos(a)*np.cos(b)]]); Q=np.vstack([x[0].reshape(-1,3) for x in L])@M.T
    k=2; lo,hi=np.percentile(Q,.1,0),np.percentile(Q,99.9,0); s=min((W-24)/(hi[0]-lo[0]),(H-24)/(hi[1]-lo[1]))*k; c=(lo+hi)/2; Z=np.full((H*k,W*k),-1e9,np.float32); I=np.full((H*k,W*k,3),(128,126,124),np.uint8).copy(); li=np.array([.35,.75,.55]); li/=np.linalg.norm(li)
    for P,U,t in L:
        q=P@M.T; n=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-9; nn=n@M.T; nn*=np.where(nn[:,2:]<0,-1,1); sh=(gain*(.42+.62*np.clip(nn@li,0,1))).astype(np.float32); X=np.stack([W*k/2-(q[...,0]-c[0])*s,H*k/2-(q[...,1]-c[1])*s,q[...,2]*s],-1).astype(np.float32).copy(); t=np.ascontiguousarray(t); u=np.ascontiguousarray(U)
        pp=lambda a:a.ctypes.data_as(ctypes.c_void_p); R.ras(len(q),pp(X),pp(u),pp(sh),pp(t),t.shape[1],t.shape[0],W*k,H*k,pp(Z),pp(I))
    return cv2.resize(I,(W,H),interpolation=cv2.INTER_AREA)
def sheet(F,items,out,cols=4,**kw):
    V=[]
    for names,label in items:
        L=[]
        for n in names: L+=tri(F,n) if '/' not in n else tri(F,None,n)
        i=draw(L,**kw); cv2.rectangle(i,(0,0),(i.shape[1],24),(40,40,40),-1); cv2.putText(i,label,(6,17),0,.5,(255,255,255),1,cv2.LINE_AA); V.append(i)
    while len(V)%cols: V.append(V[0]*0)
    cv2.imwrite(out,np.vstack([np.hstack(V[k:k+cols]) for k in range(0,len(V),cols)]),[1,88])
if __name__=='__main__':
    F,t=pickle.load(open(sys.argv[1],'rb')); sheet(F,[(('pv_tiger_okw','mv_tiger_okw'),'Tiger OKW'),(('pv_tiger_ost','mv_tiger_ost'),'Tiger Ostheer'),(('pg_pak40_okw','pl_pak40'),'Pak 40 OKW leaves'),(('pg_pak40_ost',),'Pak 40 Ost'),(('pg_pak36_okw',),'Pak 36 OKW'),(('pg_pak36_ost','pl_pak36'),'Pak 36 Ost leaves')],'/tmp/p184/v.jpg',3)
