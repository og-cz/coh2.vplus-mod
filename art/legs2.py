"""other trousers and boots for the same tunics, taken from the game's own soldiers; shorts with long socks for the SA"""
from gear2 import *
A='west_german/soldiers/'; D='german/soldiers/'
# number: model, part of the file, group, picture, width of the legs, width of the tunic
TYPES={1:(D+'mortar/mortar.rgm',0,'body',D+'mortar/mortar',1.0,1.0),2:(D+'ostruppen/ostruppen.rgm',2,'body',D+'ostruppen/ostruppen_body',1.05,1.045),3:(D+'pioneer/pioneer.rgm',0,'body',D+'pioneer/pioneer',1.0,1.0),4:(D+'sniper/sniper.rgm',0,'body',D+'sniper/sniper',.94,.965),
 5:(A+'assault_pioneer/assault_pioneer.rgm',1,'GEO_uniform',A+'assault_pioneer/assault_pioneer',1.0,1.0),6:(A+'honour_guard/honour_guard.rgm',0,'GEO_uniform',A+'honour_guard/honour_guard',1.04,1.045),7:(A+'fallschirmjaeger/fallschirmjaeger.rgm',1,'GEO_uniform',A+'fallschirmjaeger/fallschirmjaeger',.97,.965),8:(A+'honour_guard/honour_guard.rgm',0,'GEO_uniform',A+'honour_guard/honour_guard',1.0,1.0)}
SHOE={1:.33,2:.40,3:.19,4:.44,5:.33,6:.33,7:.30,8:.60}   # height where the trousers end
def comps(P,T):
    _,inv=np.unique(P.round(4),axis=0,return_inverse=True); inv=inv.ravel(); p=list(range(inv.max()+1))
    def f(x):
        while p[x]!=x: p[x]=p[p[x]]; x=p[x]
        return x
    for a,b,c in inv[T]: p[f(a)]=f(b); p[f(b)]=f(c)
    return np.array([f(x) for x in inv])
def part(t):
    fn,k,g,tx,w,_=TYPES[t]; r=Rgm(open(GR+fn,'rb').read(),k); T=r.tri(g); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; P=r.pos(); c=comps(P,T) if t in(3,5,6,7,8) else comps(np.arange(len(P)*3).reshape(-1,3).astype(float),T); ok=np.zeros(len(P),bool); use_=np.zeros(len(P),bool); use_[np.unique(T)]=True
    for q in np.unique(c[T[:,0]]):
        m=(c==q)&use_
        if P[m][:,1].max()<(1.12 if t in(3,5,6,7,8) else 1.09) and P[m][:,1].min()<.80 and np.abs(P[m][:,0]).max()<.40: ok|=m
    T=T[ok[T].all(1)]; u=np.unique(T); m=np.full(len(P),-1); m[u]=range(len(u)); return P[u].copy(),r.uv()[u],m[T],r.nrm()[u],r.V[u][:,20:32].copy(),tx,w
def axis(P):
    """middle of each leg by height"""
    ys=np.arange(.02,.98,.02); C={}
    for s in(-1,1):
        q=P[np.sign(P[:,0])==s]; C[s]=np.array([[np.average(q[:,j],weights=np.exp(-((q[:,1]-y)/.035)**2)+1e-9) for j in(0,2)] for y in ys])
    return ys,C
