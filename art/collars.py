"""1.8.0: crisp collars. The end of the collar is a thin piece of its own, 1.4 mm above the cloth, with a big picture of its own (way learned from Ironside Edel; pictures and numbers here are ours).
closed collars: the four triangles of each collar end. Open collars: the piece of lapel under the badge, cut out along the badge."""
import sys,struct,numpy as np,cv2; sys.path[:0]=['/work/asset','/work']
import meshes as M; from rgmio import Rgm
RED={'t49w','t50'}; DARK={'t54c','v_dark_officer_b','t178','t67','t67np','t68','t68np'}
HEER={'t111','t111np','t112','t112np','t113','t113np','t114','t114np','t166','t177','t48b','v_heer_officer_b','t63','t63np','t64','t64np','t65','t66','t66np'}
GRAY={'t118','t119','t32b','t71','t71np','t72','t99'}
BLACK={'t155','t70','t108','t109','t110','t116','t117','t120','t121','t76','t75','t42','t150','t151','t152','t153','t156','t161','t162','t163','t164','t165','t69','t77'}
KINDS=['heer','dark','red','black','gray']
def kind(t):
    for k,s in zip(KINDS,(HEER,DARK,RED,BLACK,GRAY)):
        if t in s: return k
CUT=(((43.,12.),(108.,3.)),((27.,10.5),(90.,-1.)))   # the collar ends just below the badge (mm, line through two points)
CLOTH={'heer':(33,47,27),'dark':(27,35,28),'red':(34,28,146),'black':(24,22,22),'gray':(58,56,54)}   # BGR
SIDES=((583,304,206,536,473,899),(326,290,588,948,882,673))   # front tip, front top, top, back top, back, bottom  (his left, his right)
TRI=((304,583,206),(206,583,899),(899,536,206),(536,899,473))
def unfold(P,ids):
    """the collar end laid flat, true to size, lower edge level; seen from outside"""
    tip,ft,top,bt,bk,bo=ids; q={}
    d=lambda a,b:np.linalg.norm(P[a]-P[b])
    q[tip]=np.zeros(2); q[bo]=np.array([d(tip,bo),0.])
    def add(n,a,b):   # n lies above the line a-b
        A,B=q[a],q[b]; l=np.linalg.norm(B-A); x=(d(a,n)**2-d(b,n)**2+l*l)/(2*l); h=np.sqrt(max(0,d(a,n)**2-x*x)); u=(B-A)/l; w=np.array([-u[1],u[0]]); return A+u*x+w*h
    q[top]=add(top,tip,bo); q[ft]=add(ft,tip,top); q[bt]=add(bt,top,bo); q[bk]=add(bk,bt,bo); return np.array([q[i] for i in ids])
# ---- drawing, 4 times too big and then made smaller
SS=4
def cloth(h,w,c,seed):
    r=np.random.RandomState(seed); g=cv2.GaussianBlur(r.normal(0,1,(h,w)).astype(np.float32),(0,0),2.2); g/=g.std(); f=cv2.GaussianBlur(r.normal(0,1,(h,w)).astype(np.float32),(0,0),26); f/=f.std(); return np.array(c,np.float32)*(1+.055*g+.05*f)[...,None]
def poly(im,p,c): cv2.fillPoly(im,[np.int32(np.round(p*16))],c,cv2.LINE_AA,4)
def line(im,p,c,w): cv2.polylines(im,[np.int32(np.round(p*16))],True,c,int(w),cv2.LINE_AA,4)
SIL=(186,192,190)
def runes(b):
    n=b.shape[0]; L=np.array([(.135,-.37),(-.10,.075),(.10,-.075),(-.135,.37)]); w=.092
    for o in(-.175,.175):
        q=(L+(.5+o,.5))*n; u=lambda a,c:(c-a)/np.linalg.norm(c-a); h=w*n/2
        for a,c in zip(q[:-1],q[1:]): d=u(a,c); v=np.array([-d[1],d[0]])*h; poly(b,np.array([a+v,c+v,c-v,a-v]),SIL)
        for c in q[1:3]: cv2.circle(b,tuple(np.int32(c)),int(h*.98),SIL,-1,cv2.LINE_AA)
