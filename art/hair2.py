"""hair for the men without a cap (25 Dec, second version): cut from the scalp of exactly the head they wear, combed strands in its own picture, clean hairline"""
from gear2 import *; import variants as V_, haircut as C, headreal as H
def scalp(n,ymin=1.70):
    r=Rgm(open(V_.HEADF,'rb').read(),V_.HK[n]); P=r.pos(); N=r.nrm(); T=r.tri(r.g[0][0]); N/=np.linalg.norm(N,axis=1)[:,None]+1e-9
    _,i,inv=np.unique(P.round(4),axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); P=P[i]; N=N[i]; T=inv[T]; T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; T=T[P[T][:,:,1].max(1)>ymin]
    # smooth normals from the closed surface
    fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); M=np.zeros_like(P)
    for k in range(3): np.add.at(M,T[:,k],fn)
    M/=np.linalg.norm(M,axis=1)[:,None]+1e-9; s=np.sign((M*N).sum(1).mean()); return P,M*s,T
SG={'h':-1,'g':1,'m':1}   # Hitler: parting on his right, the lock falls to his left
AN=lambda P,st:np.degrees(np.arctan2(P[:,0]*SG[st],P[:,2]-.030))
# lower edge of the long hair by direction (degrees; 0 = front, + = his left)
EDGE={'h':([-180,-130,-95,-70,-52,-38,-28,-10,8,22,34,46,60,75,95,130,180],[1.852,1.856,1.862,1.868,1.880,1.892,1.893,1.886,1.876,1.866,1.858,1.853,1.856,1.862,1.862,1.856,1.852]),
      'g':([-180,-130,-95,-70,-52,-40,-28,-12,0,12,28,40,52,70,95,130,180],[1.852,1.856,1.862,1.868,1.880,1.890,1.899,1.896,1.890,1.896,1.899,1.890,1.880,1.868,1.862,1.856,1.852]),
      'm':([-180,-130,-95,-70,-52,-38,-24,-10,0,10,24,38,52,70,95,130,180],[1.866,1.870,1.874,1.880,1.886,1.891,1.890,1.886,1.884,1.884,1.886,1.888,1.884,1.879,1.873,1.868,1.866])}
VOL={'h':(.0085,.0070),'g':(.0070,.0045),'m':(.0075,.0065)}; PART={'h':-.034,'g':None,'m':-.036}
def mesh(n,st):
    P,N,T=scalp(n,1.80); h=P[:,1]-np.interp(AN(P,st),*EDGE[st])
    # finer, then cut exactly along the edge
    for _ in range(1):
        E={}; Pn=list(P); Nn=list(N); out=[]
        def mid(a,b):
            k=(min(a,b),max(a,b))
            if k not in E: q=Nn[a]+Nn[b]; Nn.append(q/np.linalg.norm(q)); d=Pn[b]-Pn[a]; E[k]=len(Pn); Pn.append((Pn[a]+Pn[b])/2+.125*(d@Nn[b]*Nn[b]*-1+d@Nn[a]*Nn[a])*-1)
            return E[k]
        for a,b,c in T: d,e,f=mid(a,b),mid(b,c),mid(c,a); out+=[(a,d,f),(d,b,e),(f,e,c),(d,e,f)]
        P,N,T=np.array(Pn),np.array(Nn),np.array(out)
    h=P[:,1]-np.interp(AN(P,st),*EDGE[st]); P=list(P);N=list(N);h=list(h);memo={};out=[]
    def cut(a,b):
        k=(min(a,b),max(a,b))
        if k not in memo: a_,b_=k; w=h[a_]/(h[a_]-h[b_]); memo[k]=len(P); P.append(P[a_]+(P[b_]-P[a_])*w); q=N[a_]+(N[b_]-N[a_])*w; N.append(q/np.linalg.norm(q)); h.append(0.)
        return memo[k]
    for f in T:
        q=[]
        for i in range(3):
            a,b=int(f[i]),int(f[(i+1)%3])
            if h[a]>=0: q.append(a)
            if (h[a]>=0)!=(h[b]>=0): q.append(cut(a,b))
        for i in range(1,len(q)-1): out.append((q[0],q[i],q[i+1]))
    P,N,h,T=np.array(P),np.array(N),np.array(h),np.array(out); u=np.unique(T); m=np.full(len(P),-1); m[u]=range(len(u)); P,N,h,T=P[u],N[u],h[u],m[T]
    a=np.interp(h,[0,.006,.020,.045],[.0008,.55,.92,1.]); a[h<=0]=.0008/VOL[st][0]; fr=np.interp(P[:,2],[.01,.085],[0,1]); lift=a*(VOL[st][0]+VOL[st][1]*fr*np.interp(P[:,1],[1.87,1.90],[.35,1])); X=P[:,0]*SG[st]
    if PART[st] is not None: pt=np.exp(-((X-PART[st])/.0055)**2)*np.interp(P[:,2],[-.035,-.005],[0,1])*np.interp(h,[0,.01],[0,1]); lift-=.0060*pt*a; lift+=.0025*a*np.exp(-((X-PART[st]-.020)/.014)**2)*fr
    if st=='h': lift+=.0030*np.interp(h,[0,.006,.03],[.12,1,0])*np.interp(AN(P,st),[-30,5,35,60],[0,1,1,0])   # the lock lies on the forehead
    d=N.copy(); d[:,1]=np.maximum(d[:,1],.0)+.15; d/=np.linalg.norm(d,axis=1)[:,None]; Q=P+d*lift[:,None]
    return Q,uv(P),T,N,P