def shape(t):
    P,U,T,N,B,tx,w=part(t); ys,C=axis(P)
    if t==8:   # straight shin line instead of the folds of the trousers
        for q_ in(-1,1):
            for j in(0,1): i_=(ys>.12)&(ys<.64); C[q_][i_,j]=np.polyval(np.polyfit(ys[(ys>.10)&(ys<.70)],C[q_][(ys>.10)&(ys<.70),j],2),ys[i_])
    s=np.where(P[:,0]>=0,1,-1); c=np.stack([np.where(s>0,np.interp(P[:,1],ys,C[1][:,j]),np.interp(P[:,1],ys,C[-1][:,j])) for j in(0,1)],1); d=P[:,[0,2]]-c
    if t==7: P[:,1]=np.where(P[:,1]>.62,.62+(P[:,1]-.62)*1.45,P[:,1])   # reaches up under the tunic
    k=np.interp(P[:,1],[.12,.35,.75,.95],[1,w,w,1.0])
    if t==8:   # bare knee and sock under wide shorts
        R_=np.linalg.norm(d,axis=1)+1e-6; tg=np.interp(P[:,1],[.13,.18,.24,.33,.40,.46,.52,.60],[.047,.049,.063,.079,.075,.060,.066,.074]); tg=tg*(1+np.interp(P[:,1],[.16,.25,.33,.42,.48],[0,.10,.20,.14,0])*np.clip(-d[:,1]/R_,-.35,1)+np.interp(P[:,1],[.44,.50,.56,.60],[0,.05,.08,.08])*np.clip(d[:,1]/R_,0,1)); k=np.where((P[:,1]<.60)&(P[:,1]>.125),tg/R_,np.where(P[:,1]<.60,1.,np.interp(P[:,1],[.60,.70,.77],[.62,.80,1.])))
    q=c+d*k[:,None]; P[:,0],P[:,2]=q[:,0],q[:,1]; top=P[:,1]>.93; P[top,0]*=.95; P[top,2]*=.93
    if P[:,1].max()<1.07:   # up to the waist: in a bent pose the tunic moves up and showed a gap above the trousers
        h=P[:,1].max(); u=P[:,1]>.80; P[u,1]=.80+(P[u,1]-.80)*(1.085-.80)/(h-.80); k=np.interp(P[:,1],[.915,.96,1.085],[1,.89,.78]); P[:,0]*=k; P[:,2]*=k
    return P,U,T,N,B,tx,ys,C
def cuff(P,U,ys,C):
    """the lower half of the shorts: a tube that lies just outside the original cloth"""
    V=[];W_=[];F_=[];N_=[]; h=(.80,.71,.64,.585)
    P0=part(8)[0]
    for s in(-1,1):
        q=P0[np.sign(P0[:,0])==s]
        for inside in(0,1):
            i0=len(V)
            for j,y in enumerate(h):
                cx,cz=[np.interp(max(y,.60),ys,C[s][:,i]) for i in(0,1)]; b=q[np.abs(q[:,1]-max(y,.64))<.06]; d=b[:,[0,2]]-(cx,cz); an=np.arctan2(d[:,1],d[:,0]); R_=np.linalg.norm(d,axis=1)
                for i in range(13):
                    a=2*np.pi*i/12; w=np.cos(an-a)>.80; r=(np.percentile(R_[w],92) if w.sum() else np.median(R_)); r=np.clip(r,.080,.128)*(.90,1.03,1.03,1.02)[j]*(.97 if inside else 1); x=cx+r*np.cos(a); x=max(x,.004) if s>0 else min(x,-.004); V.append((x,y,cz+r*np.sin(a))); W_.append((i/12.,j/3.)); N_.append((np.cos(a)*(-1 if inside else 1),0,np.sin(a)*(-1 if inside else 1)))
            for j in range(3):
                for i in range(12):
                    a=i0+j*13+i; t_=[(a,a+1,a+14),(a,a+14,a+13)]; F_+=[(x,z,y_) for x,y_,z in t_] if inside else t_
    return np.array(V),np.array(W_),np.array(F_),np.array(N_)
