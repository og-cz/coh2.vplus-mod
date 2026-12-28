"""more things on the head, made from the game's own soldiers: field cap (sniper), helmet with chin strap (Volksgrenadier, winter), paratrooper helmet, cloth covers; and an eye patch"""
import glob,numpy as np,cv2,anym,meshes as M; from rgmio import Rgm
A='/tmp/gr/gr/art/armies/'
SRC={'m43':('german/soldiers/sniper/sniper','hat_01','sniper_dif',(.90,1.0,.93),.66),'strap':('west_german/soldiers/volksgrenadier/skins/winter/volksgrenadier','GEO_helmet','volksgrenadier_dif',(1,1,1),1.),'para':('west_german/soldiers/fallschirmjaeger/fallschirmjaeger','GEO_helmet','fallschirmjaeger_dif',(1,1,1),.62),'band':('german/soldiers/grenadier/grenadier','hat','grenadier_hat_dif',(1,1,1),.62),'cover':('german/soldiers/panzer_grenadier/panzer_grenadier','hat','panzer_grenadier_dif',(1,1,1),.72)}
SRC['m43g']=(*SRC['m43'][:3],(.92,1.0,.98),.80)
def _src(k):
    f,g,_,_,_=SRC[k]; b=open(A+f+'.rgm','rb').read()
    for i in range(9):
        r=Rgm(b,i)
        if any(x[0]==g for x in r.g): return r,g
c_=lambda k:SRC[k][3]
def put(P,U,T,flipcheck=True):
    r=Rgm(M.rd(M.F_HMG)); hat=np.unique(r.tri('hat')); body=np.unique(r.tri('body')); assert len(P)<=len(body),(len(P),len(body)); w=r.V[hat][:,16:20][:,2]; ref=r.V[hat[np.argmax(w)]].copy(); i=body[:len(P)]
    fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); h=r.tri('hat'); Ph=r.pos(); a=np.cross(Ph[h[:,1]]-Ph[h[:,0]],Ph[h[:,2]]-Ph[h[:,0]]); same=np.sign((a*(Ph[h].mean(1)-[0,1.88,.02])).sum()); mine=np.sign((fn*(P[T].mean(1)-[0,1.85,.02])).sum()); N=np.zeros((len(P),3)); [np.add.at(N,T[:,k],fn) for k in range(3)]
    if flipcheck and same!=mine: T=T[:,::-1]
    if mine<0: N=-N
    r.V[i]=ref; r.setpos(i,P); r.setuv(i,U.clip(0,.9995)); r.setvec(i,20,N); N/=np.linalg.norm(N,axis=1)[:,None]+1e-9; t=np.cross([0,1,0],N); t[np.linalg.norm(t,axis=1)<.1]=[1,0,0]; r.setvec(i,24,np.cross(N,t)); r.setvec(i,28,t); r.put('body',i[T]); r.put('hat',np.full((1,3),int(hat[0]))); r.put('accessory_01',np.full((1,3),int(r.tri('accessory_01').min()))); return r.out(True)
def rgm(k):
    if k=='patch': return patch()
    s,g=_src(k); T=s.tri(g); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; v,inv=np.unique(T,return_inverse=True); return put(fit(k,s.pos()[v].astype(float)),s.uv()[v],inv.reshape(-1,3))
# scale x y z, then how far down and back (mm): so that the helmet sits deep on every head and covers the back of it
FIT={'strap':(1.02,1.02,1.03,7,3),'band':(1.07,1.06,1.13,1,15),'cover':(1.06,1.05,1.12,1,5),'para':(1.045,1.05,1.07,8,7)}
def fit(k,P):
    if k not in FIT: return P
    a,b,c,dn,bk=FIT[k]; h=P[:,1]>1.80; o=np.array([0,1.86,P[h][:,2].mean()]); return (P-o)*[a,b,c]+o-[0,dn/1000,bk/1000]