def pips(b):
    s=b.shape[0]
    for x,y in((.27,.75),(.50,.50),(.73,.25)): p=np.array([(x-.115,y),(x,y-.115),(x+.115,y),(x,y+.115)])*s; poly(b,p,(120,126,124)); poly(b,(p-np.array((x,y))*s)*.82+np.array((x,y))*s,SIL)
def oak(b):
    s=b.shape[0]; 
    for a in(-52,0,52):
        t=np.linspace(0,1,40); w=.105*np.sin(np.pi*np.clip(t,0,1))**.7*(1+.28*np.abs(np.sin(t*np.pi*3.5))); y=-.60*t; p=np.vstack([np.stack([w,y],1),np.stack([-w,y],1)[::-1]]); c,q=np.cos(np.radians(a)),np.sin(np.radians(a)); R=np.array([[c,q],[-q,c]]); f=lambda v:(v@R*.80+(.5,.75))*s; poly(b,f(p),SIL); cv2.line(b,tuple(np.int32(f(np.array([[0,-.04]]))[0])),tuple(np.int32(f(np.array([[0,-.50]]))[0])),(96,100,98),max(1,s//90),cv2.LINE_AA)
def litzen(b,c=(172,180,176),ground=(44,62,36),core=(58,78,50)):
    n=b.shape[0]; R=lambda x0,y0,x1,y1,k:poly(b,np.array([(x0,y0),(x1,y0),(x1,y1),(x0,y1)])*n,k); b[:]=ground; R(.07,.10,.93,.90,c); R(.17,.445,.83,.555,ground)
    d=tuple(int(v*.62) for v in c); [R(.15,y-.022,.85,y+.022,d) for y in(.275,.725)]
def larisch(b):
    """gold embroidery of a general on red"""
    s=b.shape[0]; G=(52,150,204); D=(24,84,130); H_=(110,196,234)
    cv2.line(b,(int(.10*s),int(.5*s)),(int(.90*s),int(.5*s)),G,int(.05*s),cv2.LINE_AA)
    for x in(.24,.50,.76):
        for y,k in((.25,-1),(.75,1)):
            for r_,c in((.150,D),(.132,G)): cv2.ellipse(b,(int(x*s),int(y*s)),(int(r_*.86*s),int(r_*1.15*s)),k*18,0,360,c,-1,cv2.LINE_AA)
            for o in(-.055,0,.055): cv2.line(b,(int((x+o-.02)*s),int((y-.10)*s)),(int((x+o+.02)*s),int((y+.10)*s)),D if o else H_,max(1,int(.014*s)),cv2.LINE_AA)
def badge(draw,ground,n=512):
    b=np.zeros((n,n,3),np.uint8); b[:]=ground; draw(b); r=np.random.RandomState(3); g=cv2.GaussianBlur(r.normal(0,1,(n,n)).astype(np.float32),(0,0),2.5); g/=g.std(); return (b*(1+.05*g)[...,None]).clip(0,255).astype(np.uint8)
def cord(im,p,w,c=SIL):
    """twisted silver cord along the edge"""
    line(im,p,(70,74,72),w*1.5); line(im,p,c,w); q=np.vstack([p,p[:1]]); st=w*1.7
    for a,b in zip(q[:-1],q[1:]):
        l=np.linalg.norm(b-a); u=(b-a)/l; v=np.array([-u[1],u[0]])
        for t in np.arange(st*.5,l,st): m=a+u*t; e=v*w*.5+u*w*.42; cv2.line(im,tuple(np.int32(m-e)),tuple(np.int32(m+e)),(116,122,120),max(1,int(w*.26)),cv2.LINE_AA)
def warp(im,b,p):
    """badge picture into the four corners p (top left, top right, bottom right, bottom left)"""
    n=b.shape[0]; H=cv2.getPerspectiveTransform(np.float32([(0,0),(n,0),(n,n),(0,n)]),np.float32(p)); a=cv2.warpPerspective(b,H,im.shape[1::-1],flags=cv2.INTER_AREA); m=cv2.warpPerspective(np.full((n,n),255,np.uint8),H,im.shape[1::-1]); np.copyto(im,a,where=(m>127)[...,None])
X2=lambda a,b:a[0]*b[1]-a[1]*b[0]
CW,CH=340,240
def cell(k,side,Q):
    """one collar end. Q: flat points in metres. Gives picture and the place of the points in it (0..1 of the cell)"""
    w,h=CW*SS,CH*SS; lo,hi=Q.min(0),Q.max(0); sc=min((w-14*SS)/(hi-lo)[0],(h-14*SS)/(hi-lo)[1]); X=(Q-lo)*sc; X[:,1]=(hi-lo)[1]*sc-X[:,1]; X+=7*SS
    if side==0: X[:,0]=w-X[:,0]   # his right: tip points to the right of the picture
    im=cloth(h,w,CLOTH[k],5+side).clip(0,255).astype(np.uint8); tip,ft,top,bt,bk,bo=X
    # soft shadow and a sewn edge along front and lower side
    a_,b_=[np.array(v)*sc/1000 for v in CUT[side]]; sg=np.array((-1 if side==0 else 1,-1)); a_,b_=tip+a_*sg,tip+b_*sg; hit=lambda p,q:p+(q-p)*(X2(b_-a_,a_-p)/X2(b_-a_,q-p)); E=np.array([ft,hit(ft,tip),b_ if side else hit(tip,bo) if CUT[side][1][1]<0 else b_+(b_-a_)*.3]); sh=np.zeros((h,w),np.float32); cv2.polylines(sh,[np.int32(E)],False,1.,int(9*SS),cv2.LINE_AA); sh=cv2.GaussianBlur(sh,(0,0),3.2*SS); f=im.astype(np.float32)*(1-.62*sh[...,None])
    c0=np.mean([tip,ft,top,bo],0); E2=E+(c0-E)*.075; ed=np.zeros((h,w),np.float32); cv2.polylines(ed,[np.int32(E2)],False,1.,int(1.3*SS),cv2.LINE_AA); f=f*(1+.30*ed[...,None])+ed[...,None]*7; im=f.clip(0,255).astype(np.uint8)
    # place of the badge on the collar end as on Ironside's officer (millimetres from the front tip along the lower edge, and up): top front, top back, bottom back, bottom front
    B_=np.array([[(68.5,58.9),(128.2,45.1),(108.9,14.2),(44.7,22.5)],[(47.0,57.9),(109.6,47.1),(91.0,9.1),(29.0,20.2)]][side]); m_=B_.mean(0); B_=m_+(B_-m_)*{'black':1.04,'gray':1.04,'red':1.12}.get(k,.80); lo_=lo*1000; quad=np.array([tip]*4)+((B_)*np.array((-1 if side==0 else 1,-1)))*sc/1000
    if side==0: quad=quad[[1,0,3,2]]
    if k in('black','gray'): warp(im,badge(runes if side==0 else pips,(17,15,15)),quad); cord(im,quad,2.9*SS)
    elif k=='red': warp(im,badge(larisch,(32,26,140)),quad)
    else: d=k=='dark'; warp(im,badge(lambda b:litzen(b,(128,138,130) if d else (170,178,174),(24,32,25) if d else (32,45,26)),(0,0,0)),quad)
    return cv2.resize(im,(CW,CH),interpolation=cv2.INTER_AREA),X/(w,h)
_a={}
def atlas():
    """closed collars: 5 kinds x 2 sides"""
    if not _a:
        P=Rgm(M.officer(True)).pos(); im=np.zeros((1024,1024,3),np.uint8); uv={}
        for i,k in enumerate(KINDS):
            for s in(0,1):
                j=i*2+s; x,y=(j%3)*CW+1,(j//3)*CH+1; c,X=cell(k,s,unfold(P,SIDES[s])); im[y:y+CH,x:x+CW]=c; uv[k,s]=(X*(CW,CH)+(x,y))/1024
        _a.update(im=im,uv=uv)
    return _a['im']
PB=341
def patches():
    """badges of open collars: runes, pips, oak leaves, general, army"""
    im=np.zeros((1024,1024,3),np.uint8)
    for j,(d,g) in enumerate(((runes,(17,15,15)),(pips,(17,15,15)),(oak,(17,15,15)),(larisch,(32,26,140)),(lambda b:litzen(b,(170,178,174),(32,45,26)),(0,0,0)))):
        n=PB*4; b=badge(d,g,n)
        if j<3: a=int(.03*n); q=np.array([(.055,.055),(.945,.055),(.945,.945),(.055,.945)])*n; b[:a]=b[-a:]=(14,13,13); b[:,:a]=b[:,-a:]=(14,13,13); cord(b,q,.045*n)
        im[(j//3)*PB:(j//3+1)*PB,(j%3)*PB:(j%3+1)*PB]=cv2.resize(b,(PB,PB),interpolation=cv2.INTER_AREA)
    return im
# where the badges are, seen from the front: 400 points = 28 cm, height 1.80 m at the top, x from the middle (200)
MIR=lambda q:[(400-q[i][0],q[i][1]) for i in(1,0,3,2)]
T_L=[(48,182),(118,160),(134,236),(50,258)]; C_L=[(14,171),(88,142),(112,223),(37,247)]; P_L=[(57,159),(131,154),(114,253),(42,261)]; G_L=[(137,135),(184,156),(167,222),(130,183)]
STRAP=((66,150),(150,322))   # inner edge of the cross strap: the badge ends there
LAY={}
for t in('t104','ss_gray_general_blackpants'): LAY[t]=[(2,T_L),(2,MIR(T_L))]
for t in('ss_white_tunic','t20b'): LAY[t]=[(0,T_L),(1,MIR(T_L))]
for t in('t19x','t95m','t160','t18x','t31c'): LAY[t]=[(0,T_L,STRAP),(1,MIR(T_L))]
for t in('t158','t23'): LAY[t]=[(2,C_L),(2,MIR(C_L))]
for t in('ss_leather_coat','c_gray_soldier_coat'): LAY[t]=[(0,C_L),(1,MIR(C_L))]
LAY['t143']=[(2,P_L),(2,MIR(P_L))]; LAY['t159']=[(0,P_L),(1,MIR(P_L))]
LAY['heer_general_coat']=[(3,G_L),(3,[(x+8,y) for x,y in MIR(G_L)])]; LAY['heer_plain_coat']=[(4,G_L),(4,[(x+8,y) for x,y in MIR(G_L)])]
W2=lambda q:np.array([(-(x-200)*.28/400,1.80-y*.28/400) for x,y in q])
def opened(t,base): return cut(base,[(l[0],W2(l[1]))+((W2(l[2]),) if len(l)>2 else ()) for l in LAY[t]])[0]
def names(b,t=b'l'):
    """names of its own for parts, mesh and material (same lengths), or the game draws only one of the models"""
    import re
    for a,c in ((b'lod0_',b'cl%s0_'%t),(b'lod1_',b'cl%s1_'%t),(b'lod2_',b'cl%s2_'%t),(b'prt0_',b'cl%s0_'%t),(b'prt1_',b'cl%s1_'%t),(b'prt2_',b'cl%s2_'%t)): b=b.replace(a,c)
    b=re.sub(rb'(?<![\\\\a-z])officer(?![_\\\\a-z])',b'collars',b); return b.replace(b'soldiers\\officer\\officer\0',b'soldiers\\officer\\collars\0')
def build(base,P,U,T,W,lift=.0015):
    """the piece as a model of the same man: P points, U picture places, T triangles, W full vertex records (weights) of the cloth below"""
    r=Rgm(base); n=len(P); T=np.asarray(T); used=np.arange(n); body=[g[0] for g in r.g if g[0].endswith('0_body')][0]; r.V[used]=W; N=np.zeros((n,3)); fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]])
    for j in range(3): np.add.at(N,T[:,j],fn)
    _,iv=np.unique(P.round(4),axis=0,return_inverse=True); iv=iv.ravel(); Z=np.zeros((iv.max()+1,3)); np.add.at(Z,iv,N); N=Z[iv]   # same place, same direction: no gaps
    N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-9; on=r.nrm()[used]; s=np.sign((N*on).sum(1).mean()) or 1; N=N*s; r.setpos(used,P+N*lift); r.setuv(used,U)
    for g in r.g: r.put(g[0],T if g[0]==body else np.full((1,3),0))
    return names(r.out(True))
def mixw(r,f,x):
    """vertex record between three others: bones and weights mixed"""
    d={}
    for i in range(3):
        for a,b_ in zip(r.V[f[i],12:16].astype(int),r.V[f[i],16:20][[2,1,0,3]].astype(float)): d[a]=d.get(a,0)+b_*x[i]
    S=sorted(d.items(),key=lambda z:-z[1])[:4]; S+=[(S[0][0],0.)]*(4-len(S)); v=np.array([z[1] for z in S]); v=np.round(v/v.sum()*255).astype(int); v[0]+=255-v.sum(); R=r.V[f[int(np.argmax(x))]].copy(); R[12:16]=[z[0] for z in S]; R[16:20]=v[[2,1,0,3]]; return R
def closed(k):
    atlas(); b=M.officer(True); r=Rgm(b); P=r.pos(); p=[];u=[];t=[];w=[]; have={tuple(sorted(x)):x for x in r.tri('lod0_body').tolist()}
    for s in(0,1):
        ids=list(SIDES[s]); F=unfold(P,ids)*1000; uv=_a['uv'][k,s]; a,c=[np.array(v) for v in CUT[s]]; nn=np.array([-(c-a)[1],(c-a)[0]]); nn*=np.sign(nn[1]); tip,ft,top,bt,bk,bo=ids
        for x in((ft,tip,top),(top,tip,bo),(bo,bt,top),(bt,bo,bk)):
            f=have.get(tuple(sorted(x)))
            if f is None: f=next(v for q,v in have.items() if {tuple(P[i].round(3)) for i in v}=={tuple(P[i].round(3)) for i in x})
            g=[ids.index(i) if i in ids else next(j for j,z in enumerate(ids) if np.linalg.norm(P[z]-P[i])<1e-3) for i in f]; dd=[float((F[i]-a)@nn) if tip in x else 1. for i in g]; pol=[]; I=np.eye(3)
            for i in range(3):
                j=(i+1)%3
                if dd[i]>=0: pol.append(I[i])
                if (dd[i]>=0)!=(dd[j]>=0): z=dd[i]/(dd[i]-dd[j]); pol.append(I[i]+(I[j]-I[i])*z)
            if len(pol)<3: continue
            o=sum(len(v) for v in p); X=np.array(pol); p.append(X@P[f]); u.append(X@uv[g]); w.append(np.array([mixw(r,f,v) for v in X])); t+=[(o,o+i,o+i+1) for i in range(1,len(pol)-1)]
    return build(b,np.vstack(p),np.vstack(u),t,np.vstack(w))
def tips(im):
    """below the shorter collar: the painted old collar end becomes tunic cloth, with the soft shadow of the collar"""
    r=Rgm(M.officer(True)); U=r.uv()*1024; P=r.pos(); im=im.copy(); B=np.unique(r.tri('lod0_body')); src=im.copy()
    for s in(0,1):
        ids=list(SIDES[s]); F=unfold(P,ids)*1000; q=U[ids]; H,_=cv2.findHomography(np.float32(F[[0,1,2,5]]),np.float32(q[[0,1,2,5]])); a,c=[np.array(v) for v in CUT[s]]; d=(c-a)/np.linalg.norm(c-a); up=np.array([-d[1],d[0]])*5
        L=[a-d*60+up,a+d*110+up,a+d*110-up*9,a-d*60-up*9]; m=np.zeros(im.shape[:2],np.uint8); cv2.fillPoly(m,[np.int32(q[[0,1,2,5]])],255); z=np.zeros_like(m); cv2.fillPoly(z,[np.int32(cv2.perspectiveTransform(np.float32(L)[None],H)[0])],255); m&=z; m=cv2.dilate(m,np.ones((3,3)))
        x=.036*(1 if P[ids[0],0]>0 else -1); f=B[(P[B,2]>.05)]; v=f[np.argmin(np.linalg.norm((P[f]-[x,1.545,.13])*[1,1,.3],axis=1))]; cx,cy=U[v]; n=9; b=src[int(cy)-n:int(cy)+n,int(cx)-n:int(cx)+n]; col=np.median(b.reshape(-1,3),0); ys,xs=np.where(m>0); g=np.random.RandomState(4).normal(0,1,m.shape).astype(np.float32); g=cv2.GaussianBlur(g,(0,0),.9); g/=g.std(); im[ys,xs]=(col[None]*(1+.06*g[ys,xs])[:,None]*.86).clip(0,255).astype(np.uint8)
    return im
def clean(im,k,t=''):
    """the old painted badge looks out below and behind the new piece: that edge gets the cloth next to it"""
    if not k: return im
    im=tips(im)
    if k not in('black','gray') or t in('t155','t156'): return im
    r=Rgm(M.officer(True)); U=r.uv()*1024; m=np.zeros(im.shape[:2],np.uint8); f=np.zeros_like(m)
    for s_ in SIDES:
        q=U[list(s_)]; cv2.fillPoly(f,[cv2.convexHull(np.int32(q))],255); tip,ft,top,bt,bk,bo=q; c=q.mean(0); L=np.array([tip,bo,bk]); 
        for a,b in((tip,bo),(bo,bk),(bk,bk+(bk-bo)*.9)):
            d=(b-a)/np.linalg.norm(b-a); v=np.array([-d[1],d[0]]); v*=-np.sign((top-a)@v) or 1; cv2.fillConvexPoly(m,np.int32([a,b,b+v*26,a+v*26]),255)
    g=im.max(2).astype(int); h=((m>0)&(g>(58 if t in('t150','t151','t152','t153') else 118))&(im.max(2).astype(int)-im.min(2)<40)).astype(np.uint8)*255; return cv2.inpaint(im,cv2.dilate(h,np.ones((5,5))),5,cv2.INPAINT_TELEA)
def cut(base,quads):
    """open collars: triangles of the front cut along each badge. quads: [(cell, 4 corners x,y as seen by the viewer: top left, top right, bottom right, bottom left)]"""
    r=Rgm(base); P=r.pos(); G=[g[0] for g in r.g if g[0].endswith('0_body')][0]; B=r.tri(G); n_=np.cross(P[B[:,1]]-P[B[:,0]],P[B[:,2]]-P[B[:,0]]); nz=r.nrm()[B].mean(1)[:,2]; B=B[(nz>-.08)&(P[B][:,:,2].min(1)>-.07)]; p=[];u=[];t=[];w=[]
    wt=lambda v:(r.V[v,12:16].astype(int),r.V[v,16:20][[2,1,0,3]].astype(float))
    for c,q,*lim in quads:
        q=np.array(q,float); ED=[(q[i],q[(i+1)%4],q.mean(0)) for i in range(4)]+([(lim[0][0],lim[0][1],q.mean(0)+np.array((-.03,.02)))] if lim else []); H=cv2.getPerspectiveTransform(np.float32(q*100),np.float32([(0,0),(1,0),(1,1),(0,1)])); ctr=q.mean(0)
        for f in B:
            A=P[f]; pol=[np.eye(3)[i] for i in range(3)]
            for a,b_,ct in ED:
                nn=np.array([-(b_-a)[1],(b_-a)[0]]); nn*=np.sign((ct-a)@nn); dd=[float(((x@A)[:2]-a)@nn) for x in pol]; O=[]
                for j in range(len(pol)):
                    k=(j+1)%len(pol)
                    if dd[j]>=0: O.append(pol[j])
                    if (dd[j]>=0)!=(dd[k]>=0): z=dd[j]/(dd[j]-dd[k]); O.append(pol[j]+(pol[k]-pol[j])*z)
                pol=O
                if len(pol)<3: break
            if len(pol)<3: continue
            o=sum(len(x) for x in p); X=np.array(pol); pt=X@A
            if np.linalg.norm(np.cross(pt[1]-pt[0],pt[-1]-pt[0]))<1e-9 and len(pol)==3: continue
            uv=cv2.perspectiveTransform((pt[None,:,:2]*100).astype(np.float32),H)[0]; uv=(uv.clip(.004,.996)+np.array((c%3,c//3)))*PB/1024; rec=[]
            for x in X:
                d={}
                for i in range(3):
                    I,Wt=wt(f[i])
                    for a,b_ in zip(I,Wt): d[a]=d.get(a,0)+b_*x[i]
                S=sorted(d.items(),key=lambda z:-z[1])[:4]; S+=[(S[0][0],0.)]*(4-len(S)); v=np.array([z[1] for z in S]); v=np.round(v/v.sum()*255).astype(int); v[0]+=255-v.sum(); R=r.V[f[int(np.argmax(x))]].copy(); R[12:16]=[z[0] for z in S]; R[16:20]=v[[2,1,0,3]]; rec.append(R)
            p.append(pt); u.append(uv); w.append(np.array(rec)); t+=[(o,o+i,o+i+1) for i in range(1,len(pol)-1)]
    return build(base,np.vstack(p),np.vstack(u),t,np.vstack(w)),len(t)
if __name__=='__main__': cv2.imwrite('/tmp/ca.png',atlas()[:960]); cv2.imwrite('/tmp/cp.png',patches())