LEGP=np.where(HP[HI][:,1]<1.14)[0]
def rgm(t):
    P,U,T,N,B,tx,ys,C=shape(t)
    if t==8: V,W_,F_,N_=cuff(P,U,ys,C); n=len(P); P=np.vstack([P,V]); U=np.vstack([U,np.stack([.006+W_[:,0]*.10,.006+W_[:,1]*.05],1)]); T=np.vstack([T,F_+n]); fn=np.cross(V[F_[0][1]]-V[F_[0][0]],V[F_[0][2]]-V[F_[0][0]]); F_=F_ if (fn*N_[F_[0][0]]).sum()>0 else F_[:,::-1]; T=np.vstack([T[:len(T)-len(F_)],F_+n]); N=np.vstack([N,N_])
    L=HI[LEGP]; own=[]
    for p in P: q=L if abs(p[0])<.02 else L[np.sign(HP[L][:,0])==np.sign(p[0])]; own.append(q[np.argmin(np.linalg.norm(HP[q]-p,axis=1))])
    if t==8:   # bare legs and socks: light directions of the new smooth shape, not of the trousers they were made from
        _,inv=np.unique(P.round(4),axis=0,return_inverse=True); inv=inv.ravel(); fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); M=np.zeros((inv.max()+1,3))
        for k in range(3): np.add.at(M,inv[T[:,k]],fn)
        M=M[inv]; M/=np.linalg.norm(M,axis=1)[:,None]+1e-9; sg=np.sign((M*N).sum(1)[:len(P)-208].mean()) or 1; M*=sg; s=np.where(P[:,0]>=0,1,-1); ax=np.stack([np.where(s>0,np.interp(P[:,1],ys,C[1][:,j]),np.interp(P[:,1],ys,C[-1][:,j])) for j in(0,1)],1); rd=np.zeros_like(P); rd[:,[0,2]]=P[:,[0,2]]-ax; rd/=np.linalg.norm(rd,axis=1)[:,None]+1e-9; lo=(P[:,1]>.14)&(P[:,1]<.60); M[lo]=rd[lo]; n0=len(P)-208; M[n0:]=N[n0:]; return put(P,U,T,M,np.array(own),None)
    return put(P,U,T,N,np.array(own),B)
def pmap(P,U,T,S=1024):
    M=np.full((S,S,3),np.nan,np.float32); q=U*S
    for f in T:
        a,b,c=q[f]; x0,y0=np.maximum(np.floor(q[f].min(0)).astype(int)-2,0); x1,y1=np.minimum(np.ceil(q[f].max(0)).astype(int)+3,S)
        if x1<=x0 or y1<=y0: continue
        gx,gy=np.meshgrid(np.arange(x0,x1),np.arange(y0,y1)); d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(d)<1e-6: continue
        w0=((b[1]-c[1])*(gx-c[0])+(c[0]-b[0])*(gy-c[1]))/d; w1=((c[1]-a[1])*(gx-c[0])+(a[0]-c[0])*(gy-c[1]))/d; w2=1-w0-w1; k=np.minimum(np.minimum(w0,w1),w2)>-.10; M[gy[k],gx[k]]=(w0[...,None]*P[f[0]]+w1[...,None]*P[f[1]]+w2[...,None]*P[f[2]])[k]
    return M
