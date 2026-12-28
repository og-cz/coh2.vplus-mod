"""heads of the four political leaders: the game's own heads with other hair, a moustache, glasses"""
import cv2,numpy as np,haircut as C,headreal as H,anym,glob; from gear2 import *; import hair as HA
KIND={'h':('12','dark','tooth'),'r':('10','brown',None),'g':('07','dark',None),'k':('01','dark','small')}; STYLE={'h':'h','g':'g','k':'g','r':'g'}
C.COL.update({'dark':(19,23,29),'brown':(34,50,64)})
def morph(k,P):
    """small changes to the game's own face, so that they look like the men on the photographs"""
    P=P.copy(); x,y,z=P[:,0].copy(),P[:,1].copy(),P[:,2].copy(); G_=lambda cy,sy,cz=None,sz=.03:np.exp(-((y-cy)/sy)**2)*(1 if cz is None else np.exp(-((z-cz)/sz)**2)); f=z>.02; nose=np.exp(-(x/.014)**2)*np.exp(-((y-1.792)/.013)**2)*(z>.098)
    if k=='h': x*=1-.035*G_(1.74,.03)*1.; x*=1+.22*nose; z+=.0025*nose; z+=.003*np.exp(-((np.abs(x)-.033)/.012)**2)*G_(1.806,.009)*f
    if k=='r': w=np.interp(y,[1.60,1.68,1.74,1.80,1.85],[1.10,1.18,1.19,1.09,1.0]); x*=w; z+=np.where(f,.012*np.interp(y,[1.66,1.71,1.745,1.80],[.5,1,.55,0]),0); y-=.004*G_(1.72,.02)*f
    if k=='g': x*=np.interp(y,[1.66,1.72,1.77,1.83,1.90],[.92,.86,.89,.95,.97]); z+=.005*nose; x*=1-.05*G_(1.775,.012)*(np.abs(x)>.03)
    if k=='k': x*=np.interp(y,[1.66,1.72,1.77,1.83],[1.02,1.0,1.05,1.0]); z-=np.where(f,.009*np.interp(y,[1.69,1.72,1.745,1.765],[.4,1,.7,0]),0)
    return np.stack([x,y,z],1)
def headtex(k):
    n,c,m=KIND[k]; o=C.headtex(n,c).astype(np.float32); h,w=o.shape[:2]; o=cv2.resize(o,(1024,1024),interpolation=cv2.INTER_CUBIC); M=C.pmap(n); X,Y,Z=[np.nan_to_num(M[...,i],nan=9.) for i in range(3)]; ok=~np.isnan(M[...,0])
    if m:
        hw,y0,y1=(.0155,1.7655,1.7810) if m=='tooth' else (.0165,1.7680,1.7765); d=C.sm(hw-np.abs(X),0,.004)*C.sm(Y,y0,y0+.003)*(1-C.sm(Y,y1-.002,y1+.001))*(Z>.06)*ok*np.clip(.55+np.abs(X)/.004 if m=='small' else 1,.4,1); r=np.random.RandomState(3); g=cv2.GaussianBlur(r.normal(0,1,(1024,1024)).astype(np.float32),(0,0),sigmaX=.7,sigmaY=2.4); g/=g.std(); o=o*(1-d[...,None])+np.array((14,17,21),np.float32)*(1+.3*g)[...,None]*d[...,None]
    if k in('h','k','g'):   # dark eyebrows
        e=np.exp(-((Y-1.842)/.0055)**2)*C.sm(np.abs(X),.010,.016)*(1-C.sm(np.abs(X),.046,.052))*(Z>.05)*ok*.0; o=o*(1-e[...,None])
    import hair2 as H2; return H2.sides(cv2.resize(o.clip(0,255).astype(np.uint8),(w,h),interpolation=cv2.INTER_AREA),n,c,STYLE[k])
def eyes():
    P,_,T,_=H.eyes(); q=P[np.unique(T)]; return [q[q[:,0]*s>0].mean(0) for s in(-1,1)],q[:,2].max()