def uv(P): th=np.arctan2(P[:,0],np.maximum(P[:,1]-1.80,.012)); return np.stack([(th/3.1+.5).clip(.002,.998),((P[:,2]+.115)/.245).clip(.002,.998)],1)
def flow(st,S=1024):
    """combing direction on the picture (u across the head, v from the back to the front)"""
    u,v=np.meshgrid((np.arange(S)+.5)/S,(np.arange(S)+.5)/S); x=.085*np.sin((u-.5)*3.1)*SG[st]
    if st=='g': fx=(u-.5)*.55; fy=-np.ones_like(u)
    else:
        s=np.tanh((x-PART[st])/.004); f=np.clip((v-.55)/.4,0,1); fx=SG[st]*s*(1.0-.25*f); fy=np.where(s>0,(-.45+1.05*f*(st=='h')+.35*f*(st=='m')),-.55)
    q=np.hypot(fx,fy)+1e-6; return (fx/q).astype(np.float32),(fy/q).astype(np.float32),x
_t={}
def tex_(col,st,S=1024):
    if (col,st) in _t: return _t[col,st]
    r=np.random.RandomState(9); fx,fy,x=flow(st,S); gx,gy=np.meshgrid(np.arange(S,dtype=np.float32),np.arange(S,dtype=np.float32)); o=np.zeros((S,S),np.float32)
    for sg,L,w in((1.0,60,.55),(2.6,90,.45),(9.,110,.40)):
        n=cv2.GaussianBlur(r.normal(0,1,(S,S)).astype(np.float32),(0,0),sg); n/=n.std(); a=np.zeros((S,S),np.float32)
        for sgn in(1,-1):
            X,Y=gx.copy(),gy.copy()
            for i in range(L//2):
                a+=cv2.remap(n,X,Y,1,borderMode=cv2.BORDER_REFLECT); dx=cv2.remap(fx,X,Y,1,borderMode=cv2.BORDER_REPLICATE); dy=cv2.remap(fy,X,Y,1,borderMode=cv2.BORDER_REPLICATE); X=X+sgn*dx*2; Y=Y+sgn*dy*2
        a-=cv2.GaussianBlur(a,(0,0),40); o+=w*a/a.std()
    o/=o.std(); v=(gy+.5)/S; sh=.90+.22*np.exp(-((v-.62)/.16)**2)-.10*np.clip((v-.86)/.12,0,1); c=np.array(C.COL[col],np.float32)*(np.clip(1+.24*o,.45,1.7)*sh)[...,None]
    if PART[st] is not None: k=(np.exp(-((x-PART[st])/.0011)**2)*(v>.36))[...,None]*.55; c=c*(1-k)+np.array((62,84,118),np.float32)*(.75 if col!='dark' else .6)*k
    _t[col,st]=c.clip(0,255).astype(np.uint8); return _t[col,st]
def rgm(n,st,mo=None):
    P,U,T,N,_=mesh(n,st); P=mo(P) if mo else P; hat=np.unique(HB.tri('hat')); hv=hat[np.argmax(HB.V[hat][:,18])]; return put(P,U,T,N,np.full(len(P),hv))
def sides(o,n,col,st):
    """short hair below the long top: dense where it meets the top, thinner towards ears and neck"""
    h0,w0=o.shape[:2]; o=cv2.resize(o,(1024,1024),interpolation=cv2.INTER_CUBIC).astype(np.float32); M=C.pmap(n); ok=~np.isnan(M[...,0]); X,Y,Z=[np.nan_to_num(M[...,i],nan=0.) for i in range(3)]; an=np.degrees(np.arctan2(X*SG[st],Z-.030)); ed=np.interp(an,*EDGE[st]); a=np.abs(an); r=np.random.RandomState(5); g=cv2.GaussianBlur(r.normal(0,1,(1024,1024)).astype(np.float32),(0,0),sigmaX=.8,sigmaY=1.6); g/=g.std()
    low=np.interp(a,[0,48,58,72,82,100,112,130,180],[9,9,1.868,1.822,1.812,1.818,1.800,1.768,1.762] if st!='m' else [9,9,1.876,1.850,1.838,1.838,1.826,1.806,1.800]); top=np.minimum(low+(.022 if st!='m' else .040),ed+.004); yy,xx=np.mgrid[:1024,:1024]/1024.; er=np.minimum(((xx-.234)/.040)**2+((yy-.455)/.098)**2,((xx-.640)/.040)**2+((yy-.455)/.098)**2)
    d=C.sm(Y,np.minimum(low,top-.002),top)*ok*(a>50)*np.clip(er*3-2.6,0,1); d=np.maximum(d,C.sm(Y,ed-.0015,ed+.0015)*ok); d=np.clip(d*1.15+.16*g*d*(1-d)*4,0,1)[...,None]; c=np.array(C.COL[col],np.float32)*(1+.16*g)[...,None]*(.92 if st!='m' else .80); o=o*(1-d*.96)+c*d*.96
    # soft shadow of the hair on the forehead
    s=(np.exp(-np.clip(ed-Y,0,1)/.004)*(Y<ed)*(a<60)*ok)[...,None]*.38; o=o*(1-s); return cv2.resize(o.clip(0,255).astype(np.uint8),(w0,h0),interpolation=cv2.INTER_AREA)