CL={'gray':(41,42,41),'green':(38,49,42),'dark':(25,25,26),'brown':(33,43,51),'black':(17,17,18),'olive':(38,46,46),'steel':(44,45,43),'sa':(26,40,53)}
def tex_(t,col):
    """the game's own picture; cloth in the uniform's colour, boots and gaiters muted like the rest of the gear"""
    P,U,T,N,B,tx,ys,C=shape(t); im=cv2.resize(anym.tex(GR+tx+'_dif.rgt')[...,:3],(1024,1024),interpolation=cv2.INTER_AREA).astype(np.float32); M=pmap(P,U,T)
    if t==8:
        for _ in range(6):   # small gaps between the picture's islands
            nn=np.isnan(M[...,0]); D_=np.nan_to_num(M,nan=-9.); D_=np.stack([cv2.dilate(D_[...,i],np.ones((5,5))) for i in range(3)],2); M[nn&(D_[...,1]>-5)]=D_[nn&(D_[...,1]>-5)]
    y=np.nan_to_num(M[...,1],nan=-1.); L=im.mean(2); g=GRAIN()
    y0=SHOE[t]; hem=y0; cl=(y>hem) if t!=8 else (y>.575); leg=(y>0)
    if t in(1,5,6): cl=(y>y0-.03)&~((y<y0+.02)&(L>np.median(L[(y>.5)])*1.9))
    ref=cv2.GaussianBlur(np.where(cl,L,0).astype(np.float32),(0,0),40)/np.maximum(cv2.GaussianBlur(cl.astype(np.float32),(0,0),40),1e-3); f=(L/np.maximum(ref,1)).clip(.35,1.8); f=f**.35 if t==8 else f; med=np.median(f[cl]); k=cv2.GaussianBlur(cl.astype(np.float32),(0,0),1.)[...,None]
    o=im.copy(); s=o.mean(2,keepdims=True); o=s+(o-s)*(.62 if t not in(2,4) else .30); bt=leg&~cl; o*=np.clip((34. if t not in(2,4) else 24.)/max(np.median(L[bt]),1),.35,1.) if bt.any() else 1.; o=o*(1-k)+(np.array(CL[col],np.float32)*((f/med)[...,None])*g[...,None])*k
    if t==8:
        r=np.random.RandomState(2); n=cv2.GaussianBlur(r.normal(0,1,(1024,1024)).astype(np.float32),(0,0),4); n/=n.std(); skin=np.array((88,112,150),np.float32)*(1+.04*n)[...,None]; skin*=np.interp(y,[.42,.50,.545,.575],[.92,1.,.85,.45])[...,None]
        rib=(1+.12*np.sin(np.nan_to_num(np.arctan2(M[...,0]-np.where(M[...,0]>0,.11,-.11),M[...,2]))*34)); sock=np.array((104,116,120),np.float32)*((1+(rib-1)*.15)*(1+.05*n))[...,None]; sock=np.where(((y>.395)&(y<.43))[...,None],sock*.86,sock)
        m=(y>.43)&(y<=.575); o[m]=skin[m]; m=(y>.135)&(y<=.43); o[m]=sock[m]
        yy,xx=np.mgrid[:60,:120]; o[:60,:120]=np.array(CL[col],np.float32)*(1+.10*np.sin(xx/120*np.pi*6))[...,None]*np.where(yy>52,.70,.97)[...,None]*g[:60,:120,None]
    return o.clip(0,255).astype(np.uint8)
def cutlegs(b):
    """the tunic without its own breeches and boots"""
    r=Rgm(b); P=r.pos(); uv=r.uv()*1024
    for G in r.g:
        if '_body' not in G[0]: continue
        T=r.tri(G[0]); c=uv[T].mean(1); y=P[T][:,:,1]; m=((c[:,0]<618)&(c[:,1]<412)&(y.max(1)<1.12))|(y.max(1)<.55); K=T[~m]; r.put(G[0],K)
    return r.out()
def width(b,w):
    """a slimmer or broader man"""
    if w==1: return b
    r=Rgm(b); P=r.pos(); v=np.where((P[:,1]>.78)&(P[:,1]<1.62)&(np.abs(P[:,0])<.235))[0]; k=1+(w-1)*np.interp(P[v,1],[.78,.95,1.35,1.62],[.8,1,1,0])*np.interp(np.abs(P[v,0]),[.17,.235],[1,.2]); q=P[v].copy(); q[:,0]*=k; q[:,2]*=k; r.setpos(v,q); return r.out()
if __name__=='__main__':
    from rend import render
    import meshes as M_; o=[]
    for t in TYPES:
        b=width(cutlegs(M_.officer(False,False)),TYPES[t][5]); r=Rgm(b); T0=r.tri('lod0_body'); T0=T0[(T0[:,0]!=T0[:,1])&(T0[:,1]!=T0[:,2])]; q=Rgm(rgm(t)); T1=np.vstack([q.tri(g[0]) for g in q.g]); T1=T1[(T1[:,0]!=T1[:,1])&(T1[:,1]!=T1[:,2])&(T1[:,0]!=T1[:,2])]; print(t,len(T1))
        body=(r.pos().astype(np.float32),r.uv(),T0,cv2.imread('final_t65.png' if t!=8 else 'final_t2.png')); lg=(q.pos().astype(np.float32),q.uv(),T1,tex_(t,{1:'gray',2:'green',3:'gray',4:'brown',5:'gray',6:'dark',7:'steel',8:'sa'}[t])); o.append(np.vstack([render([body,lg],a,620,270,-.02,1.62,bg=70) for a in(20,180)]))
    cv2.imwrite('/tmp/c.png',np.hstack(o))