def glasses():
    """round wire frames"""
    k=Kit(); E_,z=eyes(); z=z+.0145; r=.0175; n=14
    for c in E_:
        p=[(c[0]+r*np.cos(a),c[1]-.001+r*np.sin(a),z-.35*abs(abs(c[0]+r*np.cos(a))-.033)) for a in np.linspace(0,2*np.pi,n+1)]
        for a,b in zip(p[:-1],p[1:]): k.cyl(a,b,.0011,'steel',(0,1.8,.08),n=4)
        s=np.sign(c[0]); k.cyl((c[0]+s*r,c[1]+.003,z-.006),(s*.079,c[1]+.004,.012),.0010,'steel',(0,1.8,.08),n=4)
    k.cyl((E_[0][0]+r,E_[0][1]+.002,z),(E_[1][0]-r,E_[1][1]+.002,z),.0011,'steel',(0,1.8,.08),n=4)
    P,U,T=k.raw(); x,y,w,h=BLK(); U=np.stack([x+(U[:,0]%.25)*4*w,y+(U[:,1]%.25)*4*h],1); hat=np.unique(HB.tri('hat')); hv=hat[np.argmax(HB.V[hat][:,18])]; return put(P,U,T,np.zeros((len(P),3)),np.full(len(P),hv))
def sweep(b):
    """dark hair, side parting; the lock over the forehead"""
    return b
def fat(b):
    """the marshal's build"""
    r=Rgm(b); P=r.pos(); v=np.where((P[:,1]>.50)&(P[:,1]<1.70)&(np.abs(P[:,0])<.30))[0]; y=P[v,1]; sx=np.interp(y,[.50,.80,1.05,1.22,1.40,1.60,1.70],[1.05,1.16,1.27,1.27,1.17,1.05,1.0]); sz=np.interp(y,[.50,.80,1.05,1.22,1.40,1.60,1.70],[1.04,1.18,1.36,1.40,1.24,1.05,1.0]); lim=np.interp(np.abs(P[v,0]),[.19,.30],[1,.15]); q=P[v].copy(); q[:,0]*=1+(sx-1)*np.where(y>1.25,lim,1); f=q[:,2]>0; q[:,2]=np.where(f,q[:,2]*sz,q[:,2]*(1+(sz-1)*.45)); r.setpos(v,q); return r.out()
BUILD={159:([.36,.50,.80,1.05,1.22,1.40,1.60,1.70],[1,1.08,1.17,1.24,1.25,1.15,1.04,1],[1,1.08,1.18,1.32,1.38,1.22,1.04,1]),140:([.95,1.05,1.22,1.40,1.60,1.70],[1,1.12,1.18,1.12,1.03,1],[1,1.15,1.28,1.17,1.03,1]),143:([.36,.50,.80,1.05,1.22,1.40,1.60,1.70],[1,1.09,1.15,1.18,1.18,1.11,1.03,1],[1,1.10,1.16,1.24,1.27,1.16,1.04,1])}
def stout(b,n):
    """fuller build: height, factor sideways, factor to the front"""
    ys,ax,az=BUILD[n]; r=Rgm(b); P=r.pos(); v=np.where((P[:,1]>ys[0])&(P[:,1]<ys[-1])&(np.abs(P[:,0])<.30))[0]; y=P[v,1]; sx,sz=np.interp(y,ys,ax),np.interp(y,ys,az); lim=np.interp(np.abs(P[v,0]),[.19,.30],[1,.15]); q=P[v].copy(); q[:,0]*=1+(sx-1)*np.where(y>1.25,lim,1); q[:,2]=np.where(q[:,2]>0,q[:,2]*sz,q[:,2]*(1+(sz-1)*.5)); r.setpos(v,q); return r.out()
def head(k): P,U,T=H.geo(KIND[k][0]); return (morph(k,P).astype(np.float32),U,T,headtex(k))