def tex_(k):
    if k=='patch':
        t=np.full((1024,1024,3),(21,22,24),np.float32); rn=np.random.RandomState(3).normal(0,1,(1024,1024)).astype(np.float32); t+=cv2.GaussianBlur(rn,(0,0),4)[...,None]*22; cv2.circle(t,(256,512),205,(40,43,47),9,cv2.LINE_AA); return t.clip(0,255).astype(np.uint8)
    f,_,d,c,s=SRC[k]; import os; t=anym.tex(glob.glob(A+os.path.dirname(f)+'/'+d+'.rgt')[0])[...,:3].astype(np.float32); t=cv2.resize(t,(1024,1024))
    if k in('m43','m43g'):   # eagle on the front, found on the picture through the points of the mesh
        from proj import eagle; r,g=_src(k); Q=r.pos(); T=r.tri(g); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; at=np.array([.0,1.962]); best=None
        for f in T:
            p3=Q[f]; A2=np.c_[p3[:,:2],np.ones(3)]
            if p3[:,2].mean()<.08 or abs(np.linalg.det(A2))<1e-6: continue
            l=np.linalg.solve(A2.T,np.r_[at,1.]); d=l.min(); best=(d,f) if best is None or d>best[0] else best
        f=best[1]; M_=np.linalg.solve(np.c_[Q[f][:,:2],np.ones(3)],r.uv()[f]*1024); I,a=eagle((150,156,160)); h,w=I.shape[:2]; W=.052; H=W*h/w; c=np.float32([(-W/2,1.962+H/2),(W/2,1.962+H/2),(-W/2,1.962-H/2)]); d=np.float32(np.c_[c,np.ones(3)]@M_); m=cv2.getAffineTransform(np.float32([(0,0),(w,0),(0,h)]),d); I=cv2.warpAffine(I.astype(np.float32),m,(1024,1024),flags=cv2.INTER_AREA); a=cv2.warpAffine(a.astype(np.float32),m,(1024,1024)); a=(a if a.ndim==3 else a[...,None]).clip(0,1); return ((t*np.array(c_(k),np.float32)*s)*(1-a)+I*a).clip(0,255).astype(np.uint8)
    if k in('para','band','cover'): L=t.mean(2,keepdims=True); t=L+(t-L)*.85
    return (t*np.array(c,np.float32)*s).clip(0,255).astype(np.uint8)
def patch():
    """black patch over the left eye, string round the head under the cap"""
    import faces as F; E,_=F.eyes(); c=E[0] if E[0][0]<0 else E[1]; import headreal as H
    PH=np.vstack([H.geo(h)[0] for h in('01','07','09','10','11','12','13')]); surf=lambda x,y:PH[(np.abs(PH[:,0]-x)<.010)&(np.abs(PH[:,1]-y)<.010)][:,2].max()   # in front of every head the game may pick
    P=[];U=[];T=[]; n=20; rx,ry=.0235,.0195; cy=c[1]-.0005; z0=max(surf(c[0]+dx,cy+dy) for dx in(-.008,0,.008) for dy in(-.008,0,.008)); P.append((c[0],cy,z0+.007)); U.append((.25,.5))
    for q,b in ((.55,.005),(1.,None)):
        for i in range(n):
            w=2*np.pi*i/n; x=c[0]+rx*q*np.cos(w); y=cy+ry*q*np.sin(w)*(1.12 if np.sin(w)<0 else 1.); z=z0+b if b else min(max(surf(x,y)+.0035,z0-.022),z0+.004); P.append((x,y,z)); U.append((.25+.2*q*np.cos(w),.5+.2*q*np.sin(w)))
    for i in range(n): j=(i+1)%n; T+=[(0,1+i,1+j),(1+i,1+n+i,1+n+j),(1+i,1+n+j,1+j)]
    # string: over the forehead to the right side, and from the outer corner to the back, following the biggest head
    def ring(x,y,out=.0022):
        near=PH[np.abs(PH[:,1]-y)<.012]; a=np.arctan2(x[0],x[1]); an=np.arctan2(near[:,0],near[:,2]-.02); k=np.abs((an-a+np.pi)%(2*np.pi)-np.pi)<.16; r=np.hypot(near[k][:,0],near[k][:,2]-.02).max()+out; return np.array((r*np.sin(a),y,.02+r*np.cos(a)))
    s=np.sign(c[0]); a0=np.arctan2(c[0]-s*.012,.09); L1=[(a0-s*t*(np.pi*.80),cy+ry*.6+.040*min(1,t*3.2)-.012*max(0,t-.35)) for t in np.linspace(0,1,15)]; a1=np.arctan2(c[0]+s*.020,.075); L2=[(a1+s*t*1.75,cy+.004+.030*t) for t in np.linspace(0,1,10)]
    for L in(L1,L2):
        b=len(P)
        for a,y in L:
            q=ring((np.sin(a),np.cos(a)),y)
            for d in(-.0022,.0022): P.append(tuple(q+[0,d,0])); U.append((.8,.3))
        for i in range(len(L)-1): p=b+2*i; T+=[(p,p+2,p+3),(p,p+3,p+1)]
    P=np.array(P,float); T=np.array(T); 
    fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); o=(fn*(P[T].mean(1)-[0,1.80,.0])).sum(1)<0; T[o]=T[o][:,::-1]; return put(P,np.array(U),T)
